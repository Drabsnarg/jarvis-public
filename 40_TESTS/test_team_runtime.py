"""Step 5, part 5 (processes): the REAL team services under a REAL core, through the fixed launcher
(STEP5_DESIGN sections 2, 7; D24 Step 5 item 1).

A disposable data root, a test registry naming the real modules with test arguments (fixture source,
placeholder renderer, a test config), the real acceptance fixture beside them as "the rest of
Jarvis", and an audit hook that refuses every process start except the fixed launcher's shape and all
network on this thread. Covers: the team is off until CJ switches it on; on starts all three and they
fill the queue; off stops them and nothing restarts them (not even a resume); pausing the manager
stops both workers on the first tick and resuming brings all three back; a killed worker is detected,
restarted and raises one WARN while the rest of Jarvis runs on untouched; a worker the manager
reports hung is ended and restarted by the core; and the shipped registry entries.
"""
import hashlib
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import remove_fixture, temp_home  # noqa: E402
from runtime_support import FakeClock, only_launcher_spawns, wait_dead, wait_for  # noqa: E402
from team_support import load_team_registry, team_config, team_registry,daytime_availability  # noqa: E402
from jarvis_engine import actionlog, alerts, approval_queue as aq, config, control, core, db, registry, team  # noqa: E402

MANAGER, FINDER, MAKER, OTHER = team.MANAGER, team.FINDER, team.MAKER, "acceptance-fixture"
CODE = Path(registry.CODE_ROOT)


def code_snapshot():
    out = {}
    for p in sorted(CODE.rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts:
            out[str(p.relative_to(CODE))] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


class TeamRuntime(unittest.TestCase):
    cfg_kw = {"ai_step": False}

    def setUp(self):
        self.folder = tempfile.mkdtemp(prefix="jx-team-")
        self.addCleanup(remove_fixture, self.folder)
        self._h = temp_home()
        self.base, self.home, self.vols = self._h.__enter__()
        self.addCleanup(self._h.__exit__, None, None, None)
        self.cfg_dict = team_config(**self.cfg_kw)
        self.cfg = config.load(self.cfg_dict)
        path, _ = team_registry(self.folder, self.cfg_dict)
        self.reg = load_team_registry(path, self.cfg)
        self.assertEqual(self.reg.load_problems, {})
        self._iso = only_launcher_spawns()
        self._iso.__enter__()
        self.addCleanup(self._iso.__exit__, None, None, None)
        self.clock = FakeClock()
        self.pids = set()
        self.core = core.Core(self.home, self.reg, allowed_base=self.base, resolver=self.vols, clock=self.clock,
                              cfg=self.cfg, grace_s=2.0, jobs={})
        with db.Store(self.home,self.base,self.vols).connect() as conn:daytime_availability(conn)
        self.core.start()
        self.addCleanup(self._stop)

    def _stop(self):
        self.core.shutdown()
        for pid in self.pids:
            self.assertTrue(wait_dead(pid), "process %d still running" % pid)

    def cj(self):
        return db.Store(self.home, self.base, self.vols).connect()

    def tick(self, s=1.0):
        self.clock.advance(s)
        self.core.tick()
        for v in self.core.sup.status().values():
            if v["pid"]:
                self.pids.add(v["pid"])

    def running(self):
        return {n for n, v in self.core.sup.status().items() if v["state"] == "running"}

    def pid(self, name):
        return self.core.sup.status()[name]["pid"]

    def switch(self, on):
        with self.cj() as conn:
            team.set_enabled(conn, actionlog.ActionLog(conn, self.core.tree.nodes()), on, "cj_cli")

    def rows(self, node=None):
        return [(r["kind"], r["node"], r["actor"], r["code"]) for r in actionlog.rows(self.core.conn, limit=1000)
                if node is None or r["node"] == node]

    def until(self, cond, timeout=60):
        def check():
            self.tick(0.5)
            return cond()
        self.assertTrue(wait_for(check, timeout, step=0.25), "timed out")


class Switching(TeamRuntime):
    def test_off_until_cj_switches_it_on_then_off_stops_it_for_good(self):
        self.tick()
        self.assertEqual(self.running(), {OTHER}, "the team never starts by itself")
        self.assertIsNotNone(team.read_limits(self.core.conn, MAKER), "the core wrote each node's limits")
        self.switch(True)
        self.tick()
        self.assertEqual(self.running(), {OTHER, MANAGER, FINDER, MAKER})
        self.until(lambda: aq.counts(self.core.conn)["ready_for_review"] == 3)
        pids = [self.pid(n) for n in (MANAGER, FINDER, MAKER)]
        other = self.pid(OTHER)
        self.switch(False)
        self.tick()
        self.assertEqual(self.running(), {OTHER})
        for p in pids:
            self.assertTrue(wait_dead(p))
        for _ in range(5):
            self.tick(30)
        self.assertEqual(self.running(), {OTHER}, "nothing restarts a switched-off team")
        with self.cj() as conn:
            log = actionlog.ActionLog(conn, self.core.tree.nodes())
            control.pause(conn, FINDER, "cj_cli", list(self.reg.entries), log=log)
        self.tick()
        with self.cj() as conn:
            control.resume(conn, FINDER, "cj_cli", list(self.reg.entries), log=actionlog.ActionLog(conn, self.core.tree.nodes()))
        self.tick()
        self.assertEqual(self.running(), {OTHER}, "a resume does not start a switched-off team")
        self.assertIn(("refuse", FINDER, "core", "team_disabled"), self.rows(FINDER))
        self.assertEqual(self.pid(OTHER), other, "the rest of Jarvis ran on untouched")
        self.assertIn(("setting", MANAGER, "cj_cli", "team_enabled"), self.rows(MANAGER))
        self.assertIn(("stop", MANAGER, "core", "team_disabled"), self.rows(MANAGER))

    def test_pausing_the_manager_stops_both_workers_on_the_first_tick(self):
        self.switch(True)
        self.tick()
        self.assertEqual(self.running(), {OTHER, MANAGER, FINDER, MAKER})
        pids = [self.pid(n) for n in (MANAGER, FINDER, MAKER)]
        with self.cj() as conn:
            control.pause(conn, MANAGER, "cj_gui", list(self.reg.entries))
        self.tick()
        self.assertEqual(self.running(), {OTHER}, "one tick")
        for p in pids:
            self.assertTrue(wait_dead(p))
        for _ in range(3):
            self.tick(30)
        self.assertEqual(self.running(), {OTHER})
        with self.cj() as conn:
            control.resume(conn, MANAGER, "cj_gui", list(self.reg.entries))
        self.tick()
        self.assertEqual(self.running(), {OTHER, MANAGER, FINDER, MAKER}, "resuming the parent brings all three back")

    def test_pausing_everything_stops_the_team_and_the_rest(self):
        self.switch(True)
        self.tick()
        with self.cj() as conn:
            control.pause(conn, "all", "cj_cli", list(self.reg.entries))
        self.tick()
        self.assertEqual(self.running(), set())


class Failures(TeamRuntime):
    def test_a_killed_worker_is_restarted_with_one_warn_and_the_rest_runs_on(self):
        """D24 Step 5 item 1: killing the service triggers an alert; the builder is unaffected."""
        before = code_snapshot()
        self.switch(True)
        self.tick()
        other, victim = self.pid(OTHER), self.pid(MAKER)
        os.kill(victim, 9)  # TerminateProcess, what taskkill /F does
        self.assertTrue(wait_dead(victim))
        self.until(lambda: self.core.sup.status()[MAKER]["state"] == "running" and self.pid(MAKER) != victim, 30)
        rows = self.rows(MAKER)
        self.assertIn(("exit", MAKER, "supervisor", "exited"), rows)
        self.assertIn(("restart", MAKER, "supervisor", "after_exit"), rows)
        warn = [a for a in alerts.listing(self.core.conn, ("open",)) if a["node"] == MAKER]
        self.assertEqual([(a["code"], a["level"]) for a in warn], [("service_restarted", "warn")])
        self.assertEqual(self.pid(OTHER), other, "the rest of Jarvis was not touched")
        self.assertEqual(self.running(), {OTHER, MANAGER, FINDER, MAKER})
        self.assertEqual(code_snapshot(), before, "nothing under the code folder changed")

    def test_a_worker_its_manager_reports_hung_is_ended_and_restarted_by_the_core(self):
        self.switch(True)
        self.tick()
        victim = self.pid(FINDER)
        with self.cj() as conn:
            team.request_restart(conn, actionlog.ActionLog(conn, team.MEMBERS), FINDER, self.core.wall())
        self.tick()
        self.assertTrue(wait_dead(victim))
        self.assertIn(("stop", FINDER, "core", "team_restart"), self.rows(FINDER))
        self.until(lambda: self.core.sup.status()[FINDER]["state"] == "running" and self.pid(FINDER) != victim, 30)
        self.assertIn(("restart", FINDER, "supervisor", "after_exit"), self.rows(FINDER))

    def test_restart_requests_that_are_stale_unknown_or_for_the_manager_are_refused(self):
        self.switch(True)
        self.tick()
        pids = {n: self.pid(n) for n in (MANAGER, FINDER)}
        with self.cj() as conn:
            conn.execute("INSERT INTO engine_state (key, value, ts) VALUES (?, ?, 't')",
                         (team.RESTART_PREFIX + FINDER, str(int(self.core.wall()) - 600)))
            conn.execute("INSERT INTO engine_state (key, value, ts) VALUES (?, ?, 't')",
                         (team.RESTART_PREFIX + MANAGER, str(int(self.core.wall()))))
        self.tick()
        self.assertEqual({n: self.pid(n) for n in pids}, pids)
        codes = [r[3] for r in self.rows()]
        self.assertIn("team_restart_stale", codes)
        self.assertIn("team_restart_unknown", codes)

    def test_resume_closes_a_running_workers_failure_task_once_without_a_restart(self):
        """Audit A1-03 (its probe's shape): repeated work failures leave site-finder RUNNING with one
        proposed-fix task that says to resume it. CJ's resume closes that task once, logged, and
        neither restarts the healthy worker nor makes anything go out."""
        from jarvis_engine import tasks
        from jarvis_services.prospecting.manager import Manager
        self.switch(True)
        self.tick()
        self.until(lambda: aq.counts(self.core.conn)["ready_for_review"] == 3)
        conn = self.core.conn
        i = team.add_order(conn, "search", {"area": "Failure fixture", "category": "fixture"})
        conn.execute("UPDATE team_work SET state='failed', attempts=3, result='fixture_failure' WHERE id=?", (i,))
        Manager(conn, self.core.alog, self.cfg.prospecting).escalate(self.core.wall())
        self.assertEqual(self.core.sup.status()[FINDER]["state"], "running")
        (task,) = [t for t in tasks.open_tasks(conn) if t["node"] == FINDER]
        pid = self.pid(FINDER)
        mark = len(self.rows(FINDER))
        alerts_before = conn.execute("SELECT COUNT(*) FROM alert").fetchone()[0]
        deliveries_before = conn.execute("SELECT COUNT(*) FROM alert_delivery").fetchone()[0]
        with self.cj() as cj:
            control.resume(cj, FINDER, "cj_cli", list(self.reg.entries), log=actionlog.ActionLog(cj, self.core.tree.nodes()))
        for _ in range(4):
            self.tick()
        self.assertEqual([t for t in tasks.open_tasks(conn) if t["node"] == FINDER], [])
        closed = [r["count"] for r in actionlog.rows(conn, limit=1000)
                  if r["node"] == FINDER and r["kind"] == "task" and r["code"] == "closed"]
        self.assertEqual(closed, [task["id"]], "closed exactly once, and logged")
        self.assertEqual(self.pid(FINDER), pid, "the healthy worker was not restarted")
        new = self.rows(FINDER)[mark:]
        self.assertEqual([r for r in new if r[0] in ("start", "restart", "stop", "exit")], [])
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM alert").fetchone()[0], alerts_before)
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM alert_delivery").fetchone()[0], deliveries_before)


class Shipped(unittest.TestCase):
    def test_the_three_entries_are_pinned_off_and_in_a_tree(self):
        cfg = config.load()
        reg = registry.load(agents=tuple(cfg.agents), job_functions=tuple(core.JOB_FUNCTIONS))
        want = {MANAGER: ("jarvis_services.prospecting_manager", "jarvis", ("prospecting",), ()),
                FINDER: ("jarvis_services.site_finder", MANAGER, (), ("--source", "none")),
                MAKER: ("jarvis_services.sample_maker", MANAGER, ("prospecting",), ("--renderer", "none"))}
        for name, (module, parent, fs, args) in want.items():
            e = reg.entries[name]
            with self.subTest(name=name):
                self.assertEqual((e.kind, e.module, e.parent, e.fs_write, e.autostart, e.cap_per_day, e.data_class,
                                  e.restart, e.max_restarts, e.window_s),
                                 ("service", module, parent, fs, False, 0, "sensitive", "always", 5, 3600))
                self.assertEqual(e.args[:len(args)], args)
                self.assertNotIn(name, reg.load_problems or {})
                self.assertFalse(any(a.startswith("fixture") or a == "placeholder" for a in e.args))
        import jarvis_engine.tree as tree
        t = tree.Tree(cfg, reg)
        self.assertEqual(t.ancestors(MAKER), [MANAGER, "jarvis"])
        self.assertEqual(t.widenings(MAKER), [])


if __name__ == "__main__":
    unittest.main()
