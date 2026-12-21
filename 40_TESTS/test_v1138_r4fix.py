"""v1.1.38 fix round 4 (D160; 60_AUDIT/AUDIT_20261208_v1138_r4.md): ONE central outbound gate for memory-marked runs.

r4 HIGH 1: chat web_fetch skipped saved search-result URLs and never checked redirect hops.
r4 HIGH 2: a memory-marked agent could put fact text in a send-to-self email.
r4 LOW: local notices could hold fact text; _guard_key stripped a final "e" ("care" read as "car").
After the fix: grants.use checks every agent tool call of a memory-marked run in one place (memory_facts.outbound_refusal):
every text argument of every tool that is not purely local is checked with leaks(); a marked run never auto-sends mail.
Chat runs the same check for every tool it dispatches (chat_web.memory_gate) and checks every fetch hop.
Fakes only: temp data root, recording transports, no network, no model, no send."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_v1138_memory import MemBase  # noqa: E402
from test_v1138_memory_privacy import ChatBase, accept  # noqa: E402
from jarvis_engine import grants  # noqa: E402
from jarvis_engine import memory_facts as mf  # noqa: E402

AGENT = "spamfilter"
LEAKY = "https://example.org/my-orchids-care"
CLEAN = "https://example.org/garden-news"


class Recorder:
    def __init__(self, redirects=None):
        self.calls, self.redirects = [], dict(redirects or {})

    def __call__(self, url, host):
        self.calls.append(url)
        if url in self.redirects:
            return 302, {"location": self.redirects[url], "content-type": "text/html"}, b"", False
        return 200, {"content-type": "text/html"}, b"<p>public page text about gardens and weather today</p>", False


# ---------------------------------------------------------------- the rule itself
class Gate(unittest.TestCase):
    def test_local_tools_are_never_checked_and_everything_else_is(self):
        for tool in ("memory_query", "memory_propose", "use_ai", "read_folders", "write_output"):
            self.assertIn(tool, mf.LOCAL_TOOLS)
        for tool in ("gmail", "mcp", "notify_cj", "create_task", "create_approval", "web_search", "web_fetch",
                     "fetch_public_url", "calendar"):
            self.assertNotIn(tool, mf.LOCAL_TOOLS)

    def test_text_args_are_collected_from_nested_values(self):
        texts = mf.arg_texts({"a": "one", "b": ["two", {"c": "three"}], "n": 5, "d": {"e": None}})
        self.assertEqual(sorted(texts), ["a", "b", "c", "d", "e", "n", "one", "three", "two"])  # keys too since fix round 5 (audit r5 LOW)


class GuardKey(MemBase):
    def test_singular_words_keep_their_last_letter(self):
        accept(self, "care")
        self.assertFalse(self.mf.leaks(self.conn, "car maintenance"))
        self.assertTrue(self.mf.leaks(self.conn, "cares and worries"))

    def test_plurals_still_fold(self):
        accept(self, "roses")
        self.assertTrue(self.mf.leaks(self.conn, "rose pruning"))
        accept(self, "box")
        self.assertTrue(self.mf.leaks(self.conn, "boxes for moving"))
        accept(self, "city")
        self.assertTrue(self.mf.leaks(self.conn, "cities guide"))


# ---------------------------------------------------------------- agents: one gate in grants.use
class AgentGate(MemBase):
    def setUp(self):
        super().setUp()
        grants.give(self.conn, self.log, AGENT, "memory_query", {"kinds": ["project"]}, "cj_gui")
        grants.give(self.conn, self.log, AGENT, "gmail", {"ops": ["send_to_me", "draft"]}, "cj_gui")
        grants.give(self.conn, self.log, AGENT, "notify_cj", {"channels": ["jarvis"]}, "cj_gui")
        accept(self, "orchids")
        self.ran = []
        self.addCleanup(mock.patch.stopall)
        real = __import__("jarvis_engine.agent_tools", fromlist=["run"]).run

        def recording_run(ctx, agent, tool, scope, args):
            self.ran.append((tool, args))
            return {"recorded": True}
        self.real_run = real
        mock.patch("jarvis_engine.agent_tools.run", recording_run).start()

    def mark(self):
        mock.patch.stopall()
        out = grants.use(self.ctx, AGENT, "memory_query", {"text": "orchids"})
        self.assertTrue(out["ok"], out)
        self.ran = []
        mock.patch("jarvis_engine.agent_tools.run", lambda ctx, agent, tool, scope, args:
                   self.ran.append((tool, args)) or {"recorded": True}).start()
        self.assertTrue(self.mf.marked(self.ctx))

    def refused(self, tool, args, why):
        out = grants.use(self.ctx, AGENT, tool, args)
        self.assertFalse(out["ok"], out)
        self.assertEqual(out.get("why"), why, out)
        self.assertEqual(self.ran, [], "the tool never ran")

    def test_a_marked_run_never_auto_sends_mail_even_clean_text(self):
        self.mark()
        self.refused("gmail", {"op": "send_to_me", "subject": "Weekly note", "body": "All quiet."}, "memory_run_no_auto_send")

    def test_a_marked_run_cannot_put_a_fact_in_a_draft(self):
        self.mark()
        self.refused("gmail", {"op": "draft", "action": "new", "to": ["a@example.test"], "subject": "Hi",
                               "body": "Remember my Orchids?"}, "memory_in_text")

    def test_a_marked_run_cannot_put_a_fact_in_a_local_notice(self):
        self.mark()
        self.refused("notify_cj", {"text": "Your orchids need water"}, "memory_in_text")

    def test_a_marked_run_may_still_send_a_clean_notice(self):
        self.mark()
        out = grants.use(self.ctx, AGENT, "notify_cj", {"text": "The daily run finished."})
        self.assertTrue(out["ok"], out)
        self.assertEqual([t for t, _ in self.ran], ["notify_cj"])

    def test_a_child_of_a_marked_parent_is_gated(self):
        self.ctx.parent_ctx = SimpleNamespace(tagged=["sensitive"], memory_facts=True, parent_ctx=None)
        self.refused("notify_cj", {"text": "orchids"}, "memory_in_text")

    def test_an_unmarked_run_is_unchanged(self):
        out = grants.use(self.ctx, AGENT, "notify_cj", {"text": "Your orchids need water"})
        self.assertTrue(out["ok"], out)
        out = grants.use(self.ctx, AGENT, "gmail", {"op": "send_to_me", "subject": "Note", "body": "One line."})
        self.assertNotEqual(out.get("why"), "memory_run_no_auto_send")

    def test_the_gate_fails_closed(self):
        self.mark()
        with mock.patch.object(self.mf, "_guarded_rows", side_effect=RuntimeError("db gone")):
            self.refused("notify_cj", {"text": "The daily run finished."}, "memory_in_text")

    def test_mcp_and_cards_are_checked_through_the_same_rule(self):
        ctx = SimpleNamespace(conn=self.conn, memory_facts=True, parent_ctx=None)
        self.assertEqual(self.mf.outbound_refusal(ctx, "mcp", {"server": "s", "tool": "t",
                                                               "arguments": {"q": "orchids"}}), "memory_in_text")
        self.assertEqual(self.mf.outbound_refusal(ctx, "create_task", {"title": "x", "body": "orchids"}), "memory_in_text")
        self.assertIsNone(self.mf.outbound_refusal(ctx, "mcp", {"server": "s", "tool": "t", "arguments": {"q": "tulips"}}))
        self.assertIsNone(self.mf.outbound_refusal(ctx, "memory_propose", {"text": "orchids"}), "local, by design")


# ---------------------------------------------------------------- chat
class ChatGate(ChatBase):
    def setUp(self):
        super().setUp()
        from jarvis_engine import chat_web
        self.cw = chat_web
        accept(self, "orchids")
        self.web = Recorder({CLEAN: LEAKY})
        self.core.agent_fetch = self.web

    def fetch(self, url, cj_texts=None):
        return self.cw.run(self.conn, self.core, "web_fetch", {"url": url}, cj_texts or ["see " + url], turn={})

    def test_a_redirect_to_a_fact_url_is_refused_before_it_is_requested(self):
        self.cw.mark(self.conn, "memory")
        out = self.fetch(CLEAN)
        self.assertFalse(out["ok"], out)
        self.assertEqual(out["why"], "memory_in_query")
        self.assertEqual(self.web.calls, [CLEAN])

    def test_a_saved_search_result_holding_a_fact_is_refused(self):
        self.cw.mark(self.conn, "memory")
        self.cw._put(self.conn, self.cw.RESULTS_KEY, [LEAKY])
        out = self.fetch(LEAKY, cj_texts=["hi"])
        self.assertEqual((out["ok"], out["why"]), (False, "memory_in_query"))
        self.assertEqual(self.web.calls, [])

    def test_an_unmarked_chat_follows_the_redirect(self):
        out = self.fetch(CLEAN)
        self.assertTrue(out["ok"], out)
        self.assertEqual(self.web.calls, [CLEAN, LEAKY])

    def test_every_other_chat_tool_is_gated_when_marked(self):
        self.cw.mark(self.conn, "memory")
        for tool, args in (("gmail_draft", {"action": "new", "subject": "x", "body": "my orchids"}),
                           ("gmail_search", {"text": "orchids"}),
                           ("calendar_search", {"text": "orchids show"}),
                           ("calendar_propose", {"event": {"title": "Orchids club"}})):
            with self.subTest(tool=tool):
                self.assertEqual(self.cw.memory_gate(self.conn, tool, args)["why"], "memory_in_text")
        self.assertIsNone(self.cw.memory_gate(self.conn, "gmail_draft", {"subject": "x", "body": "tulips"}))

    def test_an_unmarked_chat_is_not_gated(self):
        self.assertIsNone(self.cw.memory_gate(self.conn, "gmail_draft", {"body": "my orchids"}))

    def test_chat_answer_calls_the_gate_before_any_tool(self):
        import inspect
        from jarvis_engine import chat
        src = inspect.getsource(chat.answer)
        gate, perm = src.index("chat_web.memory_gate("), src.index('"chat_tool"')
        web = src.index("chat_web.run(")
        self.assertTrue(perm < gate < web, "permission check, then the memory gate, then every tool branch")


if __name__ == "__main__":
    unittest.main()
