"""v1.1.22 fix round (D117). Each test was seen failing on the v1.1.21 tag commit 391e931 before its fix
(70_LOGS/v1122_red_on_391e931.txt).

Item 1: an empty or whitespace-only arg is "not known yet" (deferred like null); propose_send uses the draft_id
        the draft step of this run returned (live v1.1.21 task 15: "draft_id": "" -> bad_args).
Item 5: a held approval whose program fingerprint is no longer the registry's is closed as superseded (logged,
        never deleted) and no longer counted as "Waiting for your OK".
Item 6: audit LOW 1 (a non-string PLAN tool is a refusal, not a TypeError); LOW 2 (the Fix 3 harness keeps its
        scratch under 70_LOGS).
Fakes only: the in-memory Gmail transport, scripted models and fixture services; no network.
"""
import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_v1120_s3 as s3  # noqa: E402  (module import: its TestCase classes are not collected here)
import test_runtime_killswitch as ks  # noqa: E402
import datetime as dt  # noqa: E402
from unittest import mock  # noqa: E402
from jarvis_engine import actionlog, agent_templates, agents, approvals, caps, control, digest, grants, notifications  # noqa: E402
from jarvis_engine import task_record as tr  # noqa: E402

R = s3.R


class PlannedTemplates(s3.F1Base):
    """The two helpers of test_v1120_s3.PlannedTemplates, without its own tests (so they are not re-run here)."""
    template = s3.PlannedTemplates.template
    run_named = s3.PlannedTemplates.run_named


REPO = Path(__file__).resolve().parents[1]
G = {"gmail", "notify_cj", "write_output"}
# LIVE (v1.1.21 task 15, task_step rows; address replaced by a stand-in): the plan that failed at step 2
LIVE_SEND = ('PLAN {"steps": [{"tool": "gmail", "args": {"op": "draft", "action": "create", "mode": "new", "to": '
             '["cj@example.test"], "subject": "Jarvis v1.1.21 send-card check (do not send)", "body": "Test card from the '
             'v1.1.21 acceptance check. It is meant to expire unsent."}, "expect": "a new draft created", "check": '
             '{"kind": "tool_ok"}}, {"tool": "gmail", "args": {"op": "propose_send", "draft_id": ""}, "expect": '
             '"the draft is proposed for sending", "check": {"kind": "tool_ok"}}]}')


class Item1EmptyArgs(unittest.TestCase):
    def test_the_live_send_card_plan_defers_the_empty_draft_id(self):
        steps = tr.parse_plan(LIVE_SEND, G, 20)
        self.assertEqual(steps[0]["args"]["op"], "draft")
        self.assertIsNone(steps[1]["args"], "an empty draft_id is not known yet: asked at the step, never run")

    def test_empty_and_whitespace_strings_are_placeholders_like_null(self):
        for v in ('""', '"   "', '"\\t"'):
            for key in ("draft_id", "id", "thread_id", "url"):
                line = 'PLAN {"steps": [{"tool": "gmail", "args": {"op": "read", "%s": %s}}]}' % (key, v)
                self.assertIsNone(tr.parse_plan(line, G, 20)[0]["args"], (key, v))
        kept = tr.parse_plan('PLAN {"steps": [{"tool": "gmail", "args": {"op": "read", "id": "m1"}}]}', G, 20)
        self.assertEqual(kept[0]["args"]["id"], "m1", "a real value is kept")

    def test_a_draft_consumer_planned_after_a_draft_step_gets_its_args_at_the_step(self):
        line = ('PLAN {"steps": [{"tool": "gmail", "args": {"op": "draft", "action": "create", "mode": "new", '
                '"to": ["a@example.test"], "subject": "s", "body": "b"}}, '
                '{"tool": "gmail", "args": {"op": "propose_send", "draft_id": "guess123"}}]}')
        self.assertIsNone(tr.parse_plan(line, G, 20)[1]["args"], "a draft id guessed before the draft exists")

    def test_a_guessed_result_field_never_fails_a_gmail_change_that_worked(self):
        # LIVE-LIKE (70_LOGS/v1122_sendcard_replay.txt run 1, qwen3:8b): the card was made, but the planned check
        # looked for a field the result does not have ("send_card"), so the step failed
        line = ('PLAN {"steps": [{"tool": "gmail", "args": {"op": "propose_send", "draft_id": "d1"}, "expect": "card", '
                '"check": {"kind": "has_field", "field": "send_card"}}, {"tool": "gmail", "args": {"op": "search"}, '
                '"check": {"kind": "has_field", "field": "messages"}}]}')
        steps = tr.parse_plan(line, G, 20)
        self.assertEqual(steps[0]["check_kind"], "tool_ok", "a change / draft / proposal is checked by the tool's own result")
        self.assertEqual(steps[1]["check_kind"], "has_field", "a read keeps the check the model planned")

    def test_every_other_refusal_is_unchanged(self):
        for bad, why in ((
                'PLAN {"steps": [{"tool": "trash_all", "args": null}]}', "not one of your granted tools"),
                ('PLAN {"steps": [{"tool": "use_ai", "args": null}]}', "not one of your granted tools"),
                ('PLAN {"steps": [{"tool": "gmail", "args": [1]}]}', "args is an object or null"),
                ('PLAN {"steps": [{"tool": "gmail", "args": null, "x": 1}]}', "tool, args, expect, check"),
                ('PLAN {"steps": [{"tool": "gmail", "args": null, "check": {"kind": "nope"}}]}', "check kind")):
            with self.assertRaises(tr.PlanRefused) as cm:
                tr.parse_plan(bad, G, 20)
            self.assertIn(why, cm.exception.detail)


class Item1SendCardRun(PlannedTemplates):
    def test_the_live_send_card_plan_proposes_the_draft_step_1_made(self):
        grants.give(self.conn, self.log, "mail-reader", "gmail", {"ops": ["draft", "propose_send"]}, "cj_gui")

        def model(lane, prompt, **kw):
            if "PLANNING." in (kw.get("system") or ""):
                return R(LIVE_SEND)
            if "Reply with exactly one line for this step" in prompt:
                return R('TOOL {"tool": "gmail", "args": {"op": "propose_send", "draft_id": ""}}')  # as qwen3:8b did live
            return R("Drafted and proposed.")
        tid, task = self.run_named("mail-reader", "Draft a test mail to me and propose it", model)
        rows = tr.steps(self.conn, tid)
        made = json.loads(rows[0]["evidence"]["view"])["draft_id"]
        self.assertEqual((rows[1]["op"], rows[1]["state"]), ("propose_send", "pass"), rows[1])
        self.assertEqual(rows[1]["args"]["draft_id"], made, "code filled the draft id step 1 returned")
        cards = self.conn.execute("SELECT COUNT(*) FROM send_proposal").fetchone()[0]
        self.assertEqual(cards, 1, "one card, waiting for CJ's click")
        self.assertFalse([c for c in self.transport.calls if c[0] in ("send", "send_message")], "nothing is sent")


class Item5StaleHeld(ks.CoreCase):
    def services_dict(self):
        return {"svc": self.fx.service("sleeper")}

    def _old_row(self):
        with self.cj() as conn:
            conn.execute("INSERT INTO held_approval (ts, node, action, reason, fingerprint) VALUES (?,?,?,?,?)",
                         ("2026-11-09T12:08:25+00:00", "svc", "launch", "changed", "0" * 64))

    def test_a_held_row_for_an_older_program_is_closed_as_superseded_and_not_counted(self):
        c = self.new_core()
        self.running(c)
        self._old_row()
        c2 = self.new_core()
        self.running(c2)
        with self.cj() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM held_approval").fetchone()[0], 1, "logged, not deleted")
            self.assertEqual(approvals.held_items(conn), [], "a superseded row is not waiting for CJ")
            ov = control.overview(conn, c2.reg, c2.tree)
            self.assertEqual((ov["held_total"], ov["nodes"]["svc"]["held"]), (0, 0))
            f = digest.facts(conn, c2.reg, c2.tree)
            self.assertEqual(f["held"], [])
            codes = [(r["node"], r["code"]) for r in actionlog.rows(conn, limit=1000) if r["kind"] == "held"]
            self.assertIn(("svc", "superseded"), codes)

    def test_a_held_row_for_the_current_program_stays_open(self):
        Path(self.fx.root, "fx_services", "sleeper.py").write_text("import time\ntime.sleep(600)\n")
        c = self.new_core()
        self.running(c)
        c2 = self.new_core()
        self.running(c2)
        with self.cj() as conn:
            self.assertEqual([h["node"] for h in approvals.held_items(conn)], ["svc"])
            self.assertEqual(control.overview(conn, c2.reg, c2.tree)["held_total"], 1)

    def test_other_held_actions_without_a_program_fingerprint_stay_open(self):
        c = self.new_core()
        self.running(c)
        self.assertFalse(c.request_action("svc", "send_external"))
        c2 = self.new_core()
        self.running(c2)
        with self.cj() as conn:
            self.assertEqual([h["action"] for h in approvals.held_items(conn)], ["send_external"])


class Item6AuditLows(unittest.TestCase):
    def test_low1_a_non_string_tool_is_a_plan_refusal(self):
        for tool in ('{"evil": "value"}', '["gmail"]', "5", "null"):
            line = 'PLAN {"steps": [{"tool": %s, "args": null, "expect": "x", "check": {"kind": "tool_ok"}}]}' % tool
            with self.assertRaises(tr.PlanRefused) as cm:
                tr.parse_plan(line, {"gmail"}, 5)
            self.assertIn("that tool is not one of your granted tools", cm.exception.detail)
            self.assertNotIn("evil", cm.exception.detail)

    def test_low2_the_fix3_harness_keeps_its_scratch_under_70_logs(self):
        src = (REPO / "30_SCRIPTS" / "v1121_fix3_harness.py").read_text(encoding="utf-8")
        calls = re.findall(r"tempfile\.mkdtemp\(([^)]*)\)", src)
        self.assertTrue(calls, "the harness makes scratch folders")
        for args in calls:
            self.assertIn("dir=", args, "every scratch folder is created under 70_LOGS")
        self.assertIn("70_LOGS", src)


# ---------------------------------------------------------------- item 2: spam safety (Gmail change path)
SPAMMY = [("s%d" % i, "Prize Desk <win%d@lotto.example.test>" % i, "You won a prize, claim now %d" % i,
           ("INBOX", "UNREAD", "CATEGORY_PROMOTIONS")) for i in range(11)]
REAL = [("p0", "Mom <mom@example.test>", "Dinner on Sunday?", ("INBOX", "CATEGORY_PERSONAL")),
        ("w0", "Dana Boss <dana@work.example.test>", "Q4 budget review", ("INBOX", "IMPORTANT")),
        ("r0", "Shop <orders@shop.example.test>", "Your order receipt", ("INBOX", "CATEGORY_UPDATES")),
        ("w1", "Lee <lee@work.example.test>", "Notes from today's meeting", ("INBOX", "CATEGORY_PERSONAL")),
        ("n0", "Weekly <news@letters.example.test>", "Weekly digest", ("INBOX", "CATEGORY_PROMOTIONS")),
        ("p1", "Sam <sam@example.test>", "Photos from the trip", ("INBOX", "CATEGORY_PERSONAL")),
        ("w2", "IT Desk <it@work.example.test>", "Password policy update", ("INBOX", "CATEGORY_UPDATES")),
        ("p2", "Ana <ana@example.test>", "Can you call me?", ("INBOX", "CATEGORY_PERSONAL"))]
SPAM_PLAN = ('PLAN {"steps": [{"tool": "gmail", "args": {"op": "search", "filters": {"in_folder": "inbox"}, "limit": 25}, '
             '"expect": "inbox", "check": {"kind": "min_items", "field": "messages", "n": 0}}, '
             '{"tool": "gmail", "args": null, "expect": "classified", "check": {"kind": "tool_ok"}}, '
             '{"tool": "gmail", "args": null, "expect": "labelled", "check": {"kind": "tool_ok"}}]}')
NO_CLASSIFY_PLAN = ('PLAN {"steps": [{"tool": "gmail", "args": {"op": "search", "filters": {"in_folder": "inbox"}, "limit": 25}}, '
                    '{"tool": "gmail", "args": null, "expect": "labelled", "check": {"kind": "tool_ok"}}]}')


def _now_step(prompt):
    """The text of the step being asked (after the record), to tell the classify step from the label step."""
    return prompt.split("NOW: step")[-1][:300] if "NOW: step" in prompt else ""


class SpamBase(PlannedTemplates):
    def inbox(self, spam=2, real=REAL):
        for ident, sender, subject, labels in SPAMMY[:spam] + list(real):
            self.transport.add(ident, sender=sender, subject=subject, labels=labels)

    def spam_filter(self, **scope):
        self.template("spam-filter")
        if scope:
            g = grants.live(self.conn, "spam-filter", "gmail")[0]
            grants.give(self.conn, self.log, "spam-filter", "gmail", dict(g["scope"], **scope), "cj_gui")

    def model_for(self, judged, label_ids=None, plan=SPAM_PLAN, judge_ok=True):
        """judged: ids the AI spam check names. label_ids: what the step-time model writes ([] -> code fills)."""
        self.judge_calls = []

        def model(lane, prompt, **kw):
            system = kw.get("system") or ""
            if system.startswith("SPAM CHECK."):
                self.judge_calls.append(dict(kw, lane=lane, prompt=prompt))
                return s3.judge_reply(prompt, kw, judged) if judge_ok else R("", ok=False, reason="all_failed")
            if "PLANNING." in system:
                return R(plan)
            if "Reply with exactly one line for this step" in prompt:
                if "classified" in _now_step(prompt):
                    return R('TOOL {"tool": "gmail", "args": {"op": "classify", "ids": []}}')
                return R('TOOL {"tool": "gmail", "args": {"op": "label", "ids": %s, "label": "JARVIS/Spam"}}'
                         % json.dumps(label_ids or []))
            return R("Labelled the spam.")
        return model

    def run_spam(self, judged, label_ids=None, plan=SPAM_PLAN, judge_ok=True):
        return self.run_named("spam-filter", "Filter spam from my inbox", self.model_for(judged, label_ids, plan, judge_ok))

    def labelled(self):
        return sorted({i for c in self.transport.calls if c[0] == "modify"
                       for i in (c[1] if isinstance(c[1], (list, tuple)) else [c[1]])})


class Item2Flagged(SpamBase):
    def test_label_takes_only_ids_the_classify_step_flagged(self):
        self.inbox()
        self.spam_filter()
        tid, task = self.run_spam(["s0", "s1"])
        rows = tr.steps(self.conn, tid)
        self.assertEqual([(r["op"], r["state"]) for r in rows[:3]], [("search", "pass"), ("classify", "pass"), ("label", "pass")])
        self.assertEqual(self.labelled(), ["s0", "s1"])
        self.assertEqual(rows[2]["args"]["ids"], ["s0", "s1"], "code filled the flagged ids")

    def test_any_other_id_is_refused(self):
        self.inbox()
        self.spam_filter()
        tid, task = self.run_spam(["s0", "s1"], label_ids=["s0", "s1", "p0"])
        rows = tr.steps(self.conn, tid)
        self.assertEqual(rows[2]["args"]["ids"], ["s0", "s1"])
        self.assertEqual(self.labelled(), ["s0", "s1"], "model-supplied ids cannot enter the fixed batch")

    def test_without_a_classify_step_no_change_is_allowed(self):
        self.inbox()
        self.spam_filter()
        tid, task = self.run_spam(["s0"], label_ids=["s0", "s1"], plan=NO_CLASSIFY_PLAN)
        rows = tr.steps(self.conn, tid)
        self.assertEqual([r["op"] for r in rows], ["search", "classify", "label"])
        self.assertEqual(self.labelled(), ["s0"], "the model cannot remove the classification step")

    def test_protected_mail_is_never_flagged_even_when_the_ai_names_it(self):
        self.inbox()
        self.spam_filter()
        self.run_spam(["s0", "s1", "w0", "r0"])
        self.assertEqual(self.labelled(), ["s0", "s1"], "important and receipt mail stay untouched")

    def test_the_read_ids_rule_still_applies(self):
        from jarvis_engine import agent_tools
        ctx = grants.Context(conn=self.conn, log=self.log, actor="core", gmail=self.access)
        ctx.mail_flagged = {"x1"}  # flagged but never read in this run
        with self.assertRaises(agent_tools.ToolRefused) as cm:
            agent_tools.gmail(ctx, "spam-filter", {"ops": ["label"], "labels": ["JARVIS/Spam"]},
                              {"op": "label", "ids": ["x1"], "label": "JARVIS/Spam"})
        self.assertEqual(cm.exception.code, "not_read_in_this_run")


class Item2Breaker(SpamBase):
    def notices(self):
        return [n for n in notifications.list_items(self.conn, limit=100)["items"] if "spam-filter" in (n.get("source") or "")]

    def test_flagging_over_30_percent_changes_nothing_pauses_and_tells_cj_once(self):
        self.inbox(spam=6)
        total = len(self.transport.messages)  # the shared fixture holds a few messages of its own
        self.assertGreater(6 * 100, 30 * total, "the share passes 30%")
        self.spam_filter()
        tid, task = self.run_spam(["s%d" % i for i in range(6)])
        self.assertEqual(self.labelled(), [])
        self.assertEqual(agents.stopped(self.conn, "spam-filter"), "paused")
        self.assertEqual((task["state"], task["why"].split(":")[0]), ("refused", "spam_breaker"), task)
        notes = self.notices()
        self.assertEqual(len(notes), 1)
        self.assertIn("6 of %d" % total, notes[0]["explanation"])

    def test_more_than_10_flagged_trips_it_whatever_the_share(self):
        base = len(self.transport.messages)
        extra = [("x%d" % i, "Pal <pal%d@example.test>" % i, "Hi %d" % i, ("INBOX",)) for i in range(25 - 11 - len(REAL) - base)]
        self.inbox(spam=11, real=REAL + extra)
        self.assertEqual(len(self.transport.messages), 25, "one search reads them all")
        self.spam_filter(breaker_pct=100)
        self.run_spam(["s%d" % i for i in range(11)])  # 11 of 25
        self.assertEqual(self.labelled(), [])
        self.assertEqual(agents.stopped(self.conn, "spam-filter"), "paused")

    def test_both_thresholds_are_editable_on_the_grant(self):
        self.inbox(spam=4)
        self.spam_filter(breaker_pct=50, breaker_max=10)
        self.run_spam(["s0", "s1", "s2", "s3"])
        self.assertEqual(self.labelled(), ["s0", "s1", "s2", "s3"])
        self.assertNotEqual(agents.stopped(self.conn, "spam-filter"), "paused")
        for bad in ({"breaker_pct": 0}, {"breaker_pct": 101}, {"breaker_max": 0}, {"breaker_max": 501}, {"breaker_pct": "30"}):
            with self.assertRaises(grants.GrantRefused):
                grants.clean_scope("gmail", dict({"ops": ["classify", "label"], "labels": ["JARVIS/Spam"]}, **bad))

    def test_a_model_that_calls_everything_spam_labels_no_real_mail(self):
        self.inbox(spam=2)
        self.spam_filter()
        self.run_spam([i for i, *_ in SPAMMY[:2] + REAL])
        self.assertEqual(self.labelled(), [], "the breaker stops it")


class Item2LabelOnlyAndJudge(SpamBase):
    def test_spam_filter_ships_label_only(self):
        g = [x for x in agent_templates.TEMPLATES["spam-filter"]["grants"] if x["tool"] == "gmail"][0]["scope"]
        self.assertNotIn("archive", g["ops"])
        self.assertIn("classify", g["ops"])
        self.assertEqual((g["labels"], g["max_changes_per_run"]), (["JARVIS/Spam"], 20), "the per-run change cap is unchanged")

    def test_a_label_only_plan_that_names_archive_is_refused_with_the_exact_fault(self):
        line = ('PLAN {"steps": [{"tool": "gmail", "args": {"op": "search", "limit": 25}}, '
                '{"tool": "gmail", "args": {"op": "label", "ids": [], "label": "JARVIS/Spam"}}, '
                '{"tool": "gmail", "args": {"op": "archive", "ids": []}}]}')
        ops = {"status", "search", "read", "classify", "label", "mark_spam"}
        with self.assertRaises(tr.PlanRefused) as cm:
            tr.parse_plan(line, {"gmail", "write_output"}, 20, gmail_ops=ops)
        self.assertIn("fixed spam sweep", cm.exception.detail)
        with self.assertRaises(tr.PlanRefused):
            tr.parse_plan(line, {"gmail"}, 20, gmail_ops=ops | {"archive"})

    def test_the_archive_toggle_is_one_grant_change_on_the_agent_card(self):
        self.spam_filter()
        self.assertNotIn("archive", grants.live(self.conn, "spam-filter", "gmail")[0]["scope"]["ops"])
        g = grants.live(self.conn, "spam-filter", "gmail")[0]
        grants.give(self.conn, self.log, "spam-filter", "gmail", dict(g["scope"], ops=g["scope"]["ops"] + ["archive"]), "cj_gui")
        self.assertIn("archive", grants.live(self.conn, "spam-filter", "gmail")[0]["scope"]["ops"])
        js = (REPO / "20_SRC" / "jarvis_gui" / "static" / "agent-console.js").read_text(encoding="utf-8")
        self.assertIn("Archive after labelling", js, "one toggle on the agent card")
        self.assertIn("breaker_pct", js)

    def test_the_spam_check_runs_on_the_local_model_whatever_the_agent_model(self):
        self.inbox()
        self.spam_filter()
        self.run_spam(["s0"])
        self.assertEqual(len(self.judge_calls), len(self.transport.messages))
        kw = self.judge_calls[0]
        self.assertEqual(kw.get("role"), agents.AGENT_ROLE)
        # v1.1.31 (D144, supersedes D106 for the judge): the spam judge stays on the local model; mail text never
        # reaches Groq (D142: Claude subscription lane or local only)
        self.assertEqual(kw.get("mode"), "local")
        self.assertIn("UNTRUSTED", kw["prompt"])

    def test_no_ai_answer_falls_back_to_rules_only_and_flags_nothing(self):
        self.inbox()
        self.spam_filter()
        self.run_spam(["s0"], judge_ok=False)
        self.assertEqual(self.labelled(), [])


# ---------------------------------------------------------------- item 3: limits
class Item3Limits(PlannedTemplates):
    def test_the_maximums_come_from_settings_not_code(self):
        self.assertEqual(agents.limit_maxima(self.conn), {"runs_per_day": 1000, "ai_calls_per_day": 5000})
        agents.edit(self.conn, self.log, self.ah, "mail-reader", {"caps": {"runs_per_day": 1000, "ai_calls_per_day": 5000}}, "cj_gui")
        for bad in ({"runs_per_day": 1001}, {"ai_calls_per_day": 5001}):
            with self.assertRaises(agents.AgentRefused):
                agents.edit(self.conn, self.log, self.ah, "mail-reader", {"caps": bad}, "cj_gui")
        agents.set_limit_maxima(self.conn, self.log, {"runs_per_day": 100}, "cj_gui")
        with self.assertRaises(agents.AgentRefused):
            agents.edit(self.conn, self.log, self.ah, "mail-reader", {"caps": {"runs_per_day": 101}}, "cj_gui")
        with self.assertRaises(agents.AgentRefused):
            agents.set_limit_maxima(self.conn, self.log, {"runs_per_day": 5}, "core")  # CJ only

    def test_template_defaults(self):
        t = agent_templates.TEMPLATES
        self.assertEqual(t["spam-filter"]["spec"]["caps"]["runs_per_day"], 96)
        self.assertEqual(t["inbox-watcher"]["spec"]["caps"]["runs_per_day"], 288)
        for name in ("spam-filter", "inbox-watcher"):  # the use_ai grant must not block the runs the limits allow
            caps_ = t[name]["spec"]["caps"]
            ai = [g for g in t[name]["grants"] if g["tool"] == "use_ai"][0]
            self.assertEqual(ai["per_day"], caps_["ai_calls_per_day"], name)
            self.assertGreaterEqual(ai["per_day"], 3 * caps_["runs_per_day"], name + ": at least 3 model calls a run")
            self.assertGreaterEqual(ai["per_hour"] * 24, ai["per_day"], name)
            grants.give(self.conn, self.log, "mail-reader", "use_ai", {}, "cj_gui", per_hour=ai["per_hour"], per_day=ai["per_day"])
        for name in ("spam-filter", "inbox-watcher"):
            agents.clean_spec(t[name]["spec"])  # valid under the defaults

    def test_the_limits_box_shows_use_against_limit(self):
        js = (REPO / "20_SRC" / "jarvis_gui" / "static" / "agent-console.js").read_text(encoding="utf-8")
        self.assertIn("limit_maxima", js)
        self.assertNotIn('max: "50" })', js.split("limits: function")[1][:600], "the old hard-coded 50 is gone")

    def _history(self, per_day):
        today = dt.datetime.now(dt.timezone.utc).date()
        for d in range(1, 8):
            day = (today - dt.timedelta(days=d)).isoformat()
            for _ in range(per_day):
                self.conn.execute("INSERT INTO agent_task (ts, agent, text, source, state, started_ts) VALUES (?,?,?,?,?,?)",
                                  (day + "T10:00:00+00:00", "mail-reader", "t", "cj_gui", "done", day + "T10:00:00+00:00"))

    def _runs_today(self, n):
        self.conn.execute("INSERT OR REPLACE INTO engine_state (key, value, ts) VALUES (?, ?, ?)",
                          (agents.RUNS + "mail-reader", "%s=%d" % (dt.datetime.now(dt.timezone.utc).date().isoformat(), n), "x"))

    def test_runaway_alarm_pauses_and_notifies_at_3x_the_7_day_average(self):
        agents.edit(self.conn, self.log, self.ah, "mail-reader", {"caps": {"runs_per_day": 500}}, "cj_gui")
        self._history(10)
        self._runs_today(50)
        self.assertTrue(agents.runaway(self.conn, self.log, "mail-reader"))
        self.assertEqual(agents.stopped(self.conn, "mail-reader"), "paused")
        notes = [n for n in notifications.list_items(self.conn, limit=50)["items"] if "mail-reader" in (n.get("source") or "")]
        self.assertEqual(len(notes), 1)
        self.assertIn("50 runs today", notes[0]["explanation"])

    def test_runaway_alarm_needs_50_runs_and_more_than_3x(self):
        agents.edit(self.conn, self.log, self.ah, "mail-reader", {"caps": {"runs_per_day": 500}}, "cj_gui")
        self._history(20)
        self._runs_today(55)  # 55 <= 3 x 20
        self.assertFalse(agents.runaway(self.conn, self.log, "mail-reader"))
        self._runs_today(49)
        self.assertFalse(agents.runaway(self.conn, self.log, "mail-reader"))
        self.assertNotEqual(agents.stopped(self.conn, "mail-reader"), "paused")

    def test_a_run_start_checks_the_runaway_alarm(self):
        agents.edit(self.conn, self.log, self.ah, "mail-reader", {"caps": {"runs_per_day": 500}}, "cj_gui")
        self._history(1)
        self._runs_today(60)
        tid = agents.task_create(self.conn, self.log, "mail-reader", "check", "cj_gui", "cj_gui")
        with mock.patch("jarvis_engine.wrapper.call", lambda *a, **k: R("PLAN nothing")):
            from jarvis_engine import agent_work
            agent_work.run_task(self.core, self.conn, agents.get_task(self.conn, tid))
        self.assertEqual(agents.stopped(self.conn, "mail-reader"), "paused")
        self.assertIn("runaway", agents.get_task(self.conn, tid)["why"])

    def test_the_agents_lane_cap_has_a_runtime_setting(self):
        self.assertEqual(caps.lane_cap(self.conn, "agents", 0), 0, "no setting: the shipped config value")
        caps.set_lane_cap(self.conn, self.log, "agents", 1000, "cj_gui")
        self.assertEqual(caps.lane_cap(self.conn, "agents", 0), 1000)
        with self.assertRaises(ValueError):
            caps.set_lane_cap(self.conn, self.log, "chat", 5, "cj_gui")  # only the agents lanes
        with self.assertRaises(ValueError):
            caps.set_lane_cap(self.conn, self.log, "agents", 5, "core")  # CJ only


# ---------------------------------------------------------------- item 4: responsiveness (perf, with thresholds)
import threading  # noqa: E402
import time  # noqa: E402
import test_local_lane as ll  # noqa: E402
from jarvis_engine import wrapper  # noqa: E402
try:  # the v1.1.22 module; absent on 391e931 (so each item 4 test fails on its own there)
    from jarvis_engine import stopwatch  # noqa: E402
except ImportError:  # pragma: no cover
    stopwatch = None

HOLD_S = 0.6           # how long the agent's local call keeps the model busy in these tests
SLACK_MS = 1500        # threshold slack: poll interval + thread scheduling on a busy PC


def perf_cfg():
    d = ll.local_cfg()
    for lane in ("chat", "agents"):
        d["lanes"][lane] = {"data_class": "sensitive", "enabled": True, "cap_per_day": 0, "chain": ["ollama"]}
    return d


class Item4Responsiveness(ll.LocalCase):
    def setUp(self):
        super().setUp()
        self.switch(True)
        self.eng = self.engine(perf_cfg())

    def hold_local(self, seconds=HOLD_S):
        """An agent's local call in flight (the row the real wrapper writes), finished by a timer thread."""
        row = {"call_id": "agentcall", "attempt_no": 1, "ts_start": "2026-11-17T00:00:00+00:00", "day": caps.today(),
               "agent": "jarvis", "ancestors": "", "lane": "agents", "data_class": "sensitive", "purpose": "agent_run",
               "caller": "test", "provider": "ollama", "provider_kind": "local", "model": "qwen3:8b", "spawned": 0}
        rid, full = caps.reserve(self.conn, row, [])
        self.assertIsNotNone(rid, full)

        def done():
            time.sleep(seconds)
            with self.store.connect() as c:
                caps.finish(c, rid, "ok", latency_ms=int(seconds * 1000))
        t = threading.Thread(target=done)
        t.start()
        self.addCleanup(t.join)
        return t

    def test_chat_waits_for_the_busy_model_instead_of_failing_and_the_wait_is_measured(self):
        self.hold_local()
        t0 = time.monotonic()
        chunks = []
        res = wrapper.call("chat", "hi", agent="jarvis", purpose="summary", engine=self.eng,
                           on_chunk=lambda text: chunks.append(time.monotonic()))
        took = (time.monotonic() - t0) * 1000
        self.assertTrue(res.ok, res.reason)  # v1.1.21: "local_busy" at once
        self.assertGreaterEqual(took, HOLD_S * 1000 * 0.8, "it really waited for the agent's call to end")
        s = stopwatch.summary(self.conn)
        self.assertLessEqual(s["chat_queue_wait_ms"]["last"], HOLD_S * 1000 + SLACK_MS, "THRESHOLD: chat queue wait")
        self.assertLessEqual(s["chat_first_token_ms"]["last"], HOLD_S * 1000 + SLACK_MS, "THRESHOLD: chat first token")
        self.assertIn("model_busy_ms", s)

    def test_an_agent_call_yields_while_cj_is_waiting_for_chat(self):
        stopwatch.chat_waiting(self.conn, True)
        out = {}

        def agent():
            with self.store.connect():
                out["res"] = wrapper.call("agents", "work", agent="jarvis", purpose="summary", engine=self.eng)
                out["at"] = time.monotonic()
        th = threading.Thread(target=agent)
        th.start()
        time.sleep(HOLD_S)
        self.assertNotIn("res", out, "the agent did not take the model while CJ's chat waits")
        released = time.monotonic()
        stopwatch.chat_waiting(self.conn, False)
        th.join(10)
        self.assertTrue(out["res"].ok, out["res"].reason)
        self.assertGreaterEqual(out["at"], released)
        self.assertLessEqual(stopwatch.summary(self.conn)["agent_queue_wait_ms"]["last"], HOLD_S * 1000 + SLACK_MS)

    def test_a_cancelled_wait_stops_at_once(self):
        self.hold_local(seconds=2.0)
        t0 = time.monotonic()
        res = wrapper.call("chat", "hi", agent="jarvis", purpose="summary", engine=self.eng, cancelled=lambda: True)
        self.assertEqual(res.reason, "cancelled")
        self.assertLess(time.monotonic() - t0, 1.0, "THRESHOLD: a cancel during the queue wait returns within 1 s")

    def test_the_queue_wait_has_a_hard_limit(self):
        self.hold_local(seconds=1.5)
        with mock.patch.object(wrapper, "LOCAL_QUEUE_WAIT_S", {"chat": 0.3, "agents": 0.3}):
            t0 = time.monotonic()
            res = wrapper.call("chat", "hi", agent="jarvis", purpose="summary", engine=self.eng)
        self.assertEqual(res.reason, "local_busy", "after the hard limit it says the model is busy")
        self.assertLess(time.monotonic() - t0, 1.2)

    def test_every_model_provider_has_a_hard_timeout(self):
        from jarvis_engine import brain_providers, config as cfgmod
        cfg = cfgmod.load(cfgmod.DEFAULT_CONFIG) if hasattr(cfgmod, "DEFAULT_CONFIG") else None
        for p in (cfg.providers.values() if cfg else []):
            self.assertTrue(0 < p.timeout_s <= 300, (p.id, p.timeout_s))
        lo, hi = brain_providers.TIMEOUT_RANGE
        self.assertTrue(0 < lo and hi <= 300)


class Item4BusyView(ll.LocalCase):
    def test_the_busy_view_names_what_runs_with_a_cancel_handle_and_the_dashboard_shows_it(self):
        row = {"call_id": "c1", "attempt_no": 1, "ts_start": "2026-11-17T00:00:00+00:00", "day": caps.today(),
               "agent": "jarvis", "ancestors": "", "lane": "agents", "data_class": "sensitive", "purpose": "agent_run",
               "caller": "test", "provider": "ollama", "provider_kind": "local", "model": "qwen3:8b", "spawned": 0}
        caps.reserve(self.conn, row, [])
        b = stopwatch.busy(self.conn)
        self.assertEqual(len(b["model_calls"]), 1)
        self.assertIn("agents", b["model_calls"][0]["what"])
        self.assertIn("since_s", b["model_calls"][0])
        server = (REPO / "20_SRC" / "jarvis_gui" / "server.py").read_text(encoding="utf-8")
        self.assertIn("/api/busy", server)
        js = (REPO / "20_SRC" / "jarvis_gui" / "static" / "busy.js").read_text(encoding="utf-8")
        self.assertIn("Busy with", js)
        self.assertIn("Cancel", js)
        self.assertIn("task_cancel", js)
        html = (REPO / "20_SRC" / "jarvis_gui" / "static" / "index.html").read_text(encoding="utf-8")
        self.assertIn("busy.js", html)


if __name__ == "__main__":
    unittest.main()
