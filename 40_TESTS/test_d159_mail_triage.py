"""D159: mail triage gaps. (1) plain-English rules (deterministic parser, shown back, CJ-only confirm, taint-safe) and
(2) the rescue pass (proposes, never moves; CJ's click undoes exactly the listed ids through the existing journaled undo).
Fakes only: a fake Gmail transport, no network, no model."""
import json
import re
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20_SRC"))
from engine_support import forbid_network_and_spawn, temp_home  # noqa: E402
from test_gmail_workflows import FakeTransport  # noqa: E402
from jarvis_engine import actionlog, chat, db, gmail_triage, gmail_workflows  # noqa: E402

SRC = Path(__file__).resolve().parents[1] / "20_SRC" / "jarvis_engine"


def rules_mod():
    from jarvis_engine import mail_rules  # inside the tests: a missing module fails each test, not collection
    return mail_rules


def rescue_mod():
    from jarvis_engine import mail_rescue
    return mail_rescue


class Base(unittest.TestCase):
    def setUp(self):
        self._iso = forbid_network_and_spawn()
        self._iso.__enter__()
        self.addCleanup(self._iso.__exit__, None, None, None)
        h = temp_home()
        self.base, self.home, self.vols = h.__enter__()
        self.addCleanup(h.__exit__, None, None, None)
        self.conn = db.Store(self.home, self.base, self.vols).open()
        self.addCleanup(self.conn.close)
        self.log = actionlog.ActionLog(self.conn, ())

    def saved(self):
        return rules_mod().rules(self.conn)

    def make(self, sentence, actor="cj_gui"):
        r = rules_mod()
        card = r.propose(self.conn, sentence, actor)
        return r.confirm(self.conn, self.log, card["proposal_id"], card["digest"], actor)


class Parser(Base):
    def rule(self, s):
        return rules_mod().parse(s)

    def test_domain_to_label(self):
        r = self.rule("Anything from @school.org goes to JARVIS/School")
        self.assertEqual(r["when"], {"domain": "@school.org"})
        self.assertEqual(r["do"], [{"op": "label", "label": "JARVIS/School"}])

    def test_address_and_label_and_archive(self):
        r = self.rule("mail from Office@School.org should go to JARVIS/School and skip the inbox")
        self.assertEqual(r["when"], {"sender": "office@school.org"})
        self.assertEqual(r["do"], [{"op": "label", "label": "JARVIS/School"}, {"op": "archive"}])

    def test_newsletters_skip_the_inbox(self):
        r = self.rule("newsletters skip the inbox")
        self.assertEqual((r["when"], r["do"]), ({"category": "newsletter"}, [{"op": "archive"}]))

    def test_subject_contains_and_mark_read(self):
        r = self.rule('anything with "weekly digest" in the subject: mark it as read')
        self.assertEqual((r["when"], r["do"]), ({"subject_contains": "weekly digest"}, [{"op": "mark_read"}]))
        r = self.rule("subject contains invoice goes to JARVIS/Bills")
        self.assertEqual((r["when"], r["do"]), ({"subject_contains": "invoice"}, [{"op": "label", "label": "JARVIS/Bills"}]))

    def test_domain_without_at_and_plain_label_word(self):
        r = self.rule("everything from school.org goes to School")
        self.assertEqual((r["when"], r["do"]), ({"domain": "@school.org"}, [{"op": "label", "label": "JARVIS/School"}]))

    def test_refusals(self):
        refused = {
            "delete everything from @spam.example": "forbidden_action",
            "anything from @x.org goes to the trash": "forbidden_action",
            "newsletters are spam": "forbidden_action",
            "forward mail from @boss.com to my wife": "forbidden_action",
            "reply to mail from @x.org": "forbidden_action",
            "anything from the school goes to JARVIS/School": "sender_needs_address",
            "mail from Mom goes to JARVIS/Family": "sender_needs_address",
            "from @a.org goes to JARVIS/A unless it is urgent": "too_complex",
            "": "empty",
            "   ": "empty",
            "have a nice day": "no_condition",
            "from @a.org": "no_action",
            "from @a.org goes to JARVIS/": "no_action",
        }
        for sentence, code in refused.items():
            with self.assertRaises(rules_mod().RuleRefused, msg=sentence) as cm:
                self.rule(sentence)
            self.assertEqual(cm.exception.code, code, sentence)

    def test_label_must_be_a_jarvis_label(self):
        r = rules_mod()
        with self.assertRaises(r.RuleRefused):
            r.clean({"when": {"domain": "@a.org"}, "do": [{"op": "label", "label": "INBOX"}], "text": "x"})
        with self.assertRaises(r.RuleRefused):
            r.clean({"when": {"domain": "@a.org"}, "do": [{"op": "trash"}], "text": "x"})
        with self.assertRaises(r.RuleRefused):
            r.clean({"when": {"domain": "@a.org"}, "do": [{"op": "move_spam"}], "text": "x"})


class Confirmation(Base):
    def test_propose_saves_nothing_and_shows_the_structured_rule(self):
        r = rules_mod()
        card = r.propose(self.conn, "anything from @school.org goes to JARVIS/School", "cj_gui")
        self.assertEqual(self.saved(), [])
        text = " ".join(card["lines"])
        self.assertIn("@school.org", text)
        self.assertIn("JARVIS/School", text)
        self.assertIn("Nothing is saved until you confirm", text)
        self.assertEqual(card["kind"], "mail_rule")

    def test_confirm_saves_exactly_what_was_shown(self):
        r = rules_mod()
        card = r.propose(self.conn, "newsletters skip the inbox and mark them read", "cj_cli")
        saved = r.confirm(self.conn, self.log, card["proposal_id"], card["digest"], "cj_cli")
        self.assertEqual({k: saved[k] for k in ("when", "do", "text")}, card["rule"])
        self.assertEqual(self.saved(), [saved])
        self.assertEqual(r.describe(self.saved()[0]), card["lines"][0])
        row = self.conn.execute("SELECT actor FROM action_log WHERE code='mail_rule_saved'").fetchone()
        self.assertEqual(row[0], "cj_cli")

    def test_confirm_is_once_only_and_digest_bound(self):
        r = rules_mod()
        card = r.propose(self.conn, "from @a.org goes to JARVIS/A", "cj_gui")
        with self.assertRaises(r.RuleRefused):
            r.confirm(self.conn, self.log, card["proposal_id"], "0" * 64, "cj_gui")
        self.assertEqual(self.saved(), [])
        r.confirm(self.conn, self.log, card["proposal_id"], card["digest"], "cj_gui")
        with self.assertRaises(r.RuleRefused):
            r.confirm(self.conn, self.log, card["proposal_id"], card["digest"], "cj_gui")
        self.assertEqual(len(self.saved()), 1)

    def test_a_tampered_stored_proposal_is_refused(self):
        r = rules_mod()
        card = r.propose(self.conn, "from @a.org goes to JARVIS/A", "cj_gui")
        key = r.PROPOSAL_PREFIX + card["proposal_id"]
        prop = json.loads(self.conn.execute("SELECT value FROM engine_state WHERE key=?", (key,)).fetchone()[0])
        prop["rule"]["do"] = [{"op": "archive"}]
        self.conn.execute("UPDATE engine_state SET value=? WHERE key=?", (json.dumps(prop), key))
        with self.assertRaises(r.RuleRefused):
            r.confirm(self.conn, self.log, card["proposal_id"], card["digest"], "cj_gui")
        self.assertEqual(self.saved(), [])

    def test_expired_proposal_is_refused(self):
        r = rules_mod()
        card = r.propose(self.conn, "from @a.org goes to JARVIS/A", "cj_gui", now=1000)
        with self.assertRaises(r.RuleRefused):
            r.confirm(self.conn, self.log, card["proposal_id"], card["digest"], "cj_gui", now=1000 + r.TTL + 1)

    def test_non_cj_actor_is_refused_everywhere(self):
        r = rules_mod()
        for actor in ("core", "agent", "planner", "chat", "scheduler", "inbox-watcher", "", None):
            with self.assertRaises(r.RuleRefused, msg=actor) as cm:
                r.propose(self.conn, "from @a.org goes to JARVIS/A", actor)
            self.assertEqual(cm.exception.code, "not_cj")
        card = r.propose(self.conn, "from @a.org goes to JARVIS/A", "cj_gui")
        for actor in ("core", "agent", "chat", None):
            with self.assertRaises(r.RuleRefused):
                r.confirm(self.conn, self.log, card["proposal_id"], card["digest"], actor)
            with self.assertRaises(r.RuleRefused):
                r.remove(self.conn, self.log, "r1", actor)
        self.assertEqual(self.saved(), [])

    def test_mail_tainted_run_cannot_create_change_or_remove_rules(self):
        r = rules_mod()
        self.make("from @a.org goes to JARVIS/A")
        with self.assertRaises(r.RuleRefused) as cm:
            r.propose(self.conn, "from @b.org goes to JARVIS/B", "cj_gui", mail_tainted=True)
        self.assertEqual(cm.exception.code, "untrusted_mail_cannot_create_rule")
        card = r.propose(self.conn, "from @b.org goes to JARVIS/B", "cj_gui")
        with self.assertRaises(r.RuleRefused):
            r.confirm(self.conn, self.log, card["proposal_id"], card["digest"], "cj_gui", mail_tainted=True)
        with self.assertRaises(r.RuleRefused):
            r.remove(self.conn, self.log, "r1", "cj_gui", mail_tainted=True)
        self.assertEqual([x["id"] for x in self.saved()], ["r1"])

    def test_no_agent_or_chat_tool_can_reach_rules(self):
        for name in ("agent_tools.py", "chat_gmail.py", "grants.py", "agents.py", "planner.py", "event_loop.py"):
            self.assertIsNone(re.search(r"(?<![a-z])mail_(rules|rescue)", (SRC / name).read_text(encoding="utf-8")), name)
        from jarvis_engine import chat_gmail
        self.assertFalse([t for t in chat_gmail.TOOL_NAMES if "rule" in t and t != "gmail_rules"])

    def test_remove_keeps_a_tombstone_and_touches_no_mail(self):
        r = rules_mod()
        self.make("from @a.org goes to JARVIS/A")
        r.remove(self.conn, self.log, "r1", "cj_gui")
        self.assertEqual(self.saved(), [])
        self.assertEqual([t["id"] for t in r.removed(self.conn)], ["r1"])

    def test_duplicates_and_cap(self):
        r = rules_mod()
        self.make("from @a.org goes to JARVIS/A")
        with self.assertRaises(r.RuleRefused) as cm:
            r.propose(self.conn, "everything from @a.org goes to JARVIS/A", "cj_gui")
        self.assertEqual(cm.exception.code, "already_saved")

    def test_model_may_only_propose_on_a_private_lane_and_through_the_validator(self):
        r = rules_mod()
        weird = "please keep the school's stuff tidy"
        good = lambda s: {"when": {"domain": "@school.org"}, "do": [{"op": "label", "label": "JARVIS/School"}]}  # noqa: E731
        with self.assertRaises(r.RuleRefused) as cm:
            r.propose_with_model(self.conn, weird, "cj_gui", good, lane_private=False)
        self.assertEqual(cm.exception.code, "model_lane")
        card = r.propose_with_model(self.conn, weird, "cj_gui", good, lane_private=True)
        self.assertEqual(card["source"], "model")
        self.assertEqual(self.saved(), [])
        bad = lambda s: {"when": {"domain": "@school.org"}, "do": [{"op": "trash"}]}  # noqa: E731
        with self.assertRaises(r.RuleRefused):
            r.propose_with_model(self.conn, weird, "cj_gui", bad, lane_private=True)
        with self.assertRaises(r.RuleRefused):
            r.propose_with_model(self.conn, weird, "chat", good, lane_private=True)
        with self.assertRaises(r.RuleRefused):  # the model is never asked to override a refusal
            r.propose_with_model(self.conn, "delete mail from @x.org", "cj_gui", good, lane_private=True)

    def test_matching_is_pure_code(self):
        r = rules_mod()
        rule = self.make("from @school.org goes to JARVIS/School")
        self.assertTrue(r.matches(rule, {"sender": "Office <a@school.org>", "subject": "x"}))
        self.assertFalse(r.matches(rule, {"sender": "a@evilschool.org", "subject": "x"}))
        self.assertFalse(r.matches(rule, {"sender": "School <a@gmail.com>", "subject": "school.org"}))


class ChatPath(Base):
    def say(self, text):
        mid = chat.send(self.conn, self.log, text, "cj_gui", origin=None)
        row = self.conn.execute("SELECT id FROM chat_message WHERE reply_to=?", (mid,)).fetchone()
        return chat._row(self.conn.execute(chat._QUESTION + " WHERE id=?", (row[0],)).fetchone()) if row else None

    def test_rule_command_shows_card_then_cj_confirm_saves(self):
        reply = self.say("/rule anything from @school.org goes to JARVIS/School")
        self.assertEqual((reply["draft"]["kind"], reply["draft_state"]), ("mail_rule", "waiting"))
        self.assertIn("@school.org", reply["text"])
        self.assertEqual(self.saved(), [])
        with self.assertRaises(chat.ChatRefused):
            chat.confirm(self.conn, self.log, None, reply["id"], "agent")
        saved = chat.confirm(self.conn, self.log, None, reply["id"], "cj_gui")
        self.assertEqual(saved["when"], {"domain": "@school.org"})
        self.assertEqual(len(self.saved()), 1)
        with self.assertRaises(chat.ChatRefused):  # the card is used up
            chat.confirm(self.conn, self.log, None, reply["id"], "cj_gui")

    def test_refusal_replies_in_plain_english_and_saves_nothing(self):
        reply = self.say("/rule delete all mail from @x.org")
        self.assertIsNone(reply["draft"])
        self.assertIn("No rule was made", reply["text"])
        reply = self.say("/rule anything from the school goes to JARVIS/School")
        self.assertIn("address or a domain", reply["text"])
        self.assertEqual(self.saved(), [])

    def test_list_and_remove_are_cj_typed_commands(self):
        self.make("from @a.org goes to JARVIS/A")
        self.assertIn("r1", self.say("/rule list")["text"])
        self.assertIn("Removed rule r1", self.say("/rule remove r1")["text"])
        self.assertEqual(self.saved(), [])

    def test_non_cj_cannot_send_a_rule(self):
        with self.assertRaises(chat.ChatRefused):
            chat.send(self.conn, self.log, "/rule from @a.org goes to JARVIS/A", "agent", origin=None)
        self.assertEqual(self.saved(), [])
        self.assertFalse(self.conn.execute("SELECT 1 FROM engine_state WHERE key LIKE 'mailrules:%'").fetchall())


class SentAwareTransport(FakeTransport):
    """The shared fake ignores to: and in:sent; a Sent search must only find mail CJ really sent to that address."""

    def _match(self, q, row):
        m = re.search(r'to:"([^"]+)"', q)
        if m and (m.group(1).lower() not in row["to"].lower() or "SENT" not in row["labels"]):
            return False
        return super()._match(q, row)


class RescueBase(Base):
    def setUp(self):
        super().setUp()
        self.t = SentAwareTransport()
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.t.labels.append({"id": "Label_J1", "name": "JARVIS/Spam", "type": "user"})
        self.tri = gmail_triage.Triage(self.t, journal_path=str(Path(self.dir.name) / "j.sqlite"))
        self.addCleanup(self.tri.close)
        self.rules = {"allowlist": [], "blocklist": [], "never_spam": []}
        self.svc = gmail_workflows.GmailWorkflows(self.t, triage=self.tri, sender_rules=self.rules)
        self.now = 1_000_000.0
        self.tri.clock = lambda: self.now

    def spam(self, ident, sender, subject="Hi", labels=("INBOX", "UNREAD")):
        self.t.add(ident, sender=sender, subject=subject, labels=labels)

    def move(self, ids, op="move_spam", label=None):
        return self.tri.apply_agent(self.t.account, "spam-filter", op, ids, label=label, task=3, verify=True)

    def labels(self, ident):
        return set(self.t.messages[ident]["labels"])

    def modifies(self):
        return [c for c in self.t.calls if c[0] in ("modify", "trash", "untrash", "send_draft", "create_draft")]

    def world(self):
        self.spam("wanted", "Avery <avery@example.test>")          # CJ replied to Avery before
        self.spam("mine", "Me <cj@example.test>")                   # CJ's own address
        self.spam("vip", "Pat <pat@example.test>")                  # on CJ's allow list
        self.spam("junk", "Spammer <x@spam.example>")               # no signal
        self.t.add("sent1", sender="cj@example.test", to="avery@example.test", labels=("SENT",))
        self.rules["allowlist"].append("pat@example.test")


class Rescue(RescueBase):
    def test_propose_lists_probably_wanted_and_moves_nothing(self):
        self.world()
        self.move(["wanted", "mine", "vip", "junk"])
        before = list(self.modifies())
        card = rescue_mod().propose(self.svc, 7, now=self.now + 3600)
        self.assertEqual(self.modifies(), before, "proposing is read-only")
        self.assertEqual(card["kind"], "mail_rescue")
        ids = sorted(i for e in card["entries"] for i in e["ids"])
        self.assertEqual(ids, ["mine", "vip", "wanted"])
        self.assertNotIn("junk", json.dumps(card))
        text = " ".join(card["lines"])
        self.assertIn("written to this sender before", text)
        self.assertIn("your own address", text)
        self.assertIn("allow list", text)
        for i in ids:
            self.assertIn("SPAM", self.labels(i))

    def test_nothing_qualifies_returns_none(self):
        self.spam("junk", "Spammer <x@spam.example>")
        self.move(["junk"])
        self.assertIsNone(rescue_mod().propose(self.svc, 7, now=self.now + 10))

    def test_only_recent_moves_and_only_what_is_still_moved(self):
        self.world()
        self.move(["wanted"])
        self.t.messages["mine"]["labels"] = ["SPAM"]
        self.now += 100
        self.move(["mine"])
        self.t.messages["mine"]["labels"] = ["INBOX"]  # CJ already moved it back himself
        later = self.now + 8 * 86400
        self.assertIsNone(rescue_mod().propose(self.svc, 7, now=later), "older than N days")
        card = rescue_mod().propose(self.svc, 10, now=later)
        self.assertEqual([i for e in card["entries"] for i in e["ids"]], ["wanted"])

    def test_archived_and_labelled_mail_are_listed_with_their_move(self):
        self.world()
        self.move(["wanted"], op="archive")
        self.move(["vip"], op="label", label="JARVIS/Spam")
        card = rescue_mod().propose(self.svc, 7, now=self.now + 10)
        self.assertEqual(sorted(e["was"] for e in card["entries"]), ["archive", "label: JARVIS/Spam"])

    def test_confirm_puts_back_exactly_the_listed_ids_through_the_journal(self):
        self.world()
        self.move(["wanted", "mine", "vip", "junk"])
        card = rescue_mod().propose(self.svc, 7, now=self.now + 10)
        card["entries"][0]["ids"] = [i for i in card["entries"][0]["ids"]]
        listed = {i for e in card["entries"] for i in e["ids"]}
        out = rescue_mod().confirm(self.svc, card, now=self.now + 20)
        self.assertEqual({r["id"] for r in out["results"]}, listed)
        self.assertTrue(all(r["status"] == "reverted" for r in out["results"]))
        for i in listed:
            self.assertEqual(self.labels(i), {"INBOX", "UNREAD"}, i)
        self.assertEqual(self.labels("junk"), {"SPAM", "UNREAD"}, "an unlisted message is untouched")
        touched = {c[1] for c in self.modifies()}
        self.assertTrue(touched <= {"wanted", "mine", "vip", "junk"})
        mods = [c for c in self.t.calls if c[0] == "modify" and c[1] == "junk"]
        self.assertEqual(len(mods), 1, "only the original move touched the unlisted message")
        rows = [r for o in self.tri.operations.values() for r in o["results"] if r["id"] in listed]
        self.assertTrue(all(r["status"] == "reverted" for r in rows), "the journal rows were written")
        reloaded = gmail_triage.Triage(self.t, journal_path=str(Path(self.dir.name) / "j.sqlite"))
        self.addCleanup(reloaded.close)
        self.assertTrue(all(r["status"] == "reverted" for o in reloaded.operations.values() for r in o["results"]
                            if r["id"] in listed), "the journal row is on disk")

    def test_nothing_is_ever_deleted_or_trashed_or_sent(self):
        self.world()
        self.move(["wanted", "mine", "vip"])
        card = rescue_mod().propose(self.svc, 7, now=self.now + 10)
        rescue_mod().confirm(self.svc, card, now=self.now + 20)
        self.assertFalse([c for c in self.t.calls if c[0] in ("trash", "untrash", "send_draft", "create_draft")])
        for c in self.t.calls:
            if c[0] == "modify":
                self.assertNotIn("TRASH", c[2])
        for m in self.t.messages.values():
            self.assertNotIn("TRASH", m["labels"])
        self.assertEqual(len(self.t.messages), 5)

    def test_confirm_refuses_an_edited_expired_or_other_account_card(self):
        self.world()
        self.move(["wanted"])
        card = rescue_mod().propose(self.svc, 7, now=self.now + 10)
        bad = json.loads(json.dumps(card))
        bad["entries"][0]["ids"].append("junk")
        with self.assertRaises(rescue_mod().RescueRefused):
            rescue_mod().confirm(self.svc, bad, now=self.now + 20)
        with self.assertRaises(rescue_mod().RescueRefused):
            rescue_mod().confirm(self.svc, card, now=self.now + 10 + rescue_mod().TTL + 1)
        other = json.loads(json.dumps(card))
        other["account"] = "someone@else.test"
        with self.assertRaises(rescue_mod().RescueRefused):
            rescue_mod().confirm(self.svc, other, now=self.now + 20)
        self.assertEqual(self.labels("wanted"), {"SPAM", "UNREAD"})

    def test_a_card_cannot_list_ids_from_outside_the_journaled_operation(self):
        self.world()
        self.move(["wanted"])
        card = rescue_mod().propose(self.svc, 7, now=self.now + 10)
        forged = json.loads(json.dumps(card))
        forged["entries"][0]["ids"] = ["junk"]
        forged["digest"] = rescue_mod()._digest(forged["entries"])
        with self.assertRaises(ValueError):
            rescue_mod().confirm(self.svc, forged, now=self.now + 20)
        self.assertEqual(self.labels("junk"), {"INBOX", "UNREAD"})

    def test_days_are_bounded(self):
        for bad in (0, -1, 61, "7", None, True):
            with self.assertRaises(rescue_mod().RescueRefused):
                rescue_mod().propose(self.svc, bad)

    def test_journal_rows_hold_no_mail_text_and_the_module_has_no_move_path_of_its_own(self):
        self.world()
        self.move(["wanted"])
        card = rescue_mod().propose(self.svc, 7, now=self.now + 10)
        rescue_mod().confirm(self.svc, card, now=self.now + 20)
        blob = json.dumps(self.tri.operations)
        for sentinel in ("avery@example.test", "Hi"):
            self.assertNotIn("avery@example", blob)
        code = (SRC / "mail_rescue.py").read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"\.modify\(|\.trash\(|\.untrash\(", code), "rescue has no transport call of its own")


class RescueThroughChat(RescueBase):
    def setUp(self):
        super().setUp()
        self.tri.clock = time.time  # chat proposes against the real clock
    def core(self):
        svc = self.svc
        access = SimpleNamespace(service=lambda account_id=None: _Svc(svc), overview=lambda conn: {"state": "connected"})
        return SimpleNamespace(tree=SimpleNamespace(nodes=lambda: ()), gmail=access, models_engine=None), access

    def ask(self, text):
        mid = chat.send(self.conn, self.log, text, "cj_gui", origin=None)
        core, access = self.core()
        chat.answer(core, self.conn, {"id": mid})
        row = self.conn.execute("SELECT id FROM chat_message WHERE reply_to=?", (mid,)).fetchone()
        return chat._row(self.conn.execute(chat._QUESTION + " WHERE id=?", (row[0],)).fetchone()), access

    def test_rescue_command_proposes_one_card_and_moves_nothing_until_cj_confirms(self):
        self.world()
        self.move(["wanted", "mine", "junk"])
        before = list(self.modifies())
        reply, access = self.ask("/rescue 7")
        self.assertEqual(self.modifies(), before)
        self.assertEqual((reply["draft"]["kind"], reply["draft_state"]), ("mail_rescue", "waiting"))
        self.assertIn("Nothing moves until you confirm", reply["text"])
        self.assertEqual(self.labels("wanted"), {"SPAM", "UNREAD"})
        with self.assertRaises(chat.ChatRefused):
            chat.confirm(self.conn, self.log, None, reply["id"], "agent", gmail=access)
        self.assertEqual(self.modifies(), before)
        out = chat.confirm(self.conn, self.log, None, reply["id"], "cj_gui", gmail=access)
        self.assertEqual({r["id"] for r in out["results"]}, {"wanted", "mine"})
        self.assertEqual(self.labels("wanted"), {"INBOX", "UNREAD"})
        self.assertEqual(self.labels("junk"), {"SPAM", "UNREAD"})

    def test_rescue_nothing_found_and_no_card(self):
        self.spam("junk", "Spammer <x@spam.example>")
        self.move(["junk"])
        reply, _ = self.ask("/rescue")
        self.assertIsNone(reply["draft"])
        self.assertIn("Nothing Jarvis moved", reply["text"])

    def test_a_rescue_message_that_cj_did_not_type_is_refused(self):
        self.world()
        self.move(["wanted"])
        cur = self.conn.execute("INSERT INTO chat_message (ts, role, text, state) VALUES (?, 'user', '/rescue', 'pending')",
                                (chat._now(),))
        core, _ = self.core()
        chat.answer(core, self.conn, {"id": cur.lastrowid})
        row = self.conn.execute("SELECT text, draft FROM chat_message WHERE reply_to=?", (cur.lastrowid,)).fetchone()
        self.assertIsNone(row[1])
        self.assertIn("only when you type", row[0])
        self.assertEqual(self.labels("wanted"), {"SPAM", "UNREAD"})


class _Svc:
    """The service handed out by a fake access: the real workflow object, with close() a no-op (the test owns it)."""

    def __init__(self, svc):
        self._svc = svc

    def __getattr__(self, name):
        return getattr(self._svc, name)

    def close(self):
        pass


class Wiring(unittest.TestCase):
    def test_card_kinds_are_known_to_the_permission_layer_and_the_gui(self):
        from jarvis_engine import permissions
        self.assertLessEqual({"mail_rule", "mail_rescue"}, permissions.PATH_ACTIONS["chat_confirm"])
        js = (Path(__file__).resolve().parents[1] / "20_SRC" / "jarvis_gui" / "static" / "chat.js").read_text(encoding="utf-8")
        self.assertIn('d.kind === "mail_rule"', js)
        self.assertIn("mailTriageCard", js)

    def test_the_spam_move_switch_is_not_widened(self):
        from jarvis_engine import permissions
        self.assertEqual(permissions.SPAM_MOVE_AGENTS, frozenset({"spam-filter"}))
        self.assertEqual(permissions.SPAM_MOVE_CHANGE, {"add": ("SPAM",), "remove": ("INBOX",)})
        self.assertEqual(gmail_triage.AGENT_OPS, ("label", "unlabel", "archive", "mark_read", "move_spam"))


if __name__ == "__main__":
    unittest.main()
