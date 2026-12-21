"""A109C: Codex's A109 Parts 1-2 findings (60_AUDIT/AUDIT_20261029_a109_parts12.md), each audit probe
turned into an assertion of the CORRECT behaviour. FAKE local transports and a loopback test server
only: no Ollama, no model, no network.

- P12-01: an accepted Cancel is final and belongs to its own question (two questions, two cancels);
  a Cancel accepted after the model answered but before the reply is stored is honoured; a Cancel
  that arrives while the reply is being stored waits for it and is refused; clearing the chat
  while an answer streams never attaches that answer to a new question. One stored reply per
  question in every schedule.
- P12-02: a failing thinking write leaves exactly one stored reply and is logged plainly.
- P12-03: check-ai.ps1 never prints unfinished thinking as the answer (both shells).
- P12-04: a streamed attempt stops within a moment of Cancel and at its wall-clock deadline, even
  while a line trickles in byte by byte or nothing arrives at all, and the connection is closed.
- P12-05 (D50): one combined reply budget; a reply cut off at it is said plainly; "Answer without
  thinking" is CJ's explicit, logged click that makes one new call with think false; nothing is
  retried by itself.
"""
import http.server
import json
import os
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_a109_local_ai as a109  # noqa: E402  (modules, not classes: their tests are not re-run here)
import test_check_ai  # noqa: E402
from test_a109_local_ai import SECRET_THOUGHT, Fake, FakeStream, provider, reply  # noqa: E402
from test_check_ai import FakeOllama  # noqa: E402
from test_deploy_ps import shells  # noqa: E402
import test_sphere_chat  # noqa: E402
from jarvis_engine import actionlog, agents, brain, chat, config, local, ollama, wrapper  # noqa: E402
from jarvis_engine.openai_compat import AttemptRequest, ProviderError  # noqa: E402


class Chat(test_sphere_chat.ChatCase):  # A109's helper only
    stream_engine = a109.Chat.stream_engine


def replies_to(conn, mid):
    return [m for m in chat.history(conn) if m["reply_to"] == mid]


def codes(conn):
    return [r["code"] for r in actionlog.rows(conn, limit=1000)]


class Cancels(Chat):
    def setUp(self):
        super().setUp()
        local.switch(self.c.conn, self.log, True, "cj_cli")

    def test_two_accepted_cancels_each_stop_their_own_question(self):
        ids = [chat.send(self.c.conn, self.log, s, "cj_gui", origin=None) for s in ("first", "second")]

        def during(i):
            if i == 2:
                with self.store.connect() as conn:
                    for mid in ids:
                        chat.cancel(conn, actionlog.ActionLog(conn, ()), mid, "cj_gui")
        self.c.models_engine = self.stream_engine(FakeStream(during=during))
        self.c.tick()
        self.assertTrue(self.c.settle(10))
        self.c.tick()
        self.assertTrue(self.c.settle(10))
        first, second = replies_to(self.c.conn, ids[0]), replies_to(self.c.conn, ids[1])
        self.assertEqual([(m["text"], m["state"]) for m in first], [("Hello" + chat.STOPPED_HERE, "done")])
        self.assertEqual([(m["text"], m["state"]) for m in second], [(chat.STOPPED, "refused")])
        self.assertIsNone(self.c.conn.execute("SELECT 1 FROM engine_state WHERE key LIKE ?",
                                              (chat.CANCEL_PREFIX + "%",)).fetchone(), "both marks cleared")

    def test_a_cancel_accepted_after_the_answer_came_is_honoured(self):
        mid = chat.send(self.c.conn, self.log, "first", "cj_gui", origin=None)
        self.c.models_engine = self.stream_engine(FakeStream())
        original, seen = wrapper.call, {}

        def call(*a, **kw):  # the model has answered; CJ's Cancel lands before the reply is stored
            res = original(*a, **kw)
            with self.store.connect() as other:
                seen["accepted"] = chat.cancel(other, actionlog.ActionLog(other, ()), mid, "cj_gui")
            return res
        with mock.patch.object(wrapper, "call", call):
            self.c.tick()
            self.assertTrue(self.c.settle(10))
        self.assertEqual(seen["accepted"], mid)
        rows = replies_to(self.c.conn, mid)
        self.assertEqual(len(rows), 1, "one stored reply")
        self.assertEqual((rows[0]["text"], rows[0]["state"]), ("Hello, CJ. All quiet." + chat.STOPPED_HERE, "done"),
                         "the accepted Cancel wins: the reply says it was stopped")
        self.assertIn("chat_stopped", codes(self.c.conn))
        self.assertNotIn("chat_answered", codes(self.c.conn))
        # the call log records the provider attempt itself (append-only once final): the model did answer
        self.assertEqual(self.c.conn.execute("SELECT outcome FROM call_log WHERE provider = 'ollama' AND attempt_no > 0")
                         .fetchone()[0], "ok")

    def test_a_cancel_during_the_store_waits_and_is_refused(self):
        mid = chat.send(self.c.conn, self.log, "first", "cj_gui", origin=None)
        self.c.models_engine = self.stream_engine(FakeStream())
        original, box = chat._still_waiting, {}

        def cancel_now():
            with self.store.connect() as other:
                try:
                    chat.cancel(other, actionlog.ActionLog(other, ()), mid, "cj_gui")
                    box["result"] = "accepted"
                except chat.ChatRefused as ex:
                    box["result"] = ex.code

        def still_waiting(conn, msg):
            if conn.in_transaction and "thread" not in box:  # inside _final(), holding the write lock
                box["thread"] = threading.Thread(target=cancel_now)
                box["thread"].start()
                time.sleep(0.4)
                box["blocked"] = box["thread"].is_alive()
            return original(conn, msg)
        with mock.patch.object(chat, "_still_waiting", still_waiting):
            self.c.tick()
            self.assertTrue(self.c.settle(10))
        box["thread"].join(30)
        self.assertTrue(box["blocked"], "the Cancel waited for the reply to be stored")
        self.assertEqual(box["result"], "not_waiting", "then it is refused, not accepted and lost")
        rows = replies_to(self.c.conn, mid)
        self.assertEqual([(m["text"], m["state"]) for m in rows], [("Hello, CJ. All quiet.", "done")])
        self.assertNotIn("chat_cancelled", codes(self.c.conn))

    def test_the_api_refuses_a_cancel_once_the_reply_is_stored(self):
        mid, r = self.ask("hi")
        with self.assertRaises(chat.ChatRefused) as cm:
            chat.cancel(self.c.conn, self.log, mid, "cj_gui")
        self.assertEqual(cm.exception.code, "not_waiting")  # the dashboard shows this as 409, nothing changed
        self.assertEqual(len(replies_to(self.c.conn, mid)), 1)

    def test_clear_while_streaming_never_answers_the_new_question_with_the_old_answer(self):
        mid = chat.send(self.c.conn, self.log, "old question", "cj_gui", origin=None)
        box = {}

        def during(i):
            if i == 2 and "new" not in box:
                with self.store.connect() as conn:
                    log = actionlog.ActionLog(conn, ())
                    chat.clear(conn, log, "cj_gui")
                    box["new"] = chat.send(conn, log, "entirely new question", "cj_gui", origin=None)
        self.c.models_engine = self.stream_engine(FakeStream(parts=("OLD ANSWER",), during=during))
        self.c.tick()
        self.assertTrue(self.c.settle(10))
        self.assertEqual(replies_to(self.c.conn, box["new"]), [], "the old answer was dropped, not attached")
        self.c.models_engine = self.stream_engine(FakeStream(parts=("NEW ANSWER",)))
        self.c.tick()
        self.assertTrue(self.c.settle(10))
        rows = chat.history(self.c.conn)
        self.assertEqual([(m["role"], m["text"]) for m in rows],
                         [("user", "entirely new question"), ("jarvis", "NEW ANSWER")])
        del mid


class ThinkingStore(Chat):
    def test_a_failing_thinking_write_leaves_one_reply_and_is_logged(self):
        local.switch(self.c.conn, self.log, True, "cj_cli")
        brain.set_local_option(self.c.conn, self.log, "keep_thinking", True, "cj_gui")
        self.c.models_engine = self.stream_engine(FakeStream())
        put = chat._put

        def broken(conn, key, value):
            if key == chat.THINKING_KEY:
                raise OSError("injected thinking-write failure")
            return put(conn, key, value)
        with mock.patch.object(chat, "_put", broken):
            mid, _ = self.ask("hi")
        rows = replies_to(self.c.conn, mid)
        self.assertEqual([(m["text"], m["state"]) for m in rows], [("Hello, CJ. All quiet.", "done")])
        self.assertEqual(chat.history(self.c.conn)[0]["state"], "done")
        self.assertIn("chat_thinking_not_kept", codes(self.c.conn))
        self.assertNotIn("chat_failed", codes(self.c.conn))
        self.assertIsNone(chat.thinking_of(self.c.conn))

    def test_an_unexpected_failure_after_the_reply_never_adds_a_second(self):
        local.switch(self.c.conn, self.log, True, "cj_cli")
        self.c.models_engine = self.stream_engine(FakeStream())
        original = chat._final

        def then_fail(*a, **kw):
            out = original(*a, **kw)
            if a[3] != chat.FAILED:
                raise RuntimeError("after the store")
            return out
        with mock.patch.object(chat, "_final", then_fail):
            mid, _ = self.ask("hi")
        self.assertEqual([m["text"] for m in replies_to(self.c.conn, mid)], ["Hello, CJ. All quiet."])
        self.assertIn("chat_failed", codes(self.c.conn), "the failure itself is still logged")


class CheckAiThinking(unittest.TestCase):  # CheckAi's loopback fake, without re-running its tests here
    setUp, run_ps = test_check_ai.CheckAi.setUp, test_check_ai.CheckAi.run_ps

    def test_unfinished_thinking_is_never_printed_as_the_answer(self):
        found = shells()
        if not found:
            self.skipTest("no PowerShell")
        for shell in found:
            with self.subTest(shell=os.path.basename(shell)):
                FakeOllama.reply = {"message": {"content": "<think>" + SECRET_THOUGHT}, "done": True, "done_reason": "length"}
                r = self.run_ps(shell, "-Run", "-Model", "qwen3:8b")
                self.assertEqual(r.returncode, 1)
                self.assertNotIn(SECRET_THOUGHT, r.stdout + r.stderr)
                self.assertIn("RUN: NO ANSWER: the model used its whole budget thinking", r.stdout)
                self.assertNotIn("RUN: OK", r.stdout)
                FakeOllama.reply = {"message": {"content": "<think>a</think> Ready.<think>" + SECRET_THOUGHT}, "done": True,
                                    "done_reason": "length"}
                r = self.run_ps(shell, "-Run", "-Model", "qwen3:8b")
                self.assertEqual(r.returncode, 0)
                self.assertIn("Its answer: Ready.", r.stdout)
                self.assertNotIn(SECRET_THOUGHT, r.stdout + r.stderr)


class Trickle(http.server.BaseHTTPRequestHandler):
    """mode "dribble": one byte of a line every 25 ms; "stall": headers, then nothing."""
    mode, started, gone = "dribble", None, None

    def log_message(self, *a):
        pass

    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        self.send_response(200)
        self.end_headers()
        self.wfile.flush()
        Trickle.started.set()
        line = json.dumps({"message": {"content": "answer"}, "done": True}).encode() + b"\n"
        try:
            if Trickle.mode == "stall":
                self.connection.settimeout(5)
                if self.rfile.read(1) == b"":  # returns when the client closes its end
                    Trickle.gone.set()
                return
            for b in line:
                self.wfile.write(bytes([b]))
                self.wfile.flush()
                time.sleep(0.025)
        except (OSError, ConnectionError):
            Trickle.gone.set()


class StreamDeadline(unittest.TestCase):
    def setUp(self):
        Trickle.started, Trickle.gone = threading.Event(), threading.Event()
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Trickle)
        threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)
        original, _ = provider(Fake())
        import dataclasses
        self.p = ollama.OllamaProvider(dataclasses.replace(original.cfg, base_url="http://127.0.0.1:%d" % self.srv.server_port),
                                       ollama.loopback_transport)

    def run_attempt(self, timeout_s, cancelled):
        out = {}

        def go():
            at = time.monotonic()
            try:
                self.p.attempt(AttemptRequest("hi", timeout_s=timeout_s, on_chunk=lambda s: None, cancelled=cancelled), None)
                out["reason"] = "ok"
            except ProviderError as ex:
                out["reason"] = ex.category
            out["seconds"] = time.monotonic() - at
        t = threading.Thread(target=go, daemon=True)
        t.start()
        return t, out

    def helpers(self):
        return [t for t in threading.enumerate() if t.name == "ollama-stream" and t.is_alive()]

    def test_cancel_stops_a_trickling_line_at_once(self):
        Trickle.mode, stop = "dribble", threading.Event()
        t, out = self.run_attempt(30, stop.is_set)
        self.assertTrue(Trickle.started.wait(5))
        stop.set()
        at = time.monotonic()
        t.join(1)
        self.assertFalse(t.is_alive(), "the attempt returned within a second of Cancel")
        self.assertLess(time.monotonic() - at, 0.5)
        self.assertEqual(out["reason"], "cancelled")
        self.assertTrue(Trickle.gone.wait(3), "the connection was closed")
        self.assertEqual(self.helpers(), [], "the helper thread ended")

    def test_the_deadline_bounds_a_trickling_line(self):
        Trickle.mode = "dribble"  # the whole line takes about 1.3 s; the deadline is 0.3 s
        t, out = self.run_attempt(0.3, None)
        t.join(3)
        self.assertEqual(out["reason"], "timeout")
        self.assertLess(out["seconds"], 0.8)
        self.assertTrue(Trickle.gone.wait(3))
        self.assertEqual(self.helpers(), [])

    def test_the_deadline_bounds_a_stalled_reply_and_cancel_works_there_too(self):
        Trickle.mode = "stall"
        t, out = self.run_attempt(0.3, None)
        t.join(3)
        self.assertEqual(out["reason"], "timeout")
        self.assertLess(out["seconds"], 0.8)
        self.assertTrue(Trickle.gone.wait(3), "the connection was closed")
        Trickle.started.clear()
        Trickle.gone.clear()
        stop = threading.Event()
        t, out = self.run_attempt(30, stop.is_set)
        self.assertTrue(Trickle.started.wait(5))
        stop.set()
        t.join(1)
        self.assertEqual(out["reason"], "cancelled")
        self.assertLess(out["seconds"], 2)
        self.assertTrue(Trickle.gone.wait(3))
        self.assertEqual(self.helpers(), [])


def cut_transport(bodies, answer="The first half of"):
    """With think on: thinking, part of an answer, then Ollama stops at num_predict (done_reason
    "length"). With think off: a full answer."""
    def t(url, headers, body, timeout, stream=False):
        b = json.loads(body)
        bodies.append(b)
        if b["think"]:
            parts = [{"message": {"content": "", "thinking": SECRET_THOUGHT}, "done": False}]
            if answer:
                parts.append({"message": {"content": answer}, "done": False})
            parts.append({"message": {"content": ""}, "done": True, "done_reason": "length", "eval_count": 4896})
        else:
            parts = [{"message": {"content": "The whole answer."}, "done": False},
                     {"message": {"content": ""}, "done": True, "done_reason": "stop"}]
        lines = [json.dumps(x).encode() + b"\n" for x in parts]
        return 200, (iter(lines) if stream else None)
    return t


class SharedBudget(Chat):
    def setUp(self):
        super().setUp()
        local.switch(self.c.conn, self.log, True, "cj_cli")
        self.model = config.load().providers["ollama"].model
        brain.set_local_option(self.c.conn, self.log, "think", True, "cj_gui", model=self.model)
        self.bodies = []

    def test_the_adapter_sends_one_combined_budget_and_marks_a_cut_off_reply(self):
        f = Fake(reply("half an answer", thinking=SECRET_THOUGHT, done_reason="length", eval_count=4896))
        p, m = provider(f)
        r = p.attempt(AttemptRequest("hi", max_tokens=800, think=True, think_budget=4096, model=m), None)
        self.assertEqual(f.bodies[0]["options"], {"num_predict": 4896}, "Ollama's ONE limit: answer + thinking")
        self.assertEqual((r.cut_off, r.used_thinking), (True, True))
        f.body = reply("a whole answer")
        r = p.attempt(AttemptRequest("hi", max_tokens=800, model=m), None)
        self.assertEqual((r.cut_off, r.used_thinking), (False, False))
        f.body = reply("", thinking="all of it", done_reason="length")
        with self.assertRaises(ProviderError) as cm:
            p.attempt(AttemptRequest("hi", max_tokens=800, think=True, think_budget=4096, model=m), None)
        self.assertEqual(cm.exception.category, "empty_thinking")

    def test_a_cut_off_answer_says_so_and_offers_one_explicit_answer_without_thinking(self):
        self.c.models_engine = self.stream_engine(cut_transport(self.bodies))
        mid, r = self.ask("Plan my week")
        self.assertEqual(len(self.bodies), 1, "one call: nothing retried by itself (D3)")
        self.assertEqual((self.bodies[0]["think"], self.bodies[0]["options"]["num_predict"]),
                         (True, brain.CHAT_MAX_TOKENS + brain.think_budget(self.c.conn)))
        self.assertEqual(r["text"], "The first half of" + chat.CUT_THINKING)
        self.assertEqual((r["draft"], r["draft_state"]), (chat.NO_THINK_OFFER, "waiting"))
        self.assertNotIn(SECRET_THOUGHT, json.dumps(chat.history(self.c.conn)))
        ah = agents.Home(self.c.home, self.c.allowed_base, self.c.resolver)
        self.assertEqual(chat.draft_kind(self.c.conn, r["id"]), "no_think")
        new = chat.confirm(self.c.conn, self.log, ah, r["id"], "cj_gui")
        self.assertIn("chat_answer_without_thinking", codes(self.c.conn))
        with self.assertRaises(chat.ChatRefused):
            chat.confirm(self.c.conn, self.log, ah, r["id"], "cj_gui")  # one click, one new call
        self.c.tick()
        self.assertTrue(self.c.settle(10))
        self.assertEqual(len(self.bodies), 2)
        self.assertEqual((self.bodies[1]["think"], self.bodies[1]["options"]["num_predict"]), (False, brain.CHAT_MAX_TOKENS),
                         "the new call: think false, the chat's answer budget")
        again = replies_to(self.c.conn, new)
        self.assertEqual([(m["text"], m["draft"]) for m in again], [("The whole answer.", None)])
        self.assertEqual(chat.history(self.c.conn)[-2]["text"], "Plan my week", "the same question, asked again")
        self.assertIsNone(self.c.conn.execute("SELECT 1 FROM engine_state WHERE key LIKE ?",
                                              (chat.NO_THINK_PREFIX + "%",)).fetchone())
        del mid

    def test_an_empty_answer_after_thinking_offers_it_but_never_twice(self):
        self.c.models_engine = self.stream_engine(cut_transport(self.bodies, answer=""))
        _, r = self.ask("Hello?")
        self.assertEqual((r["text"], r["state"], r["draft"]), (chat.AI_OFF["empty_thinking"], "refused", chat.NO_THINK_OFFER))
        self.assertNotEqual(chat.AI_OFF["empty_thinking"], chat.FAILED)

        def always(url, headers, body, timeout, stream=False):  # a model that thinks even when told not to
            self.bodies.append(json.loads(body))
            return 200, iter([json.dumps({"message": {"content": "", "thinking": "x"}, "done": True,
                                          "done_reason": "length"}).encode()])
        self.c.models_engine = self.stream_engine(always)
        ah = agents.Home(self.c.home, self.c.allowed_base, self.c.resolver)
        new = chat.confirm(self.c.conn, self.log, ah, r["id"], "cj_gui")
        self.c.tick()
        self.assertTrue(self.c.settle(10))
        last = replies_to(self.c.conn, new)[0]
        self.assertEqual((last["text"], last["draft"]), (chat.AI_OFF["empty_thinking"], None), "no second offer, no loop")

    def test_the_settings_and_model_tab_describe_one_combined_budget(self):
        static = Path(__file__).resolve().parents[1] / "20_SRC" / "jarvis_gui" / "static"
        st = (static / "settings.js").read_text(encoding="utf-8")
        con = (static / "agent-console.js").read_text(encoding="utf-8")
        js = (static / "chat.js").read_text(encoding="utf-8")
        for text in (st, con):
            self.assertNotIn("never starved", text)
            self.assertNotIn("on top of the answer", text)
            self.assertIn("shared", text)
        self.assertIn("one shared budget", st)
        self.assertIn("One combined reply budget", con)
        self.assertIn("Answer without thinking", js)


if __name__ == "__main__":
    unittest.main()
