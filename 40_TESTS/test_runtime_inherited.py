"""Audit S3-2: resuming a parent restores the descendants its pause stopped.

A real core on a temp data root with real fixture services in a parent/child tree. Pause and
resume are written from a second connection, as the CLI or the GUI would (the audit's probe,
70_LOGS/audit_step3_probes.py, second half). A descendant's own pause or failed state is kept."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from runtime_support import wait_for  # noqa: E402
from test_runtime_killswitch import CoreCase  # noqa: E402
from jarvis_engine import actionlog, control  # noqa: E402


class InheritedResume(CoreCase):
    def services_dict(self):
        return {"parent": self.fx.service("sleeper"),
                "child": self.fx.service("sleeper", parent="parent"),
                "grandchild": self.fx.service("sleeper", parent="child")}

    def states(self, c):
        self.running(c)
        return {n: v["state"] for n, v in c.sup.status().items()}

    def cj_do(self, fn, target, c):
        with self.cj() as conn:
            return fn(conn, target, "cj_cli", c.names, log=actionlog.ActionLog(conn, c.tree.nodes()),
                      **({"ancestors_of": c.ancestors} if fn is control.resume else {}))

    def test_parent_pause_then_resume_restores_the_whole_subtree(self):
        c = self.new_core()
        self.assertEqual(set(self.states(c).values()), {"running"})
        self.cj_do(control.pause, "parent", c)
        c.tick()
        self.assertEqual(self.states(c), {"parent": "paused", "child": "paused", "grandchild": "paused"})
        self.cj_do(control.resume, "parent", c)
        c.tick()
        self.assertEqual(self.states(c), {"parent": "running", "child": "running", "grandchild": "running"})
        for n in ("child", "grandchild"):
            self.assertIn(("start", "after_resume"), self.kinds(c, n))

    def test_an_independently_paused_child_stays_paused(self):
        c = self.new_core()
        self.cj_do(control.pause, "child", c)
        c.tick()
        self.cj_do(control.pause, "parent", c)
        c.tick()
        self.cj_do(control.resume, "parent", c)
        c.tick()
        self.assertEqual(self.states(c), {"parent": "running", "child": "paused", "grandchild": "paused"})
        self.cj_do(control.resume, "child", c)  # CJ resumes it on its own: now it comes back
        c.tick()
        self.assertEqual(set(self.states(c).values()), {"running"})

    def test_a_denied_child_only_resume_changes_nothing_until_the_parent_resumes(self):
        c = self.new_core()
        self.cj_do(control.pause, "parent", c)
        c.tick()
        with self.assertRaises(control.ControlRefused) as cm:
            self.cj_do(control.resume, "child", c)
        self.assertEqual(cm.exception.code, "parent_paused")
        c.tick()
        self.assertEqual(set(self.states(c).values()), {"paused"})
        with self.cj() as conn:
            denials = [(r["node"], r["code"]) for r in actionlog.rows(conn, limit=500) if r["kind"] == "policy_denial"]
        self.assertEqual(denials, [("child", "parent_paused")])
        self.cj_do(control.resume, "parent", c)
        c.tick()
        self.assertEqual(set(self.states(c).values()), {"running"})

    def test_engine_pause_then_resume_restores_children_too(self):
        c = self.new_core()
        self.cj_do(control.pause, "all", c)
        c.tick()
        self.assertEqual(set(self.states(c).values()), {"paused"})
        self.cj_do(control.resume, "all", c)
        c.tick()
        self.assertEqual(set(self.states(c).values()), {"running"})


class FailedChildStaysFailed(CoreCase):
    def services_dict(self):
        return {"parent": self.fx.service("sleeper"),
                "child": self.fx.service("crasher", args=["--after", "0.05"], parent="parent", max_restarts=0)}

    def test_a_failed_child_stays_failed_after_its_parent_resumes(self):
        c = self.new_core()
        self.running(c)
        self.assertTrue(wait_for(lambda: (c.tick(), c.sup.status()["child"]["state"] == "failed")[1]))
        with self.cj() as conn:
            control.pause(conn, "parent", "cj_cli", c.names)
        c.tick()
        with self.cj() as conn:
            control.resume(conn, "parent", "cj_cli", c.names, ancestors_of=c.ancestors)
        c.tick()
        self.running(c)
        self.assertEqual(c.sup.status()["parent"]["state"], "running")
        self.assertEqual(c.sup.status()["child"]["state"], "failed")
        self.assertNotIn(("start", "after_resume"), self.kinds(c, "child"))


if __name__ == "__main__":
    unittest.main()
