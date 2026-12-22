"""Step 4 component 2: dedupe, rate limit, quiet hours and live-production mode (STEP4_DESIGN
section 2). Fake channels and a fake wall clock at known local times."""
import datetime as dt
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import home_epoch  # noqa: E402
from alert_support import FakeChannels, FakeEmail, FakePush  # noqa: E402
from runtime_support import FakeClock  # noqa: E402
from test_alerts_model import CFG, Base  # noqa: E402
from jarvis_engine import alerts  # noqa: E402


def at(hour, minute=0):
    return FakeClock(home_epoch(2026, 10, 19, hour, minute))  # Jarvis's home time


class Policy(Base):
    def setUp(self):
        super().setUp()
        self.wall = at(12)
        self.email, self.push = FakeEmail(), FakePush()
        self.d = alerts.Dispatcher(self.conn, self.log, FakeChannels(email=self.email, push=self.push), CFG, wall=self.wall)

    def raise_(self, code, level="warn"):
        return alerts.raise_alert(self.conn, self.log, "svc", code, level, wall=self.wall, dedupe_min=CFG.dedupe_min)

    def deliveries(self):
        return [(r[3], r[4].split(":")[0]) for r in self.rows("deliver")]

    def test_dedupe_counts_up_instead_of_sending_again(self):
        first = self.raise_("service_restarted")
        self.d.run()
        self.wall.advance(60)
        self.assertEqual(self.raise_("service_restarted"), first)  # within 15 minutes: the same alert
        self.d.run()
        self.assertEqual(len(self.email.sent), 1)
        self.assertEqual(alerts.get(self.conn, first)["count"], 2)
        self.assertIn(("alert", "svc", "core", "dedupe", "service_restarted"), self.rows())
        self.wall.advance(16 * 60)
        second = self.raise_("service_restarted")  # after the window: a new alert, a new email
        self.assertNotEqual(second, first)
        self.d.run()
        self.assertEqual(len(self.email.sent), 2)

    def test_an_open_critical_dedupes_until_acknowledged_and_a_higher_level_is_new(self):
        warn = self.raise_("x", "warn")
        crit = self.raise_("x", "critical")  # more severe than the open warning: its own alert
        self.assertNotEqual(warn, crit)
        self.wall.advance(3 * 3600)
        self.assertEqual(self.raise_("x", "critical"), crit)  # still open hours later: counted, not repeated

    def test_warning_flood_is_aggregated_without_hourly_discard(self):
        for i in range(CFG.max_email_per_hour + 2):
            self.raise_("code%d" % i)
        res = self.d.run()
        self.assertEqual((res["sent"], res["held"]), (CFG.max_email_per_hour+2, 0))
        self.assertEqual(len(self.email.sent),1)
        self.assertIn('12 warnings',self.email.sent[0]['subject'])
        self.d.run()  # still inside the hour: nothing more, and the hold is not recorded again
        self.assertEqual(len(self.email.sent), 1)
        self.assertEqual(self.deliveries().count(("held_rate", "email")), 0)
        self.wall.advance(3601)
        self.d.run()
        self.assertEqual(len(self.email.sent), 1)
        self.raise_('meaningful_change')
        self.d.run()
        self.assertEqual(len(self.email.sent),2)

    def test_quiet_hours_hold_everything_by_default_and_wake_is_explicit(self):
        self.wall.t = at(23).t
        self.raise_("w", "warn")
        self.raise_("c", "critical")
        self.d.run()
        self.assertEqual(self.email.sent,[])
        self.assertEqual(self.push.sent,[])
        from jarvis_engine import availability
        availability.set_wake(self.conn,self.log,'svc',True,'cj_gui')
        self.d.run()
        self.assertEqual([m["subject"][:16] for m in self.email.sent], ["[Jarvis CRITICAL"])
        self.assertEqual(len(self.push.sent), 1)
        self.assertIn(("held_quiet", "email"), self.deliveries())
        self.wall.t = at(5, 29).t
        self.d.run()
        self.assertEqual(len(self.email.sent), 1)
        self.wall.t = at(5, 30).t  # quiet hours over: the warning goes
        self.d.run()
        self.assertEqual(len(self.email.sent), 2)

    def test_quiet_hours_can_be_turned_off_by_cj(self):
        self.wall.t = at(2).t
        alerts.set_setting(self.conn, self.log, "quiet_hours", False, "cj_gui")
        self.raise_("w")
        self.d.run()
        self.assertEqual(len(self.email.sent), 1)
        self.assertIn(("setting", "jarvis", "cj_gui", "quiet_hours", "off"), self.rows())

    def test_live_production_holds_non_critical_until_turned_off(self):
        alerts.set_setting(self.conn, self.log, "live_production", True, "cj_cli")
        self.raise_("w", "warn")
        self.raise_("c", "critical")
        self.d.run()
        self.assertEqual(len(self.email.sent), 1)  # only the critical one
        self.assertIn(("held_live", "email"), self.deliveries())
        alerts.set_setting(self.conn, self.log, "live_production", False, "cj_cli")
        self.d.run()
        self.assertEqual(len(self.email.sent), 2)

    def test_settings_are_cj_only(self):
        for actor in ("core", "alerts", "service", None):
            with self.subTest(actor=actor), self.assertRaises(PermissionError):
                alerts.set_setting(self.conn, self.log, "live_production", True, actor)
        with self.assertRaises(ValueError):
            alerts.set_setting(self.conn, self.log, "twilio", True, "cj_gui")
        self.assertFalse(alerts.setting(self.conn, "live_production"))
        self.assertTrue(alerts.setting(self.conn, "quiet_hours"))

    def test_quiet_window_math(self):
        self.assertTrue(alerts.in_quiet_hours(CFG, dt.datetime(2026, 1, 1, 23, 0)))
        self.assertTrue(alerts.in_quiet_hours(CFG, dt.datetime(2026, 1, 1, 3, 0)))
        self.assertFalse(alerts.in_quiet_hours(CFG, dt.datetime(2026, 1, 1, 5, 30)))
        self.assertFalse(alerts.in_quiet_hours(CFG, dt.datetime(2026, 1, 1, 22, 59)))


if __name__ == "__main__":
    unittest.main()
