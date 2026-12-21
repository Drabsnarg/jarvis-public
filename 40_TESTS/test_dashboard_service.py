"""D37 / A107 part B2: the dashboard as a supervised service (10_DOCS/INSTALLER_DESIGN.md section 2).

- InProcess: jarvis_services.dashboard.serve() with the real GuiServer on an ephemeral 127.0.0.1
  port: /healthz and the beat, the stop on EOF, a busy port (its own exit, one refuse row), the
  About write refused in a release layout, AITOOLS unplugged ("not mounted here"), and the
  token / Host / Origin guards unchanged.
- Watch: jarvis_engine.dashboard.apply() ends a running dashboard whose beat stopped, and nothing else.
- UnderTheCore: a real core runs the REAL dashboard module through the fixed launcher (its own
  test registry entry, the shipped module and pin rule, a free port, a root on a drive letter that
  does not exist, so AITOOLS counts as unplugged): it beats; a kill is restarted with one WARN; a
  hung one (beat stopped) is ended and restarted; the tray path (CLI pause/resume --service
  dashboard) stops and starts it and tray-status shows it; a busy port ends in a WARN (never a
  CRITICAL) while the engine runs on. Loopback only; no real port 8765 is used.
"""
import http.client
import io
import json
import os
import re
import socket
import string
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import remove_fixture, temp_home  # noqa: E402
from runtime_support import FakeClock, only_launcher_spawns, wait_dead, wait_for  # noqa: E402
from jarvis_engine import actionlog, alerts, cli, config, control, core, dashboard, db, launcher, registry  # noqa: E402
from jarvis_gui import runtime, server as gui_server  # noqa: E402
from jarvis_services import base, dashboard as service  # noqa: E402


def missing_drive_root():
    for letter in reversed(string.ascii_uppercase[3:]):
        if not os.path.exists(letter + ":\\"):
            return letter + ":\\010_AITOOLS"
    raise unittest.SkipTest("every drive letter is in use")


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def get(port, path, host=None, headers=None, method="GET", body=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
    h = {"Host": host or "127.0.0.1:%d" % port}
    h.update(headers or {})
    try:
        c.request(method, path, body=body, headers=h)
        r = c.getresponse()
        return r.status, r.read()
    finally:
        c.close()


def rows(home, base, vols, kind=None):
    with db.Store(home, base, vols).connect() as conn:
        return [(r["kind"], r["node"], r["actor"], r["code"]) for r in actionlog.rows(conn, limit=5000)
                if kind is None or r["kind"] == kind]


class InProcess(unittest.TestCase):
    def setUp(self):
        h = temp_home()
        self.base, self.home, self.vols = h.__enter__()
        self.addCleanup(h.__exit__, None, None, None)
        ns = SimpleNamespace(name="dashboard", home=self.home, allowed_base=self.base, fs_write="-")
        self.ctx = base.Context(ns, resolver=self.vols, watch_stdin=False)
        self.root = missing_drive_root()

    def run_service(self, make_server=None, port=0, every_s=0.1, root=None, view_factory=runtime.RuntimeView):
        made = {}

        def make(p, r, **kwargs):
            srv = (make_server or gui_server.GuiServer)(p, r, **kwargs)
            made["srv"] = srv
            return srv
        box = {}
        t = threading.Thread(target=lambda: box.setdefault("rc", service.serve(self.ctx, port, root or self.root, every_s,
                                                                                make, view_factory)),
                             daemon=True)
        t.start()
        self.addCleanup(lambda: (self.ctx.stop.set(), t.join(10)))
        self.assertTrue(wait_for(lambda: "srv" in made or "rc" in box, 20))
        return made.get("srv"), t, box

    def test_healthz_and_the_beat_then_a_clean_stop(self):
        srv, t, box = self.run_service()
        port = srv.server_port
        self.assertEqual(get(port, "/healthz"), (200, b'{"ok": true}'))
        self.assertEqual(get(port, "/healthz", host="evil.example:%d" % port)[0], 404, "the Host guard covers it too")
        with db.Store(self.home, self.base, self.vols).connect() as conn:
            self.assertTrue(wait_for(lambda: dashboard.beat_age_s(conn) is not None, 10), "no beat")
            self.assertLess(dashboard.beat_age_s(conn), 5)
        self.assertIn(("run", "dashboard", "service", "serving"), rows(self.home, self.base, self.vols, "run"))
        self.ctx.stop.set()  # what closing stdin does
        t.join(10)
        self.assertEqual(box.get("rc"), 0)
        with self.assertRaises(OSError):
            get(port, "/healthz")

    def test_supervised_shutdown_closes_the_runtime_and_gmail_lifecycle(self):
        closed=[]; views=[]
        def make_view(*args,**kwargs):
            view=runtime.RuntimeView(*args,**kwargs)
            view._gmail_connector=SimpleNamespace(close=lambda:closed.append('gmail'))
            original=view.close
            def close():
                original();closed.append('view')
            view.close=close
            views.append(view)
            return view
        srv,t,box=self.run_service(view_factory=make_view)
        self.ctx.stop.set();t.join(10)
        self.assertEqual(box.get('rc'),0)
        self.assertEqual(closed,['gmail','view'])

    def test_no_beat_while_the_self_check_fails(self):
        with mock.patch.object(service, "self_check", return_value=False):
            ctx = self.ctx
            t = threading.Thread(target=service.beat_loop, args=(ctx, 1, 0.05, service.self_check), daemon=True)
            t.start()
            time.sleep(0.3)
            ctx.stop.set()
            t.join(5)
        with db.Store(self.home, self.base, self.vols).connect() as conn:
            self.assertIsNone(dashboard.beat_age_s(conn))

    def test_a_busy_port_exits_with_its_own_code(self):
        blocker = socket.socket()
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            blocker.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        blocker.bind(("127.0.0.1", 0))
        blocker.listen(1)
        self.addCleanup(blocker.close)
        srv, t, box = self.run_service(port=blocker.getsockname()[1])
        t.join(10)
        self.assertIsNone(srv)
        self.assertEqual(box["rc"], service.PORT_BUSY_EXIT)
        self.assertIn(("refuse", "dashboard", "service", "port_busy"), rows(self.home, self.base, self.vols, "refuse"))

    def test_unplugged_aitools_serves_not_mounted_here(self):
        srv, t, box = self.run_service()
        status, body = get(srv.server_port, "/api/workspaces")
        self.assertEqual(status, 200)
        banner = json.loads(body)["plain"]["banner"]
        self.assertIn("not mounted here", banner)
        self.assertTrue(banner.endswith("Nothing was read."))

    def test_about_write_is_refused_in_a_release_layout(self):
        rel = tempfile.mkdtemp(prefix="jx-rel-")
        self.addCleanup(remove_fixture, rel)
        path = Path(rel, "releases", "v1.0.3", "10_DOCS", "PROJECT_ABOUT.json")
        path.parent.mkdir(parents=True)
        path.write_text("{}", encoding="utf-8")
        aitools = Path(rel, "AITOOLS")
        (aitools / "ALPHA" / ".git").mkdir(parents=True)  # a known project, so the request reaches the write check
        srv, t, box = self.run_service(
            make_server=lambda p, r, **kwargs: gui_server.GuiServer(p, r, **kwargs, about_path=path,
                                                                    label_reader=lambda _p: "AITOOLS"),
            root=str(aitools))
        status, body = get(srv.server_port, "/api/about", method="POST", body=b'{"project": "ALPHA", "action": "confirm"}',
                           headers={"X-Jarvis-Token": srv.token, "Content-Type": "application/json"})
        self.assertEqual(status, 409, body)
        self.assertIn("never from a deployed Jarvis", json.loads(body)["error"])
        self.assertEqual(path.read_text(encoding="utf-8"), "{}")

    def test_the_post_guards_are_unchanged(self):
        srv, t, box = self.run_service()
        port = srv.server_port
        payload = b'{"target": "all"}'
        ct = {"Content-Type": "application/json"}
        self.assertEqual(get(port, "/api/runtime/pause", method="POST", body=payload, headers=ct)[0], 403)  # no token
        self.assertEqual(get(port, "/api/runtime/pause", method="POST", body=payload,
                             headers=dict(ct, **{"X-Jarvis-Token": srv.token, "Origin": "http://evil.example"}))[0], 403)
        self.assertEqual(get(port, "/api/runtime/pause", method="POST", body=payload, host="evil.example",
                             headers=dict(ct, **{"X-Jarvis-Token": srv.token}))[0], 403)
        self.assertEqual(srv.server_address[0], "127.0.0.1")


class Watch(unittest.TestCase):
    """dashboard.apply() on a stand-in core."""

    def setUp(self):
        h = temp_home()
        base_, home, vols = h.__enter__()
        self.addCleanup(h.__exit__, None, None, None)
        cm = db.Store(home, base_, vols).connect()
        self.conn = cm.__enter__()
        self.addCleanup(cm.__exit__, None, None, None)
        self.killed, self.logged = [], []
        job = SimpleNamespace(terminate=lambda: self.killed.append("job"))
        self.node = SimpleNamespace(state="running", since=0.0, run=SimpleNamespace(pid=4242, job=job, proc=None))
        self.clock = FakeClock(1000.0)
        self.core = SimpleNamespace(sup=SimpleNamespace(nodes={"dashboard": self.node}), conn=self.conn, clock=self.clock,
                                    wall=time.time, log=lambda *a, **k: self.logged.append((a, k)))

    def test_no_beat_after_the_grace_ends_it(self):
        self.assertEqual(dashboard.apply(self.core), "ended")
        self.assertEqual(self.killed, ["job"])
        self.assertEqual(self.logged[0][0], ("stop", "dashboard", "core"))
        self.assertEqual(self.logged[0][1]["code"], "dashboard_hung")

    def test_a_fresh_beat_keeps_it(self):
        dashboard.beat(self.conn)
        self.assertIsNone(dashboard.apply(self.core))
        self.assertEqual(self.killed, [])

    def test_a_young_dashboard_gets_its_grace(self):
        self.node.since = self.clock() - dashboard.STALE_S + 1
        self.assertIsNone(dashboard.apply(self.core))

    def test_a_beat_older_than_this_start_does_not_count(self):
        dashboard.beat(self.conn, wall=time.time() - 30)  # fresh by age, but from before this start
        self.node.since = self.clock() - (dashboard.STALE_S + 5)
        with mock.patch.object(dashboard, "STALE_S", 20):
            self.node.since = self.clock() - 25  # up 25 s, beat 30 s old: from an earlier run
            self.assertEqual(dashboard.apply(self.core), "ended")

    def test_a_stale_beat_ends_it(self):
        dashboard.beat(self.conn, wall=time.time() - dashboard.STALE_S - 10)
        self.assertEqual(dashboard.apply(self.core), "ended")

    def test_only_a_running_dashboard(self):
        for state in ("paused", "stopped", "failed", "backoff"):
            self.node.state = state
            self.assertIsNone(dashboard.apply(self.core))
        self.core.sup.nodes = {}
        self.assertIsNone(dashboard.apply(self.core))
        self.assertEqual(self.killed, [])


class UnderTheCore(unittest.TestCase):
    def setUp(self):
        h = temp_home()
        self.base, self.home, self.vols = h.__enter__()
        self.addCleanup(h.__exit__, None, None, None)
        self.folder = tempfile.mkdtemp(prefix="jx-dashreg-")
        self.addCleanup(remove_fixture, self.folder)
        self.port = free_port()
        self.clock = FakeClock()
        self.cores = []
        self.child_errors = open(os.path.join(self.folder, 'child.stderr'), 'w+b')
        self.addCleanup(self.child_errors.close)
        self.addCleanup(self._stop)

    def launch_fixture(self, *args, **kwargs):
        # The parent injects FakeVolumes. Propagate ONLY those synthetic volume
        # identities to its isolated child; all native path/link/file checks stay
        # active. Production BOOT and data-root guards are never changed on disk.
        boot = launcher.BOOT.replace('import runpy', '''
from jarvis_engine import dataroot
class FixtureVolumes(dataroot.WindowsVolumes):
    def volume_of(self, path):
        return dataroot.Volume('fixture-os', 3084, 'Windows')
    def aitools_volumes(self):
        return [dataroot.Volume('fixture-aitools', 41377, 'AITOOLS')]
dataroot.WindowsVolumes = FixtureVolumes
import runpy''')
        kwargs['stderr'] = self.child_errors
        with mock.patch.object(launcher, 'BOOT', boot):
            return launcher.launch(*args, **kwargs)

    def _stop(self):
        for c in self.cores:
            with only_launcher_spawns():
                c.shutdown()
        self.child_errors.flush()
        self.child_errors.seek(0)
        detail = self.child_errors.read().decode('utf-8', 'replace')
        if detail:
            print('Synthetic dashboard child stderr:\n' + detail, file=sys.stderr)

    def registry(self, beat="0.5", max_restarts=5):
        shipped = registry.load(job_functions=tuple(core.JOB_FUNCTIONS)).entries["dashboard"]
        entry = {"module": shipped.module, "args": ["--port", str(self.port), "--root", missing_drive_root(),
                                                    "--beat", beat],
                 "packages": list(shipped.packages), "sha256": shipped.sha256, "parent": "jarvis",
                 "data_class": "sensitive", "cap_per_day": 0, "fs_write": [], "restart": "always",
                 "max_restarts": max_restarts, "window_s": 3600, "autostart": True, "optional": True}
        path = os.path.join(self.folder, "registry.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"format": registry.FORMAT, "services": {"dashboard": entry}, "jobs": {}}, f)
        return registry.load(path, job_functions=tuple(core.JOB_FUNCTIONS))

    def start(self, reg):
        with only_launcher_spawns():
            c = core.Core(self.home, reg, allowed_base=self.base, resolver=self.vols, clock=self.clock, grace_s=2.0,
                          launch=self.launch_fixture)
            self.cores.append(c)
            c.start()
            c.tick()
        return c

    def tick(self, c, advance=0.0):
        self.clock.t += advance
        with only_launcher_spawns():
            c.tick()

    def node(self, c):
        return c.sup.nodes["dashboard"]

    def beat_age(self):
        with db.Store(self.home, self.base, self.vols).connect() as conn:
            return dashboard.beat_age_s(conn)

    def answering(self):
        try:
            return get(self.port, "/healthz")[0] == 200
        except OSError:
            return False

    def warn_alerts(self, code):
        with db.Store(self.home, self.base, self.vols).connect() as conn:
            return [(a["level"], a["code"]) for a in alerts.listing(conn, ("open", "closed", "acked"), limit=100)
                    if a["node"] == "dashboard" and a["code"] == code]

    def cli(self, *argv):
        out = io.StringIO()
        code = cli.main(list(argv), environ={"JARVIS_HOME": self.home}, allowed_base=self.base, resolver=self.vols,
                        reg=self.cores[0].reg, out=out, require_release=False, task_query=lambda: "not installed")
        return code, out.getvalue()

    def test_starts_beats_and_a_kill_is_restarted_with_one_warn(self):
        c = self.start(self.registry())
        self.assertEqual(self.node(c).state, "running")
        self.assertTrue(wait_for(self.answering, 30), "the real dashboard process never answered")
        self.assertTrue(wait_for(lambda: self.beat_age() is not None, 15), "no beat from the real process")
        first = self.node(c).run.pid
        self.node(c).run.job.terminate()
        self.assertTrue(wait_dead(first))
        self.assertTrue(wait_for(lambda: self.node(c).run.proc.poll() is not None, 15))
        self.tick(c)  # the exit is seen; a restart is due after the backoff
        self.tick(c, advance=5)
        self.assertEqual(self.node(c).state, "running")
        self.assertNotEqual(self.node(c).run.pid, first)
        self.assertEqual(self.warn_alerts("service_restarted"), [("warn", "service_restarted")])
        self.assertTrue(wait_for(self.answering, 30), "the restarted dashboard never answered")

    @unittest.skipUnless(os.name == "nt", "packaged psutil extension is Windows-only")
    def test_isolated_installed_dashboard_collects_real_metrics_and_component_health(self):
        c = self.start(self.registry())
        self.assertTrue(wait_for(self.answering, 30), "the real dashboard process never answered")
        status, page = get(self.port, "/")
        self.assertEqual(status, 200)
        token_match = re.search(rb'<meta name="jarvis-token" content="([^"]+)"', page)
        self.assertIsNotNone(token_match, "dashboard token was not injected")
        headers = {"X-Jarvis-Token": token_match.group(1).decode("ascii"),
                   "Origin": "http://127.0.0.1:%d" % self.port}
        status, raw = get(self.port, "/api/system-monitor", headers=headers)
        self.assertEqual(status, 200)
        data = json.loads(raw)
        self.assertEqual(data["source"], "local Windows")
        self.assertEqual(data["state"], "current")
        self.assertIsNotNone(data["metrics"]["memory_percent"]["value"])
        self.assertIsNotNone(data["metrics"]["uptime_s"]["value"])
        self.assertTrue(data["disks"])
        self.assertEqual(data["health"]["state"], "unhealthy")  # the test's simulated clock is intentionally not wall time
        self.assertTrue(any(component["name"] == "Jarvis core" for component in data["health"]["components"]))
        self.assertNotIn("command_line", raw.decode("utf-8"))
        status, raw = get(self.port, "/api/system-monitor/settings", method="POST",
                          body=b'{"refresh_s":2}', headers=dict(headers, **{"Content-Type":"application/json"}))
        self.assertEqual(status, 200, raw)
        self.assertEqual(json.loads(raw)["settings"]["refresh_s"], 2)
        time.sleep(2.1)
        status, raw = get(self.port, "/api/system-monitor", headers=headers)
        self.assertEqual(status, 200)
        data = json.loads(raw)
        self.assertEqual(data["settings"]["refresh_s"], 2)
        self.assertIsNotNone(data["metrics"]["cpu_percent"]["value"], "CPU requires two real counter samples")

    def test_a_hung_dashboard_is_ended_and_restarted(self):
        c = self.start(self.registry(beat="1000"))  # beats once at start, then not for 1000 s: "hung"
        self.assertTrue(wait_for(lambda: self.beat_age() is not None, 30))
        first = self.node(c).run.pid
        with mock.patch.object(dashboard, "STALE_S", 2):
            time.sleep(2.5)
            self.tick(c, advance=3)  # up 3 s by the core's clock, beat 2.5 s old
            self.assertTrue(wait_dead(first), "the hung dashboard was not ended")
            self.assertTrue(wait_for(lambda: self.node(c).run.proc.poll() is not None, 15))
            self.assertIn(("stop", "dashboard", "core", "dashboard_hung"), rows(self.home, self.base, self.vols, "stop"))
            self.tick(c)
            self.tick(c, advance=5)
        self.assertEqual(self.node(c).state, "running")
        self.assertNotEqual(self.node(c).run.pid, first)
        self.assertEqual(self.warn_alerts("service_restarted"), [("warn", "service_restarted")])

    def test_the_tray_path_stops_and_starts_it(self):
        c = self.start(self.registry())
        self.assertTrue(wait_for(self.answering, 30))
        pid = self.node(c).run.pid
        code, text = self.cli("pause", "--service", "dashboard")
        self.assertEqual(code, 0, text)
        self.tick(c)
        self.assertEqual(self.node(c).state, "paused")
        self.assertTrue(wait_dead(pid))
        self.assertFalse(self.answering())
        st = json.loads(self.cli("tray-status")[1])
        self.assertTrue(st["dashboard"]["paused"])
        self.assertTrue(st["core_running"] is False or st["core_running"] is True)
        code, text = self.cli("resume", "--service", "dashboard")
        self.assertEqual(code, 0, text)
        self.tick(c)
        self.assertEqual(self.node(c).state, "running")
        self.assertTrue(wait_for(self.answering, 30))
        self.assertFalse(json.loads(self.cli("tray-status")[1])["dashboard"]["paused"])

    def test_a_busy_port_ends_in_a_warn_and_the_engine_runs_on(self):
        blocker = socket.socket()
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            blocker.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        blocker.bind(("127.0.0.1", self.port))
        blocker.listen(1)
        self.addCleanup(blocker.close)
        c = self.start(self.registry(max_restarts=2))
        for _ in range(40):
            run = self.node(c).run
            if run is not None:
                run.proc.wait(30)  # the service exits 3 at once (port busy)
            self.tick(c, advance=120)
            if self.node(c).state == "failed":
                break
        self.assertEqual(self.node(c).state, "failed")
        self.assertEqual(self.warn_alerts("max_restarts"), [("warn", "max_restarts")], "optional: never CRITICAL")
        self.assertIn(("refuse", "dashboard", "service", "port_busy"), rows(self.home, self.base, self.vols, "refuse"))
        with db.Store(self.home, self.base, self.vols).connect() as conn:
            self.assertTrue(control.core_alive(conn)[0], "the engine runs on")
            self.assertFalse([a for a in alerts.listing(conn, ("open",), limit=100) if a["level"] == "critical"])


class TrayStatus(unittest.TestCase):
    def test_colours(self):
        with temp_home() as (base_, home, vols):
            reg = registry.load(job_functions=tuple(core.JOB_FUNCTIONS))
            out = io.StringIO()
            cli.main(["tray-status"], environ={"JARVIS_HOME": home}, allowed_base=base_, resolver=vols, reg=reg, out=out,
                     require_release=False)
            st = json.loads(out.getvalue())
            self.assertEqual((st["status"], st["core_running"], st["paused"]), ("red", False, False))
            self.assertEqual(st["dashboard"]["state"], "not running")
            with db.Store(home, base_, vols).connect() as conn:
                control.write_core_tick(conn)
                actionlog.ActionLog(conn, list(reg.entries)).write("health", "self-check", "scheduler", code="ok")
                dashboard.beat(conn)
                st = cli.tray_status(conn, reg, cli.tree.Tree(config.load(), reg))
                self.assertEqual((st["status"], st["text"]), ("green", "Jarvis is healthy."))
                self.assertLess(st["dashboard"]["beat_age_s"], 5)
                control.pause(conn, control.ALL, "cj_cli", list(reg.entries))
                st = cli.tray_status(conn, reg, cli.tree.Tree(config.load(), reg))
                self.assertEqual((st["status"], st["paused"]), ("amber", True))
                actionlog.ActionLog(conn, list(reg.entries)).write("health", "self-check", "scheduler", code="degraded")
                self.assertEqual(cli.tray_status(conn, reg, cli.tree.Tree(config.load(), reg))["status"], "red")


if __name__ == "__main__":
    unittest.main()
