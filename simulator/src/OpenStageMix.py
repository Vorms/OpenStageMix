#!/usr/bin/env python3
"""OpenStageMix V2: configurable RTP/L16/L24 bench and experimental AES67 source.

Python 3.9+. Windows and Linux: free-running bench, or built-in software PTPv2
grandmaster (ptp_v2.py). Linux: external PTP clock mode, requiring LinuxPTP and
a verified, synchronized CLOCK_TAI. Not a certified AES67 implementation.
"""
import argparse
import ipaddress
import math
import multiprocessing
import os
import random
import re
import secrets
import socket
import struct
import sys
import threading
import time
import zlib
from pathlib import Path

import ptp_v2

RATE = 48_000
NSEC = 1_000_000_000
HEADER = struct.Struct("!BBHII")
BASE = 0x4F530001
SAP_ADDRESS = "239.255.255.255"
SAP_PORT = 9875
# Windows sleeps can overrun by a millisecond or more: wait actively for longer there.
SPIN_NS = 2_000_000 if sys.platform == "win32" else 200_000


def flows_for(opt):
    return [(opt.unicast or f"239.69.0.{i // opt.flow_channels + 1}",
             i + 1, min(opt.flow_channels, opt.channels - i))
            for i in range(0, opt.channels, opt.flow_channels)]


def frames_per_packet(opt):
    return round(RATE * opt.packet_us / 1_000_000)      # 333 means 333 1/3 us: 16 frames


def sample_bytes(opt):
    return opt.bits // 8


def pcm_blocks(start, channels, opt):
    """Precompute ten milliseconds of periodic tones, interleaved by frame."""
    frames = frames_per_packet(opt)
    width = sample_bytes(opt)
    amp = ((1 << (opt.bits - 1)) - 1) * 10 ** (opt.db / 20)

    def sample(i, ch):
        if opt.mode == "silence" or opt.solo not in (0, ch):
            return 0
        return round(amp * math.sin(math.tau * (ch + 3) * i / 480))

    return [b"".join(sample(i, c).to_bytes(width, "big", signed=True)
                     for i in range(k * frames, (k + 1) * frames)
                     for c in range(start, start + channels))
            for k in range(480 // frames)]


def rtp_packet(seq, timestamp, ssrc, payload):
    return HEADER.pack(0x80, 96, seq & 0xffff, timestamp & 0xffffffff,
                       ssrc) + payload


def timestamp_from_tai(tai_ns, offset):
    return (tai_ns * RATE // NSEC + offset) & 0xffffffff


def make_sdp(opt, flow, index, session_id, offset):
    address, _, count = flow
    connection = address if opt.unicast else f"{address}/1"
    lines = ["v=0", f"o=- {session_id + index} 1 IN IP4 {opt.ip}",
             f"s=OpenStageMix {index + 1}", f"c=IN IP4 {connection}",
             "t=0 0", f"m=audio {opt.port} RTP/AVP 96",
             f"a=rtpmap:96 L{opt.bits}/{RATE}/{count}",
             f"a=ptime:{opt.packet_us / 1000:g}", "a=sendonly"]
    if opt.ptp_gm:
        lines.extend([f"a=ts-refclk:ptp=IEEE1588-2008:{opt.ptp_gm}:{opt.ptp_domain}",
                      f"a=mediaclk:direct={offset}"])
    else:
        lines.extend(["a=ts-refclk:local", "a=mediaclk:sender"])
    return ("\r\n".join(lines) + "\r\n").encode("ascii")


def sap_packet(ip, sdp):
    """IPv4 SAPv1 announcement, no compression/encryption/authentication."""
    identifier = zlib.crc32(sdp) & 0xffff or 1
    return struct.pack("!BBH4s", 0x20, 0, identifier, socket.inet_aton(ip)) + b"application/sdp\0" + sdp


def setup_sender(opt):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.bind((opt.ip, 0))
        s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(opt.ip))
        s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 1)
        s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_LOOP, 1)
        s.setsockopt(socket.IPPROTO_IP, socket.IP_TOS, opt.dscp << 2)
        return s
    except BaseException:
        s.close()
        raise


def make_clock(opt):
    if opt.ptp_master:
        return ptp_v2.TaiClock()
    if opt.ptp_gm:
        if not sys.platform.startswith("linux") or not hasattr(time, "CLOCK_TAI"):
            raise ValueError("External PTP mode requires Linux CLOCK_TAI.")
        return lambda: time.clock_gettime_ns(time.CLOCK_TAI)
    return time.perf_counter_ns


def stop_when_stdin_closes():
    """Return an event set when the supervising program closes our standard input."""
    stop = threading.Event()

    def wait_for_close():
        if sys.platform != "win32":
            while os.read(0, 1024):
                pass
            return
        # A blocking read here would freeze the start of the PTP process, which
        # inspects the same input. Peeking fails once the pipe is closed.
        import ctypes
        import msvcrt
        pipe = ctypes.c_void_p(msvcrt.get_osfhandle(0))
        while ctypes.windll.kernel32.PeekNamedPipe(pipe, None, 0, None, None, None):
            time.sleep(.1)

    def watch():
        try:
            wait_for_close()
        except OSError:
            pass
        stop.set()

    threading.Thread(target=watch, daemon=True).start()
    return stop


def start_ptp_master(opt, clock, stop):
    """Run the grandmaster in its own process, on the clock that times the audio."""
    identity = ptp_v2.host_identity()
    ready = multiprocessing.Event()
    process = multiprocessing.Process(
        target=ptp_v2.master_process, daemon=True,
        args=(opt.ip, clock.anchor, identity, opt.ptp_domain, opt.ptp_priority1, ready))
    process.start()
    while not ready.wait(.1) and not stop.is_set():
        if not process.is_alive():
            raise ValueError("the built-in PTP master could not start")
    opt.ptp_gm = ptp_v2.identity_text(identity)
    return process


def send(opt, flows, stop):
    clock = make_clock(opt)
    master = start_ptp_master(opt, clock, stop) if opt.ptp_master else None
    try:
        if not stop.is_set():
            stream(opt, flows, clock, master, stop)
    finally:
        if master:
            master.terminate()
            master.join()


def stream(opt, flows, clock, master, stop):
    frames = frames_per_packet(opt)
    period = frames * NSEC // RATE
    offset = secrets.randbits(32)
    session_id = time.time_ns()
    rng = random.Random(opt.seed)
    data = []
    announcements = []
    output = Path(opt.sdp_dir)
    output.mkdir(parents=True, exist_ok=True)
    with setup_sender(opt) as s:
        for j, flow in enumerate(flows):
            address, start, count = flow
            data.append((pcm_blocks(start, count, opt), (address, opt.port),
                         secrets.randbits(16)))
            sdp = make_sdp(opt, flow, j, session_id, offset)
            (output / f"OpenStageMix_{j + 1}.sdp").write_bytes(sdp)
            announcements.append(sap_packet(opt.ip, sdp))
        # Separate socket: SAP must not share the priority of real-time audio.
        with setup_sender(opt) as sap_socket:
            sap_socket.setsockopt(socket.IPPROTO_IP, socket.IP_TOS, 0)

            def announce():
                if opt.sap:
                    for packet in announcements:
                        sap_socket.sendto(packet, (SAP_ADDRESS, SAP_PORT))

            announce()
            next_sap = time.monotonic() + opt.sap_interval
            # Start on a whole packet since the epoch, so packets align with PTP time.
            first = clock() * RATE // (NSEC * frames) + 21
            start = first * frames * NSEC // RATE
            ts0 = first * frames + offset if opt.ptp_gm else offset
            total = opt.seconds * RATE // frames
            next_master_check = next_status = time.monotonic() + 1
            k = sent = skipped = dropped = 0
            print("Streaming; Ctrl+C to stop.", flush=True)
            try:
                while (not total or k < total) and not stop.is_set():
                    due = start + k * frames * NSEC * 1_000_000 // (RATE * (1_000_000 + opt.drift_ppm))
                    due += rng.randint(0, opt.jitter_us) * 1000
                    left = due - clock()
                    if left > SPIN_NS + 50_000:
                        time.sleep((left - SPIN_NS) / NSEC)
                    while clock() < due:
                        pass
                    late = clock() - due
                    # Skip overdue slots rather than intentionally burst catching up.
                    if late >= period:
                        skip = max(1, late // period)
                        if total:
                            skip = min(skip, total - k)
                        k += skip
                        skipped += skip
                        continue
                    if opt.drop and k % opt.drop == opt.drop // 2:
                        dropped += 1
                    else:
                        for j, (blocks, dest, seq) in enumerate(data):
                            packet = rtp_packet(seq + k, ts0 + frames * k,
                                                BASE + j, blocks[k % len(blocks)])
                            s.sendto(packet, dest)
                            sent += 1
                    k += 1
                    if opt.supervised and time.monotonic() >= next_status:
                        print(f"status: {sent} sent, {skipped} skipped", flush=True)
                        next_status += 1
                    if master and time.monotonic() >= next_master_check:
                        if not master.is_alive():
                            raise ValueError("PTP master lost; stream stopped")
                        next_master_check = time.monotonic() + 1
                    if opt.sap and time.monotonic() >= next_sap:
                        announce()
                        next_sap = time.monotonic() + opt.sap_interval
            finally:
                print(f"{sent} packets sent; {skipped} skipped slots; "
                      f"{dropped} intentionally dropped slots.", flush=True)


def check(opt, flows, stop):
    frames = frames_per_packet(opt)
    width = sample_bytes(opt)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((opt.ip if opt.unicast else "", opt.port))
        if not opt.unicast:
            for address, _, _ in flows:
                s.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP,
                             socket.inet_aton(address) + socket.inet_aton(opt.ip))
        s.settimeout(.1)
        # valid, forward gaps, timestamp errors, invalid/out-of-order, jitter (us)
        stats = [[0, 0, 0, 0, 0.0] for _ in flows]
        last = {}
        begin = time.monotonic()
        report = begin + 1
        print("Listening for OpenStageMix streams...", flush=True)
        while True:
            try:
                packet, _ = s.recvfrom(65535)
                arrival = time.perf_counter_ns()
            except socket.timeout:
                packet = b""
            if len(packet) >= HEADER.size:
                v, pt, seq, ts, ssrc = HEADER.unpack_from(packet)
                j = ssrc - BASE
                if 0 <= j < len(flows):
                    st = stats[j]
                    if (v, pt, len(packet)) != (0x80, 96, HEADER.size + frames * flows[j][2] * width):
                        st[3] += 1
                    else:
                        if j in last:
                            old_seq, old_ts, old_arrival = last[j]
                            delta = (seq - old_seq) & 0xffff
                            if 0 < delta < 32768:
                                st[1] += delta - 1
                                ticks = (ts - old_ts) & 0xffffffff
                                st[2] += ticks != frames * delta
                                variation = abs((arrival - old_arrival) / 1000 - ticks * 1_000_000 / RATE)
                                st[4] += (variation - st[4]) / 16
                            else:
                                st[3] += 1
                                continue
                        st[0] += 1
                        last[j] = (seq, ts, arrival)
            now = time.monotonic()
            end = stop.is_set() or opt.seconds and now - begin >= opt.seconds
            if now >= report or end:
                for j, (count, gaps, bad, err, jitter) in enumerate(stats):
                    print(f"Flow {j + 1}: {count} valid, {gaps} missing, "
                          f"{bad} timestamp errors, {err} invalid/out of order, "
                          f"jitter {jitter:.1f} us", flush=True)
                report = now + 1
            if end:
                return


def arguments(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ip", default="auto",
                   help="local IPv4 interface; auto picks the one that reaches the destination")
    p.add_argument("--channels", type=int, choices=range(1, 33), default=16, metavar="1..32")
    p.add_argument("--flow-channels", type=int, choices=range(1, 9), default=8, metavar="1..8")
    p.add_argument("--bits", type=int, choices=(16, 24), default=24)
    p.add_argument("--packet-us", type=int, choices=(125, 250, 333, 500, 1000), default=1000,
                   help="333 means 333 1/3 us; 500 is not an AES67 packet time")
    p.add_argument("--port", type=int, default=5004)
    p.add_argument("--unicast", metavar="DEST_IPV4", help="experimental single-flow destination; for --check use same destination as --ip")
    p.add_argument("--dscp", type=int, choices=range(64), default=34, metavar="0..63")
    p.add_argument("--mode", choices=("tone", "silence"), default="tone")
    p.add_argument("--db", type=float, default=-30)
    p.add_argument("--solo", type=int, default=0)
    p.add_argument("--seconds", type=int, default=0)
    p.add_argument("--drop", type=int, default=0)
    p.add_argument("--jitter-us", type=int, default=0)
    p.add_argument("--drift-ppm", type=int, default=0)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--check", action="store_true")
    p.add_argument("--sap", action="store_true", help="announce SDP on local IPv4 SAP multicast")
    p.add_argument("--sap-interval", type=int, default=300, help="seconds, minimum 300")
    p.add_argument("--sdp-dir", default=".")
    p.add_argument("--ptp-gm", metavar="XX-XX-XX-XX-XX-XX-XX-XX",
                   help="actual grandmaster identity; requires externally synchronized Linux CLOCK_TAI")
    p.add_argument("--ptp-master", action="store_true",
                   help="act as software PTPv2 grandmaster and time the audio from it (Windows and Linux)")
    p.add_argument("--ptp-priority1", type=int, choices=range(256), default=128, metavar="0..255",
                   help="with --ptp-master: lower wins the master election")
    p.add_argument("--ptp-domain", type=int, default=0)
    p.add_argument("--supervised", action="store_true",
                   help="for a controlling program: print a status every second, stop when standard input closes")
    a = p.parse_args(argv)
    try:
        if a.unicast:
            ipaddress.IPv4Address(a.unicast)
        if a.ip == "auto":
            a.ip = ptp_v2.local_ip(a.unicast or ptp_v2.GROUP)
            print(f"Local interface: {a.ip}", flush=True)
        for value in (a.ip, a.unicast):
            if value:
                ip = ipaddress.IPv4Address(value)
                if ip.is_multicast or ip.is_unspecified or int(ip) == 0xffffffff:
                    raise ValueError("expected a local or unicast IPv4 address")
    except (OSError, ValueError) as e:
        p.error(f"IP address: {e}")
    if not (0 <= a.solo <= a.channels and -90 <= a.db <= -12 and
            0 < a.port <= 65535 and a.seconds >= 0 and (a.drop == 0 or a.drop >= 2) and
            0 <= a.jitter_us <= a.packet_us // 2 and abs(a.drift_ppm) <= 2000 and
            a.sap_interval >= 300 and 0 <= a.ptp_domain <= 127):
        p.error("parameter outside supported range")
    if a.unicast and (a.channels > a.flow_channels or a.sap or a.ptp_gm or a.ptp_master):
        p.error("unicast is a single-flow, free-running lab mode without SAP")
    if a.check and a.unicast and a.unicast != a.ip:
        p.error("unicast checker --ip must match --unicast destination")
    if a.ptp_master and (a.ptp_gm or a.check):
        p.error("--ptp-master cannot be combined with --ptp-gm or --check")
    if a.ptp_master and (a.drift_ppm or a.jitter_us or a.drop):
        p.error("impairment injection is free-running only")
    if a.ptp_gm:
        if not re.fullmatch(r"(?:[0-9a-fA-F]{2}-){7}[0-9a-fA-F]{2}", a.ptp_gm):
            p.error("invalid PTP grandmaster identity")
        if a.drift_ppm or a.jitter_us or a.drop:
            p.error("impairment injection is free-running only")
        a.ptp_gm = a.ptp_gm.upper()
    return a


def main():
    opt = arguments()
    flows = flows_for(opt)
    for address, start, count in flows:
        size = HEADER.size + frames_per_packet(opt) * count * sample_bytes(opt)
        print(f"{address}:{opt.port} channels {start}–{start + count - 1}; {size} UDP payload bytes")
    if opt.ptp_master:
        print("Built-in PTPv2 grandmaster: software timestamps, bench use only.", flush=True)
    elif opt.ptp_gm and not opt.check:
        print("WARNING: external PTP mode assumes CLOCK_TAI is already synchronized. "
              "Verify grandmaster, domain, lock and UTC offset before sending.", flush=True)
    elif not opt.check:
        print("Free-running lab mode: not a synchronized AES67 source.", flush=True)
    stop = stop_when_stdin_closes() if opt.supervised else threading.Event()
    (check if opt.check else send)(opt, flows, stop)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (OSError, ValueError) as e:
        sys.exit(f"Network/clock error: {e}")
