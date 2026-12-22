"""Step 4 end-to-end acceptance (STEP4_DESIGN section 12; D24 Step 4 items 2, 3 and 4), with fakes.

A real core on a temp data root runs a real fixture service and the shipped Step 4 jobs
(self-check, heartbeat, alert-dispatch). The service is killed from outside (os.kill, what
`taskkill /F` does). Fake channels record every email, push and heartbeat; fake clocks drive time.

1. One kill: exit logged, restart, exactly ONE alert email (D24 item 2).
2. Killed until its restart limit: a CRITICAL alert gives a fake push and a fake email with the
   template text; it is pushed again until acknowledged; acknowledging stops it; the action log
   records each step; then a failing self-check stops the heartbeat (D24 items 3 and 4)."""
import datetime as dt
import os
import signal
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import home_epoch  # noqa: E402
from alert_support import fake_channels  # noqa: E402
from runtime_support import FakeClock, wait_for  # noqa: E402
from test_heartbeat import job_dict  # noqa: E402
from test_runtime_killswitch import CoreCase  # noqa: E402
from jarvis_engine import actionlog, alerts, core, selfcheck  # noqa: E402

JOBS = ("self-check", "heartbeat", "alert-dispatch")


class EndToEnd(CoreCase):
    def services_dict(self):
        return {"svc": self.fx.service("sleeper", max_restarts=2, window_s=3600)}

    def setUp(self):
        super().setUp()
        self.reg = self.fx.load(self.services_dict(), jobs={n: job_dict(n) for n in JOBS},
                                job_functions=tuple(core.JOB_FUNCTIONS))
        self.wall = FakeClock(home_epoch(2026, 10, 19, 12, 0))  # outside quiet hours
        self.ch = fake_channels()

    def advance(self, c, seconds):
        """Wall time jumps; the core's own tick clock moves at most 5 s, as a 1 s loop's would
        between two ticks (a bigger gap is a stalled loop to the self-check)."""
        self.wall.advance(seconds)
        self.clock.advance(min(seconds, 5))
        c.tick()
        self.running(c)

    def kill(self, c):
        pid = c.sup.status()["svc"]["pid"]
        self.pids.add(pid)
        os.kill(pid, signal.SIGTERM)
        self.assertTrue(wait_for(lambda: (c.tick(), c.sup.status()["svc"]["state"] in ("backoff", "failed"))[1], 30))

    def log(self, c, kinds):
        return [(r["kind"], r["code"]) for r in actionlog.rows(c.conn, limit=5000) if r["kind"] in kinds]

    def test_one_kill_gives_exit_restart_and_exactly_one_email(self):
        c = self.new_core(wall=self.wall, channels=self.ch)
        self.running(c)
        c.tick()
        self.kill(c)
        self.advance(c, 5)  # backoff over: restarted
        self.assertEqual(c.sup.status()["svc"]["state"], "running")
        for _ in range(4):
            self.advance(c, 30)  # the dispatcher runs several times
        self.assertEqual(len(self.ch.email.sent), 1)
        self.assertEqual(self.ch.push.sent, [])  # a single restart is a warning, not urgent
        m = self.ch.email.sent[0]
        self.assertTrue(m["subject"].startswith('[Jarvis WARN] The helper "svc" stopped unexpectedly and was restarted'))
        for part in ("What broke:", "When:", "What Jarvis tried:", "Your one action:", "Log: http://127.0.0.1:8765/"):
            self.assertIn(part, m["body"])
        got = self.log(c, ("exit", "restart", "alert", "deliver"))
        self.assertEqual(got[:4], [("exit", "exited"), ("alert", "service_restarted"), ("restart", "after_exit"),
                                   ("deliver", "sent")])

    def test_kill_to_failed_critical_escalation_ack_and_heartbeat(self):
        c = self.new_core(wall=self.wall, channels=self.ch)
        self.running(c)
        c.tick()
        self.assertEqual(self.ch.heartbeat.pings, ["OK"])
        for _ in range(3):  # max_restarts=2: the third exit in the hour marks it failed
            self.kill(c)
            self.advance(c, 5)
        self.assertEqual(c.sup.status()["svc"]["state"], "failed")
        self.advance(c, 30)
        crit = [a for a in alerts.listing(c.conn, ("open",)) if a["level"] == "critical"]
        self.assertEqual([(a["node"], a["code"]) for a in crit], [("svc", "max_restarts")])
        self.assertEqual(len(self.ch.push.sent), 1)
        p = self.ch.push.sent[0]
        self.assertEqual(p["priority"], 5)
        self.assertTrue(p["title"].startswith('Jarvis CRITICAL: The helper "svc" stopped and Jarvis gave up restarting it'))
        self.assertEqual(p["ack"]["id"], crit[0]["id"])
        urgent = [m for m in self.ch.email.sent if m["subject"].startswith("[Jarvis CRITICAL]")]
        self.assertEqual(len(urgent), 1)
        self.assertIn(alerts.cli_command("resume --service svc"), urgent[0]["body"])
        self.assertEqual(len([m for m in self.ch.email.sent if m["subject"].startswith("[Jarvis WARN]")]), 1)  # deduped
        self.advance(c, 15 * 60)  # not acknowledged: pushed again
        self.assertEqual(len(self.ch.push.sent), 2)
        self.ch.push.acks.append({"id": "m1", "message": "ack %d %s" % (crit[0]["id"], p["ack"]["token"])})
        self.advance(c, 30)  # the phone's button is read
        self.assertEqual(alerts.get(c.conn, crit[0]["id"])["acked_by"], "cj_phone")
        for _ in range(3):
            self.advance(c, 15 * 60)
        self.assertEqual(len(self.ch.push.sent), 2)  # acknowledged: no more pushes
        steps = self.log(c, ("exit", "restart", "failed", "alert", "task", "deliver", "escalate", "ack"))
        for want in (("failed", "max_restarts"), ("alert", "max_restarts"), ("task", "proposed_fix"),
                     ("deliver", "sent"), ("escalate", "push_again"), ("ack", "acked")):
            self.assertIn(want, steps)
        self.assertLess(steps.index(("failed", "max_restarts")), steps.index(("escalate", "push_again")))
        self.assertLess(steps.index(("escalate", "push_again")), steps.index(("ack", "acked")))
        beats = len(self.ch.heartbeat.pings)
        self.assertGreater(beats, 1)
        with mock.patch.object(selfcheck, "db_ok", lambda conn: False):  # the self-check now fails
            for _ in range(3):
                self.advance(c, 300)
        self.assertEqual(len(self.ch.heartbeat.pings), beats)  # D21 case 4: the heartbeat stopped
        self.assertEqual(self.log(c, ("heartbeat",))[-1], ("heartbeat", "withheld"))


if __name__ == "__main__":
    unittest.main()
