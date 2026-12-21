"""v1.1.28 (D137) Part B: blank answers from the agent planner and the inbox-watcher, and the local queue wait.

1. The v1.1.27 judge pattern for the planner's model calls (the inbox-watcher plans through planner.run): the call asks
   gpt-oss for reasoning "low" (ollama.reasoning_level sends it to gpt-oss only), one retry when the model answered
   with nothing (empty_thinking / thinking_no_answer / empty_reply), and the retry is a use_ai call of its own with the
   stop / budget / grant checks again. A refusal or a cap is never retried. A second blank answer is the safe outcome:
   no tool runs, and the run says plainly that the model gave no answer twice.
2. Every local AI call records how long it waited for the model (call_log.queue_wait_ms, migration 47). Measurement
   only: nothing routes differently.

Tests marked RED fail on the v1.1.27 code (3341330) and pass after the change.
"""
import json
import sys
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v1120_s3 as s3  # noqa: E402  (PlannedTemplates, R)
import test_local_lane as ll  # noqa: E402
from jarvis_engine import caps, db, planner, wrapper  # noqa: E402

R = s3.R
WATCH_PLAN = ('PLAN {"steps": [{"tool": "gmail", "args": {"op": "search", "filters": {"in_folder": "inbox", "unread": true}, '
              '"limit": 10}, "expect": "new mail", "check": {"kind": "tool_ok"}}, '
              '{"tool": "notify_cj", "args": null, "expect": "one notice per matching message", "check": {"kind": "tool_ok"}}]}')


def blank(why="empty_thinking"):
    return R("", ok=False, reason=why, provider="ollama", model="gpt-oss:20b")


class PlannerBlankAnswers(s3.PlannedTemplates):
    """The inbox-watcher's planned run with a scripted model: plan replies in order, then normal steps."""

    def run_watcher(self, plan_replies, step_replies=None):
        self.transport.add("bill", sender="Power Co <billing@power.example.test>", subject="Your bill is ready",
                           labels=("INBOX", "UNREAD"))
        self.template("inbox-watcher")
        self.plan_calls, self.step_calls = [], []
        plan_replies, step_replies = list(plan_replies), list(step_replies or [])

        def model(lane, prompt, **kw):
            if "PLANNING." in (kw.get("system") or ""):
                self.plan_calls.append(kw)
                return plan_replies.pop(0) if plan_replies else R(WATCH_PLAN)
            self.step_calls.append(kw)
            if step_replies:
                return step_replies.pop(0)
            return R("One notice recorded.")
        return self.run_named("inbox-watcher", "Check new mail", model)

    def test_the_plan_call_asks_for_low_reasoning(self):  # RED on 3341330 (no reasoning sent)
        _, task = self.run_watcher([])
        self.assertEqual(task["state"], "done", task)
        self.assertEqual(self.plan_calls[0].get("reasoning"), planner.PLAN_REASONING)
        self.assertEqual(planner.PLAN_REASONING, "low")
        self.assertIs(self.plan_calls[0].get("think"), False, "think stays the agent's own setting")

    def test_step_and_answer_calls_ask_for_the_same_level(self):  # RED on 3341330
        _, task = self.run_watcher([])
        self.assertEqual(task["state"], "done", task)
        self.assertTrue(self.step_calls, "the run asked the model for its answer")
        self.assertTrue(all(kw.get("reasoning") == planner.PLAN_REASONING for kw in self.step_calls))

    def test_the_token_budget_is_the_agents_own_cap(self):
        _, task = self.run_watcher([])
        self.assertEqual(self.plan_calls[0].get("max_tokens"), 1024, "inbox-watcher's cap; not raised (eval: enough)")

    def test_one_retry_on_a_blank_plan_then_the_run_goes_on(self):  # RED on 3341330 (the run failed)
        _, task = self.run_watcher([blank("empty_thinking")])
        self.assertEqual(task["state"], "done", task)
        self.assertEqual(len(self.plan_calls), 2)

    def test_each_blank_reason_is_retried(self):  # RED on 3341330
        for why in ("empty_thinking", "thinking_no_answer", "empty_reply"):
            with self.subTest(why=why):
                self.assertIn(why, planner.EMPTY_ANSWER)

    def test_two_blank_plans_are_the_safe_outcome_and_there_is_no_third_call(self):  # RED on 3341330 (1 call)
        tid, task = self.run_watcher([blank("empty_thinking"), blank("thinking_no_answer"), R(WATCH_PLAN)])
        self.assertEqual(len(self.plan_calls), 2)
        self.assertNotEqual(task["state"], "done", task)
        self.assertIn(planner.NO_ANSWER, task["why"] or "", task)
        self.assertEqual([c for c in self.transport.calls if c[0] != "auth"], [], "no Gmail call: no tool ran")
        row = self.conn.execute("SELECT detail FROM action_log WHERE code = 'agent_failed' ORDER BY id DESC LIMIT 1").fetchone()
        self.assertIsNotNone(row)
        self.assertIn("why=%s" % planner.NO_ANSWER, row[0])
        self.assertIn("last=thinking_no_answer", row[0])

    def test_a_refusal_or_cap_is_not_retried(self):
        _, task = self.run_watcher([R("", ok=False, reason="all_failed"), R(WATCH_PLAN)])
        self.assertEqual(len(self.plan_calls), 1)
        self.assertNotEqual(task["state"], "done", task)
        self.assertNotIn(planner.NO_ANSWER, task["why"] or "")

    def test_a_blank_answer_step_is_retried_once(self):  # RED on 3341330 (the run waited)
        _, task = self.run_watcher([], step_replies=[blank("empty_reply")])
        self.assertEqual(task["state"], "done", task)
        self.assertEqual(len(self.step_calls), 2)

    def test_a_stop_between_the_two_calls_means_no_retry(self):  # RED on 3341330 (the run failed without retry too)
        from jarvis_engine import agents
        stopped = {"n": 0}

        def stop_after_first(conn, name):
            return "stopped" if self.plan_calls else None
        orig = agents.stopped
        agents.stopped = stop_after_first
        self.addCleanup(setattr, agents, "stopped", orig)
        _, task = self.run_watcher([blank("empty_thinking")])
        self.assertEqual(len(self.plan_calls), 1, "a stopped agent is not asked again")
        self.assertNotEqual(task["state"], "done", task)
        self.assertEqual(stopped["n"], 0)


# ---------------------------------------------------------------- 2. queue wait per local call
HOLD_S = 0.6
SLACK_MS = 1500


def perf_cfg():
    d = ll.local_cfg()
    for lane in ("chat", "agents"):
        d["lanes"][lane] = {"data_class": "sensitive", "enabled": True, "cap_per_day": 0, "chain": ["ollama"]}
    return d


class QueueWait(ll.LocalCase):
    def setUp(self):
        super().setUp()
        self.switch(True)
        self.eng = self.engine(perf_cfg())

    def test_migration_47_adds_the_column(self):  # RED on 3341330
        self.assertGreaterEqual(db.SCHEMA_VERSION, 47)  # v1.1.35 (D152): 48 adds call_log.route_reason (test_v1135_route)
        cols = [r[1] for r in self.conn.execute("PRAGMA table_info(call_log)")]
        self.assertIn("queue_wait_ms", cols)

    def last_row(self):
        return self.conn.execute("SELECT provider_kind, lane, outcome, queue_wait_ms FROM call_log "
                                 "WHERE attempt_no > 0 ORDER BY id DESC LIMIT 1").fetchone()

    def test_an_unqueued_local_call_records_a_small_wait(self):  # RED on 3341330
        res = wrapper.call("agents", "work", agent="jarvis", purpose="summary", engine=self.eng)
        self.assertTrue(res.ok, res.reason)
        kind, lane, outcome, wait = self.last_row()
        self.assertEqual((kind, lane, outcome), ("local", "agents", "ok"))
        self.assertIsNotNone(wait)
        self.assertGreaterEqual(wait, 0)
        self.assertLess(wait, SLACK_MS)

    def test_a_queued_local_call_records_the_time_it_waited(self):  # RED on 3341330
        row = {"call_id": "busy", "attempt_no": 1, "ts_start": "2026-11-25T00:00:00+00:00", "day": caps.today(),
               "agent": "jarvis", "ancestors": "", "lane": "agents", "data_class": "sensitive", "purpose": "agent_run",
               "caller": "test", "provider": "ollama", "provider_kind": "local", "model": "qwen3:8b", "spawned": 0}
        rid, full = caps.reserve(self.conn, row, [])
        self.assertIsNotNone(rid, full)

        # The model is held for HOLD_S AFTER the chat call has started to wait for it (its first refused reserve),
        # not from when this thread starts: wrapper.call does work first (model lookup, store opens) whose length
        # depends on the machine, and a hold timed from the thread start made the measured wait vary with it.
        waiting = threading.Event()
        real_reserve = caps.reserve

        def noting_reserve(conn, row_, limits, *a, **k):
            result = real_reserve(conn, row_, limits, *a, **k)
            if result[0] is None and result[1][0] == "local_busy" and row_.get("lane") == "chat":
                waiting.set()
            return result
        caps.reserve = noting_reserve
        self.addCleanup(setattr, caps, "reserve", real_reserve)

        def done():
            waiting.wait(30)
            time.sleep(HOLD_S)
            with self.store.connect() as c:
                caps.finish(c, rid, "ok", latency_ms=int(HOLD_S * 1000))
        t = threading.Thread(target=done)
        t.start()
        self.addCleanup(t.join)
        res = wrapper.call("chat", "hi", agent="jarvis", purpose="summary", engine=self.eng)
        self.assertTrue(res.ok, res.reason)
        kind, lane, outcome, wait = self.last_row()
        self.assertEqual((kind, lane), ("local", "chat"))
        self.assertGreaterEqual(wait, HOLD_S * 1000 * 0.8, "it waited for the busy model")
        self.assertLessEqual(wait, HOLD_S * 1000 + SLACK_MS)

    def test_the_summary_reports_min_median_max(self):  # RED on 3341330
        from jarvis_engine import trace
        for _ in range(3):
            self.assertTrue(wrapper.call("agents", "work", agent="jarvis", purpose="summary", engine=self.eng).ok)
        s = trace.queue_wait(self.conn)
        self.assertEqual(s["n"], 3)
        self.assertLessEqual(s["min_ms"], s["median_ms"])
        self.assertLessEqual(s["median_ms"], s["max_ms"])

    def test_the_wait_changes_no_routing(self):
        import inspect
        src = inspect.getsource(wrapper._call) if hasattr(wrapper, "_call") else inspect.getsource(wrapper)
        self.assertIn("note_queue_wait", src)
        self.assertIn("LOCAL_QUEUE_WAIT_S", src, "the queue limits are unchanged")
        self.assertEqual(wrapper.LOCAL_QUEUE_WAIT_S, {"chat": 180.0, "agents": 300.0})


if __name__ == "__main__":
    unittest.main()
