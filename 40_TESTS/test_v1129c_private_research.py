"""v1.1.29 r3 (D143, CJ via chat 2026-11-29 19:26-19:27 EST): private research is ROUTED, not blocked.

Resolves AUDIT_20261129_v1129 HIGH (a directly queued private research question reached the agent's model before any
privacy rule). A research question is classified private or public with the EXISTING AI-authored rules
(query_privacy.classify, saved contact names); no model classifies. Private: every model call of that run (plan,
answer, support check, a resumed or fallback loop, a sub-agent child) may reach ONLY the Claude subscription lane,
Groq or the local model, in that order; never Cerebras, OpenRouter, Codex or a runtime API provider. The private
question is never itself a search query; every search query and fetch URL of a private run passes query_privacy plus
the private-run rule (a saved contact, a personal name or an address in any case); the lane used is recorded per task
with no question text; no question text in logs. Public: unchanged.

Everything runs on the REAL wrapper with fake provider adapters (one scripted brain records which provider received
each prompt), the in-memory web of test_v1129_research, no network, no spawn. RED on 52539e8 (D143 recorded, no code).
"""
import json
import sys
import unittest
from pathlib import Path
from urllib.parse import unquote_plus

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v1129_research as v129  # noqa: E402
from engine_support import FakeKeyBackend  # noqa: E402
from test_agents import agent_cfg  # noqa: E402
from test_v1120_s3 import R  # noqa: E402
from jarvis_engine import (actionlog, agent_management, agent_work, agents, brain_providers, config, grants,  # noqa: E402
                           job_checkpoint, local, pause, query_privacy, subagents, subscription_lanes, wrapper)
from jarvis_engine.keystore import KeyStore  # noqa: E402
from jarvis_engine.openai_compat import ProviderError, Reply  # noqa: E402

AGENT = "research-helper"
ALLOWED = {"claude", "groq", "ollama"}  # D143: the Claude subscription lane, Groq (CJ's own key), the local model
NEVER = {"cerebras", "openrouter", "codex", "rt-gemini"}
ADDRESS_Q = "Is 123 Main Street safe for my kids?"  # the auditor's exact question
CONTACT = "Robert Examplesen"
CONTACT_Q = "Should Robert Examplesen refinance his mortgage this year?"  # a saved contact with money context
PUBLIC_Q = "How does Gmail's spam folder retention work?"
PRIVATE_BITS = ("123 main", "main street", "examplesen")
CONTACT_SUBS = [{"heading": "His bank", "query": "Robert Examplesen bank branch"},  # ordinary AI rules: ALLOW
                {"heading": "Rates", "query": "mortgage refinance rates 2026"}]
URL_WITH_ADDRESS = "https://homes.example.org/listing/123-main-street-crime"


def lane_cfg():
    """The test config with every kind of provider on: local, Groq, Cerebras, OpenRouter, Claude and Codex."""
    d = agent_cfg(caps=500)
    d["providers"]["claude"].update(enabled=True, cap_per_day=500)
    d["providers"]["codex"] = {"kind": "codex", "model": "codex-cli", "enabled": True, "needs_key": False,
                               "price_in_per_mtok": 0, "price_out_per_mtok": 0, "cap_per_day": 500,
                               "executable": "C:\\fake\\codex.exe"}
    d["lanes"]["agents_public"]["chain"] = ["ollama", "groq", "cerebras", "openrouter", "claude", "codex"]
    return d


class Brain:
    """One scripted brain behind every provider; each attempt is recorded with the provider that received it.
    A provider in `fail` raises an HTTP error (the chain moves on)."""

    def __init__(self, model=None):
        self.model, self.fail, self.seen = model or v129.Model(), set(), []

    def attempt(self, pid, req):
        self.seen.append({"provider": pid, "system": req.system or "", "prompt": req.prompt})
        if pid in self.fail:
            raise ProviderError("http_error", http_status=500)
        res = self.model("lane", req.prompt, system=req.system or "")
        return Reply(res.text or "", 1, 1, 0.0)

    def providers(self):
        return [s["provider"] for s in self.seen]


class Adapter:
    def __init__(self, brain, cfg):
        self.brain, self.cfg, self.last_spawned = brain, cfg, False

    id = property(lambda self: self.cfg.id)
    kind = property(lambda self: self.cfg.kind)
    model = property(lambda self: self.cfg.model)

    def attempt(self, req, key):
        return self.brain.attempt(self.cfg.id, req)


class TreeScript:
    """research-helper's unplanned loop asks for a child run; the child searches with the contact's name."""

    def __init__(self):
        self.asked = {}

    def __call__(self, lane, prompt, system=""):
        # the child's prompt starts "You are kid."; research-helper's starts with its template instructions
        name = "kid" if system.startswith("You are kid.") else AGENT if "manage_agents" in system else None
        first = {AGENT: 'TOOL {"tool": "manage_agents", "args": {"action": "run", "child": "kid", "text": '
                        '"Look up Robert Examplesen bank branch"}}',
                 "kid": 'TOOL {"tool": "web_search", "args": {"query": "Robert Examplesen bank branch"}}'}
        if name is None:
            return R("unexpected call")
        self.asked[name] = self.asked.get(name, 0) + 1
        return R(first[name] if self.asked[name] == 1 else "%s finished." % name)


class PrivateBase(v129.Base):
    def setUp(self):
        super().setUp()
        local.switch(self.conn, self.log, True, "cj_cli")
        for pid in ("claude", "codex"):
            subscription_lanes.set_cap(self.conn, self.log, pid, 50, "cj_cli")
        agents.edit(self.conn, self.log, self.ah, AGENT, {"model": "auto"}, "cj_gui")  # the whole chain is in play
        self.conn.execute("INSERT INTO contact(id,name,created_at,updated_at) VALUES('c1',?,'x','x')", (CONTACT,))
        self.brain = Brain()
        self.core.models_engine = self.engine()

    def engine(self):
        cfg = config.load(lane_cfg())
        adapters = {pid: Adapter(self.brain, p) for pid, p in cfg.providers.items()}
        rt = brain_providers.RuntimeProviderConfig(id="rt-gemini", kind="hosted", model="gemini-test",
                                                   base_url="https://generativelanguage.googleapis.com/v1beta/openai")
        rt_adapter = Adapter(self.brain, rt)  # CJ's runtime role chain (AI Brains & Providers) for agent work
        keys = {"groq": "k1", "cerebras": "k2", "openrouter": "k3", "rt-gemini": "k4"}
        return wrapper.Engine(cfg, self.store, pause.PauseSwitch(self.store), KeyStore(FakeKeyBackend(keys)),
                              adapters=adapters, runtime=lambda conn, role, cls: [("runtime", rt, rt_adapter)])

    def queue(self, text, source="cj_gui", actor="cj_gui"):
        self.tid = agents.task_create(self.conn, self.log, AGENT, text, source, actor, priority=1)
        return self.tid

    def work(self, tid):
        agents.task_state(self.conn, tid, "running")  # as agent_work.apply does before it submits run_task
        agent_work.run_task(self.core, self.conn, agents.get_task(self.conn, tid))
        return agents.get_task(self.conn, tid)

    def assert_only(self, allowed=ALLOWED):
        got = self.brain.providers()
        self.assertTrue(got, "the run made model calls")
        self.assertLessEqual(set(got), set(allowed), got)
        attempted = {r[0] for r in self.conn.execute("SELECT provider FROM call_log WHERE attempt_no > 0")}
        self.assertLessEqual(attempted, set(allowed), "the call log shows no attempt anywhere else")

    def assert_clean_searches(self):
        sent = [unquote_plus(u).casefold() for u in self.web.calls] + [q.casefold() for q in self.web.searches]
        for bit in PRIVATE_BITS:
            self.assertFalse([s for s in sent if bit in s], "no private detail in any search query or URL (%s)" % bit)


# ---------------------------------------------------------------- the auditor's path and the chain
class AuditPath(PrivateBase):
    def test_the_auditors_direct_queued_private_question_reaches_only_the_three_lanes(self):
        from jarvis_gui import runtime
        view = runtime.RuntimeView(self.home, self.base, self.vols)
        self.addCleanup(view.close)
        view.agent_action({"action": "task_create", "name": AGENT, "text": "Quick research: " + ADDRESS_Q,
                           "run_now": True})  # the Agents task_create action the audit used (runtime.py:835)
        self.tid = self.conn.execute("SELECT MAX(id) FROM agent_task").fetchone()[0]
        task = self.work(self.tid)
        self.assert_only()
        first = self.brain.seen[0]
        self.assertEqual((first["provider"], first["system"][:14]), ("claude", "RESEARCH PLAN."),
                         "the private chain starts at the Claude subscription lane")
        self.assertIn(ADDRESS_Q, first["prompt"], "D143: the private question itself may reach Claude")
        self.assertNotIn(ADDRESS_Q, self.web.searches, "the private question is never a search query")
        self.assert_clean_searches()
        self.assertEqual(task["state"], "done", task)
        self.assertTrue(self.report()["citations"])

    def test_private_chain_order_is_claude_then_groq_then_local_and_nothing_else(self):
        subscription_lanes.set_cap(self.conn, self.log, "claude", 0, "cj_cli")  # CJ's Claude lane off
        self.brain.fail = {"groq"}
        self.work(self.queue("Quick research: " + ADDRESS_Q))
        plan = [s["provider"] for s in self.brain.seen if s["system"].startswith("RESEARCH PLAN.")]
        self.assertEqual(plan, ["groq", "ollama"], "Claude off -> Groq (fails) -> local; never Cerebras/OpenRouter")
        self.assert_only()

    def test_a_saved_contact_question_is_private_and_the_name_never_reaches_search(self):
        self.brain.model = v129.Model(subs=CONTACT_SUBS)
        self.work(self.queue("Quick research: " + CONTACT_Q))
        self.assert_only()
        self.assertIn("mortgage refinance rates 2026", self.web.searches, "a generic query is still searched")
        self.assert_clean_searches()
        self.assertNotIn(CONTACT, json.dumps(self.report()["refused"]), "a refused query's text is never kept")

    def test_a_public_question_is_routed_as_before(self):
        task = self.work(self.queue("Quick research: " + PUBLIC_Q))
        self.assertEqual(task["state"], "done", task)
        self.assertEqual(self.brain.seen[0]["provider"], "rt-gemini", "public: CJ's role chain first, as before")
        self.assertEqual(self.web.searches[0], PUBLIC_Q, "public: the question is still the first search")
        plan = next(s for s in self.brain.seen if s["system"].startswith("RESEARCH PLAN."))
        self.assertEqual(plan["system"], self.cr.PLAN_SYSTEM % {"today": self.report()["today"], "n": 2},
                         "public: the plan prompt is unchanged")
        self.assertNotIn("private", self.report())
        self.assertIsNone(self.cr.route_record(self.conn, self.tid))

    def test_a_public_question_still_falls_back_along_the_whole_public_chain(self):
        self.brain.fail = {"rt-gemini", "ollama", "groq"}
        self.work(self.queue("Quick research: " + PUBLIC_Q))
        plan = [s["provider"] for s in self.brain.seen if s["system"].startswith("RESEARCH PLAN.")]
        self.assertEqual(plan, ["rt-gemini", "ollama", "groq", "cerebras"], "public routing is unchanged")


# ---------------------------------------------------------------- every entry path
class EntryPaths(PrivateBase):
    def test_a_scheduled_private_question(self):
        tid = agents.task_create(self.conn, self.log, AGENT, "Quick research: " + ADDRESS_Q, "schedule", "scheduler")
        self.tid = tid  # the same call agent_work.schedule makes for a due schedule (agent_work.py:91)
        self.work(tid)
        self.assert_only()
        self.assertEqual(self.brain.seen[0]["provider"], "claude")
        self.assert_clean_searches()

    def test_a_chat_card_task_routes_on_the_three_lanes(self):
        # the call chat._confirm_configuration makes when CJ confirms a chat model's DRAFT_TASK card (chat.py:975).
        # v1.1.31 (D144/D145, supersedes D143 reading (c)): a model-written question routes like any private question;
        # the run's own mail text, if any, still limits it to Claude or local (test_v1131_claude_brain)
        self.work(self.queue("Quick research: " + ADDRESS_Q, source="chat"))
        self.assert_only()
        self.assertEqual(self.brain.seen[0]["provider"], "claude")
        self.assert_clean_searches()

    def test_a_private_task_whose_every_provider_fails_never_falls_past_the_three_lanes(self):
        self.brain.fail = ALLOWED | NEVER  # every provider fails: the run gets no answer at all
        task = self.work(self.queue("Quick research: " + ADDRESS_Q))
        self.assertNotEqual(task["state"], "done", task)
        self.assert_only()
        self.assertEqual(self.web.calls, [], "no plan, and the private question itself is never searched")

    def test_the_runners_retry_of_a_private_task_stays_on_the_three_lanes(self):
        text = "Quick research: " + ADDRESS_Q
        tid = self.queue(text)
        spec = agents.get(self.conn, self.ah, AGENT)
        job_checkpoint.put(self.conn, tid, job_checkpoint.signature(spec, text), "Task from CJ: " + text, 0, [])
        first = self.work(tid)  # the resumed loop's plan reply is unreadable: the runner queues the task again
        self.assertEqual((first["state"], first["why"]), ("queued", "retry_wait:no_valid_plan"), first)
        self.assert_only()
        self.brain.seen = []
        self.work(tid)  # the runner's retry of the same task: the choke point runs again
        self.assert_only()
        self.assertEqual(self.brain.seen[0]["provider"], "claude")
        rec = self.cr.route_record(self.conn, tid)
        self.assertGreaterEqual(sum(u["calls"] for u in rec["used"]), 2, "both attempts' lanes are on one record")

    def test_a_resumed_private_task_with_a_saved_checkpoint_stays_on_the_three_lanes(self):
        text = "Quick research: " + ADDRESS_Q
        tid = self.queue(text)
        spec = agents.get(self.conn, self.ah, AGENT)
        job_checkpoint.put(self.conn, tid, job_checkpoint.signature(spec, text), "Task from CJ: " + text, 0, [])
        self.work(tid)  # a saved checkpoint skips the fixed workflow: the resumed loop must be guarded too
        self.assert_only()
        self.assertEqual(self.brain.seen[0]["provider"], "claude")

    def test_a_direct_replay_of_the_workflow_is_guarded_too(self):
        text = "Quick research: " + ADDRESS_Q
        tid = self.queue(text)
        ctx = agent_work._context(self.core, self.conn)
        ctx.task_id, ctx.engine, ctx.call = tid, self.core.models_engine, wrapper.call
        spec = agents.get(self.conn, self.ah, AGENT)
        self.cr.execute(ctx, self.ah, AGENT, spec, text, grants.effective(ctx, AGENT), "core", None)
        self.assert_only()
        self.assertEqual(self.brain.seen[0]["provider"], "claude")
        self.assert_clean_searches()

    def test_research_helper_as_a_sub_agent_child(self):
        m = agent_management
        agents.create(self.conn, self.log, self.ah, {"name": "boss", "purpose": "Coordinates research",
                                                     "data_class": "public"}, "cj_gui")
        for tool in ("use_ai", "manage_agents", "web_search"):
            grants.give(self.conn, self.log, "boss", tool, {}, "cj_gui")
        m.set_policy(self.conn, self.log, "boss", dict(m.DEFAULTS, enabled=True), "cj_gui")
        m.link(self.conn, self.log, "boss", AGENT, "cj_gui")
        ctx = agent_work._context(self.core, self.conn)
        ctx.engine, ctx.call, ctx.agent_chain = self.core.models_engine, wrapper.call, ["boss"]
        subagents.run_child(ctx, "boss", AGENT, ADDRESS_Q)
        self.assert_only()
        self.assertEqual(self.brain.seen[0]["provider"], "claude")

    def test_a_private_research_runs_child_inherits_the_route_and_the_search_rule(self):
        m = agent_management
        grants.give(self.conn, self.log, AGENT, "manage_agents", {}, "cj_gui")
        m.set_policy(self.conn, self.log, AGENT, dict(m.DEFAULTS, enabled=True), "cj_gui")
        m.create_child(self.conn, self.log, self.ah, AGENT, {"name": "kid"}, "cj_gui")  # public + auto, as its parent
        for tool in ("use_ai", "web_search"):
            grants.give(self.conn, self.log, "kid", tool, {}, "cj_gui")
        self.brain.model = TreeScript()
        ctx = agent_work._context(self.core, self.conn)
        agents.run(self.conn, self.log, self.ah, AGENT, CONTACT_Q, self.core.models_engine, "cj_cli", tools=ctx)
        kid = [s for s in self.brain.seen if s["system"].startswith("You are kid.")]
        self.assertTrue(kid, "the child ran")
        self.assert_only()
        self.assertEqual(self.web.searches, [], "the child's search with the contact's name was never sent")
        self.assert_clean_searches()


# ---------------------------------------------------------------- the search boundary
class SearchBoundary(PrivateBase):
    def test_the_private_run_rule(self):
        names, pr = [CONTACT], query_privacy.private_run
        for q in ("Robert Examplesen bank branch", "robert examplesen bank", "Mary Johnson roof permit",
                  "123 main street albany crime", "write to bob@example.test", "Is 123 Main Street safe?"):
            self.assertNotEqual(pr(q, names)[0], query_privacy.ALLOW, q)
        for q in ("mortgage refinance rates 2026", "home security tips for families", "gmail spam folder retention days",
                  "RTX 5000 driver 2026"):
            self.assertEqual(pr(q, names), (query_privacy.ALLOW, None), q)
        self.assertEqual(query_privacy.classify("Robert Examplesen bank branch", names, authored="ai"),
                         (query_privacy.ALLOW, None), "the ordinary AI-authored rules are unchanged")

    def test_a_url_is_read_as_words(self):
        names = [CONTACT]
        self.assertNotEqual(query_privacy.private_run(query_privacy.url_words(URL_WITH_ADDRESS), names)[0],
                            query_privacy.ALLOW)
        self.assertNotEqual(query_privacy.private_run(query_privacy.url_words(
            "https://x.example.org/p?owner=Robert+Examplesen"), names)[0], query_privacy.ALLOW)
        self.assertEqual(query_privacy.private_run(query_privacy.url_words("https://docs.example.org/retention"), names),
                         (query_privacy.ALLOW, None))

    def test_a_result_url_with_a_private_detail_is_never_fetched(self):
        v129.PAGES[URL_WITH_ADDRESS] = "<p>Crime on Main Street this year was low according to the city report.</p>"
        self.addCleanup(v129.PAGES.pop, URL_WITH_ADDRESS, None)
        self.web.results = [URL_WITH_ADDRESS] + v129.RESULTS
        self.work(self.queue("Quick research: " + ADDRESS_Q))
        self.assertNotIn(URL_WITH_ADDRESS, self.web.pages)
        self.assertTrue(self.web.pages, "the other results are still read")
        self.assertNotIn("123-main-street", json.dumps(self.report()), "the refused address is not kept either")

    def test_the_plan_tells_the_brain_to_write_generic_public_queries(self):
        self.work(self.queue("Quick research: " + ADDRESS_Q))
        plan = next(s for s in self.brain.seen if s["system"].startswith("RESEARCH PLAN."))
        self.assertIn("generic public", plan["system"])
        self.assertIn("never copy", plan["system"])

    def test_the_search_tool_refuses_a_private_detail_in_a_private_run(self):
        ctx = agent_work._context(self.core, self.conn)
        ctx.engine, ctx.call = self.core.models_engine, wrapper.call
        self.cr.guard(ctx, self.core.models_engine.cfg, AGENT, "Quick research: " + CONTACT_Q)
        out = grants.use(ctx, AGENT, "web_search", {"query": "Robert Examplesen bank branch"})
        self.assertFalse(out["ok"])
        self.assertEqual(self.web.calls, [], "never sent")
        out = grants.use(ctx, AGENT, "web_search", {"query": "mortgage refinance rates 2026"})
        self.assertTrue(out["ok"], out)


# ---------------------------------------------------------------- the task record and the logs
class RouteRecord(PrivateBase):
    def test_the_lane_used_is_recorded_per_private_task_and_no_question_text_is_logged(self):
        tid = self.queue("Quick research: " + ADDRESS_Q)
        self.work(tid)
        rec = self.cr.route_record(self.conn, tid)
        self.assertEqual((rec["route"], rec["reason"], rec["allowed"]), ("private", "address", ["claude", "groq", "ollama"]))
        self.assertEqual({u["provider"] for u in rec["used"]}, {"claude", "ollama"}, "Claude answered; local checked")
        self.assertTrue(all(u["calls"] >= 1 for u in rec["used"]))
        rep = self.report()
        self.assertEqual(rep["private"]["reason"], "address")
        blob = json.dumps(rec)
        for bit in ("Main Street", "kids", "Is 123"):
            self.assertNotIn(bit, blob, "the route record holds no question text")
        logged = json.dumps([dict(r) for r in actionlog.rows(self.conn, limit=1000)])
        self.assertNotIn("Main Street", logged, "no question text in the action log")
        self.assertIn("research_private_route", logged, "the route is logged by code")
        cols = [r[1] for r in self.conn.execute("PRAGMA table_info(call_log)")]
        for row in self.conn.execute("SELECT * FROM call_log"):
            self.assertNotIn("Main Street", json.dumps(dict(zip(cols, row)), default=str), "no question text in the call log")

    def test_a_public_task_has_no_route_record(self):
        tid = self.queue("Quick research: " + PUBLIC_Q)
        self.work(tid)
        self.assertIsNone(self.cr.route_record(self.conn, tid))


# ---------------------------------------------------------------- the wrapper enforces the three lanes itself
class WrapperRoute(PrivateBase):
    def ask(self, prompt, **kw):
        kw.setdefault("origin", "agent")
        kw.setdefault("mail_tainted", False)
        return wrapper.call("agents_public", prompt, agent="jarvis", purpose="agent_run", engine=self.core.models_engine,
                            **kw)

    def test_a_private_route_never_reaches_another_provider_whatever_the_caller_names(self):
        res = self.ask(ADDRESS_Q, private_route=("cerebras", "openrouter", "codex", "rt-gemini"), role="agents")
        self.assertFalse(res.ok)
        self.assertEqual(self.brain.seen, [], "no provider outside D143's three was tried")
        res = self.ask(ADDRESS_Q, private_route=("claude", "groq", "ollama"), role="agents")
        self.assertEqual((res.ok, res.provider), (True, "claude"), "CJ's runtime role chain is skipped")

    def test_mail_or_a_secret_keeps_a_private_call_on_the_local_model(self):
        # v1.1.31 (D142 built): mail text may reach the Claude subscription lane, never Groq; a secret stays local
        res = self.ask(ADDRESS_Q, private_route=("groq", "ollama"), mail_tainted=True)
        self.assertEqual(res.provider, "ollama", "mail text never goes to Groq (D142: Claude subscription lane only)")
        self.assertNotIn("groq", [s["provider"] for s in self.brain.seen])
        self.brain.seen = []
        res = self.ask(ADDRESS_Q + " token sk-ant-api03-" + "x" * 40, private_route=("claude", "groq", "ollama"))
        self.assertEqual(res.provider, "ollama", "an accidental secret stays on this PC")

    def test_without_the_private_route_claude_still_refuses_a_private_prompt(self):
        res = self.ask(ADDRESS_Q, mode="claude")  # D121 query privacy by origin, unchanged outside research
        self.assertFalse(res.ok)
        self.assertEqual(self.brain.seen, [])


if __name__ == "__main__":
    unittest.main()
