"""A109 PART 3: the sphere's own self-test, run in a real browser (headless Edge, software WebGL).

A throwaway data root gets MADE-UP data (fullrun_fixtures.seed, and a watcher summary with 16
projects, some with long names, in every state); the dashboard serves it on 127.0.0.1 (a random
port); Edge opens it with #selftest=1 (a throwaway profile, no network beyond 127.0.0.1, background
networking, sync, updates and pings off) and the page writes its self-test result into the DOM, which
--dump-dom prints. Checked, collapsed and in the expanded states:
- labels: zero label/label intersections and zero labels over any node's disc, in the boxes really
  placed on screen (sphere-core.js labelClashes over the page's own placement);
- particles: a made-up particle walks the longest drawn route; every sampled position lies on the
  rendered curve of the edge it is on (within a pixel) and it arrives;
- the frame budget: the loop says which mode it is in.
A109C (60_AUDIT/AUDIT_20261029_a109_parts34.md):
- P34-01: the Jarvis label and EVERY group/parent label are asserted BY NAME in every state, each
  in a free spot (tier 0: over no node and no label); the other labels are counted against a floor
  of half the leaves in an expanded state (the rest are named on hover or keyboard focus, checked
  in test_hover_and_keyboard_reveal_labels);
- P34-02: the page measures only on its first settled frame (nothing moved for 8 frames in a row,
  <html data-sphere-settled="1">); each case runs REPEAT times (JARVIS_A109_REPEAT, default 2) and
  every run must show exactly the same labels;
- the particle is also checked against the line's real geometry: inside the drawn ribbon read back
  from the vertex buffer, whose centre line follows an independently computed curve end to end;
- P34-05: hover and Tab focus show a hidden part's own label, the tooltip and the focus ring;
- P34-06: a malformed #palette= link opens the palette empty and throws nothing.
Skipped where Edge is not installed. Nothing here reads or changes C:\\Jarvis.
"""
import html
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import browser_support  # noqa: E402
from engine_support import remove_fixture, temp_home  # noqa: E402
from fullrun_fixtures import seed  # noqa: E402
from jarvis_engine import config, core, registry  # noqa: E402
from jarvis_gui import runtime, server  # noqa: E402

EDGES = [os.path.join(os.environ.get("ProgramFiles(x86)", ""), r"Microsoft\Edge\Application\msedge.exe"),
         os.path.join(os.environ.get("ProgramFiles", ""), r"Microsoft\Edge\Application\msedge.exe"),
         os.path.join(os.environ.get("LOCALAPPDATA", ""), r"Microsoft\Edge\Application\msedge.exe")]
EDGE = next((p for p in EDGES if p and os.path.isfile(p)), None)
NAMES = ["00_SHARED", "AITOOLS-PROTOCOL", "CHESS-COACH", "CUTROOM", "DESKTOP-SORT", "HALLOWELLHOUSE", "HEAD-TAIL",
         "JARVIS-ENGINE", "PILOT-WOL", "PRACTICE", "REAL ESTATE WHOLESALE", "RELAY", "TECH-RESOURCES", "TEST01",
         "WIN-BASELINE", "A-VERY-LONG-PROJECT-NAME-FOR-LABELS"]
COLORS = ["green", "red", "amber", "red", "amber", "amber", "green", "amber", "amber", "amber", "amber", "green", "amber",
          "green", "amber", "grey"]
ALL = "&open=aitools,grp:core,prospecting-manager,brain,grp:agents"
# P34-01: Jarvis and every group (each is a parent, open or closed); asserted by name in every state
ROOT_AND_GROUPS = ["Jarvis", "AITOOLS", "Core services", "Prospecting manager", "AI brain", "Agents"]
REPEAT = max(1, int(os.environ.get("JARVIS_A109_REPEAT", "2")))


def watcher_summary(home):
    folder = os.path.join(home, "watcher")
    os.makedirs(folder, exist_ok=True)
    projects = [{"alerts": 1 if c != "green" else 0, "color": c, "id": n, "last_change": 1792000000 + i, "needs": [],
                 "needs_total": 0, "summary": None, "turn": "CJ"} for i, (n, c) in enumerate(zip(NAMES, COLORS))]
    doc = {"duration_ms": 10, "error": None, "format": 2, "generated_at": "2026-10-29T08:00:00-04:00", "label_ok": True,
           "mount": {"detail": "T", "state": "mounted"}, "projects": projects, "root": "T:\\010_AITOOLS", "run": 1}
    with open(os.path.join(folder, "latest.json"), "w", encoding="utf-8") as f:
        json.dump(doc, f)


@unittest.skipUnless(EDGE and os.name == "nt", "Edge is not installed here")
class SphereSelfTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._h = temp_home()
        cls.base, cls.home, cls.vols = cls._h.__enter__()
        seed(cls.home, cls.base)
        watcher_summary(cls.home)
        cfg = config.load()
        reg = registry.load(agents=tuple(cfg.agents), job_functions=tuple(core.JOB_FUNCTIONS))
        cls.root = tempfile.mkdtemp(prefix="jx-a109-root-")
        for name in NAMES:  # made-up project folders (a project is a folder with .git)
            os.makedirs(os.path.join(cls.root, name, ".git"))
        view = runtime.RuntimeView(cls.home, allowed_base=cls.base, reg=reg, cfg=cfg)
        cls.srv = server.GuiServer(0, cls.root, label_reader=lambda p: "AITOOLS", runtime_view=view, key_present=lambda p: False)
        cls.requests = browser_support.Requests()

        class SphereHandler(server.Handler):
            def _send(self, code, body, ctype, csp=server.CSP):
                if self.path == "/" and code == 200:
                    body = browser_support.preload_scripts(body, ("/ui.js", "/shell.js", "/filters.js", "/app.js",
                                                                  "/sphere-core.js"))
                    preload = (b'<link rel="modulepreload" href="/sphere.js">'
                               b'<link rel="preload" href="/fonts/Inter-wght.ttf" as="font" '  # v1.1.29: the font in use
                               b'type="font/ttf" crossorigin>')
                    body = body.replace(b"</head>", preload + b"</head>")
                return super()._send(code, body, ctype, csp)

        cls.srv.RequestHandlerClass = browser_support.recording(SphereHandler, cls.requests)
        threading.Thread(target=cls.srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        cls.profiles = tempfile.mkdtemp(prefix="jx-a109-edge-")

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        shutil.rmtree(cls.profiles, ignore_errors=True)
        remove_fixture(cls.root)
        cls._h.__exit__(None, None, None)

    def edge(self, frag, name, size="1600,1000", selftest=True):
        url = "http://127.0.0.1:%d/#%s%s" % (self.srv.server_port, "selftest=1" if selftest else "", frag)
        args = [EDGE, "--headless=new",  # renderer flags: browser_support (D124, GPU first)
                "--user-data-dir=" + os.path.join(self.profiles, browser_support.attempt_name(name)), "--no-first-run", "--disable-extensions",
                "--disable-background-networking", "--disable-sync", "--disable-component-update", "--no-pings",
                "--disable-default-apps", "--window-size=" + size, "--virtual-time-budget=9000", "--enable-logging=stderr",
                "--v=1", "--dump-dom", url]
        return browser_support.run_edge(name, args, self.requests)

    def run_page(self, frag, name, size="1600,1000"):
        cp = self.edge(frag, name, size)
        m = re.search(r'<pre id="sphere-selftest"[^>]*>(.*?)</pre>', cp.stdout, re.S)
        why = browser_support.settle(cp, m is not None, "sphere-selftest")
        self.assertIsNotNone(m, "the page wrote no self-test result:\n%s" % why)
        self.assertIn('data-sphere-settled="1"', cp.stdout[:600], "measured on a settled frame")
        self.assertNotIn("Uncaught", cp.stderr)
        return json.loads(html.unescape(m.group(1)))

    def check(self, frag, name, size="1600,1000", expanded=False):
        """One state, REPEAT runs: every check on each run, and the same labels shown every time."""
        runs = [self.run_page(frag, "%s-%d" % (name, i), size) for i in range(REPEAT)]
        for got in runs:
            self.assertTrue(got["settled"], got)
            self.assertEqual((got["pairs"], got["onNodes"], got["leafOnNodes"], got["mustOnMust"]), (0, 0, 0, 0), got)
            for label in ROOT_AND_GROUPS:  # P34-01, by name
                self.assertIn(label, got["shown"], "%s must always be visible: %r" % (label, got))
                self.assertEqual(got["tiers"][label], 0, "%s takes a free spot (over no node or label): %r" % (label, got))
            self.assertEqual((got["mustHidden"], got["mustOffView"]), ([], []), got)
            if expanded:  # the floor for the other labels: at least half the leaves named on sight
                self.assertGreaterEqual(2 * got["leafLabels"], got["leaves"], got)
            else:
                self.assertEqual(got["hidden"], [], got)
            p = got.get("particle")
            self.assertIsNotNone(p, got)
            self.assertTrue(p["arrived"], got)
            self.assertGreater(p["samples"], 5, got)
            self.assertLess(p["maxOffPx"], 1.0, "the particle left the drawn edge: %r" % got)
            # independent of the curve function: inside the ribbon the GPU draws, whose centre line runs
            # node centre to node centre along a separately computed (de Casteljau) curve
            self.assertLess(p["maxOffRibbonPx"], 1.0, "the particle left the drawn ribbon: %r" % got)
            self.assertLess(p["centreLineErr"], 1e-4, got)
            self.assertEqual(p["edges"], p["hops"], got)
            self.assertIn(got["mode"], ("smooth", "low", "still", "paused"))
        shown = [r["shown"] for r in runs]
        if os.environ.get("JARVIS_A109_EVIDENCE"):  # the label sets themselves, for a repeat log
            for i, r in enumerate(runs):
                print("EVIDENCE " + json.dumps({"state": name, "size": size, "run": i + 1, "labels": len(r["shown"]),
                                                "shown": r["shown"], "hidden": r["hidden"], "tiers": r["tiers"]}), flush=True)
        self.assertEqual(shown, [shown[0]] * len(runs), "P34-02: the same labels on every run")
        return runs[0]

    def test_collapsed(self):
        got = self.check("", "collapsed")
        self.assertEqual(got["nodes"], 6, "Jarvis and the five groups")

    @browser_support.m1_retry
    def test_everything_expanded(self):
        got = self.check(ALL, "all", expanded=True)
        self.assertGreater(got["nodes"], 30)
        self.assertGreaterEqual(got["particle"]["hops"], 2, "a route through Jarvis, along the lines")

    @browser_support.m1_retry
    def test_collapsed_at_1280(self):
        got = self.check("", "small-closed", "1280,800")
        self.assertEqual(got["nodes"], 6)

    def test_expanded_at_1280(self):
        got = self.check(ALL, "small-open", "1280,800", expanded=True)
        self.assertGreater(got["nodes"], 30)

    def test_one_big_group_expanded(self):
        got = self.check("&open=aitools", "aitools", expanded=True)
        self.assertGreaterEqual(got["leaves"], 16)

    @browser_support.m1_retry
    def test_hover_and_keyboard_reveal_labels(self):
        """P34-05, at the densest state (1280 x 800, everything open)."""
        got = self.run_page(ALL + "&reveal=1&keys=1", "reveal", "1280,800")
        self.assertTrue(got["hidden"], "this state hides some leaf labels, so the reveal is exercised")
        self.assertEqual(sorted(r["name"] for r in got["reveal"]), got["hidden"])
        for r in got["reveal"]:
            self.assertEqual((r["label"], r["tip"], r["mustStill"], r["pairs"]), (True, True, True, 0), r)
        k = got["keys"]
        self.assertEqual([s["name"] for s in k["steps"]], k["order"], "Tab visits every part once, in order")
        for step in k["steps"]:
            self.assertEqual((step["prevented"], step["label"], step["ring"], step["tip"]), (True, True, True, True), step)
            self.assertTrue(step["said"].startswith(step["name"] + ", "), step)
        self.assertTrue(k["leaves"], "past the last part, Tab leaves the 3D view")
        self.assertEqual(k["back"], k["order"][0], "Shift+Tab goes back one part")
        self.assertTrue(k["escaped"])

    def test_a_malformed_palette_link_is_ignored_safely(self):
        """P34-06: %E0 is not valid percent-encoding; the palette opens empty and nothing throws."""
        cp = self.edge("&palette=%E0", "palette")
        shown = ('<pre id="sphere-selftest"' in cp.stdout and 'class="pal g-panel"' in cp.stdout
                 and cp.stdout.count('class="pal-item"') > 10)
        why = browser_support.settle(cp, shown, "sphere palette")
        self.assertIn('<pre id="sphere-selftest"', cp.stdout, "the sphere still starts\n%s" % why)
        self.assertIn('class="pal g-panel"', cp.stdout, "the palette opened\n%s" % why)
        self.assertGreater(cp.stdout.count('class="pal-item"'), 10, "with no query: everything is listed\n%s" % why)
        self.assertNotIn("Uncaught", cp.stderr)
        self.assertNotIn("URIError", cp.stderr)


if __name__ == "__main__":
    unittest.main()
