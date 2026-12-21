"""v1.1.38 fix round 1 (60_AUDIT/AUDIT_20261207_v1138_r1.md HIGH): an approved fact of ONE content word (or none) must
never pass the memory search guard. Before the fix memory_facts.leaks() needed two matching content words, so an accepted
fact "orchids" reached the search transport as q=orchids from an AI-authored chat query. Fakes only: temp data root, a
recording transport that must never be called, no network, no model."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_v1138_memory_privacy import ChatBase, accept  # noqa: E402
from jarvis_engine import memory_facts as mf  # noqa: E402
from jarvis_engine import research_desk as rd  # noqa: E402


class OneWordFacts(ChatBase):
    def test_a_one_word_fact_is_a_leak_in_any_query_that_holds_it(self):
        accept(self, "orchids")
        self.assertTrue(mf.leaks(self.conn, "orchids"))
        self.assertTrue(mf.leaks(self.conn, "how to repot Orchids in winter"))
        self.assertFalse(mf.leaks(self.conn, "how to repot roses in winter"))

    def test_the_search_desk_refuses_it_before_any_transport_call(self):
        accept(self, "orchids")
        transport = mock.Mock(side_effect=AssertionError("the search transport must not be called"))
        with self.assertRaises(rd.ResearchUnavailable) as ex:
            rd.web_search(self.conn, "orchids", origin="ai_chat", transport=transport)
        self.assertEqual(ex.exception.code, "memory_in_query")
        self.assertEqual(transport.mock_calls, [])

    def test_a_fact_of_stop_words_only_is_matched_as_a_whole(self):
        accept(self, "It is what it is")
        self.assertTrue(mf.leaks(self.conn, "why do people say it is what it is"))
        self.assertFalse(mf.leaks(self.conn, "what time is it in Tokyo"))

    def test_two_word_and_longer_facts_keep_their_rules(self):
        accept(self, "My dentist is Dr Smith on Cedar Street")
        self.assertTrue(mf.leaks(self.conn, "dr smith dentist cedar street opening hours"))
        self.assertFalse(mf.leaks(self.conn, "how do dentists clean teeth"))

    def test_every_ai_authored_origin_is_guarded_not_only_chat(self):
        accept(self, "orchids")
        for origin in ("ai_chat", "agent", "watchlist", "pilot"):
            with self.subTest(origin=origin):
                transport = mock.Mock(side_effect=AssertionError("the search transport must not be called"))
                with self.assertRaises(rd.ResearchUnavailable) as ex:
                    rd.web_search(self.conn, "orchids care", origin=origin, transport=transport)
                self.assertEqual(ex.exception.code, "memory_in_query")
                self.assertEqual(transport.mock_calls, [])

    def test_cj_typed_searches_stay_exempt(self):
        accept(self, "orchids")
        rd.guard(self.conn, "orchids", origin="cj_typed")


if __name__ == "__main__":
    unittest.main()
