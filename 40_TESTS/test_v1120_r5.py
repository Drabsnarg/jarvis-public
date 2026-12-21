"""v1.1.20 fix round 5: independent child step budgets with a run-wide ceiling (D112), the two LOW findings
of 60_AUDIT/AUDIT_20261115_v1120_s3.md, and the two AI-providers form bugs.

D112 (CJ, 2026-11-15): each child agent gets its OWN step budget (set on the child, default = the agent
default), independent of the parent's. Depth <= 2 and <= 3 children stay. A run-wide hard ceiling (default =
parent budget + the budgets of the children started, never above subagents.MAX_RUN_STEPS) stops a runaway.
Per-agent rate caps and daily AI-call caps still apply.
"""
import json
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v1120_s3 as s3  # noqa: E402  (module import: its TestCases are not collected here)
from jarvis_engine import agent_tools, agents, grants, subagents, task_record  # noqa: E402

WEB = 'TOOL {"tool": "web_search", "args": {"query": "public grants %d"}}'


class Budgets(s3.SubAgents):
    def caps(self, name, **caps):
        agents.edit(self.conn, self.log, self.ah, name, {"caps": caps}, "cj_gui")

    def setUp(self):
        super().setUp()
        for kid in ("kid", "kid2"):  # a linked child is created with the delegation policy's small AI-call cap
            self.caps(kid, ai_calls_per_day=30)

    def one_child(self, child="kid"):
        return self.plan(child, check="tool_ok")

    def test_a_child_has_its_own_step_budget_not_the_parents(self):
        # the S3 audit's "shared step-budget breach" reproduction: now CJ policy (D112), not a defect
        self.caps("boss", steps=2)
        model = s3.TreeModel(self.one_child(), {"kid": [WEB % 1, WEB % 2, WEB % 3, "Found three."]})
        tid, task = self.run_boss(model)
        self.assertEqual(task["state"], "done", task)
        kid_rows = [r for r in task_record.steps(self.conn, tid) if r["agent"] == "kid"]
        self.assertEqual([r["state"] for r in kid_rows], ["pass", "pass", "pass"])
        self.assertEqual(len(self.fake_web.calls), 3, "the child's three searches are within its own budget")

    def test_the_childs_own_budget_is_set_on_the_child_and_enforced(self):
        self.caps("kid", steps=1)
        model = s3.TreeModel(self.one_child(), {"kid": [WEB % 1, WEB % 2, "Done."]})
        tid, task = self.run_boss(model)
        self.assertEqual(len(self.fake_web.calls), 1, "the second search is past the child's budget of 1")
        parent_row = task_record.steps(self.conn, tid)[0]
        self.assertEqual(parent_row["state"], "fail")
        self.assertEqual(parent_row["evidence"]["check"], "child_failed:too_many_steps")
        self.assertNotEqual(task["state"], "done")

    def test_the_child_budget_is_visible_in_the_task_record(self):
        self.caps("kid", steps=7)
        model = s3.TreeModel(self.one_child(), {"kid": [WEB % 1, "Found it."]})
        tid, task = self.run_boss(model)
        ev = task_record.steps(self.conn, tid)[0]["evidence"]
        self.assertEqual((ev["child"], ev["child_budget"], ev["child_steps"]), ("kid", 7, 1))  # child_steps: its tool steps
        self.assertIn("child_budget", json.dumps(self.conn.execute(
            "SELECT evidence FROM task_step WHERE task_id = ? AND step_no = 1", (tid,)).fetchone()[0]))

    def test_the_run_wide_ceiling_stops_a_runaway_run_with_a_plain_reason(self):
        self.caps("boss", run_steps=3)
        model = s3.TreeModel(self.one_child(), {"kid": [WEB % n for n in range(1, 9)] + ["Never reached."]})
        tid, task = self.run_boss(model)
        # the tree's steps: the parent's own running step + two child searches = the ceiling of 3
        self.assertEqual(len(self.fake_web.calls), 2)
        self.assertEqual(task["state"], "failed")
        self.assertEqual(task["why"], "run_step_ceiling")
        self.assertIn("ceiling", agents.RUN_WHY["run_step_ceiling"])
        self.assertIn("sub-agents", agents.RUN_WHY["run_step_ceiling"])
        self.assertTrue(self.conn.execute("SELECT 1 FROM agent_tool_use WHERE agent='kid' AND why='run_step_ceiling'").fetchone())
        ev = task_record.steps(self.conn, tid)[0]["evidence"]
        self.assertEqual(ev["check"], "child_failed:run_step_ceiling")

    def test_after_the_ceiling_no_further_child_starts_and_the_root_does_no_more_tools(self):
        self.caps("boss", run_steps=2)
        steps = [{"tool": "manage_agents", "args": {"action": "run", "child": "kid", "text": "Search"}, "expect": "",
                  "check": {"kind": "tool_ok"}},
                 {"tool": "manage_agents", "args": {"action": "run", "child": "kid2", "text": "Search"}, "expect": "",
                  "check": {"kind": "tool_ok"}}]
        model = s3.TreeModel("PLAN " + json.dumps({"steps": steps}), {"kid": [WEB % n for n in range(1, 6)], "kid2": [WEB % 9]})
        tid, task = self.run_boss(model)
        self.assertEqual(len(self.fake_web.calls), 1)
        self.assertEqual(task["why"], "run_step_ceiling")
        self.assertNotIn("kid2", [r["agent"] for r in task_record.steps(self.conn, tid)])

    def test_the_default_ceiling_is_parent_plus_child_budgets_and_never_unbounded(self):
        self.assertEqual(subagents.default_ceiling(4, [3, 5]), 12)
        self.assertEqual(subagents.default_ceiling(agents.MAX_STEPS, [agents.MAX_STEPS] * 10), subagents.MAX_RUN_STEPS)
        self.assertEqual(subagents.MAX_RUN_STEPS, agents.MAX_STEPS * (1 + subagents.MAX_CHILDREN))
        for bad in (0, subagents.MAX_RUN_STEPS + 1, True, "9", None):
            with self.assertRaises(agents.AgentRefused):
                self.caps("boss", run_steps=bad)
        self.caps("boss", run_steps=subagents.MAX_RUN_STEPS)
        self.assertEqual(agents.get(self.conn, self.ah, "boss")["caps"]["run_steps"], subagents.MAX_RUN_STEPS)

    def test_depth_and_the_child_count_limit_still_hold_with_independent_budgets(self):
        for kid in ("kid", "kid2", "kid3", "kid4"):
            self.caps(kid, steps=5)
        model = s3.TreeModel(self.plan("kid", "kid2", "kid3", "kid4", check="tool_ok"), {})
        tid, task = self.run_boss(model)
        rows = task_record.steps(self.conn, tid)
        self.assertEqual([r["state"] for r in rows[:4]], ["pass", "pass", "pass", "fail"])
        self.assertEqual(rows[3]["evidence"]["why"], "too_many_children")
        self.assertEqual([r["evidence"]["child_budget"] for r in rows[:3]], [5, 5, 5])
        ctx = s3.agent_work._context(self.core, self.conn)
        ctx.agent_chain = ["boss", "kid", "kid2"]
        self.m.create_child(self.conn, self.log, self.ah, "boss", {"name": "deep"}, "cj_gui")
        with self.assertRaises(subagents.ChildRefused) as ex:
            subagents.run_child(ctx, "kid2", "deep", "x")
        self.assertEqual(ex.exception.code, "too_deep")

    def test_the_childs_daily_ai_cap_still_applies(self):
        self.caps("kid", ai_calls_per_day=1)  # the child's own daily AI cap (setUp raised it to 30)
        model = s3.TreeModel(self.one_child(), {"kid": [WEB % 1, "Done."]})
        tid, task = self.run_boss(model)
        self.assertEqual(task_record.steps(self.conn, tid)[0]["evidence"]["check"], "child_failed:ai_budget")

    def test_the_childs_rate_cap_still_applies(self):
        grants.give(self.conn, self.log, "kid", "web_search", {}, "cj_gui", per_hour=1)
        model = s3.TreeModel(self.one_child(), {"kid": [WEB % 1, WEB % 2, "Done."]})
        self.run_boss(model)
        whys = [r[0] for r in self.conn.execute("SELECT why FROM agent_tool_use WHERE agent='kid' AND tool='web_search' ORDER BY id")]
        self.assertEqual(whys, ["ok", "rate_cap_hour"])
        self.assertEqual(len(self.fake_web.calls), 1)


class ChatThreadExcerpt(s3.MailBase):
    """S3 audit LOW 1: chat's gmail_thread used the agent's 600-character limit, not chat's 2000."""

    def test_chat_thread_rows_use_the_chat_excerpt_limit(self):
        from jarvis_engine import chat_gmail
        rows = agent_tools._rows_for_model({"messages": [{"id": "m1", "body": "x" * 1500}]}, "messages",
                                           chat_gmail.CHAT_EXCERPT_CHARS)
        self.assertEqual(len(rows["messages"][0]["excerpt"]), 1500)
        self.assertEqual(len(agent_tools._rows_for_model({"messages": [{"id": "m1", "body": "x" * 1500}]},
                                                         "messages")["messages"][0]["excerpt"]), agent_tools.MAIL_EXCERPT_CHARS)

    def test_the_chat_thread_tool_passes_the_chat_limit(self):
        from jarvis_engine import chat_gmail
        svc = mock.Mock()
        svc.thread.return_value = {"messages": [{"id": "m1", "body": "y" * 2500}]}
        with mock.patch.object(chat_gmail, "_service", return_value=svc):
            out = chat_gmail.run(self.access, self.conn, {}, {}, "gmail_thread", {"thread_id": "t1"})
        self.assertTrue(out["ok"], out)
        msg = out["result"]["messages"][0]
        self.assertEqual(len(msg["excerpt"]), chat_gmail.CHAT_EXCERPT_CHARS)
        self.assertNotIn("body", msg)


class StepMetricExcludesModel(s3.F1Base):
    """S3 audit LOW 2: the 'excluding the model' agent-step metric must not include model time."""

    def test_model_time_is_subtracted(self):
        import test_v1120_s3_perf as perf
        tid = self.queue()
        slow = perf.TimedModel(s3.ContextLossModel(), delay=0.3)
        task, per_step = perf.agent_step_ms(self, tid, slow)
        self.assertEqual(task["state"], "done")
        self.assertGreaterEqual(slow.model_s, 0.3 * slow.calls)
        self.assertLess(per_step, 300, "0.3 s of model per call is not counted in the per-step figure")


import test_brain_providers as tbp  # noqa: E402
from jarvis_engine import brain_providers as bp  # noqa: E402

FAKE_KEY = "sk-FAKE-FIXTURE-KEY-0000"  # a fake key: never a real one


class ProvidersForm(tbp.Case):
    """The two AI-providers form bugs from the S3 item 10 report."""

    def test_saving_a_key_logs_a_valid_label_and_the_key_stays_in_the_vault_only(self):
        ident = self.add_provider(secret=FAKE_KEY, enabled=False)
        row = self.conn.execute("SELECT code, detail FROM action_log WHERE code = 'provider_key_saved'").fetchone()
        self.assertEqual(row, ("provider_key_saved", "metadata_only"), "was detail=invalid: a space failed the label rule")
        self.assertEqual(self.backend.values["Jarvis/provider/" + ident], FAKE_KEY.encode())
        for table in ("action_log", "engine_state"):
            for r in self.conn.execute("SELECT * FROM %s" % table):
                self.assertNotIn(FAKE_KEY, json.dumps(r, default=str), table)
        self.assertNotIn(FAKE_KEY, json.dumps(bp.listing(self.conn, self.backend)))

    def test_no_provider_log_detail_is_stored_as_invalid(self):
        ident = self.add_provider(secret=FAKE_KEY)
        bp.remove(self.conn, self.log, ident, "cj_gui", self.backend)
        self.assertEqual([r for r in self.conn.execute(
            "SELECT code, detail FROM action_log WHERE code LIKE 'provider%' AND detail = 'invalid'")], [])

    def test_the_role_choices_include_claude_cli_and_every_choice_saves(self):
        choices = bp.listing(self.conn, self.backend)["builtin_choices"]
        self.assertEqual([c[0] for c in choices], ["ollama", "claude"])
        self.assertIn("Claude", choices[1][1])
        for ident, _ in choices:
            bp.set_role(self.conn, self.log, "planning", {"chain": [ident], "hosted_allowed": False}, "cj_gui")
            self.assertEqual(bp.roles(self.conn)["planning"]["chain"], [ident])

    def test_the_role_dropdown_is_built_from_the_listings_choices(self):
        from jarvis_gui import server
        js = (server.STATIC_DIR / "providers.js").read_text(encoding="utf-8")
        start = js.index("function rolesCard")
        body = js[start:js.index("return card;", start)]
        self.assertIn("d.builtin_choices", body, "the dropdown offers the server's built-in choices (ollama, claude)")
        self.assertNotIn('[["", "None"], ["ollama"', body, "no hard-coded list that leaves Claude (CLI) out")


def load_tests(loader, tests, pattern):
    """Only this module's own tests (the s3 base classes carry tests of their own)."""
    suite = unittest.TestSuite()
    for cls in (Budgets, ChatThreadExcerpt, StepMetricExcludesModel, ProvidersForm):
        for name in loader.getTestCaseNames(cls):
            if name in cls.__dict__:
                suite.addTest(cls(name))
    return suite


if __name__ == "__main__":
    unittest.main()
