"""No hardware dependency: validate exact reads, cancellation errors and endpoint selection."""
import unittest
from tools.capture_loopback_portaudio import read_capture, validate_device


class FakeStream:
    def __init__(self):
        self.requests = []
    def read(self, frames, exception_on_overflow):
        assert exception_on_overflow
        self.requests.append(frames)
        return b"\x00" * (frames * 8)


class PortAudioCaptureTests(unittest.TestCase):
    def test_exact_reads_include_partial_chunk(self):
        stream = FakeStream()
        self.assertEqual(len(read_capture(stream, 2050)), 2050 * 8)
        self.assertEqual(stream.requests, [1024, 1024, 2])

    def test_short_read_and_overflow_are_not_hidden(self):
        class Short:
            def read(self, count, exception_on_overflow):
                return b""
        class Overflow:
            def read(self, count, exception_on_overflow):
                raise OSError("overflow")
        with self.assertRaises(RuntimeError):
            read_capture(Short(), 1)
        with self.assertRaises(OSError):
            read_capture(Overflow(), 1)

    def test_only_stereo_loopback_is_accepted(self):
        validate_device({"isLoopbackDevice": True, "maxInputChannels": 2})
        for device in ({"isLoopbackDevice": False, "maxInputChannels": 2},
                       {"isLoopbackDevice": True, "maxInputChannels": 1}):
            with self.assertRaises(ValueError):
                validate_device(device)
