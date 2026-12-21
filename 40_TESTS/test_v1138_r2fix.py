"""v1.1.38 fix round 2 (60_AUDIT/AUDIT_20261208_v1138_r2.md, two HIGH): the memory search guard must cover EVERY fact CJ
ever approved, not only the current ones inside a 2,000-row window. Before the fix memory_facts.leaks() read only
`status = 'accepted' AND valid_to IS NULL ... LIMIT 2000`, so (1) a CLOSED fact (its text may sit in an earlier chat
answer or transcript) and (2) a current fact older than the 2,000 newest reached the search transport from an AI-authored
query. Prompt retrieval stays current-only. Fakes only: temp data root, a recording transport that must never be called,
no network, no model."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_v1138_memory_privacy import A, ChatBase, accept  # noqa: E402
from jarvis_engine import memory_facts as mf  # noqa: E402
from jarvis_engine import research_desk as rd  # noqa: E402


def refused(case, query, origin="ai_chat"):
    transport = mock.Mock(side_effect=AssertionError("the search transport must not be called"))
    with case.assertRaises(rd.ResearchUnavailable) as ex:
        rd.web_search(case.conn, query, origin=origin, transport=transport)
    case.assertEqual(ex.exception.code, "memory_in_query")
    case.assertEqual(transport.mock_calls, [])


class ClosedFacts(ChatBase):
    def close(self, fid):
        cur = mf.card(self.conn, fid)
        mf.close(self.conn, self.log, fid, cur["digest"], A("memory_write", "cj_gui", str(fid), cur["digest"]))

    def test_a_closed_fact_is_still_a_leak(self):
        fid = accept(self, "orchids")
        self.close(fid)
        self.assertTrue(mf.leaks(self.conn, "orchids care"))
        refused(self, "orchids care")

    def test_a_closed_longer_fact_is_still_a_leak(self):
        fid = accept(self, "My dentist is Dr Smith on Cedar Street")
        self.close(fid)
        self.assertTrue(mf.leaks(self.conn, "dr smith dentist cedar street opening hours"))
        for origin in ("ai_chat", "agent", "watchlist", "pilot"):
            with self.subTest(origin=origin):
                refused(self, "dr smith dentist cedar street opening hours", origin=origin)

    def test_the_old_text_of_an_edited_fact_is_still_a_leak(self):
        fid = accept(self, "orchids")
        cur = mf.card(self.conn, fid)
        mf.edit(self.conn, self.log, fid, cur["digest"], A("memory_write", "cj_gui", str(fid), cur["digest"]), "tulips")
        self.assertTrue(mf.leaks(self.conn, "orchids care"))
        self.assertTrue(mf.leaks(self.conn, "tulips care"))

    def test_a_closed_fact_is_not_retrieved_for_a_prompt(self):
        fid = accept(self, "orchids")
        self.close(fid)
        self.assertEqual(mf.retrieve_for_prompt(self.conn, "orchids care"), ("", []))

    def test_rejected_and_pending_proposals_are_not_memory(self):
        card = mf.propose(self.conn, self.log, "tulips", "chat", "cj_gui")
        self.assertFalse(mf.leaks(self.conn, "tulips care"))
        mf.reject(self.conn, self.log, card["id"], card["digest"], A("memory_write", "cj_gui", str(card["id"]), card["digest"]))
        self.assertFalse(mf.leaks(self.conn, "tulips care"))


class ManyFacts(ChatBase):
    def test_a_current_fact_older_than_2000_newer_ones_is_still_a_leak(self):
        accept(self, "orchids")
        for i in range(2001):
            mf._new_cj_fact(self.conn, self.log, "filler fact number %d" % i, "cj_gui", 1.0 + i, "cj")
        self.assertTrue(mf.leaks(self.conn, "orchids care"))
        refused(self, "orchids care")
        self.assertFalse(mf.leaks(self.conn, "how to repot roses in winter"))


class HardenedMatching(ChatBase):
    """Fix round 2, builder review (before audit r3): forms a search engine reads the same as the fact must be caught."""

    def test_encoded_and_disguised_forms_are_leaks(self):
        accept(self, "orchids")
        for q in ("care%20orchids", "orchids%2520care", "orchids+care", "&#111;rchids care", "ＯＲＣＨＩＤＳ care",
                  "orc­hids care", "orc​hids care", "OrchidsCare", "оrchids care", "orchid care"):
            with self.subTest(q=q):
                self.assertTrue(mf.leaks(self.conn, q))
                refused(self, q)

    def test_any_two_words_of_a_longer_fact_anywhere_are_a_leak(self):
        accept(self, "My dentist is Dr Smith on Cedar Street")
        for q in ("dentist smith reviews", "cedar dentist", "Streets near Cedar"):
            with self.subTest(q=q):
                self.assertTrue(mf.leaks(self.conn, q))
        self.assertFalse(mf.leaks(self.conn, "how do dentists clean teeth"))

    def test_plurals_match_both_ways(self):
        accept(self, "roses")
        self.assertTrue(mf.leaks(self.conn, "rose pruning"))
        accept(self, "city")
        self.assertTrue(mf.leaks(self.conn, "cities guide"))

    def test_an_approved_delete_card_does_not_block_its_cue_words(self):
        fid = accept(self, "I grow orchids at home")
        card = mf.propose(self.conn, self.log, "I no longer grow orchids", "chat", "cj_gui")
        self.assertEqual((card["decision"], card["target_id"]), ("delete", fid))
        mf.approve(self.conn, self.log, card["id"], card["digest"], A("memory_write", "cj_gui", str(card["id"]), card["digest"]))
        self.assertFalse(mf.leaks(self.conn, "why is python 2 no longer supported"))
        self.assertTrue(mf.leaks(self.conn, "grow orchids indoors"))  # the closed target still guards the fact


class ChatSearchAfterMemory(ChatBase):
    def setUp(self):
        super().setUp()
        self.core.agent_fetch = mock.Mock(side_effect=AssertionError("no transport call in these tests"))

    def search(self, query, turn):
        from jarvis_engine import chat_web
        return chat_web.run(self.conn, self.core, "web_search", {"query": query}, ["hi"], turn=turn)

    def test_a_memory_refusal_locks_search_for_the_rest_of_the_answer(self):
        accept(self, "orchids")
        turn = {}
        self.assertEqual(self.search("orchids care", turn)["why"], "memory_in_query")
        self.assertEqual(self.search("tulip care", turn)["why"], "search_locked_this_answer")

    def test_a_fact_split_over_searches_in_a_memory_marked_chat_is_refused(self):
        from jarvis_engine import chat_web
        accept(self, "orchids grow")
        chat_web.mark(self.conn, "memory")
        self.assertNotEqual(self.search("orchids", {})["why"], "memory_in_query")
        self.assertEqual(self.search("grow tips", {})["why"], "memory_in_query")

    def test_a_chat_without_memory_keeps_separate_searches_apart(self):
        accept(self, "orchids grow")
        self.assertNotEqual(self.search("orchids", {})["why"], "memory_in_query")
        self.assertNotEqual(self.search("grow tips", {})["why"], "memory_in_query")

    def test_clear_removes_the_kept_queries(self):
        from jarvis_engine import chat, chat_web
        accept(self, "orchids grow")
        chat_web.mark(self.conn, "memory")
        self.search("orchids", {})
        self.assertIn(chat_web.QUERIES_KEY, chat_web.clear_keys())
        chat.clear(self.conn, self.log, "cj_gui")
        self.assertIsNone(self.conn.execute("SELECT 1 FROM engine_state WHERE key = ?", (chat_web.QUERIES_KEY,)).fetchone())

    def test_a_memory_marked_chat_cannot_fetch_an_address_holding_a_fact(self):
        from jarvis_engine import chat_web
        accept(self, "orchids")
        chat_web.mark(self.conn, "memory")
        url = "https://example.org/orchids-care"
        out = chat_web.run(self.conn, self.core, "web_fetch", {"url": url}, ["see " + url], turn={})
        self.assertEqual(out["why"], "memory_in_query")


if __name__ == "__main__":
    unittest.main()
