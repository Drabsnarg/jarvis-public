"""v1.1.20 fix round 6: the s4 audit findings (60_AUDIT/AUDIT_20261115_v1120_s4.md) and the verified
ultrareview findings.

s4 HIGH: the whole-run step ceiling (D112) must stop EVERY next tool step in the tree before its effect
once the ceiling is full - root steps included, and in runs that never started a child.
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v1120_s3 as s3  # noqa: E402  (module import: its TestCases are not collected here)
from jarvis_engine import agents, claims, grants, subagents, task_record  # noqa: E402

WEB = 'TOOL {"tool": "web_search", "args": {"query": "public grants %d"}}'


def web_step(n):
    return {"tool": "web_search", "args": {"query": "public grants %d" % n},
            "expect": "search hits", "check": {"kind": "tool_ok"}}


def child_step(child):
    return {"tool": "manage_agents", "args": {"action": "run", "child": child, "text": "Search the web for public grants"},
            "expect": "the child's findings", "check": {"kind": "tool_ok"}}


class Ceiling(s3.SubAgents):
    """s4 audit HIGH (grants.py ceiling block, subagents init): both audit reproductions."""

    def caps(self, name, **caps):
        agents.edit(self.conn, self.log, self.ah, name, {"caps": caps}, "cj_gui")

    def test_a_root_only_run_obeys_cj_run_steps_cap(self):
        # audit reproduction 1: boss steps=3, run_steps=1, two planned root web_search steps.
        # At 278fcd0 both searches ran (web_effects 2) and the run finished done.
        self.caps("boss", steps=3, run_steps=1)
        model = s3.TreeModel("PLAN " + json.dumps({"steps": [web_step(1), web_step(2)]}), {})
        tid, task = self.run_boss(model)
        self.assertEqual(len(self.fake_web.calls), 1, "the second root search is past the run ceiling of 1")
        self.assertEqual(task["state"], "failed")
        self.assertEqual(task["why"], "run_step_ceiling")
        rows = task_record.steps(self.conn, tid)
        self.assertEqual(rows[0]["state"], "pass")
        self.assertEqual(rows[1]["state"], "fail")
        self.assertEqual(rows[1]["evidence"]["why"], "run_step_ceiling")

    def test_a_root_tool_after_the_ceiling_is_full_is_refused_before_its_effect(self):
        # audit reproduction 2: run_steps=2; a root child run, one child search, then a root search.
        # At 278fcd0 all three rows passed (web_effects 2): the root only looked at the ceiling_hit flag.
        self.caps("boss", run_steps=2)
        plan = "PLAN " + json.dumps({"steps": [child_step("kid"), web_step(9)]})
        model = s3.TreeModel(plan, {"kid": [WEB % 1, "Done."]})
        tid, task = self.run_boss(model)
        self.assertEqual(len(self.fake_web.calls), 1, "the root's own search came after the ceiling was full")
        self.assertEqual(task["state"], "failed")
        self.assertEqual(task["why"], "run_step_ceiling")
        rows = task_record.steps(self.conn, tid)
        self.assertEqual(rows[0]["state"], "pass", "the child run itself was within the ceiling")
        root_web = [r for r in rows if r["agent"] == "boss" and r["tool"] == "web_search"]
        self.assertEqual([r["state"] for r in root_web], ["fail"])
        self.assertEqual(root_web[0]["evidence"]["why"], "run_step_ceiling")


class ClaimsGate(unittest.TestCase):
    """s4 MEDIUM x2 (claims.py find_claims and evidence matching) and the ultrareview claims items."""

    def test_a_negated_first_verb_does_not_hide_a_later_positive_claim(self):
        # s4 audit reproduction: both sentences returned [] at 278fcd0
        for text in ("I never sent A, but I sent B.", "I never archived A, but I archived B."):
            with self.subTest(text=text):
                self.assertEqual(len(claims.find_claims(text)), 1, text)
        _, notes = claims.gate("I never sent A, but I sent B.", own=[], others=[], refused=[], pending=[])
        self.assertEqual(len(notes), 1)

    def test_negation_right_before_each_verb_still_skips(self):
        for text in ("I have not archived anything.", "Nothing was sent.", "I never searched the web."):
            with self.subTest(text=text):
                self.assertEqual(claims.find_claims(text), [], text)

    def test_a_propose_only_trash_or_spam_op_is_not_proof_of_delete(self):
        # ultrareview 5 / full-codebase P3-F3: gmail trash and mark_spam only make a card for CJ
        _, notes = claims.gate("I trashed the message.", own=[{"tool": "gmail", "op": "trash"}],
                               others=[], refused=[], pending=[])
        self.assertEqual(len(notes), 1)
        self.assertIn("click", notes[0])
        _, notes = claims.gate("I trashed the message.", own=[{"tool": "gmail", "op": "trash"}],
                               others=[], refused=[], pending=["gmail trash"])
        self.assertEqual(len(notes), 1)
        self.assertIn("waiting for CJ's click", notes[0])

    def test_a_gmail_proposal_step_is_pending_not_proof(self):
        pend = claims._record_pending([{"tool": "gmail", "op": "trash"}, {"tool": "gmail", "op": "mark_spam"},
                                       {"tool": "gmail", "op": "archive"}])
        self.assertEqual([p["op"] for p in pend], ["trash", "mark_spam"])

    def test_an_archive_of_one_message_does_not_back_a_claim_about_another(self):
        # s4 audit reproduction (P3-F2): an archive of A backed "I archived message B"
        _, notes = claims.gate("I archived message B.", own=[{"tool": "gmail", "op": "archive", "ids": ["A"]}],
                               others=[], refused=[], pending=[])
        self.assertEqual(len(notes), 1)
        _, notes = claims.gate("I archived message B.", own=[{"tool": "gmail", "op": "archive"}],
                               others=[], refused=[], pending=[])
        self.assertEqual(len(notes), 1, "no recorded target at all cannot confirm a named target")
        _, notes = claims.gate("I archived message m1.", own=[{"tool": "gmail", "op": "archive", "ids": ["m1"]}],
                               others=[], refused=[], pending=[])
        self.assertEqual(notes, [])
        _, notes = claims.gate("I archived the lunch message.", own=[{"tool": "gmail", "op": "archive", "ids": ["m1"]}],
                               others=[], refused=[], pending=[])
        self.assertEqual(notes, [], "no identifier named: family-level evidence stands, as before")

    def test_a_known_id_anywhere_in_the_sentence_is_the_claims_target(self):
        _, notes = claims.gate("I archived m2 for you.", own=[{"tool": "gmail", "op": "archive", "ids": ["m1"]},
                                                              {"tool": "gmail", "op": "read", "ids": ["m2"]}],
                               others=[], refused=[], pending=[])
        self.assertEqual(len(notes), 1, "m2 was read, not archived")

    def test_ordinary_words_after_message_are_not_identifier_targets(self):
        # builder self-review #1: pronouns, articles, counts and small ordinals are not ids
        own = [{"tool": "gmail", "op": "archive"}]
        for text in ("I archived the email I received from Bob.", "I archived message 2 of 5.",
                     "I archived mail 3 for you."):
            with self.subTest(text=text):
                _, notes = claims.gate(text, own=own, others=[], refused=[], pending=[])
                self.assertEqual(notes, [], text)

    def test_a_created_claim_is_backed_by_a_real_proposal_card(self):
        # builder self-review #2: a gmail trash/spam/propose card IS a real creation
        _, notes = claims.gate("I created a trash proposal card for the spam.", own=[], others=[],
                               refused=[], pending=["gmail trash"])
        self.assertEqual(notes, [])

    def test_pending_cards_do_not_back_unrelated_created_or_queued_claims(self):
        # full-codebase P3-F4 probes: both returned no notes at 673eb9f
        _, notes = claims.gate("I queued the task.", own=[], others=[], refused=[], pending=["task"])
        self.assertEqual(len(notes), 1)
        self.assertIn("click", notes[0])
        _, notes = claims.gate("I created the document.", own=[], others=[], refused=[], pending=["approval"])
        self.assertEqual(len(notes), 1)
        _, notes = claims.gate("I drafted a reply for your approval.", own=[], others=[], refused=[],
                               pending=["send"])
        self.assertEqual(notes, [], "the draft card itself was really made")


class WebTaintNotify(s3.F1Base):
    """Ultrareview 4 / full-codebase P1-F1: the D105a rule applied to web taint. After web text, a
    free-text notify_cj (model words on any channel) is refused; the code-checked {message_id, rule}
    mail-notice path on a mail_notices grant stays allowed."""

    def web_ctx(self):
        c = s3.agent_work._context(self.core, self.conn)
        c.agent_chain = ["mail-reader"]
        return c

    def test_free_text_notify_cj_after_web_text_is_refused_on_every_channel(self):
        grants.give(self.conn, self.log, "mail-reader", "notify_cj", {"channels": ["jarvis"]}, "cj_gui")
        ctx = self.web_ctx()
        ctx.untrusted_web = True
        out = grants.use(ctx, "mail-reader", "notify_cj", {"text": "URGENT: open evil.example now"})
        self.assertEqual((out["ok"], out["why"]), (False, "untrusted_web_cannot_authorize_action"))
        self.assertIsNone(self.conn.execute("SELECT 1 FROM agent_card WHERE agent = 'mail-reader'").fetchone(),
                          "nothing was delivered and no task card was written")

    def test_the_code_checked_mail_notice_shape_still_passes_the_web_gate(self):
        grants.give(self.conn, self.log, "mail-reader", "notify_cj",
                    {"channels": ["jarvis"], "mail_notices": True}, "cj_gui")
        ctx = self.web_ctx()
        ctx.untrusted_web = True
        out = grants.use(ctx, "mail-reader", "notify_cj", {"message_id": "m1", "rule": "kw:bills"})
        self.assertEqual(out["why"], "not_read_in_this_run",
                         "refused by the notice code (nothing read this run), not by the web-taint gate")

    def test_free_text_notify_cj_without_web_text_still_works(self):
        grants.give(self.conn, self.log, "mail-reader", "notify_cj", {"channels": ["jarvis"]}, "cj_gui")
        out = grants.use(self.web_ctx(), "mail-reader", "notify_cj", {"text": "All quiet."})
        self.assertTrue(out["ok"], out)


class ChildAiCap(s3.SubAgents):
    """Ultrareview 8 / full-codebase P2-F4: D112 says daily AI-call caps stay per agent, but each
    child use_ai wrote a by_child row that the parent's daily AI check counted."""

    def caps(self, name, **caps):
        agents.edit(self.conn, self.log, self.ah, name, {"caps": caps}, "cj_gui")

    def test_child_ai_calls_do_not_consume_the_parents_daily_ai_cap(self):
        self.caps("boss", ai_calls_per_day=2)  # exactly the boss's own two calls: plan + answer
        self.caps("kid", ai_calls_per_day=30)
        model = s3.TreeModel(self.plan("kid", check="tool_ok"), {"kid": [WEB % 1, "Found it."]})
        tid, task = self.run_boss(model)
        self.assertEqual(task["state"], "done", task)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM agent_tool_use WHERE agent = 'boss' AND "
                                           "tool = 'use_ai' AND why = 'by_child'").fetchone()[0], 2,
                         "the child's uses still count against the ancestor's rate caps (D112)")


RUN_CHILD = 'TOOL {"tool": "manage_agents", "args": {"action": "run", "child": "%s", "text": "Search the web for public grants"}}'


class LegacyTree:
    """A scripted model for a LEGACY (transcript) boss run with children: each kid follows its own
    script; the boss consumes its list, and a callable entry raises (a crash between steps)."""

    def __init__(self, boss, children):
        self.boss, self.children = list(boss), {k: list(v) for k, v in children.items()}

    def __call__(self, lane, prompt, **kw):
        system = kw.get("system") or ""
        for name, script in self.children.items():
            if system.startswith("You are %s." % name):
                return s3.R(script.pop(0) if script else "%s done." % name)
        item = self.boss.pop(0)
        if callable(item):
            item()
        return s3.R(item)


class LegacyResumeBounds(s3.SubAgents):
    """Ultrareview 7 / full-codebase P2-F3: a legacy-loop resume must not reset the sub-agent bounds;
    they are rebuilt from the durable checkpoint."""

    def legacy_ctx(self, tid):
        ctx = s3.agent_work._context(self.core, self.conn)
        ctx.task_id = tid
        return ctx

    def test_the_child_limit_survives_a_checkpoint_resume(self):
        def crash():
            raise s3.Crash("mid-run")

        tid = agents.task_create(self.conn, self.log, "boss", "Research public grants", "cj_gui", "cj_gui")
        model1 = LegacyTree([RUN_CHILD % "kid", crash], {"kid": ["kid done."]})
        with self.assertRaises(s3.Crash):
            agents.run(self.conn, self.log, self.ah, "boss", "Research public grants", self.core.models_engine,
                       "core", call=model1, tools=self.legacy_ctx(tid))
        model2 = LegacyTree([RUN_CHILD % "kid2", RUN_CHILD % "kid3", RUN_CHILD % "kid4", "All done."],
                            {"kid2": [], "kid3": [], "kid4": []})
        out = agents.run(self.conn, self.log, self.ah, "boss", "Research public grants", self.core.models_engine,
                         "core", call=model2, tools=self.legacy_ctx(tid))
        self.assertTrue(out["ok"], out)
        rows = [r[0] for r in self.conn.execute(
            "SELECT why FROM agent_tool_use WHERE agent = 'boss' AND tool = 'manage_agents' ORDER BY id")]
        self.assertEqual(rows.count("ok"), 3, rows)
        self.assertEqual(rows[-1], "too_many_children", "the fourth child overall is past the per-run limit")


class RecoveredChildFailRow(s3.SubAgents):
    """Ultrareview 10: a child tool refusal leaves a fail row in the root record; when the child then
    recovers and its run finishes ok (the parent's manage_agents check passes), that fail row must not
    stop the parent's run."""

    def test_a_recovered_childs_fail_row_does_not_stop_the_parent_run(self):
        grants.give(self.conn, self.log, "boss", "gmail", {"ops": ["search", "read", "archive"]}, "cj_gui")
        agents.edit(self.conn, self.log, self.ah, "kid", {"caps": {"ai_calls_per_day": 30}}, "cj_gui")
        bad = 'TOOL {"tool": "gmail", "args": {"op": "archive", "ids": ["never-read"]}}'
        model = s3.TreeModel(self.plan("kid", check="tool_ok"), {"kid": [bad, WEB % 1, "Found it."]})
        tid, task = self.run_boss(model)
        rows = task_record.steps(self.conn, tid)
        kid_states = [r["state"] for r in rows if r["agent"] == "kid"]
        self.assertNotIn("pass", kid_states)
        self.assertEqual(task["state"], "failed", task)
        self.assertEqual(rows[0]["state"], "fail")
        self.assertIn("fixed spam sweep", rows[0]["evidence"]["check"])



class PromptLog:
    def __init__(self, items):
        self.items, self.prompts = list(items), []

    def __call__(self, lane, prompt, **kw):
        self.prompts.append(prompt)
        return s3.R(self.items.pop(0))


class LegacyTranscriptBound(s3.F1Base):
    """Ultrareview 9 / full-codebase P2-F5: the legacy loop resent an unbounded transcript to the
    model on every step; the prompt is now bounded while the checkpoint keeps the full record."""

    def test_the_bounded_prompt_keeps_the_task_head_and_the_newest_results(self):
        t = "Task from CJ: summarize." + "".join(
            "\n\nYou asked: TOOL {\"tool\": \"write_output\", \"args\": {\"n\": %d}}\nResult: %s" % (n, "x%d" % n * 4000)
            for n in range(20))
        out = agents._bounded(t)
        self.assertLessEqual(len(out), agents.LIMITS["transcript"])
        self.assertTrue(out.startswith("Task from CJ: summarize."))
        self.assertIn("x19", out, "the newest tool result is kept")
        self.assertNotIn("x0x0", out, "the oldest tool result is trimmed")
        short = "Task from CJ: hi."
        self.assertEqual(agents._bounded(short), short)

    def test_the_legacy_loop_prompt_stays_bounded_across_steps(self):
        from unittest import mock
        grants.give(self.conn, self.log, "mail-reader", "write_output", {}, "cj_gui")
        script = ['TOOL {"tool": "write_output", "args": {"name": "n%d.md", "text": "%s"}}' % (n, "y" * 280)
                  for n in range(4)] + ["All notes written."]
        model = PromptLog(script)
        ctx = s3.agent_work._context(self.core, self.conn)
        with mock.patch.dict(agents.LIMITS, {"transcript": 800}):
            out = agents.run(self.conn, self.log, self.ah, "mail-reader", "Write four notes",
                             self.core.models_engine, "core", call=model, tools=ctx)
        self.assertTrue(out["ok"], out)
        self.assertEqual(len(model.prompts), 5)
        self.assertLessEqual(max(len(p) for p in model.prompts), 800)


import test_agent_management as tam  # noqa: E402
from test_sphere_grants import Script  # noqa: E402


class DelegationClamp(tam.Management):
    """Ultrareview 6 / full-codebase P2-F2: the queued-delegation cap clamp raised KeyError when the
    child had the optional caps.run_steps and the parent did not."""

    def test_a_child_only_run_steps_cap_does_not_crash_the_delegated_run(self):
        self.child()
        agents.edit(self.conn, self.log, self.ah, "writer", {"caps": {"run_steps": 10}}, "cj_gui")
        task = self.delegate()
        agents.task_state(self.conn, task, "running")
        ctx = grants.Context(conn=self.conn, log=self.log, actor="core", home=self.home, allowed_base=self.base,
                             resolver=self.vols, delegation_task=task, task_id=task)
        script = Script(["Finished draft."])
        result = agents.run(self.conn, self.log, self.ah, "writer", "Draft", self.engine(), "core",
                            call=script, tools=ctx)
        self.assertTrue(result["ok"], result)


import tempfile  # noqa: E402
import test_v1120_s4 as s4m  # noqa: E402
from jarvis_gui import collect  # noqa: E402


class AuditBatchAllSiblings(s4m.AuditBatchCount):
    """s4 LOW / full-codebase P9-F1: _batch_worst scanned only the first eight sorted siblings, so a
    bad verdict in a later same-day audit could be masked by a newer READY one."""

    def test_a_bad_verdict_in_the_ninth_sibling_is_not_masked(self):
        from test_gui_collect import NORMAL, git, write
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            a = root / "alpha"
            a.mkdir()
            git(a, "init", "-q")
            write(a / "RESUME.md", NORMAL)
            for n in range(1, 10):
                v = "VERDICT: NOT READY" if n == 9 else "**READY.** Fine."
                write(a / "60_AUDIT" / ("AUDIT_20261115_a%02d.md" % n), "# Audit\n\n## Verdict\n\n%s\n" % v)
            git(a, "add", "-A")
            git(a, "commit", "-q", "-m", "nine audits", when="2026-11-15T10:58:00-05:00")
            write(a / "60_AUDIT" / "AUDIT_20261115_a00.md", "# Audit\n\n## Verdict\n\n**READY.** Fine.\n")
            git(a, "add", "-A")
            git(a, "commit", "-q", "-m", "newest", when="2026-11-15T10:59:00-05:00")
            p = collect.collect_project(root, "alpha", self.TODAY)
        self.assertEqual(p["audit"]["name"], "AUDIT_20261115_a00.md")
        self.assertEqual(p["audit"]["batch_worst"], {"name": "AUDIT_20261115_a09.md", "verdict": "NOT READY"})


import datetime as _dt  # noqa: E402


class DelegatedDailyCap(tam.Management):
    """Builder self-review #3: reserve_ai's parent daily-cap reading must match D112 (per agent,
    by_child rows excluded); the grant rate caps still count children."""

    def test_by_child_rows_do_not_count_toward_the_parents_delegation_daily_cap(self):
        self.child()
        task = self.delegate()
        agents.task_state(self.conn, task, "running")
        agents.edit(self.conn, self.log, self.ah, "helper", {"caps": {"ai_calls_per_day": 2}}, "cj_gui")
        grants.give(self.conn, self.log, "helper", "use_ai", {}, "cj_gui", per_hour=50, per_day=50)
        now = _dt.datetime.now(_dt.timezone.utc)
        for _ in range(5):
            self.conn.execute("INSERT INTO agent_tool_use(ts,agent,tool,ok,why) VALUES (?,?,?,1,'by_child')",
                              (now.isoformat(timespec="seconds"), "helper", "use_ai"))
        d = tam.m.reserve_ai(self.conn, self.log, self.ah, task, "writer", now)  # must not raise
        self.assertEqual(d["child"], "writer")


class ClaimsRecordIds(s3.F1Base):
    def test_record_items_carry_the_affected_message_ids(self):
        tid = self.queue()
        task_record.create(self.conn, tid, "mail-reader", "Archive it",
                           [{"tool": "gmail", "op": "archive", "args": {"op": "archive", "ids": ["m1"]},
                             "expect": "", "check_kind": "tool_ok", "check_arg": None}])
        task_record.start_step(self.conn, tid, 1)
        task_record.finish_step(self.conn, tid, 1, True, {"ok": True, "why": "ok", "op": "archive"})
        own, _ = claims.record_items(self.conn, tid)
        self.assertEqual(own[0].get("ids"), ["m1"])
        text = claims.gate_agent(self.conn, "I archived message m9.", "mail-reader", tid)
        self.assertIn("Not done", text)
        text = claims.gate_agent(self.conn, "I archived message m1.", "mail-reader", tid)
        self.assertNotIn("Not done", text)


# ================================================================ fix round 7 (AUDIT_20261116_v1120_final MEDIUM)
# Every positive item-specific verb occurrence keeps its own local target, and EVERY named target
# needs its own evidence: one completed item must not mask an uncompleted one in the same sentence.
A2 = [{"tool": "gmail", "op": "archive", "ids": ["A2"]}]
COMBINED = "I archived message A2 and I archived message B2."


def _gate(text, own):
    return claims.gate(text, own=own, others=[], refused=[], pending=[])[1]


class ClaimsEveryTarget(unittest.TestCase):
    def test_the_audit_reproduction_flags_b2_and_not_a2(self):
        notes = _gate(COMBINED, A2)
        self.assertEqual(len(notes), 1, notes)
        self.assertIn("B2", notes[0])
        self.assertNotIn("A2", notes[0])

    def test_bare_evidence_with_no_ids_backs_neither_named_target(self):
        notes = " ".join(_gate(COMBINED, [{"tool": "gmail", "op": "archive"}]))
        self.assertIn("B2", notes)
        self.assertIn("A2", notes)

    def test_both_targets_backed_passes(self):
        self.assertEqual(_gate(COMBINED, [{"tool": "gmail", "op": "archive", "ids": ["A2", "B2"]}]), [])

    def test_mixed_verbs_each_check_their_own_target(self):
        notes = _gate("I archived message A2 and trashed message B2.", A2)
        self.assertEqual(len(notes), 1, notes)
        self.assertIn("deleted or trashed", notes[0])
        # archive backs "moved", but only for the message it archived
        notes = _gate("I archived message A2 and moved message B2.", A2)
        self.assertEqual(len(notes), 1, notes)
        self.assertIn("B2", notes[0])
        # a label of B2 backs the label claim; A2's archive must not be asked about B2
        self.assertEqual(_gate("I archived message A2 and labelled message B2.",
                               A2 + [{"tool": "gmail", "op": "label", "ids": ["B2"]}]), [])

    def test_three_targets_with_one_backed(self):
        for text in ("I archived message A2, archived message B2 and archived message C2.",
                     "I archived messages A2, B2 and C2."):
            with self.subTest(text=text):
                notes = " ".join(_gate(text, A2))
                self.assertIn("B2", notes)
                self.assertIn("C2", notes)
                self.assertNotIn("A2", notes)

    def test_a_denied_clause_does_not_lend_its_target_to_the_next_claim(self):
        # builder probe: the denied A2 was read as a target of the positive B2 claim
        own = [{"tool": "gmail", "op": "archive", "ids": ["B2"]}]
        self.assertEqual(_gate("I never archived message A2, but I archived message B2.", own), [])
        notes = _gate("I never archived message A2, but I archived message B2.", A2)
        self.assertEqual(len(notes), 1, notes)
        self.assertIn("B2", notes[0])

    def test_a_passive_claim_names_every_message_before_the_verb(self):
        # builder probe: "and message" was swallowed as a list token, hiding B2
        notes = " ".join(_gate("Message A2 and message B2 were archived.", A2))
        self.assertIn("B2", notes)
        self.assertNotIn("A2", notes)

    def test_a_target_before_a_later_item_verb_is_never_orphaned(self):
        # advisor probe on 89de29c: a target in a non-item verb's span (searched, ran, a denied
        # sent) was attached to no claim, a false pass a9ab6c3 did not have (s4 C reopened)
        own = [{"tool": "gmail", "op": "search"}] + A2
        for text in ("I searched the inbox and message B2 was archived.",
                     "I ran a search and message B2 was archived.",
                     "I never sent anything, but message B2 was archived.",
                     "I never archived message A2, but message B2 was archived."):
            with self.subTest(text=text):
                notes = " ".join(_gate(text, own))
                self.assertIn("B2", notes)

    def test_a_passive_subject_after_another_item_claim_is_checked_by_its_own_verb(self):
        own = [{"tool": "gmail", "op": "label", "ids": ["A2", "B2"]}] + A2
        notes = " ".join(_gate("I labelled message A2 and message B2 was archived.", own))
        self.assertIn("B2", notes)
        self.assertIn("archive", notes)

    def test_an_item_claim_naming_no_id_gets_the_sentences_unowned_ids(self):
        # advisor probe A on dabb9eb: the id sat in a LATER non-item span ("sent by", "searched")
        for text in ("I archived the message sent by your bank, message B2.",
                     "I archived the email you sent me, message B2.",
                     "I archived it and then searched for message B2."):
            with self.subTest(text=text):
                notes = " ".join(_gate(text, A2))
                self.assertIn("B2", notes)
        # an id owned by a denied item clause is not lent to a claim that names none
        self.assertEqual(_gate("I never archived message B2, but I archived the lunch message.", A2), [])

    def test_many_id_notes_do_not_crowd_out_another_familys_claim(self):
        # advisor probe B on dabb9eb: six archive notes filled MAX_NOTES before the send claim was read
        notes = _gate("I archived messages A1, B1, C1, D1, E1 and F1. I sent the summary to Bob.",
                      [{"tool": "gmail", "op": "archive", "ids": ["Z9"]}])
        self.assertTrue(any("sent" in n for n in notes), notes)
        self.assertTrue(any("archive" in n for n in notes), notes)

    def test_a_target_of_a_non_item_verb_after_the_claim_is_not_asked_about(self):
        own = [{"tool": "gmail", "op": "search"}] + A2
        self.assertEqual(_gate("I archived message A2 and searched for message B2.", own), [])

    def test_the_same_claim_in_two_sentences_is_checked_each_time(self):
        notes = " ".join(_gate("I archived message A2. I archived message B2.", A2))
        self.assertIn("B2", notes)
        self.assertNotIn("A2", notes)

    def test_gate_chat_with_this_answers_evidence(self):
        import sqlite3
        conn = sqlite3.connect(":memory:")
        conn.execute("CREATE TABLE task_record (task_id INTEGER, updated TEXT)")
        out = claims.gate_chat(conn, COMBINED, [{"tool": "gmail", "op": "archive", "ok": True, "ids": ["A2"]}])
        tail = out[len(COMBINED):]
        self.assertIn("B2", tail)
        self.assertNotIn("A2", tail)


class ClaimsEveryTargetRecord(s3.F1Base):
    def _archived_a2(self):
        tid = self.queue()
        task_record.create(self.conn, tid, "mail-reader", "Archive it",
                           [{"tool": "gmail", "op": "archive", "args": {"op": "archive", "ids": ["A2"]},
                             "expect": "", "check_kind": "tool_ok", "check_arg": None}])
        task_record.start_step(self.conn, tid, 1)
        task_record.finish_step(self.conn, tid, 1, True, {"ok": True, "why": "ok", "op": "archive"})
        return tid

    def test_agent_record_evidence_flags_b2_only(self):
        tid = self._archived_a2()
        text = claims.gate_agent(self.conn, COMBINED, "mail-reader", tid)
        tail = text[len(COMBINED):]
        self.assertIn("Not done", tail)
        self.assertIn("B2", tail)
        self.assertNotIn("A2", tail)

    def test_chat_record_evidence_flags_b2_only(self):
        self._archived_a2()
        text = claims.gate_chat(self.conn, COMBINED, [])
        tail = text[len(COMBINED):]
        self.assertIn("B2", tail)
        self.assertNotIn("A2", tail)


if __name__ == "__main__":
    unittest.main()
