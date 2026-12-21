"""v1.1.22 fix round 2: the six BLOCKING findings of 60_AUDIT/AUDIT_20261117_v1122_fixround.md (audited 11822f1).

Each test is the audit's reproduction (or the closest fixture form of it) and was seen failing on code f8c5d6b before its
fix (70_LOGS/v1122_r2_red_on_f8c5d6b.txt).
1. propose_send (and a draft update/delete) uses only the draft THIS run's draft step created, never an older own draft.
2. The spam breaker decides on the run's full classification before any change lands; the trip notice says what changed.
3. A delegated Gmail grant keeps the stricter of the parent's and the child's breaker limits.
4. A protected classification at any point removes that id from the run's flagged set.
5. A resumed run never reports success while a planned change step has not run on fresh classification evidence.
6. A Gmail change that raised (journaled "uncertain") makes the step uncertain and the task not done.
Fakes only: the in-memory Gmail transport, scripted models and fixture services; no network, no live mail.
"""
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v1122_fixround as f1  # noqa: E402
from jarvis_engine import agent_tools, agents, grants, notifications, subagents  # noqa: E402
from jarvis_engine import task_record as tr  # noqa: E402

R = f1.R
DRAFT_ONLY = ('PLAN {"steps": [{"tool": "gmail", "args": {"op": "draft", "action": "create", "mode": "new", "to": '
              '["cj@example.test"], "subject": "Older draft", "body": "Made by an earlier task."}, "expect": "a draft", '
              '"check": {"kind": "tool_ok"}}]}')


def step(expect, args=None):
    return {"tool": "gmail", "args": args, "expect": expect, "check": {"kind": "tool_ok"}}


SEARCH = {"tool": "gmail", "args": {"op": "search", "filters": {"in_folder": "inbox"}, "limit": 25}, "expect": "inbox",
          "check": {"kind": "min_items", "field": "messages", "n": 0}}


def plan(*steps):
    return "PLAN " + json.dumps({"steps": list(steps)})


class SendModel:
    """Plans `plan_line`; at a step-time ask answers with `answer` (a TOOL line)."""

    def __init__(self, plan_line, answer=None):
        self.plan_line, self.answer = plan_line, answer

    def __call__(self, lane, prompt, **kw):
        if "PLANNING." in (kw.get("system") or ""):
            return R(self.plan_line)
        if "Reply with exactly one line for this step" in prompt and self.answer:
            return R(self.answer)
        return R("Done.")


class Fix1DraftBinding(f1.PlannedTemplates):
    def setUp(self):
        super().setUp()
        grants.give(self.conn, self.log, "mail-reader", "gmail", {"ops": ["draft", "propose_send"]}, "cj_gui")

    def older_draft(self):
        tid, _ = self.run_named("mail-reader", "Make a draft", SendModel(DRAFT_ONLY))
        return json.loads(tr.steps(self.conn, tid)[0]["evidence"]["view"])["draft_id"]

    def cards(self):
        return [r[0] for r in self.conn.execute("SELECT draft_id FROM send_proposal")]

    def test_a_concrete_older_draft_id_never_replaces_this_runs_draft(self):
        # audit repro: an open draft from task A; task B runs LIVE_SEND and the step-time model answers with A's id
        older = self.older_draft()
        tid, task = self.run_named("mail-reader", "Draft a test mail to me and propose it", SendModel(
            f1.LIVE_SEND, 'TOOL {"tool": "gmail", "args": {"op": "propose_send", "draft_id": "%s"}}' % older))
        rows = tr.steps(self.conn, tid)
        made = json.loads(rows[0]["evidence"]["view"])["draft_id"]
        self.assertNotEqual(made, older)
        self.assertNotIn(older, self.cards(), "the older draft is never proposed")
        self.assertEqual(self.cards(), [made], "the card is for the draft this run's step 1 made")
        self.assertEqual(rows[1]["args"]["draft_id"], made)

    def test_an_older_own_draft_is_refused_without_a_draft_step_in_the_run(self):
        older = self.older_draft()
        line = plan(step("proposed", {"op": "propose_send", "draft_id": older}))
        tid, task = self.run_named("mail-reader", "Propose my older draft", SendModel(line))
        rows = tr.steps(self.conn, tid)
        self.assertEqual(rows[0]["state"], "fail", rows[0])
        self.assertIn("draft_not_from_this_run", json.dumps(rows[0]["evidence"]))
        self.assertEqual(self.cards(), [])
        self.assertNotEqual(task["state"], "done")

    def test_two_drafts_made_in_the_run_and_no_exact_id_is_refused_before_the_proposal(self):
        create = {"op": "draft", "action": "create", "mode": "new", "to": ["cj@example.test"], "subject": "A", "body": "a"}
        line = plan(step("draft a", create), step("draft b", dict(create, subject="B")),
                    step("proposed", {"op": "propose_send", "draft_id": ""}))
        tid, task = self.run_named("mail-reader", "Two drafts", SendModel(
            line, 'TOOL {"tool": "gmail", "args": {"op": "propose_send", "draft_id": ""}}'))
        rows = tr.steps(self.conn, tid)
        self.assertEqual(rows[2]["state"], "fail", rows[2])
        self.assertIn("ambiguous_draft", json.dumps(rows[2]["evidence"]))
        self.assertEqual(self.cards(), [])

    def test_a_draft_update_after_a_draft_step_touches_only_this_runs_draft(self):
        older = self.older_draft()
        create = {"op": "draft", "action": "create", "mode": "new", "to": ["cj@example.test"], "subject": "New", "body": "x"}
        line = plan(step("draft", create), step("updated", None))
        tid, task = self.run_named("mail-reader", "Draft and fix it", SendModel(
            line, 'TOOL {"tool": "gmail", "args": {"op": "draft", "action": "update", "draft_id": "%s", '
                  '"changes": {"body": "changed"}}}' % older))
        rows = tr.steps(self.conn, tid)
        # v1.1.23 item 2b (audit 20261118 LOW 4): the update named the older draft, so it is refused (not moved onto
        # this run's draft); neither draft is changed by that step
        self.assertEqual(rows[1]["state"], "fail", rows[1])
        self.assertIn("draft_not_from_this_run", json.dumps(rows[1]["evidence"]))
        svc = self.access.service(None)
        self.addCleanup(svc.close)
        self.assertEqual(svc._owned(older, "agent:mail-reader").get("revision"), 1, "the older draft is unchanged")

    def test_a_direct_propose_of_a_draft_from_an_earlier_run_is_refused(self):
        older = self.older_draft()
        ctx = grants.Context(conn=self.conn, log=self.log, actor="core", home=self.home, allowed_base=self.base,
                             resolver=self.vols, gmail=self.access)
        out = grants.use(ctx, "mail-reader", "gmail", {"op": "propose_send", "draft_id": older})
        self.assertEqual(out["why"], "draft_not_from_this_run", out)
        made = grants.use(ctx, "mail-reader", "gmail", {"op": "draft", "action": "create", "mode": "new",
                                                        "to": ["cj@example.test"], "subject": "Now", "body": "b"})
        ok = grants.use(ctx, "mail-reader", "gmail", {"op": "propose_send", "draft_id": made["result"]["draft_id"]})
        self.assertTrue(ok["ok"], ok)


class SpamModel:
    """A spam-filter run: judge answers in order from `judgements`; step asks are told apart by their expect text."""

    def __init__(self, line, judgements, on_judge=None, label_reply=None):
        self.line, self.judgements, self.on_judge, self.judge_n = line, list(judgements), on_judge, 0
        self.label_reply = label_reply

    def __call__(self, lane, prompt, **kw):
        system = kw.get("system") or ""
        if system.startswith("SPAM CHECK."):
            got = self.judgements[min(self.judge_n, len(self.judgements) - 1)]
            self.judge_n += 1
            if self.on_judge:
                self.on_judge(self.judge_n)
            return f1.s3.judge_reply(prompt, kw, got)
        if "PLANNING." in system:
            return R(self.line)
        if "Reply with exactly one line for this step" in prompt:
            now = f1._now_step(prompt)
            if "classified" in now:
                return R('TOOL {"tool": "gmail", "args": {"op": "classify", "ids": []}}')
            if self.label_reply is not None:
                return self.label_reply
            return R('TOOL {"tool": "gmail", "args": {"op": "label", "ids": [], "label": "JARVIS/Spam"}}')
        return R("Labelled the spam.")


class Fix2BreakerBeforeChange(f1.SpamBase):
    def notices(self):
        return [n for n in notifications.list_items(self.conn, limit=100)["items"] if "spam-filter" in (n.get("source") or "")]

    def test_a_later_classify_step_cannot_land_a_label_before_its_trip(self):
        # audit repro: SPAM_PLAN + a second classify after label; judge 1 -> s0, judge 2 -> s0..s5 (trips)
        self.inbox(spam=6)
        self.spam_filter()
        line = plan(SEARCH, step("classified"), step("labelled"), step("classified again"))
        tid, task = self.run_named("spam-filter", "Filter spam", SpamModel(line, [["s0"], ["s%d" % i for i in range(6)]]))
        self.assertEqual(self.labelled(), [], "no change lands while a classification is still to come")
        self.assertNotEqual(task["state"], "done")
        self.assertIn("spam_breaker", task["why"])

    def test_an_explicit_classify_after_a_change_step_refuses_the_change(self):
        self.inbox(spam=6)
        self.spam_filter()
        line = plan(SEARCH, step("classified", {"op": "classify", "ids": []}), step("labelled"),
                    step("classified again", {"op": "classify", "ids": []}))
        tid, task = self.run_named("spam-filter", "Filter spam", SpamModel(line, [["s0"], ["s%d" % i for i in range(6)]]))
        self.assertEqual(self.labelled(), [])
        rows = tr.steps(self.conn, tid)
        self.assertEqual([r["op"] for r in rows], ["search", "classify"])
        self.assertIn("spam_breaker", task["why"])

    def test_a_classify_after_a_change_in_the_same_run_is_refused(self):
        self.inbox(spam=2)
        self.spam_filter()
        ctx = grants.Context(conn=self.conn, log=self.log, actor="core", gmail=self.access)
        scope = grants.live(self.conn, "spam-filter", "gmail")[0]["scope"]
        with mock.patch.object(agent_tools, "_spam_judge", lambda c, a, rows: {"s0"}):
            agent_tools.gmail(ctx, "spam-filter", scope, {"op": "search", "filters": {"in_folder": "inbox"}, "limit": 25})
            ids = sorted(ctx.mail_ids)
            agent_tools.gmail(ctx, "spam-filter", scope, {"op": "classify", "ids": ids})
            agent_tools.gmail(ctx, "spam-filter", scope, {"op": "label", "ids": ["s0"], "label": "JARVIS/Spam"})
            with self.assertRaises(agent_tools.ToolRefused) as cm:
                agent_tools.gmail(ctx, "spam-filter", scope, {"op": "classify", "ids": ids})
        self.assertEqual(cm.exception.code, "classification_closed")

    def test_the_trip_notice_states_what_this_run_changed(self):
        self.inbox(spam=6)
        self.spam_filter()
        ctx = grants.Context(conn=self.conn, log=self.log, actor="core", gmail=self.access)
        scope = grants.live(self.conn, "spam-filter", "gmail")[0]["scope"]
        ctx.mail_changes.append({"op": "mark_read", "ids": ["p0"], "results": [{"id": "p0", "status": "marked_read"}]})
        with mock.patch.object(agent_tools, "_spam_judge", lambda c, a, rows: {"s%d" % i for i in range(6)}):
            agent_tools.gmail(ctx, "spam-filter", scope, {"op": "search", "filters": {"in_folder": "inbox"}, "limit": 25})
            agent_tools.gmail(ctx, "spam-filter", scope, {"op": "classify", "ids": sorted(ctx.mail_ids)[:25]})
        self.assertTrue(ctx.spam_breaker)
        text = self.notices()[0]["explanation"]
        self.assertNotIn("Nothing was labelled", text)
        self.assertIn("1 message", text)

    def test_a_trip_with_no_change_says_nothing_changed(self):
        self.inbox(spam=6)
        self.spam_filter()
        self.run_spam(["s%d" % i for i in range(6)])
        self.assertEqual(self.labelled(), [])
        self.assertIn("Nothing was labelled or archived", self.notices()[0]["explanation"])


class Fix3DelegatedBreaker(unittest.TestCase):
    def row(self, **scope):
        return {"tool": "gmail", "per_hour": 30, "per_day": 200,
                "scope": dict({"ops": ["classify", "archive"], "account": None}, **scope)}

    def test_the_stricter_breaker_limits_of_parent_and_child_win(self):
        g = subagents.intersect([self.row(breaker_pct=100, breaker_max=500), self.row(breaker_pct=10, breaker_max=1)])
        self.assertEqual((g["scope"]["breaker_pct"], g["scope"]["breaker_max"]), (10, 1))
        g = subagents.intersect([self.row(breaker_pct=10, breaker_max=1), self.row(breaker_pct=100, breaker_max=500)])
        self.assertEqual((g["scope"]["breaker_pct"], g["scope"]["breaker_max"]), (10, 1))

    def test_an_omitted_limit_counts_as_the_shipped_default(self):
        g = subagents.intersect([self.row(breaker_pct=100, breaker_max=500), self.row()])
        self.assertEqual((g["scope"]["breaker_pct"], g["scope"]["breaker_max"]),
                         (agent_tools.BREAKER_PCT, agent_tools.BREAKER_MAX))
        g = subagents.intersect([self.row(), self.row(breaker_pct=5, breaker_max=2), self.row(breaker_pct=50)])
        self.assertEqual((g["scope"]["breaker_pct"], g["scope"]["breaker_max"]), (5, 2))


class Fix4ProtectedSticks(f1.SpamBase):
    def test_a_message_that_turns_important_before_the_change_is_not_labelled(self):
        # audit repro: classify twice before label; judge says s0 both times; s0 turns IMPORTANT after the first
        self.inbox(spam=2)
        self.spam_filter()

        def important(n):
            if n == 1:
                self.transport.messages["s0"]["labels"].append("IMPORTANT")
        line = plan(SEARCH, step("classified"), step("classified again"), step("labelled"))
        tid, task = self.run_named("spam-filter", "Filter spam", SpamModel(line, [["s0"], ["s0"]], on_judge=important))
        self.assertNotIn("s0", self.labelled(), "protected at any point: never changed in this run")

    def test_a_flag_the_latest_judgement_clears_is_dropped(self):
        self.inbox(spam=2)
        self.spam_filter()
        line = plan(SEARCH, step("classified"), step("classified again"), step("labelled"))
        self.run_named("spam-filter", "Filter spam", SpamModel(line, [["s0", "s1"], ["s1"]]))
        self.assertEqual(self.labelled(), ["s1"])

    def test_protection_is_sticky_even_if_a_later_batch_no_longer_shows_it(self):
        self.inbox(spam=2)
        self.spam_filter()

        self.transport.messages["s0"]["labels"].append("IMPORTANT")
        def flip(n):
            labels = self.transport.messages["s0"]["labels"]
            if "IMPORTANT" in labels:
                labels.remove("IMPORTANT")
        line = plan(SEARCH, step("classified"), step("classified again"), step("classified third"), step("labelled"))
        # the first judge call happens before IMPORTANT is set, the second sees it, the third no longer does
        self.run_named("spam-filter", "Filter spam", SpamModel(line, [["s0"], ["s0"], ["s0"]], on_judge=flip))
        self.assertNotIn("s0", self.labelled())


class Fix5ResumeNeverFakesSuccess(f1.SpamBase):
    def test_a_resumed_spam_task_does_not_report_done_without_its_label(self):
        # audit repro: flag s0, the deferred label step's model call is refused_cap, then resume with the normal model
        self.inbox(spam=2)
        self.spam_filter()
        # A historical planned record can survive the upgrade with a pending change.
        tid = agents.task_create(self.conn, self.log, "spam-filter", "Filter spam", "cj_gui", "cj_gui")
        tr.create(self.conn, tid, "spam-filter", "Filter spam", [
            dict(SEARCH, op="search", check_kind="tool_ok"),
            dict(step("label", {"op":"label","ids":["s0"]}), op="label", check_kind="tool_ok")])
        tr.finish_step(self.conn, tid, 1, True, {"ok": True})
        task = self.run_task(tid, SpamModel(f1.SPAM_PLAN, [["s0"]]))
        self.assertEqual(self.labelled(), [])
        self.assertEqual(task["state"], "refused")
        self.assertEqual(tr.steps(self.conn, tid)[1]["state"], "fail")

    def test_a_change_step_without_any_classify_in_the_run_is_not_a_success(self):
        self.inbox(spam=2)
        self.spam_filter()
        tid, task = self.run_named("spam-filter", "Filter spam", SpamModel(f1.NO_CLASSIFY_PLAN, [["s0"]]))
        rows = tr.steps(self.conn, tid)
        self.assertEqual([r["op"] for r in rows], ["search", "classify", "label"])
        self.assertEqual(self.labelled(), ["s0"])

    def test_a_fresh_classification_with_nothing_flagged_is_still_a_success(self):
        self.inbox(spam=2)
        self.spam_filter()
        tid, task = self.run_spam([])
        rows = tr.steps(self.conn, tid)
        self.assertEqual([r["op"] for r in rows], ["search", "classify"])
        self.assertEqual(self.labelled(), [])
        self.assertEqual(task["state"], "done")


class Fix6UncertainEffects(f1.SpamBase):
    def raising(self, bad):
        real = self.transport.modify

        def modify(ident, add=(), remove=()):
            if ident in bad:
                raise OSError("connection reset (fixture)")
            return real(ident, add, remove)
        return modify

    def test_a_change_that_raised_is_uncertain_and_the_task_is_not_done(self):
        # audit repro: run_spam(["s0"]) with the transport's modify raising before it changes the message
        self.inbox(spam=2)
        self.spam_filter()
        with mock.patch.object(self.transport, "modify", self.raising({"s0"})):
            tid, task = self.run_spam(["s0"])
        rows = tr.steps(self.conn, tid)
        self.assertEqual(rows[2]["state"], "uncertain", rows[2])
        self.assertNotEqual(task["state"], "done", task)
        self.assertIn("uncertain", json.dumps(rows[2]["evidence"]))

    def test_a_mixed_batch_with_one_uncertain_message_is_not_a_success(self):
        self.inbox(spam=2)
        self.spam_filter()
        with mock.patch.object(self.transport, "modify", self.raising({"s1"})):
            tid, task = self.run_spam(["s0", "s1"])
        rows = tr.steps(self.conn, tid)
        self.assertEqual(rows[2]["state"], "uncertain", rows[2])
        self.assertNotEqual(task["state"], "done")

    def test_the_tool_result_never_says_done_for_an_uncertain_batch(self):
        self.inbox(spam=2)
        self.spam_filter()
        ctx = grants.Context(conn=self.conn, log=self.log, actor="core", gmail=self.access)
        scope = grants.live(self.conn, "spam-filter", "gmail")[0]["scope"]
        with mock.patch.object(agent_tools, "_spam_judge", lambda c, a, rows: {"s0"}), \
                mock.patch.object(self.transport, "modify", self.raising({"s0"})):
            agent_tools.gmail(ctx, "spam-filter", scope, {"op": "search", "filters": {"in_folder": "inbox"}, "limit": 25})
            agent_tools.gmail(ctx, "spam-filter", scope, {"op": "classify", "ids": sorted(ctx.mail_ids)[:25]})
            out = agent_tools.gmail(ctx, "spam-filter", scope, {"op": "label", "ids": ["s0"], "label": "JARVIS/Spam"})
        self.assertEqual(out.get("uncertain_ids"), ["s0"], out)
        self.assertNotIn("Done", out.get("note", ""))
        ok, why = tr.run_check("tool_ok", None, {"ok": True, "result": out}, tr.evidence("gmail", {"op": "label"}, {"ok": True, "result": out}))
        self.assertEqual((ok, why), (False, "uncertain_effect"))


if __name__ == "__main__":
    unittest.main()
