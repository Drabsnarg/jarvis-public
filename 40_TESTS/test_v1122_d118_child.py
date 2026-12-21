"""D118 regressions through the queued root task and real nested agent loop."""
from unittest import mock

import test_v1120_s3 as fixture
from jarvis_engine import agent_tools, task_record


class ChildOutcomes(fixture.SubAgents):
    def check_outcome(self, result, expected):
        run_tool = agent_tools.run

        def injected(ctx, agent, tool, scope, args):
            if agent == "kid" and tool == "web_search":
                return result
            return run_tool(ctx, agent, tool, scope, args)

        model = fixture.TreeModel(self.plan("kid"), {"kid": [
            'TOOL {"tool":"web_search","args":{"query":"public grants"}}', "Done."]})
        with mock.patch.object(agent_tools, "run", injected):
            tid, task = self.run_boss(model)
        self.assertNotEqual(task["state"], "done")
        rows = task_record.steps(self.conn, tid)
        self.assertEqual(rows[0]["state"], expected)
        self.assertEqual(next(r for r in rows if r["agent"] == "kid")["state"], expected)

    def test_uncertain_child_effect_stops_parent(self):
        self.check_outcome({"uncertain_ids": ["s0"]}, "uncertain")

    def test_failed_child_step_stops_parent(self):
        self.check_outcome({"error": "fixture failure"}, "fail")
