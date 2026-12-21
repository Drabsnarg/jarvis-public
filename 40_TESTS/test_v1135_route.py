"""v1.1.35 (D152 items 2): route-reason codes, and the task-627 false positive (test-first).

Phase A (70_LOGS/v1135/v1135_A_627_calls.txt, v1135_A_627_classify.txt): live Deep task 627 (a PUBLIC question) sent 2 of
its 6 plan / answer calls to the local model. In both, the Claude lane was skipped with `refused_class` while the other 4
calls with the same lane, class, brain mode and mail flag went to Claude. The only prompt-dependent refusal on that path is
subscription_lanes.admit -> `refused_privacy` (logged as refused_class): an AI-authored prompt is classified by the
query_privacy tiers, and the answer prompt carries the fetched page excerpts. CJ's question, the section headings, every
source title / address / snippet and every stored quote of task 627 classify ALLOW, so the trigger was in page text
(which rule: HYPOTHESIS, page text is never stored). That is a false positive on PUBLIC web text in a PUBLIC run.

1. Fix (D152 item 2, without weakening D143): a public research run's answer call names its excerpt entries
   (`public_web`); the Claude lane's privacy tiers then read the prompt WITHOUT them (web text of this run's own fetched
   pages is public by provenance); everything else in the prompt is still classified; an accidental secret anywhere still
   refuses; an excerpt that is not in the prompt refuses; a private research call and a mail call ignore `public_web`.
2. Route reason: every provider row a call skips records a fixed reason code (never text) in call_log.route_reason
   (migration 48); the per-call timing view names the provider the call left and why.
Real wrapper with fake adapters (test_v1129c_private_research), the in-memory web; no network, no spawn.
"""
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v1129_research as v129  # noqa: E402
import test_v1129c_private_research as c143  # noqa: E402
import test_v1131_claude_brain as cb  # noqa: E402
from jarvis_engine import agents, db, subscription_lanes, trace, wrapper  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
FAMILY_URL = "https://families.example.org/spam-safety"
# Public web text that the AI-authored tiers read as private: first person + family words (CONFIRM personal_context)
FAMILY = ("<p>Our team helps parents keep their children safe: we explain how the Gmail spam folder retention of thirty "
          "days works for every family account.</p>")
PHONE_URL = "https://support.example.org/spam-help"
PHONE = ("<p>Gmail spam folder retention is thirty days. Questions about spam folder retention? Call 555-867-5309 any "
         "weekday.</p>")
ENTRY = "[E1] (source 1: Families | families.example.org/spam-safety)\n" \
        "Our team helps parents keep their children safe: we explain spam folder retention."


class Base(cb.Base):
    def setUp(self):
        super().setUp()
        self.brain.model = v129.Model()
        agents.edit(self.conn, self.log, self.ah, c143.AGENT, {"model": "claude_first"}, "cj_gui")  # as live (D146)
        for url, page in ((FAMILY_URL, FAMILY), (PHONE_URL, PHONE)):
            v129.PAGES[url] = page
            self.addCleanup(v129.PAGES.pop, url, None)

    def answers(self):
        return [s for s in self.brain.seen if s["system"].startswith("RESEARCH ANSWER.")]

    def run_public(self, url, mode="quick"):
        self.web.results = [url] + v129.RESULTS
        task = self.work(self.queue("%s research: %s" % (mode.capitalize(), c143.PUBLIC_Q)))
        self.assertEqual(task["state"], "done", task)
        return task


class PublicWebText(Base):
    def test_task_627_shape_public_page_text_no_longer_pushes_the_answer_off_claude(self):  # RED: groq answered
        self.run_public(FAMILY_URL)
        answers = self.answers()
        self.assertTrue(answers)
        self.assertTrue(any("their children safe" in a["prompt"] for a in answers), "the page text was in the prompt")
        self.assertEqual({a["provider"] for a in answers}, {"claude"}, answers and [a["provider"] for a in answers])

    def test_a_phone_number_on_a_public_page_is_public_too(self):  # RED: refused_privacy (phone)
        self.run_public(PHONE_URL)
        self.assertEqual({a["provider"] for a in self.answers()}, {"claude"})

    def test_the_research_answer_call_names_its_excerpts_and_the_plan_call_does_not(self):  # RED: no public_web
        seen = []
        real = wrapper.call

        def spy(lane, prompt, **kw):  # r1 fix: the call carries a one-call token; its entries are read while it is live
            from jarvis_engine import cited_research as cr
            seen.append((prompt, dict(kw, public_web=cr.public_web_entries(kw.get("public_web")))))
            return real(lane, prompt, **kw)
        with mock.patch("jarvis_engine.wrapper.call", spy):
            self.run_public(FAMILY_URL)
        answer = [(p, kw) for p, kw in seen if (kw.get("system") or "").startswith("RESEARCH ANSWER.")]
        plan = [kw for p, kw in seen if (kw.get("system") or "").startswith("RESEARCH PLAN.")]
        self.assertTrue(answer and plan)
        for prompt, kw in answer:
            pieces = kw.get("public_web")
            self.assertTrue(pieces, "a public run's answer call names its excerpt entries")
            for piece in pieces:
                self.assertIn(piece, prompt)
                self.assertTrue(piece.startswith("[E"), piece[:20])
            self.assertNotIn("Question:", "".join(pieces), "CJ's question is never exempted")
        self.assertTrue(all(not kw.get("public_web") for kw in plan))

    def test_a_private_run_never_passes_public_web(self):
        seen = []
        real = wrapper.call

        def spy(lane, prompt, **kw):
            seen.append(kw)
            return real(lane, prompt, **kw)
        with mock.patch("jarvis_engine.wrapper.call", spy):
            self.work(self.queue("Quick research: " + c143.ADDRESS_Q))
        self.assertTrue(seen)
        self.assertTrue(all(not kw.get("public_web") for kw in seen), "D143: a private run is unchanged")
        self.assert_only()


def token(*entries):
    """r1 fix: a registered public_web token for these excerpt entries (a fake PUBLIC run that fetched their passages)."""
    from types import SimpleNamespace
    from jarvis_engine import cited_research as cr
    passages = [e.split("\n", 1)[1] for e in entries]
    run = SimpleNamespace(route=cr.Route(False), texts={1: " ".join(passages)})
    t = cr.public_web_token(run, [(1, x) for x in passages], list(entries))
    assert t is not None
    return t


class Admit(Base):
    def admit(self, prompt, **kw):
        kw.setdefault("private_research", False)
        return subscription_lanes.admit_detail(self.conn, "claude", prompt, "RESEARCH ANSWER.", "agent", False, **kw)

    def test_without_public_web_the_page_text_is_refused_with_its_rule(self):
        self.assertEqual(self.admit("Question: Q\nExcerpts:\n\n" + ENTRY), ("refused_privacy", "privacy_personal_context"))

    def test_with_public_web_the_excerpt_is_not_classified(self):  # RED: no admit_detail / public_web
        self.assertEqual(self.admit("Question: Q\nExcerpts:\n\n" + ENTRY, public_web=token(ENTRY)), (None, None))
        self.assertIsNone(subscription_lanes.admit(self.conn, "claude", "Question: Q\nExcerpts:\n\n" + ENTRY, "S",
                                                   "agent", False, public_web=token(ENTRY)))

    def test_a_private_detail_outside_the_excerpts_is_still_refused(self):
        prompt = "Question: Q\nSection: Call 555-867-5309\nExcerpts:\n\n" + ENTRY
        self.assertEqual(self.admit(prompt, public_web=token(ENTRY)), ("refused_privacy", "privacy_phone"))

    def test_an_accidental_secret_inside_an_excerpt_still_refuses(self):
        entry = ENTRY + " key " + cb.SECRET
        self.assertEqual(self.admit("Question: Q\nExcerpts:\n\n" + entry, public_web=token(entry)), ("refused_privacy", "secret"))

    def test_an_excerpt_that_is_not_in_the_prompt_refuses(self):
        self.assertEqual(self.admit("Question: Q\nExcerpts:\n\n" + ENTRY, public_web=token(ENTRY + " more")),
                         ("refused_privacy", "public_web_mismatch"))
        for bad in ("text", [""], [3], ()):
            with self.subTest(bad=bad):
                self.assertEqual(self.admit("Question: Q", public_web=bad)[0], "refused_privacy")

    def test_private_research_and_mail_ignore_public_web(self):
        prompts = ("Question: Is 123 Main Street safe for my kids?\nExcerpts:\n\n" + ENTRY, "Plain " + cb.SECRET, ENTRY)
        for prompt in prompts:
            with self.subTest(prompt=prompt[:30]):
                self.assertEqual(self.admit(prompt, private_research=True, public_web=token(ENTRY)),
                                 self.admit(prompt, private_research=True))
                mail = subscription_lanes.admit_detail(self.conn, "claude", prompt, "S", "agent", True,
                                                       public_web=token(ENTRY))
                self.assertEqual(mail, subscription_lanes.admit_detail(self.conn, "claude", prompt, "S", "agent", True))
                self.assertEqual(subscription_lanes.admit_detail(self.conn, "codex", prompt, "S", "agent", True,
                                                                 public_web=token(ENTRY))[0], "refused_mail_taint")

    def test_cj_typed_text_is_unchanged(self):
        self.assertEqual(subscription_lanes.admit_detail(self.conn, "claude", ENTRY, "S", "cj_typed", False), (None, None))

    def test_only_the_research_engine_passes_public_web(self):
        users = sorted(p.name for p in (REPO / "20_SRC").rglob("*.py") if "public_web=" in p.read_text(encoding="utf-8"))
        self.assertEqual(users, ["cited_research.py", "subscription_lanes.py", "wrapper.py"], users)


class RouteReason(Base):
    def reasons(self):
        return self.conn.execute("SELECT provider, outcome, route_reason FROM call_log WHERE attempt_no = 0 ORDER BY id"
                                 ).fetchall()

    def test_the_skip_that_left_claude_records_the_privacy_rule(self):  # RED: no route_reason column
        res = self.ask(mode="claude_first", prompt="Our parents worry about the children: summarize the advice.")
        self.assertTrue(res.ok)
        self.assertEqual(res.provider, "groq")
        row = [r for r in self.reasons() if r[0] == "claude"]
        self.assertEqual(row, [("claude", "refused_class", "privacy_personal_context")])

    def test_every_skip_row_carries_a_known_code(self):
        self.ask(mode="claude_first", prompt="Our parents worry about the children.")       # privacy
        self.ask(mode="claude_first", mail=True)                                             # mail: groq not allowed
        self.ask(mode="local")                                                               # brain mode
        subscription_lanes.set_cap(self.conn, self.log, "claude", 0, "cj_cli")
        self.ask(mode="claude_first")                                                        # Claude lane off
        self.ask(private_route=("claude", "groq", "ollama"), prompt="A private research call.")  # private route
        rows = self.reasons()
        self.assertTrue(rows)
        bad = [r for r in rows if r[2] not in trace.ROUTE_REASONS]
        self.assertEqual(bad, [], "every skip row has a code from the fixed list")
        seen = {r[2] for r in rows}
        for code in ("privacy_personal_context", "mail_not_allowed", "brain_mode", "lane_off", "private_route"):
            self.assertIn(code, seen, sorted(seen))

    def test_a_free_text_reason_is_never_stored(self):
        base = trace.base_row("c1", "jarvis", [], "agents_public", "public", "agent", "x.y", None)
        trace.write_refusal(self.conn, base, "refused_class", reason="Our parents at 123 Main Street")
        self.assertEqual(self.conn.execute("SELECT route_reason FROM call_log WHERE call_id='c1'").fetchone()[0], "other")

    def test_the_timing_view_names_the_provider_left_and_why(self):  # RED
        self.ask(mode="claude_first", prompt="Our parents worry about the children.")
        t = trace.timing(self.conn, limit=5)[0]
        self.assertEqual(t["answered_by"], "groq")
        self.assertEqual(t["left"], {"provider": "claude", "reason": "privacy_personal_context"})
        self.assertIn({"provider": "claude", "outcome": "refused_class", "reason": "privacy_personal_context"},
                      t["fallbacks"])
        self.assertNotIn("parents", json.dumps(t), "codes only, never prompt text")

    def test_a_call_answered_by_its_first_choice_left_nothing(self):
        self.ask(mode="claude_first")
        t = trace.timing(self.conn, limit=5)[0]
        self.assertEqual((t["answered_by"], t["left"]), ("claude", None))

    def test_providers_that_are_off_are_not_called_left(self):
        self.ask(mode="local")
        t = trace.timing(self.conn, limit=5)[0]
        self.assertEqual((t["answered_by"], t["left"]), ("ollama", None), t)
        self.assertGreater(t["skipped"], 0)

    def test_rows_written_before_v1135_still_render(self):
        base = trace.base_row("old", "jarvis", [], "agents_public", "public", "agent", "x.y", None)
        trace.write_refusal(self.conn, base, "refused_class")
        self.conn.execute("UPDATE call_log SET route_reason = NULL WHERE call_id = 'old'")
        out = trace.timing(self.conn, limit=5)
        self.assertEqual(out[0]["left"], None)

    def test_the_calls_api_and_the_dashboard_show_the_reason(self):
        from jarvis_gui import runtime
        self.ask(mode="claude_first", prompt="Our parents worry about the children.")
        view = runtime.RuntimeView(self.home, self.base, self.vols)
        self.addCleanup(view.close)
        self.assertEqual(view.calls()["recent"][0]["left"]["reason"], "privacy_personal_context")
        js = (REPO / "20_SRC/jarvis_gui/static/calls.js").read_text(encoding="utf-8")
        for text in ("Why it left", "r.left", "REASON_TEXT", "privacy_personal_context"):
            self.assertIn(text, js)


class Schema(unittest.TestCase):
    def test_migration_48_adds_the_route_reason_column(self):
        self.assertGreaterEqual(db.SCHEMA_VERSION, 48)  # v1.1.36 adds 49 (auto-send journal) after it
        self.assertIn("ALTER TABLE call_log ADD COLUMN route_reason TEXT", json.dumps(dict(db.MIGRATIONS)[48]))

    def test_the_codes_are_plain_fixed_words(self):
        import re
        self.assertTrue(trace.ROUTE_REASONS)
        for code in trace.ROUTE_REASONS:
            self.assertRegex(code, re.compile(r"^[a-z][a-z_]{1,40}$"))


if __name__ == "__main__":
    unittest.main()
