"""Step 3 components 12-14: the runtime API on the GUI server, the network view and its pause /
resume controls (STEP3_DESIGN section 8; D24 Step 3 items 3, 5 and 6; D23).

A real GuiServer on 127.0.0.1 (port chosen by the OS) over a disposable fixture AITOOLS root (a
fake label answer), a real core on a temp data root running a fixture service, and the REAL
watcher code (run_once with a real service Context, in-process) producing the mount rows and the
summary. Every node and event checked here comes from that real state."""
import http.client
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import AITOOLS_VOL, remove_fixture, temp_home  # noqa: E402
from runtime_support import FixtureCode, only_launcher_spawns, wait_dead  # noqa: E402
from jarvis_engine import actionlog, core, db  # noqa: E402
from jarvis_gui import runtime, server  # noqa: E402
from jarvis_services import aitools_watcher, base  # noqa: E402

PAYLOAD = "<script>alert(1)</script><img src=x onerror=alert(2)> & \"quotes\""
STATIC = Path(__file__).resolve().parents[1] / "20_SRC" / "jarvis_gui" / "static"


class Vols:
    def __init__(self, found):
        self.found = found

    def aitools_volumes(self):
        return self.found


class Api(unittest.TestCase):
    def setUp(self):
        self.fx = FixtureCode()
        self.addCleanup(self.fx.__exit__)
        h = temp_home()
        self.base, self.home, self.vols = h.__enter__()
        self.addCleanup(h.__exit__, None, None, None)
        self.root = tempfile.mkdtemp(prefix="jx-aitools-")
        self.fixture_letter = os.path.splitdrive(self.root)[0][0].upper()
        self.addCleanup(remove_fixture, self.root)
        for name in ("ALPHA", "BETA"):
            os.makedirs(os.path.join(self.root, name, ".git"))
        self.reg = self.fx.load(
            {"aitools-watcher": self.fx.service("sleeper", fs_write=["watcher"], description=PAYLOAD),
             "worker": self.fx.service("sleeper", parent="aitools-watcher")},
            jobs={"self-check": {"function": "selfcheck", "every_s": 300, "parent": "jarvis", "runs_while_paused": True,
                                 "effects": "none", "description": "Checks health."}},
            job_functions=tuple(core.JOB_FUNCTIONS))
        self.pids = set()
        self.core = None

    def tearDown(self):
        if self.core:
            self.core.shutdown()
        if getattr(self, "srv", None):
            self.srv.shutdown()
            self.srv.server_close()
        for pid in self.pids:
            self.assertTrue(wait_dead(pid))

    def serve(self, connected=True):
        import threading
        view = runtime.RuntimeView(self.home if connected else None, allowed_base=self.base, resolver=self.vols, reg=self.reg)
        self.srv = server.GuiServer(0, self.root, label_reader=lambda p: "AITOOLS", runtime_view=view)
        threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        return view

    def start_core(self):
        with only_launcher_spawns():
            self.core = core.Core(self.home, self.reg, allowed_base=self.base, resolver=self.vols, grace_s=1.0).start()
            self.core.tick()
        for st in self.core.sup.status().values():
            if st["pid"]:
                self.pids.add(st["pid"])

    def watch(self, found, runs=1):
        """The real watcher pass, in-process, writing through a real service Context."""
        ns = base.parser("t").parse_args(["--name", "aitools-watcher", "--home", self.home, "--allowed-base", self.base,
                                          "--fs-write", "watcher"])
        ctx = base.Context(ns, resolver=self.vols, watch_stdin=False)
        last = getattr(self, "_last_mount", None)
        for _ in range(runs):
            last = aitools_watcher.run_once(ctx, self.root, last, 1, volumes=Vols(found), label_reader=lambda p: "AITOOLS",
                                            letters=lambda g: ([self.fixture_letter], 1))
        self._last_mount = last

    def request(self, method, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.server_port, timeout=60)
        h = {"Host": "127.0.0.1:%d" % self.srv.server_port}
        h.update(headers or {})
        data = None
        if body is not None:
            data = body if isinstance(body, bytes) else json.dumps(body).encode()
            h.setdefault("Content-Type", "application/json")
            h["Content-Length"] = str(len(data))
        c.request(method, path, body=data, headers=h)
        r = c.getresponse()
        out = r.status, dict(r.getheaders()), r.read()
        c.close()
        return out

    def get_json(self, path):
        status, headers, body = self.request("GET", path)
        self.assertEqual(status, 200)
        self.assertTrue(headers["Content-Type"].startswith("application/json"))
        self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
        return json.loads(body)

    def post(self, path, body, token=True, headers=None):
        h = {"X-Jarvis-Token": self.srv.token} if token else {}
        h.update(headers or {})
        status, _, raw = self.request("POST", path, body, h)
        return status, json.loads(raw)

    def nodes(self, g):
        return {n["id"]: n for n in g["nodes"]}

    # ------------------------------------------------------------ graph (component 12)
    def test_not_connected_shows_the_registry_tree_and_refuses_controls(self):
        self.serve(connected=False)
        g = self.get_json("/api/runtime")
        self.assertFalse(g["connected"])
        self.assertIn("JARVIS_HOME is not set", g["reason"])
        n = self.nodes(g)
        self.assertEqual(n["aitools-watcher"]["state"], "not running")
        self.assertEqual(n["aitools"]["state"], "unknown")
        self.assertFalse(n["aitools"]["lit"])
        status, j = self.post("/api/runtime/pause", {"target": "all"})
        self.assertEqual(status, 409)
        self.assertIn("isn't connected", j["error"])
        self.assertEqual(self.get_json("/api/runtime/events?after=0")["events"], [])

    def test_graph_is_built_only_from_real_state(self):
        self.serve()
        self.start_core()
        self.watch([AITOOLS_VOL])
        g = self.get_json("/api/runtime")
        n = self.nodes(g)
        want = {"jarvis", "aitools-watcher", "worker", "self-check", "aitools", "project:ALPHA", "project:BETA",
                "provider:groq", "provider:cerebras", "provider:openrouter", "provider:claude", "provider:codex",
                "provider:ollama",  # D34: the shipped local provider, drawn off while its switch is off
                "brain"}  # D38: the AI brain node (from the engine config and its DB settings)
        self.assertEqual(set(n), want)  # nothing invented: registry, config, watcher, the GUI's own project list
        self.assertEqual(n["jarvis"]["kind"], "root")
        self.assertEqual((n["aitools-watcher"]["state"], n["worker"]["state"]), ("running", "running"))
        for p in ("groq", "cerebras", "openrouter", "claude", "ollama"):
            self.assertTrue(n["provider:" + p]["disabled"])
        for node in g["nodes"]:
            self.assertEqual(set(node["tabs"]), {"use", "supervise", "stats"}, node["id"])
            self.assertEqual(node["tabs"]["stats"].get("model_cost", runtime.MODEL_COST_NOTE), runtime.MODEL_COST_NOTE)
        edges = {(e["from"], e["to"]): e["kind"] for e in g["edges"]}
        ids = set(n)
        self.assertTrue(all(a in ids and b in ids for a, b in edges))
        self.assertEqual(edges[("aitools-watcher", "aitools")], "watch")
        self.assertEqual(edges[("aitools", "project:ALPHA")], "watch")
        self.assertEqual(edges[("jarvis", "aitools-watcher")], "control")
        self.assertEqual(edges[("aitools-watcher", "worker")], "control")
        self.assertEqual(edges[("jarvis", "brain")], "provider")  # D38: the AI brain node sits between them
        self.assertEqual(edges[("brain", "provider:groq")], "provider")
        self.assertEqual(n["aitools-watcher"]["tabs"]["use"]["what"], PAYLOAD)  # text as data; the page uses textContent
        self.assertEqual(n["aitools-watcher"]["tabs"]["use"]["last_result"]["projects"], 2)
        self.assertEqual(n["aitools-watcher"]["tabs"]["supervise"]["limits"]["folders"], ["watcher"])
        self.assertEqual(n["self-check"]["tabs"]["supervise"]["every"], "5 min")

    def test_plugging_the_drive_in_lights_its_node(self):
        """D24 Step 3 item 3, with the watcher's real mount logic and injected volume answers."""
        self.serve()
        self.start_core()
        self.watch([])
        n = self.nodes(self.get_json("/api/runtime"))
        self.assertEqual((n["aitools"]["state"], n["aitools"]["lit"]), ("not_mounted_here", False))
        self.watch([AITOOLS_VOL])  # plugged in
        n = self.nodes(self.get_json("/api/runtime"))
        self.assertEqual((n["aitools"]["state"], n["aitools"]["lit"], n["aitools"]["tabs"]["supervise"]["letter"]),
                         ("mounted", True, self.fixture_letter))
        self.watch([])  # unplugged again
        self.assertFalse(self.nodes(self.get_json("/api/runtime"))["aitools"]["lit"])

    def test_events_are_action_log_rows_with_their_edge(self):
        self.serve()
        self.start_core()
        first = self.get_json("/api/runtime/events?after=-1")
        self.assertEqual(first["events"], [])  # the first poll only learns where the log is
        self.watch([AITOOLS_VOL])
        ev = self.get_json("/api/runtime/events?after=%d" % first["last_id"])
        with db.Store(self.home, self.base, self.vols).connect() as conn:
            real = actionlog.rows(conn, after=first["last_id"])
        self.assertEqual([e["id"] for e in ev["events"]], [r["id"] for r in real])
        self.assertEqual([(e["kind"], e["edge"]) for e in ev["events"]],
                         [("watch", ["aitools-watcher", "aitools"]), ("run", ["aitools-watcher", "aitools"])])
        for bad in ("/api/runtime/events?after=x", "/api/runtime/events?after=1&x=2", "/api/runtime/events?after=1&after=2"):
            self.assertEqual(self.request("GET", bad)[0], 404)

    # ------------------------------------------------------------ controls (components 12 and 14)
    def test_pause_and_resume_from_the_gui_are_guarded_logged_and_work(self):
        self.serve()
        self.start_core()
        port = self.srv.server_port
        refusals = [
            (dict(token=False), 403), (dict(headers={"X-Jarvis-Token": "wrong"}), 403),
            (dict(headers={"Origin": "http://evil.example"}), 403), (dict(headers={"Host": "evil.example:%d" % port}), 403),
            (dict(headers={"Content-Type": "text/plain"}), 415)]
        for kw, code in refusals:
            with self.subTest(kw=kw):
                self.assertEqual(self.post("/api/runtime/pause", {"target": "all"}, **kw)[0], code)
        self.assertEqual(self.post("/api/runtime/pause", {"target": "nope"})[0], 404)
        self.assertEqual(self.post("/api/runtime/pause", {"nothing": 1})[0], 400)
        self.assertEqual(self.request("GET", "/api/runtime/pause")[0], 405)
        with db.Store(self.home, self.base, self.vols).connect() as conn:
            self.assertNotIn("pause", [r["kind"] for r in actionlog.rows(conn)])  # nothing refused was logged as done
        status, j = self.post("/api/runtime/pause", {"target": "worker"})
        self.assertEqual((status, j["state"]["state"]), (200, "paused"))
        self.core.tick()
        self.assertEqual(self.core.sup.status()["worker"]["state"], "paused")
        status, j = self.post("/api/runtime/pause", {"target": "all"})
        self.assertEqual(status, 200)
        self.assertIn("nothing restarts until you resume", j["message"])
        self.core.tick()
        self.assertEqual({v["state"] for v in self.core.sup.status().values()}, {"paused"})
        status, j = self.post("/api/runtime/resume", {"target": "worker"})
        self.assertEqual(status, 409)  # its engine is still paused
        self.assertEqual(self.post("/api/runtime/resume", {"target": "all"})[0], 200)
        self.assertEqual(self.post("/api/runtime/resume", {"target": "worker"})[0], 200)
        self.core.tick()
        self.assertEqual(self.core.sup.status()["worker"]["state"], "running")
        self.pids.update(v["pid"] for v in self.core.sup.status().values() if v["pid"])
        with db.Store(self.home, self.base, self.vols).connect() as conn:
            gui = [(r["kind"], r["node"], r["code"]) for r in actionlog.rows(conn, limit=1000) if r["actor"] == "cj_gui"]
        self.assertEqual(gui, [("pause", "worker", "requested"), ("pause", "jarvis", "requested"),
                               ("policy_denial", "worker", "parent_paused"), ("resume", "jarvis", "requested"),
                               ("resume", "worker", "requested")])
        n = self.nodes(self.get_json("/api/runtime"))
        self.assertEqual(n["jarvis"]["state"], "running")

    def test_the_terminal_endpoint_is_unchanged(self):
        self.serve()
        self.assertEqual(self.request("GET", "/api/open-terminal")[0], 405)
        self.assertEqual(self.post("/api/open-terminal", {"project_id": "ALPHA"}, token=False)[0], 403)


class Page(unittest.TestCase):
    """The node controls' page code, read as text (component 13/14; D47: controls.js replaced network.js)."""

    def setUp(self):
        self.js = (STATIC / "controls.js").read_text(encoding="utf-8").replace("\r\n", "\n")
        self.html = (STATIC / "index.html").read_text(encoding="utf-8")

    def body(self, fn):
        start = self.js.index("function %s(" % fn)
        return self.js[start:self.js.index("\n  }\n", start)]

    def test_the_sphere_is_the_one_view(self):
        """D45: the network list is merged into the one 3D sphere; the Board tab lists every part as text."""
        self.assertNotIn('id="network"', self.html)
        self.assertNotIn('id="view-network"', self.html)
        self.assertNotIn('src="/network.js"', self.html)
        self.assertIn('<main id="sphere" class="sphere-stage"', self.html)
        self.assertIn('id="board-nodes"', self.html)

    def test_no_html_injection_and_no_outside_urls(self):
        for bad in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function"):
            self.assertNotIn(bad, self.js)
        self.assertEqual(re.findall(r"https?://[^\"' ]+", self.js), [])

    def test_controls_ask_the_core_and_are_off_when_not_connected(self):
        """Pause all / Resume all and Stop / Start <service> only POST CJ's request; nothing when not connected."""
        tab = self.body("controlsTab")
        self.assertIn('if (!connected) { panel.appendChild(el("p", "g-muted", "Jarvis\'s engine isn\'t connected to this page, '
                      'so nothing here can be changed.")); return; }', tab)
        self.assertIn('pauseResume(paused ? "resume" : "pause", "all")', tab)
        self.assertIn('pauseResume(off ? "resume" : "pause", g.id, n.label)', tab)
        pr = self.body("pauseResume")
        self.assertIn('UI.write("/api/runtime/" + action, { target: target })', pr)


if __name__ == "__main__":
    unittest.main()
