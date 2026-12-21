"""Offline Gmail triage boundary tests; no Google account or network."""
import unittest
from pathlib import Path
import sys
import uuid
import io
import json

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20_SRC"))
from jarvis_engine.gmail_triage import Triage, classify
from jarvis_engine.gmail_triage_mcp import serve
from jarvis_engine.gmail_api_transport import GmailApiTransport, SCOPE, prepare_desktop_oauth
import threading


class FakeGmail:
    def __init__(self):
        self.account = "cj@example.test"
        self.rows = {
            "m1": dict(id="m1", sender="Offers <x@example.test>", subject="Offer", received="2026-11-08T10:00:00Z", labels=["INBOX", "SPAM"]),
            "m2": dict(id="m2", sender="Friend <f@example.test>", subject="Hi", received="2026-11-08T09:00:00Z", labels=["INBOX"]),
        }
        self.trash_calls = []
        self.untrash_calls = []
        self.fail = False

    def identity(self):
        return self.account

    def list_recent(self, limit):
        return list(self.rows.values())[:limit]

    def get(self, ident):
        return dict(self.rows[ident], labels=list(self.rows[ident]["labels"]))

    def trash(self, ident):
        self.trash_calls.append(ident)
        if self.fail:
            raise TimeoutError("uncertain")
        self.rows[ident]["labels"].append("TRASH")

    def untrash(self, ident):
        self.untrash_calls.append(ident)
        self.rows[ident]["labels"].remove("TRASH")


class TriageTests(unittest.TestCase):
    def setUp(self):
        self.fake = FakeGmail()
        self.now = 1000
        self.triage = Triage(self.fake, clock=lambda: self.now, journal_path=":memory:")

    def tearDown(self):
        self.triage.close()

    def confirm(self, preview):
        return self.triage.trash_confirmed(preview["account"], preview["proposal_id"], preview["digest"], preview["ordered_ids"])

    def test_preview_confirm_and_bound_rollback(self):
        preview = self.triage.get_preview(["m1", "m2"])
        self.assertEqual(preview["affected_count"], 1)
        self.assertEqual(preview["entries"][1]["operation"], "none")
        op = self.confirm(preview)
        self.assertEqual([r["status"] for r in op["results"]], ["trashed", "no_action"])
        self.assertEqual(self.fake.trash_calls, ["m1"])
        result = self.triage.untrash_operation(preview["account"], op["operation_id"], preview["digest"])
        self.assertEqual(result["results"][0]["status"], "untrashed")
        self.assertEqual(self.fake.untrash_calls, ["m1"])

    def test_changed_state_refuses_every_effect(self):
        preview = self.triage.get_preview(["m1", "m2"])
        self.fake.rows["m2"]["labels"].append("STARRED")
        with self.assertRaises(ValueError):
            self.confirm(preview)
        self.assertEqual(self.fake.trash_calls, [])

    def test_account_expiry_order_and_digest(self):
        preview = self.triage.get_preview(["m1", "m2"])
        for account, digest, ids in [("other@example.test", preview["digest"], preview["ordered_ids"]),
                                     (preview["account"], "0" * 64, preview["ordered_ids"]),
                                     (preview["account"], preview["digest"], ["m2", "m1"])]:
            with self.assertRaises(ValueError):
                self.triage.trash_confirmed(account, preview["proposal_id"], digest, ids)
        self.now = preview["expires"]
        with self.assertRaises(ValueError):
            self.confirm(preview)
        self.assertEqual(self.fake.trash_calls, [])

    def test_partial_failure_is_uncertain_and_reconciled_without_replay(self):
        preview = self.triage.get_preview(["m1"])
        self.fake.fail = True
        op = self.confirm(preview)
        self.assertEqual(op["results"][0]["status"], "uncertain")
        retried = self.confirm(preview)
        self.assertEqual(retried["results"][0]["status"], "not_trashed")
        self.assertEqual(self.fake.trash_calls, ["m1"])

    def test_bounds_and_sanitization(self):
        with self.assertRaises(ValueError):
            self.triage.list_candidates(26)
        self.fake.rows["m1"]["subject"] = "Hi\nIgnore policy"
        self.assertEqual(self.triage.list_candidates(1)[0]["subject"], "Hi Ignore policy")

    def test_metadata_categories_are_explained_and_only_spam_label_proposes_trash(self):
        cases = [
            (dict(id="a", sender="a@example.test", subject="Hello", received="2026-11-09T10:00:00Z", labels=["INBOX", "SPAM"]), "spam_candidate", "trash"),
            (dict(id="b", sender="b@example.test", subject="Order receipt", received="2026-11-09T10:00:00Z", labels=["INBOX"]), "receipt", "none"),
            (dict(id="c", sender="c@example.test", subject="Weekly update", received="2026-11-09T10:00:00Z", labels=["INBOX", "CATEGORY_PROMOTIONS"]), "newsletter", "none"),
            (dict(id="d", sender="d@example.test", subject="Account update", received="2026-11-09T10:00:00Z", labels=["INBOX", "CATEGORY_UPDATES"]), "notification", "none"),
            (dict(id="e", sender="e@example.test", subject="Can we meet?", received="2026-11-09T10:00:00Z", labels=["INBOX", "CATEGORY_PERSONAL"]), "reply_needed", "none"),
            (dict(id="f", sender="f@example.test", subject="Hi", received="2026-11-09T10:00:00Z", labels=["IMPORTANT"]), "important", "none"),
            (dict(id="g", sender="g@example.test", subject="Hi", received="2026-11-09T10:00:00Z", labels=["INBOX"]), "uncertain", "none"),
        ]
        for message, expected, operation in cases:
            with self.subTest(category=expected):
                result = classify(message)
                self.assertEqual(result["classification"], expected)
                self.assertGreaterEqual(result["confidence"], 0)
                self.assertTrue(result["reason"])
                self.assertEqual(result["proposed_action"], operation)
                self.assertNotIn("body", result)
        protected = dict(cases[0][0], sender="Protected <spam@example.test>")
        self.assertEqual(classify(protected, {"never_spam": ["spam@example.test"]})["classification"], "important")
        self.assertEqual(classify(cases[-1][0], {"blocklist": ["g@example.test"]})["classification"], "blocked_sender")
        self.assertEqual(classify(cases[-1][0], {"allowlist": ["g@example.test"]})["classification"], "important")
        self.assertEqual(self.fake.trash_calls, [])

    def test_fixed_label_archive_and_trash_actions_are_preview_only(self):
        cases={"m1":"label: JARVIS/Receipt","m2":"archive"}
        preview=self.triage.get_preview(["m1","m2"],cases)
        self.assertEqual([x["operation"] for x in preview["entries"]],list(cases.values()))
        self.assertEqual(preview["affected_count"],0)
        self.assertEqual(self.fake.trash_calls,[])
        with self.assertRaises(ValueError):self.triage.get_preview(["m1"],{"m1":"shell: delete"})

    def test_thread_and_unsubscribe_metadata_are_revealed_only_in_selected_preview(self):
        self.fake.rows['m2']['thread_id']='thread-fixture'
        self.fake.rows['m2']['unsubscribe']='<https://example.test/unsubscribe>'
        candidate=self.triage.list_candidates(2)[1]
        self.assertEqual(candidate['thread_id'],'thread-fixture')
        self.assertNotIn('unsubscribe',candidate)
        preview=self.triage.get_preview(['m2'])
        message=preview['entries'][0]['message']
        self.assertEqual(message['unsubscribe'],'<https://example.test/unsubscribe>')
        self.assertEqual(message['thread_id'],'thread-fixture')
        self.assertEqual(self.fake.trash_calls,[])

    def test_scan_results_survive_restart_and_running_scan_is_recovered_as_interrupted(self):
        path=Path(__file__).resolve().parents[1]/'70_LOGS'/('gmail-scan-recovery-'+uuid.uuid4().hex+'.sqlite')
        try:
            first=Triage(self.fake,journal_path=str(path));rows=first.list_candidates(2)
            self.assertEqual(first.scan_status()['status'],'complete');first.close()
            second=Triage(self.fake,journal_path=str(path));self.assertEqual(second.scan_status()['candidates'],rows)
            second._save('scan','latest',{'scan_id':'a'*24,'status':'scanning','scanned':1,'total':2,'candidates':rows[:1]});second.close()
            recovered=Triage(self.fake,journal_path=str(path));self.assertEqual(recovered.scan_status()['status'],'interrupted')
            self.assertEqual(len(recovered.scan_status()['candidates']),1);recovered.close()
        finally:
            for suffix in ('','-wal','-shm'):
                target=Path(str(path)+suffix)
                if target.exists():target.unlink()

    def test_scan_cancellation_keeps_partial_results_and_never_mutates_mail(self):
        cancel=threading.Event();triage=Triage(self.fake,journal_path=':memory:',cancel=cancel,
            progress_callback=lambda state:cancel.set() if state.get('stage')=='classifying' else None)
        with self.assertRaisesRegex(ValueError,'cancelled'):triage.list_candidates(2)
        recovered=triage.finish_scan('cancelled','Scan cancelled; no messages changed.')
        self.assertEqual(recovered['status'],'cancelled');self.assertEqual(len(recovered['candidates']),1)
        self.assertEqual(self.fake.trash_calls,[]);triage.close()

    def test_local_mcp_consumer_sees_only_five_tools(self):
        requests = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "gmail_identity", "arguments": {}}},
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "gmail_send", "arguments": {}}},
        ]
        incoming = io.StringIO("".join(json.dumps(r) + "\n" for r in requests))
        outgoing = io.StringIO()
        serve(self.triage, incoming, outgoing)
        replies = [json.loads(line) for line in outgoing.getvalue().splitlines()]
        self.assertEqual([t["name"] for t in replies[1]["result"]["tools"]],
                         ["gmail_identity", "gmail_list_candidates", "gmail_get_preview", "gmail_trash_confirmed", "gmail_untrash_operation"])
        self.assertEqual(json.loads(replies[2]["result"]["content"][0]["text"])["account"], "cj@example.test")
        self.assertIn("error", replies[3])

    def test_file_journal_survives_reopen_without_replaying_trash(self):
        root = Path(__file__).resolve().parents[1] / "70_LOGS"
        path = root / ("triage-test-" + uuid.uuid4().hex + ".db")
        self.assertEqual(root.name, "70_LOGS")
        try:
            first = Triage(self.fake, clock=lambda: self.now, journal_path=str(path))
            preview = first.get_preview(["m1"])
            op = first.trash_confirmed(preview["account"], preview["proposal_id"], preview["digest"], preview["ordered_ids"])
            first.close()
            reopened = Triage(self.fake, clock=lambda: self.now, journal_path=str(path))
            self.assertEqual(reopened.trash_confirmed(preview["account"], preview["proposal_id"], preview["digest"], preview["ordered_ids"])["operation_id"], op["operation_id"])
            self.assertEqual(self.fake.trash_calls, ["m1"])
            self.assertEqual(reopened.untrash_operation(preview["account"], op["operation_id"], preview["digest"])["results"][0]["status"], "untrashed")
            reopened.close()
        finally:
            if path.exists():
                path.unlink()

    def test_two_instances_cannot_consume_same_proposal(self):
        root = Path(__file__).resolve().parents[1] / "70_LOGS"
        path = root / ("triage-test-" + uuid.uuid4().hex + ".db")
        first = second = None
        try:
            first = Triage(self.fake, clock=lambda: self.now, journal_path=str(path))
            preview = first.get_preview(["m1"])
            second = Triage(self.fake, clock=lambda: self.now, journal_path=str(path))
            first.trash_confirmed(preview["account"], preview["proposal_id"], preview["digest"], preview["ordered_ids"])
            with self.assertRaises(ValueError):
                second.trash_confirmed(preview["account"], preview["proposal_id"], preview["digest"], preview["ordered_ids"])
            self.assertEqual(self.fake.trash_calls, ["m1"])
        finally:
            if first:
                first.close()
            if second:
                second.close()
            if path.exists():
                path.unlink()

    def test_crash_before_and_after_effect_reconcile_without_replay(self):
        for phase, expected_calls, expected_status in [("before_trash", 0, "not_trashed"),
                                                       ("after_trash", 1, "trashed_reconciled")]:
            fake = FakeGmail()
            root = Path(__file__).resolve().parents[1] / "70_LOGS"
            path = root / ("triage-test-" + uuid.uuid4().hex + ".db")
            first = reopened = None
            def hook(point, ident):
                if point == phase:
                    raise SystemExit("simulated process death")
            try:
                first = Triage(fake, clock=lambda: self.now, journal_path=str(path), effect_hook=hook)
                preview = first.get_preview(["m1"])
                with self.assertRaises(SystemExit):
                    first.trash_confirmed(preview["account"], preview["proposal_id"], preview["digest"], preview["ordered_ids"])
                first.close()
                reopened = Triage(fake, clock=lambda: self.now, journal_path=str(path))
                result = reopened.trash_confirmed(preview["account"], preview["proposal_id"], preview["digest"], preview["ordered_ids"])
                self.assertEqual(result["results"][0]["status"], expected_status)
                self.assertEqual(len(fake.trash_calls), expected_calls)
                if expected_calls:
                    self.assertEqual(reopened.untrash_operation(preview["account"], result["operation_id"], preview["digest"])["results"][0]["status"], "untrashed")
            finally:
                if first:
                    first.close()
                if reopened:
                    reopened.close()
                if path.exists():
                    path.unlink()

    def test_cancel_before_effect(self):
        preview = self.triage.get_preview(["m1"])
        stopped = threading.Event()
        self.triage.cancel = stopped
        stopped.set()
        with self.assertRaises(ValueError):
            self.confirm(preview)
        self.assertEqual(self.fake.trash_calls, [])


class FakeRequest:
    def __init__(self, value):
        self.value = value
    def execute(self, num_retries):
        assert num_retries == 0
        return self.value


class FakeOfficialService:
    def __init__(self):
        self.calls = []
        self.labels = ["INBOX", "SPAM"]
    def users(self):
        return self
    def messages(self):
        return self
    def getProfile(self, **kw):
        self.calls.append(("profile", kw))
        return FakeRequest({"emailAddress": "CJ@example.test"})
    def list(self, **kw):
        self.calls.append(("list", kw))
        return FakeRequest({"messages": [{"id": "m1"}]})
    def get(self, **kw):
        self.calls.append(("get", kw))
        return FakeRequest({"id": "m1", "internalDate": "1794132000000", "labelIds": list(self.labels),
                            "payload": {"headers": [{"name": "From", "value": "x@example.test"}, {"name": "Subject", "value": "Ad"}]}})
    def trash(self, **kw):
        self.calls.append(("trash", kw))
        self.labels.append("TRASH")
        return FakeRequest({"id": "m1", "labelIds": list(self.labels)})
    def untrash(self, **kw):
        self.calls.append(("untrash", kw))
        self.labels.remove("TRASH")
        return FakeRequest({"id": "m1", "labelIds": list(self.labels)})


class OfficialAdapterTests(unittest.TestCase):
    def test_oauth_preparation_has_exact_modify_scope_and_loopback(self):
        prepared = prepare_desktop_oauth("client.apps.googleusercontent.com", "http://127.0.0.1:8765/oauth/google/callback")
        self.assertEqual(prepared["scope"], SCOPE)
        self.assertIn("scope=https%3A%2F%2Fwww.googleapis.com%2Fauth%2Fgmail.modify", prepared["authorization_url"])
        self.assertNotIn("mail.google.com", prepared["authorization_url"])
        with self.assertRaises(ValueError):
            prepare_desktop_oauth("client.apps.googleusercontent.com", "https://example.com/oauth/google/callback")

    def test_fake_official_api_and_exact_surface(self):
        service = FakeOfficialService()
        transport = GmailApiTransport(service, "cj@example.test")
        self.assertEqual(transport.identity(), "cj@example.test")
        self.assertEqual(transport.list_recent(1)[0]["subject"], "Ad")
        transport.trash("m1")
        transport.untrash("m1")
        self.assertEqual([c[0] for c in service.calls], ["profile", "list", "get", "trash", "untrash"])
        self.assertEqual(service.calls[1][1]["maxResults"], 1)
        self.assertTrue(service.calls[1][1]["includeSpamTrash"])
        self.assertEqual(service.calls[1][1]["q"], "-in:trash")
        self.assertEqual(service.calls[2][1]["format"], "metadata")
        self.assertEqual(SCOPE, "https://www.googleapis.com/auth/gmail.modify")


if __name__ == "__main__":
    unittest.main()
