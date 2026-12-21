"""Gmail workflow boundary: status reasons, bounded reads, drafts, send preview/confirm, and the
action-dispatch correction in the triage journal. Everything runs on fakes; no network, no real
Gmail, no Credential Manager."""
import json
import sys
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import temp_home  # noqa: E402
from jarvis_engine import accounts, actionlog, availability, db, gmail_oauth, gmail_triage, gmail_workflows, keystore  # noqa: E402
from jarvis_engine.gmail_api_transport import SCOPE  # noqa: E402




def cj_send(preview_id, digest):
    """v1.1.20 s3 (F0, D107): CJ's click handler makes this approval for the exact preview it confirms."""
    from jarvis_engine import permissions
    return permissions.Approval("send", "cj_gui", preview_id, digest)

class MemoryCredentials:
    def __init__(self):
        self.values = {}
        self.fail = False

    def read(self, target):
        if self.fail:
            raise keystore.KeyStoreUnavailable("fixture failure")
        return self.values.get(target)

    def write_application(self, target, blob):
        self.values[target] = bytes(blob)

    def delete_application(self, target):
        return self.values.pop(target, None) is not None


class FakeTransport:
    """An in-memory Gmail with the full bounded surface the workflows use."""

    def __init__(self, account="cj@example.test"):
        self.account = account
        self.messages = {}
        self.labels = [{"id": x, "name": x, "type": "system"} for x in ("INBOX", "UNREAD", "SPAM", "TRASH", "IMPORTANT", "STARRED")]
        self.gmail_drafts = {}
        self.sent = []
        self.calls = []
        self.fail_identity = False
        self.fail_send = None  # an exception to raise inside send_draft
        self.fail_create_draft = None

    def add(self, ident, sender="Avery Lane <avery@example.test>", subject="Hello?", labels=("INBOX", "UNREAD", "CATEGORY_PERSONAL"),
            thread=None, to="", cc="", body="Plain text body.", snippet="Plain text body.",
            received="2026-11-10T12:00:00+00:00", message_id="<%s@mail.example.test>"):
        self.messages[ident] = {"id": ident, "thread_id": thread or ident, "sender": sender, "to": to or self.account,
                                "cc": cc, "subject": subject, "received": received, "labels": list(labels),
                                "snippet": snippet, "message_id_header": message_id % ident if "%s" in message_id else message_id,
                                "references": "", "unread": "UNREAD" in labels, "unsubscribe": "", "body": body}
        return self.messages[ident]

    def identity(self):
        if self.fail_identity:
            raise ValueError("Gmail identity unavailable (fixture)")
        return self.account

    def _match(self, q, row):
        if "is:unread" in q and "UNREAD" not in row["labels"]:
            return False
        if "is:read" in q and "UNREAD" in row["labels"]:
            return False
        if "in:inbox" in q and "INBOX" not in row["labels"]:
            return False
        if "-in:trash" in q and "TRASH" in row["labels"]:
            return False
        if ("is:important" in q or "is:starred" in q) and not ({"IMPORTANT", "STARRED"} & set(row["labels"])):
            return False
        import re
        m = re.search(r'from:"([^"]+)"', q)
        if m and m.group(1).lower() not in row["sender"].lower():
            return False
        m = re.search(r'subject:"([^"]+)"', q)
        if m and m.group(1).lower() not in row["subject"].lower():
            return False
        return True

    def search_ids(self, q, limit):
        self.calls.append(("search", q, limit))
        ids = [i for i, row in self.messages.items() if self._match(q, row)][:limit]
        return {"ids": ids, "estimate": len(ids)}

    def _row(self, ident):
        if ident not in self.messages:
            raise ValueError("no such message")
        row = dict(self.messages[ident])
        row["labels"] = list(row["labels"])
        row["unread"] = "UNREAD" in row["labels"]
        return row

    def get_detail(self, ident):
        self.calls.append(("detail", ident))
        row = self._row(ident)
        row.pop("body")
        return row

    def get(self, ident):  # the triage shape
        row = self._row(ident)
        return {k: row[k] for k in ("id", "sender", "subject", "received", "labels", "thread_id", "unsubscribe")}

    def list_recent(self, limit):  # the triage scan
        return [self.get(i) for i, r in list(self.messages.items())[:limit] if "TRASH" not in r["labels"]]

    def get_body_text(self, ident):
        return self._row(ident)["body"]

    def get_thread(self, thread_id):
        rows = [self.get_detail(i) for i, r in self.messages.items() if r["thread_id"] == thread_id]
        if not rows:
            raise ValueError("no such thread")
        return rows

    def list_labels(self):
        self.calls.append(("labels",))
        return [dict(x) for x in self.labels]

    def create_label(self, name):
        made = {"id": "Label_%d" % (len(self.labels) + 1), "name": name, "type": "user"}
        self.labels.append(made)
        return dict(made)

    def modify(self, ident, add=(), remove=()):
        self.calls.append(("modify", ident, tuple(add), tuple(remove)))
        labels = self.messages[ident]["labels"]
        for x in add:
            if x not in labels:
                labels.append(x)
        for x in remove:
            if x in labels:
                labels.remove(x)
        return list(labels)

    def trash(self, ident):
        self.calls.append(("trash", ident))
        self.modify(ident, add=["TRASH"], remove=["INBOX"])

    def untrash(self, ident):
        self.calls.append(("untrash", ident))
        self.modify(ident, remove=["TRASH"])

    def create_draft(self, raw_b64, thread_id=None):
        if self.fail_create_draft:
            raise self.fail_create_draft
        self.calls.append(("create_draft", thread_id))
        ident = "draft-%d" % (len(self.gmail_drafts) + 1)
        self.gmail_drafts[ident] = {"raw": raw_b64, "thread_id": thread_id}
        return {"draft_id": ident, "message_id": "m-" + ident, "thread_id": thread_id or ""}

    def send_draft(self, draft_id):
        if self.fail_send:
            raise self.fail_send
        self.calls.append(("send_draft", draft_id))
        if draft_id not in self.gmail_drafts:
            raise ValueError("no such draft")
        self.sent.append(draft_id)
        return {"message_id": "sent-" + draft_id, "thread_id": self.gmail_drafts[draft_id]["thread_id"] or "t-new",
                "labels": ["SENT"]}


class WorkflowCase(unittest.TestCase):
    def setUp(self):
        fixture = temp_home()
        self.base, self.home, self.vols = fixture.__enter__()
        self.addCleanup(fixture.__exit__, None, None, None)
        self.backend = MemoryCredentials()
        self.vault = gmail_oauth.GmailVault(self.backend)
        self.transport = FakeTransport()
        self.now = [1000.0]
        self.access = gmail_workflows.GmailAccess(
            self.home, self.base, self.vols, vault=self.vault,
            transport_factory=lambda _aid, _cid: self.transport, clock=lambda: self.now[0])
        self.store = db.Store(self.home, self.base, self.vols)

    def _account(self, connect=True):
        with self.store.connect() as conn:
            ident = accounts.save(conn, actionlog.ActionLog(conn, ()), {
                "id": None, "label": "CJ Gmail", "client_id": "fixture.apps.googleusercontent.com",
                "permissions": {k: k == "read" for k in accounts.SCOPES}, "revision": 0}, "cj_gui")
            if connect:
                conn.execute("UPDATE connected_account SET status='connected' WHERE id=?", (ident,))
                email_map = {ident: self.transport.account}
                availability._put(conn, "gmail_account_emails", json.dumps(email_map))
        if connect:
            self.vault.set_client_secret(ident, "client-secret-fixture")
            self.vault.put(ident, {"access_token": "access-fixture", "refresh_token": "refresh-fixture",
                                   "scope": SCOPE, "expires_at": 9999999999})
        return ident

    def service(self):
        flows = self.access.service()
        self.addCleanup(flows.close)
        return flows


class Status(WorkflowCase):
    def test_every_disconnected_state_names_the_exact_reason_and_route(self):
        with self.store.connect() as conn:
            overview = self.access.overview(conn)
        self.assertEqual(overview["state"], "no_account")
        self.assertIn("Accounts & Connectors", overview["reason"])
        ident = self._account(connect=False)
        with self.store.connect() as conn:
            overview = self.access.overview(conn)
        self.assertEqual(overview["state"], "client_missing")
        self.vault.set_client_secret(ident, "client-secret-fixture")
        with self.store.connect() as conn:
            overview = self.access.overview(conn)
        self.assertEqual(overview["state"], "consent_required")
        self.assertIn("Connect Gmail", overview["reason"])
        with self.store.connect() as conn:
            conn.execute("UPDATE connected_account SET status='connected' WHERE id=?", (ident,))
        with self.store.connect() as conn:
            overview = self.access.overview(conn)
        self.assertEqual(overview["state"], "token_missing", "connected without saved tokens is a credential failure")
        self.vault.put(ident, {"access_token": "a", "refresh_token": "r", "scope": SCOPE, "expires_at": 9999999999})
        with self.store.connect() as conn:
            overview = self.access.overview(conn)
        self.assertEqual(overview["state"], "connected")
        with self.store.connect() as conn:
            with self.assertRaises(gmail_workflows.GmailUnavailable):
                self.access.connected_account(conn, "f" * 32)

    def test_credential_store_failure_fails_closed_with_its_own_state(self):
        self._account()
        self.backend.fail = True
        with self.store.connect() as conn:
            overview = self.access.overview(conn)
        self.assertEqual(overview["state"], "vault_unavailable")
        with self.assertRaises(gmail_workflows.GmailUnavailable) as caught:
            self.access.service()
        self.assertEqual(caught.exception.state, "vault_unavailable")


class Reads(WorkflowCase):
    def setUp(self):
        super().setUp()
        self._account()
        self.transport.add("m1", subject="Invoice question?", labels=("INBOX", "UNREAD", "CATEGORY_PERSONAL"))
        self.transport.add("m2", sender="News <bulk@list.example.test>", subject="Weekly digest",
                           labels=("INBOX", "UNREAD", "CATEGORY_PROMOTIONS"))
        self.transport.add("m3", sender="Avery Lane <avery@example.test>", subject="Re: Invoice question?",
                           labels=("SENT",), thread="m1")

    def test_search_builds_a_checked_query_and_returns_bounded_rows(self):
        flows = self.service()
        out = flows.search({"sender": "avery", "unread": True, "in_folder": "inbox"}, limit=5)
        self.assertEqual([m["id"] for m in out["messages"]], ["m1"])
        self.assertIn('from:"avery"', out["query"])
        self.assertIn("is:unread", out["query"])
        self.assertIn("-in:trash", out["query"])
        with self.assertRaises(ValueError):
            flows.search({"raw": "in:anywhere"})
        with self.assertRaises(ValueError):
            flows.search({"after": "yesterday"})
        with self.assertRaises(ValueError):
            flows.search({}, limit=5)

    def test_read_message_returns_body_and_falls_back_to_snippet_note(self):
        flows = self.service()
        row = flows.read_message("m1")
        self.assertEqual(row["body"], "Plain text body.")
        def broken(_ident):
            raise ValueError("oversized")
        self.transport.get_body_text = broken
        row = flows.read_message("m1")
        self.assertEqual(row["body"], "")
        self.assertIn("snippet", row["body_note"])

    def test_thread_and_summaries_and_classification(self):
        flows = self.service()
        thread = flows.thread("m1")
        self.assertEqual(thread["count"], 2)
        summary = flows.inbox_summary()
        self.assertEqual(summary["by_category"], {"personal": 1, "promotions": 1})
        unread = flows.important_unread()
        self.assertEqual(unread["messages"], [], "nothing is starred or important yet")
        judged = flows.classify_messages(["m1", "m2"])
        kinds = {r["id"]: r["classification"] for r in judged}
        self.assertEqual(kinds["m2"], "newsletter")
        self.assertIn("confidence", judged[0])
        self.assertIn("reason", judged[0])
        needs = flows.needs_reply()
        self.assertEqual([m["id"] for m in needs["messages"]], ["m1"], "a personal question needs a reply")

    def test_rule_suggestions_come_from_a_bounded_scan(self):
        self.transport.add("m4", sender="News <bulk@list.example.test>", subject="Daily digest",
                           labels=("INBOX", "CATEGORY_PROMOTIONS"))
        flows = self.service()
        out = flows.suggest_sender_rules()
        addresses = {s["address"]: s["suggestion"] for s in out["suggestions"]}
        self.assertEqual(addresses.get("bulk@list.example.test"), "blocklist")


class DraftsAndSend(WorkflowCase):
    def setUp(self):
        super().setUp()
        self._account()
        self.transport.add("m1", sender="Avery Lane <avery@example.test>", to="cj@example.test",
                           cc="casey@example.test", subject="Invoice question?")

    def test_new_draft_is_validated_and_editable(self):
        flows = self.service()
        draft = flows.compose("new", to=["pat@example.test"], subject="Hello", body="A first line.")
        self.assertEqual((draft["mode"], draft["revision"], draft["state"]), ("new", 1, "open"))
        with self.assertRaises(ValueError):
            flows.compose("new", to=["not-an-address"], subject="x", body="y")
        with self.assertRaises(ValueError):
            flows.compose("new", to=["pat@example.test"], subject="", body="y")
        edited = flows.edit_draft(draft["draft_id"], {"body": "A better line.", "cc": ["casey@example.test"]})
        self.assertEqual((edited["revision"], edited["body"], edited["cc"]), (2, "A better line.", ["casey@example.test"]))
        self.assertEqual(flows.list_drafts()[0]["draft_id"], draft["draft_id"])

    def test_reply_and_reply_all_thread_correctly(self):
        flows = self.service()
        reply = flows.compose("reply", source_message="m1", body="On it.")
        self.assertEqual(reply["to"], ["avery@example.test"])
        self.assertEqual(reply["subject"], "Re: Invoice question?")
        self.assertEqual(reply["thread_id"], "m1")
        self.assertIn("@mail.example.test", reply["source"]["message_id_header"])
        both = flows.compose("reply_all", source_message="m1", body="Everyone.")
        self.assertEqual(both["to"], ["avery@example.test", "casey@example.test"],
                         "reply-all keeps everyone but CJ's own address")
        raw = flows._raw_message(reply)
        import base64
        decoded = base64.urlsafe_b64decode(raw).decode()
        self.assertIn("In-Reply-To: <m1@mail.example.test>", decoded)
        self.assertIn("References: <m1@mail.example.test>", decoded)

    def test_send_needs_a_fresh_matching_preview_and_runs_once(self):
        flows = self.service()
        draft = flows.compose("reply", source_message="m1", body="Answered.")
        preview = flows.send_preview(draft["draft_id"])
        for key in ("account", "to", "subject", "body", "attachments", "thread_id", "mode", "expires", "digest"):
            self.assertIn(key, preview)
        done = flows.confirm_send(preview["account"], preview["preview_id"], preview["digest"], approval=cj_send(preview["preview_id"], preview["digest"]))
        self.assertEqual(done["status"], "sent")
        self.assertEqual(self.transport.sent, ["draft-1"])
        again = flows.confirm_send(preview["account"], preview["preview_id"], preview["digest"], approval=cj_send(preview["preview_id"], preview["digest"]))
        self.assertEqual(again["operation_id"], done["operation_id"], "confirmed once; a repeat returns the record")
        self.assertEqual(self.transport.sent, ["draft-1"], "nothing was sent twice")

    def test_changed_expired_or_wrong_account_confirmations_refuse(self):
        flows = self.service()
        draft = flows.compose("new", to=["pat@example.test"], subject="Hi", body="Line.")
        preview = flows.send_preview(draft["draft_id"])
        flows.edit_draft(draft["draft_id"], {"body": "Changed."})
        with self.assertRaises(ValueError):
            flows.confirm_send(preview["account"], preview["preview_id"], preview["digest"], approval=cj_send(preview["preview_id"], preview["digest"]))
        fresh = flows.send_preview(draft["draft_id"])
        with self.assertRaises(ValueError):
            flows.confirm_send(fresh["account"], fresh["preview_id"], "0" * 64, approval=cj_send(fresh["preview_id"], "0" * 64))
        self.now[0] += gmail_workflows.SEND_TTL + 1
        with self.assertRaises(ValueError):
            flows.confirm_send(fresh["account"], fresh["preview_id"], fresh["digest"], approval=cj_send(fresh["preview_id"], fresh["digest"]))
        final = flows.send_preview(draft["draft_id"])
        self.transport.account = "other@example.test"
        with self.assertRaises(ValueError):
            flows.confirm_send(final["account"], final["preview_id"], final["digest"], approval=cj_send(final["preview_id"], final["digest"]))
        self.assertEqual(self.transport.sent, [], "no refused confirmation reached the provider")

    def test_provider_failure_is_uncertain_never_retried_and_disconnect_refuses(self):
        flows = self.service()
        draft = flows.compose("new", to=["pat@example.test"], subject="Hi", body="Line.")
        preview = flows.send_preview(draft["draft_id"])
        self.transport.fail_send = TimeoutError("fixture timeout")
        out = flows.confirm_send(preview["account"], preview["preview_id"], preview["digest"], approval=cj_send(preview["preview_id"], preview["digest"]))
        self.assertEqual(out["status"], "send_uncertain")
        self.assertIn("Sent", out["note"])
        self.transport.fail_send = None
        repeat = flows.confirm_send(preview["account"], preview["preview_id"], preview["digest"], approval=cj_send(preview["preview_id"], preview["digest"]))
        self.assertEqual(repeat["status"], "send_uncertain", "an uncertain external send is never replayed")
        self.assertEqual(self.transport.sent, [])
        draft2 = flows.compose("new", to=["pat@example.test"], subject="Two", body="Line.")
        preview2 = flows.send_preview(draft2["draft_id"])
        self.transport.fail_identity = True
        with self.assertRaises(ValueError):
            flows.confirm_send(preview2["account"], preview2["preview_id"], preview2["digest"], approval=cj_send(preview2["preview_id"], preview2["digest"]))

    def test_cancellation_stops_reads(self):
        cancel = threading.Event()
        flows = self.access.service(cancel=cancel)
        self.addCleanup(flows.close)
        cancel.set()
        with self.assertRaises(ValueError):
            flows.search({"unread": True})


class ActionDispatch(WorkflowCase):
    """The triage proposal machinery must execute the chosen action, not Trash everything."""

    def setUp(self):
        super().setUp()
        self._account()
        self.transport.add("m1", sender="News <bulk@list.example.test>", subject="Weekly digest",
                           labels=("INBOX", "UNREAD", "CATEGORY_PROMOTIONS"))
        self.transport.add("m2", sender="Shop <shop@example.test>", subject="Your receipt",
                           labels=("INBOX", "CATEGORY_UPDATES"))
        self.transport.add("m3", sender="Spam <spam@example.test>", subject="Offer", labels=("SPAM",))

    def test_archive_label_and_read_state_execute_their_own_actions(self):
        flows = self.service()
        preview = flows.action_preview([{"id": "m1", "action": "archive"},
                                        {"id": "m2", "action": "label: JARVIS/Receipt"},
                                        {"id": "m3", "action": "trash"}])
        self.assertEqual(preview["affected_count"], 1, "only the trash entry counts as affected")
        out = flows.confirm_actions(preview["account"], preview["proposal_id"], preview["digest"],
                                    preview["ordered_ids"])
        by_id = {r["id"]: r for r in out["results"]}
        self.assertEqual(by_id["m1"]["status"], "archived")
        self.assertEqual(by_id["m2"]["status"], "labeled")
        self.assertEqual(by_id["m3"]["status"], "trashed")
        self.assertNotIn("INBOX", self.transport.messages["m1"]["labels"])
        self.assertIn("TRASH", self.transport.messages["m3"]["labels"])
        label_id = by_id["m2"]["label_id"]
        self.assertIn(label_id, self.transport.messages["m2"]["labels"])
        self.assertEqual([c for c in self.transport.calls if c[0] == "trash"], [("trash", "m3")],
                         "archive and label entries were never trashed")
        undone = flows.undo_actions(out["account"], out["operation_id"], out["proposal_digest"])
        by_id = {r["id"]: r for r in undone["results"]}
        self.assertEqual(by_id["m1"]["status"], "reverted")
        self.assertEqual(by_id["m2"]["status"], "reverted")
        self.assertEqual(by_id["m3"]["status"], "untrashed")
        self.assertIn("INBOX", self.transport.messages["m1"]["labels"])
        self.assertNotIn(label_id, self.transport.messages["m2"]["labels"])

    def test_mark_read_and_unread_round_trip(self):
        flows = self.service()
        preview = flows.action_preview([{"id": "m1", "action": "mark_read"}])
        out = flows.confirm_actions(preview["account"], preview["proposal_id"], preview["digest"], preview["ordered_ids"])
        self.assertEqual(out["results"][0]["status"], "marked_read")
        self.assertNotIn("UNREAD", self.transport.messages["m1"]["labels"])
        undone = flows.undo_actions(out["account"], out["operation_id"], out["proposal_digest"])
        self.assertEqual(undone["results"][0]["status"], "reverted")
        self.assertIn("UNREAD", self.transport.messages["m1"]["labels"])

    def test_changed_batch_invalidates_confirmation(self):
        flows = self.service()
        preview = flows.action_preview([{"id": "m1", "action": "archive"}])
        self.transport.messages["m1"]["labels"].append("STARRED")
        with self.assertRaises(ValueError):
            flows.confirm_actions(preview["account"], preview["proposal_id"], preview["digest"], preview["ordered_ids"])
        self.assertIn("INBOX", self.transport.messages["m1"]["labels"], "nothing changed")

    def test_actions_without_modify_support_preview_but_refuse_confirmation(self):
        # simulate an older transport without modify by hiding the method
        class Legacy:
            def __init__(self, inner):
                self.__dict__["inner"] = inner

            def __getattr__(self, name):
                if name == "modify":
                    raise AttributeError(name)
                return getattr(self.__dict__["inner"], name)
        legacy = Legacy(self.transport)
        self.assertFalse(hasattr(legacy, "modify"))
        triage = gmail_triage.Triage(legacy, journal_path=str(Path(self.home) / "legacy-fixture.sqlite"))
        self.addCleanup(triage.close)
        preview = triage.get_preview(["m1"], {"m1": "archive"})
        with self.assertRaises(ValueError):
            triage.trash_confirmed(preview["account"], preview["proposal_id"], preview["digest"],
                                   preview["ordered_ids"])
        self.assertIn("INBOX", self.transport.messages["m1"]["labels"], "nothing changed")


class UncertainReconciliation(WorkflowCase):
    def test_uncertain_actions_reconcile_from_labels_on_reconfirm(self):
        self._account()
        self.transport.add("m1", labels=("INBOX", "UNREAD"))
        flows = self.service()
        preview = flows.action_preview([{"id": "m1", "action": "archive"}])
        original_modify = self.transport.modify

        def half_applied(ident, add=(), remove=()):
            original_modify(ident, add, remove)
            raise TimeoutError("fixture: outcome uncertain after dispatch")
        self.transport.modify = half_applied
        out = flows.confirm_actions(preview["account"], preview["proposal_id"], preview["digest"], preview["ordered_ids"])
        self.assertEqual(out["results"][0]["status"], "uncertain")
        self.transport.modify = original_modify
        again = flows.confirm_actions(preview["account"], preview["proposal_id"], preview["digest"], preview["ordered_ids"])
        self.assertEqual(again["results"][0]["status"], "archived_reconciled",
                         "a crash or timeout after dispatch reconciles read-only")


if __name__ == "__main__":
    unittest.main()
