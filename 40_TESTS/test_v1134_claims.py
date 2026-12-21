"""v1.1.34 (D150 item 4): research claims quality. Test-first: RED on 2cbfba7 (70_LOGS/v1134_red_3_claims.txt).

Phase A (70_LOGS/v1134_A_claims_report.md, live Deep task 609): 30 claims, 19 kept, 11 removed. The local checker's 6
"does not support" verdicts were CORRECT (each claim joined a second fact its quote did not state); the other 5 were
never checked because the run's AI calls passed research-helper's use_ai grant (30 an hour): Deep's own cap is 40 and
the checks run last, so the last section lost every claim ("support could not be checked", ai_rate_cap_hour). One of
those 5 was fully supported by its quote. CJ's rule (D150): the checker is right, so improve quote selection in the
answer prompt, and (the cause of the other 5) fit the run inside the AI calls its grant has left.

1. Budget: at the start of a run its AI-call cap is the mode's cap, but never more than the use_ai grant has left this
   hour and today (and the agent's own daily cap); the claims asked per section shrink so the plan, every answer and
   one check per claim fit. No claim is removed for a check the grant refused.
2. The answer prompt asks for ONE fact per claim whose quote states all of it, and says how to quote two parts of one
   excerpt (" ... ", which quote_check already accepts).
3. The report counts the support checks that ran (not claims passed to the check step), and the markdown names why a
   claim could not be checked.
Fakes only (the in-memory web and scripted model of test_v1129_research); no network, no live model.
"""
import datetime as dt
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v1129_research as t  # noqa: E402
import test_v1129b_research as tb  # noqa: E402
from jarvis_engine import grants  # noqa: E402


def use_ai_rows(conn, agent, n, minutes_ago=10):
    when = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=minutes_ago)).isoformat(timespec="seconds")
    for _ in range(n):
        conn.execute("INSERT INTO agent_tool_use(ts, agent, tool, ok, why) VALUES (?,?,?,1,'')", (when, agent, "use_ai"))


class Budget(tb.Base):
    def deep(self):
        model = tb.SupportModel(verdict=lambda prompt: True)
        task = self.research(mode="deep", model=model)
        return task, self.report()

    def grant(self):
        g = grants.live(self.conn, "research-helper", "use_ai")
        self.assertTrue(g, "the template grants use_ai")
        return g[0]

    def test_a_deep_run_fits_its_checks_inside_the_hourly_grant(self):  # RED: checks refused rate_cap_hour
        g = self.grant()
        task, rep = self.deep()
        self.assertEqual(task["state"], "done", task)
        self.assertLessEqual(rep["caps"]["ai_calls"], g["per_hour"])
        self.assertLessEqual(rep["used"]["ai_calls"], g["per_hour"])
        unchecked = [u for u in rep["unsupported"] if u["why"] == "support_not_checked"]
        self.assertEqual(unchecked, [], "no claim is removed for a check the grant refused")
        self.assertNotIn("rate_cap_hour", str(rep))

    def test_calls_already_used_this_hour_shrink_the_run(self):  # RED
        g = self.grant()
        use_ai_rows(self.conn, "research-helper", g["per_hour"] - 12)
        task, rep = self.deep()
        self.assertLessEqual(rep["caps"]["ai_calls"], 12)
        self.assertLessEqual(rep["used"]["ai_calls"], 12)
        self.assertEqual([u for u in rep["unsupported"] if u["why"] == "support_not_checked"], [])
        self.assertGreater(rep["check"]["verified"], 0, "the run still answers with checked claims")

    def test_the_agents_own_daily_cap_counts_too(self):  # RED
        from jarvis_engine import agents
        cap = agents.get(self.conn, self.ah, "research-helper")["caps"]["ai_calls_per_day"]
        use_ai_rows(self.conn, "research-helper", cap - 4, minutes_ago=180)  # outside the hour, inside the day
        task, rep = self.deep()
        self.assertLessEqual(rep["caps"]["ai_calls"], 4)
        self.assertLessEqual(rep["used"]["ai_calls"], 4)
        self.assertNotIn("ai_daily_budget", rep["stopped_at"], "the run was sized to fit, not stopped mid-way")
        self.assertEqual([u for u in rep["unsupported"] if u["why"] == "support_not_checked"], [])
        self.assertGreater(rep["check"]["verified"], 0)

    def test_a_quick_run_with_room_is_unchanged(self):
        task = self.research(mode="quick", model=tb.SupportModel(verdict=lambda prompt: True))
        rep = self.report()
        self.assertEqual(rep["caps"]["ai_calls"], self.cr.MODES["quick"]["ai_calls"])

    def test_the_claims_per_section_fit_the_calls(self):
        fit = self.cr.claims_that_fit
        self.assertEqual(fit("deep", 40, 6), 6, "1 + 5 x (1 + 6) = 36 fits 40")
        self.assertEqual(fit("deep", 30, 6), 4, "1 + 5 x (1 + 4) = 26 fits 30")
        self.assertEqual(fit("deep", 12, 6), 1)
        self.assertEqual(fit("quick", 12, 8), 8)
        self.assertEqual(fit("quick", 5, 8), 3)
        self.assertGreaterEqual(fit("deep", 3, 6), 1)


class Counting(tb.Base):
    def test_support_checked_counts_the_checks_that_ran(self):  # RED: counted before the cap refused them
        import unittest.mock as mock
        with mock.patch.dict(self.cr.MODES["quick"], ai_calls=3):  # plan + answer + ONE check
            self.research(question=tb.QUESTION, model=tb.SupportModel(
                claims=[(tb.WRONG, tb.WRONG_QUOTE, {}), (tb.RIGHT, tb.RIGHT_QUOTE, {})], verdict=lambda p: True))
        rep = self.report()
        self.assertEqual(rep["check"]["support_checked"], len(self.calls("SUPPORT CHECK.")))
        self.assertEqual(rep["check"]["support_checked"], 1)

    def test_the_markdown_names_why_a_claim_was_not_checked(self):  # RED
        import unittest.mock as mock
        with mock.patch.dict(self.cr.MODES["quick"], ai_calls=3):
            task = self.research(question=tb.QUESTION, model=tb.SupportModel(
                claims=[(tb.WRONG, tb.WRONG_QUOTE, {}), (tb.RIGHT, tb.RIGHT_QUOTE, {})], verdict=lambda p: True))
        text = Path(self.ah.folder("research-helper", "output"), task["result"]).read_text(encoding="utf-8")
        self.assertIn("support could not be checked: ai_calls_cap", text)


class Prompts(unittest.TestCase):
    def test_the_answer_prompt_asks_for_one_fact_per_claim_that_its_quote_states(self):  # RED
        from jarvis_engine import cited_research as cr
        a = cr.ANSWER_SYSTEM
        self.assertIn("ONE fact", a)
        self.assertIn("the quote must state that whole fact by itself", a)
        self.assertIn("do not add a cause, benefit, date or second fact", a)
        self.assertIn(" ... ", a, "two parts of one excerpt may be joined, as quote_check allows")
        self.assertIn("6 to 40 words", a)
        a % {"today": "2026-12-02", "claims": 6}  # still a valid template

    def test_cjs_support_question_is_unchanged(self):
        from jarvis_engine import cited_research as cr
        self.assertEqual(cr.SUPPORT_ASK, "Does this quote, from this page, support this exact claim (same subject/product)?")

    def test_a_joined_quote_still_passes_the_quote_check(self):
        from jarvis_engine import cited_research as cr
        page = "WASI 0.3 is the latest release. It was published in June. It adds native async with future and stream."
        self.assertEqual(cr.quote_check("WASI 0.3 is the latest release ... It adds native async with future and stream",
                                        page), (True, None))


if __name__ == "__main__":
    unittest.main()
