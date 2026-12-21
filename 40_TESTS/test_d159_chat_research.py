"""D159 second part: checked research from chat, page dates with out-of-date warnings, and a neutral page-reader User-Agent.

Chat: CJ's typed /research makes ONE task card (no search, no model); his click (D156: no task starts without it) starts
Research Desk Quick through cited_research.start, linked for the D156 report. The report message never holds page text;
the chat page shows Research Desk's own saved report under it. /research follows Research Desk's own rules for text CJ typed:
D100r1 / D100r1-a (sent as typed; only an accidental secret or card / account number is refused; mail taint does not apply),
D143 and D144 / D145 (a private question runs on Claude, Groq or local only and is never in a search query or URL). /websearch keeps the fast snippet search. Fakes only.
"""
import ast
import datetime as dt
import json
import re
import unittest
from pathlib import Path
from unittest import mock

from urllib.parse import unquote_plus

import test_v1129_research as r29
import test_v1129c_private_research as c143
from test_sphere_chat import ChatCase
from jarvis_engine import agents, agent_work, chat, chat_report, chat_web, cited_research as cr, db, query_privacy
from jarvis_engine import research_desk as rd, searxng_local, public_fetch
from jarvis_gui import runtime

SRC = Path(__file__).resolve().parents[1] / "20_SRC"
Q = "How does Gmail's spam folder retention work?"


class ChatBase(r29.Base):
    def send(self, text, actor="cj_gui"):
        chat.send(self.conn, self.log, text, actor, origin=None)
        return chat.history(self.conn)[-1]

    def click(self, row):
        return chat.confirm(self.conn, self.log, self.ah, row["id"], "cj_gui")

    def tasks(self):
        return self.conn.execute("SELECT COUNT(*) FROM agent_task").fetchone()[0]

    def run_it(self, tid, model=None):
        agents.task_state(self.conn, tid, "running")
        with mock.patch("jarvis_engine.wrapper.call", model or r29.Model()):
            agent_work.run_task(self.core, self.conn, agents.get_task(self.conn, tid))

    def full(self):
        tid = self.click(self.send("/research " + Q))
        self.run_it(tid)
        chat_report.report_pass(self.conn, self.log)
        return tid, chat.history(self.conn)[-1]


class ResearchFromChat(ChatBase):
    def test_typing_research_only_makes_a_card(self):
        before, card = self.tasks(), self.send("/research " + Q)
        self.assertEqual(card["draft_state"], "waiting")
        self.assertEqual(card["draft"], {"kind": "task", "agent": "research-helper", "text": "Quick research: " + Q, "research": Q})
        self.assertEqual(self.tasks(), before, "D156: no task without CJ's click")
        self.assertEqual(self.web.calls, [])
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM chat_message WHERE state='pending'").fetchone()[0], 0,
                         "the chat worker is never kept busy")

    def test_the_click_starts_research_desk_quick_and_links_the_report(self):
        card = self.send("/research " + Q)
        real = cr.start
        with mock.patch.object(cr, "start", side_effect=real) as start:
            tid = self.click(card)
        self.assertEqual(start.call_args.args[3:], (Q, "quick", "cj_gui"))
        self.assertEqual(agents.get_task(self.conn, tid)["agent"], "research-helper")
        self.assertIsNotNone(self.conn.execute("SELECT 1 FROM chat_task WHERE task_id=?", (tid,)).fetchone())
        with self.assertRaises(chat.ChatRefused):
            self.click(card)

    def test_only_cj(self):
        card = self.send("/research " + Q)
        for actor in ("core", "agent:research-helper"):
            with self.assertRaises(chat.ChatRefused):
                chat.confirm(self.conn, self.log, self.ah, card["id"], actor)
            with self.assertRaises(chat.ChatRefused):
                chat.send(self.conn, self.log, "/research x", actor, origin=None)
        self.assertEqual(self.tasks(), 0)

    def test_the_desks_own_refusals_apply_and_leave_the_card(self):
        self.click(self.send("/research " + Q))
        second = self.send("/research another public question")
        with self.assertRaises(chat.ChatRefused) as ex:
            self.click(second)
        self.assertEqual(ex.exception.code, "research_refused")
        self.assertIn("already", ex.exception.detail)
        self.assertEqual(chat.history(self.conn)[-1]["draft_state"], "waiting")
        self.assertEqual(self.tasks(), 1)

    SECRETS = ("card 4111 1111 1111 1111 declined", "account number 12345678 balance", "ssn 123-45-6789",
               "is AKIAABCDEFGHIJKLMNOP leaked")

    def count(self, table):
        return self.conn.execute("SELECT COUNT(*) FROM " + table).fetchone()[0]

    def test_secrets_are_refused_before_anything_is_stored_or_started(self):
        before = self.count("chat_message")
        for text in self.SECRETS:
            with self.assertRaises(chat.ChatRefused, msg=text):
                self.send("/research " + text)
        self.assertEqual((self.count("chat_message"), self.tasks(), self.web.calls), (before, 0, []))

    def test_secrets_on_a_card_are_refused_again_at_the_click(self):
        for text in self.SECRETS:
            card = self.send("/research " + Q)
            self.conn.execute("UPDATE chat_message SET draft=? WHERE id=?",
                              (json.dumps(dict(card["draft"], research=text)), card["id"]))
            with self.assertRaises(chat.ChatRefused, msg=text):
                self.click(chat.history(self.conn)[-1])
        self.assertEqual((self.tasks(), self.web.calls), (0, []))

    def test_mail_in_the_chat_does_not_stop_text_cj_typed_d100r1(self):
        chat_web.mark(self.conn, "mail")
        self.assertTrue(self.click(self.send("/research Lunch plans?")))
        self.assertTrue(chat_web.taint(self.conn)["mail"], "the mark stays for every AI-written search")

    def test_the_send_check_is_research_desks_own(self):
        with mock.patch.object(rd, "guard", wraps=rd.guard) as g:
            card = self.send("/research " + Q)
            sent = g.call_args_list[:]
            g.reset_mock()
            cr.start(self.conn, self.log, self.ah, Q, "quick", "cj_gui")
        self.assertEqual([c.args[1:] + (c.kwargs,) for c in sent], [c.args[1:] + (c.kwargs,) for c in g.call_args_list])
        self.assertEqual(sent[0].kwargs, {"origin": "cj_typed"})
        self.assertIsNotNone(card["draft"])

    def test_a_failed_link_leaves_no_task(self):
        card = self.send("/research " + Q)
        with mock.patch.object(chat_report, "link_task", side_effect=RuntimeError), self.assertRaises(RuntimeError):
            self.click(card)
        self.assertEqual(self.tasks(), 0)

    def test_empty_or_long_question(self):
        self.assertIsNone(self.send("/research")["draft"])
        self.assertIsNone(self.send("/research " + "x" * (rd.MAX_QUERY + 1))["draft"])

    def test_model_text_cannot_make_a_research_card(self):
        _, draft, _ = chat.parse_draft('ok\nDRAFT_TASK {"agent": "research-helper", "text": "x", "research": "x"}', self.conn, None)
        self.assertIsNone(draft)
        _, draft, _ = chat.parse_draft('ok\nDRAFT_TASK {"agent": "research-helper", "text": "x"}', self.conn, None)
        self.assertNotIn("research", draft)

    def test_killed_or_cancelled(self):
        tid = self.click(self.send("/research " + Q))
        agents.task_cancel(self.conn, self.log, tid, "cj_gui")
        chat_report.report_pass(self.conn, self.log)
        self.assertIn("cancelled", chat.history(self.conn)[-1]["text"])
        self.assertEqual(self.web.calls, [])

    def test_the_report_comes_back_once_without_page_text(self):
        tid, row = self.full()
        self.assertIn("Your task for research-helper finished.", row["text"])
        self.assertIn("checked", row["text"])
        self.assertEqual(chat_report.report_pass(self.conn, self.log), 0)
        rep = [r for r in rd.reports(self.conn) if r["task_id"] == tid][0]
        for c in rep["citations"]:
            self.assertNotIn(c["quote"], row["text"])
            self.assertNotIn(c["url"], row["text"])
        self.assertFalse(chat_web.taint(self.conn)["web"], "no web text entered the conversation")

    def test_the_chat_page_gets_the_saved_report_for_that_message_only(self):
        tid, row = self.full()
        view = runtime.RuntimeView(self.home, allowed_base=self.base, resolver=self.vols)
        got = view._chat_research(self.conn, chat.history(self.conn))
        self.assertEqual(set(got), {str(row["id"])})
        rep = got[str(row["id"])]
        self.assertEqual(rep["task_id"], tid)
        self.assertTrue(rep["citations"] and rep["unsupported"])

    def test_after_clear_a_reused_id_shows_no_old_report(self):
        tid, row = self.full()
        chat.clear(self.conn, self.log, "cj_gui")
        self.conn.execute("INSERT INTO chat_message(id,ts,role,text,state) VALUES (?,?,'jarvis','Hello.','done')", (row["id"], row["ts"]))
        view = runtime.RuntimeView(self.home, allowed_base=self.base, resolver=self.vols)
        self.assertEqual(view._chat_research(self.conn, chat.history(self.conn)), {})

    def test_two_reports_that_share_a_message_id_show_the_one_whose_message_it_is(self):
        tid, row = self.full()
        chat.clear(self.conn, self.log, "cj_gui")
        self.conn.execute("INSERT INTO chat_message(id,ts,role,text,state) VALUES (?,?,'user','hi','done')", (row["id"] - 3, row["ts"]))
        tid2, row2 = self.full()
        self.assertEqual(row2["id"], row["id"], "the second report reuses the first one's message id")
        self.assertEqual(chat_report.research_for(self.conn, [row2])[str(row2["id"])]["task_id"], tid2)

    def test_mail_task_quoting_rule_is_unchanged(self):
        src = (SRC / "jarvis_engine/chat_report.py").read_text(encoding="utf-8")
        self.assertIn("job_checkpoint.MAIL_MARKER in tagged or job_checkpoint.WEB_MARKER in tagged", src)


class PrivateResearchFromChat(c143.PrivateBase):
    """D100r1, D143, D144 / D145: CJ's own private question is accepted, routed to Claude, Groq or local only, and no private
    detail reaches a SearXNG query or a fetched URL: the same run as Research Desk's start."""
    BITS = ("doerling", "examplesen", "123 main", "123-main")

    def from_chat(self, text):
        chat.send(self.conn, self.log, "/research " + text, "cj_gui", origin=None)
        card = chat.history(self.conn)[-1]
        self.assertEqual(card["draft_state"], "waiting", text)
        self.tid = chat.confirm(self.conn, self.log, self.ah, card["id"], "cj_gui")
        return self.work(self.tid)

    def check(self, question, subs=None):
        if subs:
            self.brain.model = r29.Model(subs=subs)
        self.from_chat(question)
        self.assert_only()  # no model call or logged attempt outside Claude / Groq / local
        self.assertEqual(cr.route_record(self.conn, self.tid)["route"], "private")
        self.assertNotIn(question, self.web.searches)
        self.assertTrue(self.web.searches, "generic queries are still searched")
        self.assert_clean_searches()
        sent = " ".join(unquote_plus(u) for u in self.web.calls + self.web.searches).casefold()
        for bit in self.BITS:
            self.assertNotIn(bit, sent)

    def test_home_address(self):
        self.check(c143.ADDRESS_Q)

    def test_home_address_with_my_home(self):
        self.check("shops near my home at 123 Main Street, Albany")

    def test_named_person_and_health(self):
        self.check("treatment for Jane Doerling's diabetes", [
            {"heading": "Her", "query": "Jane Doerling diabetes Albany"}, {"heading": "Care", "query": "type 2 diabetes treatment options"}])

    def test_saved_contact(self):
        self.check(c143.CONTACT_Q, c143.CONTACT_SUBS)

    def test_claude_off_falls_to_groq_then_local_only(self):
        from jarvis_engine import subscription_lanes
        subscription_lanes.set_cap(self.conn, self.log, "claude", 0, "cj_cli")
        self.brain.fail = {"groq"}
        self.from_chat(c143.ADDRESS_Q)
        self.assert_only({"groq", "ollama"})
        self.assert_clean_searches()

    def test_same_route_as_research_desk(self):
        self.from_chat(c143.ADDRESS_Q)
        got = (cr.route_record(self.conn, self.tid), set(self.brain.providers()), list(self.web.searches))
        self.brain.seen.clear(); self.web.searches.clear()
        self.work(cr.start(self.conn, self.log, self.ah, c143.ADDRESS_Q, "quick", "cj_gui"))
        desk_tid = self.conn.execute("SELECT MAX(id) FROM agent_task").fetchone()[0]
        desk = cr.route_record(self.conn, desk_tid)
        self.assertEqual({k: got[0][k] for k in ("route", "reason", "local_only")}, {k: desk[k] for k in ("route", "reason", "local_only")})
        self.assertEqual(got[1:], (set(self.brain.providers()), list(self.web.searches)))


class SnippetSearch(ChatCase):
    def test_websearch_is_the_snippet_search_and_says_so(self):
        real = rd.create_report

        def fake(conn, q, **kw):
            return real(conn, q, **dict(kw, transport=r29.FakeWeb()))
        rd.configure(self.c.conn, "https://%s/search" % r29.SEARCH_HOST)
        with mock.patch.object(rd, "create_report", side_effect=fake):
            self.ask("/websearch gmail spam")
        text = chat.history(self.c.conn)[-1]["text"]
        self.assertTrue(text.startswith("Research Desk search results, not checked"), text[:200])
        self.assertTrue(chat_web.taint(self.c.conn)["web"])

    def test_an_approved_model_query_stays_a_snippet_search(self):
        src = (SRC / "jarvis_engine/chat.py").read_text(encoding="utf-8")
        body = src[src.index("def _confirm_web_query("):src.index("def _confirm_calendar(")]
        self.assertIn('"/websearch " + query', body)


def page(html, ctype="text/html"):
    return rd.web_fetch("https://p.example.org/a", transport=lambda u, h: (200, {"content-type": ctype}, html.encode(), False))


class PageDates(unittest.TestCase):
    def test_dates_a_page_gives(self):
        for html, want in (
                ('<meta property="article:published_time" content="2024-03-02T10:00:00Z"><p>x</p>', ("2024-03-02", None)),
                ('<meta property="article:modified_time" content="2025-01-09">', (None, "2025-01-09")),
                ('<meta itemprop="dateModified" content="2025-01-09">', (None, "2025-01-09")),
                ('<script type="application/ld+json">{"datePublished":"2023-05-01","dateModified":"2023-06-01T00:00"}</script>',
                 ("2023-05-01", "2023-06-01")),
                ('<time itemprop="datePublished" datetime="2022-02-03">x</time>', ("2022-02-03", None)),
                ("<h1>Python 3.12.0</h1><p><strong>Release date:</strong> Oct. 2, 2023</p>", ("2023-10-02", None)),
                ("<p>Last updated on 8 December 2025</p>", (None, "2025-12-08")),
                ("<p>Last updated: December 8, 2025</p>", (None, "2025-12-08"))):
            with self.subTest(html=html):
                got = page(html)
                self.assertEqual((got["published"], got["updated"]), want)

    def test_dates_that_are_not_the_pages_own_are_not_taken(self):
        for html in ("<p>Windows 10 ended on October 14, 2025.</p>", '<meta name="date" content="soon">',
                     '<meta property="article:published_time" content="2999-01-01">', "<p>Copyright 2020</p>",
                     '<meta property="article:published_time" content="2024-13-45">', "<time datetime='2022-01-01'>comment</time>",
                     '<script>var x={"datePublished":"2023-05-01"}</script>'):
            with self.subTest(html=html):
                got = page(html)
                self.assertEqual((got["published"], got["updated"]), (None, None))

    def test_script_text_stays_out_of_the_page_text(self):
        got = page('<script type="application/ld+json">{"datePublished":"2023-05-01"}</script><p>Seen</p>')
        self.assertEqual(got["text"], "Seen")


SRC1 = {"n": 1, "url": "https://a.example.org", "title": "A", "published": "2023-10-02", "updated": None}
SRC2 = {"n": 2, "url": "https://b.example.org", "title": "B", "published": None, "updated": None}
SRC3 = {"n": 3, "url": "https://c.example.org", "title": "C", "published": "2023-01-01", "updated": "2026-12-01"}
TODAY = dt.date(2026, 12, 9)


def claim(text, source, **kw):
    return dict({"text": text, "source": source}, **kw)


class DateWarnings(unittest.TestCase):
    def warn(self, claims, q="What is the newest stable Python version?"):
        return cr.date_warnings(q, [SRC1, SRC2, SRC3], claims, TODAY)

    def test_old_undated_and_recent(self):
        self.assertEqual([w["kind"] for w in self.warn([claim("Python 3.12.0 is the newest.", 1)])], ["old"])
        self.assertIn("2023-10-02", self.warn([claim("x", 1)])[0]["text"])
        self.assertEqual([w["kind"] for w in self.warn([claim("x", 2)])], ["undated"])
        self.assertEqual(self.warn([claim("x", 3)]), [], "the update date counts, not the first publication")

    def test_only_for_questions_about_the_present(self):
        for q in ("How does spam retention work?", "When was Python 2.0 released?", "Who knows about snow?"):
            self.assertEqual(self.warn([claim("x", 1)], q), [])
        for q in ("latest Go version", "What is the current price?", "most recent release", "Is it up to date?", "right now"):
            self.assertTrue(self.warn([claim("x", 1)], q), q)

    def test_two_sources_that_disagree(self):
        w = self.warn([claim("The newest stable Python version is 3.12.0.", 1), claim("The newest stable Python version is 3.15.3.", 3)])
        self.assertEqual([x["kind"] for x in w], ["old", "disagree"])
        w = self.warn([claim("Python was released on 9 October 2026.", 3), claim("Python was released on 8 December 2026.", 2)])
        self.assertIn("disagree", [x["kind"] for x in w])

    def test_no_false_disagreement(self):
        for a, b in (("Support ended on October 14, 2025.", "Support ended in 2025."),
                     ("The newest version is 3.15.3.", "The newest version is 3.15.3."),
                     ("Support ended on October 14, 2025.", "Enrollment closes October 12, 2027.")):
            w = self.warn([claim(a, 3), claim(b, 2)])
            self.assertNotIn("disagree", [x["kind"] for x in w], (a, b))
        w = self.warn([claim("The newest is 3.1.", 3), claim("The newest is 3.2.", 3)])
        self.assertNotIn("disagree", [x["kind"] for x in w], "one source, two lines")

    def test_the_models_conflict_note_counts(self):
        w = self.warn([claim("It costs ten dollars.", 3), claim("Older page says five dollars.", 2, conflict=True)])
        self.assertIn("disagree", [x["kind"] for x in w])


class DatesInTheReport(r29.Base):
    def test_dates_and_warnings_reach_the_report_and_no_claim_is_dropped(self):
        self.research(question="What is the current Gmail spam retention?")
        rep = self.report()
        self.assertTrue(rep["citations"])
        self.assertTrue(all({"published", "updated"} <= set(c) for c in rep["citations"]))
        self.assertIn("undated", [w["kind"] for w in rep["date_warnings"]])
        md = cr._markdown(rep)
        self.assertIn(rep["date_warnings"][0]["text"], md)
        self.assertIn("no date given", md)
        kept = len([c for s in rep["sections"] for c in s["claims"]])
        self.research(question=Q)
        rep2 = self.report()
        self.assertEqual(rep2["date_warnings"], [])
        self.assertEqual(kept, len([c for s in rep2["sections"] for c in s["claims"]]))

    def test_the_page_shows_dates_and_warnings(self):
        js = (SRC / "jarvis_gui/static/research-desk.js").read_text(encoding="utf-8")
        self.assertIn("date_warnings", js)
        self.assertIn("no date given", js)
        self.assertIn("window.JarvisResearch", js)
        self.assertIn("JarvisResearch", (SRC / "jarvis_gui/static/chat.js").read_text(encoding="utf-8"))


class UserAgent(unittest.TestCase):
    def test_every_user_agent_is_neutral(self):
        seen = []
        for path in SRC.rglob("*.py"):
            rel = path.relative_to(SRC).as_posix()
            if rel.startswith("psutil/"):
                continue
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "USER_AGENT" for t in node.targets):
                    seen.append((rel, ast.literal_eval(node.value)))
                if isinstance(node, ast.Dict):
                    seen += [(rel, v.value) for k, v in zip(node.keys, node.values) if isinstance(k, ast.Constant)
                             and k.value == "User-Agent" and isinstance(v, ast.Constant)]
        self.assertGreaterEqual(len(seen), 4)
        for rel, ua in seen:
            self.assertNotRegex(ua, r"(?i)\bcj\b|own|agents?\b(?!-)", rel)
            self.assertTrue(re.fullmatch(r"[a-z-]+(/[0-9.]+)?", ua), (rel, ua))

    def test_the_page_reader_sends_it(self):
        self.assertEqual(public_fetch.USER_AGENT, "web-reader/1.0")
        self.assertEqual(searxng_local.USER_AGENT, "search-client/1.0")


if __name__ == "__main__":
    unittest.main()
