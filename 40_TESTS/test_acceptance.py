"""Audit S4B-05: the approved acceptance fixture and CJ's acceptance commands.

The registry ships one tiny service, "acceptance-fixture" (autostart false, the normal restart
policy), that does nothing but write a heartbeat file in its own data folder. CJ drives it only with
`jarvis acceptance start-fixture | stop-fixture | kill-fixture`: the command records a short-lived
request, and the RUNNING core acts on it at its next tick through the supervisor and the fixed
launcher (start), a supervised stop (stop), or by ending the process it holds as if it crashed
(kill), so detection, restart and finally the one urgent alert at the restart limit are the real
paths. These tests use a fixture service on a disposable code root and data root, fake alert
channels and fake clocks; one test starts the REAL shipped fixture module through the fixed launcher
on a temp data root. None of this is the physical go-live check (g)-(f) on the deployed host."""
import datetime as dt
import io
import json
import os
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from alert_support import FakeSecretBackend, fake_channels  # noqa: E402
from engine_support import config_dict, temp_home  # noqa: E402
from runtime_support import FakeClock, only_launcher_spawns, wait_dead, wait_for  # noqa: E402
from test_runtime_killswitch import CoreCase  # noqa: E402
from jarvis_engine import (acceptance, actionlog, alerts, cli, config, control, core, keystore, launcher,  # noqa: E402
                           registry)

FIX = acceptance.FIXTURE
DISPATCH = {"function": "alert_dispatch", "every_s": 30, "parent": "jarvis", "effects": "alerts"}


class Commands(CoreCase):
    def services_dict(self):
        return {FIX: self.fx.service("sleeper", autostart=False, max_restarts=2, window_s=600)}

    def setUp(self):
        super().setUp()
        self.reg = self.fx.load(self.services_dict(), jobs={"dispatch": DISPATCH}, job_functions=tuple(core.JOB_FUNCTIONS))
        self.cfg = config.load(config_dict())
        self.wall = FakeClock(dt.datetime(2026, 10, 21, 12, 0).timestamp())  # outside quiet hours
        self.ch = fake_channels()

    def cli(self, *argv, reg=None):
        out = io.StringIO()
        code = cli.main(list(argv), environ={"JARVIS_HOME": self.home}, allowed_base=self.base, resolver=self.vols,
                        reg=reg or self.reg, cfg=self.cfg, out=out, require_release=False,
                        secrets=keystore.AlertSecrets(FakeSecretBackend()), task_query=lambda: "not installed",
                        wall=self.wall)
        return code, out.getvalue()

    def core(self):
        return self.new_core(wall=self.wall, channels=self.ch, cfg=self.cfg)

    def state(self, c):
        return c.sup.status()[FIX]["state"]

    def rows(self, c):
        return [(r["kind"], r["actor"], r["code"]) for r in actionlog.rows(c.conn, limit=1000) if r["node"] == FIX]

    def step(self, c, s=1.0):
        self.clock.advance(s)
        self.wall.advance(s)
        c.tick()

    def test_autostart_is_off_and_start_and_stop_go_through_the_core(self):
        c = self.core()
        self.assertEqual(self.state(c), "stopped", "the fixture never starts by itself")
        code, text = self.cli("acceptance", "start-fixture")
        self.assertEqual(code, 0, text)
        self.assertIn("Asked Jarvis to start the acceptance fixture", text)
        self.assertEqual(self.state(c), "stopped", "the command itself starts nothing")
        self.step(c)
        self.assertEqual(self.running(c), {FIX})
        self.assertIn(("run", "cj_cli", "request_start"), self.rows(c))
        self.assertIn(("start", "cj_cli", "acceptance"), self.rows(c))
        pid = c.sup.status()[FIX]["pid"]
        code, text = self.cli("acceptance", "stop-fixture")
        self.assertEqual(code, 0, text)
        self.step(c)
        self.assertEqual(self.state(c), "stopped")
        self.assertTrue(wait_dead(pid))
        for _ in range(3):
            self.step(c, 30)
        self.assertEqual(self.state(c), "stopped", "a stopped fixture is not restarted")

    def test_kill_is_detected_and_restarted_then_one_urgent_alert_at_the_limit(self):
        c = self.core()
        self.cli("acceptance", "start-fixture")
        self.step(c)
        for n in range(1, 4):  # max_restarts=2: the third kill is the one past the limit
            self.running(c)
            pid = c.sup.status()[FIX]["pid"]
            code, text = self.cli("acceptance", "kill-fixture")
            self.assertEqual(code, 0, text)
            self.step(c)  # the core ends the process it holds
            self.assertTrue(wait_dead(pid), "kill %d did not end the fixture" % n)
            def restarted_or_failed():
                self.step(c, 2.0)
                st = c.sup.status()[FIX]
                return st["state"] == "failed" or (st["state"] == "running" and st["restarts"] >= n)
            self.assertTrue(wait_for(restarted_or_failed, 30), "kill %d: no detection and restart (%s)" % (n, self.state(c)))
            self.assertEqual(self.state(c), "running" if n < 3 else "failed")
        rows = self.rows(c)
        self.assertEqual(sum(1 for r in rows if r[:2] == ("stop", "cj_cli") and r[2] == "acceptance_kill"), 3)
        self.assertEqual(sum(1 for r in rows if r[0] == "exit"), 3)
        self.assertEqual(sum(1 for r in rows if r[0] == "restart"), 2)
        self.assertIn(("failed", "supervisor", "max_restarts"), rows)
        self.wall.advance(60)
        self.step(c)
        self.assertTrue(c.settle(10))
        limit = [m for m in self.ch.email.sent if "gave up restarting it" in m["subject"]]
        self.assertEqual(len(limit), 1, "exactly one email at the restart limit")
        self.assertEqual(len([p for p in self.ch.push.sent if "gave up" in p["title"]]), 1)
        restarted = [m for m in self.ch.email.sent if "was restarted" in m["subject"]]
        self.assertEqual(len(restarted), 1, "the restarts before the limit are one deduplicated WARN email")
        crit = [a for a in alerts.listing(c.conn, ("open",)) if a["code"] == "max_restarts"]
        self.assertEqual(len(crit), 1)
        code, text = self.cli("ack", "--id", str(crit[0]["id"]))
        self.assertEqual(code, 0, text)

    def test_a_start_while_paused_is_refused_by_the_core(self):
        c = self.core()
        with self.cj() as conn:
            control.pause(conn, "all", "cj_cli", list(self.reg.entries), log=actionlog.ActionLog(conn, c.tree.nodes()))
        self.cli("acceptance", "start-fixture")
        self.step(c)
        self.assertNotEqual(self.state(c), "running")
        self.assertIn(("refuse", "cj_cli", "paused"), self.rows(c))

    def test_a_stale_or_pointless_request_is_refused(self):
        c = self.core()
        self.cli("acceptance", "start-fixture")
        self.wall.advance(acceptance.MAX_AGE_S + 60)  # the core was not ticking for a while
        self.step(c)
        self.assertEqual(self.state(c), "stopped")
        self.assertIn(("refuse", "core", "acceptance_stale"), self.rows(c))
        self.cli("acceptance", "kill-fixture")
        self.step(c)
        self.assertIn(("refuse", "core", "acceptance_not_running"), self.rows(c))

    def test_status_counts_drive_events_and_alerts_since_the_start(self):
        """Gates (d) and (e) read this line: one drive-absent event and no alert since the start."""
        c = self.core()
        c.log("watch", "aitools-watcher", "service", code="not_mounted_here", detail="absent")
        code, text = self.cli("status")
        self.assertRegex(text, r"Since Jarvis started \(.+ UTC, release the development folder\): AITOOLS drive events: 1: not_mounted_here at .+ UTC\. "
                               r"Alerts raised: 0\.")
        c.log("watch", "aitools-watcher", "service", code="mounted", detail="letter=T")
        alerts.raise_alert(c.conn, c.alog, "jarvis", "something", "warn")
        text = self.cli("status")[1]
        self.assertIn("AITOOLS drive events: 2: not_mounted_here at", text)
        self.assertIn(", mounted at ", text)
        self.assertIn("Alerts raised: 1.", text)

    def test_the_command_refuses_without_the_approved_fixture(self):
        other = self.fx.load({"plain": self.fx.service("sleeper", autostart=False)})
        code, text = self.cli("acceptance", "start-fixture", reg=other)
        self.assertEqual(code, 2, text)
        self.assertIn("not in this release's registry", text)
        auto = self.fx.load({FIX: self.fx.service("sleeper", autostart=True)})
        code, text = self.cli("acceptance", "start-fixture", reg=auto)
        self.assertEqual(code, 2, text)
        with self.assertRaises(SystemExit):
            self.cli("acceptance", "delete-everything")


class SecondRelease(unittest.TestCase):
    """Gate (g) needs a second qualified release: v1.0.1 = the READY-audited code plus only a release
    note in 10_DOCS/RELEASES.md (10_DOCS/RELEASES.md says how CJ makes it). A version change in the
    code itself would need a new audit, so the release's version is its tag."""

    def test_a_docs_only_v1_0_1_qualifies_deploys_and_rolls_back(self):
        from deploy_support import FixtureRepo, jarvis_release as jr, remove_root, temp_root
        from engine_support import FakeVolumes
        repo = FixtureRepo()
        self.addCleanup(repo.close)
        root = temp_root()
        self.addCleanup(remove_root, root)
        repo.audit()
        repo.tag("v1.0.0")
        repo.write("10_DOCS/RELEASES.md", "- v1.0.1: no code change; the second release for go-live check (g).\n")
        repo.commit("Release note: v1.0.1 (no code change, for the rollback check)")
        repo.tag("v1.0.1")
        f0, f1 = jr.qualify(repo.root, "v1.0.0"), jr.qualify(repo.root, "v1.0.1")
        self.assertEqual(f0["audited"], f1["audited"], "the same READY audit covers both")
        vols = FakeVolumes()
        for tag in ("v1.0.0", "v1.0.1"):
            jr.stage(repo.root, tag, root, resolver=vols)
            jr.promote(root, tag, resolver=vols)
            jr.switch(root, tag, resolver=vols)
        self.assertEqual(jr.current_tag(root), "v1.0.1")
        self.assertEqual(jr.previous(root), "v1.0.0")
        jr.switch(root, jr.previous(root), resolver=vols)  # the rollback's switch
        self.assertEqual(jr.current_tag(root), "v1.0.0")
        m0 = json.loads(Path(root, "releases", "v1.0.0", "MANIFEST.json").read_text(encoding="utf-8"))["files"]
        m1 = json.loads(Path(root, "releases", "v1.0.1", "MANIFEST.json").read_text(encoding="utf-8"))["files"]
        self.assertEqual(m0, m1, "the code Jarvis runs is identical in both releases")
        repo.write("20_SRC/pkg/mod.py", "VALUE = 2\n")
        repo.commit("a code change")
        repo.tag("v1.0.2")
        with self.assertRaisesRegex(jr.Refused, "code changed after the audit"):
            jr.qualify(repo.root, "v1.0.2")


class Shipped(unittest.TestCase):
    def test_the_shipped_entry_is_the_approved_fixture(self):
        reg = registry.load(agents=tuple(config.load().agents), job_functions=tuple(core.JOB_FUNCTIONS))
        e = reg.entries[FIX]
        self.assertEqual((e.kind, e.module, e.autostart, e.restart, e.max_restarts, e.window_s, e.fs_write, e.cap_per_day),
                         ("service", "jarvis_services.acceptance_fixture", False, "always", 5, 3600, ("acceptance",), 0))
        watcher = reg.entries["aitools-watcher"]
        self.assertEqual((e.max_restarts, e.window_s), (watcher.max_restarts, watcher.window_s), "the normal policy")
        self.assertNotIn(FIX, reg.load_problems or {}, "its pin matches the committed code")
        import ast
        tree = ast.parse((Path(registry.CODE_ROOT) / "jarvis_services" / "acceptance_fixture.py").read_text(encoding="utf-8"))
        imported = set()
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                imported |= {a.name for a in n.names}
            elif isinstance(n, ast.ImportFrom):
                imported |= {"%s.%s" % (n.module, a.name) for a in n.names}
        self.assertEqual(imported, {"datetime", "os", "sys", "jarvis_services.base"}, "the fixture only heartbeats")
        calls = {n.func.id if isinstance(n.func, ast.Name) else n.func.attr for n in ast.walk(tree) if isinstance(n, ast.Call)}
        self.assertFalse(calls & {"open", "system", "Popen", "run", "urlopen", "remove", "rmtree"}, calls)

    def test_the_real_fixture_heartbeats_through_the_fixed_launcher_and_stops_on_eof(self):
        reg = registry.load(agents=tuple(config.load().agents), job_functions=tuple(core.JOB_FUNCTIONS))
        e = reg.entries[FIX]
        with temp_home() as (base, home, _vols), only_launcher_spawns():
            run = launcher.launch(reg, e, home, base, registry.fingerprint(e), fs_write=list(e.fs_write))
            try:
                beat = os.path.join(home, "acceptance", "heartbeat.json")
                self.assertTrue(wait_for(lambda: os.path.isfile(beat), 30), "no heartbeat file")
                doc = json.loads(Path(beat).read_text(encoding="utf-8"))
                self.assertEqual(doc["pid"], run.pid)
            finally:
                run.proc.stdin.close()
                try:
                    run.proc.wait(20)
                finally:
                    if run.proc.poll() is None:
                        run.job.terminate()
                    run.job.close()
            self.assertEqual(run.proc.returncode, 0)


if __name__ == "__main__":
    unittest.main()
