"""A109D: Codex's A109C re-audit findings (60_AUDIT/AUDIT_20261029_a109c.md), each audit probe kept as
an assertion of the CORRECT behaviour. FAKE local transports and loopback test servers only: no
Ollama, no model, no network.

- A109C-01: a question is known by an identity that is never given out twice (the chat's
  generation, new on every Clear, and its id). An answer whose question was cleared never answers
  the question that replaced it (even with the same id, text and second), never deletes its
  accepted Cancel, never writes its stream row and never keeps its thinking for it.
- A109C-02: a cut-off or empty reply says only what is known: the combined limit was reached
  while thinking was on, or the thinking came back with no answer; "used its whole budget" only
  for a confirmed length stop with no answer. The "Answer without thinking" offer stays.
- A109C-03: a local call that does not stream (agents) has the same one wall-clock deadline as a
  streamed one: a stalled or trickling peer ends at the deadline with "timeout", the connection
  is closed and the helper thread ends.
"""
import dataclasses
import http.server
import json
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_a109_local_ai as a109  # noqa: E402  (modules, not classes: their tests are not re-run here)
import test_sphere_chat  # noqa: E402
from test_a109_local_ai import SECRET_THOUGHT, Fake, FakeStream, provider, reply  # noqa: E402
from test_agents import AgentCase, agent_cfg  # noqa: E402
from jarvis_engine import actionlog, agents, brain, chat, local, ollama, wrapper  # noqa: E402
from jarvis_engine.openai_compat import AttemptRequest, ProviderError  # noqa: E402


class Chat(test_sphere_chat.ChatCase):
    stream_engine = a109.Chat.stream_engine

    def setUp(self):
        super().setUp()
        local.switch(self.c.conn, self.log, True, "cj_cli")

    def marks(self):
        return [r[0] for r in self.c.conn.execute("SELECT key FROM engine_state WHERE key LIKE ? OR key LIKE ?",
                                                  (chat.CANCEL_PREFIX + "%", chat.NO_THINK_PREFIX + "%"))]


class Identity(Chat):
    def test_cleared_old_answer_cannot_erase_new_questions_accepted_cancel(self):
        """Codex's schedule: the model answered; before the reply is stored CJ clears, asks something
        else (SQLite gives the same id out again) and cancels it. The Cancel was accepted, so it wins."""
        box = {}
        old = chat.send(self.c.conn, self.log, "old question", "cj_gui", origin=None)
        original = wrapper.call

        def after_model(*a, **kw):
            result = original(*a, **kw)
            with self.store.connect() as c:
                log = actionlog.ActionLog(c, ())
                chat.clear(c, log, "cj_gui")
                box["new"] = chat.send(c, log, "a different question", "cj_gui", origin=None)
                box["accepted"] = chat.cancel(c, log, box["new"], "cj_gui")
            return result
        self.c.models_engine = self.stream_engine(FakeStream(parts=("OLD ANSWER",)))
        with mock.patch.object(wrapper, "call", after_model):
            self.c.tick()
            self.assertTrue(self.c.settle(30))
        self.assertEqual((old, box["new"], box["accepted"]), (1, 1, 1), "the id came back; the Cancel was accepted")
        self.assertEqual(len(self.marks()), 1, "the old answer left the new question's Cancel alone")
        self.assertEqual([(m["text"], m["state"]) for m in chat.history(self.c.conn)],
                         [("a different question", "pending")], "and attached nothing")
        self.c.models_engine = self.stream_engine(FakeStream(parts=("NEW ANSWER DESPITE CANCEL",)))
        self.c.tick()
        self.assertTrue(self.c.settle(10))
        rows = chat.history(self.c.conn)
        self.assertEqual((rows[-1]["text"], rows[-1]["reply_to"]), (chat.STOPPED, 1), "the accepted Cancel won")
        self.assertEqual(self.marks(), [], "its own question used it")

    def test_clear_and_repeat_identical_question_within_one_second(self):
        """Codex's schedule: same id, same text, same second; the old answer is still not the new one's."""
        box = {}

        def during(i):
            if i == 2 and not box:
                with self.store.connect() as c:
                    log = actionlog.ActionLog(c, ())
                    chat.clear(c, log, "cj_gui")
                    box["new"] = chat.send(c, log, "same question", "cj_gui", origin=None)
        self.c.models_engine = self.stream_engine(FakeStream(parts=("OLD ANSWER",), during=during))
        with mock.patch.object(chat, "_now", lambda: "2026-10-29T20:00:00+00:00"):
            old = chat.send(self.c.conn, self.log, "same question", "cj_gui", origin=None)
            self.c.tick()
            self.assertTrue(self.c.settle(10))
        self.assertEqual(old, box["new"])
        self.assertEqual([(r["text"], r["state"]) for r in chat.history(self.c.conn)], [("same question", "pending")])
        self.c.models_engine = self.stream_engine(FakeStream(parts=("NEW ANSWER",)))
        self.c.tick()
        self.assertTrue(self.c.settle(10))
        self.assertEqual([(r["role"], r["text"]) for r in chat.history(self.c.conn)],
                         [("user", "same question"), ("jarvis", "NEW ANSWER")])

    def test_clear_during_the_stream_keeps_everything_of_the_new_question(self):
        """Clear while the old answer streams (part of it already shown); the same text again, then
        CJ cancels it: the old answer stops, attaches nothing and leaves the Cancel alone."""
        box, shown = {}, []
        mid = chat.send(self.c.conn, self.log, "what is running?", "cj_gui", origin=None)

        def during(i):
            if i == 3 and not box:
                with self.store.connect() as c:
                    shown.append(chat.streaming(c))
                    log = actionlog.ActionLog(c, ())
                    chat.clear(c, log, "cj_gui")
                    box["new"] = chat.send(c, log, "what is running?", "cj_gui", origin=None)
                    box["accepted"] = chat.cancel(c, log, box["new"], "cj_gui")
        with mock.patch.object(chat, "STREAM_EVERY_S", 0):
            self.c.models_engine = self.stream_engine(FakeStream(parts=("OLD ", "ANSWER ", "MORE"), during=during))
            self.c.tick()
            self.assertTrue(self.c.settle(10))
        self.assertEqual((mid, box["new"], box["accepted"]), (1, 1, 1))
        self.assertEqual(shown, [{"reply_to": 1, "text": "OLD ANSWER"}], "it was streaming when CJ cleared")
        self.assertIsNone(chat.streaming(self.c.conn))
        self.assertEqual(len(self.marks()), 1, "the new question's Cancel is still there")
        self.assertEqual([(r["text"], r["state"]) for r in chat.history(self.c.conn)], [("what is running?", "pending")])
        self.c.models_engine = self.stream_engine(FakeStream(parts=("NEW ANSWER",)))
        self.c.tick()
        self.assertTrue(self.c.settle(10))
        rows = chat.history(self.c.conn)
        self.assertEqual([(r["role"], r["text"]) for r in rows], [("user", "what is running?"), ("jarvis", chat.STOPPED)])
        self.assertEqual(self.marks(), [])

    def test_a_late_chunk_of_the_old_answer_is_never_shown_under_the_new_question(self):
        """A chunk that arrives after the Clear, before the old stream notices: the page reads the
        stream row by id, which the new question now has, so the old text must not be written."""
        box = {}
        chat.send(self.c.conn, self.log, "old question", "cj_gui", origin=None)
        original = wrapper.call

        def late_chunk(*a, **kw):
            result = original(*a, **kw)
            with self.store.connect() as c:
                log = actionlog.ActionLog(c, ())
                chat.clear(c, log, "cj_gui")
                box["new"] = chat.send(c, log, "new question", "cj_gui", origin=None)
            kw["on_chunk"]("OLD TEXT, LATE")
            with self.store.connect() as c:
                box["shown"] = chat.streaming(c)
            return result
        self.c.models_engine = self.stream_engine(FakeStream())
        with mock.patch.object(wrapper, "call", late_chunk), mock.patch.object(chat, "STREAM_EVERY_S", 0):
            self.c.tick()
            self.assertTrue(self.c.settle(10))
        self.assertEqual(box["new"], 1)
        self.assertIsNone(box["shown"], "nothing of the old answer under question 1")
        self.assertEqual([(r["text"], r["state"]) for r in chat.history(self.c.conn)], [("new question", "pending")])

    def test_kept_thinking_never_lands_on_a_reply_of_the_cleared_chat(self):
        """The reply is stored, then CJ clears before the thinking is kept: the reply's id will be
        given out again, so the thinking is not kept."""
        brain.set_local_option(self.c.conn, self.log, "keep_thinking", True, "cj_gui")
        self.c.models_engine = self.stream_engine(FakeStream())
        original = chat._final

        def then_clear(*a, **kw):
            out = original(*a, **kw)
            with self.store.connect() as c:
                chat.clear(c, actionlog.ActionLog(c, ()), "cj_gui")
            return out
        with mock.patch.object(chat, "_final", then_clear):
            chat.send(self.c.conn, self.log, "hi", "cj_gui", origin=None)
            self.c.tick()
            self.assertTrue(self.c.settle(10))
        self.assertIsNone(self.c.conn.execute("SELECT 1 FROM engine_state WHERE key = ?", (chat.THINKING_KEY,)).fetchone())
        mid, r = self.ask("hi again")
        self.assertEqual((mid, r["id"]), (1, 2), "the ids came back")
        kept = chat.thinking_of(self.c.conn)
        self.assertEqual((kept["id"], kept["text"]), (2, SECRET_THOUGHT), "the new reply keeps its own thinking")

    def test_a_no_thinking_mark_belongs_to_its_own_question(self):
        """CJ's "Answer without thinking" makes a question marked think-false; a Clear drops it, and
        a new question with the same id is asked normally."""
        model = self.c.cfg.providers["ollama"].model
        brain.set_local_option(self.c.conn, self.log, "think", True, "cj_gui", model=model)
        bodies = []

        def transport(url, headers, body, timeout, stream=False):
            bodies.append(json.loads(body))
            return 200, iter([reply("Short.", thinking="x", done_reason="length")])
        self.c.models_engine = self.stream_engine(transport)
        _, r = self.ask("One question")
        ah = agents.Home(self.c.home, self.c.allowed_base, self.c.resolver)
        new = chat.confirm(self.c.conn, self.log, ah, r["id"], "cj_gui")
        self.assertEqual(len(self.marks()), 1)
        chat.clear(self.c.conn, self.log, "cj_gui")
        self.assertEqual(self.marks(), [])
        again, _ = self.ask("One question")
        self.assertEqual((again, bodies[-1]["think"]), (1, True), "a new question: thinking as CJ set it")
        del new


class Wording(Chat):
    def think_on(self):
        model = self.c.cfg.providers["ollama"].model
        brain.set_local_option(self.c.conn, self.log, "think", True, "cj_gui", model=model)

    def test_cutoff_reason_does_not_invent_the_thinking_token_share(self):
        """Codex's probe: one thinking character and a long answer, stopped at the limit."""
        self.think_on()
        self.c.models_engine = self.stream_engine(
            lambda *a, **kw: (200, iter([reply("Answer " * 512, thinking="x", done_reason="length", eval_count=4896)])))
        _, r = self.ask("A long answer please")
        self.assertNotIn("thinking used most", r["text"])
        self.assertTrue(r["text"].endswith(chat.CUT_THINKING))
        self.assertIn("the combined reply limit was reached while thinking was on", chat.CUT_THINKING)
        self.assertEqual((r["draft"], r["draft_state"]), (chat.NO_THINK_OFFER, "waiting"), "the offer stays")

    def test_used_the_whole_budget_only_for_a_confirmed_length_stop(self):
        self.think_on()
        cases = ((reply("", thinking="x" * 277, done_reason="length"), "empty_thinking"),
                 (reply("", thinking="x" * 277, done_reason="stop"), "thinking_no_answer"),
                 (reply("<think>unfinished", done_reason="stop"), "thinking_no_answer"))
        for body, code in cases:
            with self.subTest(code=code):
                p, m = provider(Fake(body))
                with self.assertRaises(ProviderError) as cm:
                    p.attempt(AttemptRequest("hi", model=m), None)
                self.assertEqual(cm.exception.category, code)
                self.c.models_engine = self.stream_engine(lambda *a, b=body, **kw: (200, iter([b])))
                _, r = self.ask("Hello?")
                self.assertEqual((r["text"], r["state"]), (chat.AI_OFF[code], "refused"))
                self.assertEqual(r["draft"], chat.NO_THINK_OFFER, "Answer without thinking is offered")
        self.assertIn("whole reply budget", chat.AI_OFF["empty_thinking"])
        self.assertNotIn("budget", chat.AI_OFF["thinking_no_answer"])
        self.assertIn("thinking came back with no answer", chat.AI_OFF["thinking_no_answer"])
        row = self.c.conn.execute("SELECT outcome FROM call_log WHERE provider = 'ollama' ORDER BY id DESC").fetchone()
        self.assertEqual(row[0], "bad_response", "the call log keeps its fixed outcomes")


class AgentWording(AgentCase):
    def test_an_agents_cut_off_result_claims_no_share(self):
        self.make(think=True)
        self.local = lambda *a, **k: (200, reply("Monday: gym.", thinking="x", done_reason="length"))
        r = self.go()
        text = agents.results(self.ah, "planner")[0]["text"]
        self.assertTrue(r["ok"])
        self.assertNotIn("used most", text)
        self.assertIn("the combined reply limit was reached while thinking was on", text)
        self.assertIn("Turn thinking off", text)


class Slow(http.server.BaseHTTPRequestHandler):
    """A non-streamed reply. mode "trickle": 8 bytes every 25 ms (each read well inside the socket
    timeout); "stall": headers, then nothing."""
    mode, started, gone = "trickle", None, None

    def log_message(self, *a):
        pass

    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        data = reply("done")
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.flush()
        Slow.started.set()
        try:
            if Slow.mode == "stall":
                self.connection.settimeout(5)
                if self.rfile.read(1) == b"":  # returns when the client closes its end
                    Slow.gone.set()
                return
            for i in range(0, len(data), 8):
                self.wfile.write(data[i:i + 8])
                self.wfile.flush()
                time.sleep(0.025)
        except (OSError, ConnectionError):
            Slow.gone.set()


class NonStreamDeadline(unittest.TestCase):
    def setUp(self):
        Slow.started, Slow.gone = threading.Event(), threading.Event()
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Slow)
        threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)
        original, self.model = provider(Fake())
        self.p = ollama.OllamaProvider(dataclasses.replace(original.cfg, base_url="http://127.0.0.1:%d" % self.srv.server_port),
                                       ollama.loopback_transport)

    def attempt(self, timeout_s, cancelled=None):
        at = time.monotonic()
        try:
            r = self.p.attempt(AttemptRequest("hi", model=self.model, timeout_s=timeout_s, cancelled=cancelled), None)
            out = r.text
        except ProviderError as ex:
            out = ex.category
        return out, time.monotonic() - at

    def helpers(self):
        return [t for t in threading.enumerate() if t.name == "ollama-call" and t.is_alive()]

    def test_a_normal_reply_still_arrives(self):
        Slow.mode = "trickle"  # about 0.7 s in all, well inside the deadline
        self.assertEqual(self.attempt(10)[0], "done")
        self.assertEqual(self.helpers(), [])

    def test_the_deadline_bounds_a_trickling_reply(self):
        Slow.mode = "trickle"  # each 8-byte read is inside the 0.3 s socket timeout; the whole takes ~0.7 s
        out, seconds = self.attempt(0.3)
        self.assertEqual(out, "timeout", "Codex's probe: before A109D this returned 'done' after ~0.7 s")
        self.assertLess(seconds, 0.6)
        self.assertTrue(Slow.gone.wait(3), "the connection was closed")
        self.assertEqual(self.helpers(), [], "the helper thread ended")

    def test_the_deadline_bounds_a_stalled_reply_and_cancel_works_there_too(self):
        Slow.mode = "stall"
        out, seconds = self.attempt(0.3)
        self.assertEqual(out, "timeout")
        self.assertLess(seconds, 0.6)
        self.assertTrue(Slow.gone.wait(3), "the connection was closed")
        self.assertEqual(self.helpers(), [])
        Slow.started.clear()
        Slow.gone.clear()
        stop = threading.Event()
        threading.Thread(target=lambda: Slow.started.wait(5) and stop.set(), daemon=True).start()
        out, seconds = self.attempt(30, stop.is_set)
        self.assertEqual(out, "cancelled")
        self.assertLess(seconds, 2)
        self.assertTrue(Slow.gone.wait(3))
        self.assertEqual(self.helpers(), [])


class AgentDeadline(AgentCase):
    def test_an_agent_task_fails_plainly_at_the_deadline(self):
        """An agent's local call never streams: a reply that never comes ends at the provider's
        timeout_s (here 1 s): the attempt is logged as "timeout", the run fails with the wrapper's
        plain reason (Local only: nothing else is tried) and is logged; the helper ends."""
        release = threading.Event()
        self.addCleanup(release.set)

        def never(url, headers, body, timeout, stream=False):
            release.wait(30)
            return 200, reply("too late")
        self.local = never
        d = agent_cfg()
        d["providers"]["ollama"]["timeout_s"] = 1
        self.make()
        at = time.monotonic()
        r = self.go(eng=self.engine(d))
        self.assertEqual((r["ok"], r["reason"]), (False, "all_failed"))
        self.assertLess(time.monotonic() - at, 4, "the deadline plus the helper's join limit at most")
        self.assertEqual([x[0] for x in self.conn.execute("SELECT outcome FROM call_log WHERE provider = 'ollama' "
                                                          "AND attempt_no > 0")], ["timeout"])
        self.assertIn("name=planner,why=all_failed", self.logged("agent_failed"))
        release.set()
        for t in [t for t in threading.enumerate() if t.name == "ollama-call"]:
            t.join(3)
        self.assertEqual([t for t in threading.enumerate() if t.name == "ollama-call" and t.is_alive()], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
