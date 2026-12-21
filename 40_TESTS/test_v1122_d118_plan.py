import json
import unittest
import test_v1120_s3 as fixture
from jarvis_engine import task_record


class PlannedChanges(unittest.TestCase):
    def test_every_named_change_refused_before_plan_creation(self):
        for op in ("label", "unlabel", "archive", "mark_read", "mark_spam", "trash", "propose"):
            with self.subTest(op=op):
                plan = {"steps": [{"tool": "gmail", "args": {"op": op}}]}
                with self.assertRaises(task_record.PlanRefused) as refused:
                    task_record.parse_plan("PLAN " + json.dumps(plan), {"gmail"}, 5)
                self.assertIn("fixed", refused.exception.detail)


class ChildChanges(fixture.SubAgents):
    def test_legacy_child_cannot_propose_even_with_both_grants(self):
        for name in ("boss", "kid"):
            fixture.grants.give(self.conn, self.log, name, "gmail", {"ops": ["propose"]}, "cj_gui")
        model = fixture.TreeModel(self.plan("kid"), {"kid": [
            'TOOL {"tool":"gmail","args":{"op":"propose","entries":[]}}', "Done."]})
        tid, task = self.run_boss(model)
        self.assertNotEqual(task["state"], "done")
        self.assertIn("fixed", str(task_record.steps(self.conn, tid)))
