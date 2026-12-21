import json
import test_v1122_fixround as base


class FixedSweep(base.SpamBase):
    def sweep(self, task="Filter spam from my inbox", **scope):
        self.inbox()
        self.spam_filter(**scope)
        calls = []
        def judge(lane, prompt, **kwargs):
            self.assertTrue(kwargs["system"].startswith("SPAM CHECK."), "unexpected planner or step model")
            row = json.loads(prompt.splitlines()[-1])
            calls.append(row["id"])
            return base.s3.judge_reply(prompt, kwargs, ["s0", "w0"])
        _, result = self.run_named("spam-filter", task, judge)
        self.assertEqual(len(calls), len(set(calls)))
        self.assertGreater(len(calls), 1)
        return result

    def test_one_judgement_per_message_protection_final(self):
        result = self.sweep()
        self.assertEqual(result["state"], "done", result)
        self.assertEqual(self.labelled(), ["s0"])

    def test_preview_makes_no_changes(self):
        result = self.sweep("Test without acting", scan_limit=5)
        self.assertEqual(result["state"], "done", result)
        self.assertEqual(self.labelled(), [])
        self.assertIn("Would label", self.ah.read(self.ah.folder("spam-filter","output"), result["result"], 8192))

    def test_unverified_transport_success_fails_task(self):
        self.transport.modify = lambda *a, **kw: None
        result = self.sweep()
        self.assertEqual(result["state"], "failed", result)
        self.assertEqual(result["why"], "uncertain_tool_completion")
