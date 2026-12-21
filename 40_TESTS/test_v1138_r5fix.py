"""v1.1.38 fix round 5 (D160; 60_AUDIT/AUDIT_20261208_v1138_r5.md).

r5 HIGH: manage_agents was a LOCAL tool, so a memory-marked run could save fact text as a new child's instructions; a later,
unmarked run of that child put the text in a model prompt without private_memory.
r5 LOW: the central gate scanned dict values only; MCP serializes keys too.
After the fix: a memory-marked run may not create an agent (memory_run_cannot_create_agent), and arg_texts reads keys as well.
Fakes only: temp data root, recording tool runner, no network, no model."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_v1138_memory import MemBase  # noqa: E402
from test_v1138_memory_privacy import accept  # noqa: E402
from jarvis_engine import grants  # noqa: E402

AGENT = "spamfilter"


class ChildCreate(MemBase):
    def setUp(self):
        super().setUp()
        grants.give(self.conn, self.log, AGENT, "memory_query", {"kinds": ["project"]}, "cj_gui")
        grants.give(self.conn, self.log, AGENT, "manage_agents", {}, "cj_gui")
        accept(self, "orchids")
        self.ran = []
        self.addCleanup(mock.patch.stopall)

    def record(self):
        mock.patch("jarvis_engine.agent_tools.run", lambda ctx, agent, tool, scope, args:
                   self.ran.append((tool, args)) or {"recorded": True}).start()

    def create(self, instructions):
        return grants.use(self.ctx, AGENT, "manage_agents",
                          {"action": "create", "spec": {"name": "writer", "instructions": instructions}})

    def test_a_marked_run_cannot_create_an_agent_even_with_clean_text(self):
        out = grants.use(self.ctx, AGENT, "memory_query", {"text": "orchids"})
        self.assertTrue(out["ok"], out)
        self.record()
        for text in ("orchids", "Summarise the news."):
            with self.subTest(text=text):
                out = self.create(text)
                self.assertEqual((out["ok"], out.get("why")), (False, "memory_run_cannot_create_agent"), out)
        self.assertEqual(self.ran, [])

    def test_a_child_of_a_marked_parent_cannot_create_an_agent(self):
        self.ctx.parent_ctx = SimpleNamespace(tagged=["sensitive"], memory_facts=True, parent_ctx=None)
        self.record()
        out = self.create("Summarise the news.")
        self.assertEqual(out.get("why"), "memory_run_cannot_create_agent", out)
        self.assertEqual(self.ran, [])

    def test_other_manage_agents_actions_stay_local(self):
        ctx = SimpleNamespace(conn=self.conn, memory_facts=True, parent_ctx=None)
        for args in ({"action": "run", "child": "writer", "text": "orchids"},  # the child inherits the mark
                     {"action": "link", "child": "writer"}, {"action": "result", "task": 1}):
            with self.subTest(args=args):
                self.assertIsNone(self.mf.outbound_refusal(ctx, "manage_agents", args))

    def test_an_unmarked_run_can_still_create(self):
        self.record()
        out = self.create("orchids")
        self.assertTrue(out["ok"], out)
        self.assertEqual([t for t, _ in self.ran], ["manage_agents"])


class Keys(MemBase):
    def test_dict_keys_are_scanned_too(self):
        self.assertEqual(sorted(self.mf.arg_texts({"orchids": 1, "a": {"b": "c"}})), ["a", "b", "c", "orchids"])

    def test_a_fact_in_an_mcp_argument_name_is_refused(self):
        accept(self, "orchids")
        ctx = SimpleNamespace(conn=self.conn, memory_facts=True, parent_ctx=None)
        self.assertEqual(self.mf.outbound_refusal(ctx, "mcp", {"server": "s", "tool": "t", "arguments": {"orchids": 1}}),
                         "memory_in_text")


if __name__ == "__main__":
    unittest.main()
