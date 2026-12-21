"""D33 part 6: the training / optimization switch (D7, D18; 10_DOCS/FULLRUN_DESIGN.md part 6).

Real guarded DB; no network. Covers: off with budget 0 for every node by default; CJ-only switching
and budgets, logged; the stub run refuses (logged, with a row) while off, while the budget is used
up and while no allowed provider is on (as shipped); it never uses Claude; with an allowed provider
(a fake config) it makes a version with no change; rollback; the history is append-only; the CLI;
and the O3 gate: the GUI toggle works (token, Host, Origin) and is logged.
"""
import http.client
import io
import json
import sqlite3
import sys
import tempfile
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from alert_support import FakeSecretBackend  # noqa: E402
from engine_support import config_dict, remove_fixture, temp_home  # noqa: E402
from jarvis_engine import actionlog, cli, config, core, db, keystore, local, registry, training as tr  # noqa: E402

SHIPPED = config.load()
REG = registry.load(agents=tuple(SHIPPED.agents), job_functions=tuple(core.JOB_FUNCTIONS))
KNOWN = tr.nodes(REG, SHIPPED)


class TrainCase(unittest.TestCase):
    def setUp(self):
        h = temp_home()
        self.base, self.home, self.vols = h.__enter__()
        self.addCleanup(h.__exit__, None, None, None)
        self.conn = db.Store(self.home, self.base, self.vols).open()
        self.addCleanup(self.conn.close)
        self.log = actionlog.ActionLog(self.conn, KNOWN)


class Switch(TrainCase):
    def test_off_with_budget_zero_everywhere_and_cj_only(self):
        self.assertIn("jarvis", KNOWN)
        self.assertIn("sample-maker", KNOWN)
        for n in KNOWN:
            self.assertEqual((tr.state(self.conn, n)["on"], tr.state(self.conn, n)["budget"]), (False, 0))
        for actor in ("service", "core", "scheduler"):
            with self.assertRaises(tr.TrainingRefused):
                tr.switch(self.conn, self.log, "jarvis", True, actor, KNOWN)
        with self.assertRaises(tr.TrainingRefused):
            tr.switch(self.conn, self.log, "nobody", True, "cj_cli", KNOWN)
        tr.switch(self.conn, self.log, "sample-maker", True, "cj_cli", KNOWN)
        tr.set_budget(self.conn, self.log, "sample-maker", 2, "cj_gui", KNOWN)
        self.assertEqual((tr.state(self.conn, "sample-maker")["on"], tr.state(self.conn, "sample-maker")["budget"]),
                         (True, 2))
        rows = [(r["node"], r["actor"], r["code"], r["detail"]) for r in actionlog.rows(self.conn) if r["kind"] == "setting"]
        self.assertEqual(rows, [("sample-maker", "cj_cli", "training", "on"),
                                ("sample-maker", "cj_gui", "training_budget", "runs=2")])
        for bad in (-1, 1001, True, "3"):
            with self.subTest(bad=bad), self.assertRaises(tr.TrainingRefused):
                tr.set_budget(self.conn, self.log, "jarvis", bad, "cj_cli", KNOWN)


class Run(TrainCase):
    def refusal(self, cfg):
        with self.assertRaises(tr.TrainingRefused) as cm:
            tr.run(self.conn, self.log, "jarvis", cfg, "cj_cli", KNOWN)
        return cm.exception.code

    def test_the_stub_refuses_and_logs_while_off_over_budget_or_without_a_provider(self):
        self.assertEqual(self.refusal(SHIPPED), "switched_off")
        tr.switch(self.conn, self.log, "jarvis", True, "cj_cli", KNOWN)
        self.assertEqual(self.refusal(SHIPPED), "budget_used", "budget 0 by default")
        tr.set_budget(self.conn, self.log, "jarvis", 1, "cj_cli", KNOWN)
        self.assertEqual(self.refusal(SHIPPED), "providers_off", "every provider is off as shipped")
        local.switch(self.conn, self.log, True, "cj_cli")
        self.assertIsNotNone(tr.allowed_provider(self.conn, SHIPPED), "the local lane is allowed once switched on")
        local.switch(self.conn, self.log, False, "cj_cli")
        claude_only = config_dict(enabled=False, claude_enabled=True)
        self.assertEqual(self.refusal(config.load(claude_only)), "providers_off", "never Claude (D7)")
        hist = tr.history(self.conn, "jarvis")
        self.assertEqual([h["detail"] for h in hist], ["switched_off", "budget_used", "providers_off", "providers_off"])
        self.assertEqual({h["state"] for h in hist}, {"refused"})
        self.assertEqual([r["code"] for r in actionlog.rows(self.conn) if r["kind"] == "run"], ["training_refused"] * 4)

    def test_versions_and_rollback_with_an_allowed_provider(self):
        cfg = config.load(config_dict())  # free providers enabled (a test config)
        tr.switch(self.conn, self.log, "jarvis", True, "cj_cli", KNOWN)
        tr.set_budget(self.conn, self.log, "jarvis", 2, "cj_cli", KNOWN)
        self.assertEqual(tr.run(self.conn, self.log, "jarvis", cfg, "cj_cli", KNOWN), 1)
        self.assertEqual(tr.run(self.conn, self.log, "jarvis", cfg, "cj_cli", KNOWN), 2)
        self.assertEqual(self.refusal(cfg), "budget_used")
        self.assertEqual(tr.revert_to(self.conn, self.log, "jarvis", 1, "cj_cli", KNOWN), 1)
        self.assertEqual(tr.state(self.conn, "jarvis")["active_version"], 1)
        with self.assertRaises(tr.TrainingRefused):
            tr.revert_to(self.conn, self.log, "jarvis", 9, "cj_cli", KNOWN)
        self.assertEqual(tr.history(self.conn, "jarvis")[0]["provider"], "groq")
        for sql in ("UPDATE training_run SET state = 'done'", "DELETE FROM training_run"):
            with self.subTest(sql=sql), self.assertRaises(sqlite3.DatabaseError):
                self.conn.execute(sql)


class CliGui(TrainCase):
    def test_cli(self):
        def run(*argv):
            out = io.StringIO()
            code = cli.main(list(argv), environ={"JARVIS_HOME": self.home}, allowed_base=self.base, resolver=self.vols,
                            out=out, require_release=False, secrets=keystore.AlertSecrets(FakeSecretBackend()),
                            task_query=lambda: "n/a")
            return code, out.getvalue()
        self.assertIn("jarvis                 off budget 0", run("training", "status")[1])
        self.assertEqual(run("training", "on", "jarvis")[0], 0)
        self.assertEqual(run("training", "budget", "jarvis", "1")[0], 0)
        code, text = run("training", "run", "jarvis")
        self.assertEqual(code, 2)
        self.assertIn("no allowed AI service is on", text)
        self.assertEqual(run("training", "on", "nobody")[0], 2)

    def test_o3_gate_the_gui_toggle_works_and_is_logged(self):
        from jarvis_gui import runtime, server
        root = tempfile.mkdtemp(prefix="jx-train-")
        self.addCleanup(remove_fixture, root)
        view = runtime.RuntimeView(self.home, allowed_base=self.base, resolver=self.vols)
        srv = server.GuiServer(0, root, label_reader=lambda p: "AITOOLS", runtime_view=view)
        threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)

        def post(body, token=True, origin=None):
            c = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=10)
            h = {"Host": "127.0.0.1:%d" % srv.server_port, "Content-Type": "application/json"}
            if token:
                h["X-Jarvis-Token"] = srv.token
            if origin:
                h["Origin"] = origin
            c.request("POST", "/api/training", body=json.dumps(body), headers=h)
            r = c.getresponse()
            r.read()
            c.close()
            return r.status
        self.assertEqual(post({"node": "sample-maker", "on": True}, token=False), 403)
        self.assertEqual(post({"node": "sample-maker", "on": True}, origin="http://evil.example"), 403)
        self.assertEqual(post({"node": "nobody", "on": True}), 404)
        self.assertEqual(post({"node": "sample-maker", "on": True}), 200)
        self.assertTrue(tr.state(self.conn, "sample-maker")["on"])
        self.assertIn(("sample-maker", "cj_gui", "training", "on"),
                      [(r["node"], r["actor"], r["code"], r["detail"]) for r in actionlog.rows(self.conn)])
        node = {n["id"]: n for n in view.graph()["nodes"]}["sample-maker"]
        self.assertTrue(node["tabs"]["supervise"]["training"]["on"])


if __name__ == "__main__":
    unittest.main()
