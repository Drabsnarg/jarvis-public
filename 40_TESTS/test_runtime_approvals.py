"""Step 3 component 8: held approvals (D21 case 1; STEP3_DESIGN section 2).

An unregistered or changed launch, or any other action that needs CJ's per-action approval, is
not performed, is held once and logged, and is never retried by Jarvis."""
import os
import signal
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from runtime_support import wait_for  # noqa: E402
from test_runtime_killswitch import CoreCase  # noqa: E402
from jarvis_engine import actionlog, approvals  # noqa: E402


class Held(CoreCase):
    def services_dict(self):
        return {"svc": self.fx.service("sleeper"), "late": self.fx.service("crasher", args=["--after", "0.3"])}

    def held(self):
        with self.cj() as conn:
            return [(h["node"], h["action"], h["reason"], h["fingerprint"][:5]) for h in approvals.held_items(conn)]

    def log_rows(self, kind):
        with self.cj() as conn:
            return [(r["node"], r["code"], r["detail"]) for r in actionlog.rows(conn, limit=1000) if r["kind"] == kind]

    def test_unregistered_launch_is_held_once_and_never_retried(self):
        c = self.new_core()
        self.running(c)
        before = set(c.sup.pids())
        self.assertFalse(c.sup.start("evil-svc", "core", "requested"))
        self.assertFalse(c.sup.start("evil-svc", "core", "requested"))  # asked again
        for _ in range(5):
            self.clock.advance(3600)
            c.tick()
        self.assertEqual(self.held(), [("unknown", "launch", "unregistered", "name=")])
        self.assertEqual(self.log_rows("held"), [("unknown", "unregistered", "launch"),
                                                 ("unknown", "repeat", "launch:unregistered")])
        self.assertEqual(self.log_rows("refuse"), [("unknown", "unregistered", ""), ("unknown", "unregistered", "")])
        self.assertEqual(set(c.sup.pids()) - before - {c.sup.status()["late"]["pid"]}, set())  # nothing new started
        self.assertNotIn("evil-svc", c.sup.status())

    def test_changed_program_is_held_at_core_start(self):
        Path(self.fx.root, "fx_services", "sleeper.py").write_text("import time\ntime.sleep(600)\n")
        c = self.new_core()
        self.running(c)
        # both services approve the whole fx_services tree, so one changed file holds both (S3-1)
        for name in ("svc", "late"):
            self.assertEqual(c.sup.status()[name]["state"], "held")
            self.assertIsNone(c.sup.status()[name]["pid"])  # not performed
        self.assertEqual(sorted(h[:3] for h in self.held()), [("late", "launch", "changed"), ("svc", "launch", "changed")])
        for _ in range(3):
            self.clock.advance(3600)
            c.tick()
        self.assertEqual(len(self.held()), 2)  # not retried
        self.assertEqual(sorted(self.log_rows("held")), [("late", "changed", "launch"), ("svc", "changed", "launch")])

    def test_changed_while_running_is_held_at_restart(self):
        c = self.new_core()
        self.running(c)
        Path(self.fx.root, "fx_services", "crasher.py").write_text("import os\nos._exit(0)\n")
        self.assertTrue(wait_for(lambda: (c.tick(), c.sup.status()["late"]["state"] == "backoff")[1]))
        self.clock.advance(5)
        c.tick()
        self.assertEqual(c.sup.status()["late"]["state"], "held")
        self.assertEqual([h[:3] for h in self.held()], [("late", "launch", "changed")])

    def test_other_outbound_actions_are_held(self):
        c = self.new_core()
        self.running(c)
        self.assertFalse(c.request_action("svc", "send_external"))
        self.assertFalse(c.request_action("svc", "send_external"))
        self.assertFalse(c.request_action("svc", "rm -rf /"))  # an unknown action is still only held
        self.assertEqual([h[:3] for h in self.held()], [("svc", "send_external", "needs_approval"),
                                                       ("svc", "invalid", "needs_approval")])
        self.assertEqual([r[1] for r in self.log_rows("held")], ["needs_approval", "repeat", "needs_approval"])


if __name__ == "__main__":
    unittest.main()
