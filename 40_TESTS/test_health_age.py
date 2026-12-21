"""Audit S4-05: the heartbeat fails closed on a health row it cannot trust, and a clock that moves
backward does not postpone the jobs.

- heartbeat_payload() gives nothing for a newest health row that is older than 15 minutes, dated
  more than FUTURE_TOLERANCE_S (120 s) in the future, malformed, or without a valid time zone; a
  newest degraded row still gives nothing.
- The scheduler notices a backward clock jump (wall time behind what the monotonic clock says has
  passed, or a next-due time further ahead than one whole interval) and brings the due times back,
  so the self-check and the heartbeat do not stop for the length of the jump."""
import datetime as dt
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import temp_home  # noqa: E402
from runtime_support import FakeClock, FixtureCode  # noqa: E402
from jarvis_engine import actionlog, db, scheduler, selfcheck  # noqa: E402

NOW = dt.datetime(2026, 10, 20, 12, 0, tzinfo=dt.timezone.utc)


class Payload(unittest.TestCase):
    def setUp(self):
        self._h = temp_home()
        base, home, vols = self._h.__enter__()
        self.addCleanup(self._h.__exit__, None, None, None)
        self.conn = db.Store(home, base, vols).open()
        self.addCleanup(self.conn.close)

    def health(self, ts, code="ok"):
        self.conn.execute("INSERT INTO action_log (ts, kind, node, actor, code) VALUES (?, 'health', 'self-check', "
                          "'scheduler', ?)", (ts, code))

    def payload(self):
        return selfcheck.heartbeat_payload(self.conn, now=NOW)

    def test_a_fresh_ok_row_and_a_small_skew_pass(self):
        for ts in ((NOW - dt.timedelta(minutes=5)).isoformat(), (NOW + dt.timedelta(seconds=60)).isoformat(),
                   (NOW - dt.timedelta(minutes=5)).astimezone(dt.timezone(dt.timedelta(hours=-4))).isoformat()):
            with self.subTest(ts=ts):
                self.health(ts)
                self.assertEqual(self.payload(), {"status": "OK"})

    def test_future_rows_beyond_the_tolerance_fail_closed(self):
        for delta in (dt.timedelta(days=365), dt.timedelta(minutes=10), dt.timedelta(seconds=selfcheck.FUTURE_TOLERANCE_S + 1)):
            with self.subTest(delta=delta):
                self.health((NOW + delta).isoformat())
                self.assertIsNone(self.payload())

    def test_stale_rows_fail_closed(self):
        self.health((NOW - dt.timedelta(seconds=901)).isoformat())
        self.assertIsNone(self.payload())

    def test_malformed_and_naive_timestamps_fail_closed(self):
        for ts in ("garbage", "", "2026-13-45T99:00:00+00:00", NOW.replace(tzinfo=None).isoformat(), "2026-10-20"):
            with self.subTest(ts=ts):
                self.health(ts)
                self.assertIsNone(self.payload())

    def test_the_newest_degraded_row_still_refuses(self):
        self.health((NOW - dt.timedelta(minutes=1)).isoformat())
        self.health((NOW - dt.timedelta(seconds=30)).isoformat(), "degraded")
        self.assertIsNone(self.payload())


class ClockJump(unittest.TestCase):
    def setUp(self):
        self.fx = FixtureCode()
        self.addCleanup(self.fx.__exit__)
        self._h = temp_home()
        base, home, vols = self._h.__enter__()
        self.addCleanup(self._h.__exit__, None, None, None)
        self.conn = db.Store(home, base, vols).open()
        self.addCleanup(self.conn.close)
        self.ran = []
        jobs = {"check": {"function": "f", "every_s": 300, "parent": "jarvis", "effects": "none"},
                "daily": {"function": "g", "daily": "07:00", "parent": "jarvis", "effects": "none"}}
        self.reg = self.fx.load({}, jobs=jobs, job_functions=("f", "g"))
        self.wall = FakeClock(dt.datetime(2026, 10, 20, 12, 0).timestamp())
        self.mono = FakeClock(5000.0)
        log = actionlog.ActionLog(self.conn, ["jarvis", "check", "daily"])
        self.sched = scheduler.Scheduler(self.conn, self.reg, {"f": lambda c: self.ran.append("check"),
                                                               "g": lambda c: self.ran.append("daily")},
                                         log.write, lambda n: False, wall=self.wall, mono=self.mono)
        self.log = log

    def step(self, seconds):
        self.wall.advance(seconds)
        self.mono.advance(seconds)
        return self.sched.run_due()

    def test_a_backward_jump_does_not_postpone_the_interval_job(self):
        self.assertEqual(self.sched.run_due(), ["check"])
        self.step(299)
        self.wall.advance(-3600)  # the clock is set back an hour; real (monotonic) time goes on
        self.mono.advance(1)
        self.assertEqual(self.sched.run_due(), ["check"], "ran 300 real seconds after the last run, not an hour later")
        self.assertEqual(self.step(300), ["check"])
        rows = [(r["kind"], r["code"]) for r in actionlog.rows(self.conn, limit=100)]
        self.assertIn(("job_skip", "clock_moved_back"), rows)

    def test_a_backward_jump_across_a_restart_is_caught_from_the_saved_times(self):
        self.sched.run_due()
        self.wall.advance(-7200)  # a new scheduler (a restarted core) on a clock two hours behind
        fresh = scheduler.Scheduler(self.conn, self.reg, {"f": lambda c: self.ran.append("check"),
                                                          "g": lambda c: self.ran.append("daily")},
                                    self.log.write, lambda n: False, wall=self.wall, mono=FakeClock(0.0))
        self.assertEqual(fresh.run_due(), ["check"])
        nd = fresh.state("daily")["next_due"]
        self.assertLessEqual(nd - self.wall(), 86400, "the daily slot is at most a day ahead")

    def test_a_forward_jump_runs_once(self):
        self.sched.run_due()
        self.assertEqual(self.step(3600), ["check"])
        self.assertEqual(self.step(10), [])


if __name__ == "__main__":
    unittest.main()
