"""v1.1.39 audit r2. (H1) the last check before a Gmail change: a rule, switch or pause CJ withdraws after the journal write, or
a message he rescues mid-pass, gets no change. (H2) a chat holding mail or web text drafts no task or agent. (H3) a task made from
a chat that holds memory facts runs private from its first model call, and its result is never quoted into chat."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_d156_delegate_report as dr  # noqa: E402
import test_d159_rule_runner as rr  # noqa: E402
from jarvis_engine import agents, chat, chat_report, chat_web, control, db, gmail_triage, mail_rules, memory_facts  # noqa: E402

AGENT = 'Sure.\nDRAFT_AGENT {"name": "helper", "purpose": "p", "instructions": "do it"}'
TASK = 'Sure.\nDRAFT_TASK {"agent": "planner", "text": "Plan Friday"}'


class LastCheck(rr.Base):
    def other(self):
        conn = db.Store(self.home, self.base, self.vols).open()
        self.addCleanup(conn.close)
        return conn

    def after_uncertain(self, act):
        """act() once, right after the journal says "uncertain" and before Gmail is called."""
        real, done = gmail_triage.Triage._save, []

        def save(tri, kind, key, payload):
            real(tri, kind, key, payload)
            if not done and kind == "operation" and any(r["status"] == "uncertain" for r in payload["results"]):
                done.append(1)
                act()
        p = mock.patch.object(gmail_triage.Triage, "_save", save)
        p.start()
        self.addCleanup(p.stop)

    def refused(self, act):
        self.rule("from @school.edu skip the inbox")
        self.mail("m1")
        self.after_uncertain(act)
        rep = self.go(["m1"])
        self.assertEqual((rep["moved"], self.writes()), ([], []))
        self.assertIn("INBOX", self.labels("m1"))
        return rep

    def test_rule_removed_after_the_journal_write(self):
        other = self.other()
        rep = self.refused(lambda: mail_rules.remove(other, self.log, "r1", "cj_gui"))
        self.assertEqual((rep["skipped"], rep["uncertain"]), ({"rule_withdrawn": 1}, []))
        rows = [r for o in self.journal().operations.values() for r in o["results"]]
        self.assertEqual([r["status"] for r in rows], ["not_started"])

    def test_switch_off_after_the_journal_write(self):
        other = self.other()
        rep = self.refused(lambda: self.r.save_settings(other, self.log, {"enabled": False, "per_run": 10}, "cj_gui"))
        self.assertEqual(rep["state"], "off")

    def test_pause_after_the_journal_write(self):
        with mock.patch.object(control, "engine_state", side_effect=lambda c, real=control.engine_state: self.state or real(c)):
            self.state = None
            rep = self.refused(lambda: setattr(self, "state", "paused"))
        self.assertEqual(rep["state"], "paused")

    def test_an_error_in_the_last_check_means_no_change(self):
        def boom():
            p = mock.patch.object(self.r, "_still_ok", side_effect=RuntimeError("x"))
            p.start()
            self.addCleanup(p.stop)
        self.rule("from @school.edu skip the inbox")
        self.mail("m1")
        self.after_uncertain(boom)
        try:
            self.go(["m1"])
        except RuntimeError:
            pass
        self.assertEqual(self.writes(), [])

    def test_a_message_rescued_between_two_changes_is_left_alone(self):
        self.rule("from @school.edu goes to JARVIS/School, archive it")
        self.mail("m1")
        real, done = self.t.modify, []

        def modify(*a, **k):
            out = real(*a, **k)
            if not done:
                done.append(1)
                self.pending = True
            return out
        self.t.modify, self.pending = modify, False
        save = gmail_triage.Triage._save

        def rescued(tri, kind, key, payload):  # CJ's undo (another Triage on the same journal) once "labeled" is journaled
            save(tri, kind, key, payload)
            if self.pending and any(r["status"] == "labeled" for r in payload.get("results", [])):
                self.pending = False
                mine = self.journal()
                op = next(iter(mine.operations.values()))
                mine.untrash_operation(op["account"], op["operation_id"], op["proposal_digest"])
        with mock.patch.object(gmail_triage.Triage, "_save", rescued):
            rep = self.go(["m1"])
        self.assertEqual(self.labels("m1"), {"INBOX", "UNREAD"})
        self.assertEqual((rep["moved"], rep["skipped"]), ([], {"undone_by_you": 1}))

    def test_confirm_time_keeps_its_fraction(self):
        rule = self.rule("from @school.edu skip the inbox", at=rr.CONFIRMED + 0.9)
        self.assertEqual(mail_rules.confirmed_at(self.conn, rule["id"]), rr.CONFIRMED + 0.9)


class Drafts(dr.Base):
    def draft(self, text):
        self.fake.text = text
        return self.ask("please do it")[1]

    def tasks(self):
        return self.conn.execute("SELECT COUNT(*) FROM agent_task").fetchone()[0]

    def test_no_draft_from_a_chat_holding_mail_or_web_text(self):
        for kind in ("mail", "web"):
            for text in (TASK, AGENT):
                with self.subTest(kind=kind, text=text[:18]):
                    self.conn.execute("DELETE FROM engine_state WHERE key=?", (chat_web.TAINT_KEY,))
                    chat_web.mark(self.conn, kind)
                    card = self.draft(text)
                    self.assertIsNone(card["draft"])
                    self.assertIn("clear the chat", card["text"].lower())

    def test_the_click_is_refused_when_the_text_arrived_after_the_card(self):
        for kind in ("mail", "web"):
            for text in (TASK, AGENT):
                with self.subTest(kind=kind, text=text[:18]):
                    self.conn.execute("DELETE FROM engine_state WHERE key=?", (chat_web.TAINT_KEY,))
                    card = self.draft(text)
                    chat_web.mark(self.conn, kind)
                    with self.assertRaises(chat.ChatRefused):
                        chat.confirm(self.conn, self.log, self.ah, card["id"], "cj_gui")
                    self.assertEqual(self.tasks(), 0)
                    self.assertNotIn("helper", agents.names(self.conn))

    def test_a_memory_chat_cannot_save_an_agent(self):
        chat_web.mark(self.conn, "memory")
        self.assertIsNone(self.draft(AGENT)["draft"])

    def test_a_memory_chats_task_is_private_for_every_run(self):
        chat_web.mark(self.conn, "memory")
        card = self.draft(TASK)
        tid = chat.confirm(self.conn, self.log, self.ah, card["id"], "cj_gui")
        self.assertTrue(memory_facts.used_in_task(self.conn, tid))

    def test_a_memory_mark_that_comes_after_the_card_still_counts(self):
        card = self.draft(TASK)
        chat_web.mark(self.conn, "memory")
        tid = chat.confirm(self.conn, self.log, self.ah, card["id"], "cj_gui")
        self.assertTrue(memory_facts.used_in_task(self.conn, tid))

    def test_its_first_model_call_carries_private_memory(self):
        chat_web.mark(self.conn, "memory")
        card = self.draft(TASK)
        seen = []
        from jarvis_engine import wrapper
        real = wrapper.call

        def spy(*a, **k):
            seen.append(k.get("private_memory"))
            return real(*a, **k)
        with mock.patch.object(wrapper, "call", spy):
            tid = chat.confirm(self.conn, self.log, self.ah, card["id"], "cj_gui")
            self.run_one(tid, seen)
        self.assertTrue(seen and all(v is True for v in seen), seen)

    def run_one(self, tid, seen):
        """The run's own private_call wrapper on a fake model call: what agents.run binds before its first call."""
        ctx = type("Ctx", (), {"task_id": tid, "tagged": [], "parent": None, "memory_facts": False, "call": None})()
        calls = []

        def fake(*a, **k):
            calls.append(k)
        ctx.call = fake
        if memory_facts.used_in_task(self.conn, tid):  # agents.run's own condition
            memory_facts.mark_run(ctx)
        memory_facts.private_call(ctx, ctx.call)("chat", [])
        seen.extend(k.get("private_memory") for k in calls)
        self.assertIn("sensitive", ctx.tagged)

    def test_its_result_is_not_quoted_into_chat(self):
        chat_web.mark(self.conn, "memory")
        card = self.draft(TASK)
        tid = chat.confirm(self.conn, self.log, self.ah, card["id"], "cj_gui")
        self.record(tid)
        from jarvis_engine import task_record
        self.assertFalse(chat_report._clean(self.conn, tid, task_record.record(self.conn, tid)))

    def test_a_clean_chat_still_delegates_and_is_not_private(self):
        card = self.draft(TASK)
        tid = chat.confirm(self.conn, self.log, self.ah, card["id"], "cj_gui")
        self.assertFalse(memory_facts.used_in_task(self.conn, tid))

    def test_cjs_own_typed_research_card_is_not_affected_by_the_taint(self):
        chat_web.mark(self.conn, "mail")
        agents.create(self.conn, self.log, self.ah, {"name": "research-helper"}, "cj_gui")
        chat.send(self.conn, self.log, "/research public grants", "cj_gui", origin=None)
        card = chat.history(self.conn)[-1]
        self.assertIn("research", card["draft"])
        with mock.patch("jarvis_engine.cited_research.start", return_value=agents.task_create(
                self.conn, self.log, "planner", "x", "cj_gui", "cj_gui")):
            chat.confirm(self.conn, self.log, self.ah, card["id"], "cj_gui")

    def test_the_memory_mark_on_a_link_never_changes(self):
        chat_web.mark(self.conn, "memory")
        card = self.draft(TASK)
        tid = chat.confirm(self.conn, self.log, self.ah, card["id"], "cj_gui")
        with self.assertRaises(Exception):
            self.conn.execute("UPDATE chat_task SET memory = 0 WHERE task_id = ?", (tid,))


if __name__ == "__main__":
    unittest.main()
