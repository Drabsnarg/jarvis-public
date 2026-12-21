"""D33 part 3B: the local model lane (Ollama), D34 (10_DOCS/FULLRUN_DESIGN.md part 3B).

Fake local transports only, plus one real loopback HTTP server on 127.0.0.1 inside this test for the
real transport; no Ollama, no model, no outside network. Covers: config (loopback-only base URL, the
5-entry public chain, 6 refused); routing through the real wrapper and adapter; sensitive lanes reach
local first (D106: free cloud allowed; a capped one passes to local in auto); the switch (off by default, CJ-only, logged); the pause blocks local
calls; no cap applies to local calls and they never use up a cloud cap; offline-only still allows
local; injection is required; the loopback transport refuses anything but 127.0.0.1 before a
socket exists; bench says "skipped: local disabled"; the CLI, the GUI toggle, the report and the
network node.
"""
import http.server
import io
import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from alert_support import FakeSecretBackend  # noqa: E402
from engine_support import FakeKeyBackend, config_dict, forbid_network_and_spawn, remove_fixture, temp_home  # noqa: E402
from jarvis_engine import (actionlog, bench, brain, caps, cli, config, control, db, keystore, local, ollama, pause,  # noqa: E402
                           profiles, providers, report, wrapper)
from jarvis_engine.keystore import KeyStore  # noqa: E402
from jarvis_engine.openai_compat import InjectionRequired, ProviderError  # noqa: E402

KEYS = {"groq": "k1", "cerebras": "k2", "openrouter": "k3"}


def local_cfg(lane_caps=0, prov_caps=0, root_caps=0):
    d = config_dict(caps=5)
    d["providers"]["ollama"] = {"kind": "local", "model": "llama3.1:8b", "enabled": True, "needs_key": False,
                                "base_url": "http://127.0.0.1:11434", "price_in_per_mtok": 0, "price_out_per_mtok": 0,
                                "cap_per_day": prov_caps, "timeout_s": 30}
    d["lanes"]["private"] = {"data_class": "sensitive", "enabled": True, "cap_per_day": lane_caps,
                             "chain": ["ollama", "groq", "claude"]}  # local first, like the shipped sensitive lanes (D106)
    d["lanes"]["web"]["chain"] = ["groq", "cerebras", "openrouter", "ollama", "claude"]
    d["agents"]["jarvis"]["cap_per_day"] = root_caps if root_caps else 5
    return d


class FakeLocal:
    def __init__(self, text="local answer"):
        self.calls, self.text = [], text

    def __call__(self, url, headers, body, timeout, stream=False):
        self.calls.append((url, json.loads(body)))
        data = json.dumps({"message": {"role": "assistant", "content": self.text}, "done": True,
                           "prompt_eval_count": 7, "eval_count": 9}).encode()
        return (200, iter([data])) if stream else (200, data)  # A109-01: a stream of one line


def cloud_fail(url, headers, body, timeout):
    raise ProviderError("network_error")


def runner(argv, stdin_text, env, timeout):
    raise AssertionError("no claude")


class LocalCase(unittest.TestCase):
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

    def engine(self, d=None, cloud=cloud_fail):
        cfg = config.load(d or local_cfg())
        return wrapper.Engine(cfg, self.store, pause.PauseSwitch(self.store), KeyStore(FakeKeyBackend(KEYS)),
                              transport=cloud, runner=runner, local_transport=self.local)

    def call(self, eng, lane="private", purpose="summary"):
        return wrapper.call(lane, "hello", agent="jarvis", purpose=purpose, engine=eng)

    def switch(self, on):
        local.switch(self.conn, self.log, on, "cj_cli")


class Config(unittest.TestCase):
    def test_loopback_only_and_the_five_entry_chain(self):
        self.assertEqual(config.load(local_cfg()).lanes["web"].chain, ("groq", "cerebras", "openrouter", "ollama", "claude"))
        for url in ("http://192.168.1.5:11434", "https://127.0.0.1:11434", "http://localhost:11434",
                    "http://127.0.0.1:11434/x", "http://u@127.0.0.1:11434", "http://127.0.0.1:99999", None,
                    "http://127.0.0.1.evil.example:11434"):
            d = local_cfg()
            d["providers"]["ollama"]["base_url"] = url
            with self.subTest(url=url), self.assertRaises(config.ConfigError):
                config.load(d)
        d = local_cfg()
        d["providers"]["ollama2"] = dict(d["providers"]["ollama"])
        d["providers"]["ollama3"] = dict(d["providers"]["ollama"])
        d["lanes"]["web"]["chain"] = ["groq", "cerebras", "openrouter", "ollama", "ollama2", "ollama3", "claude"]
        with self.assertRaisesRegex(config.ConfigError, "maximum is 6"):  # v1.1.23 (D121; was 5)
            config.load(d)

    def test_shipped_chains_and_the_switch_is_what_decides(self):
        cfg = config.load()
        self.assertEqual(cfg.lanes["general"].chain, ("ollama", "claude", "codex"))  # codex: v1.1.23 (D121)
        self.assertEqual(cfg.lanes["prospecting"].chain, ("groq", "cerebras", "openrouter", "ollama", "claude"))
        o = cfg.providers["ollama"]
        self.assertEqual((o.kind, o.base_url, o.needs_key), ("local", "http://127.0.0.1:11434", False))
        self.assertFalse(cfg.lanes["general"].enabled or cfg.lanes["prospecting"].enabled)
        self.assertEqual(cfg.providers["claude"].cap_per_day, 0)  # v1.1.23 (D121): CJ's runtime cap is the switch


class Routing(LocalCase):
    def test_a_sensitive_lane_reaches_local_first(self):
        self.switch(True)
        res = self.call(self.engine())
        self.assertEqual((res.ok, res.provider, res.text), (True, "ollama", "local answer"))
        url, body = self.local.calls[0]
        self.assertEqual(url, "http://127.0.0.1:11434/api/chat")
        self.assertEqual((body["model"], body["stream"]), ("llama3.1:8b", False))
        rows = self.conn.execute("SELECT provider, outcome, attempt_no, tokens_in, tokens_out FROM call_log "
                                 "ORDER BY id").fetchall()
        self.assertEqual(rows, [("ollama", "ok", 1, 7, 9)])

    def groq_first(self, **kw):
        d = local_cfg(**kw)
        d["lanes"]["private"]["chain"] = ["groq", "ollama", "claude"]
        return d

    def test_d106_auto_sensitive_capped_free_cloud_falls_through_to_local(self):
        # D106 (CJ): in auto mode a capped free provider does not halt sensitive work; local serves it
        self.switch(True)
        res = self.call(self.engine(self.groq_first()))
        self.assertEqual((res.ok, res.provider, res.attempts), (True, "ollama", 1))
        rows = self.conn.execute("SELECT provider, outcome FROM call_log ORDER BY id").fetchall()
        self.assertEqual(rows, [("groq", "refused_cap"), ("ollama", "ok")])

    def test_d106_auto_sensitive_rate_limited_free_cloud_falls_through_to_local(self):
        self.switch(True)
        sent = []

        def limited(url, headers, body, timeout):
            sent.append(url)
            return 429, b"{}"
        res = self.call(self.engine(self.groq_first(lane_caps=5), cloud=limited))
        self.assertEqual((res.ok, res.provider, res.attempts), (True, "ollama", 2))
        self.assertEqual(len(sent), 1)
        rows = self.conn.execute("SELECT provider, outcome FROM call_log WHERE attempt_no > 0 ORDER BY id").fetchall()
        self.assertEqual(rows, [("groq", "rate_limited"), ("ollama", "ok")])

    def test_d106_forced_free_with_cap_zero_is_refused_never_local(self):
        # D38 unchanged: a forced kind never falls back to another kind; the reason is the cap
        self.switch(True)
        brain.set_mode(self.conn, self.log, "free", "cj_gui")
        res = self.call(self.engine(self.groq_first()))
        self.assertEqual((res.ok, res.reason, res.attempts), (False, "refused_cap", 0))
        self.assertEqual(self.local.calls, [])

    def test_a_public_lane_tries_free_cloud_first_then_local(self):
        self.switch(True)
        res = self.call(self.engine(), lane="web")
        self.assertEqual((res.ok, res.provider, res.attempts), (True, "ollama", 4))

    def test_off_by_default_cj_only_and_logged(self):
        self.assertFalse(local.on(self.conn))
        res = self.call(self.engine())
        self.assertFalse(res.ok)
        self.assertEqual(self.local.calls, [])
        self.assertEqual(self.conn.execute("SELECT outcome FROM call_log WHERE provider = 'ollama'").fetchone()[0],
                         "refused_disabled")
        for actor in ("service", "core", "scheduler"):
            with self.assertRaises(control.ControlRefused):
                local.switch(self.conn, self.log, True, actor)
        self.switch(True)
        self.switch(False)
        rows = [(r["actor"], r["code"], r["detail"]) for r in actionlog.rows(self.conn) if r["kind"] == "setting"]
        self.assertEqual(rows, [("cj_cli", "local", "on"), ("cj_cli", "local", "off")])

    def test_the_pause_blocks_local_calls(self):
        self.switch(True)
        pause.PauseSwitch(self.store).pause()
        res = self.call(self.engine())
        self.assertEqual((res.ok, res.reason), (False, "refused_paused"))
        self.assertEqual(self.local.calls, [])

    def test_no_cap_applies_and_local_calls_use_up_no_cloud_cap(self):
        self.switch(True)
        eng = self.engine(local_cfg(lane_caps=0, prov_caps=0))
        for _ in range(25):
            self.assertTrue(self.call(eng).ok)
        self.assertEqual(len(self.local.calls), 25)
        self.assertEqual(caps.used(self.conn, caps.today(), "agent", "jarvis"), 0, "local attempts are not counted")
        d = local_cfg()
        for a in ("jarvis", "manager", "worker"):
            d["agents"][a]["cap_per_day"] = 1
        d["lanes"]["web"]["cap_per_day"] = 1
        d["lanes"]["web"]["chain"] = ["groq", "ollama"]
        cloud_ok = []

        def cloud(url, headers, body, timeout):
            cloud_ok.append(url)
            return 200, json.dumps({"choices": [{"message": {"content": "cloud"}}], "usage": {}}).encode()
        res = wrapper.call("web", "hi", agent="jarvis", purpose="summary", engine=self.engine(d, cloud))
        self.assertEqual((res.ok, res.provider), (True, "groq"), "the cloud slot is still free after 25 local calls")

    def test_offline_only_still_allows_local(self):
        self.switch(True)
        profiles.use(self.conn, self.log, "offline-only", "cj_cli")
        res = self.call(self.engine(), lane="web")
        self.assertEqual((res.ok, res.provider, res.attempts), (True, "ollama", 1))

    def test_injection_is_required(self):
        cfg = config.load(local_cfg())
        with self.assertRaises(InjectionRequired):
            providers.build_all(cfg, cloud_fail, runner)
        with self.assertRaises(InjectionRequired):
            ollama.OllamaProvider(cfg.providers["ollama"])

    def test_bad_replies_are_failures_not_crashes(self):
        self.switch(True)
        for status, body, why in ((500, b"", "http_error"), (200, b"not json", "bad_response"),
                                  (200, b'{"message": {"content": 5}}', "bad_response")):
            self.local = lambda *a, s=status, b=body: (s, b)
            with self.subTest(why=why):
                res = self.call(self.engine())
                self.assertFalse(res.ok)
                self.assertEqual(self.conn.execute("SELECT outcome FROM call_log WHERE provider = 'ollama' AND "
                                                   "attempt_no > 0 ORDER BY id DESC").fetchone()[0], why)


class Transport(unittest.TestCase):
    def test_anything_but_127_0_0_1_is_refused_before_a_socket(self):
        with forbid_network_and_spawn() as v:
            for url in ("http://10.0.0.2:11434/api/chat", "https://127.0.0.1:11434/api/chat",
                        "http://localhost:11434/api/chat", "http://ollama.example/api/chat"):
                with self.subTest(url=url), self.assertRaises(ProviderError):
                    ollama.loopback_transport(url, {}, b"{}", 2)
        self.assertEqual(v, [])
        for base in ("http://127.0.0.1:11434/v1", "http://evil.example:11434", ""):
            with self.subTest(base=base), self.assertRaises(ProviderError):
                ollama.loopback_url(base)

    def test_the_real_transport_talks_to_a_loopback_server(self):
        seen = []

        class H(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                seen.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                data = json.dumps({"message": {"content": "hi from 127.0.0.1"}}).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *a):
                pass
        srv = http.server.HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            status, data = ollama.loopback_transport("http://127.0.0.1:%d/api/chat" % srv.server_port,
                                                     {"Content-Type": "application/json"}, b'{"x": 1}', 5)
        finally:
            srv.shutdown()
            srv.server_close()
        self.assertEqual((status, json.loads(data)["message"]["content"], seen), (200, "hi from 127.0.0.1", [{"x": 1}]))


class Surfaces(LocalCase):
    def test_bench_says_local_disabled(self):
        d = config.load()
        d2 = json.loads(Path(config.DEFAULT_CONFIG).read_text(encoding="utf-8"))
        d2["lanes"]["general"]["enabled"] = True
        cfg = config.load(d2)
        self.assertEqual(bench.skip_reason(d, "general"), "provider disabled")
        self.assertEqual(bench.skip_reason(cfg, "general"), "local disabled")
        self.assertIsNone(bench.skip_reason(cfg, "general", local_on=True))

    def test_cli_report_and_the_network_node(self):
        def run(*argv):
            out = io.StringIO()
            code = cli.main(list(argv), environ={"JARVIS_HOME": self.home}, allowed_base=self.base, resolver=self.vols,
                            out=out, require_release=False, secrets=keystore.AlertSecrets(FakeSecretBackend()),
                            task_query=lambda: "n/a")
            return code, out.getvalue()
        self.assertIn("Local AI is switched off.", run("local", "status")[1])
        code, text = run("local", "on")
        self.assertEqual(code, 0)
        self.assertIn("Local AI is switched on.", text)
        self.assertTrue(local.on(self.conn))
        self.assertIn("Local AI: switched on (ollama, on this PC only).", run("doctor", "--report")[1])
        from jarvis_gui import runtime
        node = {n["id"]: n for n in runtime.RuntimeView(self.home, self.base, self.vols).graph()["nodes"]}["provider:ollama"]
        self.assertEqual((node["state"], node["local"], node["tabs"]["supervise"]["controls"]), ("on", True, "local"))
        run("local", "off")
        node = {n["id"]: n for n in runtime.RuntimeView(self.home, self.base, self.vols).graph()["nodes"]}["provider:ollama"]
        self.assertEqual(node["state"], "off")


class Gui(unittest.TestCase):
    def test_the_toggle_is_token_protected_and_logged(self):
        import http.client
        from jarvis_gui import runtime, server
        with temp_home() as (base, home, vols):
            folder = tempfile.mkdtemp(prefix="jx-local-")
            try:
                view = runtime.RuntimeView(home, allowed_base=base, resolver=vols)
                srv = server.GuiServer(0, folder, label_reader=lambda p: "AITOOLS", runtime_view=view)
                threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
                try:
                    def post(body, token=True):
                        c = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=10)
                        h = {"Host": "127.0.0.1:%d" % srv.server_port, "Content-Type": "application/json"}
                        if token:
                            h["X-Jarvis-Token"] = srv.token
                        c.request("POST", "/api/local", body=json.dumps(body), headers=h)
                        r = c.getresponse()
                        r.read()
                        c.close()
                        return r.status
                    self.assertEqual(post({"on": True}, token=False), 403)
                    self.assertEqual(post({"on": "yes"}), 400)
                    self.assertEqual(post({"on": True}), 200)
                finally:
                    srv.shutdown()
                    srv.server_close()
                with db.Store(home, base, vols).connect() as conn:
                    self.assertTrue(local.on(conn))
                    self.assertIn(("cj_gui", "local", "on"), [(r["actor"], r["code"], r["detail"])
                                                              for r in actionlog.rows(conn)])
            finally:
                remove_fixture(folder)
        js = (Path(__file__).resolve().parents[1] / "20_SRC" / "jarvis_gui" / "static" / "controls.js").read_text(
            encoding="utf-8")
        self.assertIn('UI.write("/api/local", { on: !sup.enabled })', js)  # D47: the local AI node's switch


if __name__ == "__main__":
    unittest.main()
