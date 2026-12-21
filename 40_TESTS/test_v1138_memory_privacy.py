"""v1.1.38 (D154 / D155 item 2, F2 memory): memory is private. Test-first (backend).

A call that carries memory text may reach only the Claude subscription lane (the built-in `claude -p`) or the local
model (lanes.memory_ok, the mail rule): never Groq, Codex, Cerebras, OpenRouter or a runtime provider; the skip rows say
`memory_not_allowed`. A private research route is intersected with it. Chat and the planner retrieve only CURRENT accepted
facts, record which ones they used, retry chat without facts (and say so) when no private AI is available, and a resumed
run that used memory stays private. memory_query returns current facts and marks the run private (closing the gap that
"sensitive" allowed free cloud). A chat query that repeats a memory fact is blocked from the search desk.
Fakes only: the real wrapper with scripted adapters, temp data root, no network, no model, no spawn.
"""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v1129c_private_research as c143  # noqa: E402
import test_v1120_s3 as s3  # noqa: E402
from test_v1120_s3 import R  # noqa: E402
from test_v1138_memory import DENTIST, MemBase  # noqa: E402
from jarvis_engine import (agent_work, agents, chat, chat_web, config, grants, lanes, permissions,  # noqa: E402
                           subscription_lanes, trace, wrapper)
from jarvis_engine import task_record as tr  # noqa: E402

NEVER = {"groq", "cerebras", "openrouter", "codex", "rt-gemini"}
SECRET = "AKIAABCDEFGHIJKLMNOP"
A = permissions.Approval


def accept(case, text):
    from jarvis_engine import memory_facts as mf
    card = mf.propose(case.conn, case.log, text, "chat", "cj_gui")
    mf.approve(case.conn, case.log, card["id"], card["digest"], A("memory_write", "cj_gui", str(card["id"]), card["digest"]))
    return card["id"]


# ---------------------------------------------------------------- the wrapper's route
class Route(c143.PrivateBase):
    def setUp(self):
        super().setUp()
        self.brain.model = lambda lane, prompt, system="": R("A short answer.")

    def ask(self, lane="agents_public", private_route=None, prompt="Where is my dentist on Cedar Street?", mail=False,
            origin="agent", memory=True):
        eng = self.core.models_engine
        return wrapper.call(lane, prompt, agent=eng.cfg.root_agent, purpose=agents.PURPOSE, engine=eng, origin=origin,
                            mail_tainted=mail, role=agents.AGENT_ROLE, private_route=private_route, private_memory=memory)

    def reasons(self):
        return {(r[0], r[1]) for r in self.conn.execute(
            "SELECT provider, route_reason FROM call_log WHERE attempt_no = 0 AND route_reason IS NOT NULL")}

    def test_the_rule_is_the_mail_rule(self):
        cfg = self.core.models_engine.cfg
        ok = {pid for pid, p in cfg.providers.items() if lanes.memory_ok(p)}
        self.assertEqual(ok, {pid for pid, p in cfg.providers.items() if lanes.mail_ok(p)})
        self.assertEqual(ok, {"claude", "ollama"})
        self.assertFalse(lanes.memory_ok(None))
        self.assertFalse(lanes.memory_ok(SimpleNamespace(kind="claude", runtime=True)))
        self.assertIn("memory_not_allowed", trace.ROUTE_REASONS)

    def test_a_memory_call_reaches_only_claude_or_local(self):
        res = self.ask()
        self.assertTrue(res.ok, res)
        self.assertIn(res.provider, {"claude", "ollama"})
        self.assert_only({"claude", "ollama"})

    def test_when_claude_fails_local_answers_and_nothing_else_is_ever_tried(self):
        self.brain.fail = {"claude"}
        res = self.ask()
        self.assertEqual((res.ok, res.provider), (True, "ollama"))
        self.assert_only({"claude", "ollama"})
        self.brain.fail = {"claude", "ollama"}
        self.brain.seen.clear()
        res = self.ask()
        self.assertFalse(res.ok)
        self.assertFalse(set(self.brain.providers()) & NEVER, self.brain.providers())

    def test_skipped_providers_record_the_fixed_reason_and_no_prompt(self):
        self.ask()
        skipped = {p for p, why in self.reasons() if why == "memory_not_allowed"}
        self.assertTrue({"groq", "codex"} <= skipped, self.reasons())
        self.assertFalse(skipped & {"claude", "ollama"})

    def test_a_runtime_provider_from_cjs_role_chain_is_skipped(self):
        self.ask(lane="agents")
        self.assertNotIn("rt-gemini", self.brain.providers())

    def test_the_private_research_route_is_intersected_with_the_memory_rule(self):
        route = lanes.private_research_chain(self.core.models_engine.cfg)
        self.assertEqual(route, ("claude", "groq", "ollama"))
        self.brain.fail = {"claude"}
        res = self.ask(private_route=route)
        self.assertEqual(self.brain.providers(), ["claude", "ollama"], "Groq keeps research only, never memory")
        self.assertTrue(res.ok)

    def test_without_the_flag_nothing_changes(self):
        self.brain.fail = {"claude", "ollama", "rt-gemini"}
        self.ask(memory=False)
        self.assertIn("groq", self.brain.providers())

    def test_mail_and_memory_together_still_only_claude_or_local(self):
        self.brain.fail = {"claude", "ollama"}
        self.ask(mail=True)
        self.assertFalse(set(self.brain.providers()) & NEVER)

    def test_the_subscription_lanes_admit_memory_to_claude_only_and_never_with_a_secret(self):
        c = self.conn
        why = lambda pid, prompt="Where is my dentist?", origin="cj_typed": subscription_lanes.admit_detail(  # noqa: E731
            c, pid, prompt, "", origin, False, memory=True)
        self.assertEqual(why("claude"), (None, None))
        self.assertEqual(why("codex"), ("refused_privacy", "memory_not_allowed"))
        self.assertEqual(why("claude", "the key is " + SECRET)[0], "refused_privacy")
        self.assertEqual(why("claude", origin="not-an-origin")[0], "refused_origin")
        self.assertEqual(subscription_lanes.admit_detail(c, "claude", "x y", "", "agent", None, memory=True)[0],
                         "refused_mail_taint", "unknown taint is still refused")


# ---------------------------------------------------------------- chat
class ChatBase(MemBase):
    def setUp(self):
        super().setUp()
        from types import SimpleNamespace as NS
        self.core = NS(conn=self.conn, home=self.home, allowed_base=self.base, resolver=self.vols,
                       tree=NS(nodes=lambda: ["jarvis"]), cfg=config.load(), models_engine=object(), gmail=None,
                       calendar=None, wall=lambda: 1.0)
        self.calls = []
        self.replies = []

    def model(self, lane, prompt, **kw):
        self.calls.append(dict(kw, lane=lane, prompt=prompt))
        if self.replies:
            return self.replies.pop(0)
        return R("You see Dr Smith.", provider="claude", model="m")

    def ask(self, text="Where is my dentist on Cedar Street?"):
        mid = chat.send(self.conn, self.log, text, "cj_gui", origin=None)
        with mock.patch("jarvis_engine.wrapper.call", self.model):
            chat.answer(self.core, self.conn, {"id": mid})
        return mid

    def last(self):
        return self.conn.execute("SELECT text, state FROM chat_message ORDER BY id DESC LIMIT 1").fetchone()


class ChatRetrieval(ChatBase):
    def test_a_current_fact_goes_into_the_system_prompt_and_the_call_is_private(self):
        fid = accept(self, "My dentist is Dr Smith on Cedar Street")
        mid = self.ask()
        kw = self.calls[0]
        self.assertIs(kw.get("private_memory"), True)
        self.assertIn("Dr Smith", kw["system"])
        self.assertIn("private", kw["system"].lower())
        self.assertEqual(self.mf.used_for(self.conn, "chat", str(mid)), [fid])
        self.assertEqual(self.last()[1], "done")

    def test_pending_rejected_and_closed_facts_are_never_in_the_prompt(self):
        self.propose("My dentist is Dr Pending on Cedar Street")
        r = self.propose("My dentist is Dr Rejected on Cedar Street")
        self.mf.reject(self.conn, self.log, r["id"], r["digest"], A("memory_write", "cj_gui", str(r["id"]), r["digest"]))
        old = accept(self, "My dentist is Dr Closed on Cedar Street")
        cur = self.mf.card(self.conn, old)
        self.mf.close(self.conn, self.log, old, cur["digest"], A("memory_write", "cj_gui", str(old), cur["digest"]))
        self.ask()
        kw = self.calls[0]
        for name in ("Pending", "Rejected", "Closed"):
            self.assertNotIn(name, kw["system"])
        self.assertFalse(kw.get("private_memory"))
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM memory_fact_use").fetchone()[0], 0)

    def test_an_unrelated_question_gets_no_memory_and_an_unchanged_route(self):
        accept(self, "My dentist is Dr Smith on Cedar Street")
        self.ask("What is the engine status?")
        self.assertFalse(self.calls[0].get("private_memory"))
        self.assertNotIn("Dr Smith", self.calls[0]["system"])

    def test_no_private_ai_retries_without_the_facts_and_says_so(self):
        accept(self, "My dentist is Dr Smith on Cedar Street")
        self.replies = [R("", ok=False, reason="refused_class", provider=None, model=None),
                        R("I do not know.", provider="groq", model="m")]
        self.ask()
        self.assertEqual(len(self.calls), 2)
        self.assertIs(self.calls[0].get("private_memory"), True)
        self.assertFalse(self.calls[1].get("private_memory"))
        self.assertNotIn("Dr Smith", self.calls[1]["system"])
        text, state = self.last()
        self.assertIn("Memory not used: no private AI available", text)
        self.assertEqual(state, "done")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM memory_fact_use").fetchone()[0], 0,
                         "a retry without facts records no use")

    def test_once_memory_is_in_the_conversation_later_calls_stay_private(self):
        accept(self, "My dentist is Dr Smith on Cedar Street")
        self.ask()
        self.assertTrue(chat_web.memory_marked(self.conn))
        self.assertEqual(chat_web.taint(self.conn), {"mail": False, "web": False}, "the taint shape is unchanged")
        self.ask("What is the engine status?")
        self.assertIs(self.calls[-1].get("private_memory"), True, "the earlier answer may repeat a fact")

    def test_clearing_the_chat_clears_the_mark(self):
        accept(self, "My dentist is Dr Smith on Cedar Street")
        self.ask()
        self.assertIn(chat_web.TAINT_KEY, chat_web.clear_keys())
        self.conn.execute("DELETE FROM engine_state WHERE key = ?", (chat_web.TAINT_KEY,))
        self.assertFalse(chat_web.memory_marked(self.conn))


class SearchGuard(ChatBase):
    def test_a_chat_query_that_repeats_a_fact_is_blocked_from_the_search_desk(self):
        from jarvis_engine import research_desk
        accept(self, "My dentist is Dr Smith on Cedar Street")
        with self.assertRaises(research_desk.ResearchUnavailable) as ex:
            research_desk.guard(self.conn, "dr smith dentist cedar street opening hours", origin="ai_chat")
        self.assertEqual(ex.exception.code, "memory_in_query")
        research_desk.guard(self.conn, "how do dentists clean teeth", origin="ai_chat")

    def test_cj_typed_searches_are_exempt(self):
        from jarvis_engine import research_desk
        accept(self, "My dentist is Dr Smith on Cedar Street")
        research_desk.guard(self.conn, "dr smith dentist cedar street opening hours", origin="cj_typed")


# ---------------------------------------------------------------- agents
class AgentTools(MemBase):
    def setUp(self):
        super().setUp()
        grants.give(self.conn, self.log, "spamfilter", "memory_query", {"kinds": ["project"]}, "cj_gui")

    def test_memory_query_returns_current_facts_and_marks_the_run_private(self):
        fid = accept(self, "My dentist is Dr Smith on Cedar Street")
        accept(self, "I prefer green tea in the morning")
        pending = self.propose("My cat Miso eats at six")
        out = grants.use(self.ctx, "spamfilter", "memory_query", {"text": "dentist"})
        self.assertTrue(out["ok"], out)
        self.assertEqual([f["id"] for f in out["result"]["facts"]], [fid])
        self.assertNotIn(pending["id"], [f["id"] for f in out["result"]["facts"]])
        self.assertIn("items", out["result"], "the older personal memory answer is kept")
        self.assertIn("sensitive", self.ctx.tagged)
        self.assertTrue(self.ctx.memory_facts)
        self.assertEqual(self.mf.used_for(self.conn, "agent_tool", str(self.ctx.task_id)), [fid]) if self.ctx.task_id else None

    def test_after_a_memory_read_web_search_and_a_non_private_mcp_server_are_refused(self):
        from jarvis_engine import mcp_registry
        accept(self, "My dentist is Dr Smith on Cedar Street")
        grants.give(self.conn, self.log, "spamfilter", "web_search", {}, "cj_gui")
        self.ctx.job_class = "public"
        grants.use(self.ctx, "spamfilter", "memory_query", {"text": "dentist"})
        out = grants.use(self.ctx, "spamfilter", "web_search", {"query": "dentist hours"})
        self.assertEqual((out["ok"], out["why"]), (False, "private_query_refused"))
        self.assertTrue(mcp_registry._private_run(self.ctx, "files"), "only a private-OK server may take it")

    def test_a_memory_run_calls_the_model_privately_even_through_a_call_bound_earlier(self):
        accept(self, "My dentist is Dr Smith on Cedar Street")
        seen = []
        inner = lambda lane, prompt, **kw: seen.append(kw)  # noqa: E731
        call = self.mf.private_call(self.ctx, inner)  # what agents.run binds once at the start
        grants.use(self.ctx, "spamfilter", "memory_query", {"text": "dentist"})
        call("agents", "p")
        self.assertIs(seen[0]["private_memory"], True)

    def test_a_child_run_that_reads_memory_makes_the_parent_private_too(self):
        accept(self, "My dentist is Dr Smith on Cedar Street")
        parent = SimpleNamespace(tagged=[], memory_facts=False, parent_ctx=None)
        self.ctx.parent_ctx = parent
        grants.use(self.ctx, "spamfilter", "memory_query", {"text": "dentist"})
        self.assertTrue(parent.memory_facts)
        self.assertIn("sensitive", parent.tagged)


class PlannerBase(s3.F1Base):
    def setUp(self):
        super().setUp()
        from jarvis_engine import memory_facts
        self.mf = memory_facts
        grants.give(self.conn, self.log, "mail-reader", "memory_query", {"kinds": ["project"]}, "cj_gui")
        self.calls = []

    def model(self, lane, prompt, **kw):
        self.calls.append(dict(kw, lane=lane, prompt=prompt))
        return R("I cannot plan that.")

    def go(self, text):
        tid = self.queue(text)
        task = self.run_task(tid, self.model)
        return tid, task


class Planner(PlannerBase):
    def test_a_granted_agent_gets_the_relevant_current_fact_and_the_run_goes_private(self):
        fid = accept(self, "My dentist is Dr Smith on Cedar Street")
        accept(self, "I prefer green tea in the morning")
        tid, _ = self.go("Remind me where my dentist is on Cedar Street")
        first = self.calls[0]
        self.assertIs(first.get("private_memory"), True)
        self.assertIn("Dr Smith", first["system"])
        self.assertNotIn("green tea", first["system"])
        self.assertEqual(self.mf.used_for(self.conn, "planner", str(tid)), [fid])
        self.assertTrue(self.mf.used_in_task(self.conn, tid))

    def test_no_grant_no_retrieval(self):
        accept(self, "My dentist is Dr Smith on Cedar Street")
        self.conn.execute("UPDATE agent_grant SET revoked_by = 'cj_gui', revoked_ts = '2026-12-07' WHERE tool = 'memory_query'")
        tid, _ = self.go("Remind me where my dentist is on Cedar Street")
        self.assertNotIn("Dr Smith", self.calls[0]["system"])
        self.assertFalse(self.calls[0].get("private_memory"))
        self.assertFalse(self.mf.used_in_task(self.conn, tid))

    def test_an_unrelated_task_changes_nothing(self):
        accept(self, "My dentist is Dr Smith on Cedar Street")
        tid, _ = self.go("List my newest inbox mail")
        self.assertFalse(self.calls[0].get("private_memory"))
        self.assertFalse(self.mf.used_in_task(self.conn, tid))

    def test_a_resumed_run_that_used_memory_stays_private_even_with_no_new_hit(self):
        fid = accept(self, "My dentist is Dr Smith on Cedar Street")
        tid = self.queue("List my newest inbox mail")
        self.mf.record_use(self.conn, [fid], "planner", str(tid))  # an earlier attempt of this task used memory
        self.run_task(tid, self.model)
        self.assertIs(self.calls[0].get("private_memory"), True, "fail closed: the earlier use is remembered")

    def test_the_task_record_lists_the_fact_ids_it_used_and_no_text(self):
        fid = accept(self, "My dentist is Dr Smith on Cedar Street")
        tid = self.queue("List my newest inbox mail")
        tr.create(self.conn, tid, "mail-reader", "x", [])
        self.mf.record_use(self.conn, [fid], "planner", str(tid))
        rec = tr.record(self.conn, tid)
        self.assertEqual(rec["memory_used"], [fid])
        self.assertNotIn("Dr Smith", str(rec))
        tid2 = self.queue("Another task")
        tr.create(self.conn, tid2, "mail-reader", "x", [])
        self.assertEqual(tr.record(self.conn, tid2)["memory_used"], [])


class Gates(unittest.TestCase):
    def test_the_stored_status_word_is_not_the_one_the_inventory_gate_reserves(self):
        src = (Path(__file__).resolve().parents[1] / "20_SRC" / "jarvis_engine" / "memory_facts.py").read_text(encoding="utf-8")
        self.assertNotIn('"approved"', src)
        self.assertNotIn("'approved'", src)

    def test_the_module_has_no_network_or_process_words(self):
        src = (Path(__file__).resolve().parents[1] / "20_SRC" / "jarvis_engine" / "memory_facts.py").read_text(encoding="utf-8")
        for word in ("urllib", "http.client", "socket", "subprocess", "smtplib"):
            self.assertNotIn(word, src)

    def test_the_local_embedder_refuses_while_the_local_switch_is_off(self):
        # no test module imports production (test_engine_injection): read its source instead
        src = (Path(__file__).resolve().parents[1] / "20_SRC" / "jarvis_engine" / "production.py").read_text(encoding="utf-8")
        body = src[src.index("def local_embedder"):src.index("def local_model_lister")]
        self.assertIn("if not local.on(conn):", body)
        self.assertLess(body.index("local.on(conn)"), body.index("LocalApi().embed"), "the switch is read before any call")
        self.assertIn('raise openai_compat.ProviderError("network_error")', body)

    def test_local_api_embed_and_capabilities_talk_to_the_loopback_api_only(self):
        from jarvis_engine import ollama
        api = ollama.LocalApi()
        with mock.patch.object(api, "_call", return_value={"embeddings": [[1, 2], [3, 4]]}) as c:
            self.assertEqual(api.embed("m", ["a", "b"]), [[1.0, 2.0], [3.0, 4.0]])
            self.assertEqual(c.call_args[0][:2], ("POST", "/api/embed"))
        with mock.patch.object(api, "_call", return_value={"embeddings": [[1]]}):
            with self.assertRaises(Exception):
                api.embed("m", ["a", "b"])  # a wrong count is a bad answer, never a guess
        with mock.patch.object(api, "_call", return_value={"capabilities": ["completion", "embedding"]}) as c:
            self.assertEqual(api.capabilities("m"), ["completion", "embedding"])
            self.assertEqual(c.call_args[0][:2], ("POST", "/api/show"))


if __name__ == "__main__":
    unittest.main()
