"""Audit S4-10: the "gave up restarting" alert states the supervisor's REAL restarts and window.

The number comes from the supervisor's own record (each restart's time, kept for the service's
window) and is stored on the alert when it is raised (the alert's "tried" field), so the text is
the same after a core restart. The alert's dedupe count (how many times the same alert was
raised) is a separate fact and never shown as restarts. A real crashing fixture service, fake
clocks, no channels."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from runtime_support import wait_for  # noqa: E402
from test_runtime_killswitch import CoreCase  # noqa: E402
from jarvis_engine import alerts  # noqa: E402


class RestartText(CoreCase):
    def services_dict(self):
        return {"crash": self.fx.service("crasher", args=["--after", "0.05", "--code", "3"], max_restarts=3,
                                         window_s=1800),
                "idle": self.fx.service("sleeper", autostart=False, max_restarts=5, window_s=3600)}

    def fail_it(self, c):
        def step():
            c.tick()
            self.clock.advance(5)
            self.running(c)
            return c.sup.status()["crash"]["state"] == "failed"
        self.assertTrue(wait_for(step, 60))

    def critical(self, c, node):
        return [a for a in alerts.listing(c.conn, ("open",)) if a["level"] == "critical" and a["node"] == node][0]

    def test_a_real_crash_loop_reports_the_supervisors_restarts_and_window(self):
        c = self.new_core()
        self.fail_it(c)
        a = self.critical(c, "crash")
        self.assertEqual(c.sup.nodes["crash"].restarts, 3)
        body = alerts.render(a).body
        self.assertIn("Jarvis restarted it 3 times in the last 30 minutes", body)
        self.assertEqual(a["tried"], "restarts=3,window_s=1800")

    def test_the_audit_case_uses_the_supervisor_record_not_the_alert_count(self):
        """codex_s4_restart_text_probe.py: recorded restarts 5, a newly raised alert (count 1)."""
        c = self.new_core()
        node = c.sup.nodes["idle"]
        now = self.clock()
        node.restarts = 5
        node.restart_times = [now - 600, now - 400, now - 300, now - 100, now - 10]
        c._on_failed("idle", "max_restarts")
        a = self.critical(c, "idle")
        self.assertEqual(a["count"], 1)
        self.assertIn("Jarvis restarted it 5 times in the last 60 minutes", alerts.render(a).body)

    def test_restarts_outside_the_window_are_not_counted(self):
        c = self.new_core()
        node = c.sup.nodes["idle"]
        now = self.clock()
        node.restart_times = [now - 7200, now - 5000, now - 30]
        c._on_failed("idle", "max_restarts")
        self.assertIn("restarted it 1 time in the last 60 minutes", alerts.render(self.critical(c, "idle")).body)

    def test_the_dedupe_count_is_shown_separately(self):
        c = self.new_core()
        node = c.sup.nodes["idle"]
        node.restart_times = [self.clock() - 5, self.clock() - 1]
        c._on_failed("idle", "max_restarts")
        c._on_failed("idle", "max_restarts")  # the same alert again: deduplicated, count 2
        a = self.critical(c, "idle")
        self.assertEqual(a["count"], 2)
        body = alerts.render(a).body
        self.assertIn("restarted it 2 times in the last 60 minutes", body)
        self.assertIn("(this alert was raised 2 times", body)

    def test_an_old_alert_without_the_record_makes_no_number_up(self):
        body = alerts.render({"id": 1, "ts": "2026-10-20T12:00:00+00:00", "node": "svc", "code": "max_restarts",
                              "level": "critical", "count": 4, "last_ts": None, "tried": ""}).body
        self.assertIn("Jarvis restarted it several times, waiting longer each time, then stopped trying.", body)
        self.assertNotIn("4 times within", body)


if __name__ == "__main__":
    unittest.main()
