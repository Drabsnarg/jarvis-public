"""v1.1.26 fix round 2 (D128/D129): the two HIGH findings of 60_AUDIT/AUDIT_20261121_v1126.md. Test-first: these fail
on the audited candidate 48fb00e and pass after the fix.

Finding 1 (journal leak): a journal / operation row written by Triage.apply_agent keeps only IDs (message, thread,
  run, operation), label sets and minimal state: never sender, subject, snippet or body, for move_spam AND every other
  agent op on this path. Gmail Review gets display details live from Gmail metadata when shown, never stored.
Finding 2 (inexact undo): Undo of a move restores exactly the journaled label set, including a pre-existing SPAM.
  After the modify it re-reads the labels: "reverted" only if they equal the journaled set, else "inexact" with the
  label-name difference. A message Gmail no longer has (e.g. purged from Spam after ~30 days) -> "gone", never a
  success. A damaged / invalid journal row -> fail closed: no Gmail change.
"""
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_gmail_workflows as tgw  # noqa: E402  (FakeTransport)
import test_v1126 as t26  # noqa: E402  (Item2Move sweep fixture)
import test_v1122_fixround as base  # noqa: E402  (SPAMMY)
from jarvis_engine import gmail_triage  # noqa: E402
from jarvis_engine.gmail_triage import Triage  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
ACCOUNT = "a" * 32
SENDER = "Secret Sender <hidden-sender@example.test>"
SUBJECT = "Private subject line 7Q4"
MAIL_KEYS = {"sender", "subject", "snippet", "body", "excerpt", "to", "cc", "from"}
# what one journaled message row may hold: ids, label sets and minimal state
ROW_KEYS = {"id", "action", "status", "label_id", "labels_before", "labels_missing", "labels_extra"}
RECORD_KEYS = {"kind", "agent", "op", "label", "account", "operation_id", "created", "ids", "task_id",
               "proposal_digest", "proposal_id", "results"}


def journal_payloads(path):
    c = sqlite3.connect("file:%s?mode=ro" % path, uri=True)
    try:
        return [p for (p,) in c.execute("SELECT payload FROM triage_state WHERE kind='operation'")]
    finally:
        c.close()


class TriageCase(unittest.TestCase):
    def setUp(self):
        self.t = tgw.FakeTransport()
        self.t.labels.append({"id": "Label_9", "name": "Projects", "type": "user"})
        self.t.add("s0", sender=SENDER, subject=SUBJECT, labels=("INBOX", "UNREAD", "Label_9"))
        self.t.add("s1", sender=SENDER, subject=SUBJECT, labels=("INBOX", "CATEGORY_PROMOTIONS"))
        real_get = self.t.get

        def get(ident):  # like the live transport: a message Gmail no longer has is MessageGone (HTTP 404)
            if ident not in self.t.messages:
                raise gmail_triage.MessageGone("fixture: 404")
            return real_get(ident)
        self.t.get = get
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.path = str(Path(self.dir.name) / "journal.sqlite")
        self.tri = self.open()

    def open(self):
        tri = Triage(self.t, journal_path=self.path)
        self.addCleanup(tri.close)
        return tri

    def labels(self, ident):
        return set(self.t.messages[ident]["labels"])

    def move(self, ids, task=7):
        return self.tri.apply_agent(self.t.account, "spam-filter", "move_spam", ids, task=task, verify=True)

    def undo(self, op):
        return self.tri.untrash_operation(self.t.account, op["operation_id"], op["proposal_digest"])

    def modifies(self):
        return [c for c in self.t.calls if c[0] == "modify"]


# ================================================================ finding 1: no mail text in the journal
class Finding1Journal(TriageCase):
    def assert_clean(self, record):
        for payload in journal_payloads(self.path):
            self.assertNotIn("hidden-sender", payload)
            self.assertNotIn("Secret Sender", payload)
            self.assertNotIn(SUBJECT, payload)
            rec = json.loads(payload)
            self.assertLessEqual(set(rec), RECORD_KEYS, "journal record keys")
            for row in rec["results"]:
                self.assertLessEqual(set(row), ROW_KEYS, "journal row keys: ids, labels, state only")
        for row in record["results"]:
            self.assertFalse(MAIL_KEYS & set(row), "the returned record carries no mail text either")

    def test_a_move_journals_no_sender_or_subject(self):
        self.assert_clean(self.move(["s0", "s1"]))

    def test_every_other_agent_op_journals_no_mail_text(self):
        label_id = self.tri._label_id("JARVIS/Spam")
        self.t.messages["s1"]["labels"].append(label_id)
        cases = (("label", ["s0"], "JARVIS/Spam"), ("unlabel", ["s1"], "JARVIS/Spam"), ("archive", ["s0"], None),
                 ("mark_read", ["s0"], None))
        for op, ids, label in cases:
            with self.subTest(op=op):
                rec = self.tri.apply_agent(self.t.account, "spam-filter", op, ids, label=label, task=3)
                self.assert_clean(rec)

    def test_undo_keeps_the_journal_clean(self):
        op = self.move(["s0"])
        self.undo(op)
        self.assert_clean(op)

    def test_history_shows_display_details_live_from_gmail_never_stored(self):
        from jarvis_gui import runtime as gui_runtime
        import test_v1125 as t25
        with t25.temp_home() as (b, home, vols):
            view = gui_runtime.RuntimeView(home, b, vols)
            self.addCleanup(view.close)
            self.tri.close = lambda: None
            view._gmail_connector = SimpleNamespace(triage=lambda ident: self.tri, close=lambda: None)
            op = self.move(["s0", "s1"])
            # an older row on disk still holding text (written before this fix) must not be what is shown
            legacy = json.loads(json.dumps(self.tri.operations[op["proposal_id"]]))
            legacy["results"][1].update(sender="Stale Stored Name", subject="stale stored subject")
            self.tri.operations[op["proposal_id"]] = legacy
            self.t.messages["s0"]["subject"] = "Live subject from Gmail"
            del self.t.messages["s1"]  # gone from Gmail: shown as gone, nothing invented
            out = view.gmail_history(ACCOUNT)
            rows = {r["id"]: r for r in out["operations"][0]["results"]}
            self.assertEqual(rows["s0"]["subject"], "Live subject from Gmail")
            self.assertIn("hidden-sender", rows["s0"]["sender"])
            self.assertTrue(rows["s1"].get("gone"))
            self.assertNotIn("Stale Stored Name", json.dumps(out))
            self.assertNotIn("stale stored subject", json.dumps(out))
            for payload in journal_payloads(self.path):
                self.assertNotIn("Live subject from Gmail", payload, "display details are never written back")

    def test_gmail_review_reads_the_live_details(self):
        js = (REPO / "20_SRC" / "jarvis_gui" / "static" / "settings.js").read_text(encoding="utf-8")
        self.assertIn("r.gone", js)


class Finding1Sweep(base.SpamBase):
    sweep, moved = t26.Item2Move.sweep, t26.Item2Move.moved  # the helpers only, not Item2Move's own tests

    def test_a_real_sweep_leaves_no_mail_text_in_the_gmail_journal(self):
        self.sweep({"s0": ("spam", 0.99), "s1": ("spam", 0.99)})
        self.assertEqual(self.moved(), ["s0", "s1"])
        folder = Path(self.home, "data", "gmail")
        journals = list(folder.glob("*.sqlite"))
        self.assertEqual(len(journals), 1)
        payloads = journal_payloads(journals[0])
        self.assertTrue(payloads)
        for ident, sender, subject, _ in base.SPAMMY[:2]:
            for p in payloads:
                self.assertNotIn(sender, p)
                self.assertNotIn(subject, p)

    def test_the_report_still_names_the_moved_message_from_this_runs_headers(self):
        tid, result = self.sweep({"s0": ("spam", 0.99)})
        text = self.ah.read(self.ah.folder("spam-filter", "output"), result["result"], 16384)
        self.assertIn("s0 | Prize Desk", text)


# ================================================================ finding 2: exact undo, inexact, gone, damaged
class Finding2Undo(TriageCase):
    def test_codex_reproduction_a_pre_existing_spam_label_comes_back(self):
        self.t.add("c0", labels=("INBOX", "SPAM", "UNREAD", "Label_9"))
        before = self.labels("c0")
        op = self.move(["c0"])
        self.assertEqual(op["results"][0]["status"], "moved_spam")
        self.assertEqual(self.labels("c0"), {"SPAM", "UNREAD", "Label_9"})
        out = self.undo(op)
        self.assertEqual(self.labels("c0"), before, "exactly INBOX, SPAM, UNREAD, Label_9")
        self.assertEqual(out["results"][0]["status"], "reverted")

    def test_reverted_only_when_gmail_matches_else_inexact_with_the_label_names(self):
        op = self.move(["s0"])
        self.t.messages["s0"]["labels"] = ["SPAM", "UNREAD"]  # Gmail dropped Label_9 when the message entered Spam
        real = self.t.modify

        def drops_projects(ident, add=(), remove=()):  # and Gmail does not take Label_9 back
            return real(ident, [x for x in add if x != "Label_9"], remove)
        self.t.modify = drops_projects
        out = self.undo(op)
        row = out["results"][0]
        self.assertEqual(row["status"], "inexact")
        self.assertNotEqual(row["status"], "reverted")
        self.assertIn("Projects", row["difference"], "the difference names the label, not only its id")
        self.assertIn("missing", row["difference"])
        stored = json.loads(journal_payloads(self.path)[0])["results"][0]
        self.assertEqual(stored["status"], "inexact")
        self.assertEqual(stored["labels_missing"], ["Label_9"])
        # inexact stays retryable: once Gmail takes it, a second Undo reports reverted
        self.t.modify = real
        again = self.undo(op)
        self.assertEqual(again["results"][0]["status"], "reverted")
        self.assertEqual(self.labels("s0"), {"INBOX", "UNREAD", "Label_9"})

    def test_a_message_gmail_no_longer_has_is_gone_never_success(self):
        op = self.move(["s0"])
        del self.t.messages["s0"]  # purged by Gmail (Spam is emptied after about 30 days)
        n = len(self.modifies())
        out = self.undo(op)
        self.assertEqual(out["results"][0]["status"], "gone")
        self.assertEqual(len(self.modifies()), n, "nothing is sent to Gmail for a gone message")
        again = self.undo(op)  # gone is final, never retried into a success
        self.assertEqual(again["results"][0]["status"], "gone")

    def test_gone_during_the_modify_is_gone_too(self):
        op = self.move(["s0"])

        def modify(ident, add=(), remove=()):
            raise gmail_triage.MessageGone("fixture: 404")
        self.t.modify = modify
        self.assertEqual(self.undo(op)["results"][0]["status"], "gone")

    def test_the_live_transport_names_a_missing_message(self):
        import test_v1125 as t25
        from jarvis_engine import gmail_oauth
        from jarvis_engine.gmail_api_transport import SCOPE
        vault = gmail_oauth.GmailVault(t25.tgp.MemoryCredentials())
        vault.set_client_secret(ACCOUNT, "client-secret-fixture")
        vault.put(ACCOUNT, {"access_token": "live", "refresh_token": t25.REFRESH, "scope": SCOPE,
                            "expires_at": 9999999999})
        t = gmail_oauth.GmailRestTransport(ACCOUNT, "fixture.apps.googleusercontent.com", vault, t25.Google(api=404))
        with self.assertRaises(gmail_triage.MessageGone):
            t.get("abc123")
        with self.assertRaises(gmail_oauth.OAuthRefused):  # still an OAuthRefused for every existing caller
            t.get("abc123")

    def test_a_damaged_journal_row_fails_closed(self):
        damage = {
            "missing set": lambda r: r.pop("labels_before"),
            "not a list": lambda r: r.update(labels_before="INBOX"),
            "not strings": lambda r: r.update(labels_before=["INBOX", 7]),
            "bad label id": lambda r: r.update(labels_before=["INBOX", "bad id!"]),
            "duplicates": lambda r: r.update(labels_before=["INBOX", "INBOX"]),
            "trash": lambda r: r.update(labels_before=["INBOX", "TRASH"]),
            "too many": lambda r: r.update(labels_before=["L%d" % i for i in range(101)]),
            "foreign id": lambda r: r.update(id="zz9"),
        }
        for name, hurt in damage.items():
            with self.subTest(damage=name):
                self.t.add("d0", labels=("INBOX", "UNREAD"))
                op = self.move(["d0"])
                moved = self.labels("d0")
                rec = self.tri.operations[op["proposal_id"]]
                hurt(rec["results"][0])
                if name == "foreign id":
                    self.t.add("zz9", labels=("SPAM",))
                n = len(self.modifies())
                out = self.undo(op)
                self.assertEqual(out["results"][0]["status"], "undo_refused")
                self.assertEqual(len(self.modifies()), n, "no Gmail change from a damaged row")
                self.assertEqual(self.labels("d0"), moved)

    def test_gmail_review_names_the_new_states(self):
        js = (REPO / "20_SRC" / "jarvis_gui" / "static" / "settings.js").read_text(encoding="utf-8")
        for word in ("inexact:", "gone:", "undo_refused:"):
            self.assertIn(word, js)
        self.assertIn("'inexact'", js.split("UNDOABLE_STATES=")[1].split(";")[0], "inexact can be retried")


if __name__ == "__main__":
    unittest.main()
