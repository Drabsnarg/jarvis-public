"""v1.1.35 (D152 item 1): sub-agents proven live - research-helper hands ONE sub-question of a Deep run to a child.

Phase A (70_LOGS/v1135/v1135_A_subagents_report.md): the sub-agent path (subagents.run_child, agent_management) has never
run live (0 links, 0 policies, 0 delegations, 0 manage_agents steps). v1.1.35 builds the research child on that path's
rules, inside research-helper's own fixed workflow (code picks every step; the model only writes text):

- Spawn: a Deep run whose plan has 2+ sub-queries hands its LAST sub-query to ONE child, `research-helper.sub-1` (a name
  no stored agent can have), right after planning. The child searches that sub-query, reads up to 3 of ITS OWN results,
  answers that one section with quoted claims and support-checks them locally, exactly like a parent section.
- Grants: the child's tools are research-helper's own LIVE use_ai, web_search and web_fetch grants, read fresh at every
  use, with the same scopes and limits (never wider; write_output, gmail and every other tool are not the child's). A
  revoke of a parent grant lands on the child's next use.
- Budgets: the child's searches, pages and AI calls come out of the PARENT run's caps; each child tool use is counted
  for the parent too (`by_child` rows), and research-helper's hourly / daily grant limits and its own AI-calls-a-day cap
  count them (children count against the parent's AI budgets).
- Limits: depth 1 (a child never spawns); 1 child per run (and the run-wide subagents.MAX_CHILDREN); the child's
  max_tokens never above the parent's; a wall-clock limit (CHILD_SECONDS) and the child's own AI-call share.
- Cancel / pause / kill of the parent task or agent reach the child at its next step (and end a model call in flight).
- Trace: the task record (F1) shows the parent's `manage_agents` run step -> the child's own search / fetch steps
  (parent_step) -> the result on the parent's step (child, budget, steps, claims, sources); the report lists the child.
- Result: the child's checked claims are that section of the parent's report, citing the child's pages; the child's
  pages also feed the parent's overview. A child that fails (time limit, no page) leaves its sub-query to the parent.
Fakes only (test_v1129_research's in-memory web and scripted model); no network, no live model.
"""
import datetime as dt
import json
import sys
import unittest
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v1129_research as t  # noqa: E402
import test_v1129b_research as tb  # noqa: E402
import test_v1129c_private_research as c143  # noqa: E402
from test_v1120_s3 import R  # noqa: E402
from jarvis_engine import agents, grants, research_desk as rd, subagents, task_record as tr  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
AGENT = "research-helper"
CHILD = "research-helper.sub-1"
CHILD_URL = "https://restore.example.org/howto"
CHILD_PAGE = ("<p>To restore a message from Spam, open the Spam folder, select the message and click Not spam to move it "
              "back to the inbox.</p>")
SUBS3 = [{"heading": "How long Spam keeps mail", "query": "gmail spam folder retention days"},
         {"heading": "Keeping mail out of Spam", "query": "gmail filter never send to spam"},
         {"heading": "Getting mail back", "query": "restore message from gmail spam"}]
CHILD_Q = SUBS3[-1]["query"]


class QueryWeb(t.FakeWeb):
    """The fake web, but the child's sub-query finds the child's own page first."""

    def __call__(self, url, host):
        if host == t.SEARCH_HOST and parse_qs(urlsplit(url).query)["q"][0] == CHILD_Q:
            keep = self.results
            self.results = [CHILD_URL] + keep
            try:
                return super().__call__(url, host)
            finally:
                self.results = keep
        return super().__call__(url, host)


class Base(tb.Base):
    def setUp(self):
        super().setUp()
        t.PAGES[CHILD_URL] = CHILD_PAGE
        self.addCleanup(t.PAGES.pop, CHILD_URL, None)
        self.web = QueryWeb()
        self.web.results = list(tb.t.RESULTS)
        self.core.agent_fetch = self.web

    def deep(self, subs=SUBS3, **kw):
        return self.research(mode="deep", model=tb.SupportModel(subs=subs, verdict=lambda p: True), **kw)

    def steps(self):
        return tr.steps(self.conn, self.tid)

    def child_steps(self):
        return [s for s in self.steps() if s["agent"] == CHILD]

    def uses(self, agent, why=None):
        q = "SELECT tool, COUNT(*) FROM agent_tool_use WHERE agent = ? AND ok = 1" + (" AND why = ?" if why else "") + \
            " GROUP BY tool"
        return dict(self.conn.execute(q, (agent, why) if why else (agent,)).fetchall())

    def log_codes(self):
        return [r for r in self.conn.execute("SELECT code, detail FROM action_log WHERE code LIKE 'subagent%' ORDER BY id")]


class Spawn(Base):
    def test_a_deep_run_hands_its_last_sub_question_to_one_child(self):  # RED: no children
        task = self.deep()
        self.assertEqual(task["state"], "done", task)
        rep = self.report()
        kids = rep.get("children")
        self.assertEqual(len(kids or []), 1, kids)
        kid = kids[0]
        self.assertEqual((kid["agent"], kid["parent"], kid["heading"], kid["ok"]), (CHILD, AGENT, "Getting mail back", True))
        self.assertEqual([c for c, _ in self.log_codes()], ["subagent_started", "subagent_done"])
        self.assertIn("parent=%s,child=%s" % (AGENT, CHILD), self.log_codes()[0][1])
        self.assertEqual(self.web.searches.count(CHILD_Q), 1, "the child searched its sub-question; the parent did not")

    def test_quick_runs_and_short_plans_never_spawn(self):
        self.research(mode="quick", model=tb.SupportModel(subs=SUBS3, verdict=lambda p: True))
        self.assertFalse(self.report().get("children"))
        self.assertFalse(tr.exists(self.conn, self.tid))
        self.deep(subs=SUBS3[:1])
        self.assertFalse(self.report().get("children"))

    def test_the_task_record_shows_parent_then_child_then_result(self):  # RED: no record
        self.deep()
        rows = self.steps()
        parent = rows[0]
        self.assertEqual((parent["agent"], parent["tool"], parent["state"]), (AGENT, "manage_agents", "pass"))
        self.assertEqual(parent["args"], {"action": "run", "child": CHILD, "sub_query": 3})
        ev = parent["evidence"]
        for key in ("child", "child_budget", "child_steps", "claims_kept", "claims_unchecked", "sources", "ai_calls"):
            self.assertIn(key, ev)
        self.assertEqual(ev["child"], CHILD)
        self.assertGreater(ev["claims_kept"], 0)
        kids = self.child_steps()
        self.assertEqual([s["tool"] for s in kids][:2], ["web_search", "web_fetch"])
        self.assertTrue(all(s["parent_step"] == parent["step_no"] for s in kids))
        self.assertTrue(all(s["state"] == "pass" for s in kids), [s["state"] for s in kids])
        self.assertEqual(ev["child_steps"], len(kids))
        self.assertEqual(tr.record(self.conn, self.tid)["state"], "done")

    def test_the_parents_answer_uses_the_childs_cited_result(self):  # RED
        self.deep()
        rep = self.report()
        section = next(s for s in rep["sections"] if s["heading"] == "Getting mail back")
        self.assertEqual(section.get("by"), CHILD)
        self.assertTrue(section["claims"], section)
        urls = {rep["citations"][c["citation"] - 1]["url"] for c in section["claims"]}
        self.assertIn(CHILD_URL, urls)
        src = next(s for s in rep["sources"] if s["url"] == CHILD_URL)
        self.assertEqual(src.get("by"), CHILD)
        self.assertIn(section["claims"][0]["text"], rep["answer"])
        self.assertIn(src["n"], rep["children"][0]["sources"])
        self.assertTrue(all(s.get("by") == CHILD for s in rep["sources"] if s["n"] in rep["children"][0]["sources"]))
        text = Path(self.ah.folder(AGENT, "output"), agents.get_task(self.conn, self.tid)["result"]).read_text(
            encoding="utf-8")
        self.assertIn("Sub-agent %s" % CHILD, text)

    def test_the_childs_pages_are_not_read_twice(self):
        self.deep()
        self.assertEqual(self.web.pages.count(CHILD_URL), 1)
        self.assertEqual(len(self.web.pages), len(set(self.web.pages)))


class Grants(Base):
    def test_the_childs_grants_are_the_parents_own_narrowed_to_three_tools(self):  # RED
        self.deep()
        kid = self.report()["children"][0]
        parent = {g["tool"]: g for g in grants.live(self.conn, AGENT)}
        self.assertIn("write_output", parent, "the template parent holds more than the child gets")
        got = {g["tool"]: g for g in kid["grants"]}
        self.assertEqual(set(got), {"use_ai", "web_search", "web_fetch"})
        for tool, g in got.items():
            self.assertLessEqual(g["per_hour"], parent[tool]["per_hour"])
            self.assertLessEqual(g["per_day"], parent[tool]["per_day"])
            self.assertEqual(g["scope"], parent[tool]["scope"])

    def test_the_child_view_is_read_fresh_and_never_wider(self):  # RED: no child_grants
        from jarvis_engine import cited_research as cr
        view = cr.child_grants(self.conn, AGENT)
        self.assertEqual({g["tool"] for g in view(None)}, {"use_ai", "web_search", "web_fetch"})
        self.assertEqual(view("write_output"), [])
        self.assertEqual(view("gmail"), [])
        grants.revoke(self.conn, self.log, AGENT, "web_fetch", "cj_gui")
        self.assertEqual(view("web_fetch"), [], "a revoke lands on the next use")

    def test_a_revoke_during_the_child_stops_its_page_reads(self):
        test = self

        class Revoking(QueryWeb):
            def __call__(web, url, host):  # CJ revokes web_fetch right after the child's search was answered
                out = QueryWeb.__call__(web, url, host)
                if host == t.SEARCH_HOST and CHILD_Q in web.searches and not getattr(web, "revoked", False):
                    web.revoked = True
                    grants.revoke(test.conn, test.log, AGENT, "web_fetch", "cj_gui")
                return out
        self.web = Revoking()
        self.web.results = list(tb.t.RESULTS)
        self.core.agent_fetch = self.web
        self.deep()
        self.assertEqual(self.web.pages, [], "after the revoke no page is read, by the child or the parent")
        refused = self.conn.execute("SELECT why, COUNT(*) FROM agent_tool_use WHERE agent=? AND tool='web_fetch' AND ok=0 "
                                    "GROUP BY why", (CHILD,)).fetchall()
        self.assertEqual([w for w, _ in refused], ["no_grant"], "the child's page reads were refused at the grant check")
        self.assertFalse([s for s in self.child_steps() if s["tool"] == "web_fetch"], "a refused use runs no step")


class Budgets(Base):
    def test_child_uses_are_counted_for_the_parent_and_inside_the_parents_caps(self):  # RED
        self.deep()
        rep = self.report()
        child = self.uses(CHILD)
        by_child = self.uses(AGENT, "by_child")
        self.assertEqual(child, by_child, "every child use is counted for the parent too")
        self.assertEqual(child.get("web_search"), 1)
        own_ai = self.conn.execute("SELECT COUNT(*) FROM agent_tool_use WHERE agent=? AND tool='use_ai' AND ok=1 AND "
                                   "why != 'by_child'", (AGENT,)).fetchone()[0]
        self.assertEqual(rep["used"]["ai_calls"], own_ai + child["use_ai"], "the run's AI calls include the child's")
        for k in ("searches", "fetches", "ai_calls"):
            self.assertLessEqual(rep["used"][k], rep["caps"][k], k)
        kid = rep["children"][0]
        self.assertEqual(kid["used"]["ai_calls"], child["use_ai"])
        for k in ("searches", "fetches", "ai_calls"):
            self.assertLessEqual(kid["used"][k], kid["caps"][k], k)

    def test_children_count_against_the_parents_own_daily_ai_cap(self):  # RED: by_child rows were left out
        cap = agents.get(self.conn, self.ah, AGENT)["caps"]["ai_calls_per_day"]
        when = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=180)).isoformat(timespec="seconds")
        for _ in range(cap - 4):
            self.conn.execute("INSERT INTO agent_tool_use(ts, agent, tool, ok, why) VALUES (?,?,?,1,'by_child')",
                              (when, AGENT, "use_ai"))
        self.deep()
        rep = self.report()
        self.assertLessEqual(rep["caps"]["ai_calls"], 4)
        self.assertLessEqual(rep["used"]["ai_calls"], 4)

    def test_a_run_without_room_for_a_child_does_not_spawn(self):
        with mock.patch.dict(self.cr.MODES["deep"], ai_calls=5):
            self.deep()
        self.assertFalse(self.report().get("children"))


class Limits(Base):
    def test_depth_one_and_one_child_per_run(self):
        self.deep(subs=SUBS3 + [{"heading": "More", "query": "gmail spam folder more"}])
        manage = [s for s in self.steps() if s["tool"] == "manage_agents"]
        self.assertEqual(len(manage), 1)
        self.assertEqual({s["agent"] for s in self.steps()}, {AGENT, CHILD}, "a child never spawns a grandchild")
        self.assertLessEqual(1, subagents.MAX_CHILDREN)

    def test_the_childs_tokens_never_pass_the_parents(self):
        seen = []
        model = tb.SupportModel(subs=SUBS3, verdict=lambda p: True)

        def spy(lane, prompt, **kw):
            seen.append((kw.get("max_tokens"), "Section: Getting mail back" in prompt))
            return model(lane, prompt, **kw)
        self.research(mode="deep", model=spy)
        cap = agents.get(self.conn, self.ah, AGENT)["caps"]["max_tokens"]
        self.assertTrue([m for m, child in seen if child], "the child's answer call was seen")
        self.assertTrue(all(m is not None and m <= cap for m, _ in seen), (seen, cap))

    def test_the_time_limit_stops_the_child_and_the_parent_does_that_part(self):  # RED
        with mock.patch.object(self.cr, "CHILD_SECONDS", 0):
            task = self.deep()
        self.assertEqual(task["state"], "done", task)
        rep = self.report()
        kid = rep["children"][0]
        self.assertEqual((kid["ok"], kid["why"]), (False, "child_time_limit"))
        parent = self.steps()[0]
        self.assertEqual((parent["state"], parent["evidence"]["why"]), ("fail", "child_time_limit"))
        section = next(s for s in rep["sections"] if s["heading"] == "Getting mail back")
        self.assertIsNone(section.get("by"), "the parent answered that part itself")
        self.assertEqual(self.web.searches.count(CHILD_Q), 1, "searched once, by the parent")

    def test_the_child_keeps_inside_its_ai_share(self):
        self.deep()
        kid = self.report()["children"][0]
        self.assertLessEqual(kid["caps"]["ai_calls"], 1 + self.report()["caps"]["claims"])
        self.assertLessEqual(kid["used"]["ai_calls"], kid["caps"]["ai_calls"])


class Stops(Base):
    def test_cancel_reaches_the_child(self):  # RED: no child
        def hook(url):
            if url == CHILD_URL:
                agents.task_cancel(self.conn, self.log, self.tid, "cj_gui")
        self.web.hook = hook
        task = self.deep()
        self.assertEqual(task["state"], "cancelled", task)
        self.assertEqual(self.web.pages, [CHILD_URL], "nothing after the cancel: no second child page, no parent step")
        self.assertFalse([r for r in rd.reports(self.conn) if r.get("task_id") == self.tid], "nothing saved")
        parent = self.steps()[0]
        self.assertEqual((parent["state"], parent["evidence"]["why"]), ("fail", "cancelled"))
        self.assertEqual([c for c, _ in self.log_codes()], ["subagent_started", "subagent_failed"])
        self.assertIn("why=cancelled", self.log_codes()[1][1])

    def test_pause_reaches_the_child(self):
        def hook(url):
            if url == CHILD_URL:
                agents.set_paused(self.conn, self.log, AGENT, True, "cj_gui")
        self.web.hook = hook
        task = self.deep()
        self.assertNotEqual(task["state"], "done", task)
        self.assertEqual(self.web.pages, [CHILD_URL])
        self.assertEqual(self.steps()[0]["state"], "fail")

    def test_a_cancel_ends_a_child_model_call_in_flight(self):
        stopped = []

        class Slow(tb.SupportModel):
            def __call__(model, lane, prompt, **kw):
                if (kw.get("system") or "").startswith("RESEARCH ANSWER.") and "Section: Getting mail back" in prompt:
                    agents.task_cancel(self.conn, self.log, self.tid, "cj_gui")
                    stopped.append(kw["cancelled"]())
                    return R("", ok=False, reason="cancelled")
                return tb.SupportModel.__call__(model, lane, prompt, **kw)
        task = self.research(mode="deep", model=Slow(subs=SUBS3, verdict=lambda p: True))
        self.assertEqual(stopped, [True], "the child's call sees the cancel")
        self.assertEqual(task["state"], "cancelled")


class Private(c143.PrivateBase):
    def test_a_private_runs_child_stays_on_the_private_route(self):
        self.brain.model = t.Model(subs=c143.CONTACT_SUBS + [{"heading": "Rules", "query": "mortgage refinance rules"}])
        task = self.work(self.queue("Deep research: " + c143.CONTACT_Q))
        self.assertIn(task["state"], ("done", "failed"), task)
        self.assert_only()
        self.assert_clean_searches()
        rows = tr.steps(self.conn, self.tid) if tr.exists(self.conn, self.tid) else []
        self.assertTrue([s for s in rows if s["agent"] == CHILD], "the private run spawned its child too")


class Desk(unittest.TestCase):
    def test_research_desk_shows_the_sub_agent(self):
        js = (REPO / "20_SRC/jarvis_gui/static/research-desk.js").read_text(encoding="utf-8")
        for text in ("report.children", "Sub-agent", "section.by"):
            self.assertIn(text, js)


class ReviewFixes(Base):
    """Builder self-review of 3bba9b4 (a review sub-agent, findings 1-5 and 8; all LOW)."""

    def test_a_restart_fails_an_interrupted_research_run_as_before(self):  # RED: uncertain_tool_completion / re-queued
        from jarvis_engine import agent_work
        self.deep()
        self.conn.execute("UPDATE agent_task SET state='running' WHERE id=?", (self.tid,))
        tr.set_state(self.conn, self.tid, "running")
        self.conn.execute("UPDATE task_step SET state='running' WHERE task_id=? AND tool='manage_agents'", (self.tid,))
        from types import SimpleNamespace
        with mock.patch.object(agent_work.worker, "Worker", lambda *a, **k: None),                 mock.patch.object(self.core, "store", SimpleNamespace(open=None), create=True),                 mock.patch.object(self.core, "log", lambda *a, **k: None, create=True):  # the fake core has neither
            agent_work.setup(self.core)
        task = agents.get_task(self.conn, self.tid)
        self.assertEqual((task["state"], task["why"]), ("failed", "interrupted"))

    def test_the_record_state_is_the_runs_not_the_childs(self):  # RED: "failed" although the run is done
        with mock.patch.object(self.cr, "CHILD_SECONDS", 0):
            task = self.deep()
        self.assertEqual(task["state"], "done")
        self.assertEqual(tr.record(self.conn, self.tid)["state"], "done")

    def test_a_cancelled_run_leaves_its_record_failed(self):
        self.web.hook = lambda url: agents.task_cancel(self.conn, self.log, self.tid, "cj_gui") if url == CHILD_URL else None
        self.deep()
        self.assertEqual(tr.record(self.conn, self.tid)["state"], "failed")

    def test_only_a_privacy_refusal_drops_the_childs_sub_query(self):  # RED: any refusal dropped it
        def refused(child, query):
            child.refused.append({"step": "search", "why": "rate_cap_hour"})
            return None
        with mock.patch.object(self.cr._ChildRun, "search", refused):
            task = self.deep()
        self.assertEqual(task["state"], "done")
        rep = self.report()
        self.assertNotIn({"refused": True}, rep["sub_queries"])
        self.assertEqual(self.web.searches.count(CHILD_Q), 1, "the parent searched it itself")

    def test_a_heading_shared_with_another_section_is_not_doubled(self):  # RED: the child's claims twice
        subs = [dict(SUBS3[0], heading="Getting mail back"), SUBS3[1], SUBS3[2]]
        self.deep(subs=subs)
        rep = self.report()
        mine = [s for s in rep["sections"] if s.get("by")]
        self.assertEqual(len(mine), 1, "only the child's own sub-query is its section")
        self.assertTrue(mine[0]["claims"])
        self.assertEqual([s["heading"] for s in rep["sections"]].count("Getting mail back"), 2)

    def test_an_unexpected_error_in_the_child_is_recorded(self):  # RED: the step stayed running
        with mock.patch.object(self.cr, "_child_work", side_effect=RuntimeError("boom")):
            self.deep()
        step = self.steps()[0]
        self.assertEqual((step["state"], step["evidence"]["why"]), ("fail", "error"))
        self.assertEqual([c for c, _ in self.log_codes()], ["subagent_started", "subagent_failed"])



if __name__ == "__main__":
    unittest.main()
