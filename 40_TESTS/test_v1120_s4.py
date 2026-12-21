"""v1.1.20 session 4: the claims gate and the task state block (CONNECTION_PLAN slice 10).

Intent (session 4 prompt): Jarvis may not tell CJ it DID something unless the F1 task record (D108,
schema 43) shows that step completed, CHECKED IN CODE, never by the model. The state block shows CJ
where a task stands, from the same record. Chat replies and agent results both pass through the gate.
Nested child steps count only under their own records: a step done by a sub-agent backs the sub-agent's
own claims; the parent's answer gets a plain clarifying line naming who really did it.

Everything runs on fakes: the in-memory Gmail transport, scripted models, no network, no spawn.
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v1120_s3 as s3  # noqa: E402  (module import: its TestCases are not collected here)
from test_chat_gmail import ChatGmailCase  # noqa: E402
from jarvis_engine import agents, agent_work, claims, grants, task_record  # noqa: E402


class AnswerModel(s3.ContextLossModel):
    """The s3 record-driven model, but the final answer is scripted (so it can make false claims)."""

    def __init__(self, answer, **kw):
        super().__init__(**kw)
        self.answer = answer

    def __call__(self, lane, prompt, **kw):
        if "All tool steps are done" in prompt[-self.tail:]:
            self.calls += 1
            return s3.R(self.answer, provider=self.provider)
        return super().__call__(lane, prompt, **kw)


# ================================================================ the gate on agent results (the record rows)
class AgentClaims(s3.F1Base):
    def test_a_claim_with_no_matching_completed_step_is_annotated_in_plain_language(self):
        tid = self.queue()
        task = self.run_task(tid, AnswerModel("I read your mail, archived the bank message and sent a reply."))
        self.assertEqual(task["state"], "done", task)
        text = self.report(task)
        self.assertIn("Not done", text)
        self.assertIn("archived", text.lower())
        self.assertIn("sent", text.lower())
        self.assertNotIn("tool_ok", text.split("Not done")[1][:400], "plain language, no internal values")
        self.assertEqual([c for c in self.transport.calls if c[0] == "modify"], [], "nothing was really archived")

    def test_a_completed_step_lets_the_claim_through(self):
        tid = self.queue()
        task = self.run_task(tid, AnswerModel("I searched your inbox and read 3 messages: Avery, Bank, Casey."))
        self.assertEqual(task["state"], "done", task)
        self.assertNotIn("Not done", self.report(task), "the search step passed in the record: the claim stands")

    def test_a_send_claim_is_rewritten_to_waiting_for_cjs_click(self):
        # agents never send; even a passed propose_send is not a send. The plain text names CJ's click.
        tid = self.queue()
        task = self.run_task(tid, AnswerModel("Done - I sent the reply to Avery."))
        text = self.report(task)
        self.assertEqual(task["state"], "done", task)
        self.assertIn("Not done", text)
        self.assertIn("click", text, "the plain text says sending happens only after CJ's click")


# ================================================================ the state block: the true state of a run
class TrueState(s3.F1Base):
    def test_a_capped_or_429_run_reports_waiting_not_done(self):
        tid = self.queue()
        task = self.run_task(tid, s3.ContextLossModel(fail_at=3))
        self.assertEqual(task["state"], "queued", task)  # retry_wait: the run is waiting, not finished
        block = claims.state_block(self.conn)
        self.assertIn("mail-reader", block)
        self.assertIn("waiting", block)
        self.assertNotIn("done", block.split("waiting")[0][-40:])
        for raw in ("refused_cap", "waiting_provider", "retry_wait"):
            self.assertNotIn(raw, block, "no raw internal values reach CJ")

    def test_a_crashed_run_reports_its_true_state(self):
        tid = self.queue()
        with self.assertRaises(s3.Crash):
            self.run_task(tid, s3.ContextLossModel(crash_at=4))
        block = claims.state_block(self.conn)
        self.assertIn("mail-reader", block)
        self.assertTrue("running" in block or "did not finish" in block or "interrupted" in block, block)

    def test_an_uncertain_change_step_is_reported_plainly(self):
        tid = self.queue()
        task_record.create(self.conn, tid, "mail-reader", s3.STEP_A,
                           [{"tool": "gmail", "op": "archive", "args": {"op": "archive", "ids": ["m1"]}, "expect": "",
                             "check_kind": "tool_ok", "check_arg": None}])
        task_record.start_step(self.conn, tid, 1)
        self.run_task(tid, s3.ContextLossModel())
        block = claims.state_block(self.conn)
        self.assertIn("uncertain", block)
        self.assertNotIn("uncertain_tool_completion", block, "the code, not the code NAME, reaches CJ")

    def test_a_fallback_run_that_finished_reports_done_with_its_steps(self):
        tid = self.queue()
        self.run_task(tid, s3.ContextLossModel(fail_at=3))
        task = self.run_task(tid, s3.ContextLossModel(provider="ollama"))  # D106 fallback finishes the run
        self.assertEqual(task["state"], "done", task)
        block = claims.state_block(self.conn)
        self.assertIn("done", block)
        self.assertIn("4 of 4", block, "the step count comes from the record")


# ================================================================ nested children: their steps are their own
SEARCH_KID = ['TOOL {"tool": "gmail", "args": {"op": "search", "filters": {"in_folder":"inbox"}, "limit":3}}',
              "I searched the inbox."]


class NestedChildClaims(s3.SubAgents):
    def setUp(self):
        super().setUp()  # the parent may archive too, so the child's archive is inside the intersection
        from test_agent_gmail import stand_in_classify
        stand_in_classify(self)  # v1.1.22: these tests are about claims attribution, not the classify gate
        grants.give(self.conn, self.log, "boss", "gmail", {"ops": ["search", "read", "archive"]}, "cj_gui")
        # a linked child is created with the delegation policy's small AI-call cap (as in test_v1120_r5)
        agents.edit(self.conn, self.log, self.ah, "kid", {"caps": {"ai_calls_per_day": 30}}, "cj_gui")

    def boss_plan(self):
        return "PLAN " + json.dumps({"steps": [{"tool": "manage_agents",
                                                "args": {"action": "run", "child": "kid", "text": "Search the inbox"},
                                                "expect": "the child's result", "check": {"kind": "tool_ok"}}]})

    def test_a_childs_completed_step_backs_the_childs_own_claim(self):
        model = s3.TreeModel(self.boss_plan(), {"kid": list(SEARCH_KID)})
        tid, task = self.run_boss(model)
        self.assertEqual(task["state"], "done", task)
        kid_rows = [r for r in task_record.steps(self.conn, tid) if r["agent"] == "kid"]
        self.assertIn(("gmail", "search", "pass"), [(r["tool"], r["op"], r["state"]) for r in kid_rows])
        kid_report = sorted(Path(self.ah.folder("kid", "output")).iterdir())[-1].read_text(encoding="utf-8")
        self.assertNotIn("Not done", kid_report, "the search is the child's own completed step")

    def test_the_parent_claiming_the_childs_step_gets_a_plain_clarifying_line(self):
        class Lying(s3.TreeModel):
            def __call__(self, lane, prompt, **kw):
                if "All tool steps are done" in prompt:
                    return s3.R("I searched the inbox myself.")
                return super().__call__(lane, prompt, **kw)

        model = Lying(self.boss_plan(), {"kid": list(SEARCH_KID)})
        tid, task = self.run_boss(model)
        self.assertEqual(task["state"], "done", task)
        report = self.conn.execute("SELECT result FROM agent_task WHERE id = ?", (tid,)).fetchone()[0]
        text = Path(self.ah.folder("boss", "output"), report).read_text(encoding="utf-8")
        self.assertIn("sub-agent kid", text, "the clarifying line names who really did it")

    def test_a_parent_claim_nothing_in_the_tree_did_is_not_done(self):
        class Lying(s3.TreeModel):
            def __call__(self, lane, prompt, **kw):
                if "All tool steps are done" in prompt:
                    return s3.R("I searched the web and labelled two messages.")
                return super().__call__(lane, prompt, **kw)

        model = Lying(self.boss_plan(), {"kid": ['TOOL {"tool": "gmail", "args": {"op": "search", '
                                                 '"filters": {"in_folder": "inbox"}, "limit": 3}}', "Looked."]})
        tid, task = self.run_boss(model)
        self.assertEqual(task["state"], "done", task)
        report = self.conn.execute("SELECT result FROM agent_task WHERE id = ?", (tid,)).fetchone()[0]
        text = Path(self.ah.folder("boss", "output"), report).read_text(encoding="utf-8")
        self.assertIn("Not done", text)
        self.assertIn("label", text.lower().split("not done")[-1], "the unbacked label claim is named")


# ================================================================ the gate on chat replies
class ChatClaims(ChatGmailCase):
    def test_a_fake_chat_claim_is_annotated(self):
        self.connect_account()
        self.start_core(["I archived the message from your bank."])
        _, reply = self.ask("Clean up my inbox")
        self.assertEqual(reply["state"], "done")
        self.assertIn("Not done", reply["text"])
        self.assertFalse(any(c[0] == "modify" for c in self.transport.calls))

    def test_a_true_chat_claim_passes(self):
        self.connect_account()
        self.transport.add("m1", subject="Lunch plans?", labels=("INBOX", "UNREAD"))
        self.start_core(['TOOL {"tool": "gmail_search", "args": {"unread": true, "in_folder": "inbox"}}',
                         "I searched your inbox: one unread message about lunch plans."])
        _, reply = self.ask("What's unread?")
        self.assertEqual(reply["state"], "done")
        self.assertNotIn("Not done", reply["text"], "the search really ran in this answer")

    def test_a_refused_tool_claim_says_refused(self):
        self.connect_account()
        self.start_core(['TOOL {"tool": "web_search", "args": {"query": "anything"}}',
                         "I searched the web for you."])
        _, reply = self.ask("Look this up online")  # web tools are not ready in this fixture: refused/unknown
        self.assertEqual(reply["state"], "done")
        self.assertIn("Not done", reply["text"])

    def test_chat_facts_carry_the_task_state_block(self):
        ah = agents.Home(self.home, self.base, self.vols)
        with self.store.connect() as conn:
            from jarvis_engine import actionlog
            log = actionlog.ActionLog(conn, ())
            agents.create(conn, log, ah, {"name": "mail-reader", "purpose": "Reads mail"}, "cj_gui")
            tid = agents.task_create(conn, log, "mail-reader", "Read my mail", "cj_gui", "cj_gui")
            task_record.create(conn, tid, "mail-reader", "Read my mail",
                               [{"tool": "gmail", "op": "search", "args": {"op": "search"}, "expect": "",
                                 "check_kind": "tool_ok", "check_arg": None}])
            task_record.set_state(conn, tid, "waiting")
            agents.task_state(conn, tid, "queued", why="retry_wait:waiting_provider:refused_cap")
        self.start_core(["Nothing finished yet."])
        _, reply = self.ask("Did the mail agent finish?")
        system = self.fake.calls[0][1]["messages"][0]["content"]
        self.assertIn("mail-reader", system)
        self.assertIn("waiting", system)
        self.assertNotIn("retry_wait", system)

    def test_a_chat_claim_backed_by_a_task_record_step_passes(self):
        ah = agents.Home(self.home, self.base, self.vols)
        with self.store.connect() as conn:
            from jarvis_engine import actionlog
            log = actionlog.ActionLog(conn, ())
            agents.create(conn, log, ah, {"name": "mail-reader", "purpose": "Reads mail"}, "cj_gui")
            tid = agents.task_create(conn, log, "mail-reader", "Archive it", "cj_gui", "cj_gui")
            task_record.create(conn, tid, "mail-reader", "Archive it",
                               [{"tool": "gmail", "op": "archive", "args": {"op": "archive", "ids": ["m1"]},
                                 "expect": "", "check_kind": "tool_ok", "check_arg": None}])
            task_record.start_step(conn, tid, 1)
            task_record.finish_step(conn, tid, 1, True, {"ok": True, "why": "ok", "op": "archive"})
            task_record.set_state(conn, tid, "done")
            agents.task_state(conn, tid, "done", why="")
        self.start_core(["Yes - mail-reader archived that message earlier; its task record shows the step passed."])
        _, reply = self.ask("Did it archive my message?")
        self.assertEqual(reply["state"], "done")
        self.assertNotIn("Not done", reply["text"], "the record's completed step backs the claim")

    def test_an_old_task_record_does_not_back_a_fresh_chat_claim(self):
        # pre-check item 3: only recent records (the state block's horizon) count as chat evidence
        ah = agents.Home(self.home, self.base, self.vols)
        with self.store.connect() as conn:
            from jarvis_engine import actionlog
            log = actionlog.ActionLog(conn, ())
            agents.create(conn, log, ah, {"name": "mail-reader", "purpose": "Reads mail"}, "cj_gui")
            tid = agents.task_create(conn, log, "mail-reader", "Archive it", "cj_gui", "cj_gui")
            task_record.create(conn, tid, "mail-reader", "Archive it",
                               [{"tool": "gmail", "op": "archive", "args": {"op": "archive", "ids": ["m1"]},
                                 "expect": "", "check_kind": "tool_ok", "check_arg": None}])
            task_record.start_step(conn, tid, 1)
            task_record.finish_step(conn, tid, 1, True, {"ok": True, "why": "ok", "op": "archive"})
            task_record.set_state(conn, tid, "done")
            agents.task_state(conn, tid, "done", why="")
            conn.execute("UPDATE task_record SET updated = '2026-09-01T00:00:00+00:00' WHERE task_id = ?", (tid,))
        self.start_core(["I archived the message from your bank."])
        _, reply = self.ask("Clean up my inbox")
        self.assertEqual(reply["state"], "done")
        self.assertIn("Not done", reply["text"], "a months-old record is not evidence for a fresh claim")


# ================================================================ step 3: budget fields in the agent console
from jarvis_gui import runtime  # noqa: E402


class ConsoleBudgets(s3.F1Base):
    """The step budget (default 20, each sub-agent uses its own, D112) and the optional run-wide
    ceiling (1-200) are settable from the agent console. One clean_spec validates the console and
    the CLI alike; errors are plain language with no raw internal values."""

    def edit_caps(self, **caps):
        agents.edit(self.conn, self.log, self.ah, "mail-reader", {"caps": caps}, "cj_gui")

    def caps(self):
        return agents.get(self.conn, self.ah, "mail-reader")["caps"]

    def test_steps_and_ceiling_save_and_the_default_holds(self):
        self.assertEqual(self.caps()["steps"], 20)  # the default budget (D112)
        self.edit_caps(steps=7, run_steps=120)
        self.assertEqual((self.caps()["steps"], self.caps()["run_steps"]), (7, 120))

    def test_an_empty_ceiling_clears_it_back_to_automatic(self):
        self.edit_caps(run_steps=120)
        self.edit_caps(run_steps=None)  # the console sends null for an emptied field
        self.assertNotIn("run_steps", self.caps())

    def test_out_of_range_values_are_refused_with_the_cli_validation(self):
        for bad in ({"steps": 0}, {"steps": 51}, {"steps": 200}, {"run_steps": 0}, {"run_steps": 201},
                    {"run_steps": True}, {"steps": "7"}):
            with self.subTest(bad=str(bad)):
                with self.assertRaises(agents.AgentRefused) as ex:
                    self.edit_caps(**bad)
                self.assertEqual(ex.exception.code, "bad_caps")
        self.edit_caps(run_steps=200)  # never above 200; 200 itself is the last allowed value
        self.assertEqual(self.caps()["run_steps"], 200)

    def test_the_refusal_text_is_plain_and_names_the_rules(self):
        for text in (runtime.RuntimeView.AGENT_REFUSED["bad_caps"], agents.CLI_REFUSED["bad_caps"]):
            self.assertIn("steps", text.lower())
            self.assertIn("200", text)
            self.assertNotIn("bad_caps", text)
            self.assertNotIn("run_steps", text, "plain words, not the internal field name")

    def test_the_console_form_offers_both_fields_and_saves_them(self):
        from jarvis_gui import server
        js = (server.STATIC_DIR / "agent-console.js").read_text(encoding="utf-8")
        start = js.index("limits: function")
        body = js[start:js.index("activity: function", start)]
        self.assertIn("caps.steps", body)
        self.assertIn("run_steps", body)
        self.assertIn('max: "50"', body, "the step budget field carries the CLI bound")
        self.assertIn("automatic", body, "an empty ceiling reads as automatic, never a raw value")


# ================================================================ 4(b): the header's "N need fixing" count
import datetime as dt  # noqa: E402
import tempfile  # noqa: E402

from jarvis_gui import collect  # noqa: E402


class AuditBatchCount(unittest.TestCase):
    """The header counts projects whose newest audit says NEEDS CORRECTIONS or NOT READY (and
    unreadable projects). Live reproduction, 2026-11-15: three same-day audits for JARVIS-ENGINE;
    the READY one (fix round 4) was committed seconds last and masked the NOT READY (d106) and
    NEEDS CORRECTIONS (s3) ones, silently dropping the count. A same-day batch now counts by its
    worst verdict."""

    TODAY = dt.date(2026, 11, 15)

    def test_a_ready_audit_does_not_mask_a_same_day_bad_one(self):
        from test_gui_collect import A, project
        audit = dict(A(200, "READY", name="AUDIT_20261115_r4.md"),
                     batch_worst={"name": "AUDIT_20261115_d106.md", "verdict": "NOT READY"})
        alerts = collect.compute_alerts(project(audit=audit, resume={"updated": "2026-11-14"}), self.TODAY)
        self.assertEqual([a["level"] for a in alerts], ["red"])
        self.assertIn("AUDIT_20261115_d106.md", alerts[0]["text"])
        self.assertIn("NOT READY", alerts[0]["text"])
        self.assertEqual(collect.status_color(alerts), "red")

    def test_without_a_bad_sibling_a_ready_audit_stays_clean(self):
        from test_gui_collect import A, project
        audit = dict(A(200, "READY", name="AUDIT_20261115_r4.md"), batch_worst=None)
        self.assertEqual(collect.compute_alerts(project(audit=audit, resume={"updated": "2026-11-14"}), self.TODAY), [])

    def test_the_batch_is_the_newest_audits_date_stamp(self):
        names = ["AUDIT_20261115_r4.md", "AUDIT_20261115_d106.md", "AUDIT_20261114_r3.md", "NOTES.md"]
        self.assertEqual(collect.audit_batch("AUDIT_20261115_r4.md", names), ["AUDIT_20261115_d106.md"])
        self.assertEqual(collect.audit_batch("AUDIT_x.md", names), [])

    def test_collect_reads_same_day_sibling_verdicts_from_a_real_repo(self):
        from test_gui_collect import NORMAL, git, write
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            a = root / "alpha"
            a.mkdir()
            git(a, "init", "-q")
            write(a / "RESUME.md", NORMAL)
            write(a / "60_AUDIT" / "AUDIT_20261115_d106.md", "# Audit\n\n## Verdict\n\nVERDICT: NOT READY\n")
            git(a, "add", "-A")
            git(a, "commit", "-q", "-m", "audit d106", when="2026-11-15T10:58:00-05:00")
            write(a / "60_AUDIT" / "AUDIT_20261115_r4.md", "# Audit\n\n## Verdict\n\n**READY.** Fine.\n")
            git(a, "add", "-A")
            git(a, "commit", "-q", "-m", "audit r4", when="2026-11-15T10:59:00-05:00")
            p = collect.collect_project(root, "alpha", self.TODAY)
        self.assertEqual((p["audit"]["name"], p["audit"]["verdict"]), ("AUDIT_20261115_r4.md", "READY"))
        self.assertEqual(p["audit"]["batch_worst"], {"name": "AUDIT_20261115_d106.md", "verdict": "NOT READY"})
        alerts = collect.compute_alerts(p, self.TODAY)
        self.assertEqual(collect.status_color(alerts), "red", alerts)


# ================================================================ the gate itself (deterministic units)
class GateUnit(unittest.TestCase):
    def test_negated_sentences_are_not_claims(self):
        text = "I have not archived anything. Nothing was sent. I couldn't search."
        out, notes = claims.gate(text, own=[], others=[], refused=[], pending=[])
        self.assertEqual(notes, [])
        self.assertEqual(out, text)

    def test_future_and_offer_sentences_are_not_claims(self):
        text = "I can search your inbox if you like. I will archive it after you confirm."
        out, notes = claims.gate(text, own=[], others=[], refused=[], pending=[])
        self.assertEqual(notes, [])

    def test_each_family_is_annotated_once(self):
        text = "I searched. Then I searched again. I archived one and archived another."
        out, notes = claims.gate(text, own=[], others=[], refused=[], pending=[])
        self.assertEqual(len(notes), 2)

    # pre-check items 1 and 2: a shared sentence word must not mask a claim; risky verbs are covered
    def test_a_claim_is_not_masked_by_other_words_in_the_sentence(self):
        for text in ("No problem, I sent it.", "I archived them and will handle the summary.",
                     "I created it once you approve."):
            with self.subTest(text=text):
                _, notes = claims.gate(text, own=[], others=[], refused=[], pending=[])
                self.assertEqual(len(notes), 1, text)

    def test_negation_right_before_the_verb_still_skips(self):
        for text in ("I have not archived anything.", "Nothing was sent.", "I never searched the web."):
            with self.subTest(text=text):
                _, notes = claims.gate(text, own=[], others=[], refused=[], pending=[])
                self.assertEqual(notes, [], text)

    def test_risky_verbs_are_covered(self):
        text = "I deleted the spam, moved two messages, scheduled the agent, notified you and replied to Avery."
        _, notes = claims.gate(text, own=[], others=[], refused=[], pending=[])
        self.assertGreaterEqual(len(notes), 5)
        joined = " ".join(notes)
        for word in ("delete", "moved", "schedule", "notif", "repl"):
            self.assertIn(word, joined.lower(), word)

    def test_a_notify_step_backs_a_notified_claim(self):
        _, notes = claims.gate("I notified you about the alert.", own=[{"tool": "notify_cj", "op": None}],
                               others=[], refused=[], pending=[])
        self.assertEqual(notes, [])

    # pre-check item 4: a read-like op must not back a change claim
    def test_a_read_op_does_not_back_a_label_claim(self):
        _, notes = claims.gate("I labelled the message.", own=[{"tool": "gmail", "op": "read"}],
                               others=[], refused=[], pending=[])
        self.assertEqual(len(notes), 1)
        _, notes = claims.gate("I labelled the message.", own=[{"tool": "gmail", "op": "unlabel"}],
                               others=[], refused=[], pending=[])
        self.assertEqual(notes, [])


def load_tests(loader, tests, pattern):
    """Only this module's own tests (the s3 base classes carry tests of their own)."""
    suite = unittest.TestSuite()
    for cls in (AgentClaims, TrueState, NestedChildClaims, ChatClaims, ConsoleBudgets, AuditBatchCount, GateUnit):
        for name in loader.getTestCaseNames(cls):
            if name in cls.__dict__:
                suite.addTest(cls(name))
    return suite


if __name__ == "__main__":
    unittest.main()
