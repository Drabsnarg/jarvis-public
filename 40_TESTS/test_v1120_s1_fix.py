"""v1.1.20 session 1 fix pass: the Codex NOT READY findings (AUDIT_20261113_v1120_s1.md).

HIGH  - public search accepted ordinary private details from chat (a street address).
MEDIUM - /research bypassed the conversation's mail-taint search refusal.

Design (CJ's direction, recorded as D100): one choke point, research_desk.guard, for every query that
goes to a search provider, from every caller (chat tool, /research, Research Desk search and report,
watchlists, agents). Tiers: BLOCK clear secrets and identifiers; CONFIRM borderline personal detail
(CJ sees the exact query first; unattended callers refuse and log); ALLOW everything else.
Every name, address and number here is synthetic.
"""
import ast
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import forbid_network_and_spawn, temp_home  # noqa: E402
from jarvis_engine import actionlog, chat, chat_web, db, query_privacy as qp, research_desk as rd  # noqa: E402
from test_v1120_s1 import SEARCH_URL, ChatTaint, Web, page  # noqa: E402
from test_chat_gmail import ChatGmailCase  # noqa: E402

SRC = Path(__file__).resolve().parent.parent / "20_SRC"

BLOCK = [
    "Find shops near my home at 123 Main Street, Albany",   # the audit's own reproduction
    "email cj@example.com",
    "call 212 555 0100 back",
    "(518) 555-0142 who called",
    "+44 20 7946 0958",
    "token=secretvalue",
    "card 4111 1111 1111 1111 declined",
    "ssn 123-45-6789",
    "account number 12345678 balance",
    "routing 021000021",
    "IBAN GB82WEST12345698765432",
    "PO Box 4412 Albany",
    "zip 12207-1234 delivery",
    "2125550100",
    "my home at 350 5th Avenue",          # numbered street, home marker
    "my home at 123 Broadway, Albany",
    "I live at 45 St James Street",
    "our house is at 123 Court Street",
    "my home at 77 elm st",              # lower case, home marker
]
CONFIRM = [
    "my wife's diabetes medication side effects",
    "how much debt can I have and still get a mortgage",
    "our son custody lawyer Albany",
    "my divorce settlement",
    "45 North Pearl St apartment for rent",   # a bare street address: asked, not refused (D100 note)
    "45 St James Street",
    "123 Court Street",
    "1600 Pennsylvania Avenue history",       # a landmark asks once too
    "10 Downing Street news",
    "Donald Trump lawsuit",  # D100r1: a name-like pair with legal context asks for AI-authored queries (was ALLOW)
]
ALLOW = [  # the over-block set: ordinary research must pass untouched
    "best budget laptop 2026",
    "python asyncio tutorial",
    "how to replace a kitchen faucet",
    "NVIDIA quarterly earnings",
    "Tim Cook WWDC keynote",
    "Taylor Swift tour dates 2026",
    "Elon Musk Tesla news",
    "weather Albany NY",
    "restaurants on Main Street Albany",
    "Wall Street news today",
    "top 10 things to do on Broadway Saratoga",
    "ISBN 978-0-13-468599-1",
    "ISBN 9780134685991",
    "Windows build 26300.1000 release notes",
    "WWII 1939-1945 timeline",
    "US population 1990 2000 2010 census",
    "RTX 5090 vs 4090 benchmark",
    "symptoms of the flu",
    "average mortgage rates New York",
    "how do I reset my router",
    "how to file taxes as a freelancer",
    "SearXNG JSON format settings",
    "ESP32 GPIO pinout",
    "Ubuntu 24.04 LTS install",
    "IEEE 802.11ax spec",
    "Apple 10-K 2025 annual report",
    "convert 100 USD to EUR",
    "how to make sourdough bread",
    "grants for small businesses in New York",
    "1984 by George Orwell summary",
    "Microsoft stock price",
    "Route 66 road trip itinerary",
    # added after the advisor's review: quantities, "US", "type I", public people and organisations
    "2 TB external hard drive",
    "4 wheel drive vs all wheel drive",
    "3 day road trip itinerary",
    "2 bedroom apartment Albany",
    "8 hour drive from Albany to Boston",
    "2026 Honda Civic road test",
    "US mortgage rates",
    "US income tax brackets 2026",
    "type I diabetes symptoms",
    "Supreme Court lawsuit",
    "Mayo Clinic cancer treatment",
    "Elon Musk divorce",  # "Elon" is not a common given name (D100r1 reading 4)
    "New York divorce lawyer",
    "doctors near me",
    "how to dispute a phone bill",
    "Mark Twain quotes",
]
CONTACTS = ["Bill", "Mark", "Robert Examplesen", "Jane Doerling"]  # synthetic


class Tiers(unittest.TestCase):
    def test_block_set(self):
        for q in BLOCK:
            with self.subTest(q=q):
                self.assertEqual(qp.classify(q, authored="ai")[0], qp.BLOCK)

    def test_confirm_set(self):
        for q in CONFIRM:
            with self.subTest(q=q):
                self.assertEqual(qp.classify(q, authored="ai")[0], qp.CONFIRM)

    def test_over_block_set_passes_untouched(self):
        for names in ((), CONTACTS):  # also with a saved contact list holding one-word names
            for q in ALLOW:
                with self.subTest(q=q, names=bool(names)):
                    self.assertEqual(qp.classify(q, names=names, authored="ai"), (qp.ALLOW, None))

    def test_a_saved_contact_name_needs_confirmation(self):
        self.assertEqual(qp.classify("Robert Examplesen new job", authored="ai")[0], qp.ALLOW)
        # D100r1 reading 2: a contact name needs private context (was CONFIRM for "new job")
        self.assertEqual(qp.classify("Robert Examplesen new job", names=["Robert Examplesen"], authored="ai")[0], qp.ALLOW)
        self.assertEqual(qp.classify("Robert Examplesen divorce", names=["Robert Examplesen"], authored="ai")[0], qp.CONFIRM)
        self.assertEqual(qp.classify("Jane  Doerling diabetes Albany", names=CONTACTS, authored="ai")[0], qp.CONFIRM)
        # D100r1 / re-audit HIGH 1: a name-like pair with health context asks even when not a contact (was ALLOW)
        self.assertEqual(qp.classify("Jane Doerling diabetes Albany", authored="ai")[0], qp.CONFIRM)


class _Db(unittest.TestCase):
    def setUp(self):
        self._iso = forbid_network_and_spawn()
        self._iso.__enter__()
        self.addCleanup(self._iso.__exit__, None, None, None)
        h = temp_home()
        base, home, vols = h.__enter__()
        self.addCleanup(h.__exit__, None, None, None)
        self.home, self.base, self.vols = home, base, vols
        self.conn = db.Store(home, base, vols).open()
        self.addCleanup(self.conn.close)
        rd.configure(self.conn, SEARCH_URL)
        self.web = Web(results=["https://a.example.org/1"])


class ChokePoint(_Db):
    def test_origin_is_required(self):
        with self.assertRaises(TypeError):
            rd.web_search(self.conn, "python asyncio tutorial", transport=self.web)
        with self.assertRaises(TypeError):
            rd.create_report(self.conn, "python asyncio tutorial", transport=self.web)
        with self.assertRaises(ValueError):
            rd.guard(self.conn, "python asyncio tutorial", origin="somewhere_new")

    def test_every_tier_at_the_choke_point(self):
        for origin in qp.ORIGINS - qp.CJ_AUTHORED:  # D100r1: cj_typed is tested in test_v1120_s1_fix2
            with self.subTest(origin=origin):
                with self.assertRaises(rd.ResearchUnavailable) as ex:
                    rd.web_search(self.conn, BLOCK[0], origin=origin, transport=self.web)
                self.assertEqual(ex.exception.code, "private_query")
                with self.assertRaises(rd.ResearchUnavailable) as ex:
                    rd.web_search(self.conn, CONFIRM[0], origin=origin, transport=self.web)
                self.assertEqual(ex.exception.code, "needs_confirmation_unattended" if origin in qp.UNATTENDED
                                 else "needs_confirmation")
        self.assertEqual(self.web.calls, [])
        self.assertTrue(rd.web_search(self.conn, ALLOW[0], origin="ai_chat", transport=self.web)["results"])

    def test_approval_passes_confirm_only_for_the_exact_query_and_never_block(self):
        q = CONFIRM[0]
        with self.assertRaises(rd.ResearchUnavailable):
            rd.web_search(self.conn, q, origin="ai_chat", transport=self.web, approved=q + " x")
        self.assertTrue(rd.web_search(self.conn, "  " + q, origin="ai_chat", transport=self.web, approved=q)["results"])
        with self.assertRaises(rd.ResearchUnavailable) as ex:
            rd.web_search(self.conn, BLOCK[0], origin="ai_chat", transport=self.web, approved=BLOCK[0])
        self.assertEqual(ex.exception.code, "private_query")
        with self.assertRaises(rd.ResearchUnavailable) as ex:  # an agent can never be approved past CONFIRM
            rd.web_search(self.conn, q, origin="agent", transport=self.web, approved=q)
        self.assertEqual(ex.exception.code, "needs_confirmation_unattended")

    def test_chat_origins_read_the_conversation_mail_mark_themselves(self):
        chat_web.mark(self.conn, "mail")
        for origin in ("ai_chat",):  # D100r1: chat_tool and chat_research are both ai_chat
            with self.subTest(origin=origin):
                with self.assertRaises(rd.ResearchUnavailable) as ex:
                    rd.web_search(self.conn, ALLOW[0], origin=origin, transport=self.web)
                self.assertEqual(ex.exception.code, "private_text_in_conversation")
        with self.assertRaises(rd.ResearchUnavailable) as ex:
            rd.web_search(self.conn, ALLOW[0], origin="agent", transport=self.web, private_text=True)
        self.assertEqual(ex.exception.code, "private_text_in_conversation")
        self.assertEqual(self.web.calls, [])

    def test_contact_names_are_loaded_at_runtime(self):
        self.conn.execute("INSERT INTO contact(id,name,created_at,updated_at) VALUES('c1','Robert Examplesen','x','x')")
        with self.assertRaises(rd.ResearchUnavailable) as ex:
            rd.web_search(self.conn, "Robert Examplesen divorce", origin="ai_chat", transport=self.web)  # D100r1
        self.assertEqual(ex.exception.code, "needs_confirmation")


class EveryCaller(unittest.TestCase):
    """No path may reach a search provider without the choke point. Pinned: a new caller fails here."""
    PINNED = {
        # D100r1 origins; the full pin with guard and search_url calls is in test_v1120_s1_fix2
        ("jarvis_engine/agent_tools.py", "web_search", "agent"),
        ("jarvis_engine/chat.py", "create_report", "cj_typed"),
        ("jarvis_engine/chat.py", "create_report", "ai_chat"),
        ("jarvis_engine/chat_web.py", "web_search", "ai_chat"),
        ("jarvis_engine/research_desk.py", "create_report", "watchlist"),
        ("jarvis_gui/runtime.py", "web_search", "cj_typed"),
        ("jarvis_gui/runtime.py", "create_report", "cj_typed"),
    }

    def calls(self):
        found = set()
        for path in SRC.rglob("*.py"):
            rel = path.relative_to(SRC).as_posix()
            if rel.startswith("psutil/"):
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                name = getattr(node.func, "attr", None) or getattr(node.func, "id", None)
                if name not in ("web_search", "create_report"):
                    continue
                if rel == "jarvis_engine/research_desk.py" and name == "web_search":
                    continue  # create_report's own call passes its origin through
                kw = {k.arg: k.value for k in node.keywords}
                origin = kw.get("origin")
                found.add((rel, name, origin.value if isinstance(origin, ast.Constant) else None))
        return found

    def test_every_search_call_names_a_known_origin_and_the_set_is_pinned(self):
        self.assertEqual(self.calls(), self.PINNED)

    def test_only_research_desk_builds_a_search_url_or_calls_a_search_transport(self):
        for path in SRC.rglob("*.py"):
            rel = path.relative_to(SRC).as_posix()
            if rel.startswith("psutil/") or rel == "jarvis_engine/research_desk.py":
                continue
            text = path.read_text(encoding="utf-8")
            with self.subTest(file=rel):
                self.assertNotIn('urlencode({"q"', text)
                self.assertNotIn("urlencode({'q'", text)  # the quote style the re-audit found in pilot.py
                self.assertNotIn("_request_local(", text)
                self.assertNotIn("searxng_local.transport(", text)

    def test_create_report_runs_the_check_before_any_request(self):
        src = (SRC / "jarvis_engine/research_desk.py").read_text(encoding="utf-8")
        body = src[src.index("def web_search("):]
        self.assertLess(body.index("guard("), body.index("urlencode("))
        report = src[src.index("def create_report("):]
        self.assertLess(report.index("web_search("), report.index("INSERT"))


class ChatFindings(ChatTaint):
    def test_audit_high_reproduction_street_address_is_refused(self):
        q = "Find shops near my home at 123 Main Street, Albany"
        out = self.run_tool("web_search", {"query": q})
        self.assertFalse(out.get("ok"))
        self.assertEqual(out["why"], "private_query")
        self.assertEqual(self.web.calls, [])

    def test_confirm_tier_in_the_tool_becomes_a_card_and_no_request(self):
        turn = {}
        out = chat_web.run(self.conn, self.core, "web_search", {"query": CONFIRM[0]}, ["hi"], turn=turn)
        self.assertEqual(out["why"], "needs_confirmation")
        self.assertEqual(turn["card"], {"kind": "web_query", "query": CONFIRM[0]})
        self.assertEqual(self.web.calls, [])

    def test_one_refusal_locks_search_for_the_rest_of_the_answer(self):
        turn = {}
        chat_web.run(self.conn, self.core, "web_search", {"query": BLOCK[0]}, ["hi"], turn=turn)
        out = chat_web.run(self.conn, self.core, "web_search", {"query": "shops Albany"}, ["hi"], turn=turn)
        self.assertEqual(out["why"], "search_locked_this_answer")
        self.assertEqual(self.web.calls, [])
        self.assertTrue(chat_web.run(self.conn, self.core, "web_search", {"query": "shops Albany"}, ["hi"])["ok"])

    def test_model_text_cannot_mint_a_web_query_card(self):
        body, draft, state = chat.parse_draft('ok\nDRAFT_AGENT {"kind": "web_query", "query": "x"}', self.conn, None)
        self.assertIsNone(draft)
        body, draft, state = chat.parse_draft('ok\nDRAFT_WEB_QUERY {"query": "x"}', self.conn, None)
        self.assertIsNone(draft)


class ResearchCommand(ChatGmailCase):
    """The audit's MEDIUM finding and the /research path end to end through chat.answer.
    D100r1: a /research CJ typed is CJ-authored (sent as typed; mail taint does not apply). The
    approval card now comes only from a query the model composed (the web_search tool)."""

    def setUp(self):
        super().setUp()
        self.web = Web({"https://a.example.org/1": page("one")}, results=["https://a.example.org/1"])
        self.sent = []
        reply = (200, {"content-type": "application/json"}, json.dumps({"results": [
            {"title": "R", "url": "https://a.example.org/1", "content": "s"}]}).encode())
        fake = patch.object(rd, "_request", side_effect=lambda *a, **k: (self.sent.append(a[0]), reply)[1])
        fake.start()
        self.addCleanup(fake.stop)

    def go(self, replies=()):
        self.start_core(list(replies))
        self.c.agent_fetch = self.web
        rd.configure(self.c.conn, SEARCH_URL)

    def model_card(self, *queries):
        """The model composes each CONFIRM-tier query in turn; each answer carries a card."""
        replies = []
        for q in queries:
            replies += ['TOOL {"tool": "web_search", "args": {"query": "%s"}}' % q, "I asked CJ first."]
        self.go(replies)
        cards = []
        for q in queries:
            _, reply = self.ask("look that up")
            self.assertEqual(reply["draft"], {"kind": "web_query", "query": q})
            cards.append(reply)
        self.assertEqual(self.sent, [])
        return cards

    def test_audit_medium_reproduction_cj_typed_research_after_mail_is_sent_d100r1(self):
        # D100r1 flips the original MEDIUM expectation for CJ-typed text: "Mail taint does not apply to text
        # CJ typed himself." The AI-authored path still refuses after mail (test_v1120_s1_fix2).
        self.go()
        chat_web.mark(self.c.conn, "mail")
        seen = []
        real = rd.create_report
        with patch.object(rd, "create_report", side_effect=lambda conn, q, **kw: (seen.append((q, kw["origin"])), real(conn, q, **kw))[1]):
            _, reply = self.ask("/websearch Lunch plans?")
        self.assertEqual(seen, [("Lunch plans?", "cj_typed")])
        self.assertEqual(reply["state"], "done")

    def test_research_cj_typed_addresses_are_sent_as_typed_d100r1(self):
        # D100r1: CJ-authored text is sent as typed (was: home address refused, bare address asked)
        self.go()
        _, reply = self.ask("/websearch shops near my home at 123 Main Street, Albany")
        self.assertEqual((reply["state"], reply["draft"]), ("done", None))
        _, reply = self.ask("/websearch shops near 123 Main Street, Albany")
        self.assertEqual((reply["state"], reply["draft"]), ("done", None))
        self.assertEqual(len(self.sent), 2)

    def test_confirm_tier_research_waits_for_cj_then_sends_exactly_once(self):
        q = CONFIRM[0]
        reply, = self.model_card(q)
        self.assertEqual(reply["draft"]["query"], q)  # the card shows this exact text (chat.js webQueryCard)
        chat.confirm(self.c.conn, self.log, None, reply["id"], "cj_gui")
        self.c.tick()
        self.assertTrue(self.c.settle(20))
        self.assertEqual(len(self.sent), 1)
        self.assertIn("Research Desk", chat.history(self.c.conn)[-1]["text"])
        with self.assertRaises(chat.ChatRefused):  # single use: the card is done
            chat.confirm(self.c.conn, self.log, None, reply["id"], "cj_gui")
        self.assertEqual(self.c.conn.execute(
            "SELECT COUNT(*) FROM engine_state WHERE key LIKE ?", (chat.WEB_OK_PREFIX + "%",)).fetchone()[0], 0)

    def test_confirm_is_refused_after_mail_text_arrives_and_clear_drops_the_card(self):
        reply, = self.model_card(CONFIRM[0])
        chat_web.mark(self.c.conn, "mail")
        with self.assertRaises(chat.ChatRefused):
            chat.confirm(self.c.conn, self.log, None, reply["id"], "cj_gui")
        chat.clear(self.c.conn, self.log, "cj_gui")
        with self.assertRaises(chat.ChatRefused):
            chat.confirm(self.c.conn, self.log, None, reply["id"], "cj_gui")
        self.assertEqual(self.sent, [])

    def test_the_dashboard_confirm_button_route_sends_once(self):
        from jarvis_gui import runtime
        from test_chat_gmail import tiny_registry
        from jarvis_engine import config
        card, card2 = self.model_card(CONFIRM[0], CONFIRM[1])
        view = runtime.RuntimeView(self.home, self.base, self.vols, reg=tiny_registry(), cfg=config.load())
        self.addCleanup(view.close)
        out = view.chat_action({"action": "confirm", "id": card["id"]})
        self.assertIn("Sent for search", out["message"])
        self.c.tick()
        self.assertTrue(self.c.settle(20))
        self.assertEqual(len(self.sent), 1)
        with self.assertRaises(runtime.RuntimeRefused) as ex:
            view.chat_action({"action": "confirm", "id": card["id"]})
        self.assertEqual(ex.exception.code, 409)
        chat_web.mark(self.c.conn, "mail")
        with self.assertRaises(runtime.RuntimeRefused) as ex:
            view.chat_action({"action": "confirm", "id": card2["id"]})
        self.assertEqual((ex.exception.code, "Clear the chat" in ex.exception.message), (409, True))
        self.assertEqual(len(self.sent), 1)

    def test_chat_loop_confirm_tier_puts_the_card_on_the_reply(self):
        self.start_core(['TOOL {"tool": "web_search", "args": {"query": "%s"}}' % CONFIRM[0], "I asked CJ first."])
        self.c.agent_fetch = self.web
        rd.configure(self.c.conn, SEARCH_URL)
        _, reply = self.ask("look up side effects")
        self.assertEqual(reply["draft"], {"kind": "web_query", "query": CONFIRM[0]})
        self.assertEqual(self.web.calls, [])


class DeskAndUnattended(_Db):
    def view(self):
        from jarvis_gui.runtime import RuntimeView
        v = RuntimeView(self.home, self.base, self.vols)
        self.addCleanup(v.close)
        return v

    def test_desk_sends_cj_typed_confirm_tier_and_refuses_confirm_query_d100r1(self):
        # D100r1: the Desk is CJ-typed, so a CONFIRM-tier query is sent with no card (was: asked first), and
        # confirm_query is no longer accepted (re-audit HIGH 2 is moot). An accidental secret is still refused.
        from jarvis_gui.runtime import RuntimeRefused
        v, q = self.view(), CONFIRM[0]
        sent = []
        reply = (200, {"content-type": "application/json"}, json.dumps({"results": []}).encode())
        with patch.object(rd, "_request", side_effect=lambda *a, **k: (sent.append(a[0]), reply)[1]):
            for action in ("search", "report"):
                with self.subTest(action=action):
                    out = v.research_desk({"action": action, "values": {"question": q}})
                    self.assertNotIn("needs_confirmation", out)
            self.assertEqual(len(sent), 2)
            with self.assertRaises(RuntimeRefused) as ex:
                v.research_desk({"action": "search", "values": {"question": q, "confirm_query": q}})
            self.assertEqual(ex.exception.code, 400)
            with self.assertRaises(RuntimeRefused):
                v.research_desk({"action": "search", "values": {"question": "token=secretvalue"}})
        self.assertEqual(len(sent), 2)

    def test_watchlist_refuses_confirm_tier_at_add_and_at_run(self):
        with self.assertRaises(rd.ResearchUnavailable) as ex:
            rd.add_watchlist(self.conn, "Health", CONFIRM[0], "daily")
        self.assertEqual(ex.exception.code, "needs_confirmation_unattended")
        ident = rd.add_watchlist(self.conn, "Laptops", ALLOW[0], "daily")
        self.conn.execute("UPDATE research_watchlist SET query=?, enabled=1, next_due='2000-01-01' WHERE id=?",
                          (CONFIRM[0], ident))  # a row saved before this check existed
        with self.assertRaises(rd.ResearchUnavailable):
            rd.set_watchlist(self.conn, ident, True)
        out = rd.run_due_watchlist(self.conn, transport=self.web, clock=lambda: 1794484800)
        self.assertEqual(out["state"], "failed")
        self.assertEqual(rd.watch_history(self.conn, ident)[0]["reason"], "needs_confirmation_unattended")
        self.assertEqual(self.web.calls, [])


from test_v1120_s1 import FollowSearchResults  # noqa: E402


class AgentRefusesConfirm(FollowSearchResults):
    def test_agent_confirm_tier_is_refused_and_logged(self):
        out = self.use("web_search", {"query": CONFIRM[0]})
        self.assertFalse(out["ok"])
        self.assertEqual(out["why"], "needs_confirmation_unattended")
        self.assertTrue(any("needs_confirmation_unattended" in str(r) for r in self.rows("tool_refused")))
        self.assertFalse(any(u.startswith(SEARCH_URL) for u in self.web.calls))

    def test_agent_block_tier_is_refused(self):
        self.assertEqual(self.use("web_search", {"query": BLOCK[0]})["why"], "private_query")


del FollowSearchResults  # its own tests run in test_v1120_s1


if __name__ == "__main__":
    unittest.main()
