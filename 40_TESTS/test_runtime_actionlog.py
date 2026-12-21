"""Step 3 component 5: the action log (STEP3_DESIGN section 5; D15).

Append-only by trigger; fixed and validated labels only; and a real core run on a temp data root
records every start, exit, restart, refusal, pause, resume, stop and failure, plus an alert
record that Step 4 may not send while paused."""
import os
import signal
import sqlite3
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import temp_home  # noqa: E402
from test_runtime_killswitch import CoreCase  # noqa: E402
from runtime_support import wait_for  # noqa: E402
from jarvis_engine import actionlog, control, db  # noqa: E402


class Table(unittest.TestCase):
    def test_append_only_and_labels(self):
        with temp_home() as (base, home, vols), db.Store(home, base, vols).connect() as conn:
            log = actionlog.ActionLog(conn, ["svc"])
            i = log.write("start", "svc", "core", code="start", detail="pid=12", count=1)
            for sql in ("UPDATE action_log SET code = 'x' WHERE id = %d" % i, "DELETE FROM action_log WHERE id = %d" % i,
                        "DELETE FROM action_log"):
                with self.subTest(sql=sql), self.assertRaisesRegex(sqlite3.DatabaseError, "append-only"):
                    conn.execute(sql)
            log.write("refuse", "who knows", "somebody", code="has space", detail="<script>", exit_code="3",
                      duration_ms=True, count=2 ** 70)
            row = actionlog.rows(conn)[-1]
            self.assertEqual((row["node"], row["actor"], row["code"], row["detail"]), ("unknown", "invalid", "invalid", "invalid"))
            self.assertEqual((row["exit_code"], row["duration_ms"], row["count"]), (None, None, None))
            with self.assertRaises(ValueError):
                log.write("format_disk", "svc", "core")
            with self.assertRaises(sqlite3.IntegrityError):  # the schema refuses an unknown kind or actor too
                conn.execute("INSERT INTO action_log (ts, kind, node, actor) VALUES ('t', 'format_disk', 'svc', 'core')")
            with self.assertRaises(sqlite3.IntegrityError):
                conn.execute("INSERT INTO action_log (ts, kind, node, actor) VALUES ('t', 'start', 'svc', 'hacker')")
            self.assertEqual([r["id"] for r in actionlog.rows(conn, after=i)], [i + 1])
            self.assertEqual(actionlog.last_id(conn), i + 1)

    def test_replace_and_upsert_cannot_overwrite_a_row(self):
        """Audit S3-3 (70_LOGS/audit_step3_log_probe.py): conflict resolution must not replace a row."""
        with temp_home() as (base, home, vols), db.Store(home, base, vols).connect() as conn:
            self.assertEqual(conn.execute("PRAGMA recursive_triggers").fetchone()[0], 1)
            log = actionlog.ActionLog(conn, ["svc"])
            i = log.write("start", "svc", "core", code="original")
            before = actionlog.rows(conn)
            cols = "(id, ts, kind, node, actor, code) VALUES (?, 'replacement', 'start', 'svc', 'core', 'overwritten')"
            for sql in ("INSERT OR REPLACE INTO action_log " + cols, "REPLACE INTO action_log " + cols,
                        "INSERT INTO action_log " + cols + " ON CONFLICT(id) DO UPDATE SET code = 'upserted'",
                        "INSERT INTO action_log " + cols + " ON CONFLICT DO NOTHING"):
                with self.subTest(sql=sql.split(" (")[0]), self.assertRaisesRegex(sqlite3.DatabaseError, "append-only"):
                    conn.execute(sql, (i,))
            self.assertEqual(actionlog.rows(conn), before)
            log.write("stop", "svc", "core")  # new rows still append
            self.assertEqual(len(actionlog.rows(conn)), 2)

    def test_alerts_are_held_while_paused(self):
        with temp_home() as (base, home, vols), db.Store(home, base, vols).connect() as conn:
            log = actionlog.ActionLog(conn, ["svc"])
            log.raise_alert("svc", "max_restarts")
            self.assertEqual([a["code"] for a in actionlog.deliverable_alerts(conn)], ["max_restarts"])
            control.pause(conn, "all", "cj_cli", ["svc"], log=log)
            self.assertEqual(actionlog.deliverable_alerts(conn), [])  # D21: the kill switch stops grant (b)
            control.resume(conn, "all", "cj_cli", ["svc"], log=log)
            self.assertEqual(len(actionlog.deliverable_alerts(conn)), 1)
            self.assertEqual([r["kind"] for r in actionlog.rows(conn)], ["alert", "pause", "resume"])


class CoreRecordsEverything(CoreCase):
    def services_dict(self):
        return {"svc": self.fx.service("sleeper", max_restarts=1)}

    def db_rows(self):
        with self.cj() as conn:
            return [(r["kind"], r["node"], r["actor"], r["code"]) for r in actionlog.rows(conn, limit=1000)]

    def test_a_core_run_is_logged(self):
        c = self.new_core()
        for _ in range(2):  # kill twice: one restart, then failed
            pid = c.sup.status()["svc"]["pid"]
            self.pids.add(pid)
            os.kill(pid, signal.SIGTERM)
            self.assertTrue(wait_for(lambda: (c.tick(), c.sup.status()["svc"]["state"] in ("backoff", "failed"))[1]))
            self.clock.advance(5)
            c.tick()
        self.assertEqual(c.sup.status()["svc"]["state"], "failed")
        with self.cj() as conn:
            log = actionlog.ActionLog(conn, c.names)
            control.resume(conn, "svc", "cj_cli", c.names, log=log)
        c.tick()
        self.pids.add(c.sup.status()["svc"]["pid"])
        with self.cj() as conn:
            control.pause(conn, "all", "cj_gui", c.names, log=actionlog.ActionLog(conn, c.names))
        c.tick()
        c.shutdown()
        got = self.db_rows()
        want = [("core_start", "jarvis", "core", "running"), ("start", "svc", "core", "core_start"),
                ("exit", "svc", "supervisor", "exited"), ("alert", "svc", "core", "service_restarted"),
                ("restart", "svc", "supervisor", "after_exit"),
                ("exit", "svc", "supervisor", "exited"), ("failed", "svc", "supervisor", "max_restarts"),
                ("alert", "svc", "core", "max_restarts"), ("task", "svc", "core", "proposed_fix"),
                ("resume", "svc", "cj_cli", "requested"), ("task", "svc", "core", "closed"),
                ("start", "svc", "core", "after_resume"), ("pause", "jarvis", "cj_gui", "requested"),
                ("stop", "svc", "core", "paused"), ("core_stop", "jarvis", "core", "")]
        self.assertEqual(got, want)
        with self.cj() as conn:
            self.assertEqual(conn.execute("SELECT node, code, level, delivered FROM alert").fetchall(),
                             [("svc", "service_restarted", "warn", 0), ("svc", "max_restarts", "critical", 0)])
            st = actionlog.stats(conn, "svc")
            self.assertEqual((st["starts"], st["restarts"], st["exits"]), (2, 1, 2))


if __name__ == "__main__":
    unittest.main()
