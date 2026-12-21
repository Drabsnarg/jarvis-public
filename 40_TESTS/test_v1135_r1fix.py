"""v1.1.35 fix round 1 (D152): 60_AUDIT/AUDIT_20261202_v1135_r1.md HIGH - `public_web` was accepted from any wrapper caller.

The audit reproduced it offline: admit_detail(origin "agent", mail_tainted False, "My phone is 212-555-0101") refused
(privacy_phone) normally and admitted it with public_web=[prompt]. Fix: the exemption is bound to trusted provenance at
the boundary.
1. Only cited_research registers excerpt entries (public_web_token): each entry's text must be a passage of a page THIS
   PUBLIC run fetched (run.texts, read through the web_fetch grant); a private run registers nothing. The model call
   carries an opaque one-call token, never text; the token is dropped after the call.
2. subscription_lanes.admit_detail accepts only a registered token; a text list, an unknown or a used token is refused
   (`public_web_mismatch`), never exempted.
3. wrapper forwards the token only when the calling code path (trace.derive_caller, read from the frame, never passed in)
   is cited_research's research answer (`jarvis_engine.cited_research.ask`); any other caller's token is dropped, so its
   prompt gets the full privacy tiers.
Real wrapper with fake adapters (test_v1129c_private_research); no network.
"""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v1135_route as rt  # noqa: E402
from jarvis_engine import agents, cited_research as cr, subscription_lanes, wrapper  # noqa: E402

PHONE_PROMPT = "My phone is 212-555-0101"  # the audit's reproduction
PAGE = "Our team helps parents keep their children safe: we explain spam folder retention for every family."


def fake_run(private=False, texts=None):
    return SimpleNamespace(route=cr.Route(private), texts={1: PAGE} if texts is None else texts)


def entry(text):
    return "[E1] (source 1: Families | families.example.org/spam-safety)\n" + text


class Boundary(rt.Base):
    def admit(self, prompt, public_web):
        return subscription_lanes.admit_detail(self.conn, "claude", prompt, "RESEARCH ANSWER.", "agent", False,
                                               public_web=public_web)

    def test_the_audits_reproduction_is_refused(self):  # RED: (None, None)
        self.assertEqual(self.admit(PHONE_PROMPT, [PHONE_PROMPT]), ("refused_privacy", "public_web_mismatch"))

    def test_a_text_list_or_an_unknown_token_is_never_an_exemption(self):  # RED
        for forged in ([PHONE_PROMPT], (PHONE_PROMPT,), "0" * 32, "not-a-token", 7):
            with self.subTest(forged=forged):
                self.assertEqual(self.admit(PHONE_PROMPT, forged)[0], "refused_privacy")

    def test_only_a_passage_of_a_page_this_public_run_fetched_is_registered(self):  # RED: no public_web_token
        run = fake_run()
        good = entry(PAGE[:60])
        self.assertIsNotNone(cr.public_web_token(run, [(1, PAGE[:60])], [good]))
        self.assertIsNone(cr.public_web_token(run, [(1, PHONE_PROMPT)], [entry(PHONE_PROMPT)]), "not on the page")
        self.assertIsNone(cr.public_web_token(run, [(2, PAGE[:60])], [good]), "a page the run never fetched")
        self.assertIsNone(cr.public_web_token(run, [(1, PAGE[:60])], [entry(PAGE[:60]) + " " + PHONE_PROMPT]),
                          "an entry may not carry more than its passage")
        self.assertIsNone(cr.public_web_token(fake_run(private=True), [(1, PAGE[:60])], [good]), "never in a private run")

    def test_a_registered_token_is_honoured_by_admission_and_used_once(self):
        run = fake_run()
        e = entry(PAGE[:70])
        token = cr.public_web_token(run, [(1, PAGE[:70])], [e])
        self.assertEqual(self.admit("Question: Q\nExcerpts:\n\n" + e, token), (None, None))
        cr.drop_public_web(token)
        self.assertEqual(self.admit("Question: Q\nExcerpts:\n\n" + e, token), ("refused_privacy", "public_web_mismatch"))

    def test_another_callers_token_is_dropped_by_the_wrapper(self):  # RED: the wrapper forwarded it
        run = fake_run(texts={1: PAGE + " Call 212-555-0101 today."})
        passage = "Call 212-555-0101 today."
        token = cr.public_web_token(run, [(1, passage)], [entry(passage)])
        self.assertIsNotNone(token)
        res = self.ask(mode="claude_first", prompt="Question: Q\nExcerpts:\n\n" + entry(passage), public_web=token)
        self.assertEqual(res.provider, "groq", "this test is not the research answer: full privacy tiers")
        row = self.conn.execute("SELECT route_reason FROM call_log WHERE provider='claude' AND attempt_no=0").fetchone()
        self.assertEqual(row[0], "privacy_phone")

    def test_a_forged_text_list_through_the_wrapper_never_reaches_claude(self):  # RED: claude answered
        res = self.ask(mode="claude_first", prompt=PHONE_PROMPT, public_web=[PHONE_PROMPT])
        self.assertTrue(res.ok)
        self.assertNotEqual(res.provider, "claude")

    def test_a_public_research_run_still_answers_on_claude_and_leaves_no_token(self):
        self.run_public(rt.FAMILY_URL)
        self.assertEqual({a["provider"] for a in self.answers()}, {"claude"})
        self.assertEqual(cr.public_web_count(), 0, "every token was dropped after its call")

    def ask(self, public_web=None, **kw):
        if public_web is None:
            return super().ask(**kw)
        eng = self.core.models_engine
        return wrapper.call("agents_public", kw.get("prompt", "x"), agent=eng.cfg.root_agent, purpose=agents.PURPOSE,
                            engine=eng, mode=kw.get("mode"), origin="agent", mail_tainted=False,
                            role=agents.AGENT_ROLE, public_web=public_web)


class Caller(unittest.TestCase):
    def test_the_one_trusted_caller_is_the_research_answer(self):
        self.assertEqual(wrapper.PUBLIC_WEB_CALLER, "jarvis_engine.cited_research.ask")
        self.assertIn("PUBLIC_WEB_CALLER", (rt.REPO / "20_SRC/jarvis_engine/wrapper.py").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
