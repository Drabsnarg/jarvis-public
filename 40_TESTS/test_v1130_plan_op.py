"""v1.1.30 (D145) item 2: the planner op-check. Test-first; RED on 7222aed (70_LOGS/v1130a_red_plan_op.txt).

Live (inbox-watcher tasks 325, 346, 396 on v1.1.28; 70_LOGS/v1129g_failed_tasks.txt, 70_LOGS/v1130a_opnull.txt): step 1
gmail search passed; step 2 was a planned gmail step that ran with args {"id": ...} and NO op, so the gmail tool refused
it (bad_op) and the task failed step_check_failed. Three gaps, each closed here:
1. plan time: a gmail step whose args are an object without a valid op ({"id": ...}, {"op": null}, {}, an unknown op)
   is refused with the exact fault; the planner is asked again once with it (the existing re-prompt); still invalid ->
   no_valid_plan, no tool runs, and the second identical refusal ends the task with the plain D116 reason.
2. a valid planned op is KEPT when code defers a step's guessed args (ids planned before the search ran); before, the
   record lost it (op None) and the step had to guess its op again.
3. step time: a reply with no valid op takes the planned op; with none planned it is asked again once with the fault;
   still invalid -> the task ends "no_valid_op" and the gmail tool is never called for it.
`"args": null` stays a valid plan (the shipped planning prompt asks for it when args depend on an earlier step).
Fakes only: in-memory Gmail transport and scripted models; no network.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v1120_s3 as s3  # noqa: E402
from jarvis_engine import agent_work, agents, task_record as tr  # noqa: E402
from unittest import mock  # noqa: E402

R = s3.R
G = {"gmail", "notify_cj", "write_output"}
OPS = {"status", "search", "read", "thread", "classify", "scan"}
SEARCH = ('{"tool": "gmail", "args": {"op": "search", "filters": {"in_folder": "inbox"}, "limit": 3}, "expect": "new mail", '
          '"check": {"kind": "min_items", "field": "messages", "n": 0}}')


def plan(step2_args):
    return 'PLAN {"steps": [%s, {"tool": "gmail", "args": %s, "expect": "the message", "check": {"kind": "tool_ok"}}]}' % (
        SEARCH, step2_args)


# the recorded live shape (task_step args keys ['id'], no op) and its near relatives
NO_OP_SHAPES = ('{"id": "m1"}', '{"op": null, "id": "m1"}', '{}', '{"op": "frobnicate", "id": "m1"}', '{"op": 7}')


class PlanTime(unittest.TestCase):
    def test_a_gmail_step_with_args_but_no_valid_op_is_refused_with_the_fault(self):
        for shape in NO_OP_SHAPES:
            with self.assertRaises(tr.PlanRefused, msg=shape) as cm:
                tr.parse_plan(plan(shape), G, 20, gmail_ops=OPS)
            self.assertEqual(cm.exception.code, "bad_plan", shape)
            self.assertIn("step 2", cm.exception.detail, shape)
            self.assertIn('"op"', cm.exception.detail, shape)
            self.assertIn("read", cm.exception.detail, "the fault names the agent's own gmail ops: " + shape)

    def test_the_same_shapes_are_refused_without_a_gmail_ops_list(self):
        for shape in NO_OP_SHAPES:
            with self.assertRaises(tr.PlanRefused, msg=shape):
                tr.parse_plan(plan(shape), G, 20)

    def test_args_null_is_still_a_valid_plan(self):
        steps = tr.parse_plan(plan("null"), G, 20, gmail_ops=OPS)
        self.assertEqual((steps[1]["tool"], steps[1]["op"], steps[1]["args"]), ("gmail", None, None))

    def test_a_valid_planned_op_is_kept_when_its_guessed_args_are_deferred(self):
        steps = tr.parse_plan(plan('{"op": "read", "id": "guess-before-search"}'), G, 20, gmail_ops=OPS)
        self.assertIsNone(steps[1]["args"], "ids planned before the search ran are still guesses")
        self.assertEqual(steps[1]["op"], "read", "the planned op is kept for the step")
        steps = tr.parse_plan(plan('{"op": "read", "id": "..."}'), G, 20, gmail_ops=OPS)
        self.assertEqual((steps[1]["args"], steps[1]["op"]), (None, "read"), "a placeholder id keeps the op too")

    def test_other_tools_are_unchanged(self):
        steps = tr.parse_plan('PLAN {"steps": [{"tool": "notify_cj", "args": {"message_id": "m1", "rule": "r"}}]}', G, 20)
        self.assertEqual((steps[0]["tool"], steps[0]["op"]), ("notify_cj", None))


class RunTime(s3.F1Base):
    # the fake transport: a 3-message inbox search = search + one detail per message; a read adds one more detail
    SEARCH_ONLY = ["search", "detail", "detail", "detail"]

    def gmail_calls(self):
        return [c[0] for c in self.transport.calls]

    def attempt(self, tid, model):
        with mock.patch("jarvis_engine.wrapper.call", model):
            agent_work.run_task(self.core, self.conn, agents.get_task(self.conn, tid))
        return agents.get_task(self.conn, tid)

    def test_the_live_shape_is_refused_at_plan_time_and_the_corrected_plan_runs(self):
        prompts = []

        def model(lane, prompt, **kw):
            if "PLANNING." in (kw.get("system") or ""):
                prompts.append(prompt)
                return R(plan('{"id": "m1"}') if len(prompts) == 1 else plan('{"op": "read", "id": "m1"}'))
            if "Reply with exactly one line for this step" in prompt:
                return R('TOOL {"tool": "gmail", "args": {"op": "read", "id": "m1"}}')
            return R("Avery Lane: Lunch plans?")
        task = self.attempt(self.queue(), model)
        self.assertEqual(task["state"], "done", task)
        self.assertEqual(len(prompts), 2, "the planner is asked once more")
        self.assertIn("refused", prompts[1])
        self.assertIn('"op"', prompts[1], "the re-prompt names the missing op")
        rows = tr.steps(self.conn, task["id"])
        self.assertEqual([(r["tool"], r["op"], r["state"]) for r in rows[:2]], [("gmail", "search", "pass"), ("gmail", "read", "pass")])

    def test_the_live_shape_twice_runs_no_tool_and_ends_with_a_plain_reason(self):
        def model(lane, prompt, **kw):
            if "PLANNING." in (kw.get("system") or ""):
                return R(plan('{"id": "m1"}'))
            raise AssertionError("no step or answer call after a refused plan")
        tid = self.queue()
        first = self.attempt(tid, model)
        self.assertEqual(self.gmail_calls(), [], "no tool ran")
        self.assertIsNone(tr.record(self.conn, tid), "no record was written for a refused plan")
        reasons = [r[0] for r in self.conn.execute("SELECT reason FROM agent_job_attempt WHERE task_id=?", (tid,))]
        self.assertTrue(reasons and reasons[0].startswith("no_valid_plan: step 2"), reasons)
        if first["state"] == "queued":  # the existing retry rules: the second identical refusal stops it plainly
            self.conn.execute("UPDATE agent_job_retry SET not_before=0 WHERE task_id=?", (tid,))
            first = self.attempt(tid, model)
        self.assertEqual(first["state"], "refused", first)
        self.assertIn("plan was refused twice", first["why"])
        self.assertEqual(self.gmail_calls(), [], "still no tool ran")

    def test_a_deferred_step_keeps_its_planned_op_when_the_reply_leaves_it_out(self):
        # the likely live path: the plan named op read with a guessed id; code deferred the args; the step-time reply
        # was {"id": ...} with no op (as the live step 2 ran)
        def model(lane, prompt, **kw):
            if "PLANNING." in (kw.get("system") or ""):
                return R(plan('{"op": "read", "id": "guess"}'))
            if "Reply with exactly one line for this step" in prompt:
                self.assertIn('"op": "read"', prompt, "the step question names the planned op")
                return R('TOOL {"tool": "gmail", "args": {"id": "m1"}}')
            return R("Avery Lane: Lunch plans?")
        task = self.attempt(self.queue(), model)
        self.assertEqual(task["state"], "done", task)
        rows = tr.steps(self.conn, task["id"])
        self.assertEqual((rows[1]["op"], rows[1]["state"], rows[1]["args"].get("id")), ("read", "pass", "m1"))

    def test_a_step_reply_without_a_valid_op_is_asked_once_more_then_ends_plainly_with_no_tool_call(self):
        asks = []

        def model(lane, prompt, **kw):
            if "PLANNING." in (kw.get("system") or ""):
                return R(plan("null"))
            if "Reply with exactly one line for this step" in prompt:
                asks.append(prompt)
                return R('TOOL {"tool": "gmail", "args": {"id": "m1"}}')
            raise AssertionError("no answer call after an invalid step")
        task = self.attempt(self.queue(), model)
        self.assertEqual(len(asks), 2, "asked once more")
        self.assertIn('"op"', asks[1][len(asks[0]):], "the second question names the missing op")
        self.assertEqual(task["state"], "failed", task)
        self.assertEqual(task["why"], "no_valid_op", task)
        rows = tr.steps(self.conn, task["id"])
        self.assertEqual((rows[1]["state"], rows[1]["evidence"]["why"]), ("fail", "no_valid_op"))
        self.assertEqual(self.gmail_calls(), self.SEARCH_ONLY, "the gmail tool ran only for step 1")

    def test_a_step_reply_corrected_on_the_second_ask_runs(self):
        asks = []

        def model(lane, prompt, **kw):
            if "PLANNING." in (kw.get("system") or ""):
                return R(plan("null"))
            if "Reply with exactly one line for this step" in prompt:
                asks.append(prompt)
                return R('TOOL {"tool": "gmail", "args": {"id": "m1"}}' if len(asks) == 1 else
                         'TOOL {"tool": "gmail", "args": {"op": "read", "id": "m1"}}')
            return R("Avery Lane: Lunch plans?")
        task = self.attempt(self.queue(), model)
        self.assertEqual(task["state"], "done", task)
        rows = tr.steps(self.conn, task["id"])
        self.assertEqual((rows[1]["op"], rows[1]["state"]), ("read", "pass"))

    def test_an_added_gmail_row_without_an_op_never_reaches_the_tool(self):
        # defense in depth: a row added at the answer (or resumed from an older record) is checked before the tool runs
        def model(lane, prompt, **kw):
            if "PLANNING." in (kw.get("system") or ""):
                return R('PLAN {"steps": [%s]}' % SEARCH)
            if "All tool steps are done" in prompt:
                return R('TOOL {"tool": "gmail", "args": {"id": "m1"}}')
            return R("Avery Lane: Lunch plans?")
        task = self.attempt(self.queue(), model)
        self.assertEqual(self.gmail_calls(), self.SEARCH_ONLY, "the added row never reached the gmail tool")
        bad = [r for r in tr.steps(self.conn, task["id"]) if r["tool"] == "gmail" and r["state"] == "fail"]
        for r in bad:
            self.assertEqual(r["evidence"]["why"], "no_valid_op", r)


if __name__ == "__main__":
    unittest.main()
