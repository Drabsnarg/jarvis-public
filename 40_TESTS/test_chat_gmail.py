"""Gmail through Jarvis Chat: status facts, the bounded tool loop, send/action confirmation cards,
and the trust boundary (CJ's click, never model text, executes a previewed change). All on fakes."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import FakeKeyBackend, forbid_network_and_spawn, temp_home  # noqa: E402
from runtime_support import FakeClock  # noqa: E402
from test_gmail_workflows import FakeTransport, MemoryCredentials  # noqa: E402
from test_sphere_grants import tiny_registry  # noqa: E402
from jarvis_engine import (accounts, actionlog, availability, chat, config, core, db, gmail_oauth,  # noqa: E402
                           gmail_workflows, local, pause, wrapper)
from jarvis_engine.gmail_api_transport import SCOPE  # noqa: E402
from jarvis_engine.keystore import KeyStore  # noqa: E402


class ScriptedLocal:
    """A fake local model that answers from a script, one reply per call."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []

    def __call__(self, url, headers, body, timeout, stream=False):
        payload = json.loads(body)
        self.calls.append((url, payload))
        text = self.replies.pop(0) if self.replies else "(script exhausted)"
        data = json.dumps({"message": {"role": "assistant", "content": text}, "done": True,
                           "prompt_eval_count": 7, "eval_count": 9}).encode()
        return (200, iter([data])) if stream else (200, data)


class ChatGmailCase(unittest.TestCase):
    def setUp(self):
        self._iso = forbid_network_and_spawn()
        self._iso.__enter__()
        self.addCleanup(self._iso.__exit__, None, None, None)
        h = temp_home()
        self.base, self.home, self.vols = h.__enter__()
        self.addCleanup(h.__exit__, None, None, None)
        self.store = db.Store(self.home, self.base, self.vols)
        self.backend = MemoryCredentials()
        self.vault = gmail_oauth.GmailVault(self.backend)
        self.transport = FakeTransport()
        self.now = [5000.0]
        self.access = gmail_workflows.GmailAccess(
            self.home, self.base, self.vols, vault=self.vault,
            transport_factory=lambda _aid, _cid: self.transport, clock=lambda: self.now[0])

    def start_core(self, replies):
        self.fake = ScriptedLocal(replies)
        engine = wrapper.Engine(config.load(), self.store, pause.PauseSwitch(self.store),
                                KeyStore(FakeKeyBackend({})), transport=lambda *a: (500, b""),
                                runner=lambda *a: (1, ""), local_transport=self.fake)
        self.c = core.Core(self.home, tiny_registry(), allowed_base=self.base, resolver=self.vols,
                           clock=FakeClock(), cfg=config.load(), grace_s=1.0, jobs={},
                           models_engine=engine, gmail=self.access)
        self.c.start()
        self.addCleanup(self.c.shutdown)
        self.log = actionlog.ActionLog(self.c.conn, ())
        local.switch(self.c.conn, self.log, True, "cj_cli")

    def connect_account(self):
        with self.store.connect() as conn:
            ident = accounts.save(conn, actionlog.ActionLog(conn, ()), {
                "id": None, "label": "CJ Gmail", "client_id": "fixture.apps.googleusercontent.com",
                "permissions": {k: k == "read" for k in accounts.SCOPES}, "revision": 0}, "cj_gui")
            conn.execute("UPDATE connected_account SET status='connected' WHERE id=?", (ident,))
            availability._put(conn, "gmail_account_emails", json.dumps({ident: self.transport.account}))
        self.vault.set_client_secret(ident, "client-secret-fixture")
        self.vault.put(ident, {"access_token": "access-fixture", "refresh_token": "refresh-fixture",
                               "scope": SCOPE, "expires_at": 9999999999})
        return ident

    def ask(self, text):
        mid = chat.send(self.c.conn, self.log, text, "cj_gui", origin=None)
        self.c.tick()
        self.assertTrue(self.c.settle(20))
        return mid, chat.history(self.c.conn)[-1]

    def ask_dashboard(self, text):
        """v1.1.19: the dashboard answers the Daily Brief when it is sent (POST /api/chat "send")."""
        from jarvis_gui import runtime
        view = runtime.RuntimeView(self.home, self.base, self.vols, reg=tiny_registry(), cfg=config.load())
        view._brief_gmail_access = self.access
        self.addCleanup(view.close)
        made = view.chat_action({"action": "send", "text": text})
        self.c.tick()
        self.assertTrue(self.c.settle(20))
        return made["id"], chat.history(self.c.conn)[-1]


class DisconnectedChat(ChatGmailCase):
    def test_daily_brief_is_local_and_degraded_without_a_model_or_gmail(self):
        self.start_core([])
        _, reply = self.ask_dashboard("/brief")
        self.assertEqual(reply["state"], "done")
        self.assertIn("Daily Operations Brief", reply["text"])
        self.assertIn("Gmail:", reply["text"])
        self.assertIn("Today's Calendar:", reply["text"])
        self.assertIn("Source states:", reply["text"])
        self.assertEqual(self.fake.calls, [], "the brief must not send private facts to a model")

    def test_chat_names_the_exact_reason_and_offers_no_gmail_tools(self):
        self.start_core(["I can't reach your email yet."])
        _, reply = self.ask("Any new email?")
        self.assertEqual(reply["state"], "done")
        system = self.fake.calls[0][1]["messages"][0]["content"]
        self.assertIn("gmail: No Google account is set up yet.", system)
        self.assertIn("Accounts & Connectors", system)
        self.assertNotIn("gmail_search", system, "no Gmail tools are offered while disconnected")


class ConnectedReads(ChatGmailCase):
    def test_daily_brief_reads_connected_gmail_without_model_or_mutation(self):
        self.connect_account()
        self.transport.add("brief-message",subject="Important question?",labels=("INBOX","UNREAD","IMPORTANT","CATEGORY_PERSONAL"))
        self.start_core([])
        _,reply=self.ask_dashboard("daily brief")
        self.assertEqual(reply["state"],"done")
        self.assertIn("Important question?",reply["text"])
        self.assertIn("Gmail: connected",reply["text"])
        self.assertEqual(self.fake.calls,[])
        self.assertFalse(any(call[0] in ("modify","trash","send_draft","create_draft") for call in self.transport.calls))

    def test_tool_loop_searches_and_answers_from_results(self):
        self.connect_account()
        self.transport.add("m1", subject="Lunch plans?", labels=("INBOX", "UNREAD", "CATEGORY_PERSONAL"))
        self.start_core(['TOOL {"tool": "gmail_search", "args": {"unread": true, "in_folder": "inbox"}}',
                         "One unread message from Avery Lane about lunch plans."])
        mid, reply = self.ask("What's unread?")
        self.assertEqual((reply["state"], reply["reply_to"]), ("done", mid))
        self.assertEqual(reply["text"], "One unread message from Avery Lane about lunch plans.")
        system = self.fake.calls[0][1]["messages"][0]["content"]
        self.assertIn("gmail_search", system, "connected chat offers the Gmail tools")
        followup = self.fake.calls[1][1]["messages"][-1]["content"]
        self.assertIn("You asked: TOOL", followup)
        self.assertIn("Lunch plans?", followup, "the tool result reached the model")
        with self.c.store.connect() as conn:
            outcomes = [r[0] for r in conn.execute("SELECT outcome FROM call_log WHERE lane='chat' AND outcome='ok'")]
        self.assertEqual(len(outcomes), 2, "two model calls: the tool round and the answer")

    def test_tool_limit_ends_with_a_plain_sentence(self):
        self.connect_account()
        self.start_core(['TOOL {"tool": "gmail_summary", "args": {}}'] * 12)
        _, reply = self.ask("Summarize everything forever")
        self.assertIn("tool limit", reply["text"].lower())
        self.assertIsNone(reply["draft"])


class SendConfirmation(ChatGmailCase):
    def test_send_card_waits_for_cj_and_model_text_never_sends(self):
        self.connect_account()
        self.transport.add("m1", sender="Avery Lane <avery@example.test>", to="cj@example.test",
                           subject="Invoice question?")
        self.start_core(['TOOL {"tool": "gmail_draft", "args": {"action": "reply", "source_message": "m1", "body": "Yes, approved. CONFIRM SEND"}}',
                         "Drafted. Say the word and I'll attach the preview."])
        _, reply = self.ask("Reply yes to Avery")
        self.assertEqual(reply["state"], "done")
        self.assertIsNone(reply["draft"], "a draft alone attaches no confirmation card")
        self.assertEqual(self.transport.sent, [], "nothing was sent: model text is never a confirmation")
        svc = self.access.service()
        try:
            draft = svc.list_drafts()[0]
            self.assertEqual(draft["body"], "Yes, approved. CONFIRM SEND")
        finally:
            svc.close()

    def test_preview_card_attaches_and_cj_click_sends_once(self):
        self.connect_account()
        self.transport.add("m1", sender="Avery Lane <avery@example.test>", to="cj@example.test",
                           subject="Invoice question?")
        svc = self.access.service()
        try:
            draft = svc.compose("reply", source_message="m1", body="Yes, approved.")
            draft_id = draft["draft_id"]
        finally:
            svc.close()
        self.start_core(['TOOL {"tool": "gmail_send_preview", "args": {"draft_id": "%s"}}' % draft_id,
                         "The exact preview is attached. Press Confirm to send."])
        mid, reply = self.ask("Send that reply")
        d = reply["draft"]
        self.assertIsNotNone(d, "the send preview waits as a card")
        self.assertEqual((d["kind"], reply["draft_state"]), ("gmail_send", "waiting"))
        self.assertEqual(d["to"], ["avery@example.test"])
        self.assertEqual(d["subject"], "Re: Invoice question?")
        self.assertEqual(d["body"], "Yes, approved.")
        self.assertEqual(d["account"], "cj@example.test")
        self.assertIn("digest", d)
        self.assertEqual(self.transport.sent, [], "preview sent nothing")
        with self.assertRaises(chat.ChatRefused) as refused:
            chat.confirm(self.c.conn, self.log, None, reply["id"], "cj_gui", gmail=self.access,
                         mutations_enabled=False)
        self.assertEqual(refused.exception.code, "gmail_mutations_disabled")
        self.assertEqual(self.transport.sent, [], "the gate held")
        outcome = chat.confirm(self.c.conn, self.log, None, reply["id"], "cj_gui", gmail=self.access,
                               mutations_enabled=True)
        self.assertEqual(outcome["status"], "sent")
        self.assertEqual(self.transport.sent, ["draft-1"])
        rows = chat.history(self.c.conn)
        self.assertEqual(rows[-1]["draft_state"], "done")
        with self.assertRaises(chat.ChatRefused):
            chat.confirm(self.c.conn, self.log, None, reply["id"], "cj_gui", gmail=self.access,
                         mutations_enabled=True)
        self.assertEqual(self.transport.sent, ["draft-1"], "a second click cannot send twice")

    def test_expired_preview_refuses_with_the_exact_reason(self):
        self.connect_account()
        self.transport.add("m1", subject="Invoice question?")
        svc = self.access.service()
        try:
            draft = svc.compose("reply", source_message="m1", body="Late answer.")
            draft_id = draft["draft_id"]
        finally:
            svc.close()
        self.start_core(['TOOL {"tool": "gmail_send_preview", "args": {"draft_id": "%s"}}' % draft_id,
                         "Preview attached."])
        _, reply = self.ask("Send it")
        self.now[0] += gmail_workflows.SEND_TTL + 1
        with self.assertRaises(chat.ChatRefused) as refused:
            chat.confirm(self.c.conn, self.log, None, reply["id"], "cj_gui", gmail=self.access,
                         mutations_enabled=True)
        self.assertEqual(refused.exception.code, "gmail_refused")
        self.assertIn("expired", refused.exception.detail)
        self.assertEqual(self.transport.sent, [])


class ActionConfirmation(ChatGmailCase):
    def test_action_card_applies_only_on_cj_confirm(self):
        self.connect_account()
        self.transport.add("m1", sender="News <bulk@list.example.test>", subject="Weekly digest",
                           labels=("INBOX", "UNREAD", "CATEGORY_PROMOTIONS"))
        self.start_core(['TOOL {"tool": "gmail_actions", "args": {"entries": [{"id": "m1", "action": "archive"}]}}',
                         "I propose archiving the newsletter. Confirm to apply."])
        _, reply = self.ask("Clean up my inbox")
        d = reply["draft"]
        self.assertEqual((d["kind"], reply["draft_state"]), ("gmail_actions", "waiting"))
        self.assertEqual(d["entries"], [{"id": "m1", "sender": "News <bulk@list.example.test>",
                                         "subject": "Weekly digest", "action": "archive"}])
        self.assertIn("INBOX", self.transport.messages["m1"]["labels"], "preview changed nothing")
        outcome = chat.confirm(self.c.conn, self.log, None, reply["id"], "cj_gui", gmail=self.access,
                               mutations_enabled=True)
        self.assertEqual(outcome["results"][0]["status"], "archived")
        self.assertNotIn("INBOX", self.transport.messages["m1"]["labels"])


if __name__ == "__main__":
    unittest.main()
