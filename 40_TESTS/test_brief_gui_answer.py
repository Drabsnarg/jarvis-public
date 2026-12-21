"""v1.1.19 (Session B, Option B): the dashboard answers /brief when it is sent.

The engine no longer imports the GUI for the Daily Operations Brief (step-2 gate). The brief text is
unchanged: GOLDEN_* below were captured from the engine's /brief path at ee11af7, before the change,
on these exact fakes (timestamps normalized). The brief stays deterministic and local: no model
call, no mailbox subject in any model or provider request, no Gmail or Calendar change. A /brief
row that reaches the engine without the dashboard gets one plain sentence. All on fakes.
"""
import json
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import FakeKeyBackend, forbid_network_and_spawn, temp_home  # noqa: E402
from runtime_support import FakeClock  # noqa: E402
from test_calendar_production import FakeCalTransport, google_event  # noqa: E402
from test_chat_gmail import ScriptedLocal  # noqa: E402
from test_gmail_workflows import FakeTransport, MemoryCredentials  # noqa: E402
from test_sphere_grants import tiny_registry  # noqa: E402
from jarvis_engine import (accounts, actionlog, availability, chat, config, core, db, gmail_oauth,  # noqa: E402
                           gmail_workflows, google_calendar, local, pause, wrapper)
from jarvis_engine.gmail_api_transport import SCOPE  # noqa: E402
from jarvis_engine.keystore import KeyStore  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
SUBJECT = "Important question?"
EVENT = "Fixture meeting"
TS = re.compile(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?")
UNAVAILABLE = "Daily Operations Brief unavailable: a local source could not be read. No action was taken."

_TAIL = ("Research Desk: Search needs setup",
         "Research is suggested only; no public search starts from this brief.",
         "Read only. Open The Situation to navigate sources; later changes require their own preview and confirmation.")
GOLDEN_EMPTY = "\n".join((
    "Daily Operations Brief · fetched <TS>",
    "Gmail: no_account · fetched <TS>",
    "Important unread facts: 0",
    "Possible replies (suggestions): 0",
    "Today's Calendar: not_configured · 0 events",
    "Open tasks: 0",
    "Commitments and waiting items: 0",
    "Important alerts: 0",
    "Waiting: 0 on others; 0 for review",
    "Source states: monitor=unavailable, health=healthy, tasks=current, local_context=disabled, connectors=empty, "
    "storage=empty, notifications=empty, gmail=disconnected, gmail_brief=no_account, calendar=not_configured, "
    "waiting=current, commitments=current",
    "Suggested next actions (review only): 1",
    "- Explore a public question in Research Desk") + _TAIL)
GOLDEN_CONNECTED = "\n".join((
    "Daily Operations Brief · fetched <TS>",
    "Gmail: connected · fetched <TS>",
    "Important unread facts: 1",
    "- Important question? · Gmail account 1 · <TS>",
    "Possible replies (suggestions): 1",
    "- Important question? · Gmail account 1 · <TS>",
    "Today's Calendar: current · 1 events",
    "- Fixture meeting · <TS>",
    "Open tasks: 0",
    "Commitments and waiting items: 0",
    "Important alerts: 0",
    "Waiting: 0 on others; 0 for review",
    "Source states: monitor=unavailable, health=healthy, tasks=current, local_context=disabled, connectors=current, "
    "storage=empty, notifications=empty, gmail=disconnected, gmail_brief=connected, calendar=current, "
    "waiting=current, commitments=current",
    "Suggested next actions (review only): 2",
    "- Consider replying: Important question?",
    "- Explore a public question in Research Desk") + _TAIL)


def norm(text):
    return TS.sub("<TS>", text)


class BriefCase(unittest.TestCase):
    def setUp(self):
        self._iso = forbid_network_and_spawn()
        self._iso.__enter__()
        self.addCleanup(self._iso.__exit__, None, None, None)
        h = temp_home()
        self.base, self.home, self.vols = h.__enter__()
        self.addCleanup(h.__exit__, None, None, None)
        self.store = db.Store(self.home, self.base, self.vols)
        self.vault = gmail_oauth.GmailVault(MemoryCredentials())
        self.mail = FakeTransport()
        self.cal = FakeCalTransport(account=self.mail.account)
        self.gmail = gmail_workflows.GmailAccess(self.home, self.base, self.vols, vault=self.vault,
                                                 transport_factory=lambda _a, _c: self.mail)
        self.calendar = google_calendar.CalendarAccess(self.home, self.base, self.vols, vault=self.vault,
                                                       transport_factory=lambda _a, _c: self.cal)
        self.fake = ScriptedLocal(["(a model was called)"] * 4)
        self.hosted = []
        engine = wrapper.Engine(config.load(), self.store, pause.PauseSwitch(self.store), KeyStore(FakeKeyBackend({})),
                                transport=lambda *a: (self.hosted.append(a), (500, b""))[1],
                                runner=lambda *a: (1, ""), local_transport=self.fake)
        self.c = core.Core(self.home, tiny_registry(), allowed_base=self.base, resolver=self.vols, clock=FakeClock(),
                           cfg=config.load(), grace_s=1.0, jobs={}, models_engine=engine,
                           gmail=self.gmail, calendar=self.calendar)
        self.c.start()
        self.addCleanup(self.c.shutdown)
        self.log = actionlog.ActionLog(self.c.conn, ())
        local.switch(self.c.conn, self.log, True, "cj_cli")  # a model WOULD answer if the brief reached one

    def connect(self):
        with self.store.connect() as conn:
            ident = accounts.save(conn, actionlog.ActionLog(conn, ()), {
                "id": None, "label": "CJ Gmail", "client_id": "fixture.apps.googleusercontent.com",
                "permissions": {k: k == "read" for k in accounts.SCOPES}, "revision": 0}, "cj_gui")
            conn.execute("UPDATE connected_account SET status='connected' WHERE id=?", (ident,))
            availability._put(conn, "gmail_account_emails", json.dumps({ident: self.mail.account}))
        self.vault.set_client_secret(ident, "client-secret-fixture")
        self.vault.put(ident, {"access_token": "access-fixture", "refresh_token": "refresh-fixture",
                               "scope": SCOPE, "expires_at": 9999999999})
        self.vault.put(ident, {"access_token": "cal-a", "refresh_token": "cal-r", "scope": google_calendar.CAL_SCOPE,
                               "expires_at": 9999999999}, kind="calendar")
        self.mail.add("brief-message", subject=SUBJECT, labels=("INBOX", "UNREAD", "IMPORTANT", "CATEGORY_PERSONAL"))
        self.cal.items["e1"] = google_event("e1", summary=EVENT)

    def view(self):
        from jarvis_gui import runtime
        v = runtime.RuntimeView(self.home, self.base, self.vols, reg=tiny_registry(), cfg=config.load())
        v._brief_gmail_access, v._calendar_access_obj = self.gmail, self.calendar  # the same fakes the core holds
        self.addCleanup(v.close)
        return v

    def engine_reply(self, text):
        """The engine path: a message queued straight to the chat worker (no dashboard)."""
        mid = chat.send(self.c.conn, self.log, text, "cj_gui", origin=None)
        self.c.tick()
        self.assertTrue(self.c.settle(20))
        return mid, chat.history(self.c.conn)[-1]

    def gui_reply(self, text, view=None):
        """The dashboard path: POST /api/chat {"action": "send"} as the page sends it. The core ticks first,
        as a running core always has: the engine path read the Situation after its tick, so the service
        records (health=) are compared in the same state."""
        self.c.tick()
        self.assertTrue(self.c.settle(20))
        made = (view or self.view()).chat_action({"action": "send", "text": text})
        self.c.tick()
        self.assertTrue(self.c.settle(20))
        rows = chat.history(self.c.conn)
        return made, rows

    def assert_no_model_and_no_mutation(self):
        self.assertEqual(self.fake.calls, [], "the brief must not send private facts to a model")
        self.assertEqual(self.hosted, [], "no hosted provider request either")
        with self.c.store.connect() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM call_log").fetchone()[0], 0)
        self.assertFalse(any(call[0] in ("modify", "trash", "send_draft", "create_draft") for call in self.mail.calls))
        self.assertFalse(any(call[0] in ("insert", "patch", "delete") for call in self.cal.calls))


class SameText(BriefCase):
    def test_empty_home_brief_text_is_unchanged(self):
        made, rows = self.gui_reply("/brief")
        self.assertEqual(made["message"], "Sent.")
        self.assertEqual(norm(rows[-1]["text"]), GOLDEN_EMPTY)
        self.assert_no_model_and_no_mutation()

    def test_connected_brief_text_is_unchanged(self):
        self.connect()
        made, rows = self.gui_reply("daily brief")
        self.assertEqual(norm(rows[-1]["text"]), GOLDEN_CONNECTED)
        self.assertIn(SUBJECT, rows[-1]["text"])
        self.assertIn(EVENT, rows[-1]["text"])
        self.assert_no_model_and_no_mutation()


class AnsweredAtSend(BriefCase):
    def test_question_and_reply_are_stored_done_and_never_queued(self):
        made = self.view().chat_action({"action": "send", "text": "What's in my Daily Operations Brief?"})
        rows = chat.history(self.c.conn)  # before the chat worker runs: already answered
        self.assertEqual(len(rows), 2)
        user, reply = rows[-2], rows[-1]
        self.assertEqual((user["role"], user["state"], user["id"]), ("user", "done", made["id"]))
        self.assertEqual(user["text"], "What's in my Daily Operations Brief?")
        self.assertEqual((reply["role"], reply["state"], reply["reply_to"]), ("jarvis", "done", made["id"]))
        self.assertTrue(reply["text"].startswith("Daily Operations Brief · fetched "))
        self.assertIsNone(reply["draft"])
        with self.c.store.connect() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM chat_message WHERE state='pending'").fetchone()[0], 0)
            codes = [tuple(r) for r in conn.execute(
                "SELECT kind, actor, code, count FROM action_log WHERE code LIKE 'chat_%' ORDER BY id")]
        # Same codes as the engine path; the actor is the dashboard (cj_gui), which answered, not "core".
        self.assertEqual(codes, [("setting", "cj_gui", "chat_sent", made["id"]),
                                 ("run", "cj_gui", "chat_answered", made["id"])])
        self.assert_no_model_and_no_mutation()

    def test_a_failed_write_stores_neither_row(self):
        v = self.view()
        real = actionlog.ActionLog.write

        def fail_on_answered(log, kind, node, actor, code="", **kw):
            if code == "chat_answered":
                raise RuntimeError("log write failed")
            return real(log, kind, node, actor, code=code, **kw)
        with mock.patch.object(actionlog.ActionLog, "write", fail_on_answered):
            with self.assertRaises(RuntimeError):
                v.chat_action({"action": "send", "text": "/brief"})
        self.assertEqual(chat.history(self.c.conn), [], "the question and the reply are stored together or not at all")

    def test_no_mailbox_subject_reaches_any_model_prompt(self):
        self.connect()
        self.gui_reply("/brief")
        self.gui_reply("daily brief please")
        self.assertIn(SUBJECT, chat.history(self.c.conn)[-1]["text"], "the brief itself shows the subject")
        sent = json.dumps([c[1] for c in self.fake.calls]) + repr(self.hosted)
        self.assertNotIn(SUBJECT, sent)
        self.assert_no_model_and_no_mutation()

    def test_an_unreadable_source_gives_the_plain_unavailable_sentence(self):
        v = self.view()
        with mock.patch.object(v, "situation", side_effect=RuntimeError("boom")):
            _, rows = self.gui_reply("/brief", view=v)
        self.assertEqual((rows[-1]["text"], rows[-1]["state"]), (UNAVAILABLE, "done"))
        self.assertNotIn("boom", rows[-1]["text"])

    def test_the_same_checks_as_send_still_refuse(self):
        from jarvis_gui import runtime
        v = self.view()
        with mock.patch.object(v, "situation", side_effect=AssertionError("no source is read for a refused message")):
            for text in ("daily brief password=hunter2hunter2", "daily brief " + "x" * chat.MAX_TEXT, "  "):
                with self.assertRaises(runtime.RuntimeRefused):
                    v.chat_action({"action": "send", "text": text})
        self.assertEqual(chat.history(self.c.conn), [])

    def test_the_agent_wizard_still_takes_the_next_answer_first(self):
        v = self.view()
        v.chat_action({"action": "send", "text": "/agent new"})
        with mock.patch.object(v, "situation", side_effect=AssertionError("the wizard answer is not a brief")):
            v.chat_action({"action": "send", "text": "daily brief helper"})
        self.assertNotIn("Daily Operations Brief", chat.history(self.c.conn)[-1]["text"])

    def test_other_messages_still_go_to_the_chat_worker(self):
        made, rows = self.gui_reply("hello")
        self.assertEqual(rows[-1]["reply_to"], made["id"])
        self.assertEqual(len(self.fake.calls), 1, "an ordinary question is still answered on the worker")


class EngineWithoutDashboard(BriefCase):
    def test_a_queued_brief_gets_one_plain_sentence_and_no_gui(self):
        self.connect()
        mid, reply = self.engine_reply("/brief")
        self.assertEqual((reply["reply_to"], reply["state"]), (mid, "done"))
        self.assertEqual(reply["text"], chat.BRIEF_IN_DASHBOARD)
        self.assertNotIn(SUBJECT, reply["text"])
        self.assert_no_model_and_no_mutation()
        self.assertEqual(self.mail.calls, [], "the engine reads no mailbox for the brief")
        source = (REPO / "20_SRC" / "jarvis_engine" / "chat.py").read_text(encoding="utf-8")
        self.assertNotIn("jarvis_gui", source)


if __name__ == "__main__":
    unittest.main()
