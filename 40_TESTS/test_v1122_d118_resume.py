"""Upgrade and restart scenarios from the v1.1.22 r2 audit, using only fake Gmail."""
import json
from unittest import mock

import test_v1122_fixround as fixture
from jarvis_engine import agent_work, agents, grants, task_record as tr


class ResumePaths(fixture.SpamBase):
    def test_after_label_old_plan_cannot_add_classify_and_issue_a_false_trip_notice(self):
        self.inbox()
        self.spam_filter()
        tid = agents.task_create(self.conn, self.log, "spam-filter", "Filter spam", "cj_gui", "cj_gui")
        tr.create(self.conn, tid, "spam-filter", "Filter spam", [
            {"tool":"gmail", "op":"label", "args":{"op":"label","ids":["s0"]}, "check_kind":"tool_ok"}])
        svc = self.access.service(None)
        try:
            prior = svc.triage.apply_agent(svc.identity(), "spam-filter", "label", ["s0"], "JARVIS/Spam", task=tid)
        finally:
            svc.close()
        tr.finish_step(self.conn, tid, 1, True, {"ok":True, "operation_id":prior["operation_id"]})
        result = self.run_task(tid, mock.Mock(side_effect=AssertionError("resumed model ran")))
        self.assertEqual(result["state"], "refused")
        self.assertNotIn("Nothing was labelled", result["why"])
        self.assertEqual(self.labelled(), ["s0"])

    def test_deferred_second_call_is_seen_before_first_call_runs(self):
        grants.give(self.conn, self.log, "mail-reader", "gmail", {"ops":["search","label"],"labels":["JARVIS/Spam"]}, "cj_gui")
        def model(lane, prompt, **kw):
            if "PLANNING." in kw["system"]:
                return fixture.R('PLAN {"steps":[{"tool":"gmail","args":null}]}')
            return fixture.R('TOOL {"tool":"gmail","args":{"op":"search","filters":{"in_folder":"inbox"}}}\n'
                             'TOOL {"tool":"gmail","args":{"op":"label","ids":["m1"],"label":"JARVIS/Spam"}}')
        _, result = self.run_named("mail-reader", "Check inbox", model)
        self.assertEqual(result["state"], "refused")
        self.assertEqual(self.searches(), [])
        self.assertEqual(self.labelled(), [])

    def test_fixed_restart_reads_again_and_preserves_observed_protection(self):
        self.inbox()
        self.spam_filter()
        self.transport.messages["s0"]["labels"].append("IMPORTANT")
        # v1.1.27 (D132): a judge with no answer no longer fails the run (the message is unsure), so the first attempt
        # is now stopped another way after classify: the grant changes during the judging, and the sweep refuses to
        # label (gmail_grant_changed) before any Gmail change. What this test checks about the restart is unchanged.
        judge = self.model_for(["s0", "s1"])
        g = grants.live(self.conn, "spam-filter", "gmail")[0]

        def judge_then_change_grant(lane, prompt, **kw):
            if (kw.get("system") or "").startswith("SPAM CHECK.") and grants.live(self.conn, "spam-filter", "gmail")[0] == g:
                grants.give(self.conn, self.log, "spam-filter", "gmail", dict(g["scope"], max_changes_per_run=19), "cj_gui")
            return judge(lane, prompt, **kw)
        tid, first = self.run_named("spam-filter", "Filter spam from my inbox", judge_then_change_grant)
        self.assertNotEqual(first["state"], "done")
        self.assertIn("gmail_grant_changed", first["why"])
        self.assertEqual(self.labelled(), [])
        self.assertIn("sweep_protected:s0", tr.record(self.conn, tid)["taint"], "the first attempt observed the protection")
        self.transport.messages["s0"]["labels"].remove("IMPORTANT")
        with mock.patch("jarvis_engine.wrapper.call", self.model_for(["s0","s1"])):
            agent_work.run_task(self.core, self.conn, agents.get_task(self.conn, tid))
        self.assertEqual(agents.get_task(self.conn, tid)["state"], "done")
        self.assertEqual(len(self.searches()), 2)
        self.assertEqual(self.labelled(), ["s1"])
