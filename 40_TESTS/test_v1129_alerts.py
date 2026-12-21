"""v1.1.29 (D140) fix B: a retried agent task alerts only when it finally fails.

Live 2026-11-26 (task 275, inbox-watcher): attempts 1 and 2 failed `all_failed` (Ollama HTTP 500 on the plan call),
attempt 3 succeeded through the task runner's normal retry, yet alert 43 `brain_forced_failed` was emailed at the first
failure. The forced-brain WARN (D38, wrapper._forced_failed) is raised inside the model call, which knows nothing of
the task's retries.

Rule (CJ, D140): an attempt that fails but is retried does NOT alert; the alert is raised only when the task finally
fails (attempts exhausted, or an outcome the runner does not retry). The failure stays in history (agent_job_attempt,
the action log, call_log). Calls outside an agent task (chat, the CLI, digests) keep alerting at once (D38 unchanged).

Tests marked RED fail on the v1.1.28 code (2cde6d2) and pass after the change.
"""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_brain as tb  # noqa: E402
import test_v1120_s3 as s3  # noqa: E402
from jarvis_engine import actionlog, agent_work, agents, alerts, config, local, wrapper  # noqa: E402

R = s3.R
WATCH_PLAN = ('PLAN {"steps": [{"tool": "gmail", "args": {"op": "search", "filters": {"in_folder": "inbox", "unread": true}, '
              '"limit": 10}, "expect": "new mail", "check": {"kind": "tool_ok"}}, '
              '{"tool": "notify_cj", "args": null, "expect": "one notice per matching message", "check": {"kind": "tool_ok"}}]}')
TRIED = "mode=local,reason=all_failed"


class HeldInsideAnAttempt(tb.BrainCase):
    """The real wrapper with a forced local brain whose only provider fails."""

    def failing(self):
        local.switch(self.conn, self.log, True, "cj_cli")
        self.local = tb.FailingLocal()
        self.setmode("local")
        return self.engine(tb.local_cfg())

    def test_a_forced_failure_inside_an_agent_attempt_is_held_not_raised(self):  # RED: no defer_forced_alerts
        eng = self.failing()
        with wrapper.defer_forced_alerts() as held:
            r = self.call(eng)
        self.assertFalse(r.ok)
        self.assertEqual(self.warns(), [], "no WARN while the task runner may still retry")
        self.assertEqual(held, [TRIED])
        self.assertEqual([o for _, o in self.outcomes() if o != "refused_disabled"], ["network_error"],
                         "the failed attempt stays in call_log")

    def test_outside_an_agent_attempt_it_still_warns_at_once(self):
        eng = self.failing()
        with wrapper.defer_forced_alerts():
            pass
        self.call(eng)
        self.assertEqual([w["tried"] for w in self.warns()], [TRIED], "D38 unchanged for chat and every other caller")


class RetriedAgentTask(s3.F1Base):
    """The inbox-watcher's planned run through the real task runner (agent_work.run_task -> settle). The model stand-in
    fails the plan call the way the wrapper does for a forced brain: through wrapper._forced_failed."""

    def setUp(self):
        super().setUp()
        self.cfg = config.load()
        self.transport.add("bill", sender="Power Co <billing@power.example.test>", subject="Your bill is ready",
                           labels=("INBOX", "UNREAD"))
        s3.PlannedTemplates.template(self, "inbox-watcher")
        self.tid = agents.task_create(self.conn, self.log, "inbox-watcher", "Check new mail", "cj_gui", "cj_gui")

    def attempt(self, fail, reason="all_failed"):
        def model(lane, prompt, **kw):
            if "PLANNING." in (kw.get("system") or ""):
                if fail:
                    return wrapper._forced_failed(self.conn, self.cfg, "local",
                                                  wrapper._result("c", reason, 1))
                return R(WATCH_PLAN)
            return R("One notice recorded.")
        with mock.patch("jarvis_engine.wrapper.call", model):
            agent_work.run_task(self.core, self.conn, agents.get_task(self.conn, self.tid))
        return agents.get_task(self.conn, self.tid)

    def warns(self):
        return [a for a in alerts.listing(self.conn) if a["code"] == "brain_forced_failed"]

    def attempts(self):
        return [r[0] for r in self.conn.execute("SELECT reason FROM agent_job_attempt WHERE task_id=? ORDER BY id",
                                                (self.tid,))]

    def test_a_failed_attempt_that_is_retried_does_not_alert(self):  # RED: alert 43 behavior
        task = self.attempt(fail=True)
        self.assertEqual(task["state"], "queued", task)
        self.assertEqual(task["why"], "retry_wait:all_failed")
        self.assertEqual(self.warns(), [])

    def test_success_on_retry_never_alerts_and_keeps_the_failure_in_history(self):  # RED
        self.attempt(fail=True)
        self.attempt(fail=True)
        task = self.attempt(fail=False)
        self.assertEqual(task["state"], "done", task)
        self.assertEqual(self.warns(), [])
        self.assertEqual(self.attempts(), ["all_failed", "all_failed", "ok"], "every failed attempt is kept")
        codes = [r["detail"] for r in actionlog.rows(self.conn) if r["code"] == "agent_job_attempt"]
        self.assertEqual(codes[:2], ["retry_wait:all_failed", "retry_wait:all_failed"])

    def test_the_final_failure_alerts_once(self):  # RED: 6 alerts' worth (deduped to one at attempt 1)
        for n in range(5):
            self.assertEqual(self.attempt(fail=True)["state"], "queued")
            self.assertEqual(self.warns(), [], "attempt %d of 6 is retried" % (n + 1))
        task = self.attempt(fail=True)
        self.assertEqual(task["state"], "failed", task)
        self.assertEqual([w["tried"] for w in self.warns()], [TRIED])
        self.assertEqual(len(self.attempts()), 6)

    def test_an_outcome_the_runner_does_not_retry_alerts_at_once(self):
        task = self.attempt(fail=True, reason="refused_cap")
        self.assertEqual(task["state"], "refused", task)
        self.assertEqual([w["tried"] for w in self.warns()], ["mode=local,reason=refused_cap"])

    def test_a_crash_after_a_held_failure_still_alerts(self):  # the runner never retries an exception
        def model(lane, prompt, **kw):
            wrapper._forced_failed(self.conn, self.cfg, "local", wrapper._result("c", "all_failed", 1))
            raise RuntimeError("boom")
        with mock.patch("jarvis_engine.wrapper.call", model):
            agent_work.run_task(self.core, self.conn, agents.get_task(self.conn, self.tid))
        self.assertEqual(agents.get_task(self.conn, self.tid)["state"], "failed")
        self.assertEqual([w["tried"] for w in self.warns()], [TRIED])


if __name__ == "__main__":
    unittest.main()
