"""Tests du lancement du simulateur par la fenêtre, sans Tkinter."""
import tempfile
import time
import unittest
from pathlib import Path

import session
from OpenStageMix import arguments


class SessionTests(unittest.TestCase):
    def test_commands_are_accepted_by_the_simulator(self):
        for mode in session.MODES:
            for packet in session.PACKET_US:
                settings = session.Settings(mode, "127.0.0.1", 8, 24, packet)
                for command in settings.commands():
                    if "--unicast" not in command:
                        command = ["--ip", "127.0.0.1", *command]
                    opt = arguments(command)
                    self.assertEqual((opt.channels, opt.bits, opt.packet_us), (8, 24, packet))

    def test_card_address(self):
        for bad in ("", "carte", "192.168.1", "239.69.0.1", "0.0.0.0"):
            self.assertIsNotNone(session.Settings(card_ip=bad).error(), bad)
        self.assertIsNone(session.Settings(card_ip="192.168.1.42").error())
        self.assertIsNone(session.Settings(mode=session.MULTICAST).error())

    def test_settings_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "config.json"
            self.assertEqual(session.Settings.load(path), session.Settings())
            settings = session.Settings(session.LOCAL_TEST, "192.168.1.42", 4, 24, 333)
            settings.save(path)
            self.assertEqual(session.Settings.load(path), settings)
            for bad in ("[]", "{", '{"channels": 99, "bits": "16", "mode": []}'):
                path.write_text(bad, encoding="utf-8")
                self.assertEqual(session.Settings.load(path), session.Settings())

    def test_run_and_stop(self):
        current = session.Session(session.Settings(session.LOCAL_TEST))
        try:
            limit = time.monotonic() + 15
            while current.counters.valid < 100 and time.monotonic() < limit:
                current.poll()
                time.sleep(.05)
            current.stop()
            while not current.finished and time.monotonic() < limit:
                time.sleep(.05)
            current.poll()
            self.assertTrue(current.finished)
            self.assertFalse(current.failed)
            self.assertGreaterEqual(current.counters.valid, 100)
            self.assertGreaterEqual(current.counters.sent, current.counters.valid)
            self.assertEqual(current.counters.errors, 0)
        finally:
            current.kill()


if __name__ == "__main__":
    unittest.main()
