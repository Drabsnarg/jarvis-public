"""Step 3 component 7: inheritance across the tree (D18, D21 case 2) and the parts of D21 case 3
that the engine enforces today (pause blocks grant (c) model calls and grant (b) alerts).

Fixture services in a jx-* code root, a temp data root, the Step 2 engine with fake adapters."""
import json
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import FakeKeyBackend, config_dict  # noqa: E402
from runtime_support import wait_for  # noqa: E402
from test_runtime_killswitch import CoreCase  # noqa: E402
from jarvis_engine import actionlog, config, control, pause, tree, wrapper  # noqa: E402
from jarvis_engine.keystore import KeyStore  # noqa: E402
from jarvis_engine.openai_compat import Reply  # noqa: E402


class Widening(CoreCase):
    def services_dict(self):
        return {
            "mgr": self.fx.service("sleeper", fs_write=["watcher"], data_class="sensitive"),
            # each of these declares something wider than its parent allows
            "kid": self.fx.service("argecho", parent="mgr", fs_write=["watcher", "elsewhere"], data_class="public",
                                   cap_per_day=7),
        }

    def test_a_child_cannot_widen_and_keeps_the_parents_limit(self):
        c = self.new_core()
        eff = c.tree.effective("kid")
        self.assertEqual((eff.data_class, eff.cap_per_day, eff.fs_write), ("sensitive", 0, frozenset({"watcher"})))
        denials = [(r["node"], r["code"], r.get("detail")) for r in c.recorded if r["kind"] == "policy_denial"]
        self.assertEqual(sorted(denials), [("kid", "widen_cap_per_day", "kept=0"),
                                           ("kid", "widen_data_class", "kept=sensitive"),
                                           ("kid", "widen_fs_write", "kept=watcher")])
        self.running(c)
        seen = wait_for(lambda: os.path.exists(os.path.join(self.fx.out, "argv.json")))
        self.assertTrue(seen)
        argv = json.loads(Path(self.fx.out, "argv.json").read_text())["argv"]
        self.assertEqual(argv[argv.index("--fs-write") + 1], "watcher")  # the child is told only the kept folder
        with self.cj() as conn:  # and the denials are in the durable log
            codes = {r["code"] for r in actionlog.rows(conn, limit=1000) if r["kind"] == "policy_denial"}
        self.assertEqual(codes, {"widen_cap_per_day", "widen_data_class", "widen_fs_write"})

    def test_runtime_requests_may_only_narrow(self):
        c = self.new_core()
        for field, value in (("data_class", "public"), ("cap_per_day", 1), ("fs_write", ["watcher", "x"]),
                             ("fs_write", [tree.ALL]), ("network", True)):
            with self.subTest(field=field, value=value):
                before = c.tree.effective("mgr")
                self.assertFalse(c.request_limit("mgr", field, value))
                self.assertEqual(c.tree.effective("mgr"), before)
        self.assertTrue(c.request_limit("mgr", "fs_write", []))  # narrowing is allowed
        self.assertEqual(c.tree.effective("kid").fs_write, frozenset())  # and flows down to the child
        codes = [r["code"] for r in c.recorded if r["kind"] == "policy_denial" and r["actor"] == "service"]
        self.assertEqual(codes, ["widen_data_class", "widen_cap_per_day", "widen_fs_write", "widen_fs_write",
                                 "widen_network"])

    def test_pause_flows_down_and_a_child_cannot_resume_past_its_parent(self):
        c = self.new_core()
        self.assertEqual(self.running(c), {"mgr", "kid"})
        with self.cj() as conn:
            control.pause(conn, "mgr", "cj_cli", c.names)
        c.tick()
        self.assertEqual(self.running(c), set())  # the child is paused with its parent
        with self.cj() as conn:
            log = actionlog.ActionLog(conn, c.tree.nodes())
            with self.assertRaises(control.ControlRefused) as cm:
                control.resume(conn, "kid", "cj_cli", c.names, log=log, ancestors_of=c.ancestors)
            self.assertEqual(cm.exception.code, "parent_paused")
            self.assertEqual(actionlog.rows(conn)[-1]["code"], "parent_paused")
        c.tick()
        self.assertEqual(self.running(c), set())


class PauseStopsGrants(CoreCase):
    def services_dict(self):
        return {}

    def test_paused_engine_refuses_model_calls_and_holds_alerts(self):
        c = self.new_core()
        cfg = config.load(config_dict())
        calls = []

        class Fake:
            def __init__(self, pcfg):
                self.cfg = pcfg
                self.id = pcfg.id

            def attempt(self, req, key):
                calls.append(self.cfg.id)
                return Reply("hi", 1, 1, 0.0)

        eng = wrapper.Engine(cfg, c.store, pause.PauseSwitch(c.store), KeyStore(FakeKeyBackend({"groq": "k"})),
                             adapters={p: Fake(cfg.providers[p]) for p in cfg.providers})
        self.assertTrue(wrapper.call("web", "hello", agent="worker", purpose="summary", engine=eng).ok)
        c.alog.raise_alert("jarvis", "test_alert")
        with self.cj() as conn:
            control.pause(conn, "all", "cj_gui", c.names)
            self.assertEqual(actionlog.deliverable_alerts(conn), [])  # grant (b) stopped
        r = wrapper.call("web", "hello", agent="worker", purpose="summary", engine=eng)
        self.assertEqual((r.ok, r.reason, r.attempts), (False, "refused_paused", 0))  # grant (c) stopped
        self.assertEqual(calls, ["groq"])
        c.shutdown()
        c2 = self.new_core()  # still true after a restart
        r = wrapper.call("web", "hello", agent="worker", purpose="summary", engine=eng)
        self.assertEqual(r.reason, "refused_paused")
        with self.cj() as conn:
            self.assertEqual(actionlog.deliverable_alerts(conn), [])


if __name__ == "__main__":
    unittest.main()
