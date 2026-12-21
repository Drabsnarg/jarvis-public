"""D45 (sphere round PART 2): the 3D sphere.

- jarvis_gui/sphere.py: the legend's state mapping, the display tree with its five groups and their
  counts and worst state, the home positions, the layout rules (3D grid, groups open or closed,
  reset, damaged data dropped) and the D42 2D layout migration;
- the layout API through the real server (token, Host, Origin, validation, one log row per write);
- static/sphere-core.js run by node.js (skipped in setUp when node is absent, so both suite modes
  count the same tests): what is visible under closed groups, the badge text, label placement
  never overlaps and keeps priority, the snap, which line an event lights, reduced motion;
- static/sphere.js read as text: three.js from the vendored file only, writes only through the token
  helper, a pulse only for a new action-log row, no frames without movement, reduced motion.
"""
import http.client
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import remove_fixture, temp_home  # noqa: E402
from jarvis_engine import actionlog, db  # noqa: E402
from jarvis_gui import runtime, server, sphere  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
STATIC = REPO / "20_SRC" / "jarvis_gui" / "static"
NODE = shutil.which("node")


def graph(n_projects=3, n_agents=2):
    """A small real-shaped graph: Jarvis, services and jobs, the team, the brain, providers, AITOOLS."""
    nodes = [{"id": "jarvis", "kind": "root", "state": "running"},
             {"id": "aitools-watcher", "kind": "service", "state": "running"},
             {"id": "self-check", "kind": "job", "state": "scheduled"},
             {"id": "backup", "kind": "job", "state": "failed"},
             {"id": "prospecting-manager", "kind": "service", "state": "paused"},
             {"id": "site-finder", "kind": "service", "state": "stopped"},
             {"id": "sample-maker", "kind": "service", "state": "paused"},
             {"id": "brain", "kind": "brain", "state": "on"},
             {"id": "provider:ollama", "kind": "provider", "state": "off"},
             {"id": "provider:claude", "kind": "provider", "state": "off"},
             {"id": "aitools", "kind": "aitools", "state": "not_mounted"}]
    nodes += [{"id": "project:P%d" % i, "kind": "project", "state": ["green", "amber", "red"][i % 3]}
              for i in range(n_projects)]
    nodes += [{"id": "agent:a%d" % i, "kind": "user_agent", "state": "idle"} for i in range(n_agents)]
    edges = [{"from": "jarvis", "to": n} for n in ("aitools-watcher", "self-check", "backup", "prospecting-manager", "brain")]
    edges += [{"from": "prospecting-manager", "to": "site-finder"}, {"from": "prospecting-manager", "to": "sample-maker"},
              {"from": "brain", "to": "provider:ollama"}, {"from": "brain", "to": "provider:claude"},
              {"from": "aitools-watcher", "to": "aitools"}]
    edges += [{"from": "aitools", "to": "project:P%d" % i} for i in range(n_projects)]
    edges += [{"from": "jarvis", "to": "agent:a%d" % i} for i in range(n_agents)]
    return nodes, edges


class States(unittest.TestCase):
    def test_the_legend_mapping(self):
        cases = [({"kind": "service", "state": "running"}, "running"), ({"kind": "job", "state": "scheduled"}, "idle"),
                 ({"kind": "service", "state": "stopped"}, "off"), ({"kind": "service", "state": "not running"}, "off"),
                 ({"kind": "service", "state": "paused"}, "paused"), ({"kind": "service", "state": "failed"}, "failed"),
                 ({"kind": "service", "state": "backoff"}, "idle"), ({"kind": "provider", "state": "off"}, "off"),
                 ({"kind": "provider", "state": "on"}, "running"), ({"kind": "aitools", "state": "mounted"}, "running"),
                 ({"kind": "aitools", "state": "not_mounted"}, "unmounted"), ({"kind": "aitools", "state": "?"}, "idle"),
                 ({"kind": "brain", "state": "off"}, "off"), ({"kind": "brain", "state": "blocked"}, "paused"),
                 ({"kind": "brain", "state": "on"}, "running"), ({"kind": "project", "state": "green"}, "idle"),
                 ({"kind": "project", "state": "amber"}, "paused"), ({"kind": "project", "state": "red"}, "failed"),
                 ({"kind": "project", "state": "seen"}, "idle"), ({"kind": "user_agent", "state": "idle"}, "idle"),
                 ({"kind": "agent", "state": "configured"}, "idle"), ({"kind": "service", "state": None}, "off")]
        for node, want in cases:
            with self.subTest(node=node):
                self.assertEqual(sphere.visual_state(node), want)
                self.assertIn(want, sphere.VISUALS)


class Tree(unittest.TestCase):
    def test_groups_parents_counts_and_worst(self):
        s = sphere.build(*graph())
        by = {n["id"]: n for n in s["nodes"]}
        self.assertEqual(s["root"], "jarvis")
        self.assertEqual(s["groups"], ["aitools", "brain", "prospecting-manager", "grp:core", "grp:agents"])
        for g in s["groups"]:
            self.assertTrue(by[g]["group"])
            self.assertEqual(by[g]["parent"], "jarvis")
        self.assertEqual(by["aitools-watcher"]["parent"], "grp:core")
        self.assertEqual(by["backup"]["parent"], "grp:core")
        self.assertEqual(by["site-finder"]["parent"], "prospecting-manager")
        self.assertEqual(by["agent:a0"]["parent"], "grp:agents")
        self.assertEqual(by["project:P1"]["parent"], "aitools", "projects sit in AITOOLS, not under the watcher")
        self.assertEqual(by["provider:ollama"]["parent"], "brain")
        self.assertEqual(by["grp:core"]["counts"], {"running": 1, "idle": 1, "failed": 1})
        self.assertEqual(by["grp:core"]["worst"], "failed")
        self.assertEqual(by["grp:core"]["visual"], "failed", "a made-up group shows its worst member")
        self.assertEqual(by["prospecting-manager"]["counts"], {"off": 1, "paused": 1})
        self.assertEqual(by["prospecting-manager"]["visual"], "paused", "a real node keeps its own state")
        self.assertEqual(by["aitools"]["counts"], {"idle": 1, "paused": 1, "failed": 1})
        self.assertEqual(by["aitools"]["visual"], "unmounted")
        self.assertEqual(by["grp:agents"]["size"], 2)
        self.assertFalse(by["self-check"]["group"])
        self.assertEqual(sorted(e[1] for e in s["edges"]), sorted(n["id"] for n in s["nodes"] if n["id"] != "jarvis"))

    def test_homes_are_fixed_spread_and_the_same_every_time(self):
        nodes, edges = graph(30, 20)
        s = sphere.build(nodes, edges)
        self.assertEqual(s, sphere.build(list(reversed(nodes)), list(reversed(edges))), "the same picture every time")
        by = {n["id"]: n for n in s["nodes"]}
        self.assertEqual(by["jarvis"]["home"], [0.0, 0.0, 0.0])
        for g in s["groups"]:
            self.assertTrue(0.75 * sphere.SHELL_R < math.dist(by[g]["home"], (0, 0, 0)) < 1.3 * sphere.SHELL_R, g)
            self.assertGreater(math.hypot(*by[g]["home"][:2]), 6, "no group sits in front of Jarvis from the default camera")
        homes = [tuple(n["home"]) for n in s["nodes"]]
        self.assertEqual(len(homes), len(set(homes)), "no two parts share a place")
        for n in s["nodes"]:
            if n["parent"] in s["groups"]:
                d_child, d_group = math.dist(n["home"], (0, 0, 0)), math.dist(by[n["parent"]]["home"], (0, 0, 0))
                self.assertGreater(d_child, d_group - 1.0, n["id"])

    def test_eighty_nodes_build_quickly(self):
        nodes, edges = graph(45, 24)
        self.assertGreaterEqual(len(nodes), 80)
        t = time.perf_counter()
        for _ in range(20):
            sphere.build(nodes, edges)
        self.assertLess((time.perf_counter() - t) / 20, 0.05)

    def test_an_unknown_parent_hangs_from_jarvis(self):
        s = sphere.build([{"id": "jarvis", "kind": "root", "state": "running"}, {"id": "x", "kind": "thing", "state": "on"}],
                         [{"from": "nowhere", "to": "x"}])
        self.assertEqual({n["id"]: n["parent"] for n in s["nodes"]}["x"], "jarvis")


class LayoutRules(unittest.TestCase):
    def test_clean_drops_damage(self):
        raw = json.dumps({"positions": {"ok": [1, 2, 3], "bad id!": [1, 1, 1], "far": [99, 0, 0], "flat": [1, 2],
                                        "float": [1.5, 0, 0], "bool": [True, 0, 0]}, "open": ["aitools", "nope", 3]})
        self.assertEqual(sphere.clean_layout(raw), {"positions": {"ok": [1, 2, 3]}, "open": ["aitools"]})
        for bad in (None, "", "not json", "[]", json.dumps({"positions": [], "open": "x"})):
            self.assertEqual(sphere.clean_layout(bad), {"positions": {}, "open": []})

    def test_change(self):
        empty = {"positions": {}, "open": []}
        lay, what = sphere.change(empty, {"node": "jarvis", "x": 3, "y": -2, "z": 7})
        self.assertEqual((lay["positions"], what), ({"jarvis": [3, -2, 7]}, "moved"))
        lay, what = sphere.change(lay, {"group": "grp:core", "open": True})
        self.assertEqual((lay["open"], what), (["grp:core"], "open=grp:core"))
        lay, _ = sphere.change(lay, {"group": "grp:core", "open": False})
        self.assertEqual(lay["open"], [])
        lay, what = sphere.change(lay, {"reset": True})
        self.assertEqual((lay, what), (empty, "reset"))
        for bad in ({"node": "a", "x": 1, "y": 1}, {"node": "<b>", "x": 1, "y": 1, "z": 1}, {"node": "a", "x": 61, "y": 0, "z": 0},
                    {"node": "a", "x": 1.0, "y": 0, "z": 0}, {"group": "jarvis", "open": True}, {"group": "aitools", "open": 1},
                    {"reset": "yes"}, {}):
            with self.subTest(bad=bad), self.assertRaises(sphere.LayoutRefused):
                sphere.change(empty, bad)
        full = {"positions": {"n%d" % i: [0, 0, 0] for i in range(sphere.MAX_NODES)}, "open": []}
        with self.assertRaises(sphere.LayoutRefused) as cm:
            sphere.change(full, {"node": "one-more", "x": 0, "y": 0, "z": 0})
        self.assertEqual(cm.exception.code, 409)

    def test_the_2d_layout_migrates(self):
        old = json.dumps({"jarvis": [3, -6], "project:A": [-30, 9], "bad id!": [1, 1], "far": [900, 0], "x": [1.5, 2]})
        self.assertEqual(sphere.migrate_2d(old), {"jarvis": [1, 2, 0], "project:A": [-10, -3, 0]})
        self.assertEqual(sphere.migrate_2d("junk"), {})


class LayoutApi(unittest.TestCase):
    def test_token_validation_logging_and_migration(self):
        with temp_home() as (base, home, vols):
            folder = tempfile.mkdtemp(prefix="jx-sphere-")
            try:
                with db.Store(home, base, vols).connect() as conn:  # a D42 layout saved before this round
                    conn.execute("INSERT INTO engine_state (key, value, ts) VALUES (?, ?, datetime('now'))",
                                 (sphere.OLD_KEY, json.dumps({"jarvis": [3, 3]})))
                view = runtime.RuntimeView(home, allowed_base=base, resolver=vols)
                srv = server.GuiServer(0, folder, label_reader=lambda p: "AITOOLS", runtime_view=view,
                                       key_present=lambda p: False)
                threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
                try:
                    def req(method, path, body=None, token=True, origin=None, host=None):
                        c = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=10)
                        h = {"Host": host or "127.0.0.1:%d" % srv.server_port, "Content-Type": "application/json"}
                        if token:
                            h["X-Jarvis-Token"] = srv.token
                        if origin:
                            h["Origin"] = origin
                        c.request(method, path, body=json.dumps(body) if body is not None else None, headers=h)
                        r = c.getresponse()
                        data = json.loads(r.read() or b"{}")
                        c.close()
                        return r.status, data
                    self.assertEqual(req("GET", "/api/sphere/layout")[1],
                                     {"connected": True, "positions": {"jarvis": [1, -1, 0]}, "open": []}, "migrated")
                    move = {"node": "jarvis", "x": 3, "y": -2, "z": 5}
                    self.assertEqual(req("POST", "/api/sphere/layout", move, token=False)[0], 403)
                    self.assertEqual(req("POST", "/api/sphere/layout", move, origin="http://evil.example")[0], 403)
                    self.assertEqual(req("POST", "/api/sphere/layout", move, host="evil.example")[0], 403)
                    for bad in ({"node": "jarvis", "x": 3, "y": 1}, {"node": "jarvis", "x": 99, "y": 1, "z": 0},
                                {"group": "nope", "open": True}, {"reset": "yes"}):
                        with self.subTest(bad=bad):
                            self.assertEqual(req("POST", "/api/sphere/layout", bad)[0], 400)
                    status, data = req("POST", "/api/sphere/layout", move)
                    self.assertEqual((status, data["state"]["positions"]), (200, {"jarvis": [3, -2, 5]}),
                                     "the first write replaces the migrated picture with CJ's move on top of it")
                    req("POST", "/api/sphere/layout", {"group": "aitools", "open": True})
                    self.assertEqual(req("GET", "/api/sphere/layout")[1]["open"], ["aitools"])
                    status, data = req("POST", "/api/sphere/layout", {"reset": True})
                    self.assertEqual((status, data["state"]["positions"], data["state"]["open"]), (200, {}, ["aitools"]),
                                     "reset clears moved places, not which groups are open")
                    with db.Store(home, base, vols).connect() as conn:
                        rows = [(r["actor"], r["detail"]) for r in actionlog.rows(conn) if r["code"] == "layout"]
                    self.assertEqual(rows, [("cj_gui", "moved"), ("cj_gui", "open=aitools"), ("cj_gui", "reset")])
                    graph_data = req("GET", "/api/runtime")[1]
                    self.assertIn("sphere", graph_data)
                    self.assertEqual(graph_data["sphere"]["root"], "jarvis")
                    self.assertTrue(all("visual" in n and "home" in n for n in graph_data["sphere"]["nodes"]))
                finally:
                    srv.shutdown()
                    srv.server_close()
            finally:
                remove_fixture(folder)

    def test_not_connected_refuses_writes(self):
        view = runtime.RuntimeView(None)
        self.assertEqual(view.sphere_layout(), {"connected": False, "positions": {}, "open": []})
        with self.assertRaises(runtime.RuntimeRefused) as cm:
            view.set_sphere_layout({"reset": True})
        self.assertEqual(cm.exception.code, 409)


class CoreJs(unittest.TestCase):
    """sphere-core.js under node.js: the same file the page loads."""

    def setUp(self):
        if not NODE:
            self.skipTest("node.js is not installed here")

    def run_js(self, body):
        code = ("const core = require(%s);\nconst out = {};\n%s\nprocess.stdout.write(JSON.stringify(out));"
                % (json.dumps(str(STATIC / "sphere-core.js")), body))
        r = subprocess.run([NODE, "-e", code], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_visibility_under_closed_groups_and_event_lines(self):
        s = sphere.build(*graph())
        got = self.run_js("const ix = core.index(%s);\n"
                          "out.closed = core.visibleIds(ix, {});\n"
                          "out.core = core.visibleIds(ix, {'grp:core': true});\n"
                          "out.of = core.visibleOf(ix, 'site-finder', {});\n"
                          "out.ofOpen = core.visibleOf(ix, 'site-finder', {'prospecting-manager': true});\n"
                          "out.line = core.eventLine(ix, ['aitools-watcher', 'aitools'], {});\n"
                          "out.lineOpen = core.eventLine(ix, ['aitools-watcher', 'aitools'], {'grp:core': true});\n"
                          "out.same = core.eventLine(ix, ['prospecting-manager', 'site-finder'], {});\n"
                          "out.none = core.eventLine(ix, ['ghost', 'jarvis'], {});" % json.dumps(s))
        self.assertEqual(got["closed"], sorted(["jarvis"] + s["groups"]))
        self.assertEqual(got["core"], sorted(["jarvis", "aitools-watcher", "backup", "self-check"] +
                                             [g for g in s["groups"] if g != "grp:core"] + ["grp:core"]))
        self.assertEqual((got["of"], got["ofOpen"]), ("prospecting-manager", "site-finder"))
        self.assertEqual(got["line"], {"from": "grp:core", "to": "aitools"})
        self.assertEqual(got["lineOpen"], {"from": "aitools-watcher", "to": "aitools"})
        self.assertEqual(got["same"], {"flash": "prospecting-manager"}, "both ends inside one closed group: it flashes")
        self.assertEqual(got["none"], None)

    def test_badge_text_worst_snap_and_motion(self):
        got = self.run_js("out.t = core.countsText({idle: 3, failed: 2, paused: 1, running: 4});\n"
                          "out.e = core.countsText({});\n"
                          "out.w = core.worst({idle: 1, paused: 1});\n"
                          "out.s = [core.snap(2.4), core.snap(-2.6), core.snap(99), core.snap(-99)];\n"
                          "out.m = core.motion(true); out.n = core.motion(false);")
        self.assertEqual(got["t"], "2 failed / 1 paused / 4 running")
        self.assertEqual(got["e"], "empty")
        self.assertEqual(got["w"], "paused")
        self.assertEqual(got["s"], [2, -3, 60, -60])
        self.assertEqual((got["m"]["breathe"], got["m"]["ease"], got["m"]["dot"]), (False, False, False))
        self.assertEqual((got["n"]["breathe"], got["n"]["ease"], got["n"]["dot"]), (True, True, True))

    def test_labels_never_overlap_and_keep_priority(self):
        got = self.run_js(
            "const boxes = [];\n"
            "let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;\n"
            "for (let i = 0; i < 80; i++) boxes.push({id: 'n' + i, x: rnd() * 900, y: rnd() * 600, w: 60 + rnd() * 60, h: 18,"
            " priority: i === 5 ? 100 : i % 7 === 0 ? 70 : 10});\n"
            "const shown = core.placeLabels(boxes, 4);\n"
            "out.boxes = boxes; out.shown = Object.keys(shown);\n"
            "out.pair = Object.keys(core.placeLabels([{id: 'a', x: 0, y: 0, w: 50, h: 10, priority: 1},"
            " {id: 'b', x: 10, y: 0, w: 50, h: 10, priority: 9}], 4));\n"
            "out.prio = [core.priority({id: 'x', kind: 'service', visual: 'idle'}, null, 'x'),"
            " core.priority({id: 'x', kind: 'service', visual: 'failed'}, null, null),"
            " core.priority({id: 'g', kind: 'group', group: true, visual: 'idle'}, null, null)];")
        boxes = {b["id"]: b for b in got["boxes"]}
        shown = [boxes[i] for i in got["shown"]]
        self.assertIn("n5", got["shown"], "the focused one always shows")
        self.assertGreater(len(shown), 10)
        for i, a in enumerate(shown):
            for b in shown[i + 1:]:
                overlap = (abs(a["x"] - b["x"]) < (a["w"] + b["w"]) / 2 + 8 and abs(a["y"] - b["y"]) < (a["h"] + b["h"]) / 2 + 8)
                self.assertFalse(overlap, (a["id"], b["id"]))
        self.assertEqual(got["pair"], ["b"], "the higher priority wins the place")
        self.assertEqual(got["prio"], [100, 60, 70])


class PageCode(unittest.TestCase):
    def setUp(self):
        self.js = (STATIC / "sphere.js").read_text(encoding="utf-8")
        self.core = (STATIC / "sphere-core.js").read_text(encoding="utf-8")

    def test_three_from_the_vendored_file_only_and_no_markup_from_strings(self):
        self.assertEqual(re.findall(r'^import .* from "([^"]+)";', self.js, re.M), ["/vendor/three.module.min.js"])
        for text in (self.js, self.core):
            for bad in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function"):
                self.assertNotIn(bad, text)
            self.assertNotRegex(text, r"https?://")
            self.assertNotIn("fetch(", text, "reads and writes go through window.JarvisApi")
        self.assertNotIn("require(", self.core.split("module.exports")[0].split("if (typeof module")[0])

    def test_writes_go_only_to_the_layout_route(self):
        self.assertEqual(sorted(set(re.findall(r'api\.post\("([^"]+)"', self.js))), ["/api/sphere/layout"])
        self.assertIn('api.post("/api/sphere/layout", { node: id, x: at[0], y: at[1], z: at[2] })', self.js)
        self.assertIn('api.post("/api/sphere/layout", { reset: true })', self.js)
        self.assertIn('api.post("/api/sphere/layout", { group: id, open: open })', self.js)
        self.assertIn('window.UI.confirm({ title: "Reset the layout?"', self.js, "reset asks first")

    def test_pulses_only_from_new_action_log_rows(self):
        self.assertIn("if (st.lastId !== null) {  // only real action-log rows light a line, and only new ones", self.js)
        self.assertEqual(self.js.count("lightEvent("), 2, "one definition, one call in the events poll")
        self.assertEqual(self.js.count("st.pulses.push("), 1)
        self.assertEqual(self.js.count("st.flashes.push("), 1)

    def test_motion_rules(self):
        self.assertIn('window.matchMedia("(prefers-reduced-motion: reduce)")', self.js)
        self.assertIn("const MOTION = core.motion(reduce);", self.js)
        self.assertIn("window.requestAnimationFrame(frame)", self.js)
        self.assertNotIn("setInterval(frame", self.js)
        self.assertIn("const again = moving || st.drag || (breathing && !document.hidden);", self.js,
                      "no frames unless something moves")
        self.assertIn("if (MOTION.breathe && o.breathes)", self.js)
        self.assertIn("Math.min(window.devicePixelRatio || 1, 2)", self.js, "the pixel ratio is capped")

    def test_state_looks_and_the_fallback(self):
        for v in ("running", "idle", "off", "paused", "failed", "unmounted"):
            self.assertRegex(self.js, r"\b%s: [0-9.]+" % v)
        self.assertIn("st.tex.dashed", self.js, "not mounted is drawn hollow with a dashed ring")
        self.assertIn("This browser can't draw the 3D view. The Board tab lists everything.", self.js)
        self.assertIn("window.JarvisOverlay.open(id)", self.js, "a double-click opens the overlay")


if __name__ == "__main__":
    unittest.main()
