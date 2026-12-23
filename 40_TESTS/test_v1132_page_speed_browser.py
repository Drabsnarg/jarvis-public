"""v1.1.32 (D146) performance test: every dashboard page and every agent page, in real Edge on the GPU, real time.

CJ: opening the inbox-watcher agent page took about 20 s. Target on this PC with realistic data: first view <= 1 s,
fully loaded <= 2 s, for every page, cold and warm; the suite fails if over.

Data: a disposable data root seeded to the size of CJ's live data (v1132_seed: 154,000 action-log rows, inbox-watcher
217 tasks / 115 result files, spam-filter 309 / 306, 14,700 call-log rows ...); the real RuntimeView and GuiServer.
Browser: headless Edge with the renderer browser_support selects (GPU first, D3D11; printed), driven through the
DevTools protocol (30_SCRIPTS/v1128_ui_shots.py's client) by 30_SCRIPTS/v1132_page_timing.py, the same code that
measured CJ's live dashboard before and after (70_LOGS/v1132_speed_*.json):
  shell_ms   the page (side tab or agent dialog) is on screen;
  loaded_ms  it shows its content (no "Loading") and every request it started has finished (300 ms quiet).
COLD = a new browser context (empty cache) loading the dashboard with the page in the address; WARM = the page opened
in an already loaded dashboard. Each page RUNS times per mode; the median must meet the limit (each run is printed).
No model may be called while pages open: the wrapper's call entry points raise in this process.
On GitHub's shared computer (slow, no graphics card) every page is still opened and the model check still counts, but the
time limits are not judged: they are a promise about the maintainer's PC.
"""
import json
import os
import shutil
import statistics
import sys
import tempfile
import threading
import time
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[0] / "30_SCRIPTS"))
sys.path.insert(0, str(HERE.parents[0] / "20_SRC"))
import browser_support  # noqa: E402
import v1128_ui_shots as cdp  # noqa: E402
import v1132_page_timing as timing  # noqa: E402
import v1132_seed  # noqa: E402
from engine_support import temp_home  # noqa: E402
from jarvis_engine import db, wrapper  # noqa: E402
from jarvis_gui import runtime, server  # noqa: E402

SHELL_MS, LOADED_MS = 1000, 2000
SHARED_PC = os.environ.get("GITHUB_ACTIONS") == "true"
RUNS = 3
MAX_S = 20


class PageSpeed(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = temp_home()
        cls.base, cls.home, cls.vols = cls.temp.__enter__()
        v1132_seed.seed(cls.home, cls.base, cls.vols)
        forget = getattr(db, "forget_verified", None)
        if forget:
            forget()  # the dashboard process starts cold, as after a restart
        cls.model_calls = []

        def no_model(*a, **k):
            cls.model_calls.append(k.get("purpose") or (a[0] if a else "?"))
            raise AssertionError("a model was called while a page opened")
        cls.patches = [mock.patch.object(wrapper, "call", no_model), mock.patch.object(wrapper, "_call", no_model)]
        for p in cls.patches:
            p.start()
        cls.view = runtime.RuntimeView(cls.home, cls.base, cls.vols)
        cls.srv = server.GuiServer(0, cls.base, label_reader=lambda p: "AITOOLS", runtime_view=cls.view)
        cls.thread = threading.Thread(target=cls.srv.serve_forever, kwargs={"poll_interval": .01}, daemon=True)
        cls.thread.start()
        cls.url = "http://127.0.0.1:%d" % cls.srv.server_port
        r = browser_support.renderer()
        print("EDGE RENDERER (v1132 speed): %s" % r.describe(), file=sys.stderr, flush=True)
        cls.profile = tempfile.mkdtemp(prefix="jx-v1132-edge-")
        cls.port = 9500 + os.getpid() % 300
        cls.proc, _ = cdp.start_edge(cls.port, cls.profile, cpu=r.fallback or r.mode == "cpu")
        ver = json.loads(urllib.request.urlopen("http://127.0.0.1:%d/json/version" % cls.port, timeout=10).read())
        cls.browser = timing.Page(ver["webSocketDebuggerUrl"])
        cls.results = {}

    @classmethod
    def tearDownClass(cls):
        try:
            out = os.environ.get("JARVIS_V1132_SPEED_OUT")
            if out:
                Path(out).write_text(json.dumps(cls.results, indent=1), encoding="utf-8")
        finally:
            cls.proc.kill()
            time.sleep(1.0)
            shutil.rmtree(cls.profile, ignore_errors=True)
            cls.srv.shutdown()
            cls.srv.server_close()
            cls.thread.join(2)
            cls.view.close()
            for p in cls.patches:
                p.stop()
            cls.temp.__exit__(None, None, None)

    def pages(self):
        agents = [a["name"] for a in json.loads(urllib.request.urlopen(self.url + "/api/agents/list", timeout=30).read())["agents"]]
        self.assertEqual(sorted(agents), sorted(v1132_seed.AGENTS))
        pages = [("home", "")] + [("drawer", d) for d in timing.DRAWERS] + [("agent", n) for n in agents]
        only = os.environ.get("JARVIS_V1132_SPEED_ONLY")  # e.g. "agent:inbox-watcher,drawer:agents" (RED runs, checks)
        if only:
            want = set(only.split(","))
            pages = [p for p in pages if "%s:%s" % p in want]
            print("V1132 SPEED only %s" % sorted(want), file=sys.stderr, flush=True)
        return pages

    def judge(self, mode, key, runs):
        self.results.setdefault(key, {})[mode] = runs
        for r in runs:
            print("V1132 SPEED %-4s %-26s shell %7s loaded %7s reqs %3d long %s" % (
                mode, key, r.get("shell_ms"), r.get("loaded_ms"), len(r.get("reqs", [])), r.get("long_tasks")),
                file=sys.stderr, flush=True)
        if SHARED_PC:
            return
        shell = [r["shell_ms"] if isinstance(r.get("shell_ms"), (int, float)) else 1e9 for r in runs]
        loaded = [r["loaded_ms"] if isinstance(r.get("loaded_ms"), (int, float)) else 1e9 for r in runs]
        with self.subTest(mode=mode, page=key):
            self.assertLessEqual(statistics.median(shell), SHELL_MS, "first view, runs %s" % shell)
            self.assertLessEqual(statistics.median(loaded), LOADED_MS, "fully loaded, runs %s; slowest requests %s" % (
                loaded, sorted(((q.get("client_ms") or 0), q["url"]) for r in runs for q in r.get("reqs", []))[-5:]))

    def test_every_page_cold_and_warm(self):
        pages = self.pages()
        warm_up = timing.cold_run(self.browser, self.port, self.url, "home", "", MAX_S)  # Edge's own first start
        print("V1132 SPEED warm-up %s" % warm_up.get("loaded_ms"), file=sys.stderr, flush=True)
        for kind, name in pages:
            self.judge("cold", "%s:%s" % (kind, name),
                       [timing.cold_run(self.browser, self.port, self.url, kind, name, MAX_S) for _ in range(RUNS)])
        ctx, tid, page = timing.warm_session(self.browser, self.port, self.url, MAX_S)
        try:
            for kind, name in pages:
                if kind == "home":
                    continue
                self.judge("warm", "%s:%s" % (kind, name), [timing.warm_open(page, kind, name, MAX_S) for _ in range(RUNS)])
        finally:
            page.s.close()
            self.browser.call("Target.closeTarget", targetId=tid)
            self.browser.call("Target.disposeBrowserContext", browserContextId=ctx)
        self.assertEqual(self.model_calls, [], "no model call on page open")
        if SHARED_PC:
            self.skipTest("every page opened without a model call; the time limits are not judged on GitHub's computer")


if __name__ == "__main__":
    unittest.main()
