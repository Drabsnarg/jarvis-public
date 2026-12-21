"""A109-01: local AI fixes, with FAKE local transports only (no Ollama, no model, no network).

CJ's reading on this PC (2026-10-29): qwen3:8b without "think" answered "" after spending its whole
64-token budget thinking; with "think": false it answered. Covered here:
- thinking is OFF by default (every local call sends think false, num_predict = the answer budget);
- "Let the model think" per model (CJ's setting) and per agent (its own, which wins): think true
  with the thinking budget added to the answer's (D50: one combined reply budget, Ollama's single
  num_predict); the thinking is never the answer, an
  inline <think> block is removed, and the thinking comes back only when CJ keeps it;
- an empty answer is a plain reason (empty_thinking / empty_reply), in chat's words too;
- budgets: chat 800, agents 1024 by default; up to 8192 for a Local-only agent, 4096 otherwise, and
  a cloud attempt never gets more than 4096;
- keep_alive on every local call from CJ's setting; the routine model for agents;
- streaming: chunks reach on_chunk (never the thinking), Cancel stops the stream and closes it,
  chat keeps one stored record, the transient stream row is gone afterwards;
- chat sends only CJ's number of recent turns, within a character limit;
- the last local reply's speed is noted (tokens/s, load time);
- the new write APIs (/api/brain local_option, /api/chat cancel) keep the token, Host and Origin
  checks and are logged.
"""
import http.client
import json
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import FakeKeyBackend, remove_fixture, temp_home  # noqa: E402
from test_agents import AgentCase, agent_cfg  # noqa: E402
from test_local_lane import LocalCase  # noqa: E402
from test_sphere_chat import ChatCase  # noqa: E402
from jarvis_engine import actionlog, agents, bench, brain, chat, config, local, ollama, pause, wrapper  # noqa: E402
from jarvis_engine.keystore import KeyStore  # noqa: E402
from jarvis_engine.openai_compat import AttemptRequest, ProviderError  # noqa: E402
from jarvis_gui import plain, runtime, server  # noqa: E402

SECRET_THOUGHT = "PRIVATE-THINKING-0xBEEF"


def reply(content="Hello, how can I help?", thinking="", done_reason="stop", **extra):
    return json.dumps(dict({"message": {"role": "assistant", "content": content, "thinking": thinking},
                            "done": True, "done_reason": done_reason, "prompt_eval_count": 5, "eval_count": 20,
                            "eval_duration": 500_000_000, "load_duration": 1_250_000_000}, **extra)).encode()


class Fake:
    """A non-streaming local transport that records every body."""

    def __init__(self, body=None):
        self.bodies, self.body = [], body or reply()

    def __call__(self, url, headers, body, timeout, stream=False):
        assert not stream, "this fake does not stream"
        self.bodies.append(json.loads(body))
        return 200, self.body


class FakeStream:
    """A streaming local transport: one JSON object per line, thinking first, then the answer.
    `during(i)` runs before line i is handed out (to cancel mid-stream, or look at the page's row)."""

    def __init__(self, parts=("Hello", ", CJ", ". All", " quiet."), thinking=(SECRET_THOUGHT,), during=None):
        self.parts, self.thinking, self.during = parts, thinking, during
        self.bodies, self.closed, self.handed = [], False, 0

    def __call__(self, url, headers, body, timeout, stream=False):
        self.bodies.append(json.loads(body))
        if not stream:
            return 200, reply("".join(self.parts))
        lines = [json.dumps({"message": {"content": "", "thinking": t}, "done": False}).encode() + b"\n"
                 for t in self.thinking]
        lines += [json.dumps({"message": {"content": p}, "done": False}).encode() + b"\n" for p in self.parts]
        lines.append(json.dumps({"message": {"content": ""}, "done": True, "done_reason": "stop", "eval_count": 40,
                                 "eval_duration": 1_000_000_000, "load_duration": 0}).encode() + b"\n")

        def gen():
            try:
                for i, line in enumerate(lines):
                    if self.during:
                        self.during(i)
                    self.handed += 1
                    yield line
            finally:
                self.closed = True
        return 200, gen()


def provider(transport, model="qwen3:8b"):
    cfg = config.load(agent_cfg()).providers["ollama"]
    return ollama.OllamaProvider(cfg, transport), model


class Adapter(unittest.TestCase):
    def test_think_is_off_by_default_and_the_answer_budget_is_the_whole_budget(self):
        f = Fake()
        p, m = provider(f)
        r = p.attempt(AttemptRequest("hi", max_tokens=64, model=m), None)
        self.assertEqual(r.text, "Hello, how can I help?")
        b = f.bodies[0]
        self.assertIs(b["think"], False)
        self.assertEqual((b["options"]["num_predict"], b["stream"]), (64, False))
        self.assertNotIn("keep_alive", b, "only sent when the wrapper gives it")

    def test_thinking_gets_its_own_budget_and_is_never_the_answer(self):
        f = Fake(reply("The answer.", thinking=SECRET_THOUGHT))
        p, m = provider(f)
        r = p.attempt(AttemptRequest("hi", max_tokens=800, model=m, think=True, think_budget=4096), None)
        self.assertEqual((f.bodies[0]["think"], f.bodies[0]["options"]["num_predict"]), (True, 4896))
        self.assertEqual((r.text, r.thinking), ("The answer.", None), "dropped unless asked to keep it")
        r = p.attempt(AttemptRequest("hi", max_tokens=800, model=m, think=True, think_budget=4096, keep_thinking=True), None)
        self.assertEqual((r.text, r.thinking), ("The answer.", SECRET_THOUGHT))
        self.assertNotIn(SECRET_THOUGHT, repr(r.text))

    def test_an_inline_think_block_is_removed(self):
        p, m = provider(Fake(reply("<think>%s</think>\nReady." % SECRET_THOUGHT)))
        self.assertEqual(p.attempt(AttemptRequest("hi", model=m), None).text, "Ready.")
        p, m = provider(Fake(reply("<think>%s, still going" % SECRET_THOUGHT, done_reason="length")))
        with self.assertRaises(ProviderError) as cm:
            p.attempt(AttemptRequest("hi", model=m), None)
        self.assertEqual(cm.exception.category, "empty_thinking")

    def test_cj_s_reading_empty_after_thinking_is_said_plainly(self):
        # the exact shape CJ saw: response "", done_reason "length", 277 thinking characters
        p, m = provider(Fake(reply("", thinking="x" * 277, done_reason="length")))
        with self.assertRaises(ProviderError) as cm:
            p.attempt(AttemptRequest("hi", max_tokens=64, model=m), None)
        self.assertEqual(cm.exception.category, "empty_thinking")
        p, m = provider(Fake(reply("   ")))
        with self.assertRaises(ProviderError) as cm:
            p.attempt(AttemptRequest("hi", model=m), None)
        self.assertEqual(cm.exception.category, "empty_reply")

    def test_speed_numbers(self):
        p, m = provider(Fake())
        self.assertEqual(p.attempt(AttemptRequest("hi", model=m), None).stats,
                         {"tokens_per_s": 40.0, "load_ms": 1250, "tokens": 20})

    def test_streaming_sends_the_answer_so_far_and_never_the_thinking(self):
        f, seen = FakeStream(), []
        p, m = provider(f)
        r = p.attempt(AttemptRequest("hi", model=m, on_chunk=seen.append), None)
        self.assertIs(f.bodies[0]["stream"], True)
        self.assertEqual(seen, ["Hello", "Hello, CJ", "Hello, CJ. All", "Hello, CJ. All quiet."])
        self.assertEqual(r.text, "Hello, CJ. All quiet.")
        self.assertFalse(any(SECRET_THOUGHT in s for s in seen))
        self.assertTrue(f.closed)

    def test_cancel_stops_the_stream_and_closes_it(self):
        state = {"stop": False}
        f = FakeStream(during=lambda i: state.update(stop=i >= 2))
        p, m = provider(f)
        seen = []
        with self.assertRaises(ProviderError) as cm:
            p.attempt(AttemptRequest("hi", model=m, on_chunk=seen.append, cancelled=lambda: state["stop"]), None)
        self.assertEqual(cm.exception.category, "cancelled")
        self.assertTrue(f.closed, "the connection is closed at once")
        self.assertLess(f.handed, 6, "it stopped mid-stream")

    def test_a_bad_stream_line_is_a_failure_not_a_crash(self):
        def t(url, headers, body, timeout, stream=False):
            return 200, iter([b"not json\n"])
        p, m = provider(t)
        with self.assertRaises(ProviderError) as cm:
            p.attempt(AttemptRequest("hi", model=m, on_chunk=lambda s: None), None)
        self.assertEqual(cm.exception.category, "bad_response")

        def unfinished(url, headers, body, timeout, stream=False):
            return 200, iter([json.dumps({"message": {"content": "Hel"}, "done": False}).encode()])
        p, m = provider(unfinished)
        with self.assertRaises(ProviderError):
            p.attempt(AttemptRequest("hi", model=m, on_chunk=lambda s: None), None)


class Wrapper(LocalCase):
    def body(self):
        return self.local.calls[-1][1]

    def test_defaults_think_off_keep_alive_30m(self):
        self.switch(True)
        self.assertTrue(self.call(self.engine()).ok)
        b = self.body()
        # v1.1.23 item 2a: by default no keep_alive is sent (the host's OLLAMA_KEEP_ALIVE applies)
        self.assertEqual((b["think"], b.get("keep_alive"), b["options"]["num_predict"]), (False, None, 1024))

    def test_cj_s_settings_reach_the_call_and_are_logged(self):
        self.switch(True)
        model = config.load(agent_cfg()).providers["ollama"].model
        for value, sent in (("off", 0), ("4h", "4h"), ("always", -1), ("30m", "30m")):
            brain.set_local_option(self.conn, self.log, "keep_alive", value, "cj_gui")
            self.call(self.engine())
            self.assertEqual(self.body()["keep_alive"], sent, value)
        brain.set_local_option(self.conn, self.log, "think", True, "cj_gui", model=self.body()["model"])
        brain.set_local_option(self.conn, self.log, "think_budget", 2048, "cj_gui")
        self.call(self.engine())
        self.assertEqual((self.body()["think"], self.body()["options"]["num_predict"]), (True, 1024 + 2048))
        res = wrapper.call("private", "hello", agent="jarvis", purpose="summary", engine=self.engine(), think=False)
        self.assertTrue(res.ok)
        self.assertEqual((self.body()["think"], self.body()["options"]["num_predict"]), (False, 1024), "the call's own choice wins")
        details = [r["detail"] for r in actionlog.rows(self.conn) if r["code"] == "brain"]
        for d in ("keep_alive=4h", "think_budget=2048"):
            self.assertIn(d, details)
        self.assertTrue(any(d.startswith("think:") and d.endswith("=on") for d in details))
        del model

    def test_only_cj_changes_them_and_bad_values_are_refused(self):
        with self.assertRaises(Exception):
            brain.set_local_option(self.conn, self.log, "keep_alive", "4h", "core")
        for name, value, kw in (("keep_alive", "1y", {}), ("think_budget", 10, {}), ("think_budget", True, {}),
                                ("chat_turns", 99, {}), ("think", "yes", {"model": "qwen3:8b"}), ("think", True, {}),
                                ("routine_model", "not-installed:1b", {}), ("keep_thinking", 1, {}), ("other", 1, {})):
            with self.subTest(name=name, value=value), self.assertRaises(brain.BrainRefused):
                brain.set_local_option(self.conn, self.log, name, value, "cj_gui", **kw)

    def test_an_empty_answer_has_its_own_reason_and_the_log_keeps_its_fixed_outcomes(self):
        self.switch(True)
        self.local = lambda *a, **k: (200, reply("", thinking=SECRET_THOUGHT, done_reason="length"))
        res = self.call(self.engine())
        self.assertEqual((res.ok, res.reason), (False, "empty_thinking"))
        row = self.conn.execute("SELECT outcome, tokens_out FROM call_log WHERE provider = 'ollama' ORDER BY id DESC").fetchone()
        self.assertEqual(row[0], "bad_response")
        self.local = lambda *a, **k: (200, reply(""))
        self.assertEqual(self.call(self.engine()).reason, "empty_reply")

    def test_thinking_comes_back_only_when_cj_keeps_it_and_is_never_logged(self):
        self.switch(True)
        self.local = lambda *a, **k: (200, reply("Answer.", thinking=SECRET_THOUGHT))
        res = self.call(self.engine())
        self.assertEqual((res.text, res.thinking), ("Answer.", None))
        brain.set_local_option(self.conn, self.log, "keep_thinking", True, "cj_gui")
        res = self.call(self.engine())
        self.assertEqual((res.text, res.thinking), ("Answer.", SECRET_THOUGHT))
        self.assertNotIn(SECRET_THOUGHT, repr(res))
        dump = "\n".join(str(tuple(r)) for t in ("call_log", "action_log", "engine_state")
                         for r in self.conn.execute("SELECT * FROM %s" % t))
        self.assertNotIn(SECRET_THOUGHT, dump, "never in the call log, the action log or the settings")

    def test_the_last_speed_is_noted(self):
        self.switch(True)
        self.local = lambda *a, **k: (200, reply())
        self.call(self.engine())
        sp = brain.last_speed(self.conn)
        self.assertEqual((sp["tokens_per_s"], sp["load_ms"], sp["tokens"]), (40.0, 1250, 20))
        self.assertEqual(brain.local_options(self.conn)["last_speed"]["tokens_per_s"], 40.0)

    def test_a_cloud_attempt_never_gets_more_than_4096(self):
        seen = []

        def cloud(url, headers, body, timeout):
            seen.append(json.loads(body)["max_tokens"])
            return 200, json.dumps({"choices": [{"message": {"content": "cloud"}}]}).encode()
        res = wrapper.call("web", "hello", agent="jarvis", purpose="summary", engine=self.engine(cloud=cloud),
                           max_tokens=8192)
        self.assertTrue(res.ok)
        self.assertEqual(seen, [4096])

    def test_a_stream_cancelled_by_cj_tries_nothing_else(self):
        self.switch(True)
        f = FakeStream()
        self.local = f
        res = wrapper.call("private", "hello", agent="jarvis", purpose="summary", engine=self.engine(),
                           on_chunk=lambda s: None, cancelled=lambda: True)
        self.assertEqual((res.ok, res.reason, res.attempts), (False, "cancelled", 1))
        self.assertEqual(self.conn.execute("SELECT outcome FROM call_log WHERE attempt_no > 0 ORDER BY id DESC").fetchone()[0],
                         "abandoned")


    def test_the_bench_runs_without_thinking_and_says_why_an_answer_is_empty(self):
        self.switch(True)
        doc = {"lane": "private", "purpose": "summary", "cases": [{"id": "a", "prompt": "hi", "expect": {"contains": ["local"]}}]}
        res = bench.run(doc, self.engine(), local_on=True)
        self.assertEqual((res["passed"], self.body()["think"]), (1, False))
        self.local = lambda *a, **k: (200, reply("", thinking="hmm", done_reason="length"))
        res = bench.run(doc, self.engine(), local_on=True)
        self.assertEqual(res["cases"][0]["failed"], ["no_answer:empty_thinking"])


class Agents(AgentCase):
    def test_budgets_local_8192_cloud_4096(self):
        self.make(model="local", caps={"max_tokens": 8192})
        self.assertEqual(agents.get(self.conn, self.ah, "planner")["caps"]["max_tokens"], 8192)
        with self.assertRaises(agents.AgentRefused) as cm:
            agents.edit(self.conn, self.log, self.ah, "planner", {"model": "claude"}, "cj_gui")
        self.assertEqual(cm.exception.code, "bad_caps", "above 4096 only while Local only")
        for model in ("auto", "free", "claude"):
            with self.subTest(model=model), self.assertRaises(agents.AgentRefused):
                agents.clean_spec({"name": "x" + model, "model": model, "caps": {"max_tokens": 4097}})
        self.assertEqual(agents.clean_spec({"name": "ok-cloud", "model": "claude", "caps": {"max_tokens": 4096}})["caps"]["max_tokens"], 4096)
        with self.assertRaises(agents.AgentRefused):
            agents.clean_spec({"name": "too-big", "model": "local", "caps": {"max_tokens": 8193}})
        self.assertEqual(agents.clean_spec({"name": "fresh"})["caps"]["max_tokens"], 1024)

    def test_its_own_think_setting_and_budget(self):
        self.make()
        self.go()
        b = self.local.calls[-1][1]
        self.assertEqual((b["think"], b["options"]["num_predict"]), (False, 1024), "off by default")
        brain.set_local_option(self.conn, self.log, "think", True, "cj_gui", model=b["model"])
        self.go()
        self.assertIs(self.local.calls[-1][1]["think"], False, "the agent's own setting (off) wins")
        agents.edit(self.conn, self.log, self.ah, "planner", {"think": True, "think_budget": 2048}, "cj_gui")
        self.go()
        b = self.local.calls[-1][1]
        self.assertEqual((b["think"], b["options"]["num_predict"]), (True, 1024 + 2048))
        for bad in ({"think": "yes"}, {"think_budget": 100}, {"think_budget": 20000}):
            with self.subTest(bad=bad), self.assertRaises(agents.AgentRefused):
                agents.edit(self.conn, self.log, self.ah, "planner", bad, "cj_gui")

    def test_agents_use_the_routine_model(self):
        self.make()
        brain.record_models(self.conn, True, ["qwen3:8b", "llama3.2:3b"])
        brain.set_local_model(self.conn, self.log, "qwen3:8b", "cj_gui")
        self.go()
        self.assertEqual(self.local.calls[-1][1]["model"], "qwen3:8b", "no routine model: the chat's")
        brain.set_local_option(self.conn, self.log, "routine_model", "llama3.2:3b", "cj_gui")
        r = self.go()
        self.assertEqual((self.local.calls[-1][1]["model"], r["model"]), ("llama3.2:3b", "llama3.2:3b"))
        # ADR-112 policy flip (D106): an AUTO call may now be served by an enabled free_cloud provider (Groq leads
        # this fixture's agents chain), so the control call that checks the chat's model is forced to local
        n = len(self.local.calls)
        res = wrapper.call("agents", "hello", agent="jarvis", purpose="agent_run", engine=self.engine(), mode="local")
        self.assertTrue(res.ok)
        self.assertEqual(len(self.local.calls), n + 1, "the forced-local call reached the local model")
        self.assertEqual(self.local.calls[-1][1]["model"], "qwen3:8b", "other calls keep the chat's model")
        auto = wrapper.call("agents", "hello", agent="jarvis", purpose="agent_run", engine=self.engine())
        self.assertEqual((auto.ok, auto.provider), (True, "groq"), "D106: an auto call may use enabled free cloud")
        self.assertEqual(len(self.local.calls), n + 1, "and then no local call is made")

    def test_kept_thinking_is_written_apart_from_the_answer(self):
        self.make()
        self.local = lambda *a, **k: (200, reply("Monday: gym.", thinking=SECRET_THOUGHT))
        r = self.go()
        text = agents.results(self.ah, "planner")[0]["text"]
        self.assertTrue(r["ok"])
        self.assertNotIn(SECRET_THOUGHT, text)
        brain.set_local_option(self.conn, self.log, "keep_thinking", True, "cj_gui")
        name = self.go()["result"]
        text = next(r["text"] for r in agents.results(self.ah, "planner") if r["file"] == name)
        answer, _, kept = text.partition("## The model's thinking")
        self.assertIn("Monday: gym.", answer)
        self.assertNotIn(SECRET_THOUGHT, answer)
        self.assertIn(SECRET_THOUGHT, kept)

    def test_an_empty_answer_is_the_run_s_plain_reason(self):
        self.make()
        self.local = lambda *a, **k: (200, reply("", thinking="hmm", done_reason="length"))
        self.assertEqual(self.go()["reason"], "empty_thinking")


class Chat(ChatCase):
    def stream_engine(self, fake):
        return wrapper.Engine(config.load(), self.store, pause.PauseSwitch(self.store), KeyStore(FakeKeyBackend({})),
                              transport=lambda *a: (500, b""), runner=lambda *a: (1, ""), local_transport=fake)

    def test_a_streamed_answer_is_shown_as_it_comes_and_stored_once(self):
        local.switch(self.c.conn, self.log, True, "cj_cli")
        shown = []

        def during(i):
            with self.store.connect() as conn:
                s = chat.streaming(conn)
                shown.append(s and s["text"])
        f = FakeStream(during=during)
        self.c.models_engine = self.stream_engine(f)
        with mock.patch.object(chat, "STREAM_EVERY_S", 0):
            mid, r = self.ask("How are you?")
        self.assertEqual((r["text"], r["state"], r["reply_to"]), ("Hello, CJ. All quiet.", "done", mid))
        self.assertEqual([m["role"] for m in chat.history(self.c.conn)], ["user", "jarvis"], "one stored record")
        self.assertIn("Hello, CJ", shown)
        self.assertFalse(any(s and SECRET_THOUGHT in s for s in shown), "the page never sees the thinking")
        self.assertIsNone(chat.streaming(self.c.conn), "the transient row is gone")
        b = f.bodies[0]
        # v1.1.23 item 2a: by default no keep_alive is sent (the host's OLLAMA_KEEP_ALIVE applies)
        self.assertEqual((b["stream"], b["think"], b.get("keep_alive"), b["options"]["num_predict"]), (True, False, None, 800))
        self.assertNotIn(SECRET_THOUGHT, json.dumps(chat.history(self.c.conn)))

    def test_cancel_keeps_what_came_and_says_so(self):
        local.switch(self.c.conn, self.log, True, "cj_cli")
        box = {}

        def during(i):
            if i == 3:  # CJ clicks Cancel after the first two words
                with self.store.connect() as conn:
                    chat.cancel(conn, actionlog.ActionLog(conn, ()), box["mid"], "cj_gui")
        f = FakeStream(during=during)
        self.c.models_engine = self.stream_engine(f)
        box["mid"] = chat.send(self.c.conn, self.log, "Tell me everything", "cj_gui", origin=None)
        self.c.tick()
        self.assertTrue(self.c.settle(10))
        r = chat.history(self.c.conn)[-1]
        self.assertEqual((r["text"], r["state"]), ("Hello, CJ" + chat.STOPPED_HERE, "done"))
        self.assertTrue(f.closed)
        self.assertIn("chat_cancelled", [x["code"] for x in actionlog.rows(self.c.conn)])
        self.assertIsNone(self.c.conn.execute("SELECT 1 FROM engine_state WHERE key LIKE ?",
                                              (chat.CANCEL_PREFIX + "%",)).fetchone())

    def test_cancel_is_cj_only_and_only_for_a_waiting_message(self):
        mid = chat.send(self.c.conn, self.log, "hi", "cj_gui", origin=None)
        with self.assertRaises(chat.ChatRefused):
            chat.cancel(self.c.conn, self.log, mid, "core")
        for bad in (mid + 99, "1", True):
            with self.assertRaises(chat.ChatRefused) as cm:
                chat.cancel(self.c.conn, self.log, bad, "cj_gui")
            self.assertEqual(cm.exception.code, "not_waiting")

    def test_a_cancel_before_a_non_streamed_answer_drops_it(self):
        local.switch(self.c.conn, self.log, True, "cj_cli")
        mid = chat.send(self.c.conn, self.log, "hi", "cj_gui", origin=None)
        chat.cancel(self.c.conn, self.log, mid, "cj_gui")
        self.c.tick()
        self.assertTrue(self.c.settle(10))
        r = chat.history(self.c.conn)[-1]
        self.assertEqual((r["text"], r["state"]), (chat.STOPPED, "refused"))

    def test_empty_answers_are_said_plainly(self):
        local.switch(self.c.conn, self.log, True, "cj_cli")
        for body, code in ((reply("", thinking="x" * 277, done_reason="length"), "empty_thinking"), (reply(""), "empty_reply")):
            self.c.models_engine = self.stream_engine(lambda *a, b=body, **k: (200, b) if not k.get("stream") else
                                                      (200, iter([b])))
            _, r = self.ask("Hello?")
            self.assertEqual((r["text"], r["state"]), (chat.AI_OFF[code], "refused"))
            self.assertNotEqual(r["text"], chat.FAILED, "never the vague failure")
            self.assertEqual(plain.banned_words(r["text"]), [])
        self.assertIn("whole reply budget thinking", chat.AI_OFF["empty_thinking"])  # D50 wording

    def test_only_the_recent_turns_are_sent(self):
        local.switch(self.c.conn, self.log, True, "cj_cli")
        for i in range(6):
            self.ask("question %d" % i)
        sent = self.fake.calls[-1][1]["messages"][-1]["content"]
        self.assertEqual(sent.count("CJ: question"), 5, "the default 10 messages: 5 questions, 5 answers")
        self.assertNotIn("question 0", sent)
        brain.set_local_option(self.c.conn, self.log, "chat_turns", 3, "cj_gui")
        self.ask("question last")
        sent = self.fake.calls[-1][1]["messages"][-1]["content"]
        self.assertEqual((sent.count("CJ: "), sent.count("Jarvis: ")), (2, 1))
        self.assertTrue(sent.endswith("CJ: question last"))

    def test_the_conversation_fits_its_character_limit(self):
        rows = [("user", "a" * 9000), ("jarvis", "b" * 9000), ("user", "newest")]
        text = chat.conversation(rows)
        self.assertTrue(text.endswith("CJ: newest"))
        self.assertNotIn("a" * 100, text, "the oldest goes first")
        self.assertEqual(chat.conversation([("user", "z" * 20000)]), "CJ: " + "z" * 20000, "the new message always goes")

    def test_kept_thinking_is_for_the_latest_reply_only_and_cleared_with_history(self):
        local.switch(self.c.conn, self.log, True, "cj_cli")
        self.c.models_engine = self.stream_engine(lambda *a, **k: (200, reply("Fine.", thinking=SECRET_THOUGHT))
                                                  if not k.get("stream") else (200, iter([reply("Fine.", thinking=SECRET_THOUGHT)])))
        _, r = self.ask("Hi")
        self.assertIsNone(chat.thinking_of(self.c.conn))
        brain.set_local_option(self.c.conn, self.log, "keep_thinking", True, "cj_gui")
        _, r = self.ask("Hi again")
        self.assertEqual(chat.thinking_of(self.c.conn), {"id": r["id"], "text": SECRET_THOUGHT})
        self.assertNotIn(SECRET_THOUGHT, r["text"])
        chat.clear(self.c.conn, self.log, "cj_gui")
        self.assertIsNone(chat.thinking_of(self.c.conn))


class Api(unittest.TestCase):
    def test_the_new_write_apis_keep_every_check(self):
        with temp_home() as (base, home, vols):
            folder = tempfile.mkdtemp(prefix="jx-a109-")
            try:
                view = runtime.RuntimeView(home, allowed_base=base, resolver=vols)
                srv = server.GuiServer(0, folder, label_reader=lambda p: "AITOOLS", runtime_view=view, key_present=lambda p: False)
                threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
                try:
                    def req(method, path, body=None, token=True, origin=None, host=None):
                        c = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=10)
                        h = {"Host": host or "127.0.0.1:%d" % srv.server_port, "Content-Type": "application/json"}
                        if token:
                            h["X-Jarvis-Token"] = srv.token
                        if origin:
                            h["Origin"] = origin
                        c.request(method, path, body=json.dumps(body) if body is not None else None, headers=h)
                        r = c.getresponse()
                        d = json.loads(r.read() or b"{}")
                        c.close()
                        return r.status, d
                    ok = {"local_option": "keep_alive", "value": "4h"}
                    self.assertEqual(req("POST", "/api/brain", ok, token=False)[0], 403)
                    self.assertEqual(req("POST", "/api/brain", ok, origin="http://evil.example")[0], 403)
                    self.assertEqual(req("POST", "/api/brain", ok, host="evil.example")[0], 403)
                    s, d = req("POST", "/api/brain", ok)
                    self.assertEqual((s, d["state"]["local_options"]["keep_alive"]), (200, "4h"))
                    for bad in ({"local_option": "keep_alive", "value": "1y"}, {"local_option": "think", "value": True},
                                {"local_option": "keep_alive", "value": "4h", "model": "x"}, {"local_option": "keep_alive"},
                                {"local_option": "nope", "value": 1}, {"local_option": "keep_alive", "value": "4h", "extra": 1}):
                        with self.subTest(bad=bad):
                            self.assertEqual(req("POST", "/api/brain", bad)[0], 400)
                    s, d = req("POST", "/api/brain", {"local_option": "think", "value": True, "model": "qwen3:8b"})
                    self.assertEqual((s, d["state"]["local_options"]["think"]), (200, {}), "only installed models are listed")
                    s, d = req("GET", "/api/brain/status")
                    self.assertEqual(d["local_options"]["budgets"], {"chat": 800, "agent_default": 1024, "agent_local_max": 8192,
                                                                     "agent_cloud_max": 4096})
                    self.assertEqual(req("POST", "/api/chat", {"action": "cancel", "id": 1}, token=False)[0], 403)
                    self.assertEqual(req("POST", "/api/chat", {"action": "cancel", "id": 1})[0], 409, "nothing waiting")
                    req("POST", "/api/chat", {"action": "send", "text": "hi"})
                    s, d = req("POST", "/api/chat", {"action": "cancel", "id": 1})
                    self.assertEqual((s, d["message"]), (200, "Stopping the answer."))
                    s, d = req("GET", "/api/chat?after=0")
                    self.assertIn("streaming", d)
                    with view._store().connect() as conn:
                        rows = [r for r in actionlog.rows(conn) if r["code"] in ("brain", "chat_cancelled")]
                    self.assertGreaterEqual(len(rows), 3, "each change logged")
                finally:
                    srv.shutdown()
                    srv.server_close()
            finally:
                remove_fixture(folder)
        self.assertFalse(os.path.lexists(base), "limit 8: the fixture holds no connection, so its folder goes")


class PageCode(unittest.TestCase):
    def test_the_page_shows_budgets_streams_and_cancels(self):
        static = Path(__file__).resolve().parents[1] / "20_SRC" / "jarvis_gui" / "static"
        js = (static / "chat.js").read_text(encoding="utf-8")
        self.assertIn('action: "cancel"', js)
        self.assertIn("d.streaming", js)
        self.assertNotIn("innerHTML", js)
        st = (static / "settings.js").read_text(encoding="utf-8")
        for word in ("local_option", "keep_alive", "think_budget", "chat_turns", "routine_model", "keep_thinking", "Budgets:"):
            self.assertIn(word, st)
        con = (static / "agent-console.js").read_text(encoding="utf-8")
        for word in ("Thinking budget", "Answer budget", "8192"):
            self.assertIn(word, con)


if __name__ == "__main__":
    unittest.main()
