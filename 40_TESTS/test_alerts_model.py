"""Step 4 component 1: the alert model and router (STEP4_DESIGN section 2).

Fake channels only; temp data roots; no network (an audit hook refuses sockets)."""
import sqlite3
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from alert_support import FakeChannels, FakeEmail, FakePush  # noqa: E402
from engine_support import config_dict, forbid_network_and_spawn, temp_home  # noqa: E402
from jarvis_engine import actionlog, alerts, config, db, registry, wrapper  # noqa: E402

CFG = config.load(config_dict()).alerts
NOON = __import__("datetime").datetime(2026, 10, 19, 12, 0).timestamp  # outside quiet hours


class Base(unittest.TestCase):
    def setUp(self):
        self._home = temp_home()
        base, home, vols = self._home.__enter__()
        self.addCleanup(self._home.__exit__, None, None, None)  # each part is undone even if a later one fails
        self._conn = db.Store(home, base, vols).connect()
        self.conn = self._conn.__enter__()
        self.addCleanup(self._conn.__exit__, None, None, None)
        self.log = actionlog.ActionLog(self.conn, ["svc", "self-check"])
        self._iso = forbid_network_and_spawn()
        self._iso.__enter__()
        self.addCleanup(self._iso.__exit__, None, None, None)

    def rows(self, kind=None):
        return [(r["kind"], r["node"], r["actor"], r["code"], r["detail"]) for r in actionlog.rows(self.conn, limit=1000)
                if kind is None or r["kind"] == kind]


class Migration(unittest.TestCase):
    def test_v4_rows_and_ids_survive_and_the_log_stays_append_only(self):
        c = sqlite3.connect(":memory:", isolation_level=None)
        c.execute("PRAGMA recursive_triggers=ON")
        with mock.patch.object(db, "MIGRATIONS", db.MIGRATIONS[:4]), mock.patch.object(db, "SCHEMA_VERSION", 4):
            db.migrate(c)
        c.execute("INSERT INTO action_log (id, ts, kind, node, actor, code) VALUES (7, 't1', 'start', 'svc', 'core', 'a')")
        c.execute("INSERT INTO action_log (id, ts, kind, node, actor, code) VALUES (9, 't2', 'exit', 'svc', 'supervisor', 'b')")
        c.execute("INSERT INTO alert (ts, node, code, level) VALUES ('t3', 'svc', 'max_restarts', 'critical')")
        before = c.execute("SELECT * FROM action_log ORDER BY id").fetchall()
        with mock.patch.object(db, "MIGRATIONS", db.MIGRATIONS[:5]), mock.patch.object(db, "SCHEMA_VERSION", 5):
            self.assertEqual(db.migrate(c), 5)
        c.execute("INSERT INTO alert_delivery (ts, alert_id, channel, outcome) VALUES ('t', 1, 'email', 'failed')")
        self.assertEqual(c.execute("SELECT * FROM action_log ORDER BY id").fetchall(), before)
        self.assertEqual(c.execute("SELECT state, count, escalations FROM alert").fetchall(), [("open", 1, 0)])
        for sql in ("UPDATE action_log SET code = 'x'", "DELETE FROM action_log",
                    "INSERT OR REPLACE INTO action_log (id, ts, kind, node, actor) VALUES (7, 't', 'start', 'svc', 'core')",
                    "UPDATE alert_delivery SET outcome = 'sent'",
                    "INSERT INTO action_log (ts, kind, node, actor) VALUES ('t', 'deliver', 'svc', 'nobody')"):
            with self.subTest(sql=sql), self.assertRaises(sqlite3.DatabaseError):
                c.execute(sql)
        c.execute("INSERT INTO action_log (ts, kind, node, actor) VALUES ('t', 'deliver', 'svc', 'alerts')")  # new kinds
        c.execute("INSERT INTO action_log (ts, kind, node, actor) VALUES ('t', 'ack', 'svc', 'cj_phone')")


class Config(unittest.TestCase):
    def test_defaults_and_refusals(self):
        self.assertEqual((CFG.escalate_min, CFG.max_repeats, CFG.dedupe_min, CFG.quiet_start, CFG.quiet_end),
                         (15, 8, 15, "23:00", "05:30"))
        self.assertFalse(CFG.twilio_enabled)
        shipped = config.load().alerts
        self.assertEqual(shipped.ntfy_server, "https://ntfy.sh")
        for bad in ({"twilio_enabled": True}, {"ntfy_server": "http://ntfy.sh"}, {"ntfy_server": "https://x/topic"},
                    {"gui_url": "http://example.com/"}, {"quiet_hours": {"start": "25:00", "end": "07:00"}},
                    {"escalate_min": 0}, {"recipient": "someone@else"}, {"smtp_host": "smtp.gmail.com;rm"}):
            with self.subTest(bad=bad), self.assertRaises(config.ConfigError):
                config.load(dict(config_dict(), alerts=bad))

    def test_registry_job_effects(self):
        from jarvis_engine import core
        reg = registry.load(job_functions=tuple(core.JOB_FUNCTIONS))
        job = reg.entries["alert-dispatch"]
        self.assertEqual((job.effects, job.every_s, job.runs_while_paused), ("alerts", 30, False))


class Model(Base):
    def test_raise_render_and_route(self):
        i = self.log.raise_alert("svc", "max_restarts", "critical")
        a = alerts.get(self.conn, i)
        self.assertEqual((a["key"], a["state"], a["count"]), ("svc:max_restarts", "open", 1))
        self.assertIn(("alert", "svc", "core", "max_restarts", "critical"), self.rows())
        m = alerts.render(a, CFG.gui_url)
        for part in ("What broke:", "When:", "What Jarvis tried:", "Your one action:", "Log: http://127.0.0.1:8765/",
                     "resume --service svc", "Alert %d" % i):
            self.assertIn(part, m.body)
        self.assertTrue(m.subject.startswith("[Jarvis CRITICAL] "))
        self.assertEqual(m.priority, 5)
        g = alerts.render(dict(a, code="weird_code", level="warn"), CFG.gui_url)
        self.assertIn("weird_code", g.body)
        self.assertEqual(alerts.ROUTES, {"info": (), "warn": ("email",), "critical": ("push", "email")})
        with self.assertRaises(ValueError):
            self.log.raise_alert("svc", "x", "sms")

    def test_each_level_goes_to_its_channels_once(self):
        email, push = FakeEmail(), FakePush()
        ids = {lvl: self.log.raise_alert("svc", "c_" + lvl, lvl) for lvl in ("info", "warn", "critical")}
        d = alerts.Dispatcher(self.conn, self.log, FakeChannels(email=email, push=push), CFG, wall=NOON)
        self.assertEqual(d.run(), {"sent": 3, "failed": 0, "held": 0, "stopped": ""})
        self.assertEqual([m["subject"].split("] ")[0] for m in email.sent], ["[Jarvis WARN", "[Jarvis CRITICAL"])
        self.assertEqual([m["priority"] for m in push.sent], [5])
        self.assertEqual(d.run(), {"sent": 0, "failed": 0, "held": 0, "stopped": ""})  # nothing is sent twice
        states = {lvl: alerts.get(self.conn, i)["state"] for lvl, i in ids.items()}
        self.assertEqual(states, {"info": "open", "warn": "closed", "critical": "open"})  # info waits for the digest
        delivered = [(r[3], r[4].split(":")[0]) for r in self.rows("deliver")]
        self.assertEqual(sorted(delivered), [("sent", "email"), ("sent", "email"), ("sent", "push")])
        n = self.conn.execute("SELECT COUNT(*) FROM alert_delivery WHERE outcome = 'sent'").fetchone()[0]
        self.assertEqual(n, 3)

    def test_template_first_sends_with_every_provider_down(self):
        def down(*a, **k):
            raise AssertionError("an alert must never need a model")
        email = FakeEmail()
        self.log.raise_alert("svc", "max_restarts", "critical")
        with mock.patch.object(wrapper, "call", down):
            alerts.Dispatcher(self.conn, self.log, FakeChannels(email=email, push=FakePush()), CFG, wall=NOON).run()
        self.assertEqual(len(email.sent), 1)

    def test_a_failed_channel_is_recorded_and_tried_again_after_retry_min(self):
        email = FakeEmail(answer="network_error")
        self.log.raise_alert("svc", "c", "warn")
        wall = [NOON()]
        d = alerts.Dispatcher(self.conn, self.log, FakeChannels(email=email), CFG, wall=lambda: wall[0])
        self.assertEqual(d.run(), {"sent": 0, "failed": 1, "held": 0, "stopped": ""})
        email.answer = "sent"
        self.assertEqual(d.run(), {"sent": 0, "failed": 0, "held": 0, "stopped": ""})  # S4-04: not every pass
        wall[0] += CFG.retry_min * 60
        self.assertEqual(d.run(), {"sent": 1, "failed": 0, "held": 0, "stopped": ""})
        self.assertEqual([r[3] for r in self.rows("deliver")], ["network_error", "sent"])

    def test_no_channels_wired_sends_nothing(self):
        class Core:
            channels, conn, alog, cfg, wall = None, self.conn, self.log, config.load(config_dict()), None
        self.assertEqual(alerts.dispatch_job(Core())["code"], "no_channels")


if __name__ == "__main__":
    unittest.main()
