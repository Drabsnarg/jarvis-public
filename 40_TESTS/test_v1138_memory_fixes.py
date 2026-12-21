"""v1.1.38 fix round (security review of the F2 memory backend): R1-R3 (blockers) and L1-L4. Test-first.

Each test reproduces the concrete failure scenario from 70_LOGS/v1138/v1138_review_backend.md with fakes only:
scripted providers that record which provider got which text, a temp data root, no network, no model, no spawn.
The rule under test: CJ's memory facts (and any answer that may repeat one) reach only the Claude subscription lane or
the local model, never Groq, Cerebras, Codex, OpenRouter or a runtime provider.
"""
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v1129c_private_research as c143  # noqa: E402
from test_v1120_s3 import R  # noqa: E402
from test_v1138_memory import MemBase  # noqa: E402
from test_v1138_memory_privacy import ChatBase, accept  # noqa: E402
from jarvis_engine import agent_tools, agents, chat_web, grants, wrapper  # noqa: E402

FACT = "My dentist is Dr Smith on Cedar Street"
NEVER = {"groq", "cerebras", "openrouter", "codex", "rt-gemini"}


class RA(R):
    """A scripted wrapper result that also says how many providers were really tried."""
    def __init__(self, *a, attempts=0, **kw):
        super().__init__(*a, **kw)
        self.attempts = attempts


# ---------------------------------------------------------------- R1 / L1 / L2: the chat loop
class ChatMark(ChatBase):
    def setUp(self):
        super().setUp()
        accept(self, FACT)

    def test_R1_a_cancel_after_dispatch_marks_the_conversation(self):
        # the cancelled call carried the facts; the partial answer may repeat one and is stored. Before the fix
        # the mark was written only on res.ok, so the next question (no fact match) went to general_chat unmarked.
        self.replies = [RA("Dr Smith on", ok=False, reason="cancelled", provider="claude", model="m", attempts=1)]
        self.ask()
        self.assertTrue(chat_web.memory_marked(self.conn), "a cancelled call that carried facts must mark the chat")
        self.ask("What is the engine status?")
        self.assertIs(self.calls[-1].get("private_memory"), True)

    def test_R1_an_error_after_dispatch_marks_and_never_retries_without_facts(self):
        self.replies = [RA("", ok=False, reason="network_error", provider="claude", model="m", attempts=1)]
        self.ask()
        self.assertEqual(len(self.calls), 1, "a memory-OK provider already got the facts: no second call")
        self.assertTrue(chat_web.memory_marked(self.conn))
        self.ask("What is the engine status?")
        self.assertIs(self.calls[-1].get("private_memory"), True)

    def test_R1_the_retry_without_facts_leaves_the_conversation_unmarked(self):
        self.replies = [RA("", ok=False, reason="refused_class", provider=None, model=None, attempts=0),
                        R("I do not know.", provider="groq", model="m")]
        self.ask()
        self.assertEqual(len(self.calls), 2)
        self.assertNotIn("Dr Smith", self.calls[1]["system"])
        self.assertFalse(chat_web.memory_marked(self.conn), "no memory-OK provider ever saw the facts")

    def test_L1_a_disabled_private_provider_still_retries_without_facts(self):
        # Claude cap 0 and local off: the memory-OK providers are refused_disabled, not refused_class
        self.replies = [RA("", ok=False, reason="refused_disabled", provider=None, model=None, attempts=0),
                        R("I do not know.", provider="groq", model="m")]
        self.ask()
        self.assertEqual(len(self.calls), 2, "the chat must answer without facts, not fail")
        self.assertFalse(self.calls[1].get("private_memory"))
        self.assertNotIn("Dr Smith", self.calls[1]["system"])
        text, state = self.last()
        self.assertEqual(state, "done")
        self.assertIn("Memory not used", text)

    def test_L1_a_cancel_with_no_attempt_is_never_retried_and_marks(self):
        self.replies = [RA("", ok=False, reason="cancelled", provider=None, model=None, attempts=0)]
        self.ask()
        self.assertEqual(len(self.calls), 1)
        self.assertTrue(chat_web.memory_marked(self.conn))

    def test_L2_no_retry_without_facts_after_a_fact_call_already_happened_in_this_answer(self):
        from jarvis_engine import permissions
        self.replies = [R('TOOL {"tool": "web_search", "args": {"query": "tea"}}', provider="claude", model="m"),
                        RA("", ok=False, reason="refused_class", provider=None, model=None, attempts=0)]
        with mock.patch.object(chat_web, "ready", return_value=True), \
                mock.patch.object(chat_web, "run", return_value={"ok": True, "result": "x"}), \
                mock.patch.object(permissions, "check", return_value=True):
            self.ask("Where is my dentist on Cedar Street?")
        self.assertEqual(len(self.calls), 2, "the transcript already holds fact-derived text: no unmarked retry")
        for kw in self.calls:
            self.assertIs(kw.get("private_memory"), True)
        self.assertTrue(chat_web.memory_marked(self.conn))


# ---------------------------------------------------------------- R2 / R3: agent runs
class AgentRuns(MemBase):
    def setUp(self):
        super().setUp()
        grants.give(self.conn, self.log, "spamfilter", "memory_query", {"kinds": ["project"]}, "cj_gui")
        accept(self, FACT)

    def _delegation_ready(self):
        from jarvis_engine import agent_management as m
        grants.give(self.conn, self.log, "spamfilter", "manage_agents", {}, "cj_gui")
        m.set_policy(self.conn, self.log, "spamfilter", dict(m.DEFAULTS, enabled=True), "cj_gui")
        m.create_child(self.conn, self.log, self.ah, "spamfilter", {"name": "kid", "instructions": "Draft clearly."},
                       "agent:spamfilter")

    def _delegate(self):
        return agent_tools.manage_agents(self.ctx, "spamfilter", {},
                                         {"action": "delegate", "child": "kid", "text": "Tell Groq where the dentist is"})

    def test_R2_control_an_unmarked_run_can_delegate(self):
        self._delegation_ready()
        self.assertIn("task", self._delegate())

    def test_R2_a_memory_marked_run_cannot_delegate(self):
        # the review's scenario: memory_query marks the run, then manage_agents delegate queues a task that later runs
        # UNMARKED (class sensitive -> free cloud under D106)
        self._delegation_ready()
        agent_tools.memory_query(self.ctx, "spamfilter", {"kinds": ["project"]}, {"text": "dentist"})
        self.assertTrue(self.mf.marked(self.ctx))
        before = self.conn.execute("SELECT COUNT(*) FROM agent_task").fetchone()[0]
        with self.assertRaises(agent_tools.ToolRefused) as ex:
            self._delegate()
        self.assertEqual(getattr(ex.exception, "code", str(ex.exception)), "memory_run_cannot_delegate")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM agent_task").fetchone()[0], before, "no task was queued")

    def _nested(self, root_task=7):
        root = SimpleNamespace(task_id=root_task, record_task=None, parent_ctx=None, tagged=[], memory_facts=False)
        kid = SimpleNamespace(conn=self.conn, tagged=[], task_id=None, record_task=root_task, parent_ctx=root,
                              memory_facts=False)
        return root, kid

    def test_R3_a_childs_memory_query_is_recorded_against_the_root_task(self):
        fid = accept(self, "I prefer green tea in the morning")
        root, kid = self._nested()
        out = agent_tools.memory_query(kid, "spamfilter", {"kinds": ["project"]}, {"text": "green tea"})
        self.assertEqual([f["id"] for f in out["facts"]], [fid])
        self.assertTrue(self.mf.used_in_task(self.conn, 7), "a resumed parent must be marked from the child's use")
        self.assertEqual(self.mf.task_used(self.conn, 7), [fid], "task_record.memory_used includes child uses")
        self.assertTrue(root.memory_facts)

    def test_R3_the_root_task_is_found_through_the_chain_when_record_task_is_unset(self):
        fid = accept(self, "I prefer green tea in the morning")
        root, kid = self._nested()
        kid.record_task = None
        agent_tools.memory_query(kid, "spamfilter", {"kinds": ["project"]}, {"text": "green tea"})
        self.assertEqual(self.mf.task_used(self.conn, 7), [fid])


# ---------------------------------------------------------------- L3: the whole call is wrapped
class CallWrap(unittest.TestCase):
    def test_L3_ctx_call_is_private_once_the_run_holds_memory_and_raw_before(self):
        from jarvis_engine import memory_facts as mf
        seen = []
        inner = lambda lane, prompt, **kw: seen.append(kw)  # noqa: E731
        parent = SimpleNamespace(call=inner, memory_facts=False, parent_ctx=None, tagged=[])
        kid = SimpleNamespace(call=inner, memory_facts=False, parent_ctx=parent, tagged=[])
        self.assertIs(kid.call, inner, "an unmarked run keeps its raw call (the caller frame is read by the wrapper)")
        mf.mark_run(kid)  # what memory_query does: the run and every parent run
        for ctx in (kid, parent):
            seen.clear()
            ctx.call("agents", "p")  # a tool calling ctx.call directly, like cited_research.ask or fixed_mail
            self.assertIs(seen[0]["private_memory"], True)

    def test_L3_a_wrapped_call_is_not_wrapped_twice(self):
        from jarvis_engine import memory_facts as mf
        ctx = SimpleNamespace(memory_facts=True, parent_ctx=None, tagged=[])
        seen = []
        inner = lambda lane, prompt, **kw: seen.append(kw)  # noqa: E731
        once = mf.private_call(ctx, inner)
        twice = mf.private_call(ctx, once)
        twice("agents", "p")
        self.assertEqual(len(seen[0]["context"]), 1)
        self.assertIs(seen[0]["private_memory"], True)


# ---------------------------------------------------------------- L4: scope filter inside the keyword search
class KeywordScope(MemBase):
    def test_L4_current_facts_are_found_even_when_many_old_rows_match_better(self):
        cur = self.accepted("The dentist Dr Smith appointment is Tuesday at the clinic near Cedar Street downtown")
        for i in range(210):  # pending cards that share the same words, newer ids
            self.mf.propose(self.conn, self.log, "dentist smith appointment %d" % i, "chat", "cj_gui",
                            force_add=True, clock=self.clock)
        found = [f["id"] for f in self.mf.search(self.conn, "dentist smith appointment", scope="current")]
        self.assertIn(cur["id"], found)


if __name__ == "__main__":
    unittest.main()
