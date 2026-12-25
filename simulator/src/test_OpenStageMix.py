"""Offline wire-format tests; no clock, network, or audio hardware needed."""
import struct
import unittest
from OpenStageMix import (arguments, flows_for, frames_per_packet, pcm_blocks,
                          rtp_packet, make_sdp, sap_packet, timestamp_from_tai)


class WireTests(unittest.TestCase):
    def opt(self, *args):
        return arguments(["--ip", "127.0.0.1", *args])

    def test_channel_grouping(self):
        for n in (1, 2, 4, 8, 16, 18, 32):
            opt = self.opt("--channels", str(n), "--flow-channels", "4")
            flows = flows_for(opt)
            self.assertEqual(sum(f[2] for f in flows), n)
            self.assertEqual([f[1] for f in flows], list(range(1, n+1, 4)))

    def test_payload_sizes_and_silence(self):
        for bits in (16, 24):
            for us in (125, 250, 333, 500, 1000):
                for n in (1, 2, 4, 8):
                    opt = self.opt("--bits", str(bits), "--packet-us", str(us),
                                   "--channels", str(n), "--mode", "silence")
                    frames = frames_per_packet(opt)
                    blocks = pcm_blocks(1, n, opt)
                    self.assertEqual(len(blocks) * frames, 480)
                    self.assertEqual(blocks[0], bytes(frames*n*bits//8))

    def test_signed_big_endian_and_interleaving(self):
        opt = self.opt("--bits", "24", "--channels", "2", "--solo", "1")
        raw = b"".join(pcm_blocks(1, 2, opt))
        a = [int.from_bytes(raw[i:i+3], "big", signed=True) for i in range(0, len(raw), 6)]
        b = [raw[i:i+3] for i in range(3, len(raw), 6)]
        self.assertGreater(max(a), 0)
        self.assertLess(min(a), 0)
        self.assertTrue(all(x == b"\0"*3 for x in b))

    def test_rtp_header_and_wrap(self):
        self.assertEqual(rtp_packet(0x1234, 0x12345678, 0x4f530001, b"x"),
                         bytes.fromhex("80601234123456784f53000178"))
        self.assertEqual(struct.unpack("!BBHII", rtp_packet(65536, 2**32, 1, b"")),
                         (128, 96, 0, 0, 1))

    def test_sdp_sap(self):
        opt = self.opt("--channels", "2", "--bits", "16", "--packet-us", "500")
        sdp = make_sdp(opt, flows_for(opt)[0], 0, 1, 42)
        self.assertIn(b"a=rtpmap:96 L16/48000/2\r\n", sdp)
        self.assertIn(b"a=ptime:0.5\r\n", sdp)
        self.assertIn(b"a=mediaclk:sender", sdp)
        sap = sap_packet(opt.ip, sdp)
        self.assertEqual(sap[:2], b"\x20\0")
        self.assertNotEqual(sap[2:4], b"\0\0")
        self.assertEqual(sap[4:8], bytes([127,0,0,1]))
        self.assertEqual(sap[8:], b"application/sdp\0" + sdp)

    def test_ptp_timestamp_sdp(self):
        opt = self.opt("--ptp-gm", "00-11-22-FF-FE-33-44-55")
        sdp = make_sdp(opt, flows_for(opt)[0], 0, 1, 123)
        self.assertIn(b"a=ts-refclk:ptp=IEEE1588-2008:00-11-22-FF-FE-33-44-55:0", sdp)
        self.assertIn(b"a=mediaclk:direct=123", sdp)
        self.assertEqual(timestamp_from_tai(1_001_000_000, 123), 48171)
        self.assertEqual(timestamp_from_tai(1_002_000_000, 123), 48219)

    def test_automatic_interface(self):
        self.assertEqual(arguments(["--channels", "1", "--unicast", "127.0.0.1"]).ip, "127.0.0.1")

    def test_packet_times_are_whole_frames(self):
        expected = {125: 6, 250: 12, 333: 16, 500: 24, 1000: 48}
        for us, frames in expected.items():
            self.assertEqual(frames_per_packet(self.opt("--packet-us", str(us))), frames)


if __name__ == "__main__":
    unittest.main()
