"""v1.1.34 (D150) items 1, 3 and 7. Test-first: RED on 33bad3b (70_LOGS/v1134_red_1.txt).

Item 1 (live inbox-watcher task 600, 2026-12-02, v1.1.33, Claude planner; 70_LOGS/v1134_A_tasks_report.md): the plan's
step 2 was a DEFERRED gmail step (args null, op null) whose check was {"kind": "has_field", "field": "subject"} (the
planning prompt's own example). At the step, the model chose a valid op, search; the tool succeeded (count 25), but a
search result has no top-level "subject", so a successful call was scored as failed -> step_check_failed. The fix: a
has_field check planned for a gmail step keeps its meaning only for the op it can describe: the op the plan named, or a
single-message op (read, thread). A list or status op chosen at the step (search, scan, status, classify) is judged
tool_ok, and the evidence names the planned check. A read that lacks the planned field still fails.

Item 3 (70_LOGS/v1134_A_searxng_report.md): in the installed SearXNG wikipedia, mojeek and startpage never load and
duckduckgo is suspended behind a CAPTCHA; brave is suspended after back-to-back searches. Jarvis asks only engines
that can answer (google cse, yahoo, brave) and leaves a gap between consecutive built-in searches (cancel-aware); each
search reports which engines answered (counts) and which did not (names only).

Item 7: the activity page shows failed jobs for the last 24 h and 7 days next to the lifetime total.
Fakes only: in-memory Gmail transport, scripted models, fake SearXNG transport, fake clock; no network.
"""
import datetime as dt
import json
import sys
import unittest
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v1120_s3 as s3  # noqa: E402
from engine_support import forbid_network_and_spawn, temp_home  # noqa: E402
from jarvis_engine import agent_work, agents, db, research_desk, searxng_builtin, task_record as tr  # noqa: E402
from jarvis_gui import runtime  # noqa: E402

R = s3.R
SEARCH = ('{"tool": "gmail", "args": {"op": "search", "filters": {"in_folder": "inbox"}, "limit": 3}, "expect": "new mail", '
          '"check": {"kind": "min_items", "field": "messages", "n": 0}}')
STATIC = Path(__file__).resolve().parents[1] / "20_SRC" / "jarvis_gui" / "static"


def plan(step2_args, field="subject"):
    # the recorded task-600 shape: step 2 deferred, checked with has_field (values synthetic)
    return ('PLAN {"steps": [%s, {"tool": "gmail", "args": %s, "expect": "full text of a message with a non-empty '
            'rules_matched, read only if needed to judge it", "check": {"kind": "has_field", "field": "%s"}}]}'
            % (SEARCH, step2_args, field))


class Task600Shape(s3.F1Base):
    def attempt(self, model):
        tid = self.queue()
        with mock.patch("jarvis_engine.wrapper.call", model):
            agent_work.run_task(self.core, self.conn, agents.get_task(self.conn, tid))
        task = agents.get_task(self.conn, tid)
        return task, tr.steps(self.conn, tid)

    def scripted(self, plan_text, step_reply):
        def model(lane, prompt, **kw):
            if "PLANNING." in (kw.get("system") or ""):
                return R(plan_text)
            if "Reply with exactly one line for this step" in prompt:
                return R(step_reply)
            return R("Two new messages; nothing needs CJ.")
        return model

    def test_the_live_600_shape_a_search_at_the_deferred_step_passes(self):
        task, rows = self.attempt(self.scripted(
            plan("null"), 'TOOL {"tool": "gmail", "args": {"op": "search", "filters": {"in_folder": "inbox"}, "limit": 5}}'))
        self.assertEqual(task["state"], "done", task)
        self.assertEqual((rows[1]["tool"], rows[1]["op"], rows[1]["state"]), ("gmail", "search", "pass"))
        self.assertEqual(rows[1]["evidence"].get("check_planned"), "has_field:subject", rows[1]["evidence"])

    def list_op(self, op):
        args = {"op": op} if op == "status" else {"op": op, "filters": {"in_folder": "inbox"}, "limit": 3}
        task, rows = self.attempt(self.scripted(plan("null"), "TOOL " + json.dumps({"tool": "gmail", "args": args})))
        self.assertNotEqual(task["why"], "step_check_failed", (op, task, rows[1]["evidence"]))
        self.assertEqual((rows[1]["op"], rows[1]["state"]), (op, "pass"), rows[1]["evidence"])

    def test_a_scan_chosen_at_the_step_is_judged_tool_ok(self):
        self.list_op("scan")

    def test_a_status_chosen_at_the_step_is_judged_tool_ok(self):
        self.list_op("status")

    def test_a_read_at_the_deferred_step_keeps_the_check_and_passes_with_the_field(self):
        task, rows = self.attempt(self.scripted(plan("null"), 'TOOL {"tool": "gmail", "args": {"op": "read", "id": "m1"}}'))
        self.assertEqual(task["state"], "done", task)
        self.assertEqual((rows[1]["op"], rows[1]["state"], rows[1]["evidence"]["check"]), ("read", "pass", "field=subject"))

    def test_a_read_without_the_planned_field_still_fails(self):
        # the check is not weakened for the op it describes
        task, rows = self.attempt(self.scripted(plan("null", field="no_such_field"),
                                                'TOOL {"tool": "gmail", "args": {"op": "read", "id": "m1"}}'))
        self.assertEqual((task["state"], task["why"]), ("failed", "step_check_failed"), task)
        self.assertEqual((rows[1]["state"], rows[1]["evidence"]["check"]), ("fail", "field=no_such_field"))

    def test_the_planned_op_keeps_its_check(self):
        # a plan that names op read (guessed id deferred) and a step that reads: has_field applies as planned
        task, rows = self.attempt(self.scripted(plan('{"op": "read", "id": "guess"}', field="no_such_field"),
                                                'TOOL {"tool": "gmail", "args": {"op": "read", "id": "m1"}}'))
        self.assertEqual(task["why"], "step_check_failed", task)

    def test_the_rule_itself(self):
        hf = ("has_field", json.dumps({"field": "subject"}))
        self.assertEqual(tr.step_check("gmail", None, {"op": "search"}, *hf), ("tool_ok", None))
        self.assertEqual(tr.step_check("gmail", "read", {"op": "scan"}, *hf), ("tool_ok", None))
        self.assertEqual(tr.step_check("gmail", None, {"op": "read", "id": "m"}, *hf), hf)
        self.assertEqual(tr.step_check("gmail", None, {"op": "thread", "id": "t"}, *hf), hf)
        self.assertEqual(tr.step_check("gmail", "search", {"op": "search"}, *hf), hf, "the planned op keeps its check")
        self.assertEqual(tr.step_check("web_fetch", None, {"url": "https://x.test"}, *hf), hf, "other tools unchanged")
        mi = ("min_items", json.dumps({"field": "messages", "n": 1}))
        self.assertEqual(tr.step_check("gmail", None, {"op": "search"}, *mi), mi, "only has_field is reconciled")


# ---------------------------------------------------------------- item 3: built-in SearXNG engines and pacing
class Clock:
    def __init__(self):
        self.t, self.sleeps = 1000.0, []

    def monotonic(self):
        return self.t

    def sleep(self, s):
        self.sleeps.append(round(s, 3))
        self.t += s


class BuiltinSearch(unittest.TestCase):
    BODY = {"results": [{"url": "https://docs.python.org/3/", "title": "Python docs", "content": "x", "engines": ["google cse", "brave"]},
                        {"url": "https://www.python.org/", "title": "Python", "content": "y", "engines": ["yahoo"]}],
            "unresponsive_engines": [["brave", "Suspended: too many requests"]]}

    def run_searches(self, n, endpoint=None, cancelled=None, between=0.0, seen=None):
        seen, clock = ([] if seen is None else seen), Clock()

        def local(url, *a, **k):
            seen.append((url, clock.t))
            return 200, {"content-type": "application/json"}, json.dumps(self.BODY).encode(), False
        out = []
        with temp_home() as (b, home, vols), forbid_network_and_spawn(), \
                mock.patch.object(research_desk, "_clock", clock.monotonic), mock.patch.object(research_desk, "_sleep", clock.sleep), \
                mock.patch.object(research_desk, "_last_builtin_search", [None]):
            with db.Store(home, b, vols).connect() as c:
                research_desk.configure(c, endpoint or searxng_builtin.endpoint())
                for _ in range(n):
                    out.append(research_desk.web_search(c, "python programming language", origin="cj_typed",
                                                        local_transport=local, cancelled=cancelled))
                    clock.t += between
        return seen, clock, out

    def test_only_engines_that_can_answer_are_asked(self):
        (url, _), = self.run_searches(1)[0]
        engines = parse_qs(urlsplit(url).query)["engines"][0].split(",")
        self.assertEqual(engines, ["google cse", "yahoo"])  # v1.1.35 (D152 item 4): brave dropped (test_v1135_engines)
        for dead in ("duckduckgo", "wikipedia", "mojeek", "startpage", "bing", "qwant"):
            self.assertNotIn(dead, engines)

    def test_consecutive_builtin_searches_are_spaced(self):
        seen, clock, _ = self.run_searches(3)
        self.assertEqual(len(seen), 3)
        self.assertGreaterEqual(seen[1][1] - seen[0][1], research_desk.SEARCH_GAP_S, clock.sleeps)
        self.assertGreaterEqual(seen[2][1] - seen[1][1], research_desk.SEARCH_GAP_S)
        self.assertGreaterEqual(research_desk.SEARCH_GAP_S, 2.0)
        self.assertLessEqual(research_desk.SEARCH_GAP_S, 5.0)

    def test_the_first_search_and_a_search_after_the_gap_do_not_wait(self):
        seen, clock, _ = self.run_searches(2, between=research_desk.SEARCH_GAP_S + 1)
        self.assertEqual(clock.sleeps, [])

    def test_a_cancel_during_the_gap_stops_before_the_request(self):
        seen = []
        with self.assertRaises(research_desk.ResearchUnavailable) as cm:
            self.run_searches(2, cancelled=lambda: bool(seen), seen=seen)  # stopped once the first search was sent
        self.assertEqual(cm.exception.code, "cancelled")
        self.assertEqual(len(seen), 1, "the second search was never sent")

    def test_cjs_own_instance_is_not_routed_or_paced(self):
        seen, clock, _ = self.run_searches(2, endpoint="http://127.0.0.1:8888/search")
        self.assertNotIn("engines", parse_qs(urlsplit(seen[0][0]).query))
        self.assertEqual(clock.sleeps, [])

    def test_the_result_names_which_engines_answered(self):
        _, _, out = self.run_searches(1)
        self.assertEqual(out[0]["engines"], {"google cse": 1, "brave": 1, "yahoo": 1})
        self.assertEqual(out[0]["unresponsive"], ["brave"])


# ---------------------------------------------------------------- item 7: failed jobs, last 24 h / 7 days / lifetime
class FailedWindows(unittest.TestCase):
    def test_activity_counts_failed_jobs_in_the_last_24h_and_7d(self):
        now = dt.datetime.now(dt.timezone.utc)

        def ago(**kw):
            return (now - dt.timedelta(**kw)).isoformat(timespec="seconds")
        with temp_home() as (base, home, vols), forbid_network_and_spawn():
            view = runtime.RuntimeView(home, base, vols)
            try:
                with db.Store(home, base, vols).connect() as conn:
                    for when, state in ((ago(hours=1), "failed"), (ago(hours=30), "failed"), (ago(days=6), "failed"),
                                        (ago(days=40), "failed"), (ago(hours=2), "done")):
                        conn.execute("INSERT INTO agent_task(ts,agent,text,source,state,started_ts,finished_ts) "
                                     "VALUES (?,?,?,?,?,?,?)", (when, "fixture", "Synthetic", "cj_gui", state, when, when))
                    conn.execute("INSERT INTO team_work(ts,team,worker,kind,state,finished_ts) VALUES (?,?,?,?,?,?)",
                                 (ago(hours=3), "team", "site-finder", "search", "failed", ago(hours=3)))
                    # a failed row with no finish time counts by its created time
                    conn.execute("INSERT INTO agent_task(ts,agent,text,source,state) VALUES (?,?,?,?,?)",
                                 (ago(hours=5), "fixture", "Synthetic", "cj_gui", "failed"))
                a = view.monitor_activity()
                self.assertEqual(a["counts"]["failed"], 6, a["counts"])
                self.assertEqual(a["counts"]["failed_24h"], 3, a["counts"])
                self.assertEqual(a["counts"]["failed_7d"], 5, a["counts"])
            finally:
                view.close()

    def test_the_page_shows_both_windows_next_to_the_total(self):
        js = (STATIC / "system-monitor.js").read_text(encoding="utf-8")
        self.assertIn("counts.failed_24h", js)
        self.assertIn("counts.failed_7d", js)
        self.assertIn("in the last 24 h", js)
        self.assertIn("in the last 7 days", js)


if __name__ == "__main__":
    unittest.main()
