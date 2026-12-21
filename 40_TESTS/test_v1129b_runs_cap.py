"""v1.1.29 fix round (D141 item 4): retries of the same task do not count as new runs (test-first).

Live 2026-11-26 (read-only observation, v1.1.29 build handoff): inbox-watcher runs hourly; its daily cap is
runs_cap(spec) = 24 scheduled + 4 headroom = 28. Every retried attempt of a task whose plan call failed (Ollama HTTP 500,
`all_failed`) counted one more run, so the counter reached 28 by mid-morning and the 10:30 and 11:30 EST runs were refused
`cap`. CJ (D141): a retry of the same task is not a new run; the runaway backstop and the per-task attempt limit still
apply.

The real task runner (agent_work.schedule -> run_task -> settle) and the real planner; the model stand-in fails the plan
call the way the wrapper does for a forced brain. RED on 67c8948 where marked.
"""
import datetime as dt
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v1120_s3 as s3  # noqa: E402
from test_v1129_alerts import WATCH_PLAN  # noqa: E402
from jarvis_engine import agent_work, agents, config, grants, wrapper  # noqa: E402

R = s3.R
NAME = "inbox-watcher"


class Base(s3.F1Base):
    def setUp(self):
        super().setUp()
        self.cfg = config.load()
        self.transport.add("bill", sender="Power Co <billing@power.example.test>", subject="Your bill is ready",
                           labels=("INBOX", "UNREAD"))
        s3.PlannedTemplates.template(self, NAME)
        spec = agents.get(self.conn, self.ah, NAME)
        # CJ's live shape: hourly, its own runs_per_day 24 (so runs_cap = 24 + SCHEDULE_HEADROOM = 28). The agent's own
        # quiet window is one minute at 03:00 so the simulated :30 runs are never in quiet hours.
        agents.edit(self.conn, self.log, self.ah, NAME,
                    {"schedule": {"kind": "interval", "minutes": 60, "task": "Check new mail"},
                     "caps": dict(spec["caps"], runs_per_day=24), "quiet": {"from": "03:00", "to": "03:01"}}, "cj_gui")
        self.spec = agents.get(self.conn, self.ah, NAME)
        self.assertEqual(agents.runs_cap(self.spec), 28)
        # the simulated day runs inside one real hour, so the grants' own per-hour limits (notify_cj 30/hour) would
        # stop it at run 16; CJ's grant path gives them a day's worth per hour, at most the 600 maximum (per-day limits unchanged)
        for g in grants.live(self.conn, NAME):
            if g.get("per_hour") is not None:
                grants.give(self.conn, self.log, NAME, g["tool"], g["scope"], "cj_gui", per_hour=min(g["per_day"], 600),
                            per_day=g["per_day"])

    def model(self, fail, plan=WATCH_PLAN):
        def call(lane, prompt, **kw):
            if "PLANNING." in (kw.get("system") or ""):
                if fail:
                    return wrapper._forced_failed(self.conn, self.cfg, "local", wrapper._result("c", "all_failed", 1))
                return R(plan)
            return R("One notice recorded.")
        return call

    def attempt(self, tid, fail, plan=WATCH_PLAN):
        with mock.patch("jarvis_engine.wrapper.call", self.model(fail, plan)):
            agent_work.run_task(self.core, self.conn, agents.get_task(self.conn, tid))
        return agents.get_task(self.conn, tid)

    def scheduled(self, when):
        before = self.conn.execute("SELECT COALESCE(MAX(id), 0) FROM agent_task").fetchone()[0]
        agent_work.schedule(self.core, when)
        row = self.conn.execute("SELECT id FROM agent_task WHERE id > ? AND agent = ? AND source = 'schedule'",
                                (before, NAME)).fetchone()
        self.assertIsNotNone(row, "the hourly schedule queued a task at %s" % when)
        return row[0]

    def set_runs(self, n):
        agents._put(self.conn, agents.RUNS + NAME, "%s=%d" % (agents._now().date().isoformat(), n))

    def attempts(self, tid):
        return self.conn.execute("SELECT COUNT(*) FROM agent_job_attempt WHERE task_id=?", (tid,)).fetchone()[0]


class HourlyScheduleWithRetries(Base):
    def test_a_day_of_hourly_runs_each_retried_once_uses_24_runs_and_none_is_refused(self):  # RED: refused from run 15
        start = dt.datetime.now(dt.timezone.utc).replace(hour=0, minute=30, second=0, microsecond=0)
        states = []
        for hour in range(24):
            tid = self.scheduled(start + dt.timedelta(hours=hour))
            first = self.attempt(tid, fail=True)
            self.assertEqual((first["state"], first["why"]), ("queued", "retry_wait:all_failed"), "hour %d" % hour)
            states.append(self.attempt(tid, fail=False)["state"])
        self.assertEqual(states, ["done"] * 24, "no hourly run is refused for its daily cap")
        self.assertEqual(agents.runs_today(self.conn, NAME), 24, "one run per task, however many attempts")
        refused = self.conn.execute("SELECT COUNT(*) FROM agent_task WHERE agent=? AND why='cap'", (NAME,)).fetchone()[0]
        self.assertEqual(refused, 0)

    def test_the_per_task_attempt_limit_still_applies_and_the_task_counts_once(self):
        tid = agents.task_create(self.conn, self.log, NAME, "Check new mail", "schedule", "scheduler")
        for n in range(5):
            self.assertEqual(self.attempt(tid, fail=True)["state"], "queued", "attempt %d of 6" % (n + 1))
        task = self.attempt(tid, fail=True)
        self.assertEqual(task["state"], "failed", task)
        self.assertEqual(self.attempts(tid), 6)
        self.assertEqual(agents.runs_today(self.conn, NAME), 1)


class AtTheCap(Base):
    def test_a_retry_is_not_refused_at_the_cap_but_a_new_task_is(self):  # RED: the retry was refused `cap`
        self.set_runs(27)
        tid = agents.task_create(self.conn, self.log, NAME, "Check new mail", "schedule", "scheduler")
        self.assertEqual(self.attempt(tid, fail=True)["state"], "queued")
        self.assertEqual(agents.runs_today(self.conn, NAME), 28, "the first attempt counted the run")
        task = self.attempt(tid, fail=False)
        self.assertEqual(task["state"], "done", task)
        self.assertEqual(agents.runs_today(self.conn, NAME), 28, "the retry did not count again")
        new = agents.task_create(self.conn, self.log, NAME, "Check new mail", "schedule", "scheduler")
        task = self.attempt(new, fail=False)
        self.assertEqual((task["state"], task["why"]), ("refused", "cap"), "a NEW task still meets the cap")

    def test_the_runaway_backstop_still_stops_a_retry(self):  # RED: the old code refused it `cap` first
        tid = agents.task_create(self.conn, self.log, NAME, "Check new mail", "schedule", "scheduler")
        self.assertEqual(self.attempt(tid, fail=True)["state"], "queued")
        self.set_runs(60)  # far above 3x a 7-day average of 0 and above the 50-run floor
        task = self.attempt(tid, fail=False)
        self.assertEqual((task["state"], task["why"]), ("refused", "runaway"), task)
        self.assertEqual(agents.stopped(self.conn, NAME), "paused", "code paused the agent")

    def test_a_refused_plan_still_uses_no_run_and_its_retry_counts_once(self):
        tid = agents.task_create(self.conn, self.log, NAME, "Check new mail", "schedule", "scheduler")
        first = self.attempt(tid, fail=False, plan="I would rather not plan this.")
        self.assertEqual(first["state"], "queued", first)
        self.assertEqual(agents.runs_today(self.conn, NAME), 0, "D116 Fix 2: a refused plan uses no run")
        self.assertEqual(self.attempt(tid, fail=False)["state"], "done")
        self.assertEqual(agents.runs_today(self.conn, NAME), 1)

    def test_a_run_without_a_task_still_counts_each_time(self):
        for _ in range(2):
            with mock.patch("jarvis_engine.wrapper.call", self.model(False)):
                agents.run(self.conn, self.log, self.ah, NAME, "Check new mail", s3.E(), "cj_cli")
        self.assertEqual(agents.runs_today(self.conn, NAME), 2, "no task id: every run counts (CLI, chat)")


if __name__ == "__main__":
    unittest.main()
