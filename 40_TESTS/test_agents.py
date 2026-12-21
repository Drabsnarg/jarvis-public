"""D44: CJ's own agents (20_SRC/jarvis_engine/agents.py), with FAKE providers only.

Covers: create / edit / knowledge / feedback, each a new version with rollback (training_run rows);
CJ only; every change logged; secrets refused (or blanked on CJ's word for a note); a run goes
through the real wrapper with the agent's instructions, examples, notes and feedback as its system
prompt; its model choice is a forced brain mode for that call and the global brain Off still
refuses; the data class carries (D106: a private agent may use free cloud); its runs-a-day cap; the
global, group and own pause; a pause DURING a run drops the answer and keeps nothing; results are
written only in its own output folder; refused cleanly when AI is off (the shipped config); the
code can take no outside action (no network, process or file access of its own); the CLI; the
dashboard routes (token, size limit, logged) and the Agents group on the sphere.
"""
import ast
import http.client
import io
import json
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import FakeKeyBackend, config_dict, forbid_network_and_spawn, remove_fixture, temp_home  # noqa: E402
from jarvis_engine import actionlog, agents, brain, cli, config, db, grants, local, pause, wrapper  # noqa: E402
from jarvis_engine.keystore import KeyStore  # noqa: E402
from jarvis_engine.openai_compat import ProviderError  # noqa: E402
from test_local_lane import KEYS, FakeLocal  # noqa: E402

SRC = Path(__file__).resolve().parents[1] / "20_SRC" / "jarvis_engine" / "agents.py"


def agent_cfg(caps=5):
    d = config_dict(caps=caps)
    d["providers"]["ollama"] = {"kind": "local", "model": "llama3.1:8b", "enabled": True, "needs_key": False,
                                "base_url": "http://127.0.0.1:11434", "price_in_per_mtok": 0, "price_out_per_mtok": 0,
                                "cap_per_day": 0, "timeout_s": 30}
    d["lanes"]["agents"] = {"data_class": "sensitive", "enabled": True, "cap_per_day": caps, "chain": ["groq", "ollama", "claude"]}
    d["lanes"]["agents_public"] = {"data_class": "public", "enabled": True, "cap_per_day": caps,
                                   "chain": ["ollama", "groq", "cerebras", "openrouter", "claude"]}
    d["purposes"] = d["purposes"] + ["agent_run"]
    return d


class FakeCloud:
    def __init__(self):
        self.calls = []

    def __call__(self, url, headers, body, timeout):
        self.calls.append(url)
        return 200, json.dumps({"choices": [{"message": {"content": "cloud answer"}}]}).encode()


class AgentCase(unittest.TestCase):
    def setUp(self):
        self._iso = forbid_network_and_spawn()
        self._iso.__enter__()
        self.addCleanup(self._iso.__exit__, None, None, None)
        h = temp_home()
        self.base, self.home, self.vols = h.__enter__()
        self.addCleanup(h.__exit__, None, None, None)
        self.store = db.Store(self.home, self.base, self.vols)
        self.conn = self.store.open()
        self.addCleanup(self.conn.close)
        self.log = actionlog.ActionLog(self.conn, ["jarvis"])
        self.ah = agents.Home(self.home, self.base, self.vols)
        self.local = FakeLocal("Here is the plan.")
        self.cloud = FakeCloud()
        local.switch(self.conn, self.log, True, "cj_cli")

    def engine(self, d=None):
        cfg = config.load(d or agent_cfg())
        return wrapper.Engine(cfg, self.store, pause.PauseSwitch(self.store), KeyStore(FakeKeyBackend(KEYS)),
                              transport=self.cloud, runner=lambda *a: (0, "claude answer"), local_transport=self.local)

    def make(self, **kw):
        spec = dict({"name": "planner", "purpose": "Plans my week", "instructions": "Answer in three bullet points.",
                     "examples": ["- Monday: gym"]}, **kw)
        v = agents.create(self.conn, self.log, self.ah, spec, "cj_gui")
        grants.give(self.conn, self.log, spec["name"], "use_ai", {}, "cj_gui")  # D49: a run needs the use_ai grant
        return v

    def go(self, task="Plan Tuesday", eng=None, call=None):
        return agents.run(self.conn, self.log, self.ah, "planner", task, eng or self.engine(), "cj_cli", call=call)

    def logged(self, code):
        return [r["detail"] for r in actionlog.rows(self.conn) if r["code"] == code]


class Versions(AgentCase):
    def test_create_edit_knowledge_feedback_rollback(self):
        self.assertEqual(self.make(), 1)
        a = agents.get(self.conn, self.ah, "planner")
        self.assertEqual((a["model"], a["data_class"], a["schedule"], a["caps"]["runs_per_day"]), ("local", "sensitive", {"kind": "on_demand"}, 5))
        self.assertEqual(agents.edit(self.conn, self.log, self.ah, "planner", {"instructions": "Two points only."}, "cj_gui"), 2)
        self.assertEqual(agents.add_knowledge(self.conn, self.log, self.ah, "planner", "week.md", "Gym on Mondays.", "cj_cli"), 3)
        self.assertEqual(agents.feedback(self.conn, self.log, self.ah, "planner", False, "too long", "cj_gui"), 4)
        self.assertEqual(agents.get(self.conn, self.ah, "planner")["knowledge"], ["week.md"])
        agents.rollback(self.conn, self.log, self.ah, "planner", 1, "cj_gui")
        a = agents.get(self.conn, self.ah, "planner")
        self.assertEqual((a["version"], a["instructions"], a["knowledge"]), (1, "Answer in three bullet points.", []))
        h = agents.history(self.conn, "planner")
        self.assertEqual([(x["version"], x["state"]) for x in h], [(1, "done"), (2, "done"), (3, "done"), (4, "done"), (1, "rollback")])
        self.assertTrue(os.path.isfile(os.path.join(self.home, "agents", "planner", "versions", "4.json")))
        self.assertEqual(len(self.logged("agent_created")), 1)
        self.assertEqual(len(self.logged("agent_changed")), 3)
        self.assertEqual(self.logged("agent_rollback"), ["name=planner,version=1"])

    def test_refusals(self):
        self.make()
        cases = [({"name": "planner"}, "exists"), ({"name": "Bad Name"}, "bad_name"), ({"name": "x"}, "bad_name"),
                 ({"name": "b", "model": "gpt"}, "bad_name"), ({"name": "bb", "model": "gpt"}, "bad_model"),
                 ({"name": "bb", "data_class": "secret"}, "bad_class"), ({"name": "bb", "schedule": "hourly"}, "bad_schedule"),
                 ({"name": "bb", "caps": {"runs_per_day": 1001}}, "bad_caps"), ({"name": "bb", "tools": ["web"]}, "bad_fields"),
                 ({"name": "bb", "knowledge": ["x.md"]}, "bad_fields"), ({"name": "bb", "instructions": "x" * 8001}, "bad_instructions"),
                 ({"name": "bb", "instructions": "my key is sk-ant-api03-" + "A" * 40}, "secret")]
        for spec, code in cases:
            with self.subTest(spec=list(spec)), self.assertRaises(agents.AgentRefused) as cm:
                agents.create(self.conn, self.log, self.ah, spec, "cj_gui")
            self.assertEqual(cm.exception.code, code)
        with self.assertRaises(agents.AgentRefused) as cm:
            agents.create(self.conn, self.log, self.ah, {"name": "cc"}, "core")
        self.assertEqual(cm.exception.code, "not_cj")
        with self.assertRaises(agents.AgentRefused):
            agents.edit(self.conn, self.log, self.ah, "planner", {"name": "other"}, "cj_gui")
        with self.assertRaises(agents.AgentRefused) as cm:
            agents.edit(self.conn, self.log, self.ah, "planner", {"purpose": "Plans my week"}, "cj_gui")
        self.assertEqual(cm.exception.code, "no_change")

    def test_a_note_with_a_secret_is_refused_or_blanked(self):
        self.make()
        text = "password for the router: AKIA" + "ABCDEFGHIJKLMNOP"
        with self.assertRaises(agents.AgentRefused) as cm:
            agents.add_knowledge(self.conn, self.log, self.ah, "planner", "router.md", text, "cj_cli")
        self.assertEqual(cm.exception.code, "secret")
        self.assertFalse(os.path.exists(os.path.join(self.home, "agents", "planner", "knowledge", "router.md")))
        agents.add_knowledge(self.conn, self.log, self.ah, "planner", "router.md", text, "cj_cli", redact=True)
        stored = Path(self.home, "agents", "planner", "knowledge", "router.md").read_text(encoding="utf-8")
        self.assertNotIn("AKIAABCDEFGHIJKLMNOP", stored)
        self.assertIn("[REDACTED", stored)
        for bad in ("../x.md", "x.exe", "a b.md"):
            with self.subTest(bad=bad), self.assertRaises(agents.AgentRefused):
                agents.add_knowledge(self.conn, self.log, self.ah, "planner", bad, "hi", "cj_cli")


class Runs(AgentCase):
    def test_a_run_through_the_wrapper(self):
        self.make()
        agents.add_knowledge(self.conn, self.log, self.ah, "planner", "week.md", "Gym on Mondays.", "cj_cli")
        agents.feedback(self.conn, self.log, self.ah, "planner", True, "keep it short", "cj_gui")
        r = self.go()
        self.assertEqual((r["ok"], r["provider"]), (True, "ollama"))
        self.assertEqual(self.cloud.calls, [], "local was the agent's choice: no fall back to free cloud")
        body = self.local.calls[0][1]
        system = body["messages"][0]["content"]
        for part in ("Answer in three bullet points.", "- Monday: gym", "Gym on Mondays.", "keep it short", "You have no tools."):
            self.assertIn(part, system)
        self.assertEqual(body["messages"][1]["content"], "Task from CJ: Plan Tuesday")
        out = Path(self.home, "agents", "planner", "output")
        self.assertEqual([p.name for p in out.iterdir()], [r["result"]])
        self.assertIn("Here is the plan.", (out / r["result"]).read_text(encoding="utf-8"))
        row = self.conn.execute("SELECT lane, purpose, data_class, provider FROM call_log WHERE provider = 'ollama'").fetchone()
        self.assertEqual(row, ("agents", "agent_run", "sensitive", "ollama"))
        self.assertEqual(agents.results(self.ah, "planner")[0]["file"], r["result"])

    def test_brain_off_still_applies_and_private_work_may_use_free_cloud(self):
        self.make(model="free")
        r = self.go()
        self.assertEqual((r["ok"], r["provider"]), (True, "groq"), "D106: private work may use free cloud")
        self.assertEqual(len(self.cloud.calls), 1)
        agents.edit(self.conn, self.log, self.ah, "planner", {"model": "auto"}, "cj_gui")
        brain.set_mode(self.conn, self.log, "off", "cj_gui")
        r = self.go()
        self.assertEqual((r["ok"], r["reason"]), (False, "refused_brain_off"))
        self.assertEqual(self.local.calls, [])

    def test_a_public_agent_may_use_free_cloud(self):
        self.make(model="free", data_class="public")
        r = self.go()
        self.assertEqual((r["ok"], r["provider"]), (True, "groq"))

    def test_caps_and_pauses(self):
        self.make(caps={"runs_per_day": 1})
        self.assertTrue(self.go()["ok"])
        self.assertEqual(self.go()["reason"], "cap")
        agents.edit(self.conn, self.log, self.ah, "planner", {"caps": {"runs_per_day": 9}}, "cj_gui")
        agents.set_paused(self.conn, self.log, "planner", True, "cj_gui")
        self.assertEqual(self.go()["reason"], "paused")
        agents.set_paused(self.conn, self.log, "planner", False, "cj_gui")
        agents.set_paused(self.conn, self.log, "*", True, "cj_gui")
        self.assertEqual(self.go()["reason"], "paused", "the Agents group's pause")
        agents.set_paused(self.conn, self.log, "*", False, "cj_gui")
        pause.PauseSwitch(self.store).pause()
        self.assertEqual(self.go()["reason"], "paused", "all of Jarvis paused")
        self.assertEqual(len(self.local.calls), 1)

    def test_a_pause_during_the_run_drops_the_answer(self):
        self.make()
        store = self.store

        class PausingLocal(FakeLocal):
            def __call__(self, url, headers, body, timeout):
                with store.connect() as c:  # CJ pauses the agent while the model is answering
                    agents.set_paused(c, actionlog.ActionLog(c, ["jarvis"]), "planner", True, "cj_gui")
                return FakeLocal.__call__(self, url, headers, body, timeout)
        self.local = PausingLocal("late answer")
        r = self.go()
        self.assertEqual((r["ok"], r["reason"]), (False, "paused_during_run"))
        self.assertFalse(os.path.isdir(os.path.join(self.home, "agents", "planner", "output")), "nothing was kept")
        self.assertEqual(self.logged("agent_paused"), ["name=planner,dropped"])
        self.assertEqual(len(self.local.calls), 1, "the attempt already sent was not repeated")

    def test_refused_cleanly_as_shipped(self):
        self.make()
        shipped = json.loads((Path(__file__).resolve().parents[1] / "20_SRC" / "jarvis_engine" /
                              "default_config.json").read_text(encoding="utf-8"))
        local.switch(self.conn, self.log, False, "cj_cli")  # as shipped: local AI off
        r = self.go(eng=self.engine(shipped))
        self.assertFalse(r["ok"])
        self.assertEqual((self.local.calls, self.cloud.calls), ([], []), "nothing at all is called as shipped")
        local.switch(self.conn, self.log, True, "cj_cli")  # D48: CJ turns local AI on; only it may answer
        r = self.go(eng=self.engine(shipped))
        self.assertEqual((r["ok"], r["provider"]), (True, "ollama"))
        self.assertEqual(self.cloud.calls, [], "the shipped cloud caps are 0")

    def test_a_failed_answer_keeps_nothing(self):
        self.make()

        class Down(FakeLocal):
            def __call__(self, url, headers, body, timeout):
                raise ProviderError("network_error")
        self.local = Down()
        r = self.go()
        self.assertFalse(r["ok"])
        self.assertFalse(os.path.isdir(os.path.join(self.home, "agents", "planner", "output")))


class NoOutsideAction(unittest.TestCase):
    def test_the_module_cannot_reach_out(self):
        tree = ast.parse(SRC.read_text(encoding="utf-8"))
        imported = set()
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                imported |= {a.name.split(".")[0] for a in n.names}
            elif isinstance(n, ast.ImportFrom) and n.module and not n.level:
                imported.add(n.module.split(".")[0])
        self.assertFalse(imported & {"socket", "urllib", "http", "subprocess", "ssl", "smtplib", "ctypes", "webbrowser",
                                     "shutil", "ftplib"}, imported)
        opens = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "open"]
        self.assertEqual(len(opens), 3, "Home.write_new (new files only), Home.read, and the CLI's read of CJ's own file")
        text = SRC.read_text(encoding="utf-8")
        self.assertIn('with open(path, "x", encoding="utf-8", newline="\\n") as f:', text)
        self.assertNotIn("os.remove", text)
        self.assertNotIn("os.system", text)


class Surfaces(unittest.TestCase):
    def test_cli_and_gui(self):
        from jarvis_gui import runtime, server
        with temp_home() as (base, home, vols):
            env = {"JARVIS_HOME": home}
            ins = Path(tempfile.mkdtemp(prefix="jx-agent-")) / "ins.txt"
            ins.write_text("Be brief.", encoding="utf-8")
            try:
                out = io.StringIO()
                self.assertEqual(cli.main(["agent", "create", "writer", "--purpose", "Drafts notes", "--instructions-file",
                                           str(ins)], environ=env, allowed_base=base, resolver=vols, out=out), 0, out.getvalue())
                out = io.StringIO()
                cli.main(["agent", "show", "writer"], environ=env, allowed_base=base, resolver=vols, out=out)
                self.assertIn("instructions: Be brief.", out.getvalue())
                out = io.StringIO()
                code = cli.main(["agent", "run", "writer", "Draft a note"], environ=env, allowed_base=base, resolver=vols,
                                out=out, agent_engine=wrapper.Engine(config.load(), db.Store(home, base, vols),
                                                                     pause.PauseSwitch(db.Store(home, base, vols)),
                                                                     KeyStore(FakeKeyBackend({})), adapters={}))
                self.assertNotEqual(code, 0)
                self.assertIn("Not run: it isn't allowed to use AI yet", out.getvalue())  # D49: no use_ai grant
                folder = tempfile.mkdtemp(prefix="jx-agentgui-")
                view = runtime.RuntimeView(home, allowed_base=base, resolver=vols)
                srv = server.GuiServer(0, folder, label_reader=lambda p: "AITOOLS", runtime_view=view, key_present=lambda p: False)
                threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
                try:
                    def req(method, path, body=None, token=True, raw=None):
                        c = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=10)
                        h = {"Host": "127.0.0.1:%d" % srv.server_port, "Content-Type": "application/json"}
                        if token:
                            h["X-Jarvis-Token"] = srv.token
                        c.request(method, path, body=raw if raw is not None else (json.dumps(body) if body is not None else None),
                                  headers=h)
                        r = c.getresponse()
                        data = json.loads(r.read() or b"{}")
                        c.close()
                        return r.status, data
                    spec = {"name": "reader", "purpose": "Reads", "instructions": "x" * 7000}
                    self.assertEqual(req("POST", "/api/agents", {"action": "create", "spec": spec}, token=False)[0], 403)
                    status, data = req("POST", "/api/agents", {"action": "create", "spec": spec})
                    self.assertEqual(status, 200, data)
                    self.assertEqual(sorted(a["name"] for a in data["state"]["agents"]), ["reader", "writer"])
                    self.assertEqual(req("POST", "/api/agents", {"action": "run", "name": "reader"})[0], 400, "no runs from the page")
                    self.assertEqual(req("POST", "/api/agents", raw=json.dumps({"action": "create", "spec": {"name": "big",
                                     "instructions": "y" * 30000}}))[0], 400, "over the route's size limit")
                    self.assertEqual(req("POST", "/api/agents", {"action": "pause", "name": "reader", "paused": True})[0], 200)
                    status, data = req("GET", "/api/agents/list")
                    reader = [a for a in data["agents"] if a["name"] == "reader"][0]
                    self.assertTrue(reader["paused"])
                    self.assertEqual(reader["run_command"], 'jarvis agent run reader "<what it should do>"')
                    self.assertEqual(req("POST", "/api/sphere/layout", raw=json.dumps({"node": "x" * 2000, "x": 1, "y": 1, "z": 1}))[0], 400,
                                     "other routes keep the 1 KB limit")
                    g = req("GET", "/api/runtime")[1]
                    ua = [n for n in g["nodes"] if n["kind"] == "user_agent"]
                    self.assertEqual(sorted(n["id"] for n in ua), ["agent:reader", "agent:writer"])
                    self.assertEqual({n["id"]: n["state"] for n in ua}["agent:reader"], "paused")
                finally:
                    srv.shutdown()
                    srv.server_close()
                    remove_fixture(folder)
                with db.Store(home, base, vols).connect() as conn:
                    codes = [(r["actor"], r["code"]) for r in actionlog.rows(conn)]
                    self.assertIn(("cj_cli", "agent_created"), codes)
                    self.assertIn(("cj_gui", "agent_created"), codes)
            finally:
                remove_fixture(str(ins.parent))


if __name__ == "__main__":
    unittest.main()
