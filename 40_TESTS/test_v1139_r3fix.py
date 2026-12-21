"""v1.1.39 audit r3: the last check before a Gmail change reads every stop in ONE write transaction, so a switch-off, rule removal
or pause either commits first (and is seen) or commits after the change was authorized. Nothing is half-read. A research question that repeats a saved memory fact is private: never
searched as typed, and only the Claude subscription or the local model sees it (memory is never sent to Groq)."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_d159_rule_runner as rr  # noqa: E402
import test_v1129c_private_research as pr  # noqa: E402


class OneDecision(rr.Base):
    def test_the_last_check_is_one_write_transaction_closed_before_gmail_is_called(self):
        self.rule("from @school.edu skip the inbox")
        self.mail("m1")
        during, at_gmail = [], []
        real_gate, real_ok, real_modify = self.r.gate, self.r._still_ok, self.t.modify

        def gate(conn, *a, **k):
            during.append(("gate", conn.in_transaction))
            return real_gate(conn, *a, **k)

        def ok(conn, *a, **k):
            during.append(("ok", conn.in_transaction))
            return real_ok(conn, *a, **k)

        def modify(*a, **k):
            at_gmail.append(self.conn.in_transaction)
            return real_modify(*a, **k)
        self.t.modify = modify
        with mock.patch.object(self.r, "gate", gate), mock.patch.object(self.r, "_still_ok", ok):
            rep = self.go(["m1"])
        self.assertEqual([m["id"] for m in rep["moved"]], ["m1"])
        self.assertEqual(during[-2:], [("gate", True), ("ok", True)])
        self.assertEqual(at_gmail, [False])  # no database lock is held over the network call


class MemoryQuestion(pr.PrivateBase):
    Q = "Where do people buy purple marmalade teapots?"

    def fact(self, text):
        self.conn.execute("INSERT INTO memory_fact (proposed_text, text, source, proposer, status, decision, digest, created, "
                          "valid_from, decided_by, decided_ts) VALUES (?, ?, 'cj', 'x', 'accepted', 'add', 'd', 1, 1, 'cj_gui', 1)",
                          (text, text))

    def test_a_question_that_repeats_a_fact_is_private_and_never_reaches_groq_or_search(self):
        self.fact("I collect purple marmalade teapots")
        self.work(self.queue("Quick research: " + self.Q))
        self.assert_only({"claude", "ollama"})
        self.assertNotIn(self.Q, self.web.searches)
        self.assertEqual(self.cr.route_record(self.conn, self.tid)["reason"], "memory_fact")

    def test_groq_is_not_the_fallback(self):
        self.fact("I collect purple marmalade teapots")
        pr.subscription_lanes.set_cap(self.conn, self.log, "claude", 0, "cj_cli")
        self.work(self.queue("Quick research: " + self.Q))
        self.assert_only({"ollama"})

    def test_a_question_that_repeats_no_fact_is_still_public(self):
        self.fact("I collect copper lanterns")
        self.work(self.queue("Quick research: " + self.Q))
        self.assertIsNone(self.cr.route_record(self.conn, self.tid))
        self.assertIn(self.Q, self.web.searches)


if __name__ == "__main__":
    unittest.main()
