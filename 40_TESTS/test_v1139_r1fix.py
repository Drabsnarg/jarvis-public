"""v1.1.39 audit r1: (H1) a chat holding mail text can neither propose nor confirm a mail rule; (H2) a running pass obeys a
rule removal (or a newer switch-on time) before the next message and before the next change. Fakes only."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_d159_mail_triage as mt  # noqa: E402
import test_d159_rule_runner as rr  # noqa: E402
from jarvis_engine import chat, chat_web, db, mail_rules  # noqa: E402


class TaintedChat(mt.ChatPath):
    def test_proposal_refused_while_the_chat_holds_mail_text(self):
        chat_web.mark(self.conn, "mail")
        reply = self.say("/rule anything from @school.org goes to JARVIS/School")
        self.assertIsNone(reply["draft"])
        self.assertIn("No rule was made", reply["text"])
        self.assertFalse(self.conn.execute("SELECT 1 FROM engine_state WHERE key LIKE 'mailrules:proposal%'").fetchall())

    def test_confirm_refused_when_mail_text_arrived_after_the_card(self):
        reply = self.say("/rule anything from @school.org goes to JARVIS/School")
        chat_web.mark(self.conn, "mail")
        with self.assertRaises(chat.ChatRefused):
            chat.confirm(self.conn, self.log, None, reply["id"], "cj_gui")
        self.assertEqual(self.saved(), [])

    def test_removing_a_rule_still_works_because_it_only_narrows(self):
        self.make("from @a.org goes to JARVIS/A")
        chat_web.mark(self.conn, "mail")
        self.assertIn("Removed rule r1", self.say("/rule remove r1")["text"])
        self.assertEqual(self.saved(), [])


class RunningPass(rr.Base):
    """What a second connection (CJ at the dashboard) changes while a pass is running."""

    def other(self):
        conn = db.Store(self.home, self.base, self.vols).open()
        self.addCleanup(conn.close)
        return conn

    def after_write(self, act):
        real, done = self.t.modify, []

        def modify(*a, **k):
            out = real(*a, **k)
            if not done:
                done.append(1)
                act()
            return out
        self.t.modify = modify

    def test_a_rule_removed_during_the_pass_moves_no_later_message(self):
        self.rule("from @school.edu goes to JARVIS/School")
        for i in ("m1", "m2"):
            self.mail(i)
        other = self.other()
        self.after_write(lambda: mail_rules.remove(other, self.log, "r1", "cj_gui"))
        rep = self.go(["m1", "m2"])
        self.assertEqual([m["id"] for m in rep["moved"]], ["m1"])
        self.assertEqual(self.labels("m2"), {"INBOX", "UNREAD"})

    def test_a_rule_removed_between_two_changes_stops_the_second(self):
        self.rule("from @school.edu goes to JARVIS/School, archive it")
        self.mail("m1")
        other = self.other()
        self.after_write(lambda: mail_rules.remove(other, self.log, "r1", "cj_gui"))
        rep = self.go(["m1"])
        self.assertIn("INBOX", self.labels("m1"))
        self.assertTrue(rep["moved"][0]["partial"])

    def test_one_removed_rule_does_not_stop_the_others(self):
        self.rule("from @school.edu goes to JARVIS/School")
        self.rule("from @club.org goes to JARVIS/School")
        self.mail("m1")
        self.mail("m2", sender="Club <a@club.org>")
        other = self.other()
        self.after_write(lambda: mail_rules.remove(other, self.log, "r1", "cj_gui"))
        rep = self.go(["m1", "m2"])
        self.assertEqual([m["id"] for m in rep["moved"]], ["m1", "m2"])

    def test_switched_off_and_on_again_uses_the_new_start_time(self):
        self.rule("from @school.edu goes to JARVIS/School")
        for i in ("m1", "m2"):
            self.mail(i)
        other = self.other()

        def flip():
            self.r.save_settings(other, self.log, {"enabled": False, "per_run": 10}, "cj_gui", now=rr.NOW)
            self.r.save_settings(other, self.log, {"enabled": True, "per_run": 10}, "cj_gui", now=rr.NOW)
        self.after_write(flip)
        rep = self.go(["m1", "m2"])  # both arrived before the new switch-on time
        self.assertEqual([m["id"] for m in rep["moved"]], ["m1"])
        self.assertEqual(self.labels("m2"), {"INBOX", "UNREAD"})


for _name in [n for n in dir(mt.ChatPath) if n.startswith("test_")]:
    setattr(TaintedChat, _name, None)  # only this file's own cases

if __name__ == "__main__":
    unittest.main()
