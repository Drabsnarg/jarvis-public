"""Audit S4-06: a morning digest that could not go out is kept and sent later the same day.

At its daily slot the digest becomes PENDING for that local day (engine_state, so it survives a
restart). Held by live-production mode: tried again every minute and sent once the mode is off.
A send failure: tried again after 5, 10 and 20 minutes, then given up for the day (logged). It
is never sent twice in a day; a pending digest that is still unsent at midnight expires (logged)
and the next morning's digest covers that day too. Fake email, fake wall clock, a real core."""
import datetime as dt
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from alert_support import fake_channels  # noqa: E402
from engine_support import config_dict  # noqa: E402
from runtime_support import FakeClock  # noqa: E402
from test_runtime_killswitch import CoreCase  # noqa: E402
from jarvis_engine import actionlog, alerts, config, core, digest  # noqa: E402

DIGEST = {"function": "digest", "daily": "07:00", "parent": "jarvis", "effects": "alerts"}


class Pending(CoreCase):
    def services_dict(self):
        return {}

    def setUp(self):
        super().setUp()
        self.reg = self.fx.load({}, jobs={"digest": DIGEST}, job_functions=tuple(core.JOB_FUNCTIONS))
        self.wall = FakeClock(dt.datetime(2026, 10, 20, 6, 59).timestamp())
        self.ch = fake_channels()

    def core(self):
        return self.new_core(wall=self.wall, channels=self.ch, cfg=config.load(config_dict()))

    def at(self, c, seconds):
        self.wall.advance(seconds)
        self.clock.advance(1)
        c.tick()

    def codes(self, c):
        return [r["code"] for r in actionlog.rows(c.conn, limit=1000) if r["kind"] == "digest"]

    def test_held_then_released_the_same_morning_once(self):
        """codex_s4_policy_probes.py: held at 07:00, mode off at 07:01."""
        c = self.core()
        c.tick()
        alerts.set_setting(c.conn, c.alog, "live_production", True, "cj_gui")
        self.at(c, 60)
        self.assertEqual(len(self.ch.email.sent), 0)
        alerts.set_setting(c.conn, c.alog, "live_production", False, "cj_gui")
        self.at(c, 60)
        self.assertEqual(len(self.ch.email.sent), 1, "released within a minute of the mode going off")
        for _ in range(10):
            self.at(c, 600)
        self.assertEqual(len(self.ch.email.sent), 1, "never twice in a day")
        self.assertEqual(self.codes(c)[:2], ["held_live", "sent"])

    def test_a_failed_send_is_retried_with_backoff_then_given_up(self):
        c = self.core()
        self.ch.email.answer = "network_error"
        c.tick()
        self.at(c, 60)  # 07:00: first try fails
        self.assertEqual(len(self.ch.email.sent), 1)
        self.at(c, 240)
        self.assertEqual(len(self.ch.email.sent), 1, "not before 5 minutes")
        self.at(c, 60)  # 07:05
        self.assertEqual(len(self.ch.email.sent), 2)
        self.ch.email.answer = "sent"
        self.at(c, 600)  # 07:15: the third try succeeds
        self.assertEqual(len(self.ch.email.sent), 3)
        for _ in range(10):
            self.at(c, 900)
        self.assertEqual(len(self.ch.email.sent), 3)
        self.assertEqual(self.codes(c), ["network_error", "network_error", "sent"])

    def test_gives_up_after_the_last_try(self):
        c = self.core()
        self.ch.email.answer = "auth_error"
        c.tick()
        self.at(c, 60)
        for _ in range(12):
            self.at(c, 600)
        self.assertEqual(len(self.ch.email.sent), digest.MAX_TRIES)
        self.assertIn("gave_up", self.codes(c))

    def test_pending_survives_a_restart_and_is_not_sent_twice(self):
        c = self.core()
        c.tick()
        alerts.set_setting(c.conn, c.alog, "live_production", True, "cj_gui")
        self.at(c, 60)
        alerts.set_setting(c.conn, c.alog, "live_production", False, "cj_gui")
        c.shutdown()
        c2 = self.core()  # the core restarts (same data folder)
        self.at(c2, 60)
        self.assertEqual(len(self.ch.email.sent), 1)
        c2.shutdown()
        c3 = self.core()
        for _ in range(5):
            self.at(c3, 600)
        self.assertEqual(len(self.ch.email.sent), 1)

    def test_an_unsent_digest_expires_at_midnight(self):
        c = self.core()
        c.tick()
        alerts.set_setting(c.conn, c.alog, "live_production", True, "cj_gui")
        self.at(c, 60)
        self.wall.t = dt.datetime(2026, 10, 20, 23, 59, 30).timestamp()
        self.clock.advance(1)
        c.tick()
        alerts.set_setting(c.conn, c.alog, "live_production", False, "cj_gui")
        self.at(c, 60)  # 00:00:30 the next day: yesterday's digest is not sent now
        self.assertEqual(len(self.ch.email.sent), 0)
        self.assertIn("expired", self.codes(c))
        self.wall.t = dt.datetime(2026, 10, 21, 7, 0, 5).timestamp()
        self.clock.advance(1)
        c.tick()
        self.assertEqual(len(self.ch.email.sent), 1, "the next morning's digest goes as usual")


if __name__ == "__main__":
    unittest.main()
