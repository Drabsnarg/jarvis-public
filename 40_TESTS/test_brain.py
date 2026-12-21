"""D38: the AI brain selector (20_SRC/jarvis_engine/brain.py), through the real wrapper.

Fake transports only (no Ollama, no model, no outside network; forbid_network_and_spawn is on).
Covers: modes stored in the DB, CJ-only, logged, lane over global, inherit, an unknown stored value
counts as off; Off refuses before any provider; a forced kind keeps only that kind and never falls
back, and its failure raises one WARN; Free cloud only on sensitive work is refused with its own
reason; Auto is the chain unchanged; the chosen local model must be one Ollama listed and is the
one sent; Claude's cap (config 20; an explicit 0 is never raised; CJ's runtime value wins); the
model list (parse, loopback only, failures) and the core's models_job (asks only while local AI is
on); the selector's plain reasons; the CLI; the GUI route (token-protected, logged) and status.
"""
import http.client
import io
import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import FakeKeyBackend, config_dict, forbid_network_and_spawn, remove_fixture, temp_home  # noqa: E402
from jarvis_engine import (actionlog, alerts, brain, cli, config, control, db, local, ollama, pause,  # noqa: E402
                           wrapper)
from jarvis_engine.keystore import KeyStore  # noqa: E402
from jarvis_engine.openai_compat import ProviderError  # noqa: E402
from test_local_lane import KEYS, FakeLocal, local_cfg  # noqa: E402


class FakeCloud:
    def __init__(self, fail=False):
        self.calls, self.fail = [], fail

    def __call__(self, url, headers, body, timeout):
        self.calls.append(url)
        if self.fail:
            raise ProviderError("network_error")
        return 200, json.dumps({"choices": [{"message": {"content": "cloud answer"}}],
                                "usage": {"prompt_tokens": 1, "completion_tokens": 2}}).encode()


class FailingLocal(FakeLocal):
    def __call__(self, url, headers, body, timeout):
        self.calls.append((url, json.loads(body)))
        raise ProviderError("network_error")


class FakeClaude:
    def __init__(self):
        self.calls = 0

    def __call__(self, argv, stdin_text, env, timeout, cwd=None, cancelled=None, merge_stderr=False):
        import json as _json
        if list(argv[1:]) == ["auth", "status", "--json"]:  # v1.1.23 (D121): the subscription check first
            return 0, _json.dumps({"loggedIn": True, "authMethod": "claude.ai", "apiProvider": "firstParty"})
        self.calls += 1
        return 0, _json.dumps({"type": "result", "subtype": "success", "is_error": False, "num_turns": 1,
                               "result": "claude answer\n"})  # as claude_cli.subprocess_runner returns


class BrainCase(unittest.TestCase):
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
        self.local = FakeLocal()
        self.cloud = FakeCloud()
        self.claude = FakeClaude()

    def engine(self, d=None):
        cfg = config.load(d or local_cfg())
        return wrapper.Engine(cfg, self.store, pause.PauseSwitch(self.store), KeyStore(FakeKeyBackend(KEYS)),
                              transport=self.cloud, runner=self.claude, local_transport=self.local)

    def call(self, eng, lane="web"):
        # v1.1.23 (D121): the caller states clean content and its origin (only a subscription lane reads them)
        return wrapper.call(lane, "hello", agent="jarvis", purpose="summary", engine=eng, origin="cj_typed",
                            mail_tainted=False)

    def setmode(self, m, lane=None):
        brain.set_mode(self.conn, self.log, m, "cj_cli", lane=lane, lanes=("web", "private"))

    def outcomes(self):
        return self.conn.execute("SELECT provider, outcome FROM call_log ORDER BY id").fetchall()

    def warns(self):
        return [a for a in alerts.listing(self.conn) if a["code"] == "brain_forced_failed"]


class Settings(BrainCase):
    def test_defaults_cj_only_logged_lane_over_global(self):
        self.assertEqual((brain.mode(self.conn), brain.mode(self.conn, "web")), ("auto", "auto"))
        with self.assertRaises(control.ControlRefused):
            brain.set_mode(self.conn, self.log, "off", "core")
        for bad in ("Auto", "", None, "inherit"):
            with self.subTest(bad=bad), self.assertRaises(brain.BrainRefused):
                self.setmode(bad)
        with self.assertRaises(brain.BrainRefused):
            self.setmode("local", lane="nope")
        self.setmode("claude")
        self.setmode("local", lane="web")
        self.assertEqual((brain.mode(self.conn), brain.mode(self.conn, "web"), brain.mode(self.conn, "private")),
                         ("claude", "local", "claude"))
        self.setmode("inherit", lane="web")
        self.assertEqual(brain.mode(self.conn, "web"), "claude")
        rows = [(r["kind"], r["actor"], r["code"], r["detail"]) for r in actionlog.rows(self.conn) if r["code"] == "brain"]
        self.assertEqual(rows, [("setting", "cj_cli", "brain", "global=claude"), ("setting", "cj_cli", "brain", "lane:web=local"),
                                ("setting", "cj_cli", "brain", "lane:web=inherit")])

    def test_an_unknown_stored_value_counts_as_off(self):
        brain._put(self.conn, brain.GLOBAL_KEY, "everything")
        self.assertEqual(brain.mode(self.conn), "off")

    def test_the_local_model_must_be_installed(self):
        with self.assertRaises(brain.BrainRefused) as cm:
            brain.set_local_model(self.conn, self.log, "qwen3:8b", "cj_gui")
        self.assertEqual(cm.exception.code, "not_installed")
        brain.record_models(self.conn, True, ["qwen3:8b", "llama3.1:8b", "bad name!"])
        self.assertEqual(brain.models(self.conn)["models"], ["llama3.1:8b", "qwen3:8b"])
        brain.set_local_model(self.conn, self.log, "qwen3:8b", "cj_gui")
        self.assertEqual(brain.local_model(self.conn), "qwen3:8b")
        for bad in ("../x", "a b", "x" * 200, 5):
            with self.subTest(bad=bad), self.assertRaises(brain.BrainRefused):
                brain.set_local_model(self.conn, self.log, bad, "cj_gui")
        brain.set_local_model(self.conn, self.log, None, "cj_gui")
        self.assertIsNone(brain.local_model(self.conn))

    def test_claude_cap_rules(self):
        # v1.1.23 (D121, replaces D38's shipped 20): config cap 0 and CJ's runtime cap, default 0, is the switch
        self.assertEqual(config.load().providers["claude"].cap_per_day, 0)
        self.assertEqual(brain.claude_cap(self.conn, 20), 0, "a config value never switches the lane on")
        brain.set_claude_cap(self.conn, self.log, 3, "cj_gui")
        self.assertEqual(brain.claude_cap(self.conn, 20), 3)
        from jarvis_engine import control
        with self.assertRaises(control.ControlRefused):  # only CJ
            brain.set_claude_cap(self.conn, self.log, 3, "core")
        for bad in (-1, 501, 2.5, True, "3"):
            with self.subTest(bad=bad), self.assertRaises(brain.BrainRefused):
                brain.set_claude_cap(self.conn, self.log, bad, "cj_gui")


class Routing(BrainCase):
    def test_off_refuses_before_any_provider(self):
        local.switch(self.conn, self.log, True, "cj_cli")
        self.setmode("off")
        r = self.call(self.engine())
        self.assertEqual((r.ok, r.reason, r.attempts), (False, "refused_brain_off", 0))
        self.assertEqual((self.cloud.calls, self.local.calls, self.claude.calls), ([], [], 0))
        self.assertTrue(all(o == "refused_disabled" for _, o in self.outcomes()))

    def test_auto_is_the_chain_unchanged(self):
        local.switch(self.conn, self.log, True, "cj_cli")
        r = self.call(self.engine())
        self.assertEqual((r.ok, r.provider), (True, "groq"))  # the test lane's chain starts with free cloud

    def test_forced_local_never_falls_back_and_warns(self):
        local.switch(self.conn, self.log, True, "cj_cli")
        self.local = FailingLocal()
        self.setmode("local")
        r = self.call(self.engine(local_cfg()))
        self.assertFalse(r.ok)
        self.assertEqual(r.attempts, 1)
        self.assertEqual(self.cloud.calls, [], "a forced kind never falls back to free cloud")
        self.assertEqual(self.claude.calls, 0)
        w = self.warns()
        self.assertEqual(len(w), 1)
        self.assertEqual((w[0]["level"], w[0]["tried"]), ("warn", "mode=local,reason=all_failed"))
        self.call(self.engine(local_cfg()))
        self.assertEqual(len(self.warns()), 1, "deduped like every alert")
        m = alerts.render(self.warns()[0])
        self.assertIn("could not answer", m.subject)

    def test_forced_local_with_the_switch_off_is_a_failure_not_a_fallback(self):
        self.setmode("local")
        r = self.call(self.engine())
        self.assertFalse(r.ok)
        self.assertEqual((self.cloud.calls, self.local.calls), ([], []))
        self.assertEqual(len(self.warns()), 1)

    def test_free_only_on_sensitive_work_uses_free_cloud_d106(self):
        self.setmode("free")
        r = self.call(self.engine(), lane="private")
        # D106: the class rule no longer refuses it (no refused_forced_class / refused_class); the
        # private test lane's free-cloud cap of 0 is what stops it now, before any attempt
        self.assertEqual((r.ok, r.reason, r.attempts), (False, "refused_cap", 0))
        self.assertEqual(self.cloud.calls, [])
        self.assertIn(("groq", "refused_cap"), self.outcomes())
        self.assertFalse(any(o == "refused_class" for _, o in self.outcomes()))

    def test_free_only_on_public_work_uses_only_free_cloud(self):
        local.switch(self.conn, self.log, True, "cj_cli")
        self.cloud.fail = True
        self.setmode("free")
        r = self.call(self.engine())
        self.assertFalse(r.ok)
        self.assertEqual(len(self.cloud.calls), 3, "groq, cerebras, openrouter: free cloud only")
        self.assertEqual((self.local.calls, self.claude.calls), ([], 0))

    def test_a_lane_mode_wins(self):
        local.switch(self.conn, self.log, True, "cj_cli")
        self.setmode("off")
        self.setmode("local", lane="web")
        r = self.call(self.engine())
        self.assertEqual((r.ok, r.provider), (True, "ollama"))

    def test_the_chosen_local_model_is_sent(self):
        local.switch(self.conn, self.log, True, "cj_cli")
        brain.record_models(self.conn, True, ["qwen3:8b"])
        brain.set_local_model(self.conn, self.log, "qwen3:8b", "cj_gui")
        self.setmode("local", lane="private")  # D106: free cloud now leads the private chain too
        r = self.call(self.engine(), lane="private")
        self.assertEqual((r.ok, r.model), (True, "qwen3:8b"))
        self.assertEqual(self.local.calls[0][1]["model"], "qwen3:8b")
        self.assertEqual(self.conn.execute("SELECT model FROM call_log WHERE provider = 'ollama'").fetchone()[0], "qwen3:8b")

    def test_claudes_runtime_cap(self):
        d = config_dict(claude_enabled=True, chain=["claude"])
        self.setmode("claude")
        brain.set_claude_cap(self.conn, self.log, 1, "cj_gui")
        first = self.call(self.engine(d))
        second = self.call(self.engine(d))
        self.assertEqual((first.ok, second.reason), (True, "refused_cap"))
        self.assertEqual(self.claude.calls, 1)


class Models(BrainCase):
    def test_list_models_parses_and_is_loopback_only(self):
        seen = []

        def get(url, timeout):
            seen.append(url)
            return 200, json.dumps({"models": [{"name": "qwen3:8b"}, {"name": "llama3.1:8b"}]}).encode()
        self.assertEqual(ollama.list_models("http://127.0.0.1:11434", get), ["qwen3:8b", "llama3.1:8b"])
        self.assertEqual(seen, ["http://127.0.0.1:11434/api/tags"])
        for base in ("http://192.168.1.2:11434", "https://127.0.0.1:11434", "http://localhost:11434"):
            with self.subTest(base=base), self.assertRaises(ProviderError):
                ollama.list_models(base, get)
        for status, body, why in ((500, b"", "http_error"), (200, b"not json", "bad_response"),
                                  (200, b'{"models": [{"name": 3}]}', "bad_response")):
            with self.subTest(why=why), self.assertRaises(ProviderError) as cm:
                ollama.list_models("http://127.0.0.1:11434", lambda u, t: (status, body))
            self.assertEqual(cm.exception.category, why)
        with self.assertRaises(ProviderError):
            ollama.loopback_get("http://example.com/api/tags", 1)

    def test_models_job_asks_only_while_local_ai_is_on(self):
        asked = []

        def lister():
            asked.append(1)
            return ["qwen3:8b"]
        self.assertEqual(brain.models_job(self.store, lister, local.on), "local_off")
        self.assertEqual(asked, [])
        self.assertEqual(brain.models(self.conn)["why"], "local_off")
        local.switch(self.conn, self.log, True, "cj_cli")
        self.assertEqual(brain.models_job(self.store, lister, local.on), "ok")
        self.assertEqual(brain.models(self.conn)["models"], ["qwen3:8b"])

        def down():
            raise ProviderError("network_error")
        self.assertEqual(brain.models_job(self.store, down, local.on), "network_error")
        self.assertEqual((brain.models(self.conn)["ok"], brain.models(self.conn)["models"]), (False, []))

    def test_the_selector_says_why(self):
        cfg = config.load()
        opts = {o["mode"]: o for o in brain.options(cfg, self.conn, False, lambda p: False)}
        self.assertTrue(opts["auto"]["ok"] and opts["off"]["ok"])
        self.assertIn("switched off", opts["local"]["why"])
        self.assertIn("switched off in Jarvis's settings file", opts["free"]["why"])
        self.assertIn("Claude's daily limit is 0", opts["claude"]["why"])  # v1.1.23 (D121): CJ's cap is the switch
        brain.record_models(self.conn, True, [])
        opts = {o["mode"]: o for o in brain.options(cfg, self.conn, True, lambda p: False)}
        self.assertIn("no models installed", opts["local"]["why"])
        brain.record_models(self.conn, True, ["qwen3:8b"])
        opts = {o["mode"]: o for o in brain.options(cfg, self.conn, True, lambda p: False)}
        self.assertEqual((opts["local"]["ok"], opts["local"]["why"]), (True, ""))
        d = config_dict()
        opts = {o["mode"]: o for o in brain.options(config.load(d), self.conn, True, lambda p: False)}
        self.assertIn("No free cloud service has a key", opts["free"]["why"])
        st = brain.status(cfg, self.conn, True, lambda p: False)
        self.assertEqual((st["mode"], st["local_model"], st["claude_cap"]), ("auto", "llama3.1:8b", 0))  # v1.1.23 (D121): cap 0 until CJ sets it
        self.assertTrue(all(ln["free_refused"] for ln in st["lanes"] if ln["data_class"] == "sensitive"))


class CoreRefresh(BrainCase):
    def test_the_core_asks_about_once_a_minute_on_its_own_thread(self):
        from jarvis_engine import core
        c = core.Core.__new__(core.Core)
        t = [1000.0]
        c.clock, c.store, c.models_every_s, c._models_at, c._models_thread = (lambda: t[0]), self.store, 60.0, None, None
        asked = []
        c.models_lister = lambda: asked.append(1) or ["qwen3:8b"]
        local.switch(self.conn, self.log, True, "cj_cli")
        c._refresh_models()
        c._models_thread.join(5)
        c._refresh_models()  # within the minute: not asked again
        t[0] += 61
        c._refresh_models()
        c._models_thread.join(5)
        self.assertEqual(len(asked), 2)
        self.assertEqual(brain.models(self.conn)["models"], ["qwen3:8b"])
        c.models_lister = None  # as in tests and the demo: never asked
        t[0] += 61
        c._refresh_models()
        self.assertEqual(len(asked), 2)


class Surfaces(unittest.TestCase):
    def test_cli_and_gui(self):
        from jarvis_gui import runtime, server
        with temp_home() as (base, home, vols):
            out = io.StringIO()
            code = cli.main(["brain", "mode", "local", "--lane", "general"], environ={"JARVIS_HOME": home},
                            allowed_base=base, resolver=vols, out=out)
            self.assertEqual(code, 0, out.getvalue())
            self.assertIn("lane general (sensitive, off, limit 0 a day): Local only (its own setting)", out.getvalue())
            out = io.StringIO()
            self.assertNotEqual(cli.main(["brain", "mode", "everything"], environ={"JARVIS_HOME": home},
                                         allowed_base=base, resolver=vols, out=out), 0)
            self.assertIn("Refused:", out.getvalue())
            folder = tempfile.mkdtemp(prefix="jx-brain-")
            try:
                view = runtime.RuntimeView(home, allowed_base=base, resolver=vols)
                srv = server.GuiServer(0, folder, label_reader=lambda p: "AITOOLS", runtime_view=view,
                                       key_present=lambda p: False)
                threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
                try:
                    def req(method, path, body=None, token=True, origin=None):
                        c = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=10)
                        h = {"Host": "127.0.0.1:%d" % srv.server_port, "Content-Type": "application/json"}
                        if token:
                            h["X-Jarvis-Token"] = srv.token
                        if origin:
                            h["Origin"] = origin
                        c.request(method, path, body=json.dumps(body) if body is not None else None, headers=h)
                        r = c.getresponse()
                        data = json.loads(r.read() or b"{}")
                        c.close()
                        return r.status, data
                    self.assertEqual(req("POST", "/api/brain", {"mode": "off"}, token=False)[0], 403)
                    self.assertEqual(req("POST", "/api/brain", {"mode": "off"}, origin="http://evil.example")[0], 403)
                    self.assertEqual(req("POST", "/api/brain", {"mode": "nope"})[0], 400)
                    self.assertEqual(req("POST", "/api/brain", {"mode": "off", "claude_cap": 3})[0], 400)
                    self.assertEqual(req("POST", "/api/brain", {"local_model": "qwen3:8b"})[0], 400)
                    status, data = req("POST", "/api/brain", {"mode": "off"})
                    self.assertEqual((status, data["state"]["mode"]), (200, "off"))
                    status, data = req("GET", "/api/brain/status")
                    self.assertEqual((status, data["mode"], data["state"]), (200, "off", "off"))
                    self.assertEqual([o["mode"] for o in data["options"]], list(brain.MODES))
                    self.assertEqual(req("GET", "/api/brain")[0], 405)  # a write route answers GET with 405, as before
                finally:
                    srv.shutdown()
                    srv.server_close()
            finally:
                remove_fixture(folder)
            with db.Store(home, base, vols).connect() as conn:
                self.assertIn(("cj_gui", "brain", "global=off"), [(r["actor"], r["code"], r["detail"])
                                                                  for r in actionlog.rows(conn)])


if __name__ == "__main__":
    unittest.main()
