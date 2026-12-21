"""v1.1.20 build session 1 acceptance (slices 1-3). Every network and model call is a fake.

Slice 1, a working agent runtime: native tool calls (Anthropic tool_use, Ollama tool_calls) run
over several steps with each result fed back; a prose line before a TOOL line is tolerated; an
unreadable TOOL line gets exactly one reprompt, then a logged refusal; an ungranted tool is
refused and logged; the per-agent step cap (default 20, 1-50); chat's agent setup proposes the
grants a purpose needs and the confirmed agent holds exactly those; a run that needed tools but
used none logs agent_no_tool_use, never a plain agent_done.

Slice 2, web tools (guardrail rows 3, 4, 13-19, 21, 22, 14b): the loosened limits; a
follow_search_results grant fetches only this run's exact result URLs (and same-host redirects);
CJ's loopback SearXNG is used for search only and refused for fetch; the chat conversation taint.

Slice 3, research-helper: its report cites exactly the pages it fetched; a search hit is never a
citation; a link it never fetched is flagged.
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import forbid_network_and_spawn, temp_home  # noqa: E402
from test_sphere_grants import Case  # noqa: E402
from jarvis_engine import (actionlog, agent_templates, agents, anthropic_api, chat, chat_web, config, db,  # noqa: E402
                           grants, ollama, public_fetch, research_desk as rd, searxng_local)
from jarvis_engine.openai_compat import AttemptRequest  # noqa: E402

SEARCH_URL = "https://search.example.org/search"


class R:
    """A scripted model reply (a CallResult stand-in) with an optional native tool call."""

    def __init__(self, text="", tool_call=None, ok=True, reason="ok"):
        self.ok, self.text, self.reason, self.provider, self.model = ok, text, reason, "fake", "fake-model"
        self.tool_call = tool_call


class Script:
    def __init__(self, replies):
        self.replies, self.prompts = list(replies), []

    def __call__(self, lane, prompt, **kw):
        self.prompts.append((prompt, kw))
        nxt = self.replies.pop(0) if self.replies else R("done")
        return nxt if isinstance(nxt, R) else R(nxt)


def search_reply(*urls):
    body = {"results": [{"title": "Result %d" % i, "url": u, "content": "snippet %d" % i} for i, u in enumerate(urls)]}
    return 200, {"content-type": "application/json"}, json.dumps(body).encode(), False


def page(text="<p>Page text</p>", ctype="text/html"):
    return 200, {"content-type": ctype}, text.encode(), False


class Web:
    """A fake public transport: SearXNG answers for the search host, pages by exact URL."""

    def __init__(self, pages=None, results=()):
        self.pages, self.results, self.calls = dict(pages or {}), list(results), []

    def __call__(self, url, host):
        self.calls.append(url)
        if url.startswith(SEARCH_URL):
            return search_reply(*self.results)
        if url in self.pages:
            return self.pages[url]
        return 404, {"content-type": "text/html"}, b"", False


# ================================================================ slice 1: the runtime
class NativeToolUse(Case):
    def test_native_tool_calls_run_over_several_steps_with_results_fed_back(self):
        grants.give(self.conn, self.log, "helper", "write_output", {}, "cj_gui")
        grants.give(self.conn, self.log, "helper", "create_task", {}, "cj_gui")
        script = Script([R("", ("write_output", {"name": "a.md", "text": "first"})),
                         R("", ("create_task", {"title": "Call back"})),
                         R("All done.")])
        r = self.run_agent(script)
        self.assertTrue(r["ok"], r)
        self.assertEqual((r["steps"], r["reason"]), (2, "ok"))
        self.assertTrue(Path(self.ah.folder("helper", "output"), "file-a.md").exists())
        self.assertIn("You asked: TOOL", script.prompts[1][0])
        self.assertIn('"ok": true', script.prompts[1][0])
        self.assertIn("create_task", script.prompts[2][0])
        offered = {t["name"] for t in script.prompts[0][1]["tools"]}
        self.assertEqual(offered, {"write_output", "create_task"})  # use_ai is a permission, never a tool
        for t in script.prompts[0][1]["tools"]:
            self.assertEqual(t["input_schema"]["type"], "object")
        self.assertEqual(script.prompts[0][1]["role"], agents.AGENT_ROLE)
        self.assertEqual(self.rows("agent_done")[-1].split(",")[-1], "steps=2")

    def test_a_prose_line_before_the_tool_line_is_tolerated(self):
        grants.give(self.conn, self.log, "helper", "write_output", {}, "cj_gui")
        script = Script(['I will save it now.\nTOOL {"tool": "write_output", "args": {"name": "b.md", "text": "x"}}',
                         "Saved."])
        r = self.run_agent(script)
        self.assertEqual((r["ok"], r["steps"]), (True, 1))
        self.assertTrue(Path(self.ah.folder("helper", "output"), "file-b.md").exists())

    def test_malformed_tool_line_gets_one_reprompt_then_a_logged_refusal(self):
        grants.give(self.conn, self.log, "helper", "write_output", {}, "cj_gui")
        script = Script(["TOOL {not json", "TOOL {still not json"])
        r = self.run_agent(script)
        self.assertEqual((r["ok"], r["reason"], r["steps"]), (False, "refused_malformed_tool_call", 0))
        self.assertEqual(len(script.prompts), 2)
        self.assertIn("could not be read", script.prompts[1][0])
        self.assertTrue(any("why=malformed_tool_call" in d for d in self.rows("agent_refused")))

    def test_one_reprompt_then_a_valid_call_proceeds(self):
        grants.give(self.conn, self.log, "helper", "write_output", {}, "cj_gui")
        script = Script(["TOOL {oops", 'TOOL {"tool": "write_output", "args": {"name": "c.md", "text": "y"}}', "Done."])
        r = self.run_agent(script)
        self.assertEqual((r["ok"], r["steps"]), (True, 1))

    def test_two_tool_lines_in_one_reply_are_not_guessed(self):
        self.assertEqual(agents.parse_tool_lenient('TOOL {"tool":"a","args":{}}\nTOOL {"tool":"b","args":{}}'), ("?", {}))
        self.assertIsNone(agents.parse_tool_lenient("A plain final answer."))
        self.assertEqual(agents.parse_tool_lenient('```\nTOOL {"tool":"a","args":{"k":1}}\n```'), ("a", {"k": 1}))

    def test_an_ungranted_tool_is_refused_and_logged(self):
        grants.give(self.conn, self.log, "helper", "write_output", {}, "cj_gui")
        script = Script([R("", ("create_task", {"title": "Sneaky"})), "Could not."])
        r = self.run_agent(script)
        self.assertEqual((r["ok"], r["steps"]), (True, 1))
        why = self.conn.execute("SELECT why FROM agent_tool_use WHERE tool='create_task'").fetchone()[0]
        self.assertEqual(why, "no_grant")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM personal_task WHERE title='Sneaky'").fetchone()[0], 0)
        self.assertIn("no_grant", script.prompts[1][0])

    def test_step_cap_is_per_agent_default_20_and_settable_to_50(self):
        self.assertEqual(agents.get(self.conn, self.ah, "helper")["caps"]["steps"], 20)
        for bad in (0, 51, True, "5"):
            with self.subTest(bad=bad), self.assertRaises(agents.AgentRefused):
                agents.edit(self.conn, self.log, self.ah, "helper", {"caps": {"steps": bad}}, "cj_gui")
        agents.edit(self.conn, self.log, self.ah, "helper", {"caps": {"steps": 50}}, "cj_gui")
        agents.edit(self.conn, self.log, self.ah, "helper", {"caps": {"steps": 2}}, "cj_gui")
        grants.give(self.conn, self.log, "helper", "write_output", {}, "cj_gui")
        step = R("", ("write_output", {"name": "s.md", "text": "x"}))
        r = self.run_agent(Script([step, R("", ("write_output", {"name": "t.md", "text": "x"})),
                                   R("", ("write_output", {"name": "u.md", "text": "x"}))]))
        self.assertEqual((r["ok"], r["reason"], r["steps"]), (False, "too_many_steps", 3))

    def test_a_run_that_needed_tools_but_used_none_is_never_a_plain_agent_done(self):
        grants.give(self.conn, self.log, "helper", "write_output", {}, "cj_gui")
        r = self.run_agent(Script(["I wrote the file for you."]))
        self.assertEqual((r["ok"], r["reason"], r["steps"]), (True, "no_tool_use", 0))
        self.assertEqual(len(self.rows("agent_no_tool_use")), 1)
        self.assertEqual(self.rows("agent_done"), [])
        text = Path(self.ah.folder("helper", "output"), r["result"]).read_text(encoding="utf-8")
        self.assertIn("No tool was used in this run", text)

    def test_a_purpose_that_needs_tools_is_flagged_even_without_grants(self):
        agents.create(self.conn, self.log, self.ah, {"name": "spammy", "purpose": "Move spam out of my inbox"}, "cj_gui")
        grants.give(self.conn, self.log, "spammy", "use_ai", {}, "cj_gui")
        r = agents.run(self.conn, self.log, self.ah, "spammy", "Clean up", self.engine(), "core",
                       call=Script(["Done, I moved 12 messages."]), tools=self.ctx)
        self.assertEqual(r["reason"], "no_tool_use")
        self.assertEqual(len(self.rows("agent_no_tool_use")), 1)

    def test_a_plain_writing_agent_with_no_tools_still_logs_agent_done(self):
        r = self.run_agent(Script(["Here is the draft."]))
        self.assertEqual((r["ok"], r["reason"]), (True, "ok"))
        self.assertEqual(len(self.rows("agent_done")), 1)


class Adapters(unittest.TestCase):
    def setUp(self):
        self._iso = forbid_network_and_spawn()
        self._iso.__enter__()
        self.addCleanup(self._iso.__exit__, None, None, None)

    TOOLS = ({"name": "web_search", "description": "search", "input_schema": {"type": "object", "properties": {}}},)

    def test_anthropic_sends_tools_and_reads_a_tool_use_block(self):
        sent = []

        def transport(url, headers, body, timeout):
            sent.append(json.loads(body))
            return 200, json.dumps({"content": [{"type": "text", "text": "Let me search."},
                                                {"type": "tool_use", "id": "t1", "name": "web_search",
                                                 "input": {"query": "rates"}}],
                                    "stop_reason": "tool_use", "usage": {"input_tokens": 3, "output_tokens": 4}}).encode()

        class Cfg:
            id, kind, model, base_url = "anth", "claude", "claude-x", "https://api.anthropic.com"
            price_in_per_mtok = price_out_per_mtok = 0
        p = anthropic_api.AnthropicProvider(Cfg(), transport=transport)
        reply = p.attempt(AttemptRequest("q", tools=self.TOOLS), "key")
        self.assertEqual(reply.tool_call, ("web_search", {"query": "rates"}))
        self.assertEqual(sent[0]["tools"][0]["name"], "web_search")
        self.assertEqual(sent[0]["tools"][0]["input_schema"], {"type": "object", "properties": {}})
        plain = p.attempt(AttemptRequest("q"), "key")  # no tools offered: none sent, none read
        self.assertIsNone(plain.tool_call)
        self.assertNotIn("tools", sent[1])

    def test_ollama_sends_tools_and_reads_tool_calls(self):
        sent = []

        def transport(url, headers, body, timeout, stream=False):
            sent.append(json.loads(body))
            return 200, json.dumps({"message": {"role": "assistant", "content": "",
                                                "tool_calls": [{"function": {"name": "web_fetch",
                                                                             "arguments": {"url": "https://a.org/"}}}]},
                                    "done": True}).encode()
        p = ollama.OllamaProvider(config.load().providers["ollama"], transport=transport)
        reply = p.attempt(AttemptRequest("q", tools=self.TOOLS, timeout_s=5), None)
        self.assertEqual(reply.tool_call, ("web_fetch", {"url": "https://a.org/"}))
        self.assertEqual(sent[0]["tools"][0], {"type": "function", "function": {
            "name": "web_search", "description": "search", "parameters": {"type": "object", "properties": {}}}})

    def test_ollama_model_without_tool_support_falls_back_to_text_on_the_same_model(self):
        sent = []

        def transport(url, headers, body, timeout, stream=False):
            sent.append(json.loads(body))
            if "tools" in sent[-1]:
                return 400, b'{"error": "model does not support tools"}'
            return 200, json.dumps({"message": {"role": "assistant", "content": 'TOOL {"tool": "web_search", "args": {}}'},
                                    "done": True}).encode()
        p = ollama.OllamaProvider(config.load().providers["ollama"], transport=transport)
        reply = p.attempt(AttemptRequest("q", tools=self.TOOLS, timeout_s=5), None)
        self.assertIsNone(reply.tool_call)
        self.assertEqual(agents.parse_tool_lenient(reply.text), ("web_search", {}))
        self.assertEqual(len(sent), 2)
        self.assertEqual(sent[0]["model"], sent[1]["model"])

    def test_d94_shipped_caps_for_the_agents_lanes_only(self):
        # D101 (2026-11-14) revises D94: qwen3:8b only, so the agents lanes ship with a cloud cap of 0 again
        # (a policy change toward stricter, not a weakened test)
        cfg = config.load()
        self.assertEqual(cfg.lanes["agents"].cap_per_day, 0)
        self.assertEqual(cfg.lanes["agents_public"].cap_per_day, 0)
        self.assertEqual(cfg.agents[cfg.root_agent].cap_per_day, 0)
        self.assertEqual(cfg.lanes["chat"].cap_per_day, 0)
        self.assertTrue(all(ln.cap_per_day == 0 for k, ln in cfg.lanes.items() if k not in ("agents", "agents_public")))
        self.assertIn(agents.AGENT_ROLE, __import__("jarvis_engine.brain_providers", fromlist=["ROLES"]).ROLES)


class WizardGrants(Case):
    def draft_row(self):
        row = self.conn.execute("SELECT id, draft FROM chat_message WHERE draft IS NOT NULL ORDER BY id DESC LIMIT 1").fetchone()
        return row[0], json.loads(row[1])

    def walk(self, answers):
        chat.send(self.conn, self.log, "create an agent", "cj_gui", origin=None)
        for a in answers:
            chat.send(self.conn, self.log, a, "cj_gui", origin=None)

    def test_research_purpose_proposes_web_tools_and_public_and_cj_confirms_them(self):
        self.walk(["scout", "Research public sources on the web and cite them", "Search, read, report.", "skip",
                   "auto", "default"])
        mid, draft = self.draft_row()
        self.assertEqual(draft["spec"]["data_class"], "public")
        self.assertEqual([g["tool"] for g in draft["grants"]], ["web_search", "web_fetch", "write_output"])
        self.assertEqual(self.conn.execute("SELECT text FROM chat_message WHERE id=?", (mid,)).fetchone()[0].count(
            "public web search"), 1)
        self.assertEqual(grants.live(self.conn, "scout") if "scout" in agents.names(self.conn) else [], [])
        chat.confirm(self.conn, self.log, self.ah, mid, "cj_gui")
        held = {g["tool"]: g["scope"] for g in grants.live(self.conn, "scout")}
        self.assertEqual(held, {"use_ai": {}, "web_search": {}, "web_fetch": {"domains": [], "follow_search_results": True},
                                "write_output": {}})

    def test_mail_purpose_proposes_gmail_read_and_propose_only(self):
        self.walk(["sorter", "Sort my email inbox and find spam", "Classify.", "skip", "local", "default"])
        _, draft = self.draft_row()
        self.assertEqual(draft["spec"]["data_class"], "sensitive")
        self.assertEqual(draft["grants"], [{"tool": "gmail", "scope": {"ops": sorted(agents.MAIL_READ_OPS)}}])

    def test_private_research_agent_gets_no_web_tools(self):
        self.walk(["quiet", "Research my notes", "Summarise.", "skip", "local", "sensitive"])
        _, draft = self.draft_row()
        self.assertEqual([g["tool"] for g in draft["grants"]], ["write_output"])  # its own folder, no web tools

    def test_model_drafted_agent_gets_proposed_tools_never_model_supplied_ones(self):
        body, draft, state = chat.parse_draft(
            'Here.\nDRAFT_AGENT {"name": "finder", "purpose": "Search the web for grants", "instructions": "x"}',
            self.conn, self.ah)
        self.assertEqual(state, "waiting")
        self.assertEqual(draft["spec"]["data_class"], "public")
        self.assertEqual([g["tool"] for g in draft["grants"]], ["web_search", "web_fetch", "write_output"])
        _, refused, st = chat.parse_draft('DRAFT_AGENT {"name": "x2", "purpose": "p", "grants": [{"tool": "gmail"}]}',
                                          self.conn, self.ah)
        self.assertEqual((refused, st), (None, "refused"))


# ================================================================ slice 2: web tools
class _WebBase(unittest.TestCase):
    def setUp(self):
        self._iso = forbid_network_and_spawn()
        self._iso.__enter__()
        self.addCleanup(self._iso.__exit__, None, None, None)
        h = temp_home()
        base, home, vols = h.__enter__()
        self.addCleanup(h.__exit__, None, None, None)
        self.conn = db.Store(home, base, vols).open()
        self.addCleanup(self.conn.close)
        rd.configure(self.conn, SEARCH_URL)


class Limits(_WebBase):
    def test_loosened_limits_rows_15_16_17_18_19_21(self):
        self.assertEqual((rd.MAX_QUERY, rd.MAX_RESULTS, rd.MAX_RESULTS_AGENT, rd.MAX_FETCH_TEXT, rd.MAX_REDIRECTS),
                         (400, 8, 20, 40000, 5))
        self.assertEqual(public_fetch.MAX_BYTES, 2 * 1024 * 1024)
        self.assertEqual(agents.LIMITS["tool_result"], 16000)
        self.assertEqual((grants.DEFAULT_CAPS["web_search"], grants.DEFAULT_CAPS["web_fetch"], grants.DEFAULT_CAPS["gmail"]),
                         ((30, 200), (60, 400), (120, 1000)))
        many = [SEARCH_URL.replace("search.", "s%d." % i) for i in range(25)]
        ok = rd.web_search(self.conn, "q" * 400, origin="agent", count=20, max_count=rd.MAX_RESULTS_AGENT, transport=Web(results=many))
        self.assertEqual(len(ok["results"]), 20)
        for bad in ({"question": "q" * 401}, {"question": "q", "count": 21, "max_count": 20}, {"question": "q", "count": 9}):
            with self.subTest(bad=bad), self.assertRaises(rd.ResearchUnavailable):
                rd.web_search(self.conn, bad.pop("question"), origin="agent", transport=Web(results=many), **bad)
        long_text = "word " * 20000
        got = rd.web_fetch("https://a.example.org/x", transport=Web({"https://a.example.org/x": page(long_text, "text/plain")}))
        self.assertGreater(len(got["text"]), 12000)
        self.assertLessEqual(len(got["text"]), 40000)
        for ctype in ("application/json", "text/markdown", "application/rss+xml"):
            with self.subTest(ctype=ctype):
                self.assertEqual(rd.web_fetch("https://a.example.org/y", transport=Web(
                    {"https://a.example.org/y": page('{"k": 1}', ctype)}))["content_type"], ctype)
        with self.assertRaises(rd.ResearchUnavailable):
            rd.web_fetch("https://a.example.org/z", transport=Web({"https://a.example.org/z": page("x", "application/pdf")}))

    def test_five_redirect_hops_allowed_the_sixth_refused_and_each_hop_revalidated(self):
        def chain(n, last="https://a.example.org/end"):
            pages = {}
            for i in range(n):
                nxt = "https://a.example.org/%d" % (i + 1) if i + 1 < n else last
                pages["https://a.example.org/%d" % i] = (302, {"location": nxt}, b"", False)
            pages[last] = page("done")
            return pages
        self.assertEqual(rd.web_fetch("https://a.example.org/0", transport=Web(chain(5)))["url"], "https://a.example.org/end")
        with self.assertRaises(rd.ResearchUnavailable) as cm:
            rd.web_fetch("https://a.example.org/0", transport=Web(chain(6)))
        self.assertEqual(cm.exception.code, "too_many_redirects")
        with self.assertRaises(rd.ResearchUnavailable) as cm:  # a hop into this PC is refused before any request
            rd.web_fetch("https://a.example.org/0", transport=Web(chain(2, last="https://127.0.0.1/admin")))
        self.assertEqual(cm.exception.code, "unsafe_url")


class LoopbackSearch(_WebBase):
    def test_cj_can_set_a_loopback_searxng_for_search_only(self):
        rd.configure(self.conn, "http://127.0.0.1:8888/search")
        self.assertEqual(rd.settings(self.conn)["state"], "ready")
        local_calls, public = [], Web()

        def local(url):
            local_calls.append(url)
            return search_reply("https://news.example.org/a")
        found = rd.web_search(self.conn, "rates", origin="cj_typed", transport=public, local_transport=local)
        self.assertEqual([r["url"] for r in found["results"]], ["https://news.example.org/a"])
        self.assertEqual(public.calls, [])
        self.assertTrue(local_calls[0].startswith("http://127.0.0.1:8888/search?"))
        for url in ("http://127.0.0.1:8888/search", "https://127.0.0.1/search", "http://127.0.0.1:8888/x"):
            with self.subTest(url=url), self.assertRaises(rd.ResearchUnavailable):
                rd.web_fetch(url, transport=public)  # page reads never reach this PC
        self.assertEqual(public.calls, [])

    def test_only_the_exact_loopback_form_is_accepted(self):
        for bad in ("http://localhost:8888/search", "http://10.0.0.5:8888/search", "http://127.0.0.1/search",
                    "http://127.0.0.1:8765/search", "http://127.0.0.1:8766/search", "http://127.0.0.1:11434/search",
                    "http://127.0.0.1:8888/other", "http://127.0.0.1:8888/search?key=1", "http://u:p@127.0.0.1:8888/search",
                    "http://127.0.0.1:80/search", "http://example.org:8888/search"):
            with self.subTest(bad=bad), self.assertRaises(rd.ResearchUnavailable):
                rd.configure(self.conn, bad)
        self.assertEqual(rd.settings(self.conn)["endpoint"], SEARCH_URL)
        with self.assertRaises(ValueError):
            searxng_local.check("http://127.0.0.1:8888/search?q=x&callback=evil", with_query=True)
        self.conn.execute("UPDATE engine_state SET value=? WHERE key=?", (json.dumps({"endpoint": "http://10.1.1.1:8888/search"}),
                                                                      rd.KEY))
        self.assertEqual(rd.settings(self.conn)["state"], "setup_required")  # a tampered value is not used

    def test_local_answer_must_be_json_and_bounded(self):
        rd.configure(self.conn, "http://127.0.0.1:8888/search")
        for reply in ((200, {"content-type": "text/html"}, b"<html>", False),
                      (200, {"content-type": "application/json"}, b"{}", True)):
            with self.subTest(reply=reply[1]), self.assertRaises(rd.ResearchUnavailable):
                rd.web_search(self.conn, "rates", origin="cj_typed", local_transport=lambda url, r=reply: r)


class FollowSearchResults(Case):
    def setUp(self):
        super().setUp()
        rd.configure(self.conn, SEARCH_URL)
        agents.edit(self.conn, self.log, self.ah, "helper", {"data_class": "public"}, "cj_gui")
        grants.give(self.conn, self.log, "helper", "web_search", {}, "cj_gui")
        grants.give(self.conn, self.log, "helper", "web_fetch", {"follow_search_results": True}, "cj_gui")
        self.web = Web({"https://a.example.org/1": page("one"), "https://b.example.org/2": page("two"),
                        "https://a.example.org/r": (302, {"location": "https://a.example.org/1"}, b"", False),
                        "https://a.example.org/away": (302, {"location": "https://evil.example.net/"}, b"", False),
                        "https://evil.example.net/": page("evil")},
                       results=["https://a.example.org/1", "https://b.example.org/2", "https://a.example.org/r",
                                "https://a.example.org/away"])
        self.ctx.fetch, self.ctx.job_class = self.web, "public"

    def test_only_this_runs_exact_result_urls_and_same_host_redirects(self):
        self.assertEqual(self.use("web_fetch", {"url": "https://a.example.org/1"})["why"], "site_not_allowed")  # no search yet
        self.assertTrue(self.use("web_search", {"query": "public rates"})["ok"])
        self.assertTrue(self.use("web_fetch", {"url": "https://a.example.org/1"})["ok"])
        self.assertTrue(self.use("web_fetch", {"url": "https://a.example.org/r"})["ok"])  # same-host redirect
        self.assertEqual(self.use("web_fetch", {"url": "https://a.example.org/other"})["why"], "site_not_allowed")
        self.assertEqual(self.use("web_fetch", {"url": "https://a.example.org/away"})["why"], "site_not_allowed")
        self.assertNotIn("https://evil.example.net/", self.web.calls)
        self.assertNotIn("https://a.example.org/other", self.web.calls)

    def test_a_new_run_starts_with_no_followable_results(self):
        self.assertTrue(self.use("web_search", {"query": "public rates"})["ok"])
        fresh = grants.Context(conn=self.conn, log=self.log, actor="core", fetch=self.web, job_class="public")
        self.assertEqual(grants.use(fresh, "helper", "web_fetch", {"url": "https://b.example.org/2"})["why"],
                         "site_not_allowed")

    def test_private_jobs_still_need_exact_urls_row_14a(self):
        self.assertTrue(self.use("web_search", {"query": "public rates"})["ok"])
        self.ctx.tagged.append("sensitive")
        self.assertEqual(self.use("web_fetch", {"url": "https://b.example.org/2"})["why"], "private_url_needs_approval")

    def test_search_hits_are_not_citations(self):
        self.assertTrue(self.use("web_search", {"query": "public rates"})["ok"])
        self.assertEqual(self.ctx.citations, [])
        self.assertTrue(self.use("web_fetch", {"url": "https://b.example.org/2"})["ok"])
        self.assertEqual(self.ctx.citations, ["https://b.example.org/2"])

    def test_prompt_and_native_tools_describe_the_follow_grant_the_same_way(self):
        # Found by the reliability measurement: the system prompt said web_fetch was limited to an
        # empty domain list, so a model correctly refused a permitted fetch. Both texts now agree.
        granted = grants.live(self.conn, "helper")
        prompt = agents.system_prompt(self.ah, agents.get(self.conn, self.ah, "helper"), granted)
        native = {t["name"]: t["description"] for t in agents.tool_schemas(granted)}
        self.assertIn("your own web_search returned in this run", native["web_fetch"])
        self.assertIn(native["web_fetch"], prompt)
        self.assertNotIn("one of: >", prompt)
        self.assertNotIn("Private jobs require these exact CJ-approved URLs: ;", prompt)

    def test_scope_rules(self):
        self.assertEqual(grants.clean_scope("web_fetch", {"follow_search_results": True}),
                         {"domains": [], "follow_search_results": True})
        for bad in ({"follow_search_results": "yes"}, {}, {"domains": []}):
            with self.subTest(bad=bad), self.assertRaises(grants.GrantRefused):
                grants.clean_scope("web_fetch", bad)
        with self.assertRaises(grants.GrantRefused):
            grants.clean_scope("fetch_public_url", {"follow_search_results": True})

    def test_after_web_text_own_output_is_allowed_notify_and_actions_are_not_row_4(self):
        # r6 (ultrareview 4): free-text notify_cj after web text is now refused like the other
        # actions (the D105a rule applied to web taint); only the code-checked mail-notice shape passes.
        grants.give(self.conn, self.log, "helper", "write_output", {}, "cj_gui")
        grants.give(self.conn, self.log, "helper", "notify_cj", {}, "cj_gui")
        grants.give(self.conn, self.log, "helper", "create_task", {}, "cj_gui")
        grants.give(self.conn, self.log, "helper", "create_approval", {}, "cj_gui")
        self.assertTrue(self.use("web_search", {"query": "public rates"})["ok"])
        self.assertTrue(self.use("write_output", {"name": "notes.md", "text": "found"})["ok"])
        for tool, args in (("notify_cj", {"text": "done"}), ("create_task", {"title": "x"}),
                           ("create_approval", {"title": "x"})):
            with self.subTest(tool=tool):
                self.assertEqual(self.use(tool, args)["why"], "untrusted_web_cannot_authorize_action")

    def test_agent_search_through_cjs_loopback_provider(self):
        rd.configure(self.conn, "http://127.0.0.1:8888/search")
        seen = []
        self.ctx.local_search = lambda url: seen.append(url) or search_reply("https://a.example.org/1")
        out = self.use("web_search", {"query": "public rates", "count": 20})
        self.assertTrue(out["ok"], out)
        self.assertEqual(len(seen), 1)
        self.assertFalse(any(u.startswith(SEARCH_URL) for u in self.web.calls))


class ChatTaint(unittest.TestCase):
    def setUp(self):
        self._iso = forbid_network_and_spawn()
        self._iso.__enter__()
        self.addCleanup(self._iso.__exit__, None, None, None)
        h = temp_home()
        base, home, vols = h.__enter__()
        self.addCleanup(h.__exit__, None, None, None)
        self.conn = db.Store(home, base, vols).open()
        self.addCleanup(self.conn.close)
        self.log = actionlog.ActionLog(self.conn, ["jarvis"])
        rd.configure(self.conn, SEARCH_URL)
        self.web = Web({"https://a.example.org/1": page("one"), "https://typed.example.org/p": page("typed")},
                       results=["https://a.example.org/1"])

        class Core:
            agent_fetch = self.web
        self.core = Core()

    def run_tool(self, tool, args, cj=("hello",)):
        return chat_web.run(self.conn, self.core, tool, args, list(cj))

    def test_search_then_fetch_only_result_or_typed_urls(self):
        self.assertTrue(chat_web.ready(self.conn, self.core))
        self.assertTrue(self.run_tool("web_search", {"query": "mortgage rates"})["ok"])
        self.assertTrue(self.run_tool("web_fetch", {"url": "https://a.example.org/1"})["ok"])
        self.assertEqual(self.run_tool("web_fetch", {"url": "https://other.example.org/"})["why"],
                         "address_not_from_search_or_cj")
        self.assertTrue(self.run_tool("web_fetch", {"url": "https://typed.example.org/p"},
                                      cj=("please read https://typed.example.org/p.",))["ok"])

    def test_private_queries_are_refused(self):
        for q in ("email cj@example.com", "call 212 555 0100 back", "token=secretvalue"):
            with self.subTest(q=q):
                self.assertEqual(self.run_tool("web_search", {"query": q})["why"], "private_query")
        self.assertEqual(self.web.calls, [])

    def test_after_mail_text_no_search_and_only_typed_urls(self):
        chat_web.mark(self.conn, "mail")
        self.assertEqual(self.run_tool("web_search", {"query": "rates"})["why"], "private_text_in_conversation")
        self.conn.execute("INSERT INTO engine_state(key,value,ts) VALUES(?,?,datetime('now'))",
                          (chat_web.RESULTS_KEY, json.dumps(["https://a.example.org/1"])))
        self.assertEqual(self.run_tool("web_fetch", {"url": "https://a.example.org/1"})["why"],
                         "address_not_from_search_or_cj")
        self.assertTrue(self.run_tool("web_fetch", {"url": "https://typed.example.org/p"},
                                      cj=("https://typed.example.org/p",))["ok"])

    def test_after_web_text_no_change_can_be_prepared_but_reading_is_fine(self):
        self.assertIsNone(chat_web.gate(self.conn, "gmail_draft"))
        self.assertTrue(self.run_tool("web_search", {"query": "rates"})["ok"])
        for tool in chat_web.PROPOSAL_TOOLS:
            with self.subTest(tool=tool):
                self.assertEqual(chat_web.gate(self.conn, tool)["why"], "web_text_in_conversation")
        for tool in ("gmail_search", "gmail_read", "calendar_agenda"):
            with self.subTest(tool=tool):
                self.assertIsNone(chat_web.gate(self.conn, tool))

    def test_clear_removes_the_marks(self):
        chat_web.mark(self.conn, "mail")
        chat_web.mark(self.conn, "web")
        chat.clear(self.conn, self.log, "cj_gui")
        self.assertEqual(chat_web.taint(self.conn), {"mail": False, "web": False})
        self.assertEqual(chat_web.results(self.conn), [])


from test_chat_gmail import ChatGmailCase  # noqa: E402


class ChatLoopTaint(ChatGmailCase):
    """Row 14b through chat.answer itself: the real tool loop with a fake model, Gmail and web."""

    def setUp(self):
        super().setUp()
        self.web = Web({"https://a.example.org/1": page("one")}, results=["https://a.example.org/1"])

    def go(self, replies):
        self.connect_account()
        self.transport.add("m1", subject="Lunch plans?", labels=("INBOX", "UNREAD", "CATEGORY_PERSONAL"))
        self.start_core(replies)
        self.c.agent_fetch = self.web
        rd.configure(self.c.conn, SEARCH_URL)

    def followups(self):
        return [c[1]["messages"][-1]["content"] for c in self.fake.calls]

    def test_after_reading_mail_the_loop_refuses_web_search(self):
        self.go(['TOOL {"tool": "gmail_search", "args": {"unread": true}}',
                 'TOOL {"tool": "web_search", "args": {"query": "Lunch plans?"}}', "Done."])
        _, reply = self.ask("What's unread, and look it up online")
        self.assertEqual(reply["text"], "Done.")
        self.assertIn("private_text_in_conversation", self.followups()[2])
        self.assertEqual(self.web.calls, [])
        self.assertTrue(chat_web.taint(self.c.conn)["mail"])
        system = self.fake.calls[0][1]["messages"][0]["content"]
        self.assertIn("web_search", system)

    def test_after_web_text_the_loop_refuses_a_draft(self):
        self.go(['TOOL {"tool": "web_search", "args": {"query": "mortgage rates"}}',
                 'TOOL {"tool": "gmail_draft", "args": {"mode": "new", "to": ["x@example.org"], "subject": "s", "body": "b"}}',
                 "Done."])
        self.ask("Find rates and email them")
        self.assertIn("web_text_in_conversation", self.followups()[2])
        self.assertFalse(any(call[0] == "create_draft" for call in self.transport.calls))

    def test_the_daily_brief_marks_the_conversation_private(self):
        self.go([])
        self.ask_dashboard("/brief")
        self.assertTrue(chat_web.taint(self.c.conn)["mail"])


class OfflineSearch(_WebBase):
    def test_loopback_search_is_off_in_offline_only_mode(self):
        from jarvis_engine import outbound
        rd.configure(self.conn, "http://127.0.0.1:8888/search")
        seen = []
        outbound.set_offline(True)
        self.addCleanup(outbound.set_offline, False)
        with self.assertRaises(rd.ResearchUnavailable) as cm:
            rd.web_search(self.conn, "rates", origin="cj_typed", local_transport=lambda url: seen.append(url))
        self.assertEqual((cm.exception.code, seen), ("offline", []))


# ================================================================ slice 3: research-helper
class ResearchHelper(Case):
    def setUp(self):
        super().setUp()
        rd.configure(self.conn, SEARCH_URL)
        chat.send(self.conn, self.log, "/agent template research-helper", "cj_gui", origin=None)
        row = self.conn.execute("SELECT id, draft FROM chat_message WHERE draft IS NOT NULL ORDER BY id DESC LIMIT 1").fetchone()
        self.draft = json.loads(row[1])
        chat.confirm(self.conn, self.log, self.ah, row[0], "cj_gui")
        self.web = Web({"https://a.example.org/1": page("<p>Rate is 6.1%</p>"),
                        "https://b.example.org/2": (302, {"location": "https://b.example.org/2b"}, b"", False),
                        "https://b.example.org/2b": page("<p>Rate is 6.2%</p>")},
                       results=["https://a.example.org/1", "https://b.example.org/2", "https://c.example.org/3"])
        self.task = agents.task_create(self.conn, self.log, "research-helper", "Current mortgage rates?", "cj_gui", "cj_gui")
        self.ctx.fetch, self.ctx.task_id = self.web, self.task

    def go(self, script):
        return agents.run(self.conn, self.log, self.ah, "research-helper", "Current mortgage rates?", self.engine(), "core",
                          call=script, tools=self.ctx)

    def test_template_holds_exactly_its_tools(self):
        spec = agents.get(self.conn, self.ah, "research-helper")
        # D102 (2026-11-14, CJ policy): 60 AI calls/day for new agents, research-helper included (was 100);
        # its answer limit is 4096 tokens and it runs on the local model (D101)
        self.assertEqual((spec["data_class"], spec["require_citations"], spec["caps"]["steps"], spec["caps"]["ai_calls_per_day"]),
                         ("public", True, 20, 60))
        self.assertEqual((spec["caps"]["max_tokens"], spec["model"]), (4096, "local"))
        self.assertEqual({g["tool"] for g in grants.live(self.conn, "research-helper")},
                         {"use_ai", "web_search", "web_fetch", "write_output"})
        self.assertEqual(self.draft["grants"], [dict(g, scope=grants.clean_scope(g["tool"], g["scope"]))
                                                for g in agent_templates.TEMPLATES["research-helper"]["grants"]])

    def test_report_cites_exactly_the_fetched_pages(self):
        script = Script([R("", ("web_search", {"query": "current mortgage rates"})),
                         R("", ("web_fetch", {"url": "https://a.example.org/1"})),
                         R("", ("web_fetch", {"url": "https://b.example.org/2"})),
                         R("Rates are about 6.1% (https://a.example.org/1) to 6.2% (https://b.example.org/2b). "
                           "See also https://c.example.org/3.")])
        r = self.go(script)
        self.assertEqual((r["ok"], r["reason"], r["steps"]), (True, "ok", 3))
        rows = {u for (u,) in self.conn.execute("SELECT url FROM agent_job_source WHERE task_id=?", (self.task,))}
        self.assertEqual(rows, {"https://a.example.org/1", "https://b.example.org/2", "https://b.example.org/2b"})
        text = Path(self.ah.folder("research-helper", "output"), r["result"]).read_text(encoding="utf-8")
        listed = {line[2:].strip() for line in text.split("## Sources actually retrieved by this job")[1].splitlines()
                  if line.startswith("- ")}
        self.assertEqual(listed, rows)
        self.assertNotIn("https://c.example.org/3", listed)  # a search hit it never read
        self.assertIn("https://c.example.org/3. [not retrieved by this job; unverified]", text)
        self.assertNotIn("https://a.example.org/1 [not retrieved", text)

    def test_no_citation_without_a_fetch(self):
        script = Script([R("", ("web_search", {"query": "current mortgage rates"})),
                         R("Rates are 6% per https://a.example.org/1")])
        r = self.go(script)
        self.assertEqual((r["ok"], r["reason"]), (False, "refused_sources"))
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM agent_job_source WHERE task_id=?", (self.task,)).fetchone()[0], 0)
        text = Path(self.ah.folder("research-helper", "output"), r["result"]).read_text(encoding="utf-8")
        self.assertIn("No source was retrieved", text)
        self.assertIn("https://a.example.org/1 [not retrieved by this job; unverified]", text)

    def test_template_command_lists_and_refuses_duplicates(self):
        chat.send(self.conn, self.log, "/agent template", "cj_gui", origin=None)
        chat.send(self.conn, self.log, "/agent template research-helper", "cj_gui", origin=None)
        texts = [t for (t,) in self.conn.execute("SELECT text FROM chat_message WHERE role='jarvis' ORDER BY id")]
        self.assertIn("research-helper", texts[-2])
        self.assertIn("already exists", texts[-1])


if __name__ == "__main__":
    unittest.main()
