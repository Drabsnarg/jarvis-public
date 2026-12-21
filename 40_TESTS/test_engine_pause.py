"""Pause / kill switch, engine side (D15, D21): persists across a restart and fails closed.
(That a paused engine refuses every call is tested end to end in test_engine_wrapper.py.)"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import AITOOLS_VOL, FakeVolumes, temp_home  # noqa: E402
from jarvis_engine import db, pause  # noqa: E402


class Persistence(unittest.TestCase):
    def test_default_running_then_pause_survives_a_restart(self):
        with temp_home() as (base, home, vols):
            sw = pause.PauseSwitch(db.Store(home, base, vols))
            self.assertEqual(sw.state(), "running")
            self.assertFalse(sw.paused())
            sw.pause()
            restarted = pause.PauseSwitch(db.Store(home, base, vols))  # a new process would do this
            self.assertEqual(restarted.state(), "paused")
            self.assertTrue(restarted.paused())
            restarted.kill()
            self.assertEqual(pause.PauseSwitch(db.Store(home, base, vols)).state(), "killed")
            self.assertTrue(sw.paused())
            sw.resume()
            self.assertEqual(pause.PauseSwitch(db.Store(home, base, vols)).state(), "running")

    def test_unreadable_or_unknown_state_counts_as_paused(self):
        with temp_home() as (base, home, vols):
            self.assertTrue(pause.PauseSwitch(db.Store(home, base, FakeVolumes(volume_fn=lambda p: AITOOLS_VOL))).paused())
            store = db.Store(home, base, vols)
            with store.connect() as c:
                c.execute("INSERT INTO engine_state VALUES ('pause', 'weird', 'now')")
            self.assertEqual(pause.PauseSwitch(store).state(), "paused")

    def test_only_known_states_can_be_written(self):
        with temp_home() as (base, home, vols):
            with self.assertRaises(ValueError):
                pause.PauseSwitch(db.Store(home, base, vols))._write("whatever")


if __name__ == "__main__":
    unittest.main()
