"""The grantable gmail tool (D49 catalog + slice 1): scope checks, per-op enforcement, exact
disconnected reasons, bounded reads, and propose-only batches that wait for CJ in Gmail Review.
Everything runs on fakes; no network, no real Gmail, no mutation without CJ."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import forbid_network_and_spawn, temp_home  # noqa: E402
from test_gmail_workflows import FakeTransport, MemoryCredentials  # noqa: E402
from test_agents import agent_cfg  # noqa: E402
from jarvis_engine import (accounts, actionlog, agents, availability, config, db, gmail_oauth,  # noqa: E402
                           gmail_workflows, grants)
from jarvis_engine.gmail_api_transport import SCOPE  # noqa: E402


class Reply:
    def __init__(self, text, ok=True, reason="ok"):
        self.ok, self.text, self.reason, self.provider, self.model = ok, text, reason, "ollama", "fake"


class Script:
    def __init__(self, replies):
        self.replies, self.prompts = list(replies), []

    def __call__(self, lane, prompt, **kw):
        self.prompts.append((prompt, kw))
        return Reply(self.replies.pop(0)) if self.replies else Reply("done")



def stand_in_classify(testcase):
    """v1.1.22 item 2a (D117): label / archive / mark_spam take only ids a classify step of the SAME run flagged.
    Tests about OTHER mechanics (journal, caps, undo, crash recovery, taint, claims) use this explicit stand-in for
    that classify step: every message the run has read counts as flagged. The flagged rule itself, the AI judge and
    the circuit breaker are tested in test_v1122_fixround.py without it."""
    from unittest import mock as _mock
    from jarvis_engine import agent_tools
    real = agent_tools.gmail

    def gmail(ctx, agent, scope, args):
        if isinstance(args, dict) and args.get("op") in agent_tools.SPAM_CHANGE_OPS + ("propose",):
            ctx.mail_flagged |= set(ctx.mail_ids)
        return real(ctx, agent, scope, args)
    patcher = _mock.patch.object(agent_tools, "gmail", gmail)
    patcher.start()
    testcase.addCleanup(patcher.stop)


class Case(unittest.TestCase):
    def setUp(self):
        self._iso = forbid_network_and_spawn()
        self._iso.__enter__()
        self.addCleanup(self._iso.__exit__, None, None, None)
        h = temp_home()
        self.base, self.home, self.vols = h.__enter__()
        self.addCleanup(h.__exit__, None, None, None)
        self.store = db.Store(self.home, self.base, self.vols)
        self.conn = self.store.open()
        self.addCleanup(self.conn.close)
        self.log = actionlog.ActionLog(self.conn, ["jarvis"])
        self.ah = agents.Home(self.home, self.base, self.vols)
        agents.create(self.conn, self.log, self.ah, {"name": "spamfilter", "purpose": "Sorts CJ's email"}, "cj_gui")
        grants.give(self.conn, self.log, "spamfilter", "use_ai", {}, "cj_gui")
        self.backend = MemoryCredentials()
        self.vault = gmail_oauth.GmailVault(self.backend)
        self.transport = FakeTransport()
        self.access = gmail_workflows.GmailAccess(self.home, self.base, self.vols, vault=self.vault,
                                                  transport_factory=lambda _a, _c: self.transport)
        self.ctx = grants.Context(conn=self.conn, log=self.log, actor="core", home=self.home,
                                  allowed_base=self.base, resolver=self.vols, gmail=self.access)

    def connect_account(self):
        ident = accounts.save(self.conn, self.log, {
            "id": None, "label": "CJ Gmail", "client_id": "fixture.apps.googleusercontent.com",
            "permissions": {k: k == "read" for k in accounts.SCOPES}, "revision": 0}, "cj_gui")
        self.conn.execute("UPDATE connected_account SET status='connected' WHERE id=?", (ident,))
        availability._put(self.conn, "gmail_account_emails", json.dumps({ident: self.transport.account}))
        self.conn.commit()
        self.vault.set_client_secret(ident, "client-secret-fixture")
        self.vault.put(ident, {"access_token": "access-fixture", "refresh_token": "refresh-fixture",
                               "scope": SCOPE, "expires_at": 9999999999})
        return ident

    def give(self, ops, account=None):
        scope = {"ops": ops}
        if account:
            scope["account"] = account
        grants.give(self.conn, self.log, "spamfilter", "gmail", scope, "cj_gui")

    def use(self, args):
        return grants.use(self.ctx, "spamfilter", "gmail", args)


class ScopeAndPermission(Case):
    def test_scope_is_validated_and_normalized(self):
        self.assertEqual(grants.clean_scope("gmail", {"ops": ["scan", "status", "scan"]}),
                         None if False else {"ops": ["scan", "status"]})
        for bad in ({"ops": []}, {"ops": ["delete_all"]}, {"ops": "scan"}, {"ops": ["scan"], "account": "nope"},
                    {"ops": ["scan"], "extra": 1}):
            with self.subTest(bad=str(bad)[:40]):
                with self.assertRaises(grants.GrantRefused):
                    grants.clean_scope("gmail", bad)
        account = "a" * 32
        self.assertEqual(grants.clean_scope("gmail", {"ops": ["status"], "account": account}),
                         {"ops": ["status"], "account": account})

    def test_without_a_grant_or_outside_its_ops_nothing_runs(self):
        out = self.use({"op": "status"})
        self.assertEqual((out["ok"], out["why"]), (False, "no_grant"))
        self.give(["status", "search"])
        out = self.use({"op": "propose", "entries": []})
        self.assertEqual((out["ok"], out["why"]), (False, "outside_scope"))
        out = self.use({"op": "empty_trash"})
        self.assertEqual((out["ok"], out["why"]), (False, "bad_op"))
        self.assertEqual(self.transport.calls, [], "no refused use reached the transport")

    def test_unwired_gmail_fails_closed(self):
        self.ctx.gmail = None
        self.give(["status"])
        out = self.use({"op": "status"})
        self.assertEqual((out["ok"], out["why"]), (False, "not_wired"))


class DisconnectedAgent(Case):
    def test_the_agent_learns_the_exact_reason_not_a_generic_refusal(self):
        self.give(["status", "search"])
        out = self.use({"op": "status"})
        self.assertTrue(out["ok"])
        self.assertIn("Accounts & Connectors", out["result"]["gmail"]["reason"])
        out = self.use({"op": "search", "filters": {"unread": True}})
        self.assertTrue(out["ok"])
        self.assertTrue(out["result"]["gmail_unavailable"])
        self.assertEqual(out["result"]["state"], "no_account")
        self.assertIn("Connect Gmail", out["result"]["reason"])


class ConnectedAgent(Case):
    def setUp(self):
        super().setUp()
        self.connect_account()
        self.transport.add("m1", subject="Lunch plans?", labels=("INBOX", "UNREAD", "CATEGORY_PERSONAL"))
        self.transport.add("m2", sender="News <bulk@list.example.test>", subject="Weekly digest",
                           labels=("INBOX", "UNREAD", "CATEGORY_PROMOTIONS"))
        self.transport.add("m3", sender="Spam <spam@example.test>", subject="Offer", labels=("SPAM",))

    def test_reads_and_scan_are_bounded_and_tagged_sensitive(self):
        self.give(["search", "read", "classify", "scan"])
        out = self.use({"op": "search", "filters": {"unread": True, "in_folder": "inbox"}, "limit": 5})
        self.assertTrue(out["ok"])
        self.assertEqual({m["id"] for m in out["result"]["messages"]}, {"m1", "m2"})
        self.assertIn("sensitive", self.ctx.tagged, "what the run read is tagged private")
        out = self.use({"op": "read", "id": "m1"})
        # v1.1.20 s3 item 1 (policy change): the model gets a labelled excerpt, never the full body
        self.assertEqual(out["result"]["excerpt"], "Plain text body.")
        self.assertNotIn("body", out["result"])
        out = self.use({"op": "classify", "ids": ["m2", "m3"]})
        kinds = {r["id"]: r["classification"] for r in out["result"]["messages"]}
        self.assertEqual(kinds, {"m2": "newsletter", "m3": "spam_candidate"})
        out = self.use({"op": "scan", "limit": 5})
        self.assertTrue(out["ok"])
        spam = [c for c in out["result"]["candidates"] if c["id"] == "m3"][0]
        self.assertEqual((spam["classification"], spam["proposed_action"]), ("spam_candidate", "trash"))
        out = self.use({"op": "scan", "limit": 999})
        self.assertEqual(out["result"]["error"], "scan limit must be 1 to 25")

    def test_propose_creates_a_durable_preview_and_a_card_but_changes_nothing(self):
        self.give(["scan", "propose"])
        out = self.use({"op": "propose", "entries": [{"id": "m3", "action": "trash"},
                                                     {"id": "m2", "action": "label: JARVIS/Newsletter"}]})
        self.assertTrue(out["ok"])
        result = out["result"]
        self.assertEqual((result["message_count"], result["affected_count"]), (2, 1))
        self.assertIn("CJ must confirm", result["note"])
        self.assertEqual([c for c in self.transport.calls if c[0] in ("trash", "modify")], [],
                         "the agent executed nothing")
        card = self.conn.execute("SELECT agent, kind, title, state FROM agent_card WHERE id=?",
                                 (result["card"],)).fetchone()
        self.assertEqual(tuple(card), ("spamfilter", "approval", "Gmail changes proposed by spamfilter", "open"))
        svc = self.access.service()
        try:
            self.assertIn(result["proposal_id"], svc.triage.proposals,
                          "the proposal is durable in the account journal, where Gmail Review loads it")
        finally:
            svc.close()
        bad = self.use({"op": "propose", "entries": [{"id": "m3", "action": "delete_forever"}]})
        self.assertTrue(bad["ok"])
        self.assertIn("supported fixed Gmail preview action", bad["result"]["error"])

    def test_full_spam_filter_run_scans_proposes_and_reports(self):
        self.give(["scan", "propose"])

        class E:
            cfg = config.load(agent_cfg())
        script = Script(['TOOL {"tool": "gmail", "args": {"op": "scan", "limit": 5}}',
                         'TOOL {"tool": "gmail", "args": {"op": "propose", "entries": [{"id": "m3", "action": "trash"}]}}',
                         "I scanned 3 messages. One (Offer, from spam@example.test) is a spam candidate; "
                         "I proposed moving it to Trash. Review and confirm it in Gmail Review."])
        out = agents.run(self.conn, self.log, self.ah, "spamfilter", "Check my inbox for spam",
                         E(), "core", call=script, tools=self.ctx)
        self.assertFalse(out["ok"])
        self.assertIn("fixed spam sweep", out["reason"])
        self.assertIn("spam_candidate", script.prompts[1][0])
        self.assertEqual([c for c in self.transport.calls if c[0] in ("trash", "modify")], [],
                         "no mutation during the whole run")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM agent_card WHERE agent='spamfilter'").fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
