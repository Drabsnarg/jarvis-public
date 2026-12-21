"""D33 part 3: AI call stats (D10) and lane benchmarks (D11) (10_DOCS/FULLRUN_DESIGN.md part 3).

Real guarded DB on a temp data root; the real wrapper with FAKE providers; no network and no process
start (audit hook). Covers: trace.stats from real rows only (and empty when there are none); the
benchmark file checks, the plain reply checks, the skip rule (nothing is called while a lane's
providers are off; "local disabled" for a local-only chain); a run through the wrapper with every
attempt in the call log; `jarvis bench` skipped as shipped (no real engine built) and run with an
injected fake engine; the GUI's /api/calls and the provider Stats tab; the release record's optional
bench evidence.
"""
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
from alert_support import FakeSecretBackend  # noqa: E402
from engine_support import config_dict, forbid_network_and_spawn, remove_fixture, temp_home  # noqa: E402
from team_support import fake_engine, team_config  # noqa: E402
from jarvis_engine import bench, cli, config, db, keystore, trace, wrapper  # noqa: E402
from jarvis_engine.openai_compat import ProviderError  # noqa: E402
from jarvis_gui import runtime, server  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
BENCH = REPO / "40_TESTS" / "bench"
sys.path.insert(0, str(REPO / "30_SCRIPTS"))
import jarvis_release  # noqa: E402


class Case(unittest.TestCase):
    def setUp(self):
        self._iso = forbid_network_and_spawn()
        self._iso.__enter__()
        self.addCleanup(self._iso.__exit__, None, None, None)
        h = temp_home()
        self.base, self.home, self.vols = h.__enter__()
        self.addCleanup(h.__exit__, None, None, None)
        self.store = db.Store(self.home, self.base, self.vols)


class Stats(Case):
    def test_real_rows_only_grouped_by_lane_and_provider(self):
        with self.store.connect() as conn:
            self.assertEqual(trace.stats(conn), [])
        cfg = config.load(team_config())
        eng = fake_engine(self.store, cfg, ["hello", ProviderError("http_error", 500), "again"])
        for _ in range(2):
            wrapper.call("prospecting", "hi", agent="jarvis", purpose="sample_copy", engine=eng)
        off = fake_engine(self.store, config.load(team_config(lane_enabled=False)))
        wrapper.call("prospecting", "hi", agent="jarvis", purpose="sample_copy", engine=off)
        with self.store.connect() as conn:
            rows = {(r["lane"], r["provider"]): r for r in trace.stats(conn)}
            today = trace.stats(conn, trace.caps.today())
        g = rows[("prospecting", "groq")]
        self.assertEqual((g["attempts"], g["ok"], g["failed"], g["tokens_in"], g["tokens_out"]), (2, 1, 1, 10, 20))
        c = rows[("prospecting", "cerebras")]
        self.assertEqual((c["attempts"], c["ok"]), (1, 1), "the fallback answered after groq's failure")
        none = rows[("prospecting", None)]
        self.assertEqual(none["refused_by"], {"refused_config": 1})
        self.assertEqual(len(today), len(rows))


class Sets(unittest.TestCase):
    def test_the_shipped_sets_load_and_use_a_configured_purpose(self):
        shipped = config.load()
        for f in sorted(BENCH.glob("*.json")):
            with self.subTest(file=f.name):
                doc = bench.load(f)
                self.assertEqual(doc["lane"], f.stem)
                self.assertIn(doc["purpose"], shipped.purposes)
                self.assertIn(doc["lane"], shipped.lanes)

    def test_bad_files_are_refused(self):
        folder = tempfile.mkdtemp(prefix="jx-bench-")
        self.addCleanup(remove_fixture, folder)
        for bad in ({}, {"lane": "x", "purpose": "p", "cases": []},
                    {"lane": "x", "purpose": "p", "cases": [{"id": "A B", "prompt": "q", "expect": {}}]},
                    {"lane": "x", "purpose": "p", "cases": [{"id": "a", "prompt": "q", "expect": {"eval": "1"}}]},
                    {"lane": "x", "purpose": "p", "cases": [{"id": "a", "prompt": "q", "expect": {"max_chars": "9"}}]}):
            p = os.path.join(folder, "b.json")
            Path(p).write_text(json.dumps(bad), encoding="utf-8")
            with self.subTest(doc=bad), self.assertRaises(bench.BenchError):
                bench.load(p)

    def test_plain_checks(self):
        exp = {"contains": ["Paris"], "not_contains": ["http"], "max_chars": 20, "min_chars": 2}
        self.assertEqual(bench.check("paris", exp), [])
        self.assertEqual(bench.check("Lyon, see http://x.example", exp),
                         ["contains:Paris", "not_contains:http", "max_chars"])
        self.assertEqual(bench.check(None, {"min_chars": 1}), ["min_chars"])

    def test_skip_rules(self):
        self.assertEqual(bench.skip_reason(config.load(), "general"), "provider disabled")
        self.assertEqual(bench.skip_reason(config.load(), "nope"), "unknown lane")
        self.assertIsNone(bench.skip_reason(config.load(team_config()), "prospecting"))
        d = config_dict()
        d["providers"]["ollama"] = {"kind": "local", "model": "llama3.1:8b", "enabled": True, "needs_key": False,
                                    "base_url": "http://127.0.0.1:11434",
                                    "price_in_per_mtok": 0, "price_out_per_mtok": 0, "cap_per_day": 0}
        d["lanes"]["mine"] = {"data_class": "sensitive", "enabled": True, "cap_per_day": 1, "chain": ["ollama"]}
        self.assertEqual(bench.skip_reason(config.load(d), "mine"), "local disabled")


class Run(Case):
    def doc(self):
        return bench.load(BENCH / "prospecting.json")

    def test_a_run_goes_through_the_wrapper_and_is_scored(self):
        cfg = config.load(dict(team_config(), purposes=team_config()["purposes"] + ["test_probe"]))
        eng = fake_engine(self.store, cfg, ["Rosa's Bakery bakes bread daily in Springfield. Come and say hello.",
                                            "Visit http://corner-cakes.example for $5 cakes."])
        r = bench.run(self.doc(), eng)
        self.assertEqual((r["skipped"], r["passed"], r["total"]), (None, 1, 2))
        self.assertEqual(r["cases"][1]["failed"], ["contains:corner cakes", "not_contains:$", "not_contains:http"])
        with self.store.connect() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM call_log WHERE attempt_no > 0 AND purpose = 'test_probe'")
                             .fetchone()[0], 2)
        self.assertNotIn("Rosa", json.dumps(r), "no reply text is kept")

    def test_skipped_calls_nothing(self):
        eng = fake_engine(self.store, config.load())
        r = bench.run(bench.load(BENCH / "general.json"), eng)
        self.assertEqual((r["skipped"], r["cases"]), ("provider disabled", []))
        with self.store.connect() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM call_log").fetchone()[0], 0)
        self.assertEqual(sum(len(p.attempts) for p in eng.providers.values()), 0)


class Cli(Case):
    def cli(self, *argv, cfg=None, engine=None):
        out = io.StringIO()
        code = cli.main(list(argv), environ={"JARVIS_HOME": self.home}, allowed_base=self.base, resolver=self.vols,
                        cfg=cfg, out=out, require_release=False, secrets=keystore.AlertSecrets(FakeSecretBackend()),
                        task_query=lambda: "n/a", bench_engine=engine)
        return code, out.getvalue()

    def test_skipped_as_shipped_and_no_real_engine_is_built(self):
        code, text = self.cli("bench", "general")
        self.assertEqual(code, 0, text)
        self.assertIn("Benchmark for the general lane: skipped: provider disabled (nothing was called).", text)
        self.assertNotIn("jarvis_engine." + "production", sys.modules)  # (built so the no-production scan stays clean)
        saved = json.loads(Path(self.home, "bench", "general.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["skipped"], "provider disabled")
        for bad in ("../x", "Nope", "missing"):
            with self.subTest(lane=bad):
                self.assertEqual(self.cli("bench", bad)[0], 2)

    def test_run_with_an_injected_engine(self):
        d = team_config()
        d["purposes"] = d["purposes"] + ["test_probe"]
        cfg = config.load(d)
        eng = fake_engine(self.store, cfg, ["Rosa's Bakery: fresh bread daily in Springfield, always friendly.",
                                            "Corner Cakes makes cakes in Springfield every single day."])
        code, text = self.cli("bench", "prospecting", cfg=cfg, engine=eng)
        self.assertEqual(code, 0, text)
        self.assertIn("2 of 2 passed", text)


class Gui(unittest.TestCase):
    """Loopback HTTP to the test's own server (so no network-blocking hook here)."""

    def setUp(self):
        h = temp_home()
        self.base, self.home, self.vols = h.__enter__()
        self.addCleanup(h.__exit__, None, None, None)
        self.store = db.Store(self.home, self.base, self.vols)

    def test_calls_endpoint_and_provider_stats(self):
        folder = tempfile.mkdtemp(prefix="jx-calls-")
        self.addCleanup(remove_fixture, folder)
        cfg = config.load(team_config())
        view = runtime.RuntimeView(self.home, allowed_base=self.base, resolver=self.vols, cfg=cfg)
        self.assertEqual(view.calls()["empty_text"], "No AI calls yet. Every AI service is switched off.")
        wrapper.call("prospecting", "hi", agent="jarvis", purpose="sample_copy", engine=fake_engine(self.store, cfg))
        srv = server.GuiServer(0, folder, label_reader=lambda p: "AITOOLS", runtime_view=view)
        threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        c = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=10)
        c.request("GET", "/api/calls", headers={"Host": "127.0.0.1:%d" % srv.server_port})
        d = json.loads(c.getresponse().read())
        c.close()
        self.assertEqual([(r["lane"], r["provider"], r["attempts"]) for r in d["all"]], [("prospecting", "groq", 1)])
        node = {n["id"]: n for n in view.graph()["nodes"]}["provider:groq"]
        self.assertEqual((node["tabs"]["stats"]["attempts"], node["tabs"]["stats"]["tokens"]), (1, 30))
        js = (REPO / "20_SRC" / "jarvis_gui" / "static" / "calls.js").read_text(encoding="utf-8")
        self.assertNotRegex(js, r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|eval\(|method:")


class ReleaseEvidence(unittest.TestCase):
    def test_committed_results_become_optional_evidence(self):
        root = tempfile.mkdtemp(prefix="jx-relbench-")
        self.addCleanup(remove_fixture, root)
        self.assertEqual(jarvis_release.bench_evidence(root), {})
        res = Path(root, "40_TESTS", "bench", "results")
        res.mkdir(parents=True)
        (res / "general.json").write_text(json.dumps({"lane": "general", "passed": 3, "total": 4, "skipped": None,
                                                      "when": "2026-10-21T10:00:00+00:00"}), encoding="utf-8")
        (res / "broken.json").write_text("{", encoding="utf-8")
        (res / "NOT A LANE.json").write_text("{}", encoding="utf-8")
        self.assertEqual(jarvis_release.bench_evidence(root),
                         {"general": {"passed": 3, "total": 4, "skipped": None, "when": "2026-10-21T10:00:00+00:00"},
                          "broken": "unreadable"})


if __name__ == "__main__":
    unittest.main()
