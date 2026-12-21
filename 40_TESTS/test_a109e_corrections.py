"""A109D-01: force Clear/reuse immediately before the retry's real write lock.
Only disposable databases and fake models; no provider or send calls.
"""
import json
from unittest import mock

import test_a109d_corrections as a109d
from jarvis_engine import actionlog, agents, chat


class RetryIdentity(a109d.Chat):
    def card(self, conn, log, text, answer):
        question = chat.send(conn, log, text, "cj_gui", origin=None)
        conn.execute("UPDATE chat_message SET state = 'done' WHERE id = ?", (question,))
        card = conn.execute(
            "INSERT INTO chat_message(ts,role,text,state,reply_to,draft,draft_state) "
            "VALUES('fixed','jarvis',?,'done',?,?,'waiting')",
            (answer, question, json.dumps(chat.NO_THINK_OFFER))).lastrowid
        return question, card

    def race(self, identical, prior_clear=False):
        c = self.c.conn
        if prior_clear:
            chat.clear(c, self.log, "cj_gui")
        old = self.card(c, self.log, "OLD QUESTION", "old cutoff")
        old_rows = chat.history(c)
        captured = {}
        owner = self

        class Proxy:
            def execute(self, sql, *args):
                if sql == "BEGIN IMMEDIATE" and not captured:
                    captured["ran"] = True
                    with owner.store.connect() as other:
                        log = actionlog.ActionLog(other, ())
                        chat.clear(other, log, "cj_gui")
                        new = owner.card(other, log,
                                         "OLD QUESTION" if identical else "NEW QUESTION",
                                         "old cutoff" if identical else "new cutoff")
                        owner.assertEqual(old, new, "both ids were reused")
                        captured["rows"] = chat.history(other)
                        if identical:
                            owner.assertEqual(captured["rows"], old_rows, "every visible row field is identical")
                        captured["log"] = list(other.execute("SELECT * FROM action_log"))
                        captured["state"] = list(other.execute("SELECT * FROM engine_state ORDER BY key"))
                return c.execute(sql, *args)

        ah = agents.Home(self.home, self.base, self.vols)
        with mock.patch.object(chat, "_now", return_value=chat.history(c)[0]["ts"]):
            with self.assertRaisesRegex(chat.ChatRefused, "no_draft"):
                chat.confirm(Proxy(), self.log, ah, old[1], "cj_gui")
        self.assertTrue(captured["ran"])
        self.assertEqual(chat.history(c), captured["rows"], "replacement card stays waiting; no question queued")
        self.assertEqual(list(c.execute("SELECT * FROM engine_state ORDER BY key")), captured["state"],
                         "no mark or other state created")
        self.assertEqual(list(c.execute("SELECT * FROM action_log")), captured["log"], "no retry logged")
        self.assertEqual(self.marks(), [])
        # The replacement remains usable exactly once after the stale attempt was refused.
        new = chat.confirm(c, self.log, ah, old[1], "cj_gui")
        self.assertEqual(chat.history(c)[-1]["text"], captured["rows"][0]["text"])
        self.assertEqual(self.marks(), [chat._no_think_key(chat._current_qid(c, new))])
        with self.assertRaises(chat.ChatRefused):
            chat.confirm(c, self.log, ah, old[1], "cj_gui")
        self.assertEqual(c.execute("SELECT count(*) FROM action_log WHERE code = 'chat_answer_without_thinking'")
                         .fetchone()[0], 1)

    def test_audit_interleaving_preserves_different_replacement(self):
        self.race(identical=False)

    def test_identical_replacement_text_and_time_still_has_different_identity(self):
        self.race(identical=True)

    def test_identical_replacement_after_an_existing_generation(self):
        self.race(identical=True, prior_clear=True)
