"""Offline PTPv2 message, election and measurement tests; no network needed."""
import struct
import unittest
import ptp_v2 as ptp

GM = bytes.fromhex("001122fffe334455")
ME = bytes.fromhex("020000fffe000001")


def message(*args, **kwargs):
    return ptp.decode(ptp.encode(*args, **kwargs))


class PtpTests(unittest.TestCase):
    def quality(self, priority1=128, identity=GM):
        return ptp.Quality(priority1, 248, 0xFE, 0xFFFF, 128, identity)

    def test_message_sizes(self):
        for kind, size in ((ptp.SYNC, 44), (ptp.FOLLOW_UP, 44), (ptp.DELAY_REQ, 44),
                           (ptp.DELAY_RESP, 54), (ptp.ANNOUNCE, 64)):
            data = ptp.encode(kind, 0, GM, 7, bytes(ptp.BODY_SIZE[kind]))
            self.assertEqual(len(data), size)
            self.assertEqual(struct.unpack_from("!H", data, 2)[0], size)

    def test_known_sync_header(self):
        data = ptp.encode(ptp.SYNC, 5, GM, 0x1234, bytes(10), ptp.TWO_STEP, -3)
        self.assertEqual(data[:34].hex(),
                         "0002002c05000200" + "00" * 12 + GM.hex() + "0001" + "1234" + "00fd")

    def test_timestamp_round_trip(self):
        for ns in (0, 999_999_999, 1_798_073_247_123_456_789, (1 << 40) * ptp.NSEC + 1):
            self.assertEqual(ptp.unpack_stamp(ptp.pack_stamp(ns)), ns)

    def test_rejects_foreign_or_truncated_data(self):
        good = ptp.encode(ptp.SYNC, 0, GM, 1, bytes(10))
        self.assertIsNotNone(ptp.decode(good))
        self.assertIsNone(ptp.decode(good[:40]))
        self.assertIsNone(ptp.decode(b""))
        self.assertIsNone(ptp.decode(b"\x00\x01" + good[2:]))      # PTPv1
        self.assertIsNone(ptp.decode(b"\x10" + good[1:]))          # gPTP

    def test_announce_and_election_order(self):
        body = ptp.announce_body(self.quality(100), 5 * ptp.NSEC)
        quality, steps = ptp.announced_quality(message(ptp.ANNOUNCE, 0, GM, 1, body))
        self.assertEqual((quality, steps), (self.quality(100), 0))
        self.assertLess(self.quality(100, b"\xff" * 8), self.quality(101, bytes(8)))
        self.assertLess(self.quality(128, bytes(8)), self.quality(128, GM))

    def test_offset_and_delay(self):
        # Local clock 100 us ahead, 5 us path each way.
        self.assertEqual(ptp.offset_and_delay(0, 105_000, 200_000, 105_000), (100_000, 5_000))

    def exchange(self, follow_first):
        m = ptp.Monitor(0, ME)
        m.handle(message(ptp.ANNOUNCE, 0, GM, 1, ptp.announce_body(self.quality(), 0),
                         interval=1), 0, 0)
        self.assertTrue(m.best(0))
        sync = message(ptp.SYNC, 0, GM, 9, bytes(10), ptp.TWO_STEP, -3)
        follow = message(ptp.FOLLOW_UP, 0, GM, 9, ptp.pack_stamp(1_000_000),
                         correction=2_000 << 16)           # 2 us in a transparent clock
        for msg in ((follow, sync) if follow_first else (sync, follow)):
            m.handle(msg, 1_107_000, 0)
        m.request = (3, 1_200_000)
        other = ptp.pack_stamp(0) + GM + b"\0\1"
        self.assertIsNone(m.handle(message(ptp.DELAY_RESP, 0, GM, 3, other), 0, 0))
        mine = ptp.pack_stamp(1_107_000) + ME + b"\0\1"
        return m, m.handle(message(ptp.DELAY_RESP, 0, GM, 3, mine,
                                   correction=2_000 << 16), 0, 0)

    def test_monitor_exchange_in_either_order(self):
        for follow_first in (False, True):
            _, result = self.exchange(follow_first)
            self.assertEqual(result, (100_000, 5_000))

    def test_monitor_master_timeout(self):
        m, _ = self.exchange(False)
        self.assertFalse(m.best(5.9))
        self.assertTrue(m.best(6.1))
        self.assertIsNone(m.current)


if __name__ == "__main__":
    unittest.main()
