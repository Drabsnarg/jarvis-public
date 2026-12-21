"""v1.1.27 (D131): an over-long or non-string unsubscribe value no longer refuses the message.

Live check 6 of the v1.1.26 install failed (spam-filter preview, task 132; the scheduled run 131 too): classify raised
`Invalid unsubscribe metadata` (gmail_triage._snapshot) because one inbox message's List-Unsubscribe value was over
2048 characters (HYPOTHESIS from the code; the message was not read). One such message aborted the whole classify, so
the whole sweep. Test-first: the tests marked RED fail on the v1.1.26 code and pass after the fix.

The fix: such a value is treated as absent (""), never cut. A cut URL would be a broken or different link, and the
dashboard already shows no unsubscribe link for a value over 2048 (settings.js unsubscribeTargets). Every other
validation of the message (id, labels, received time, thread id) still refuses. Nothing reads the value to judge a
message, so no verdict changes.
"""
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_gmail_triage as tgt  # noqa: E402  (FakeGmail)
import test_gmail_workflows as tgw  # noqa: E402  (WorkflowCase, FakeTransport)
import test_v1122_fixround as base  # noqa: E402  (SpamBase)
import test_v1126 as t26  # noqa: E402  (judge_for, SPAM_OPS)
from jarvis_engine import agent_tools, agents, grants, task_record as tr  # noqa: E402
from jarvis_engine.gmail_triage import Triage, classify  # noqa: E402

LONG = "<https://list.example.test/unsubscribe?t=" + "a" * 2100 + ">, <mailto:leave@list.example.test>"
EDGE = "<https://list.example.test/u?t=" + "b" * (2048 - 32) + ">"  # exactly 2048 characters
assert len(LONG) > 2048 and len(EDGE) == 2048


def message(**over):
    row = dict(id="m1", sender="List <news@list.example.test>", subject="Weekly digest",
               received="2026-11-22T10:00:00Z", labels=["INBOX", "CATEGORY_PROMOTIONS"], thread_id="t1")
    row.update(over)
    return row


class Classify(unittest.TestCase):
    def test_an_over_long_value_is_dropped_not_refused(self):  # RED on v1.1.26
        row = classify(message(unsubscribe=LONG))
        self.assertEqual(row["unsubscribe"], "", "dropped, never cut to a broken link")
        self.assertEqual(row["classification"], classify(message(unsubscribe=""))["classification"])

    def test_a_non_string_value_is_dropped_not_refused(self):  # RED on v1.1.26
        for bad in (None, 123, ["<https://x.example.test>"], {"url": "x"}, b"<https://x.example.test>"):
            with self.subTest(value=repr(bad)):
                self.assertEqual(classify(message(unsubscribe=bad))["unsubscribe"], "")

    def test_a_value_of_exactly_2048_is_kept_unchanged(self):
        self.assertEqual(classify(message(unsubscribe=EDGE))["unsubscribe"], EDGE)

    def test_a_missing_value_is_still_empty(self):
        self.assertEqual(classify(message())["unsubscribe"], "")

    def test_every_other_validation_still_refuses(self):
        for over in ({"id": "bad id!"}, {"labels": "INBOX"}, {"labels": ["x" * 129]}, {"received": 5},
                     {"received": "x" * 65}, {"thread_id": "bad thread!"}):
            with self.subTest(over=over):
                with self.assertRaises(ValueError):
                    classify(message(unsubscribe=LONG, **over))
        with self.assertRaises(ValueError):
            classify("not a message")


class Workflows(tgw.WorkflowCase):
    """The spam-filter's classify step: agent op `classify` -> GmailWorkflows.classify_messages."""

    def setUp(self):
        super().setUp()
        self._account()
        self.transport.add("m1", sender="News <bulk@list.example.test>", subject="Weekly digest",
                           labels=("INBOX", "UNREAD", "CATEGORY_PROMOTIONS"))
        self.transport.add("m2", subject="Invoice question?")
        self.transport.add("m3", sender="Shop <shop@example.test>", subject="Your receipt",
                           labels=("INBOX", "CATEGORY_UPDATES"))
        self.transport.messages["m2"]["unsubscribe"] = LONG

    def test_one_bad_header_no_longer_aborts_the_whole_classify(self):  # RED on v1.1.26
        judged = self.service().classify_messages(["m1", "m2", "m3"])
        self.assertEqual([r["id"] for r in judged], ["m1", "m2", "m3"], "every message is judged")
        self.assertTrue(all("unsubscribe" not in r for r in judged), "classify output still carries no unsubscribe")
        self.assertEqual([c for c in self.transport.calls if c[0] == "modify"], [], "classify changes nothing")


class TriagePaths(unittest.TestCase):
    """Preview, confirm and undo read the message through the same check."""

    def setUp(self):
        self.fake = tgt.FakeGmail()
        self.fake.rows["m1"]["unsubscribe"] = LONG
        self.triage = Triage(self.fake, clock=lambda: 1000, journal_path=":memory:")
        self.addCleanup(self.triage.close)

    def test_preview_trash_and_untrash_work_with_an_over_long_header(self):  # RED on v1.1.26
        self.assertEqual([c["id"] for c in self.triage.list_candidates(2)], ["m1", "m2"])
        preview = self.triage.get_preview(["m1", "m2"])
        self.assertEqual(preview["entries"][0]["message"]["unsubscribe"], "")
        op = self.triage.trash_confirmed(preview["account"], preview["proposal_id"], preview["digest"],
                                         preview["ordered_ids"])
        self.assertEqual([r["status"] for r in op["results"]], ["trashed", "no_action"])
        undo = self.triage.untrash_operation(preview["account"], op["operation_id"], preview["digest"])
        self.assertEqual(undo["results"][0]["status"], "untrashed")
        self.assertEqual((self.fake.trash_calls, self.fake.untrash_calls), (["m1"], ["m1"]))


class Sweep(base.SpamBase):
    """The live failure: the spam-filter fixed sweep (scheduled run and "Test without acting" preview)."""

    def run_sweep(self, task):
        self.inbox(spam=2)
        self.transport.messages["s0"]["unsubscribe"] = LONG
        self.transport.messages["p0"]["unsubscribe"] = LONG
        self.spam_filter(ops=t26.SPAM_OPS)
        calls = []
        tid, result = self.run_named("spam-filter", task, t26.judge_for({"s0": ("spam", 0.97)}, calls=calls))
        return tid, result, calls

    def test_the_preview_judges_every_message_and_changes_nothing(self):  # RED on v1.1.26
        tid, result, calls = self.run_sweep("Test without acting")
        self.assertEqual(result["state"], "done", result)
        self.assertIn("s0", calls)
        self.assertIn("p0", calls)
        self.assertEqual([c for c in self.transport.calls if c[0] == "modify"], [])

    def test_the_scheduled_sweep_acts_exactly_as_before(self):  # RED on v1.1.26
        tid, result, _ = self.run_sweep("Filter spam from my inbox")
        self.assertEqual(result["state"], "done", result)
        moves = [c for c in self.transport.calls if c[0] == "modify" and "SPAM" in c[2]]
        self.assertEqual(moves, [("modify", "s0", ("SPAM",), ("INBOX",))], "same move rule, same single move")
        self.assertEqual([r["op"] for r in tr.steps(self.conn, tid)], ["search", "classify", "label", "move_spam"])


# ================================================================ Part 1 (D132): judge fail-safe
# A message the judge cannot answer (empty, malformed, refused, every provider capped) becomes "unsure": no label
# change, no move, never counted by the breaker; the run continues and its report counts the unjudged messages.
def judge_model(answers, default=("not_spam", 0.95)):
    """answers: id -> (verdict, confidence) | raw reply text | None (the call itself fails: refused / capped)."""
    def model(lane, prompt, **kw):
        assert (kw.get("system") or "").startswith("SPAM CHECK.")
        row = json.loads(prompt.splitlines()[-1])
        a = answers.get(row["id"], default)
        if a is None:
            return base.R("", ok=False, reason="all_failed")
        return base.R(a) if isinstance(a, str) else t26.verdict(*a)
    return model


class JudgeFailSafe(base.SpamBase):
    def sweep(self, answers, task="Filter spam from my inbox", spam=2, default=("not_spam", 0.95)):
        self.inbox(spam=spam)
        self.spam_filter(ops=t26.SPAM_OPS)
        tid, result = self.run_named("spam-filter", task, judge_model(answers, default))
        return tid, result

    def report(self, result):
        return self.ah.read(self.ah.folder("spam-filter", "output"), result["result"], 8192)

    def modified(self):
        return sorted({c[1] for c in self.transport.calls if c[0] == "modify"})

    def test_an_empty_answer_is_unsure_and_the_run_continues(self):  # RED on 9c0b61a
        tid, result = self.sweep({"s0": ("spam", 0.97), "s1": ""})
        self.assertEqual(result["state"], "done", result)
        self.assertEqual(self.modified(), ["s0"], "s1 (unjudged) gets no change at all")
        self.assertEqual([r["op"] for r in tr.steps(self.conn, tid)], ["search", "classify", "label", "move_spam"])
        self.assertIn("1 message could not be judged", self.report(result))

    def test_a_malformed_answer_is_unsure(self):  # RED on 9c0b61a
        _, result = self.sweep({"s1": "I think this one is spam", "p0": '{"verdict": "maybe"}'})
        self.assertEqual(result["state"], "done", result)
        self.assertEqual(self.modified(), [])
        self.assertIn("2 messages could not be judged", self.report(result))

    def test_every_provider_refused_or_capped_changes_nothing_and_never_fails(self):  # RED on 9c0b61a
        ids = [i for i, *_ in base.SPAMMY[:2] + base.REAL]
        _, result = self.sweep({i: None for i in ids})
        self.assertEqual(result["state"], "done", result)
        self.assertEqual(self.modified(), [])
        self.assertIn("%d messages could not be judged" % len(ids), self.report(result))

    def test_unjudged_messages_never_trip_the_breaker(self):  # RED on 9c0b61a
        # 11 spammy of 19 read, all unjudged: counted they would pass both the 30 % and the 10-message limits
        _, result = self.sweep({"s%d" % i: None for i in range(11)}, spam=11)
        self.assertEqual(result["state"], "done", result)
        self.assertEqual(self.modified(), [])
        self.assertFalse(agents.stopped(self.conn, "spam-filter"), "the breaker did not pause the agent")

    def test_the_preview_reports_unjudged_and_changes_nothing(self):  # RED on 9c0b61a
        _, result = self.sweep({"s0": ("spam", 0.99), "s1": ""}, task="Test without acting")
        self.assertEqual(result["state"], "done", result)
        self.assertEqual(self.modified(), [])
        text = self.report(result)
        self.assertIn("Would label s0", text)
        self.assertIn("1 message could not be judged", text)

    def test_all_judged_runs_say_nothing_about_unjudged(self):
        _, result = self.sweep({"s0": ("spam", 0.97)})
        self.assertEqual(result["state"], "done", result)
        self.assertNotIn("could not be judged", self.report(result))


class JudgeFailSafeUnit(unittest.TestCase):
    """_spam_check directly, judge mocked: CJ's blocklist does not flag an unjudged message; a stop still stops."""

    def ctx(self, stop=False):
        c = grants.Context(conn=None, log=None, actor="agent", fixed_sweep=True, task_id=1,
                           should_stop=(lambda: stop))
        c.mail_ids = {"a", "b"}
        c.mail_seen = {"a": {}, "b": {}}
        return c

    ROWS = [{"id": "a", "classification": "blocked_sender", "labels": ["INBOX"]},
            {"id": "b", "classification": "uncertain", "labels": ["INBOX"]}]

    def test_an_unjudged_blocklisted_message_is_not_flagged(self):  # RED on 9c0b61a
        ctx = self.ctx()
        with mock.patch.object(agent_tools, "_spam_judge", return_value=None), \
                mock.patch("jarvis_engine.task_record.set_state"):
            out = agent_tools._spam_check(ctx, "spam-filter", {}, [dict(r) for r in self.ROWS])
        self.assertEqual(out["flagged"], 0)
        self.assertEqual(ctx.mail_flagged, set())
        self.assertEqual(out["unjudged"], 2)
        self.assertEqual(ctx.mail_unjudged, {"a", "b"})
        self.assertEqual([(r["spam_verdict"], r["spam_unjudged"]) for r in out["messages"]], [("unsure", True)] * 2)
        self.assertIsNone(ctx.spam_breaker)

    def test_a_stop_during_judging_still_stops_the_run(self):
        with mock.patch.object(agent_tools, "_spam_judge", return_value=None), \
                mock.patch("jarvis_engine.task_record.set_state"):
            with self.assertRaises(agent_tools.ToolRefused):
                agent_tools._spam_check(self.ctx(stop=True), "spam-filter", {}, [dict(r) for r in self.ROWS])


# ================================================================ Part 2 (D132): gpt-oss reasoning level for the judge
# CONFIRMED on the live model with non-mail prompts (70_LOGS/v1127_probe.jsonl): gpt-oss ignores "think": false and
# reasons at its default level; when that reasoning reaches num_predict the answer is empty (empty_thinking). The fix:
# a caller may ask for a reasoning LEVEL; the local adapter sends it ("think": "low") only to gpt-oss models (other
# models keep "think": false). The spam judge asks for "low" with a 1024 budget and retries ONCE on an empty answer;
# a second empty answer is Part 1's unsure.
import test_a109_local_ai as a109  # noqa: E402
import sqlite3  # noqa: E402
from jarvis_engine import wrapper  # noqa: E402
from jarvis_engine.openai_compat import AttemptRequest  # noqa: E402


class ReasoningLevel(unittest.TestCase):
    def body(self, model, **kw):
        f = a109.Fake()
        p, _ = a109.provider(f, model)
        p.attempt(AttemptRequest("hi", max_tokens=1024, model=model, **kw), None)
        return f.bodies[0]

    def test_a_gpt_oss_call_that_asks_for_low_sends_think_low(self):  # RED on 9c0b61a
        b = self.body("gpt-oss:20b", reasoning="low")
        self.assertEqual(b["think"], "low")
        self.assertEqual(b["options"]["num_predict"], 1024, "no thinking budget is added for a level")

    def test_other_models_still_get_think_false(self):  # RED on 9c0b61a (no reasoning field)
        for model in ("qwen3:8b", "qwen3:14b"):
            with self.subTest(model=model):
                self.assertIs(self.body(model, reasoning="low")["think"], False)

    def test_without_a_level_nothing_changes(self):
        self.assertIs(self.body("gpt-oss:20b")["think"], False)
        b = self.body("gpt-oss:20b", think=True, think_budget=4096)
        self.assertEqual((b["think"], b["options"]["num_predict"]), (True, 5120))

    def test_only_known_levels_are_sent(self):  # RED on 9c0b61a
        self.assertIs(self.body("gpt-oss:20b", reasoning="extreme")["think"], False)

    def test_think_on_wins_over_a_level(self):  # RED on 9c0b61a
        self.assertIs(self.body("gpt-oss:20b", think=True, think_budget=256, reasoning="low")["think"], True)

    def test_the_wrapper_passes_the_level_to_the_local_request(self):  # RED on 9c0b61a
        conn = sqlite3.connect(":memory:")  # no settings tables: every setting reads its default
        self.addCleanup(conn.close)
        opts = wrapper._local_request(conn, {"think": False, "reasoning": "low"}, "gpt-oss:20b")
        self.assertEqual(opts["reasoning"], "low")
        self.assertIsNone(wrapper._local_request(conn, {"think": False}, "gpt-oss:20b")["reasoning"])


class JudgeRequest(base.SpamBase):
    """The spam judge's own request: reasoning low, 1024 tokens, one retry on an empty answer only."""

    def run_with(self, replies):
        """replies: per message id, a list of replies in call order (R objects); default not_spam."""
        self.calls = []

        def model(lane, prompt, **kw):
            row = json.loads(prompt.splitlines()[-1])
            self.calls.append((row["id"], kw))
            queue = replies.get(row["id"])
            return queue.pop(0) if queue else t26.verdict("not_spam", 0.95)
        self.inbox(spam=2)
        self.spam_filter(ops=t26.SPAM_OPS)
        return self.run_named("spam-filter", "Filter spam from my inbox", model)

    def test_the_judge_asks_for_low_reasoning_and_1024_tokens(self):  # RED on 9c0b61a
        _, result = self.run_with({})
        self.assertEqual(result["state"], "done", result)
        kw = self.calls[0][1]
        self.assertEqual((kw.get("reasoning"), kw.get("max_tokens"), kw.get("think")), ("low", 1024, False))

    def test_one_retry_on_an_empty_answer_then_the_verdict_counts(self):  # RED on 9c0b61a
        empty = base.R("", ok=False, reason="empty_thinking")
        _, result = self.run_with({"s0": [empty, t26.verdict("spam", 0.97)]})
        self.assertEqual(result["state"], "done", result)
        self.assertEqual([i for i, _ in self.calls].count("s0"), 2)
        moves = [c for c in self.transport.calls if c[0] == "modify" and "SPAM" in c[2]]
        self.assertEqual(moves, [("modify", "s0", ("SPAM",), ("INBOX",))])

    def test_two_empty_answers_are_unsure_and_there_is_no_third_call(self):  # RED on 9c0b61a
        empty = lambda why: base.R("", ok=False, reason=why)  # noqa: E731
        _, result = self.run_with({"s0": [empty("empty_thinking"), empty("thinking_no_answer"), t26.verdict("spam", 0.99)]})
        self.assertEqual(result["state"], "done", result)
        self.assertEqual([i for i, _ in self.calls].count("s0"), 2)
        self.assertEqual([c for c in self.transport.calls if c[0] == "modify"], [])

    def test_a_refusal_or_cap_is_not_retried(self):  # RED on 9c0b61a (the run failed)
        _, result = self.run_with({"s0": [base.R("", ok=False, reason="all_failed"), t26.verdict("spam", 0.99)]})
        self.assertEqual(result["state"], "done", result)
        self.assertEqual([i for i, _ in self.calls].count("s0"), 1)
        self.assertEqual([c for c in self.transport.calls if c[0] == "modify"], [])


if __name__ == "__main__":
    unittest.main()
