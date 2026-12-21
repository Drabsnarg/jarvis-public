"""Step 4 component 3: escalation and acknowledgement (STEP4_DESIGN section 2).

A CRITICAL alert is pushed again every escalate_min until acknowledged (at most max_repeats);
acknowledging from the GUI or from the phone's ntfy button stops it. Fake channels, fake clock."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from alert_support import FakeChannels, FakeEmail, FakePush  # noqa: E402
from test_alerts_model import CFG, Base  # noqa: E402
from test_alerts_policy import at  # noqa: E402
from jarvis_engine import actionlog, alerts  # noqa: E402


class Escalation(Base):
    def setUp(self):
        super().setUp()
        self.wall = at(12)
        self.email, self.push = FakeEmail(), FakePush()
        self.d = alerts.Dispatcher(self.conn, self.log, FakeChannels(email=self.email, push=self.push), CFG, wall=self.wall)
        self.id = alerts.raise_alert(self.conn, self.log, "svc", "max_restarts", "critical", wall=self.wall)
        self.d.run()

    def minutes(self, m):
        self.wall.advance(m * 60)
        self.d.run()

    def test_repeats_every_interval_until_the_limit(self):
        self.assertEqual((len(self.push.sent), len(self.email.sent)), (1, 1))
        self.minutes(CFG.escalate_min - 1)
        self.assertEqual(len(self.push.sent), 1)
        self.minutes(1)
        self.assertEqual(len(self.push.sent), 2)
        for _ in range(CFG.max_repeats + 3):
            self.minutes(CFG.escalate_min)
        self.assertEqual(len(self.push.sent), 1 + CFG.max_repeats)
        self.assertEqual(len(self.email.sent), 1)  # escalation is push only
        esc = [r for r in self.rows("escalate")]
        self.assertEqual(len(esc), CFG.max_repeats)
        self.assertEqual(alerts.get(self.conn, self.id)["state"], "open")

    def test_gui_acknowledge_stops_escalation(self):
        self.minutes(CFG.escalate_min)
        self.assertTrue(alerts.ack(self.conn, self.log, self.id, "cj_gui"))
        for _ in range(4):
            self.minutes(CFG.escalate_min)
        self.assertEqual(len(self.push.sent), 2)
        a = alerts.get(self.conn, self.id)
        self.assertEqual((a["state"], a["acked_by"]), ("acked", "cj_gui"))
        self.assertIn(("ack", "svc", "cj_gui", "acked", "level=critical"), self.rows())
        self.assertFalse(alerts.ack(self.conn, self.log, self.id, "cj_gui"))  # already acknowledged
        self.assertIn(("ack", "svc", "cj_gui", "already_acked", ""), self.rows())

    def test_phone_acknowledge_with_the_pushed_token(self):
        first = self.push.sent[0]["ack"]
        self.assertEqual(first["id"], self.id)
        self.minutes(CFG.escalate_min)  # a second push with a new token
        second = self.push.sent[1]["ack"]
        self.assertNotEqual(first["token"], second["token"])
        stored = alerts.get(self.conn, self.id)["ack_hash"]
        self.assertNotIn(first["token"], stored)  # only hashes are kept
        self.push.acks.append({"id": "m1", "message": "ack %d %s" % (self.id, first["token"])})  # the older button
        self.minutes(1)
        self.assertEqual(alerts.get(self.conn, self.id)["acked_by"], "cj_phone")
        for _ in range(3):
            self.minutes(CFG.escalate_min)
        self.assertEqual(len(self.push.sent), 2)
        with self.cj_conn() as c:
            self.assertEqual(c.execute("SELECT value FROM engine_state WHERE key = 'alerts:ack_since'").fetchone()[0], "m1")

    def test_a_wrong_token_or_text_is_refused_and_escalation_goes_on(self):
        self.push.acks += [{"id": "m1", "message": "ack %d %s" % (self.id, "x" * 32)},
                           {"id": "m2", "message": "please stop secret-words-here"},
                           {"id": "m3", "message": "ack 999 %s" % ("y" * 32)}]
        self.minutes(CFG.escalate_min)
        self.assertEqual(alerts.get(self.conn, self.id)["state"], "open")
        self.assertEqual(len(self.push.sent), 2)
        acks = [(r[2], r[3]) for r in self.rows("ack")]
        self.assertEqual(acks, [("cj_phone", "refused_token"), ("cj_phone", "refused_format"),
                                ("cj_phone", "refused_unknown")])
        self.assertNotIn("secret-words", str(actionlog.rows(self.conn, limit=1000)))

    def test_only_cj_acknowledges(self):
        for actor in ("core", "alerts", "service", "cj"):
            with self.subTest(actor=actor), self.assertRaises(PermissionError):
                alerts.ack(self.conn, self.log, self.id, actor)

    def cj_conn(self):
        import contextlib
        return contextlib.nullcontext(self.conn)


class PartialOutage(Base):
    """Audit S4-04 (codex_s4_probes.py): push works, email always fails. Each channel keeps its own
    schedule: the push repeats every escalate_min until acknowledged; the email is retried every
    retry_min on its own, and never more often."""

    def setUp(self):
        super().setUp()
        self.wall = at(12)
        self.email, self.push = FakeEmail(answer="auth_error"), FakePush()
        self.d = alerts.Dispatcher(self.conn, self.log, FakeChannels(email=self.email, push=self.push), CFG, wall=self.wall)
        self.id = alerts.raise_alert(self.conn, self.log, "svc", "max_restarts", "critical", wall=self.wall)

    def test_push_keeps_repeating_while_email_keeps_failing(self):
        self.d.run()
        self.assertEqual((len(self.push.sent), len(self.email.sent)), (1, 1))
        for _ in range(4):  # four passes, each more than 15 minutes apart (the audit's probe)
            self.wall.advance(901)
            self.d.run()
        self.assertEqual(len(self.push.sent), 5, "the working push repeats on its own schedule")
        self.assertEqual(alerts.get(self.conn, self.id)["escalations"], 4)
        self.assertEqual(len(self.email.sent), 5, "the failing email is retried on its own schedule")

    def test_email_retries_every_retry_min_and_not_every_pass(self):
        self.d.run()
        for _ in range(9):  # 30-second passes for 4.5 minutes: no email retry yet
            self.wall.advance(30)
            self.d.run()
        self.assertEqual(len(self.email.sent), 1)
        self.wall.advance(CFG.retry_min * 60 - 270)
        self.d.run()
        self.assertEqual(len(self.email.sent), 2)
        self.assertEqual(len(self.push.sent), 1, "no push repeat before escalate_min")

    def test_ack_stops_the_push_and_the_email_retry(self):
        self.d.run()
        alerts.ack(self.conn, self.log, self.id, "cj_gui")
        for _ in range(4):
            self.wall.advance(901)
            self.d.run()
        self.assertEqual((len(self.push.sent), len(self.email.sent)), (1, 1))

    def test_push_down_and_email_working_retries_the_push(self):
        self.email.answer, self.push.answer = "sent", "network_error"
        self.d.run()
        self.wall.advance(CFG.retry_min * 60)
        self.push.answer = "sent"
        self.d.run()
        self.assertEqual((len(self.push.sent), len(self.email.sent)), (2, 1))
        self.wall.advance(CFG.escalate_min * 60)
        self.d.run()
        self.assertEqual(len(self.push.sent), 3)


if __name__ == "__main__":
    unittest.main()
