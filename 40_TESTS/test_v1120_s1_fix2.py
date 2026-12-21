"""v1.1.20 session 1 fix round 2: the privacy check depends on who wrote the query (D100r1), plus the
Codex re-audit findings (60_AUDIT/AUDIT_20261113_v1120_s1_fix.md).

CJ-AUTHORED (origin cj_typed: the Research Desk fields, a /research CJ typed in chat): sent as typed;
only accidental secrets are blocked; no CONFIRM tier; mail taint does not apply.
AI-AUTHORED (ai_chat, agent, watchlist, pilot): full D100 tiers. Unattended origins refuse CONFIRM.
Origin is decided by the code path, never by model text or a request field.
Every name, address and number here is synthetic. All transports are fakes.
"""
import ast
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import forbid_network_and_spawn, temp_home  # noqa: E402
from jarvis_engine import actionlog, chat, chat_web, db, pilot, query_privacy as qp, research_desk as rd  # noqa: E402
from test_v1120_s1 import SEARCH_URL, ChatTaint, Web, page  # noqa: E402
from test_chat_gmail import ChatGmailCase  # noqa: E402

SRC = Path(__file__).resolve().parent.parent / "20_SRC"
CONTACTS = ["Bill", "Mark", "Robert Examplesen", "Jane Doerling"]  # synthetic

# ---------------------------------------------------------------- AI-authored tiers
AI_BLOCK = [
    "Find shops near my home at 123 Main Street, Albany",
    "email cj@example.com",
    "call 212 555 0100 back",
    "token=secretvalue",
    "card 4111 1111 1111 1111 declined",
    "account number 12345678 balance",
    "IBAN GB82WEST12345698765432",
    "I live at 45 St James Street",
    "my home at 77 elm st",
    "my home at 350 Second Avenue",     # advisor review: unit words ("second", "bay") must not hide a street
    "I live at 22 Bay Street",
]
AI_CONFIRM = [
    "Jane Doerling diabetes Albany",          # the re-audit HIGH 1 reproduction: not a saved contact
    "Donald Exampleton lawsuit settlement",   # a name-like pair (common given name) with legal context
    "Mark diabetes appointment",              # a one-word saved contact with health context (with CONTACTS)
    "shops near 123 Main Street, Albany",     # a bare street address
    "2026 Elm Street",                        # a year-like house number that ends the phrase
    "2026 Elm Street, Albany",
    "1600 Pennsylvania Avenue history",
    "shops near 45 Day Street, Albany",       # advisor review: unit words must not hide a street
    "500 Bathurst Street",
    "my wife's diabetes medication side effects",  # reading (1): first person with health/family
]
TITLE_CASE_ALLOW = [  # the re-audit LOW: ordinary title-case product/news/how-to queries
    "2026 Honda Civic Road Test",
    "PlayStation 5 Pro Drive Upgrade",
    "Windows 11 Start Menu Settings",
    "iPhone 17 Pro Max Review",
    "Best Cordless Drill For Home Use",
    "How To Replace A Car Battery",
    "5 Best Road Bikes Under 1000",
    "Top 10 Places To Visit In Maine",
    "Apple Earnings Call Highlights",
    "Federal Reserve Interest Rate Decision",
    "Super Bowl 2027 Halftime Show",
    "NASA Artemis Launch Schedule",
    "How To Make Cold Brew Coffee",
    "Raspberry Pi 5 Case Guide",
    "Formula 1 Grand Prix Circuit Guide",
    "Tesla Model 3 Highway Range Test",
    "Best Budget Laptop For College Students",
    "Kitchen Faucet Installation Step By Step",
    "Galaxy S26 Ultra Camera Test",
    "How Do I Reset My Router",
    "Stock Market News Today",
    "Mark Twain Quotes About Life",
    # advisor review: given names that are also places, with private-context words
    "Austin Texas mortgage rates",
    "Virginia Beach divorce lawyer",
    "Madison Wisconsin income tax",
    "Charlotte North Carolina doctor",
    "Jordan River Utah lawsuit",
]

# ---------------------------------------------------------------- CJ-typed tiers
CJ_BLOCK = [
    "token=secretvalue",
    "password=Hunter2!long",
    "card 4111 1111 1111 1111 declined",
    "account number 12345678 balance",
    "routing 021000021",
    "IBAN GB82WEST12345698765432",
    "ssn 123-45-6789",                        # reading (3)
]
CJ_SEND = [q for q in AI_BLOCK + AI_CONFIRM if q not in CJ_BLOCK] + TITLE_CASE_ALLOW


class Tiers(unittest.TestCase):
    def test_ai_authored(self):
        for names in ((), CONTACTS):
            with self.subTest(names=bool(names)):
                for q in AI_BLOCK:
                    self.assertEqual(qp.classify(q, names, authored="ai")[0], qp.BLOCK, q)
                for q in AI_CONFIRM:
                    if q.startswith("Mark ") and not names:
                        continue
                    self.assertEqual(qp.classify(q, names, authored="ai")[0], qp.CONFIRM, q)
                for q in TITLE_CASE_ALLOW:
                    self.assertEqual(qp.classify(q, names, authored="ai"), (qp.ALLOW, None), q)

    def test_cj_typed(self):
        for names in ((), CONTACTS):
            for q in CJ_BLOCK:
                self.assertEqual(qp.classify(q, names, authored="cj")[0], qp.BLOCK, q)
            for q in CJ_SEND:
                self.assertEqual(qp.classify(q, names, authored="cj"), (qp.ALLOW, None), q)

    def test_authorship_is_required(self):
        with self.assertRaises(TypeError):
            qp.classify("python asyncio tutorial")
        with self.assertRaises(ValueError):
            qp.classify("python asyncio tutorial", authored="model")

    def test_name_needs_private_context(self):  # reading (2)
        self.assertEqual(qp.classify("Robert Examplesen new job", CONTACTS, authored="ai"), (qp.ALLOW, None))
        self.assertEqual(qp.classify("Robert Examplesen divorce", CONTACTS, authored="ai")[0], qp.CONFIRM)
        self.assertEqual(qp.classify("Mark Twain quotes", CONTACTS, authored="ai"), (qp.ALLOW, None))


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

    def view(self):
        from jarvis_gui.runtime import RuntimeView
        v = RuntimeView(self.home, self.base, self.vols)
        self.addCleanup(v.close)
        return v


class Guard(_Db):
    def test_origins(self):
        self.assertEqual(qp.ORIGINS, frozenset({"cj_typed", "ai_chat", "agent", "watchlist", "pilot"}))
        self.assertEqual(qp.UNATTENDED, frozenset({"agent", "watchlist", "pilot"}))
        for old in ("chat_tool", "chat_research", "desk_search", "desk_report"):
            with self.assertRaises(ValueError):
                rd.guard(self.conn, "python asyncio tutorial", origin=old)

    def test_cj_typed_sends_confirm_tier_and_ignores_mail_taint_but_blocks_secrets(self):
        chat_web.mark(self.conn, "mail")
        for q in ("Jane Doerling diabetes Albany", "shops near my home at 123 Main Street, Albany"):
            self.assertEqual(rd.guard(self.conn, q, origin="cj_typed"), q)
        with self.assertRaises(rd.ResearchUnavailable) as ex:
            rd.guard(self.conn, "card 4111 1111 1111 1111 declined", origin="cj_typed")
        self.assertEqual(ex.exception.code, "private_query")
        with self.assertRaises(ValueError):  # CJ-typed text has no approval tier to pass
            rd.guard(self.conn, "x", origin="cj_typed", approved="x")

    def test_ai_chat_reads_mail_taint_and_confirms(self):
        with self.assertRaises(rd.ResearchUnavailable) as ex:
            rd.guard(self.conn, "Jane Doerling diabetes Albany", origin="ai_chat")
        self.assertEqual(ex.exception.code, "needs_confirmation")
        chat_web.mark(self.conn, "mail")
        with self.assertRaises(rd.ResearchUnavailable) as ex:
            rd.guard(self.conn, "python asyncio tutorial", origin="ai_chat")
        self.assertEqual(ex.exception.code, "private_text_in_conversation")

    def test_unattended_origins_refuse_confirm_even_when_approved(self):
        for origin in ("agent", "watchlist", "pilot"):
            with self.assertRaises(rd.ResearchUnavailable) as ex:
                rd.guard(self.conn, "Jane Doerling diabetes Albany", origin=origin,
                         approved="Jane Doerling diabetes Albany")
            self.assertEqual(ex.exception.code, "needs_confirmation_unattended")


class HighOne(ChatTaint):
    """Re-audit HIGH 1: 'Jane Doerling diabetes Albany' composed by the chat model = CONFIRM."""

    def test_reaudit_reproduction_model_composed_query_asks(self):
        turn = {}
        out = chat_web.run(self.conn, self.core, "web_search", {"query": "Jane Doerling diabetes Albany"}, ["hi"],
                           turn=turn)
        self.assertEqual(out["why"], "needs_confirmation")
        self.assertEqual(turn["card"], {"kind": "web_query", "query": "Jane Doerling diabetes Albany"})
        self.assertEqual(self.web.calls, [])

    def test_model_cannot_claim_cj_authorship_through_tool_args(self):
        q = "Jane Doerling diabetes Albany"
        for args in ({"query": q, "origin": "cj_typed"}, {"query": q, "authored": "cj"}, {"query": q, "cj_typed": True}):
            out = chat_web.run(self.conn, self.core, "web_search", args, ["hi"], turn={})
            self.assertEqual(out["why"], "needs_confirmation")
        self.assertEqual(self.web.calls, [])


class Desk(_Db):
    """CJ's own Research Desk fields: cj_typed. Re-audit HIGH 2 (requester-asserted confirm_query) is moot."""

    def fake(self):
        sent = []
        reply = (200, {"content-type": "application/json"}, json.dumps({"results": []}).encode())
        return sent, patch.object(rd, "_request", side_effect=lambda *a, **k: (sent.append(a[0]), reply)[1])

    def test_desk_sends_what_cj_typed_with_no_card(self):
        v = self.view()
        sent, p = self.fake()
        chat_web.mark(self.conn, "mail")  # the Desk is outside chat taint
        with p:
            out = v.research_desk({"action": "search", "values": {"question": "Jane Doerling diabetes Albany"}})
            self.assertNotIn("needs_confirmation", out)
            v.research_desk({"action": "report", "values": {"question": "my wife's diabetes medication side effects"}})
        self.assertEqual(len(sent), 2)
        self.assertIn("q=Jane+Doerling+diabetes+Albany", sent[0])

    def test_desk_refuses_confirm_query_and_any_origin_field(self):
        from jarvis_gui.runtime import RuntimeRefused
        v = self.view()
        sent, p = self.fake()
        with p:
            for extra in ({"confirm_query": "x"}, {"origin": "cj_typed"}, {"origin": "agent"}, {"approved": "x"}):
                for action in ("search", "report"):
                    with self.subTest(extra=extra, action=action), self.assertRaises(RuntimeRefused) as ex:
                        v.research_desk({"action": action, "values": dict({"question": "python"}, **extra)})
                    self.assertEqual(ex.exception.code, 400)
        self.assertEqual(sent, [])

    def test_desk_still_blocks_accidental_secrets(self):
        from jarvis_gui.runtime import RuntimeRefused
        v = self.view()
        sent, p = self.fake()
        with p:
            for q in CJ_BLOCK:
                with self.subTest(q=q), self.assertRaises(RuntimeRefused):
                    v.research_desk({"action": "search", "values": {"question": q}})
        self.assertEqual(sent, [])

    def test_desk_page_has_no_approval_card(self):
        js = (SRC / "jarvis_gui/static/research-desk.js").read_text(encoding="utf-8")
        self.assertNotIn("confirm_query", js)
        self.assertNotIn("needs_confirmation", js)


class ChatResearch(ChatGmailCase):
    """/research: CJ-typed is sent as typed; the model's card queues an ai_chat /research with an approval."""

    def setUp(self):
        super().setUp()
        self.sent = []
        reply = (200, {"content-type": "application/json"}, json.dumps({"results": [
            {"title": "R", "url": "https://a.example.org/1", "content": "s"}]}).encode())
        p = patch.object(rd, "_request", side_effect=lambda *a, **k: (self.sent.append(a[0]), reply)[1])
        p.start()
        self.addCleanup(p.stop)

    def go(self, replies=()):
        self.start_core(list(replies))
        rd.configure(self.c.conn, SEARCH_URL)

    def test_cj_typed_research_is_sent_as_typed_even_after_mail(self):
        self.go()
        chat_web.mark(self.c.conn, "mail")
        _, reply = self.ask("/websearch Jane Doerling diabetes Albany")
        self.assertEqual(reply["state"], "done")
        self.assertIsNone(reply["draft"])
        self.assertEqual(len(self.sent), 1)
        _, reply = self.ask("/websearch shops near my home at 123 Main Street, Albany")
        self.assertEqual(len(self.sent), 2)

    def test_cj_typed_research_blocks_secrets(self):
        self.go()
        with self.assertRaises(chat.ChatRefused):  # a card number never even reaches the chat (chat.check)
            chat.send(self.c.conn, self.log, "/websearch card 4111 1111 1111 1111 declined", "cj_gui", origin=None)
        with self.assertRaises(chat.ChatRefused):  # v1.1.39 audit r5: an account number too, before anything is stored
            chat.send(self.c.conn, self.log, "/websearch account number 12345678 balance", "cj_gui", origin=None)
        with self.assertRaises(rd.ResearchUnavailable):  # and the search guard itself still refuses it
            rd.guard(self.c.conn, "account number 12345678 balance", origin="cj_typed")
        self.assertEqual(self.sent, [])
        for text in ("card 4111 1111 1111 1111 declined", "account number 12345678 balance"):
            with self.assertRaises(chat.ChatRefused):  # D159: /research refuses before anything is stored or started
                chat.send(self.c.conn, self.log, "/research " + text, "cj_gui", origin=None)
        self.assertEqual(self.c.conn.execute("SELECT COUNT(*) FROM agent_task").fetchone()[0], 0)
        self.assertEqual(self.sent, [])

    def card(self, q):
        self.go(['TOOL {"tool": "web_search", "args": {"query": "%s"}}' % q, "I asked CJ first."])
        _, reply = self.ask("look that up")
        self.assertEqual(reply["draft"], {"kind": "web_query", "query": q})
        self.assertEqual(self.sent, [])
        return reply

    def queued(self):
        return self.c.conn.execute("SELECT id FROM chat_message WHERE role='user' ORDER BY id DESC LIMIT 1").fetchone()[0]

    def test_model_card_click_sends_once_and_replay_is_refused(self):
        reply = self.card("Jane Doerling diabetes Albany")
        chat.confirm(self.c.conn, self.log, None, reply["id"], "cj_gui")
        self.c.tick()
        self.assertTrue(self.c.settle(20))
        self.assertEqual(len(self.sent), 1)
        with self.assertRaises(chat.ChatRefused):
            chat.confirm(self.c.conn, self.log, None, reply["id"], "cj_gui")
        self.assertEqual(self.c.conn.execute("SELECT COUNT(*) FROM engine_state WHERE key LIKE ? OR key LIKE ?",
                                             (chat.WEB_OK_PREFIX + "%", chat.CJ_TYPED_PREFIX + "%")).fetchone()[0], 0)

    def test_queued_research_from_a_click_is_ai_chat_not_cj_typed(self):
        reply = self.card("Jane Doerling diabetes Albany")
        chat_web.mark(self.c.conn, "mail")
        with self.assertRaises(chat.ChatRefused):  # rechecked at click time
            chat.confirm(self.c.conn, self.log, None, reply["id"], "cj_gui")
        self.assertEqual(self.sent, [])

    def test_mail_after_click_refuses_at_send_time(self):
        reply = self.card("Jane Doerling diabetes Albany")
        chat.confirm(self.c.conn, self.log, None, reply["id"], "cj_gui")
        chat_web.mark(self.c.conn, "mail")  # arrives between the click and the worker
        self.c.tick()
        self.assertTrue(self.c.settle(20))
        self.assertEqual(self.sent, [])
        self.assertIn("Clear the chat", chat.history(self.c.conn)[-1]["text"])

    def test_queued_research_without_its_approval_asks_again(self):
        reply = self.card("Jane Doerling diabetes Albany")
        chat.confirm(self.c.conn, self.log, None, reply["id"], "cj_gui")
        self.c.conn.execute("DELETE FROM engine_state WHERE key LIKE ?", (chat.WEB_OK_PREFIX + "%",))
        self.c.tick()
        self.assertTrue(self.c.settle(20))
        self.assertEqual(self.sent, [])
        self.assertEqual(chat.history(self.c.conn)[-1]["draft"], {"kind": "web_query", "query": "Jane Doerling diabetes Albany"})

    def test_cj_mark_is_written_only_by_send(self):
        self.go()
        ident = chat.send(self.c.conn, self.log, "/websearch python", "cj_gui", origin=None)
        self.assertIsNotNone(chat._state(self.c.conn, chat._cj_typed_key(chat._current_qid(self.c.conn, ident))))
        with self.assertRaises(chat.ChatRefused):
            chat.send(self.c.conn, self.log, "/websearch python", "agent:helper", origin=None)
        with self.assertRaises(chat.ChatRefused):
            chat.send(self.c.conn, self.log, "/research python", "agent:helper", origin=None)
        self.assertEqual(self.c.conn.execute("SELECT COUNT(*) FROM agent_task").fetchone()[0], 0)
        chat.clear(self.c.conn, self.log, "cj_gui")
        self.assertEqual(self.c.conn.execute("SELECT COUNT(*) FROM engine_state WHERE key LIKE ?",
                                             (chat.CJ_TYPED_PREFIX + "%",)).fetchone()[0], 0)


class AgentAndPilot(_Db):
    def pilot_source(self):
        log = actionlog.ActionLog(self.conn, ["jarvis"])
        pilot.configure(self.conn, log, dict(pilot.DEFAULT, enabled=True, access_reviewed=True,
                                             endpoint="https://search.example/search", candidate_domains=[]), "cj_gui")
        calls = []

        def get(url, host):
            calls.append(url)
            if url.endswith("/robots.txt"):
                return 404, {}, b"", False
            return 200, {"content-type": "application/json"}, b'{"results": []}', False
        return pilot.Source(self.conn, transport=get, clock=lambda: 1000), calls

    def test_reaudit_medium_reproduction_pilot_address_is_refused_before_any_request(self):
        from jarvis_services.prospecting.sources import SourceError
        source, calls = self.pilot_source()
        with self.assertRaises(SourceError) as ex:
            source.search("123 Main Street, Albany", "shops")
        self.assertEqual(ex.exception.code, "needs_confirmation_unattended")
        with self.assertRaises(SourceError) as ex:
            source.search("Albany", "shops 212 555 0100")
        self.assertEqual(ex.exception.code, "private_query")
        self.assertEqual(calls, [])
        self.assertEqual(source.search("Queens, New York", "Independent plumbers"), [])
        self.assertIn("q=Independent+plumbers+Queens%2C+New+York", calls[-1])


from test_v1120_s1 import FollowSearchResults  # noqa: E402


class AgentOrigin(FollowSearchResults):
    """The real agent tool path: args cannot choose the origin (advisor review: the earlier fake-Ctx test
    could pass without reaching research_desk)."""

    def test_agent_args_cannot_choose_origin(self):
        seen = []
        real = rd.web_search
        with patch.object(rd, "web_search", side_effect=lambda conn, q, **kw: (seen.append(kw["origin"]), real(conn, q, **kw))[1]):
            out = self.use("web_search", {"query": "Jane Doerling diabetes Albany", "origin": "cj_typed"})
            self.assertFalse(out["ok"])
            self.assertEqual(out["why"], "needs_confirmation_unattended")
            self.assertFalse(any(u.startswith(SEARCH_URL) for u in self.web.calls))
            out = self.use("web_search", {"query": "public rates", "origin": "cj_typed", "authored": "cj"})
        self.assertEqual(seen, ["agent", "agent"])


del FollowSearchResults  # its own tests run in test_v1120_s1


# ---------------------------------------------------------------- EveryCaller: one detector, an inventory pin
OLD_PILOT_SEARCH = """
def search(self,area,category):
    s=settings(self.conn)
    body,headers=self.get(s['endpoint']+'?'+urlencode({'q':category+' '+area,'format':'json','safesearch':'1'}))
"""  # pilot.py:103-109 at 450ff8e (re-audit MEDIUM), the construction the old pin missed


def search_sites(source):
    """Every place a source file may build a search URL or call a search transport:
    {(enclosing function, kind)}. kinds: encode (urlencode/quote/quote_plus), q_key (a dict key or
    keyword named q), q_str (a string holding ?q=, &q= or /search?), transport (_request_local or
    searxng_local.transport)."""
    tree = ast.parse(source)
    out = set()

    def visit(node, func):
        for child in ast.iter_child_nodes(node):
            f = child.name if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) else func
            if isinstance(child, ast.Call):
                name = getattr(child.func, "attr", None) or getattr(child.func, "id", None)
                if name in ("urlencode", "quote", "quote_plus"):
                    out.add((f, "encode"))
                if name == "_request_local" or (name == "transport" and isinstance(child.func, ast.Attribute)
                                                and getattr(child.func.value, "id", None) == "searxng_local"):
                    out.add((f, "transport"))
                if any(k.arg == "q" for k in child.keywords):
                    out.add((f, "q_key"))
            if isinstance(child, ast.Dict) and any(isinstance(k, ast.Constant) and k.value == "q" for k in child.keys):
                out.add((f, "q_key"))
            if isinstance(child, ast.Constant) and isinstance(child.value, str) and \
                    any(s in child.value for s in ("?q=", "&q=", "/search?")):
                out.add((f, "q_str"))
            visit(child, f)
    visit(tree, "<module>")
    return out


class EveryCaller(unittest.TestCase):
    def test_detector_finds_the_old_pilot_construction(self):
        self.assertEqual(search_sites(OLD_PILOT_SEARCH), {("search", "encode"), ("search", "q_key")})
        self.assertEqual(search_sites('def f():\n    return "https://x.example/search?q=" + q\n'), {("f", "q_str")})
        self.assertEqual(search_sites("def f():\n    return dict(q=1)\n"), {("f", "q_key")})

    def test_pilot_no_longer_builds_a_search_url(self):
        self.assertEqual(search_sites((SRC / "jarvis_engine/pilot.py").read_text(encoding="utf-8")), set())

    def test_inventory_outside_research_desk_is_pinned(self):
        found = set()
        for path in SRC.rglob("*.py"):
            rel = path.relative_to(SRC).as_posix()
            if rel.startswith("psutil/") or rel == "jarvis_engine/research_desk.py":
                continue
            for func, kind in search_sites(path.read_text(encoding="utf-8")):
                found.add((rel, func, kind))
        self.assertEqual(found, PINNED_SITES)

    def test_every_guarded_call_names_a_constant_origin_and_cj_typed_only_from_cj_paths(self):
        found = set()
        for path in SRC.rglob("*.py"):
            rel = path.relative_to(SRC).as_posix()
            if rel.startswith("psutil/"):
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for fn in ast.walk(tree):
                if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                for node in ast.walk(fn):
                    if not isinstance(node, ast.Call):
                        continue
                    name = getattr(node.func, "attr", None) or getattr(node.func, "id", None)
                    if name not in ("guard", "web_search", "create_report", "search_url"):
                        continue
                    if any(k.arg is None for k in node.keywords):  # **kwargs would hide the origin
                        found.add((rel, fn.name, name, "**kwargs"))
                        continue
                    kw = {k.arg: k.value for k in node.keywords}
                    if "origin" not in kw:
                        continue  # not a search call (an unrelated function of the same name)
                    o = kw["origin"]
                    if rel == "jarvis_engine/research_desk.py" and isinstance(o, ast.Name) and o.id == "origin":
                        continue  # passes its own caller's origin through
                    found.add((rel, fn.name, name, o.value if isinstance(o, ast.Constant) else None))
        self.assertEqual(found, PINNED_CALLS)
        cj = {(r, f) for r, f, _, o in found if o == "cj_typed"}
        # v1.1.31 (D144 / D145): cited_research.start refuses any actor but CJ (control.CJ_ACTORS) before its guard
        self.assertEqual(cj, {("jarvis_gui/runtime.py", "research_desk"), ("jarvis_engine/chat.py", "answer"),
                              ("jarvis_engine/chat.py", "_research_send"),  # D159: after send()'s own CJ-only check
                              ("jarvis_engine/cited_research.py", "start")})

    def test_the_cj_mark_is_minted_only_from_the_authenticated_chat_send(self):
        """chat.send writes the cj_typed mark; its only production caller is CJ's /api/chat send handler."""
        sites = set()
        for path in SRC.rglob("*.py"):
            rel = path.relative_to(SRC).as_posix()
            if rel.startswith("psutil/"):
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for fn in ast.walk(tree):
                if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                for node in ast.walk(fn):
                    if isinstance(node, ast.Call):
                        f = node.func
                        direct = rel == "jarvis_engine/chat.py" and isinstance(f, ast.Name) and f.id == "send"
                        via = isinstance(f, ast.Attribute) and f.attr == "send" and getattr(f.value, "id", None) == "chat"
                        if direct or via:
                            sites.add((rel, fn.name))
                    if isinstance(node, ast.Constant) and node.value == "chat:cjtyped:" and rel != "jarvis_engine/chat.py":
                        sites.add((rel, "mark-literal"))
        self.assertEqual(sites, {("jarvis_gui/runtime.py", "chat_action")})
        src = (SRC / "jarvis_engine/chat.py").read_text(encoding="utf-8")
        self.assertEqual(src.count("_cj_typed_key(_current_qid("), 1)  # one writer, inside send()


# Reviewed 2026-11-13 (log row G-pins). None reaches a web search provider: Google OAuth/token/revoke
# forms, Gmail and Calendar API paths and their "q" (a search of CJ's own mailbox or calendar at Google,
# not a public search), and the ntfy acknowledgement poll. A new site fails here until it is reviewed.
PINNED_SITES = {
    ("jarvis_engine/accounts.py", "begin", "encode"),
    ("jarvis_engine/channels.py", "poll_acks", "encode"),
    ("jarvis_engine/gmail_api_transport.py", "prepare_desktop_oauth", "encode"),
    ("jarvis_engine/gmail_api_transport.py", "list_recent", "q_key"),
    ("jarvis_engine/gmail_oauth.py", "_post_form", "encode"),
    ("jarvis_engine/gmail_oauth.py", "_request_locked", "encode"),
    ("jarvis_engine/gmail_oauth.py", "delete_draft", "encode"),
    ("jarvis_engine/gmail_oauth.py", "get", "encode"),
    ("jarvis_engine/gmail_oauth.py", "get_body_text", "encode"),
    ("jarvis_engine/gmail_oauth.py", "get_detail", "encode"),
    ("jarvis_engine/gmail_oauth.py", "get_thread", "encode"),
    ("jarvis_engine/gmail_oauth.py", "list_recent_with_progress", "q_key"),
    ("jarvis_engine/gmail_oauth.py", "modify", "encode"),
    ("jarvis_engine/gmail_oauth.py", "revoke_google_token", "encode"),
    ("jarvis_engine/gmail_oauth.py", "search_ids", "q_key"),
    ("jarvis_engine/gmail_oauth.py", "trash", "encode"),
    ("jarvis_engine/gmail_oauth.py", "untrash", "encode"),
    ("jarvis_engine/google_calendar.py", "_request", "encode"),
    ("jarvis_engine/google_calendar.py", "delete", "encode"),
    ("jarvis_engine/google_calendar.py", "events", "encode"),
    ("jarvis_engine/google_calendar.py", "get_event", "encode"),
    ("jarvis_engine/google_calendar.py", "insert", "encode"),
    ("jarvis_engine/google_calendar.py", "patch", "encode"),
    ("jarvis_engine/google_calendar.py", "search", "q_key"),
}
# Every guarded search call, with its constant origin. cj_typed appears only in CJ's own typed paths.
PINNED_CALLS = {
    ("jarvis_engine/agent_tools.py", "web_search", "web_search", "agent"),
    # v1.1.29 (D140): Research Desk's Quick/Deep start checks CJ's question by the rules its unattended searches meet
    ("jarvis_engine/cited_research.py", "start", "guard", "cj_typed"),  # v1.1.31 (D144/D145): the Desk start is CJ-only
    ("jarvis_engine/chat_web.py", "run", "web_search", "ai_chat"),
    ("jarvis_engine/chat.py", "answer", "guard", "cj_typed"),
    ("jarvis_engine/chat.py", "answer", "create_report", "cj_typed"),
    ("jarvis_engine/chat.py", "answer", "guard", "ai_chat"),
    ("jarvis_engine/chat.py", "answer", "create_report", "ai_chat"),
    ("jarvis_engine/chat.py", "_confirm_web_query", "guard", "ai_chat"),
    ("jarvis_engine/chat.py", "_research_send", "guard", "cj_typed"),  # D159: CJ's typed /research, as cited_research.start
    ("jarvis_engine/pilot.py", "search", "search_url", "pilot"),
    ("jarvis_engine/research_desk.py", "add_watchlist", "guard", "watchlist"),
    ("jarvis_engine/research_desk.py", "set_watchlist", "guard", "watchlist"),
    ("jarvis_engine/research_desk.py", "run_due_watchlist", "create_report", "watchlist"),
    ("jarvis_gui/runtime.py", "research_desk", "web_search", "cj_typed"),
    ("jarvis_gui/runtime.py", "research_desk", "create_report", "cj_typed"),
}


if __name__ == "__main__":
    unittest.main()
