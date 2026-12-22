"""Step 3 component 6: the scheduler (STEP3_DESIGN section 6), on a temp data root with a fake
wall clock. No processes: jobs are in-core functions from a fixed table."""
import datetime as dt
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import home_epoch, temp_home  # noqa: E402
from runtime_support import FakeClock, FixtureCode  # noqa: E402
from jarvis_engine import actionlog, control, core, db  # noqa: E402


class Sched(unittest.TestCase):
    def setUp(self):
        self.fx = FixtureCode()
        self._home = temp_home()
        self.base, self.home, self.vols = self._home.__enter__()
        self.wall = FakeClock(home_epoch(2026, 10, 19, 5, 0, 0))
        self.calls = []
        self.cores = []

    def tearDown(self):
        for c in self.cores:
            c.shutdown()
        self._home.__exit__(None, None, None)
        self.fx.__exit__()

    def job(self, fn="count", **kw):
        d = {"function": fn, "parent": "jarvis"}
        d.update(kw)
        return d

    def functions(self):
        def count(ctx):
            self.calls.append(self.wall())
            return {"code": "ok", "detail": "n=%d" % len(self.calls)}

        def boom(ctx):
            raise RuntimeError("secret text that must not be logged")
        return {"count": count, "boom": boom}

    def core(self, jobs):
        reg = self.fx.load(jobs=jobs, job_functions=("count", "boom"))
        c = core.Core(self.home, reg, allowed_base=self.base, resolver=self.vols, jobs=self.functions(), wall=self.wall)
        self.cores.append(c)
        return c.start()

    def rows(self):
        with db.Store(self.home, self.base, self.vols).connect() as conn:
            return [(r["kind"], r["node"], r["code"], r["count"]) for r in actionlog.rows(conn, limit=1000)
                    if r["kind"] in ("job_run", "job_skip")]

    def test_interval_runs_then_waits_and_persists_across_restart(self):
        c = self.core({"tick": self.job(every_s=60)})
        c.tick()
        self.assertEqual(len(self.calls), 1)  # due at the first tick
        self.wall.advance(59)
        c.tick()
        self.assertEqual(len(self.calls), 1)
        self.wall.advance(1)
        c.tick()
        self.assertEqual(len(self.calls), 2)
        c.shutdown()
        self.wall.advance(30)
        c2 = self.core({"tick": self.job(every_s=60)})  # a restarted core keeps the schedule
        c2.tick()
        self.assertEqual(len(self.calls), 2)
        self.wall.advance(30)
        c2.tick()
        self.assertEqual(len(self.calls), 3)
        st = c2.sched.state("tick")
        self.assertEqual((st["runs"], st["failures"], st["last_outcome"]), (3, 0, "ok"))

    def test_missed_runs_run_once(self):
        c = self.core({"tick": self.job(every_s=60)})
        c.tick()
        self.wall.advance(60 * 10 + 5)  # ten slots passed while nothing ticked
        c.tick()
        c.tick()
        self.assertEqual(len(self.calls), 2)
        self.assertEqual(self.rows()[-1], ("job_run", "tick", "ok", 9))  # ten slots came due: one run, nine missed

    def test_daily(self):
        c = self.core({"morning": self.job(daily="06:00")})
        c.tick()
        self.assertEqual(self.calls, [])  # 05:00: not yet
        self.wall.advance(3599)
        c.tick()
        self.assertEqual(self.calls, [])
        self.wall.advance(2)
        c.tick()
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(c.sched.state("morning")["next_due"] - self.wall(), 86400 - 1)  # D176: what the core itself uses
        self.wall.advance(3 * 86400)  # three days down
        c.tick()
        self.assertEqual(len(self.calls), 2)
        self.assertEqual(self.rows()[-1][3], 2)  # two whole days missed besides this run

    def test_paused_jobs_are_skipped_once_per_slot_unless_read_only(self):
        c = self.core({"work": self.job(every_s=60), "check": self.job(every_s=60, runs_while_paused=True, effects="none")})
        with db.Store(self.home, self.base, self.vols).connect() as conn:
            control.pause(conn, "all", "cj_cli", c.names)
        for _ in range(3):
            c.tick()
            c.tick()  # a second tick in the same slot writes nothing more
            self.wall.advance(60)
        self.assertEqual(self.rows().count(("job_skip", "work", "paused", 0)), 3)
        self.assertEqual(len([r for r in self.rows() if r[:2] == ("job_run", "check")]), 3)
        self.assertEqual(c.sched.state("work")["runs"], 0)
        self.assertEqual(c.sched.state("work")["skipped"], 3)

    def test_a_failing_job_is_logged_without_its_text_and_does_not_stop_the_core(self):
        c = self.core({"bad": self.job("boom", every_s=60), "tick": self.job(every_s=60)})
        c.tick()
        self.assertEqual(len(self.calls), 1)  # the other job still ran
        with db.Store(self.home, self.base, self.vols).connect() as conn:
            row = [r for r in actionlog.rows(conn) if r["node"] == "bad"][0]
            self.assertEqual((row["code"], row["detail"]), ("error", "RuntimeError"))
            self.assertNotIn(b"secret text", Path(c.store.path).read_bytes())
        self.assertEqual(c.sched.state("bad")["failures"], 1)


if __name__ == "__main__":
    unittest.main()
