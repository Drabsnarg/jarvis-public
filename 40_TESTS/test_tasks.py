"""Step 4 component 8: the proposed-fix task (D23; STEP4_DESIGN section 6). A real core and a real
crashing fixture service on a temp data root."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from runtime_support import wait_for  # noqa: E402
from test_digest import jargon  # noqa: E402
from test_runtime_killswitch import CoreCase  # noqa: E402
from jarvis_engine import actionlog, alerts, control, tasks  # noqa: E402


class Counts:
    def after_resume(self, c, node):
        return sum(1 for r in c.recorded if r["node"] == node and r["kind"] == "start" and r.get("code") == "after_resume")

    def closed_rows(self, node):
        with self.cj() as conn:
            return [r["count"] for r in actionlog.rows(conn, limit=1000)
                    if r["kind"] == "task" and r["code"] == "closed" and r["node"] == node]


class ProposedFix(Counts, CoreCase):
    def services_dict(self):
        return {"crash": self.fx.service("crasher", args=["--after", "0.05", "--code", "3"], max_restarts=1)}

    def fail_it(self, c):
        self.running(c)

        def step():
            c.tick()
            self.clock.advance(5)
            self.running(c)
            return c.sup.status()["crash"]["state"] == "failed"
        self.assertTrue(wait_for(step, 30))

    def test_a_failed_helper_writes_one_template_task_and_resume_closes_it(self):
        c = self.new_core()
        self.fail_it(c)
        with self.cj() as conn:
            open_ = tasks.open_tasks(conn)
            self.assertEqual(len(open_), 1)
            t = open_[0]
            self.assertEqual((t["node"], t["kind"], t["title"]), ("crash", "proposed_fix",
                                                                   'The helper "crash" stopped after too many restarts'))
            body = t["body"]
            for part in ("What failed:", "When:", "Its last log lines:", "stopped unexpectedly (exit code 3)",
                         "restarted after a short wait", "Obvious next step:",
                         alerts.cli_command("resume --service crash"), "Jarvis has not changed anything itself."):
                self.assertIn(part, body)
            self.assertEqual(jargon(t["title"] + body), [])
            crit = [a for a in alerts.listing(conn, ("open",)) if a["level"] == "critical"]
            self.assertEqual([(a["node"], a["code"], a["id"]) for a in crit], [("crash", "max_restarts", t["alert_id"])])
            rows = [(r["kind"], r["code"], r["count"]) for r in actionlog.rows(conn, limit=1000) if r["kind"] == "task"]
            self.assertEqual(rows, [("task", "proposed_fix", t["id"])])
            control.resume(conn, "crash", "cj_cli", c.names)
        starts = self.after_resume(c, "crash")
        c.tick()
        with self.cj() as conn:
            self.assertEqual(tasks.open_tasks(conn), [])
            self.assertIn(("task", "closed"), [(r["kind"], r["code"]) for r in actionlog.rows(conn, limit=1000)])
        self.running(c)
        for _ in range(3):  # audit A1-03: closed exactly once, one start for the resume
            c.tick()
        self.assertEqual(self.closed_rows("crash"), [t["id"]])
        self.assertEqual(self.after_resume(c, "crash"), starts + 1)


class ResumeClosesTheTaskOnce(Counts, CoreCase):
    """Audit A1-03: CJ's explicit resume of a node closes that node's open suggested-fix task once,
    logged, whatever state the process is in, and starts nothing more than that state needs: a
    healthy running process is left alone, and nothing goes out (no alert, no delivery)."""

    def services_dict(self):
        return {"plain": self.fx.service("sleeper")}

    def task_for(self, c, node):
        with self.cj() as conn:
            return tasks.propose_fix(conn, actionlog.ActionLog(conn, c.tree.nodes()), node)

    def outbound_state(self):
        with self.cj() as conn:
            return (conn.execute("SELECT COUNT(*) FROM alert").fetchone()[0],
                    conn.execute("SELECT COUNT(*) FROM alert_delivery").fetchone()[0])

    def resume(self, c, node):
        with self.cj() as conn:
            control.resume(conn, node, "cj_cli", c.names, log=actionlog.ActionLog(conn, c.tree.nodes()))

    def test_running_process(self):
        c = self.new_core()
        self.assertEqual(self.running(c), {"plain"})
        pid = c.sup.status()["plain"]["pid"]
        tid = self.task_for(c, "plain")
        before = (len(c.recorded), self.outbound_state())
        self.resume(c, "plain")
        for _ in range(4):
            self.clock.advance(1)
            c.tick()
        with self.cj() as conn:
            self.assertEqual(tasks.open_tasks(conn), [])
        self.assertEqual(self.closed_rows("plain"), [tid])
        self.assertEqual(c.sup.status()["plain"]["pid"], pid, "a healthy process is not restarted")
        new = [(r["kind"], r.get("code")) for r in list(c.recorded)[before[0]:] if r["node"] == "plain"]
        self.assertEqual([k for k in new if k[0] in ("start", "restart", "stop", "exit")], [])
        self.assertEqual(self.outbound_state(), before[1])

    def test_paused_process(self):
        c = self.new_core()
        with self.cj() as conn:
            control.pause(conn, "plain", "cj_cli", c.names)
        c.tick()
        self.assertEqual(self.running(c), set())
        tid = self.task_for(c, "plain")
        out = self.outbound_state()
        self.resume(c, "plain")
        for _ in range(4):
            self.clock.advance(1)
            c.tick()
        self.assertEqual(self.running(c), {"plain"})
        self.assertEqual(self.closed_rows("plain"), [tid])
        self.assertEqual(self.after_resume(c, "plain"), 1)
        self.assertEqual(self.outbound_state(), out)

    def test_a_second_resume_closes_nothing_more(self):
        c = self.new_core()
        tid = self.task_for(c, "plain")
        for _ in range(2):
            self.resume(c, "plain")
            c.tick()
            c.tick()
        self.assertEqual(self.closed_rows("plain"), [tid])
        tid2 = self.task_for(c, "plain")  # a NEW task is closed only by a NEW resume
        c.tick()
        self.assertEqual(self.closed_rows("plain"), [tid])
        self.resume(c, "plain")
        c.tick()
        self.assertEqual(self.closed_rows("plain"), [tid, tid2])



if __name__ == "__main__":
    unittest.main()
