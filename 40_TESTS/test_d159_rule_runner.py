"""D159: the mail rule runner. CJ-confirmed rules move NEW mail (label JARVIS/*, archive, mark read) through the journaled
triage path, no model, behind CJ's own switch. Fakes only: a fake Gmail transport, no network."""
import calendar
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20_SRC"))
from engine_support import forbid_network_and_spawn, temp_home  # noqa: E402
from test_gmail_workflows import FakeTransport  # noqa: E402
from jarvis_engine import actionlog, agents, db, gmail_triage, gmail_workflows, mail_rules, permissions  # noqa: E402

SRC = Path(__file__).resolve().parents[1] / "20_SRC" / "jarvis_engine"


def runner():
    from jarvis_engine import mail_rule_runner  # inside the tests: a missing module fails each test, not collection
    return mail_rule_runner


def ts(day, hour=12):
    return float(calendar.timegm((2026, 12, day, hour, 0, 0)))


def iso(day, hour=12):
    return "2026-12-%02dT%02d:00:00+00:00" % (day, hour)


NOW = ts(8, 20)
SWITCH_ON = ts(5)
CONFIRMED = ts(6)


class Access:
    """Stands in for GmailAccess: a fresh GmailWorkflows (and Triage on the SAME journal file) per service() call."""

    def __init__(self, transport, folder, rules):
        self.t, self.folder, self.rules = transport, folder, rules
        self.down = None
        self.opened = 0

    def service(self, account_id=None, read_only=False, **kw):
        from jarvis_engine.gmail_workflows import GmailUnavailable
        if self.down:
            raise GmailUnavailable(self.down)
        self.opened += 1
        if read_only:  # the listing: no triage, no journal
            return gmail_workflows.GmailWorkflows(self.t, sender_rules=self.rules)
        tri = gmail_triage.Triage(self.t, journal_path=str(Path(self.folder) / "j.sqlite"))
        return gmail_workflows.GmailWorkflows(self.t, triage=tri, sender_rules=self.rules)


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
        self.log = actionlog.ActionLog(self.conn, ["jarvis"])
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.t = FakeTransport()
        self.t.labels.append({"id": "Label_S", "name": "JARVIS/School", "type": "user"})
        self.sender_rules = {"allowlist": [], "blocklist": [], "never_spam": []}
        self.access = Access(self.t, self.dir.name, self.sender_rules)
        self.r = runner()
        self.r.save_settings(self.conn, self.log, {"enabled": True, "per_run": 10}, "cj_gui", now=SWITCH_ON)

    def rule(self, sentence, at=CONFIRMED):
        card = mail_rules.propose(self.conn, sentence, "cj_gui", now=at)
        return mail_rules.confirm(self.conn, self.log, card["proposal_id"], card["digest"], "cj_gui", now=at)

    def mail(self, ident, sender="Office <office@school.edu>", subject="Hello", labels=("INBOX", "UNREAD"), received=None):
        return self.t.add(ident, sender=sender, subject=subject, labels=labels, received=received or iso(8, 10))

    def go(self, ids, **kw):
        return self.r.run(self.conn, self.log, self.access, ids, now=NOW, **kw)

    def labels(self, ident):
        return set(self.t.messages[ident]["labels"])

    def writes(self):
        return [c for c in self.t.calls if c[0] in ("modify", "trash", "untrash", "send_draft", "create_draft")]

    def journal(self):
        tri = gmail_triage.Triage(self.t, journal_path=str(Path(self.dir.name) / "j.sqlite"))
        self.addCleanup(tri.close)
        return tri


class Switch(Base):
    def test_default_off_and_nothing_opened(self):
        fresh = db.Store(self.home, self.base, self.vols).open()
        self.addCleanup(fresh.close)
        fresh.execute("DELETE FROM engine_state WHERE key=?", (self.r.KEY,))
        self.assertEqual(self.r.settings(fresh)["enabled"], False)
        self.rule("from @school.edu goes to JARVIS/School")
        self.mail("m1")
        rep = self.r.run(fresh, self.log, self.access, ["m1"], now=NOW)
        self.assertEqual(rep["state"], "off")
        self.assertEqual((self.access.opened, self.writes()), (0, []))

    def test_only_cj_actors_change_it(self):
        for actor in ("agent", "core", "inbox-watcher", "chat", "", None):
            with self.assertRaises(PermissionError, msg=actor):
                self.r.save_settings(self.conn, self.log, {"enabled": False, "per_run": 5}, actor)
        self.assertTrue(self.r.settings(self.conn)["enabled"])
        self.r.save_settings(self.conn, self.log, {"enabled": False, "per_run": 5}, "cj_cli")
        self.assertFalse(self.r.settings(self.conn)["enabled"])

    def test_bad_values_and_damaged_store_read_as_off(self):
        for bad in ({"enabled": "yes", "per_run": 5}, {"enabled": True}, {"enabled": True, "per_run": 0},
                    {"enabled": True, "per_run": 99}, {"enabled": True, "per_run": 5, "x": 1}):
            with self.assertRaises(ValueError):
                self.r.save_settings(self.conn, self.log, bad, "cj_gui")
        for junk in ("not json", "[]", json.dumps({"enabled": True, "per_run": 5}),
                     json.dumps({"enabled": "true", "per_run": 5, "enabled_at": 5})):
            self.conn.execute("UPDATE engine_state SET value=? WHERE key=?", (junk, self.r.KEY))
            self.assertFalse(self.r.settings(self.conn)["enabled"], junk)

    def test_does_not_touch_the_spam_switch_or_other_settings(self):
        before = {k: v for k, v in self.conn.execute("SELECT key, value FROM engine_state WHERE key != ?", (self.r.KEY,))}
        self.r.save_settings(self.conn, self.log, {"enabled": False, "per_run": 7}, "cj_gui")
        after = {k: v for k, v in self.conn.execute("SELECT key, value FROM engine_state WHERE key != ?", (self.r.KEY,))}
        self.assertEqual(before, after)
        self.assertEqual(permissions.SPAM_MOVE_AGENTS, frozenset({"spam-filter"}))
        self.assertEqual(permissions.SPAM_MOVE_CHANGE, {"add": ("SPAM",), "remove": ("INBOX",)})
        self.assertNotIn(self.r.KEY, (SRC / "permissions.py").read_text(encoding="utf-8"))

    def test_turning_it_off_and_on_restamps_the_floor(self):
        self.r.save_settings(self.conn, self.log, {"enabled": True, "per_run": 3}, "cj_gui", now=ts(7))
        self.assertEqual(self.r.settings(self.conn)["enabled_at"], SWITCH_ON, "still on: the first stamp stays")
        self.r.save_settings(self.conn, self.log, {"enabled": False, "per_run": 3}, "cj_gui", now=ts(7))
        self.r.save_settings(self.conn, self.log, {"enabled": True, "per_run": 3}, "cj_gui", now=ts(7))
        self.assertEqual(self.r.settings(self.conn)["enabled_at"], ts(7))


class Actions(Base):
    def test_label_archive_mark_read_through_the_journal_with_the_rule(self):
        rule = self.rule("anything from @school.edu goes to JARVIS/School and skip the inbox and mark it read")
        self.mail("m1")
        rep = self.go(["m1"])
        self.assertEqual(rep["state"], "ok")
        self.assertEqual(rep["moved"], [{"id": "m1", "rule": rule["id"], "ops": ["label", "archive", "mark_read"]}])
        self.assertEqual(self.labels("m1"), {"Label_S"})
        recs = [o for o in self.journal().operations.values()]
        self.assertEqual(sorted(o["op"] for o in recs), ["archive", "label", "mark_read"])
        for o in recs:
            self.assertEqual((o["kind"], o["agent"], o["rule"], o["ids"]), ("agent", "mail-rules", rule["id"], ["m1"]))
        first = next(o for o in recs if o["op"] == "label")
        self.assertEqual(first["results"][0]["labels_before"], ["INBOX", "UNREAD"])
        text = json.dumps(recs)
        for leak in ("school.edu", "Office", "Hello"):
            self.assertNotIn(leak, text, "no mail text in the journal")

    def test_only_label_archive_mark_read_ever_reach_gmail(self):
        self.rule("from @school.edu goes to JARVIS/School and archive and mark it read")
        self.mail("m1")
        self.go(["m1"])
        for c in self.writes():
            self.assertEqual(c[0], "modify")
            self.assertFalse({"SPAM", "TRASH", "DRAFT", "SENT"} & set(c[2]), c)
            self.assertNotIn("SPAM", c[3])
        self.assertFalse([c for c in self.t.calls if c[0] in ("trash", "untrash", "send_draft", "create_draft", "send")])

    def test_each_move_is_undoable_with_the_existing_undo_and_seen_by_rescue(self):
        from jarvis_engine import mail_rescue
        self.rule("from @school.edu skip the inbox")
        self.mail("m1")
        self.go(["m1"])
        self.assertNotIn("INBOX", self.labels("m1"))
        svc = self.access.service()
        self.addCleanup(svc.close)
        self.sender_rules["allowlist"].append("office@school.edu")
        svc.sender_rules = self.sender_rules
        card = mail_rescue.propose(svc, 7, now=NOW)
        self.assertEqual([i for e in card["entries"] for i in e["ids"]], ["m1"], "the rescue pass sees the runner's move")
        op = next(iter(svc.triage.operations.values()))
        svc.triage.untrash_operation(op["account"], op["operation_id"], op["proposal_digest"])
        self.assertEqual(self.labels("m1"), {"INBOX", "UNREAD"})

    def test_no_model_wrapper_chat_or_agent_tool_reaches_it(self):
        code = (SRC / "mail_rule_runner.py").read_text(encoding="utf-8")
        imports = " ".join(re.findall(r"^\s*(?:from|import)\s+[^\n]+", code, re.M))
        for banned in ("wrapper", "brain", "providers", "chat", "anthropic", "openai", "ollama", "local_models", "lanes",
                       "subscription", "claude_cli", "codex_cli", "urllib", "socket", "requests", "httpx"):
            self.assertNotIn(banned, imports, banned)
        for name in ("agent_tools.py", "grants.py", "chat.py", "chat_gmail.py", "db.py", "mail_watch.py", "event_loop.py"):
            self.assertNotIn("mail_rule_runner", (SRC / name).read_text(encoding="utf-8"), name)


class NewMailOnly(Base):
    def test_mail_before_the_switch_or_before_the_rule_is_never_touched(self):
        self.rule("from @school.edu goes to JARVIS/School")
        self.mail("before_switch", received=iso(4, 23))
        self.mail("before_rule", received=iso(5, 12))
        self.mail("new", received=iso(7, 9))
        rep = self.go(["before_switch", "before_rule", "new"])
        self.assertEqual([m["id"] for m in rep["moved"]], ["new"])
        self.assertEqual(self.labels("before_switch"), {"INBOX", "UNREAD"})
        self.assertEqual(self.labels("before_rule"), {"INBOX", "UNREAD"})

    def test_too_old_future_or_zoneless_times_are_skipped(self):
        self.rule("from @school.edu goes to JARVIS/School")
        self.r.save_settings(self.conn, self.log, {"enabled": False, "per_run": 10}, "cj_gui")
        self.r.save_settings(self.conn, self.log, {"enabled": True, "per_run": 10}, "cj_gui", now=ts(1))
        self.mail("old", received=iso(2, 9))
        self.mail("future", received=iso(20, 9))
        self.mail("zoneless", received="2026-12-07T09:00:00")
        self.mail("junk", received="yesterday")
        self.mail("ok", received=iso(7, 9))
        rep = self.go(["old", "future", "zoneless", "junk", "ok"])
        self.assertEqual([m["id"] for m in rep["moved"]], ["ok"])
        self.assertEqual(rep["skipped"].get("too_old"), 1)
        self.assertEqual(rep["skipped"].get("time_unreadable"), 3)

    def test_only_inbox_mail_and_never_spam_trash_draft_sent(self):
        self.rule("from @school.edu goes to JARVIS/School")
        self.mail("archived", labels=("UNREAD",))
        self.mail("spam", labels=("INBOX", "SPAM"))
        self.mail("sent", labels=("INBOX", "SENT"))
        rep = self.go(["archived", "spam", "sent"])
        self.assertEqual((rep["moved"], self.writes()), ([], []))

    def test_caller_rows_are_not_trusted_only_ids(self):
        self.rule("from @school.edu goes to JARVIS/School")
        self.mail("m1", sender="Eve <eve@evil.com>")
        rep = self.go([{"id": "m1", "sender": "office@school.edu"}, "m1"])
        self.assertEqual((rep["moved"], self.writes()), ([], []))


class Spoofing(Base):
    def test_exact_domain_matches(self):
        self.rule("anything from @school.edu goes to JARVIS/School")
        self.assertFalse(self.matches_nothing("Office <office@school.edu>"))

    def matches_nothing(self, sender):
        self.t.messages.clear()
        self.mail("m1", sender=sender)
        return self.go(["m1"])["moved"] == []

    def test_lookalike_domains_do_not_match(self):
        self.rule("anything from @school.edu goes to JARVIS/School")
        for sender in ("a@evil-school.edu", "a@school.edu.evil.com", "a@xschool.edu", "a@school.edu.", "a@school-edu",
                       "Office <a@evil-school.edu>"):
            self.assertTrue(self.matches_nothing(sender), sender)

    def test_subdomains_do_not_match_a_domain_rule(self):
        self.rule("anything from @school.edu goes to JARVIS/School")
        self.assertTrue(self.matches_nothing("a@mail.school.edu"))
        self.rule("anything from @mail.school.edu goes to JARVIS/School")
        self.assertFalse(self.matches_nothing("a@mail.school.edu"))

    def test_display_name_never_matches(self):
        self.rule("anything from @school.edu goes to JARVIS/School")
        for sender in ('"boss@school.edu" <x@evil.com>', "office@school.edu <x@evil.com>", '"a <b@school.edu>" <x@evil.com>',
                       "School Office", '"school.edu" <x@evil.com>'):
            self.assertTrue(self.matches_nothing(sender), sender)

    def test_sender_rule_is_the_exact_address_only(self):
        self.rule("from office@school.edu goes to JARVIS/School")
        self.assertTrue(self.matches_nothing("not-office@school.edu"))
        self.assertTrue(self.matches_nothing("office@school.edu.evil.com"))
        self.assertFalse(self.matches_nothing("Office <OFFICE@School.EDU>"))

    def test_two_addresses_or_a_cut_off_header_do_not_match(self):
        self.rule("anything from @school.edu goes to JARVIS/School")
        for sender in ("a@school.edu, b@evil.com", "a@evil.com, b@school.edu", "a@evil.com; b@school.edu",
                       "x" * 90 + " <a@school.edu>" + "y" * 40, "a" * 30 + "@school.edu" + "." + "z" * 100 + ".com"):
            self.assertTrue(self.matches_nothing(sender), sender[:50])

    def test_strict_parser_directly(self):
        f = self.r.sender_address
        self.assertEqual(f('"Bob, B" <Bob@School.edu>'), "bob@school.edu")
        self.assertEqual(f("bob@school.edu"), "bob@school.edu")
        for bad in ("", None, 5, "bob", "<>", "a@b", "a@b.c", "a b@school.edu", "x@school.edu>", "<x@school.edu", "x" * 130 + "@a.com"):
            self.assertEqual(f(bad), "", repr(bad))

    def test_subject_rule_reads_the_subject_not_the_sender(self):
        self.rule('subject contains "invoice" goes to JARVIS/School')
        self.mail("a", sender="x@evil.com", subject="Your INVOICE is ready")
        self.mail("b", sender="invoice@evil.com", subject="hello")
        self.assertEqual([m["id"] for m in self.go(["a", "b"])["moved"]], ["a"])


class OnceOnly(Base):
    def test_second_pass_changes_nothing(self):
        self.rule("from @school.edu goes to JARVIS/School")
        self.mail("m1")
        self.assertEqual(len(self.go(["m1"])["moved"]), 1)
        writes = list(self.writes())
        rep = self.go(["m1"])
        self.assertEqual((rep["moved"], rep["skipped"], self.writes()), ([], {"already_handled": 1}, writes))

    def test_after_cj_undoes_or_rescues_it_never_moves_again(self):
        self.rule("from @school.edu skip the inbox")
        self.mail("m1")
        self.go(["m1"])
        tri = self.journal()
        op = next(iter(tri.operations.values()))
        tri.untrash_operation(op["account"], op["operation_id"], op["proposal_digest"])
        self.assertIn("INBOX", self.labels("m1"))
        writes = list(self.writes())
        rep = self.go(["m1"])
        self.assertEqual((rep["moved"], self.writes()), ([], writes))
        self.assertIn("INBOX", self.labels("m1"))

    def test_after_a_crash_half_way_the_rest_is_not_completed_and_nothing_repeats(self):
        class Crash(BaseException):
            pass
        self.rule("from @school.edu goes to JARVIS/School and skip the inbox")
        self.mail("m1")
        real = self.t.modify

        def modify(ident, add=(), remove=()):
            if "INBOX" in remove:
                raise Crash()
            return real(ident, add=add, remove=remove)
        self.t.modify = modify
        with self.assertRaises(Crash):
            self.go(["m1"])
        self.t.modify = real
        self.assertEqual(self.labels("m1"), {"INBOX", "UNREAD", "Label_S"}, "label done, archive never ran")
        writes = list(self.writes())
        rep = self.go(["m1"])
        self.assertEqual((rep["moved"], self.writes()), ([], writes), "no second attempt after the crash")
        self.assertIn("INBOX", self.labels("m1"))

    def test_a_label_already_there_is_reported_as_already_not_moved(self):
        self.rule("from @school.edu goes to JARVIS/School")
        self.mail("m1", labels=("INBOX", "Label_S"))
        rep = self.go(["m1"])
        self.assertEqual((rep["moved"], len(rep["already"])), ([], 1))

    def test_per_run_cap_and_waiting(self):
        self.rule("from @school.edu goes to JARVIS/School")
        self.r.save_settings(self.conn, self.log, {"enabled": True, "per_run": 2}, "cj_gui")
        for i in range(5):
            self.mail("m%d" % i)
        rep = self.go(["m%d" % i for i in range(5)])
        self.assertEqual((len(rep["moved"]), rep["waiting"]), (2, 3))
        rep = self.go(["m%d" % i for i in range(5)])
        self.assertEqual([m["id"] for m in rep["moved"]], ["m2", "m3"])


class TwoRules(Base):
    def test_lowest_rule_number_wins_and_only_its_actions_run(self):
        first = self.rule("from @school.edu goes to JARVIS/School")
        second = self.rule("subject contains hello skip the inbox")
        self.mail("m1")
        rep = self.go(["m1"])
        self.assertEqual(rep["moved"], [{"id": "m1", "rule": first["id"], "ops": ["label"]}])
        self.assertIn("INBOX", self.labels("m1"), "the second rule did not also archive it")
        self.assertNotEqual(first["id"], second["id"])
        self.assertEqual(self.go(["m1"])["moved"], [])

    def test_rule_ids_sort_numerically(self):
        for i in range(10):
            self.rule("from @d%d.example.org goes to JARVIS/School" % i)
        self.rule("from @school.edu skip the inbox")
        self.rule("from @school.edu mark it read")
        self.mail("m1")
        self.assertEqual(self.go(["m1"])["moved"][0]["rule"], "r11")

    def test_a_removed_rule_no_longer_applies(self):
        rule = self.rule("from @school.edu goes to JARVIS/School")
        mail_rules.remove(self.conn, self.log, rule["id"], "cj_gui")
        self.mail("m1")
        self.assertEqual(self.go(["m1"])["state"], "no_rules")


class Protection(Base):
    def test_own_and_allowlisted_senders_are_not_touched_by_category_or_subject_rules(self):
        self.rule("newsletters skip the inbox")
        self.rule('subject contains "digest" skip the inbox')
        self.sender_rules["allowlist"].append("friend@example.test")
        self.sender_rules["never_spam"].append("bank@example.test")
        subj = "Weekly digest newsletter"
        self.mail("own", sender="CJ <cj@example.test>", subject=subj)
        self.mail("allow", sender="Friend <friend@example.test>", subject=subj)
        self.mail("never", sender="bank@example.test", subject=subj, labels=("INBOX", "CATEGORY_PROMOTIONS"))
        self.mail("stranger", sender="News <news@list.example.org>", subject=subj)
        rep = self.go(["own", "allow", "never", "stranger"])
        self.assertEqual([m["id"] for m in rep["moved"]], ["stranger"])
        self.assertEqual(rep["skipped"], {"protected_sender": 3})
        for i in ("own", "allow", "never"):
            self.assertIn("INBOX", self.labels(i))

    def test_an_explicit_sender_rule_still_applies_to_an_allowlisted_sender(self):
        self.rule("from friend@example.test goes to JARVIS/School")
        self.sender_rules["allowlist"].append("friend@example.test")
        self.mail("m1", sender="friend@example.test")
        self.assertEqual(len(self.go(["m1"])["moved"]), 1)

    def test_category_rule_uses_the_classifier(self):
        self.rule("receipts skip the inbox")
        self.mail("r", sender="shop@x.org", subject="Your order receipt")
        self.mail("n", sender="shop@x.org", subject="Hi there")
        self.assertEqual([m["id"] for m in self.go(["r", "n"])["moved"]], ["r"])


class Gates(Base):
    def setUp(self):
        super().setUp()
        self.rule("from @school.edu goes to JARVIS/School")
        self.mail("m1")

    def refused(self, state):
        rep = self.go(["m1"])
        self.assertEqual((rep["state"], rep["moved"], self.writes()), (state, [], []))
        self.assertIn("nothing was moved", rep["reason"])

    def test_engine_pause_and_kill(self):
        for state in ("paused", "killed"):
            self.conn.execute("INSERT INTO engine_state(key,value,ts) VALUES ('pause',?,'x') ON CONFLICT(key) DO UPDATE SET value=excluded.value", (state,))
            self.refused("paused")
        self.conn.execute("UPDATE engine_state SET value='nonsense' WHERE key='pause'")
        self.refused("paused")

    def test_inbox_watcher_paused_killed_inactive_and_agents_group(self):
        ah = agents.Home(self.home, self.base, self.vols)
        agents.create(self.conn, self.log, ah, {"name": "inbox-watcher", "purpose": "Watch CJ's new mail"}, "cj_gui")
        agents.set_killed(self.conn, self.log, "inbox-watcher", True, "cj_gui")
        self.refused("watcher_killed")
        agents.set_killed(self.conn, self.log, "inbox-watcher", False, "cj_gui")
        self.assertEqual(len(self.go(["m1"])["moved"]), 1, "control: clear again, it runs")

    def test_central_permission_refusal(self):
        real = permissions.check
        permissions.check = lambda *a, **k: permissions.Decision(False, "permission_unknown_action")
        self.addCleanup(setattr, permissions, "check", real)
        self.refused("permission_refused")

    def test_the_central_gmail_mail_change_decision_is_asked_for_core(self):
        asked = []
        real = permissions.check

        def spy(conn, path, action, **kw):
            asked.append((path, action, kw.get("actor")))
            return real(conn, path, action, **kw)
        permissions.check = spy
        self.addCleanup(setattr, permissions, "check", real)
        self.go(["m1"])
        self.assertIn(("gmail", "mail_change", "core"), asked)

    def test_switch_turned_off_between_batches_stops_the_next_batch(self):
        self.rule("from @other.org skip the inbox")  # r2, unrelated
        self.t.messages.clear()
        self.mail("a")
        self.mail("b")
        real = self.t.modify

        def modify(ident, add=(), remove=()):
            out = real(ident, add=add, remove=remove)
            self.r.save_settings(self.conn, self.log, {"enabled": False, "per_run": 10}, "cj_gui")
            return out
        self.t.modify = modify
        rep = self.go(["a", "b"])
        self.assertEqual([m["id"] for m in rep["moved"]], ["a"])
        self.assertEqual(rep["state"], "off")
        self.assertIn("INBOX", self.labels("b"))

    def test_pause_between_the_actions_of_one_message_stops_the_rest(self):
        self.t.messages.clear()
        self.rule("from @other.org skip the inbox")
        self.mail("x", sender="a@other.org", subject="hi")
        self.rule("from @third.org goes to JARVIS/School and skip the inbox")
        self.mail("y", sender="a@third.org")
        real = self.t.modify

        def modify(ident, add=(), remove=()):
            out = real(ident, add=add, remove=remove)
            self.conn.execute("INSERT INTO engine_state(key,value,ts) VALUES ('pause','paused','x') ON CONFLICT(key) DO UPDATE SET value='paused'")
            return out
        self.t.modify = modify
        rep = self.go(["y"])
        self.assertEqual(rep["state"], "paused")
        self.assertEqual(rep["moved"], [{"id": "y", "rule": "r3", "ops": ["label"], "partial": True}])
        self.assertIn("INBOX", self.labels("y"))
        self.assertIn("only part", self.r.report_text(rep))


class Failures(Base):
    def setUp(self):
        super().setUp()
        self.rule("from @school.edu goes to JARVIS/School")
        self.mail("m1")

    def test_disconnected_gmail_is_reported_and_not_counted(self):
        self.access.down = "consent_required"
        rep = self.go(["m1"])
        self.assertEqual((rep["state"], rep["moved"], self.writes()), ("gmail_unavailable", [], []))
        self.assertIn("nothing was moved", rep["reason"])
        self.assertIn("moved nothing", self.r.report_text(rep))

    def test_real_gmail_access_with_no_account_is_reported_plainly(self):
        access = gmail_workflows.GmailAccess(self.home, self.base, self.vols, vault=SimpleNamespace(read=lambda *a: None))
        rep = self.r.run(self.conn, self.log, access, ["m1"], now=NOW)
        self.assertEqual((rep["state"], rep["moved"]), ("gmail_unavailable", []))

    def test_a_failed_modify_is_uncertain_never_done_never_retried(self):
        def boom(ident, add=(), remove=()):
            raise TimeoutError("network")
        self.t.modify = boom
        rep = self.go(["m1"])
        self.assertEqual((rep["moved"], len(rep["uncertain"])), ([], 1))
        text = self.r.report_text(rep)
        self.assertIn("NOT confirmed", text)
        self.assertIn("moved nothing", text)
        calls = len([c for c in self.t.calls if c[0] == "labels"])
        rep = self.go(["m1"])
        self.assertEqual((rep["moved"], rep["skipped"]), ([], {"already_handled": 1}))
        self.assertEqual(len([c for c in self.t.calls if c[0] == "labels"]), calls)

    def test_identity_failure_and_read_failures_stop_plainly(self):
        self.t.fail_identity = True
        rep = self.go(["m1"])
        self.assertEqual((rep["state"], rep["moved"]), ("gmail_error", []))
        self.t.fail_identity = False
        real = self.t.get

        def bad(ident):
            raise TimeoutError("x")
        self.t.get = bad
        rep = self.go(["m1", "m2", "m3", "m4"])
        self.assertEqual(rep["moved"], [])
        self.assertTrue(rep["failed"])
        self.t.get = real

    def test_a_vanished_message_does_not_stop_the_others(self):
        self.mail("m2")
        rep = self.go(["gone-id", "m1", "m2"])
        self.assertEqual([m["id"] for m in rep["moved"]], ["m1", "m2"])
        self.assertEqual(len(rep["failed"]), 1)

    def test_a_bad_label_in_a_stored_rule_is_refused_not_applied(self):
        self.conn.execute("UPDATE engine_state SET value=replace(value,'JARVIS/School','INBOX') WHERE key='mailrules:v1'")
        rep = self.go(["m1"])
        self.assertEqual((rep["state"], rep["moved"], self.writes()), ("no_rules", [], []))


class Plumbing(Base):
    def test_apply_agent_records_the_rule_and_rejects_a_bad_one(self):
        tri = self.journal()
        self.mail("m1")
        rec = tri.apply_agent(self.t.account, "x", "archive", ["m1"], rule="r4")
        self.assertEqual(rec["rule"], "r4")
        self.mail("m2")
        with self.assertRaises(ValueError):
            tri.apply_agent(self.t.account, "x", "archive", ["m2"], rule="<script>")
        plain = tri.apply_agent(self.t.account, "x", "mark_read", ["m2"])
        self.assertNotIn("rule", plain)

    def test_confirmed_at_is_recorded_and_old_rules_without_it_use_the_switch_floor(self):
        rule = self.rule("from @school.edu skip the inbox", at=CONFIRMED)
        self.assertEqual(mail_rules.confirmed_at(self.conn, rule["id"]), int(CONFIRMED))
        self.assertIsNone(mail_rules.confirmed_at(self.conn, "r99"))
        raw = json.loads(self.conn.execute("SELECT value FROM engine_state WHERE key='mailrules:v1'").fetchone()[0])
        raw.pop("confirmed")
        self.conn.execute("UPDATE engine_state SET value=? WHERE key='mailrules:v1'", (json.dumps(raw),))
        self.assertEqual(len(mail_rules.rules(self.conn)), 1)
        self.mail("early", received=iso(6, 1))
        self.mail("late", received=iso(7, 12))
        self.assertEqual([m["id"] for m in self.go(["early", "late"])["moved"]], ["early", "late"])


if __name__ == "__main__":
    unittest.main()
