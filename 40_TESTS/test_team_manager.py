"""Step 5, part 5 (in-process): the prospecting manager's rules and the workers' shared loop
(STEP5_DESIGN sections 3, 4, 7). Real guarded DB, fixture source, fake clock; no process, no
network (audit hook). The real team processes under a real core are in test_team_runtime.py.
"""
import datetime as dt
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import forbid_network_and_spawn, temp_home  # noqa: E402
from runtime_support import FakeClock  # noqa: E402
from team_support import AREA, CATEGORY, fixture_data, set_limits, team_config  # noqa: E402
from jarvis_engine import actionlog, alerts, approval_queue as aq, config, control, db, tasks, team  # noqa: E402
from jarvis_services import sample_maker, site_finder  # noqa: E402
from jarvis_services.prospecting import manager, sample, sources, work  # noqa: E402

MANAGER, FINDER, MAKER = team.MANAGER, team.FINDER, team.MAKER


class TeamCase(unittest.TestCase):
    cfg_kw = {}

    def setUp(self):
        self._iso = forbid_network_and_spawn()
        self._iso.__enter__()
        self.addCleanup(self._iso.__exit__, None, None, None)
        self._h = temp_home()
        self.base, self.home, self.vols = self._h.__enter__()
        self.addCleanup(self._h.__exit__, None, None, None)
        self.conn = db.Store(self.home, self.base, self.vols).open()
        self.addCleanup(self.conn.close)
        self.log = actionlog.ActionLog(self.conn, team.MEMBERS)
        self.cfg = config.load(team_config(ai_step=False, **self.cfg_kw))
        self.s = self.cfg.prospecting
        self.wall = FakeClock(dt.datetime.now(dt.timezone.utc).replace(hour=17,minute=0,second=0,microsecond=0).timestamp())  # ordinary workflow fixture runs outside quiet hours
        for n, chain in ((MANAGER, [[MANAGER, 0], ["jarvis", 0]]), (FINDER, [[FINDER, 0], [MANAGER, 0], ["jarvis", 0]]),
                         (MAKER, [[MAKER, 0], [MANAGER, 0], ["jarvis", 0]])):
            set_limits(self.conn, n, chain)
        self.mgr = manager.Manager(self.conn, self.log, self.s, ancestors=["jarvis"], wall=self.wall)
        self.source = sources.FixtureSource(data=fixture_data())
        self.finder = work.TeamWorker(self.conn, self.log, FINDER, site_finder.handler_for(self.conn, self.source, self.s,
                                                                                          year=2026),
                                      ancestors=[MANAGER, "jarvis"], wall=self.wall)
        files = sample.SampleFiles(self.home, self.base, self.vols)
        self.maker = work.TeamWorker(self.conn, self.log, MAKER, sample_maker.handler_for(
            self.conn, self.log, MAKER, files, sample.PlaceholderRenderer(), self.s, None, "public", wall=self.wall),
            ancestors=[MANAGER, "jarvis"], wall=self.wall)

    def rows(self, node=None, kind=None):
        return [(r["kind"], r["node"], r["code"], r["detail"]) for r in actionlog.rows(self.conn, limit=1000)
                if (node is None or r["node"] == node) and (kind is None or r["kind"] == kind)]

    def drain(self, n=20):
        for _ in range(n):
            if {self.finder.step(), self.maker.step()} == {"idle"}:
                return
        raise AssertionError("the workers did not finish")


class Planning(TeamCase):
    def test_default_quiet_window_holds_work_but_keeps_monitoring_and_releases_at_0530(self):
        from jarvis_engine import home_time
        self.wall.t=home_time.local_epoch(dt.datetime(2026,10,30,23))
        self.assertEqual(self.mgr.step()['searches'],0)
        self.assertEqual(self.finder.step(),'quiet')
        self.assertIsNotNone(self.conn.execute('SELECT value FROM engine_state WHERE key=?',('team:beat:'+FINDER,)).fetchone())
        self.wall.t=home_time.local_epoch(dt.datetime(2026,10,31,5,30))
        self.assertEqual(self.mgr.step()['searches'],1)
        self.assertEqual(self.finder.step(),'done')

    def test_the_whole_team_in_process_puts_three_items_up_for_review(self):
        out = self.mgr.step()
        self.assertEqual(out["searches"], 1)
        self.drain()
        self.assertEqual(self.mgr.step()["builds"], 3)
        self.drain()
        self.assertEqual(aq.counts(self.conn)["ready_for_review"], 3)
        self.assertEqual(self.mgr.step()["builds"], 0, "nothing is built twice")
        runs = self.rows(kind="run")
        self.assertIn(("run", FINDER, "ok", "order=1,flagged=3,checked=4,known=1"), runs)
        self.assertEqual(sum(1 for r in runs if r[1] == MAKER and r[2] == "ok"), 3)
        self.assertEqual(self.rows(MANAGER, "run")[:2], [("run", MANAGER, "ok", "searches=1"),
                                                          ("run", MANAGER, "ok", "builds=3")])

    def test_one_search_per_area_and_category_per_day(self):
        self.assertEqual(self.mgr.step()["searches"], 1)
        self.assertEqual(self.mgr.step()["searches"], 0, "never two open at once")
        self.drain()
        self.wall.advance(23 * 3600)
        self.assertEqual(self.mgr.plan_searches(self.wall()), 0)
        self.wall.advance(3600)
        self.assertEqual(self.mgr.plan_searches(self.wall()), 1)

    def test_no_area_means_nothing_is_searched_and_it_is_said_once(self):
        m = manager.Manager(self.conn, self.log, config.load(team_config(areas=())).prospecting, wall=self.wall)
        for _ in range(3):
            m.step()
        self.assertEqual(team.orders(self.conn), [])
        self.assertEqual(self.rows(MANAGER), [("run", MANAGER, "no_area", "")])

    def test_a_quiet_pass_writes_nothing(self):
        m = manager.Manager(self.conn, self.log, config.load(team_config(areas=())).prospecting, wall=self.wall)
        m.step()
        before = actionlog.last_id(self.conn)
        for _ in range(5):
            m.step()
        self.assertEqual(actionlog.last_id(self.conn), before)

    def test_paused_manager_or_parent_plans_nothing(self):
        for target in (MANAGER, "all"):
            with self.subTest(target=target):
                control.pause(self.conn, target, "cj_cli", list(team.MEMBERS))
                self.assertEqual(self.mgr.step(), "paused")
                self.assertEqual(self.finder.step(), "paused")
                self.assertEqual(team.orders(self.conn), [])
                control.resume(self.conn, target, "cj_cli", list(team.MEMBERS))

    def test_a_waiting_item_is_tried_again_after_the_retry_time(self):
        set_limits(self.conn, MAKER, [[MAKER, 5], [MANAGER, 5], ["jarvis", 5]])  # a budget: retrying can help
        s = config.load(team_config(ai_step=True)).prospecting
        mgr = manager.Manager(self.conn, self.log, s, wall=self.wall)
        maker = work.TeamWorker(self.conn, self.log, MAKER, sample_maker.handler_for(
            self.conn, self.log, MAKER, sample.SampleFiles(self.home, self.base, self.vols), sample.NoRenderer(), s,
            None, "public", wall=self.wall), wall=self.wall)
        mgr.step()
        self.finder.step()
        mgr.step()
        for _drain_step in range(20):
            if maker.step() in ("idle","quiet"):break
        else:raise AssertionError("Worker did not reach a safe stopping state")
        self.assertEqual(aq.counts(self.conn)["waiting_for_ai"], 3)
        self.wall.advance(59 * 60)
        self.assertEqual(mgr.plan_builds(self.wall()), 0, "not before ai_retry_min")
        self.wall.advance(2 * 60)
        self.assertEqual(mgr.plan_builds(self.wall()), 3)
        for _drain_step in range(20):
            if maker.step() in ("idle","quiet"):break
        else:raise AssertionError("Worker did not reach a safe stopping state")
        self.assertEqual([i["ai_tries"] for i in aq.listing(self.conn)], [1, 1, 1])


class Watching(TeamCase):
    def test_a_search_that_keeps_failing_is_given_up_once_with_one_suggestion_and_one_warn(self):
        self.finder.handler = site_finder.handler_for(self.conn, sources.NoSource(), self.s)
        self.mgr.step()
        states = [self.finder.step() for _ in range(3)]
        self.assertEqual(states, ["queued", "queued", "failed"])
        out = self.mgr.step()
        self.assertEqual(out["escalated"], 1)
        t = tasks.open_tasks(self.conn)
        self.assertEqual([(x["node"], x["title"]) for x in t], [(FINDER, "site-finder keeps failing its work")])
        self.assertIn("No web search is switched on yet", t[0]["body"])
        self.assertIn("resume --service site-finder", t[0]["body"])
        a = [x for x in alerts.listing(self.conn, ("open",)) if x["code"] == "team_work_failed"]
        self.assertEqual((len(a), a[0]["level"], a[0]["node"]), (1, "warn", FINDER))
        self.assertIn("keeps failing its work", alerts.render(a[0]).subject)
        self.wall.advance(25 * 3600)  # the next day's search fails the same way
        self.mgr.step()
        for _ in range(3):
            self.finder.step()
        self.assertEqual(self.mgr.step()["escalated"], 0, "one suggestion at a time")
        self.assertEqual(len(tasks.open_tasks(self.conn)), 1)

    def test_a_stuck_order_counts_as_a_try(self):
        self.mgr.step()
        o = team.claim(self.conn, FINDER, self.wall())
        self.wall.advance(self.s.stuck_min * 60 + 1)
        self.assertEqual(self.mgr.unstick_orders(self.wall()), 1)
        self.assertEqual(team.orders(self.conn)[0]["state"], "queued")
        self.assertEqual(team.orders(self.conn)[0]["result"], "stuck")
        self.assertEqual(o["attempts"], 1)

    def test_a_pause_mid_job_puts_the_order_back_without_counting_it(self):
        self.mgr.step()
        calls = []

        def pause_after_one():
            calls.append(1)
            if len(calls) == 2:
                control.pause(self.conn, MANAGER, "cj_cli", list(team.MEMBERS))
            return self.finder.should_stop()
        self.finder.handler = lambda order, should_stop: site_finder.handler_for(
            self.conn, self.source, self.s, year=2026)(order, pause_after_one)
        self.assertEqual(self.finder.step(), "queued")
        o = team.orders(self.conn)[0]
        self.assertEqual((o["state"], o["attempts"]), ("queued", 0))
        self.assertIn(("run", FINDER, "stopped", "order=1,requeued"), self.rows(FINDER))
        self.assertEqual(self.finder.step(), "paused")

    def test_a_hung_worker_is_reported_to_the_core_once_per_stuck_period(self):
        control.write_core_tick(self.conn)
        control.write_status(self.conn, FINDER, "running", pid=1)
        control.write_status(self.conn, MAKER, "running", pid=2)
        now = dt.datetime.now(dt.timezone.utc).timestamp()
        self.wall.t = now
        team.beat(self.conn, MAKER, now)
        self.assertEqual(self.mgr.watch_workers(now), 0, "just started")
        now += self.s.stuck_min * 60 + 5
        team.beat(self.conn, MAKER, now)
        self.assertEqual(self.mgr.watch_workers(now), 1, "only the silent finder")
        self.assertEqual([w for w, _age in team.take_restarts(self.conn, now)], [FINDER])
        self.assertEqual(self.mgr.watch_workers(now + 60), 0)
        self.assertEqual(self.rows(MANAGER), [("run", MANAGER, "restart_request", "worker=site-finder")])

    def test_expired_items_are_held_by_the_manager(self):
        self.mgr.step()
        self.drain()
        self.mgr.step()
        self.drain()
        self.wall.advance(self.s.review_days * 86400 + 1)
        self.assertEqual(self.mgr.step()["expired"], 3)
        self.assertEqual(aq.counts(self.conn)["held"], 3)


class Growth(TeamCase):
    """D33 part 1, H3: an AI step that cannot succeed must not churn. With the AI budget at 0 (as
    shipped) nothing is retried; with a budget, retries back off (doubling, at most daily). Never an
    alert, and the log grows by a bounded amount."""

    def waiting_team(self):
        s = config.load(team_config(ai_step=True)).prospecting
        mgr = manager.Manager(self.conn, self.log, s, wall=self.wall)
        maker = work.TeamWorker(self.conn, self.log, MAKER, sample_maker.handler_for(
            self.conn, self.log, MAKER, sample.SampleFiles(self.home, self.base, self.vols), sample.NoRenderer(), s,
            None, "public", wall=self.wall), wall=self.wall)
        mgr.step()
        self.finder.step()
        mgr.step()
        for _drain_step in range(20):
            if maker.step() in ("idle","quiet"):break
        else:raise AssertionError("Worker did not reach a safe stopping state")
        self.assertEqual(aq.counts(self.conn)["waiting_for_ai"], 3)
        return mgr, maker

    def run_days(self, mgr, maker, days):
        start_orders = len(team.orders(self.conn, kind="build"))
        start_rows = actionlog.last_id(self.conn)
        for _ in range(int(days * 48)):
            self.wall.advance(1800)
            mgr.step()
            for _drain_step in range(20):
                if maker.step() in ('idle','paused','quiet'):break
            else:raise AssertionError('Worker did not reach a safe stopping state')
        return len(team.orders(self.conn, kind="build")) - start_orders, actionlog.last_id(self.conn) - start_rows

    def test_h3_budget_zero_means_no_retries_and_no_alert(self):
        mgr, maker = self.waiting_team()
        orders, rows = self.run_days(mgr, maker, 3)
        self.assertEqual(orders, 0, "nothing can succeed while the budget is 0, so nothing is retried")
        self.assertLessEqual(rows, 2)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM alert").fetchone()[0], 0)

    def test_h3_with_a_budget_retries_back_off(self):
        for n in (MAKER, MANAGER):
            set_limits(self.conn, n, [[n, 5], ["jarvis", 5]] if n == MANAGER else [[MAKER, 5], [MANAGER, 5], ["jarvis", 5]])
        mgr, maker = self.waiting_team()
        orders, rows = self.run_days(mgr, maker, 3)
        self.assertLessEqual(orders, 3 * 6, "at most 6 tries per item in 3 days (60, 120, 240, 480, 960, 1440 min)")
        self.assertGreaterEqual(orders, 3 * 4)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM alert").fetchone()[0], 0)


class Switch(TeamCase):
    def test_only_cj_switches_the_team(self):
        self.assertFalse(team.enabled(self.conn), "shipped off")
        for actor in ("service", "core", "supervisor"):
            with self.assertRaises(control.ControlRefused):
                team.set_enabled(self.conn, self.log, True, actor)
        team.set_enabled(self.conn, self.log, True, "cj_cli")
        self.assertTrue(team.enabled(self.conn))
        team.set_enabled(self.conn, self.log, False, "cj_gui")
        self.assertFalse(team.enabled(self.conn))
        self.assertEqual(self.rows(MANAGER, "setting"), [("setting", MANAGER, "team_enabled", ""),
                                                         ("setting", MANAGER, "team_disabled", "")])


if __name__ == "__main__":
    unittest.main()
