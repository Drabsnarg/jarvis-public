"""v1.1.35 (D152 item 3; CJ's D151 answer): a claim the support check never reached is SHOWN, marked "unchecked".

Before: a claim whose quote was found on its page but whose local support check could not run (the run's AI-call cap,
a blank / unreadable answer twice, a refused check) was removed and listed as "support could not be checked". Now it
stays in its section, after the verified claims, marked unchecked; it is not counted as verified (check.verified and the
pass rate count verified claims only; check.unchecked counts these); its citation says verified false; the older readers'
`sourced_facts` keep verified claims only. A claim the check answered "does not support" is still removed, and a claim
whose quote is not on its page is still removed. Fakes only (test_v1129b_research); no network.
"""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v1129b_research as tb  # noqa: E402

REPO = Path(__file__).resolve().parents[1]


class Unchecked(tb.Base):
    def run_capped(self, verdict=lambda p: True, claims=None):
        with mock.patch.dict(self.cr.MODES["quick"], ai_calls=3):  # plan + answer + ONE check
            return self.research(question=tb.QUESTION, model=tb.SupportModel(
                claims=claims or [(tb.WRONG, tb.WRONG_QUOTE, {}), (tb.RIGHT, tb.RIGHT_QUOTE, {})], verdict=verdict))

    def claims(self, rep):
        return [c for s in rep["sections"] for c in s["claims"]]

    def test_a_claim_the_check_never_reached_is_shown_marked_unchecked(self):  # RED: removed as support_not_checked
        self.run_capped()
        rep = self.report()
        self.assertEqual(rep["unsupported"], [], "nothing is removed for a check that never ran")
        shown = {c["text"]: c.get("unchecked", False) for c in self.claims(rep)}
        self.assertEqual(shown, {tb.WRONG: False, tb.RIGHT: True})
        self.assertIn(tb.RIGHT, rep["answer"])

    def test_unchecked_claims_are_not_counted_as_verified(self):  # RED
        self.run_capped()
        chk = self.report()["check"]
        self.assertEqual((chk["claims"], chk["verified"], chk["unchecked"], chk["unsupported"]), (2, 1, 1, 0))
        self.assertAlmostEqual(chk["pass_rate"], 0.5)

    def test_verified_claims_come_first(self):  # RED
        # the FIRST claim is the one left unchecked (its check is unreadable twice), the second is verified
        self.research(question=tb.QUESTION, model=tb.SupportModel(
            claims=[(tb.RIGHT, tb.RIGHT_QUOTE, {}), (tb.WRONG, tb.WRONG_QUOTE, {})],
            verdict=lambda p: "maybe" if "Claim: " + tb.RIGHT in p else True))
        rep = self.report()
        order = [(c["text"], c.get("unchecked", False)) for c in self.claims(rep)]
        self.assertEqual(order, [(tb.WRONG, False), (tb.RIGHT, True)])
        self.assertTrue(rep["answer"].index(tb.WRONG) < rep["answer"].index(tb.RIGHT))

    def test_the_citation_of_an_unchecked_claim_is_not_verified(self):  # RED
        self.run_capped()
        rep = self.report()
        self.assertTrue(any(c.get("unchecked") for c in self.claims(rep)))
        by_n = {c["n"]: c for c in rep["citations"]}
        for claim in self.claims(rep):
            self.assertIs(by_n[claim["citation"]]["verified"], not claim.get("unchecked", False), claim)

    def test_older_readers_get_verified_claims_only(self):  # RED
        self.run_capped()
        facts = [f["claim"] for f in self.report()["sourced_facts"]]
        self.assertEqual(facts, [tb.WRONG])

    def test_a_check_that_answered_no_still_removes_the_claim(self):
        self.research(question=tb.QUESTION, model=tb.SupportModel(
            claims=[(tb.WRONG, tb.WRONG_QUOTE, {}), (tb.RIGHT, tb.RIGHT_QUOTE, {})]))
        rep = self.report()
        self.assertEqual({u["text"]: u["why"] for u in rep["unsupported"]}, {tb.WRONG: "quote_does_not_support_claim"})
        self.assertEqual(rep["check"]["unchecked"], 0)

    def test_an_unreadable_check_twice_leaves_the_claim_unchecked(self):  # RED: removed
        self.research(question=tb.QUESTION, model=tb.SupportModel(
            claims=[(tb.WRONG, tb.WRONG_QUOTE, {}), (tb.RIGHT, tb.RIGHT_QUOTE, {})],
            verdict=lambda p: "maybe" if "Claim: " + tb.RIGHT in p else False))
        rep = self.report()
        self.assertEqual({u["text"]: u["why"] for u in rep["unsupported"]}, {tb.WRONG: "quote_does_not_support_claim"})
        self.assertEqual([(c["text"], c.get("unchecked")) for c in self.claims(rep)], [(tb.RIGHT, True)])
        self.assertEqual(rep["check"]["verified"], 0)
        self.assertEqual(rep["state"], "no_supported_claims", "no claim is verified")

    def test_the_markdown_and_the_desk_mark_unchecked_claims(self):  # RED
        task = self.run_capped()
        text = Path(self.ah.folder("research-helper", "output"), task["result"]).read_text(encoding="utf-8")
        self.assertIn("(unchecked: support could not be checked: ai_calls_cap)", text)
        self.assertIn("1 unchecked", text)
        js = (REPO / "20_SRC/jarvis_gui/static/research-desk.js").read_text(encoding="utf-8")
        self.assertIn("claim.unchecked", js)
        self.assertIn("unchecked", js)
        self.assertIn("research-unchecked", js)


    def test_the_report_wording_names_unchecked_claims(self):  # review finding 8: "every claim ... supports"
        self.run_capped()
        rep = self.report()
        self.assertIn("1 claim(s) marked unchecked", rep["model_inference"])

if __name__ == "__main__":
    unittest.main()
