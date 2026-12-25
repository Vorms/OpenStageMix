#!/usr/bin/env python3
"""Small software PTPv2 (IEEE 1588-2008) grandmaster and monitor for the bench.

UDP/IPv4 multicast, end-to-end delay, two-step. Windows and Linux, Python 3.9+.
Timestamps are taken in user space: expect errors of tens to hundreds of
microseconds. It never adjusts the computer clock. This is a study and bench
tool, not a complete IEEE 1588 implementation or a certified AES67 clock.
"""
import argparse
import ipaddress
import os
import select
import signal
import socket
import statistics
import struct
import sys
import time
import uuid
from collections import namedtuple

NSEC = 1_000_000_000
TAI_UTC = 37                     # seconds; fixed since 2017-01-01
GROUP = "224.0.1.129"
EVENT_PORT, GENERAL_PORT = 319, 320
SYNC, DELAY_REQ, FOLLOW_UP, DELAY_RESP, ANNOUNCE = 0x0, 0x1, 0x8, 0x9, 0xB
CONTROL = {SYNC: 0, DELAY_REQ: 1, FOLLOW_UP: 2, DELAY_RESP: 3, ANNOUNCE: 5}
TWO_STEP, UNICAST, PTP_TIMESCALE = 0x0200, 0x0400, 0x0008
LOG_SYNC, LOG_ANNOUNCE, LOG_DELAY_REQ = -3, 1, 0
ANNOUNCE_TIMEOUT = 3             # announce intervals

HEADER = struct.Struct("!BBHBBHqI8sHHBb")
STAMP = struct.Struct("!HII")
ANNOUNCE_BODY = struct.Struct("!hBBBBHB8sHB")
BODY_SIZE = {SYNC: 10, DELAY_REQ: 10, FOLLOW_UP: 10, DELAY_RESP: 20, ANNOUNCE: 30}

Message = namedtuple("Message", "type domain flags correction source port seq interval body")
# Field order is the BMCA comparison order when the grandmasters differ.
Quality = namedtuple("Quality", "priority1 clock_class accuracy variance priority2 identity")


class TaiClock:
    """Free-running TAI-scaled clock that can be shared between processes."""

    def __init__(self, anchor=None):
        self.anchor = anchor if anchor is not None else (
            time.time_ns() + TAI_UTC * NSEC - time.perf_counter_ns())

    def __call__(self):
        return self.anchor + time.perf_counter_ns()


def local_ip(target=GROUP):
    """Local IPv4 address the system would use to reach target. Sends nothing."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.connect((target, 9))
        return s.getsockname()[0]


def host_identity():
    mac = uuid.getnode().to_bytes(6, "big")
    return mac[:3] + b"\xff\xfe" + mac[3:]


def random_identity():
    mac = bytearray(os.urandom(6))
    mac[0] = (mac[0] & 0xFC) | 0x02          # locally administered, unicast
    return bytes(mac[:3]) + b"\xff\xfe" + bytes(mac[3:])


def identity_text(identity):
    return "-".join(f"{b:02X}" for b in identity)


def pack_stamp(ns):
    seconds, nanos = divmod(ns, NSEC)
    return STAMP.pack(seconds >> 32, seconds & 0xFFFFFFFF, nanos)


def unpack_stamp(data):
    high, low, nanos = STAMP.unpack_from(data)
    return ((high << 32) | low) * NSEC + nanos


def encode(kind, domain, source, seq, body, flags=0, interval=0x7F, correction=0):
    return HEADER.pack(kind, 2, HEADER.size + len(body), domain, 0, flags,
                       correction, 0, source, 1, seq & 0xFFFF,
                       CONTROL[kind], interval) + body


def decode(data):
    """Return a Message, or None if this is not a PTPv2 message we handle."""
    if len(data) < HEADER.size:
        return None
    (kind, version, length, domain, _, flags, correction, _, source, port,
     seq, _, interval) = HEADER.unpack_from(data)
    if version & 0x0F != 2 or kind >> 4 or kind not in BODY_SIZE:
        return None
    if not HEADER.size + BODY_SIZE[kind] <= length <= len(data):
        return None
    return Message(kind, domain, flags, correction, source, port, seq, interval,
                   data[HEADER.size:length])


def announce_body(quality, now):
    return pack_stamp(now) + ANNOUNCE_BODY.pack(
        TAI_UTC, 0, quality.priority1, quality.clock_class, quality.accuracy,
        quality.variance, quality.priority2, quality.identity, 0, 0xA0)


def announced_quality(message):
    (_, _, p1, cls, accuracy, variance, p2, gm, steps, _) = (
        ANNOUNCE_BODY.unpack_from(message.body, STAMP.size))
    return Quality(p1, cls, accuracy, variance, p2, gm), steps


def offset_and_delay(t1, t2, t3, t4):
    """Local minus master time, and mean path delay, in nanoseconds."""
    return ((t2 - t1) - (t4 - t3)) / 2, ((t2 - t1) + (t4 - t3)) / 2


def correction_ns(message):
    return message.correction / 65536


class Ports:
    """The event and general multicast sockets of one PTP port."""

    def __init__(self, ip, clock):
        self.clock = clock
        self.sockets = []
        try:
            for port in (EVENT_PORT, GENERAL_PORT):
                s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                self.sockets.append(s)
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                s.bind(("", port))
                local = socket.inet_aton(ip)
                s.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP,
                             socket.inet_aton(GROUP) + local)
                s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, local)
                s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 1)
                s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_LOOP, 1)
                s.setsockopt(socket.IPPROTO_IP, socket.IP_TOS, 46 << 2)
                s.setblocking(False)
        except BaseException:
            self.close()
            raise

    def close(self):
        for s in self.sockets:
            s.close()

    def send_event(self, data, dest=GROUP):
        stamp = self.clock()
        self.sockets[0].sendto(data, (dest, EVENT_PORT))
        return stamp

    def send_general(self, data, dest=GROUP):
        self.sockets[1].sendto(data, (dest, GENERAL_PORT))

    def receive(self, timeout):
        """Yield (message, arrival, sender address) for each ready socket."""
        ready = select.select(self.sockets, [], [], max(0, timeout))[0]
        arrival = self.clock()
        for s in ready:
            try:
                data, (address, _) = s.recvfrom(2048)
            except (BlockingIOError, ConnectionResetError):
                continue         # Windows reports ICMP errors on UDP sockets
            message = decode(data)
            if message:
                yield message, arrival, address


def run_master(ip, clock, identity, domain=0, priority1=128, ready=None,
               seconds=0, log=print):
    """Announce this clock as grandmaster. Return a reason if it must stop."""
    own = Quality(priority1, 248, 0xFE, 0xFFFF, 128, identity)
    ports = Ports(ip, clock)
    try:
        def yield_to(message):
            if message.type != ANNOUNCE:
                return None
            other, _ = announced_quality(message)
            if other.identity == identity or other > own:
                return None
            return (f"a better PTP master is present: {identity_text(other.identity)}, "
                    f"priority1 {other.priority1}")

        # Listen for a whole announce timeout before talking.
        log(f"PTP: listening on domain {domain} before becoming master...")
        limit = time.monotonic() + ANNOUNCE_TIMEOUT * 2 ** LOG_ANNOUNCE
        while (left := limit - time.monotonic()) > 0:
            for message, _, _ in ports.receive(left):
                if message.domain == domain and message.source != identity:
                    if reason := yield_to(message):
                        return reason
        log(f"PTP: grandmaster {identity_text(identity)}, domain {domain}, "
            f"priority1 {priority1}, software timestamps")
        if ready:
            ready.set()

        begin = next_sync = next_announce = time.monotonic()
        sync_seq = announce_seq = 0
        slaves = set()
        while not seconds or time.monotonic() - begin < seconds:
            now = time.monotonic()
            if now >= next_announce:
                ports.send_general(encode(ANNOUNCE, domain, identity, announce_seq,
                                          announce_body(own, clock()),
                                          PTP_TIMESCALE, LOG_ANNOUNCE))
                announce_seq += 1
                next_announce = max(next_announce + 2 ** LOG_ANNOUNCE, now)
            if now >= next_sync:
                t1 = ports.send_event(encode(SYNC, domain, identity, sync_seq,
                                             bytes(10), TWO_STEP, LOG_SYNC))
                ports.send_general(encode(FOLLOW_UP, domain, identity, sync_seq,
                                          pack_stamp(t1), 0, LOG_SYNC))
                sync_seq += 1
                next_sync = max(next_sync + 2 ** LOG_SYNC, now)
            wait = min(next_sync, next_announce) - time.monotonic()
            for message, t4, address in ports.receive(wait):
                if message.domain != domain or message.source == identity:
                    continue
                if reason := yield_to(message):
                    return reason
                if message.type == DELAY_REQ:
                    unicast = message.flags & UNICAST
                    body = pack_stamp(t4) + message.source + struct.pack("!H", message.port)
                    ports.send_general(
                        encode(DELAY_RESP, domain, identity, message.seq, body,
                               unicast, LOG_DELAY_REQ, message.correction),
                        address if unicast else GROUP)
                    if message.source not in slaves:
                        slaves.add(message.source)
                        log(f"PTP: slave {identity_text(message.source)} at {address}")
        return None
    finally:
        ports.close()


def master_process(ip, anchor, identity, domain, priority1, ready):
    """Child-process entry: keeps PTP timing away from the audio busy loop."""
    signal.signal(signal.SIGINT, signal.SIG_IGN)      # the parent stops us
    try:
        reason = run_master(ip, TaiClock(anchor), identity, domain, priority1,
                            ready, log=lambda text: print(text, flush=True))
    except OSError as e:
        reason = f"{e} (UDP ports 319 and 320 need root on Linux)"
    sys.exit(f"PTP master stopped: {reason}")


class Monitor:
    """Measure offset, path delay and rate against the best master, adjusting nothing."""

    def __init__(self, domain, identity):
        self.domain, self.identity = domain, identity
        self.masters = {}        # source -> (Quality, steps, expiry, interval)
        self.sync = {}           # seq -> (t2, correction) awaiting Follow_Up
        self.follow = {}         # seq -> precise t1 that arrived before Sync
        self.current = None
        self.pair = None         # latest (t1, t2)
        self.request = None      # (seq, t3)
        self.sync_interval = None

    def best(self, now):
        self.masters = {k: v for k, v in self.masters.items() if v[2] > now}
        best = min(self.masters, default=None,
                   key=lambda k: (self.masters[k][0], self.masters[k][1], k))
        if best != self.current:
            self.current, self.pair, self.request = best, None, None
            self.sync.clear()
            self.follow.clear()
            return True
        return False

    def handle(self, message, arrival, now):
        """Return (offset, delay) in ns when an exchange completes."""
        if message.domain != self.domain or message.source == self.identity:
            return None
        if message.type == ANNOUNCE:
            quality, steps = announced_quality(message)
            interval = 2.0 ** max(-4, min(4, message.interval))
            self.masters[message.source] = (quality, steps,
                                            now + ANNOUNCE_TIMEOUT * interval, message.interval)
        elif message.source != self.current:
            return None
        elif message.type == SYNC:
            self.sync_interval = message.interval
            if not message.flags & TWO_STEP:
                self.pair = (unpack_stamp(message.body) + correction_ns(message), arrival)
            elif message.seq in self.follow:
                self.pair = (self.follow.pop(message.seq) + correction_ns(message), arrival)
            else:
                self.sync = {message.seq: (arrival, correction_ns(message))}
        elif message.type == FOLLOW_UP:
            precise = unpack_stamp(message.body) + correction_ns(message)
            if message.seq in self.sync:
                t2, correction = self.sync.pop(message.seq)
                self.pair = (precise + correction, t2)
            else:
                self.follow = {message.seq: precise}
        elif message.type == DELAY_RESP and self.request and self.pair:
            seq, t3 = self.request
            wanted = self.identity + struct.pack("!H", 1)
            if message.seq == seq and message.body[STAMP.size:STAMP.size + 10] == wanted:
                self.request = None
                t4 = unpack_stamp(message.body) - correction_ns(message)
                return offset_and_delay(*self.pair, t3, t4)
        return None


def run_monitor(ip, domain=0, seconds=0, log=print):
    """Print one measurement per second. Return the list of (time, offset, delay)."""
    clock = TaiClock()
    monitor = Monitor(domain, random_identity())
    ports = Ports(ip, clock)
    results, segment, first = [], [], None
    seq = 0
    begin = time.monotonic()
    next_request = begin
    log(f"PTP monitor on domain {domain}; the computer clock is not adjusted.")
    try:
        while not seconds or time.monotonic() - begin < seconds:
            for message, arrival, _ in ports.receive(0.05):
                had_pair = monitor.pair
                result = monitor.handle(message, arrival, time.monotonic())
                if result:
                    offset, delay = result
                    if first is None:
                        first = offset
                        log(f"Initial offset {offset / 1e6:+.3f} ms (local - master); "
                            "changes below are relative to it.")
                    segment.append((time.monotonic(), offset, delay))
                    results.append(segment[-1])
                    line = f"change {(offset - first) / 1000:+9.1f} us  path delay {delay / 1000:8.1f} us"
                    if len(segment) >= 10:
                        x = [r[0] for r in segment[-60:]]
                        y = [r[1] / 1000 for r in segment[-60:]]
                        mx, my = statistics.fmean(x), statistics.fmean(y)
                        slope = (sum((a - mx) * (b - my) for a, b in zip(x, y)) /
                                 sum((a - mx) ** 2 for a in x))
                        line += f"  rate {slope:+7.2f} ppm"
                    log(line)
                # Ask right after a fresh Sync so clock drift does not bias the result.
                now = time.monotonic()
                if monitor.pair and monitor.pair != had_pair and now >= next_request:
                    seq += 1
                    t3 = ports.send_event(encode(DELAY_REQ, domain, monitor.identity,
                                                 seq, bytes(10)))
                    monitor.request = (seq & 0xFFFF, t3)
                    next_request = now + 2 ** LOG_DELAY_REQ
            if monitor.best(time.monotonic()):
                segment, first = [], None
                if monitor.current is None:
                    log("Master lost.")
                else:
                    q, steps, _, interval = monitor.masters[monitor.current]
                    log(f"Master {identity_text(q.identity)}: priority1 {q.priority1}, "
                        f"class {q.clock_class}, accuracy 0x{q.accuracy:02X}, "
                        f"steps {steps}, announce interval {2.0 ** interval:g} s")
        if not results:
            log("No complete PTP exchange. Check domain, cable, firewall and UDP ports 319/320.")
        return results
    finally:
        ports.close()


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("role", choices=("master", "monitor"))
    p.add_argument("--ip", default="auto", help="local IPv4 interface; auto picks the default route")
    p.add_argument("--domain", type=int, default=0, choices=range(128), metavar="0..127")
    p.add_argument("--priority1", type=int, default=128, choices=range(256), metavar="0..255",
                   help="lower wins the master election")
    p.add_argument("--seconds", type=int, default=0, help="0 = until Ctrl+C")
    a = p.parse_args(argv)
    try:
        if a.ip == "auto":
            a.ip = local_ip()
            print(f"Local interface: {a.ip}", flush=True)
        ipaddress.IPv4Address(a.ip)
    except (OSError, ValueError) as e:
        p.error(f"--ip: {e}")

    def log(text):
        print(text, flush=True)

    if a.role == "monitor":
        return 0 if run_monitor(a.ip, a.domain, a.seconds, log) else 1
    reason = run_master(a.ip, TaiClock(), host_identity(), a.domain, a.priority1,
                        seconds=a.seconds, log=log)
    if reason:
        log(f"PTP master stopped: {reason}")
        return 1
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        pass
    except OSError as e:
        sys.exit(f"Network error: {e} (UDP ports 319 and 320 need root on Linux)")
