"""D48 (sphere round PART 5): Jarvis Chat.

- CJ's message is stored (CJ only, plain text, at most 2000 characters, never one that looks like a
  password or key); the core answers it on the chat worker through the one wrapper on the "chat"
  lane (sensitive; D106 allows free cloud, none in the shipped chain) with Jarvis's own facts from read-only internal tools;
- while AI is off (local switch off, the brain Off, free cloud only, no engine) the reply says so in
  one plain sentence and nothing is called;
- a drafted agent or task waits for CJ's one-click confirm; an invalid draft can't be confirmed;
  confirm makes the agent (allowed to use AI) or queues the task once; dismiss makes nothing;
- the history is kept and can be cleared (logged); the API: token, Host, Origin, the 8 KB limit on
  this route only; the page code.
"""
import http.client
import json
import re
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import FakeKeyBackend, forbid_network_and_spawn, remove_fixture, temp_home  # noqa: E402
from runtime_support import FakeClock  # noqa: E402
from test_local_lane import FakeLocal  # noqa: E402
from test_sphere_grants import tiny_registry  # noqa: E402
from jarvis_engine import actionlog, agents, alerts, brain, chat, config, core, db, grants, local, pause, research_desk, wrapper  # noqa: E402
from jarvis_engine.keystore import KeyStore  # noqa: E402
from jarvis_gui import plain, runtime, server  # noqa: E402

REPO = Path(__file__).resolve().parents[1]


class ChatCase(unittest.TestCase):
    def setUp(self):
        self._iso = forbid_network_and_spawn()
        self._iso.__enter__()
        self.addCleanup(self._iso.__exit__, None, None, None)
        h = temp_home()
        self.base, self.home, self.vols = h.__enter__()
        self.addCleanup(h.__exit__, None, None, None)
        self.store = db.Store(self.home, self.base, self.vols)
        self.fake = FakeLocal("All quiet. Two approvals wait for you.")
        self.c = core.Core(self.home, tiny_registry(), allowed_base=self.base, resolver=self.vols, clock=FakeClock(),
                           cfg=config.load(), grace_s=1.0, jobs={}, models_engine=self.engine())
        self.c.start()
        self.addCleanup(self.c.shutdown)
        self.log = actionlog.ActionLog(self.c.conn, ())

    def engine(self):
        return wrapper.Engine(config.load(), self.store, pause.PauseSwitch(self.store), KeyStore(FakeKeyBackend({})),
                              transport=lambda *a: (500, b""), runner=lambda *a: (1, ""), local_transport=self.fake)

    def ask(self, text):
        mid = chat.send(self.c.conn, self.log, text, "cj_gui", origin=None)
        self.c.tick()
        self.assertTrue(self.c.settle(10))
        return mid, chat.history(self.c.conn)[-1]


class Answers(ChatCase):
    def test_explicit_research_command_uses_cited_read_only_report(self):
        report = {"generated_at": "2026-11-12T12:00:00+00:00", "question": "public grants",
                  "search_provider": "SearXNG", "sources": [{"title": "Grant list", "url": "https://public.example.org/grants", "snippet": "Open now"}],
                  "conclusion": "Review the source.", "confidence": "Limited", "model_inference": "None",
                  "conflicting_evidence": "Not assessed", "suggested_next_actions": ["Open source"]}
        with mock.patch.object(research_desk, "create_report", return_value=report) as create:
            _, answer = self.ask("/websearch public grants")
        self.assertEqual(answer["state"], "done")
        self.assertIn("https://public.example.org/grants", answer["text"])
        create.assert_called_once()
        self.assertEqual(self.fake.calls, [])
        with mock.patch.object(research_desk, "web_fetch", return_value={"url": "https://public.example.org/grants", "text": "Grant details"}) as fetch:
            _, page = self.ask("/fetch https://public.example.org/grants")
        self.assertEqual(page["state"], "done")
        self.assertIn("untrusted external data", page["text"])
        self.assertIn("Grant details", page["text"])
        fetch.assert_called_once()
        _, unrelated = self.ask("/researching public grants")
        self.assertEqual(unrelated["state"], "refused")

    def test_messages_are_checked_before_any_ai_sees_them(self):
        for text, code in (("", "bad_text"), ("   ", "bad_text"), ("x" * 2001, "bad_text"), (None, "bad_text"),
                           ("my password=hunter2hunter2", "secret"), ("key sk-ABCDEFGHIJKLMNOPQRSTUVWX12345", "secret")):
            with self.subTest(text=str(text)[:20]), self.assertRaises(chat.ChatRefused) as cm:
                chat.send(self.c.conn, self.log, text, "cj_gui", origin=None)
            self.assertEqual(cm.exception.code, code)
        with self.assertRaises(chat.ChatRefused):
            chat.send(self.c.conn, self.log, "hello", "core", origin=None)
        self.assertEqual(chat.history(self.c.conn), [])

    def test_ai_off_says_so_plainly_and_calls_nothing(self):
        _, r = self.ask("How are you?")  # as shipped: local AI is off
        self.assertEqual((r["role"], r["state"], r["text"]), ("jarvis", "refused", chat.AI_OFF["refused_disabled"]))
        brain.set_mode(self.c.conn, self.log, "off", "cj_gui")
        local.switch(self.c.conn, self.log, True, "cj_cli")
        _, r = self.ask("And now?")
        self.assertEqual(r["text"], chat.AI_OFF["refused_brain_off"])
        brain.set_mode(self.c.conn, self.log, "free", "cj_gui")
        _, r = self.ask("Free cloud?")
        # D106: free cloud may serve private data, but the shipped chat lane (ollama, claude) has no free
        # provider, so forced free finds no provider in the chain: refused_class, still nothing called
        self.assertEqual(r["text"], chat.AI_OFF["refused_class"])
        self.assertEqual(self.fake.calls, [])
        self.c.models_engine = None
        brain.set_mode(self.c.conn, self.log, "auto", "cj_gui")
        _, r = self.ask("No engine?")
        self.assertEqual(r["text"], chat.AI_OFF["no_engine"])
        for t in chat.AI_OFF.values():
            self.assertEqual(plain.banned_words(t), [], t)

    def test_answers_from_jarvis_own_facts_on_the_private_lane(self):
        local.switch(self.c.conn, self.log, True, "cj_cli")
        self.log.raise_alert("jarvis", "test_alert", "warn")
        agents.create(self.c.conn, self.log, agents.Home(self.home, self.base, self.vols), {"name": "planner"}, "cj_gui")
        mid, r = self.ask("What's waiting for me?")
        self.assertEqual((r["state"], r["text"], r["reply_to"]), ("done", "All quiet. Two approvals wait for you.", mid))
        url, body = self.fake.calls[0]
        self.assertTrue(url.startswith("http://127.0.0.1:11434"), "the local model only")
        system = body["messages"][0]["content"]
        for fact in ("status: Jarvis is running", "alerts: Open alerts: warn test_alert on jarvis", "agents: Agents: planner",
                     "approvals: Approvals waiting for CJ"):
            self.assertIn(fact, system)
        self.assertEqual(body["messages"][-1]["content"], "CJ: What's waiting for me?")
        with self.c.store.connect() as conn:
            row = conn.execute("SELECT lane, data_class, purpose, provider, outcome FROM call_log ORDER BY id DESC LIMIT 1").fetchone()
        self.assertEqual(tuple(row), ("chat", "sensitive", "chat", "ollama", "ok"), "logged like every call")
        mid2, r2 = self.ask("And the alerts?")
        self.assertIn("Jarvis: All quiet.", self.fake.calls[-1][1]["messages"][-1]["content"], "the conversation is carried")
        self.assertEqual([m["role"] for m in chat.history(self.c.conn)], ["user", "jarvis", "user", "jarvis"])

    def test_a_failure_never_leaves_a_message_waiting(self):
        local.switch(self.c.conn, self.log, True, "cj_cli")
        with mock.patch.object(chat, "facts", side_effect=RuntimeError("boom")):
            _, r = self.ask("Hello?")
        self.assertEqual((r["state"], r["text"]), ("refused", chat.FAILED))
        self.assertEqual(self.c.conn.execute("SELECT COUNT(*) FROM chat_message WHERE state = 'pending'").fetchone()[0], 0)


class Drafts(ChatCase):
    def setUp(self):
        super().setUp()
        local.switch(self.c.conn, self.log, True, "cj_cli")
        self.ah = agents.Home(self.home, self.base, self.vols)

    def test_draft_an_agent_then_confirm_once(self):
        self.fake.text = ('Here is a draft.\nDRAFT_AGENT {"name": "bill-checker", "purpose": "Checks my bills", '
                          '"instructions": "List what is due."}')
        _, r = self.ask("Make me an agent that checks my bills")
        self.assertEqual((r["text"], r["draft_state"], r["draft"]["kind"]), ("Here is a draft.", "waiting", "agent"))
        self.assertNotIn("bill-checker", agents.names(self.c.conn), "nothing is made before CJ confirms")
        with self.assertRaises(chat.ChatRefused):
            chat.confirm(self.c.conn, self.log, self.ah, r["id"], "core")
        self.assertEqual(chat.confirm(self.c.conn, self.log, self.ah, r["id"], "cj_gui"), "bill-checker")
        self.assertEqual([g["tool"] for g in grants.live(self.c.conn, "bill-checker")], ["use_ai"], "AI only, no other tool")
        with self.assertRaises(chat.ChatRefused):
            chat.confirm(self.c.conn, self.log, self.ah, r["id"], "cj_gui")

    def test_draft_a_task_and_dismiss(self):
        agents.create(self.c.conn, self.log, self.ah, {"name": "planner"}, "cj_gui")
        self.fake.text = 'Sure.\nDRAFT_TASK {"agent": "planner", "text": "Plan Friday"}'
        _, r = self.ask("Have planner plan Friday")
        tid = chat.confirm(self.c.conn, self.log, self.ah, r["id"], "cj_gui")
        t = agents.get_task(self.c.conn, tid)
        self.assertEqual((t["agent"], t["text"], t["source"], t["state"]), ("planner", "Plan Friday", "chat", "queued"))
        _, r = self.ask("Again")
        chat.dismiss(self.c.conn, self.log, r["id"], "cj_gui")
        with self.assertRaises(chat.ChatRefused):
            chat.confirm(self.c.conn, self.log, self.ah, r["id"], "cj_gui")
        self.assertEqual(len(agents.tasks(self.c.conn, "planner")), 1)

    def test_invalid_drafts_cannot_be_confirmed(self):
        agents.create(self.c.conn, self.log, self.ah, {"name": "planner"}, "cj_gui")
        for line in ('DRAFT_AGENT {"name": "Bad Name"}', 'DRAFT_AGENT {"name": "planner"}', 'DRAFT_AGENT not json',
                     'DRAFT_TASK {"agent": "nobody", "text": "x"}',
                     'DRAFT_AGENT {"name": "ok-name", "instructions": "x", "tools": ["run_code"]}'):
            with self.subTest(line=line):
                self.fake.text = "Draft:\n" + line
                _, r = self.ask("draft")
                self.assertIn(r["draft_state"], ("refused",))
                self.assertIsNone(r["draft"])
                with self.assertRaises(chat.ChatRefused):
                    chat.confirm(self.c.conn, self.log, self.ah, r["id"], "cj_gui")
        self.assertEqual(agents.names(self.c.conn), ["planner"])
        self.fake.text = 'Draft:\nDRAFT_TASK {"agent": "planner", "text": "use sk-ABCDEFGHIJKLMNOPQRSTUVWX12345"}'
        _, r = self.ask("draft with a key")
        self.assertNotIn("sk-ABCDEFGHIJKLMNOPQRSTUVWX12345", json.dumps(chat.history(self.c.conn)),
                         "a key in the AI's reply is blanked before anything is kept")

    def test_clear_is_logged(self):
        self.ask("one")
        self.assertEqual(chat.clear(self.c.conn, self.log, "cj_gui"), 2)
        self.assertEqual(chat.history(self.c.conn), [])
        self.assertIn("chat_cleared", [r["code"] for r in actionlog.rows(self.c.conn, limit=500)])
        with self.assertRaises(chat.ChatRefused):
            chat.clear(self.c.conn, self.log, "core")


class Api(unittest.TestCase):
    def test_routes(self):
        with temp_home() as (base, home, vols):
            folder = tempfile.mkdtemp(prefix="jx-chat-")
            try:
                view = runtime.RuntimeView(home, allowed_base=base, resolver=vols)
                srv = server.GuiServer(0, folder, label_reader=lambda p: "AITOOLS", runtime_view=view, key_present=lambda p: False)
                threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
                try:
                    def req(method, path, body=None, token=True, origin=None):
                        c = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=10)
                        h = {"Host": "127.0.0.1:%d" % srv.server_port, "Content-Type": "application/json"}
                        if token:
                            h["X-Jarvis-Token"] = srv.token
                        if origin:
                            h["Origin"] = origin
                        c.request(method, path, body=json.dumps(body) if body is not None else None, headers=h)
                        r = c.getresponse()
                        d = json.loads(r.read() or b"{}")
                        c.close()
                        return r.status, d
                    s, d = req("GET", "/api/chat")
                    self.assertEqual((s, d["messages"], d["ai_note"]), (200, [], chat.AI_OFF["refused_disabled"]))
                    self.assertEqual(req("POST", "/api/chat", {"action": "send", "text": "hi"}, token=False)[0], 403)
                    self.assertEqual(req("POST", "/api/chat", {"action": "send", "text": "hi"}, origin="http://evil.example")[0], 403)
                    self.assertEqual(req("POST", "/api/chat", {"action": "send", "text": "x" * 1900})[0], 200, "8 KB route")
                    self.assertEqual(req("POST", "/api/chat", {"action": "send", "text": "x" * 2001})[0], 400)
                    self.assertEqual(req("POST", "/api/chat", {"action": "send", "text": "x" * 9000})[0], 400, "over 8 KB")
                    self.assertEqual(req("POST", "/api/control", {"action": "test_alert", "pad": "x" * 2000})[0], 400,
                                     "every other route keeps 1 KB")
                    self.assertEqual(req("POST", "/api/chat", {"action": "send", "text": "pw: password=hunter2hunter2"})[0], 400)
                    self.assertEqual(req("POST", "/api/chat", {"action": "explode"})[0], 400)
                    s, d = req("GET", "/api/chat?after=0")
                    self.assertEqual((len(d["messages"]), d["waiting"]), (1, 1))
                    self.assertEqual(req("GET", "/api/chat?after=x")[0], 404)
                    self.assertEqual(req("POST", "/api/chat", {"action": "confirm", "id": 1})[0], 409)
                    s, d = req("POST", "/api/chat", {"action": "clear"})
                    self.assertEqual((s, d["state"]["cleared"]), (200, 1))
                finally:
                    srv.shutdown()
                    srv.server_close()
            finally:
                remove_fixture(folder)


class Page(unittest.TestCase):
    def setUp(self):
        self.js = (REPO / "20_SRC" / "jarvis_gui" / "static" / "chat.js").read_text(encoding="utf-8")

    def test_page_code(self):
        for bad in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function", "fetch("):
            self.assertNotIn(bad, self.js)
        self.assertNotRegex(self.js, r"https?://")
        self.assertEqual(sorted(set(re.findall(r'UI\.write\("(/api/[a-z/]+)"', self.js))), ["/api/chat"])
        self.assertIn('UI.confirm({ title: isAgent ?', self.js, "a draft is confirmed only after asking")
        self.assertIn('UI.confirm({ title: "Clear the chat history?"', self.js)
        self.assertIn("note.textContent = d.ai_note", self.js, "the AI-off note shows above the box")
        for t in re.findall(r'"([^"\\]*(?:\\.[^"\\]*)*)"', self.js):
            if len(t.split()) >= 3:
                self.assertEqual(plain.banned_words(t), [], t)
        for t in runtime.RuntimeView.CHAT_REFUSED.values():
            self.assertEqual(plain.banned_words(t), [], t)


if __name__ == "__main__":
    unittest.main()
