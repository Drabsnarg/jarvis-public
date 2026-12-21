"""D159: the morning brief (daily-driver set).

One code-written brief over calendar, mail, tasks and pending cards; no model call; delivered once per local day at a
CJ-set time as a LOCAL notification (counts only), never off the PC; on demand with /morning; degrades cleanly when
Gmail or Calendar is not connected. Reuses situation(), notifications (quiet hours), chat_report.waiting_on_cj, engine_state.
"""
import datetime as dt
import json
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20_SRC"))
from engine_support import forbid_network_and_spawn, temp_home  # noqa: E402
from jarvis_engine import actionlog, agents, chat, db, notifications  # noqa: E402

BODY = "BODY_SENTINEL_91c"
SNIPPET = "SNIPPET_SENTINEL_42d"
TASK_TEXT = "TASKTEXT_SENTINEL_7aa"
RESULT = "RESULT_SENTINEL_5e1"
WHY = "WHY_SENTINEL_d00"
DESC = "DESCRIPTION_SENTINEL_b13"
GUEST = "guest.sentinel@example.invalid"
SENTINELS = (BODY, SNIPPET, TASK_TEXT, RESULT, WHY, DESC, GUEST)
SUBJECT = "Invoice question?"
SRC = Path(__file__).resolve().parents[1] / "20_SRC" / "jarvis_engine" / "morning_brief.py"


def mb():
    from jarvis_engine import morning_brief  # inside the tests: a missing module fails each test, not collection
    return morning_brief


def local(h, m=0, day=9):
    return dt.datetime(2026, 12, day, h, m).astimezone()


def data(gmail="connected", calendar="current", events=None, replies=None, unread=None):
    return {"connected": True, "generated_at": "2026-12-09T13:00:00+00:00", "sources": {},
            "gmail_brief": {"state": gmail, "fetched_at": "x", "important_unread": unread if unread is not None else
                            [{"subject": SUBJECT, "account": "Gmail account 1", "received": "2026-12-09T07:00:00Z",
                              "body": BODY, "snippet": SNIPPET}],
                            "needs_reply": replies if replies is not None else
                            [{"subject": "Re: lunch", "account": "Gmail account 1", "received": "2026-12-09T06:00:00Z",
                              "snippet": SNIPPET}]},
            "calendar": {"state": calendar, "items": events if events is not None else
                         [{"title": "Standup", "start": "2026-12-09T09:00:00-05:00", "end": "2026-12-09T09:30:00-05:00",
                           "description": DESC, "attendees": [GUEST]},
                          {"title": "Holiday", "start": "2026-12-09", "end": "2026-12-10"}]}}


class Base(unittest.TestCase):
    def setUp(self):
        self._iso = forbid_network_and_spawn()
        self._iso.__enter__()
        self.addCleanup(self._iso.__exit__, None, None, None)
        h = temp_home()
        self.base, self.home, self.vols = h.__enter__()
        self.addCleanup(h.__exit__, None, None, None)
        self.conn = self.open()

    def open(self):
        """A fresh Store and connection on the same database = a restart."""
        conn = db.Store(self.home, self.base, self.vols).open()
        self.addCleanup(conn.close)
        return conn

    def task(self, state, agent="planner", finished=None, why="", result=None, text=TASK_TEXT):
        cur = self.conn.execute(
            "INSERT INTO agent_task (ts, agent, text, source, state, why, result, finished_ts) VALUES (?,?,?,?,?,?,?,?)",
            ("2026-12-09T10:00:00+00:00", agent, text, "chat", state, why, result, finished))
        self.conn.commit()
        return cur.lastrowid

    def settings(self, **values):
        log = actionlog.ActionLog(self.conn, ())
        return mb().save_settings(self.conn, log, values, "cj_gui")

    def notes(self):
        return notifications.list_items(self.conn, maintain=False)["items"]

    def everything_stored(self):
        rows = [tuple(r) for r in self.conn.execute("SELECT key, value FROM engine_state")]
        rows += [tuple(r) for r in self.conn.execute("SELECT title, explanation FROM notification")]
        return json.dumps(rows)


class Settings(Base):
    def test_default_is_off_with_a_morning_time(self):
        s = mb().settings(self.conn)
        self.assertEqual((s["enabled"], s["time"]), (False, "08:00"))

    def test_only_cj_can_change_it(self):
        log = actionlog.ActionLog(self.conn, ())
        for actor in ("core", "agent", "planner", "chat", "", None):
            with self.assertRaises(PermissionError):
                mb().save_settings(self.conn, log, {"enabled": True, "time": "07:30"}, actor)
        self.assertFalse(mb().settings(self.conn)["enabled"])
        self.settings(enabled=True, time="07:30")
        self.assertEqual(mb().settings(self.conn), {"enabled": True, "time": "07:30"})
        row = self.conn.execute("SELECT actor, code FROM action_log WHERE kind='setting' AND code='morning_brief'").fetchone()
        self.assertEqual(tuple(row), ("cj_gui", "morning_brief"))

    def test_bad_values_are_refused(self):
        log = actionlog.ActionLog(self.conn, ())
        for bad in ({"time": "8am"}, {"time": "25:00"}, {"enabled": "yes"}, {"other": 1}, "x", {}):
            with self.assertRaises(ValueError):
                mb().save_settings(self.conn, log, bad, "cj_gui")


class Schedule(Base):
    def test_off_by_default_never_delivers(self):
        self.assertFalse(mb().due(self.conn, local(12)))

    def test_not_before_the_time_then_due_and_catches_up_late(self):
        self.settings(enabled=True, time="09:00")
        self.assertFalse(mb().due(self.conn, local(8, 59)))
        self.assertTrue(mb().due(self.conn, local(9, 0)))
        self.assertTrue(mb().due(self.conn, local(15, 30)), "a PC started late still gets today's brief")

    def test_quiet_hours_hold_it_until_they_end_the_same_day(self):
        notifications.update_settings(self.conn, {"quiet_start": "22:00", "quiet_end": "08:00"})
        self.settings(enabled=True, time="06:00")
        self.assertFalse(mb().due(self.conn, local(7, 59)))
        self.assertTrue(mb().due(self.conn, local(8, 0)), "the quiet end is the first moment it may be sent")

    def test_a_time_inside_quiet_hours_is_not_sent_at_night(self):
        notifications.update_settings(self.conn, {"quiet_start": "22:00", "quiet_end": "08:00"})
        self.settings(enabled=True, time="23:00")
        self.assertFalse(mb().due(self.conn, local(23, 30)))

    def test_delivers_once_then_no_more_that_day_even_after_a_restart_or_a_time_change(self):
        self.settings(enabled=True, time="08:00")
        self.assertEqual(mb().deliver_if_due(self.conn, lambda: data(), local(9)), "delivered")
        self.assertEqual(mb().deliver_if_due(self.conn, lambda: data(), local(9, 1)), "not_due")
        again = self.open()  # restart
        self.assertEqual(mb().deliver_if_due(again, lambda: data(), local(10)), "not_due")
        self.settings(time="10:30")  # CJ moves the time after delivery
        self.assertEqual(mb().deliver_if_due(again, lambda: data(), local(11)), "not_due")
        self.assertEqual(len([n for n in self.notes() if n["category"] == "brief"]), 1)

    def test_next_day_delivers_again(self):
        self.settings(enabled=True, time="08:00")
        mb().deliver_if_due(self.conn, lambda: data(), local(9))
        self.assertEqual(mb().deliver_if_due(self.conn, lambda: data(), local(9, day=10)), "delivered")
        self.assertEqual(len([n for n in self.notes() if n["category"] == "brief"]), 2)

    def test_two_passes_racing_still_make_one_notification(self):
        self.settings(enabled=True, time="08:00")
        other = self.open()
        results = [mb().deliver_if_due(self.conn, lambda: data(), local(9)),
                   mb().deliver_if_due(other, lambda: data(), local(9))]
        self.assertEqual(sorted(results), ["delivered", "not_due"])

    def test_an_unreadable_situation_does_not_use_up_the_day(self):
        self.settings(enabled=True, time="08:00")
        self.assertEqual(mb().deliver_if_due(self.conn, lambda: {"connected": False}, local(9)), "deferred")
        with self.assertRaises(RuntimeError):
            mb().deliver_if_due(self.conn, mock.Mock(side_effect=RuntimeError("boom")), local(9))
        self.assertEqual(mb().deliver_if_due(self.conn, lambda: data(), local(9, 5)), "delivered")

    def test_a_missing_connector_still_delivers_once_in_degraded_form(self):
        self.settings(enabled=True, time="08:00")
        self.assertEqual(mb().deliver_if_due(self.conn, lambda: data(gmail="no_account", calendar="consent_required"),
                                             local(9)), "delivered")
        note = [n for n in self.notes() if n["category"] == "brief"][0]
        self.assertIn("Gmail", note["explanation"])
        self.assertIn("not connected", note["explanation"])

    def test_the_notification_is_local_counts_only_and_leaks_nothing(self):
        self.settings(enabled=True, time="08:00")
        self.task("running")
        self.task("done", finished="2026-12-09T11:00:00+00:00", result=RESULT, why=WHY)
        mb().deliver_if_due(self.conn, lambda: data(), local(9))
        note = [n for n in self.notes() if n["category"] == "brief"][0]
        self.assertEqual((note["source"], note["priority"]), ("morning_brief", "normal"))
        text = note["title"] + " " + note["explanation"]
        for secret in SENTINELS + (SUBJECT, "Re: lunch", "Standup"):
            self.assertNotIn(secret, text)
        self.assertRegex(note["explanation"], r"2 events")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM action_log WHERE kind IN ('send','mail')").fetchone()[0], 0)
        for secret in SENTINELS + (SUBJECT, "Standup"):
            self.assertNotIn(secret, self.everything_stored())


class Content(Base):
    def build(self, d=None, now=None):
        m = mb()
        return m.build(d or data(), m.task_facts(self.conn, now or local(9)), now or local(9))

    def test_calendar_has_times_and_titles_and_nothing_else(self):
        text = self.build()
        self.assertIn("09:00 Standup", text)
        self.assertIn("All day Holiday", text)
        for secret in (DESC, GUEST):
            self.assertNotIn(secret, text)

    def test_empty_calendar_says_so_and_is_not_confused_with_missing(self):
        text = self.build(data(calendar="empty", events=[]))
        self.assertIn("No events today", text)
        self.assertNotIn("not connected", text)

    def test_mail_shows_counts_and_subject_lines_but_never_bodies(self):
        text = self.build()
        self.assertIn("1 important unread", text)
        self.assertIn("1 possible reply", text)
        self.assertIn(SUBJECT, text)
        self.assertIn("Re: lunch", text)
        self.assertNotIn(BODY, text)
        self.assertNotIn(SNIPPET, text)

    def test_missing_gmail_and_calendar_say_which_and_where_to_connect(self):
        text = self.build(data(gmail="no_account", calendar="not_configured", events=[], replies=[], unread=[]))
        self.assertIn("Gmail is not connected", text)
        self.assertIn("Calendar is not connected", text)
        self.assertRegex(text, r"Gmail is not connected[^\n]*dashboard[^\n]*Gmail")
        self.assertRegex(text, r"Calendar is not connected[^\n]*dashboard[^\n]*Calendar")
        self.assertNotIn("0 events", text)
        only_mail = self.build(data(calendar="consent_required", events=[]))
        self.assertIn("Calendar is not connected", only_mail)
        self.assertNotIn("Gmail is not connected", only_mail)

    def test_tasks_done_since_yesterday_running_and_waiting_on_cj(self):
        done = self.task("done", agent="planner", finished=local(8, day=8).astimezone(dt.timezone.utc).isoformat(timespec="seconds"),
                         result=RESULT, why=WHY)
        old = self.task("done", agent="oldie", finished=local(8, day=6).astimezone(dt.timezone.utc).isoformat(timespec="seconds"))
        run = self.task("running", agent="scout")
        held = self.task("queued", agent="helper", why="waiting_paused")
        text = self.build()
        self.assertIn("Task %d (planner)" % done, text)
        self.assertNotIn("Task %d (oldie)" % old, text)
        self.assertIn("Task %d (scout)" % run, text)
        self.assertRegex(text, r"Waiting on you[\s\S]*helper[\s\S]*Resume")
        self.assertIn("Task %d (helper)" % held, text)
        for secret in (TASK_TEXT, RESULT, WHY):
            self.assertNotIn(secret, text)

    def test_nothing_to_report_says_so(self):
        text = self.build()
        self.assertIn("No agent tasks", text)

    def test_pending_cards_and_approvals_are_counted(self):
        self.conn.execute("INSERT INTO agent_card (ts, agent, kind, title, body) VALUES (?,?,?,?,?)",
                          ("2026-12-09T10:00:00+00:00", "planner", "task", "T", "B"))
        self.conn.commit()
        self.assertRegex(self.build(), r"Pending cards and approvals: 1")

    def test_an_unreadable_task_source_degrades_instead_of_failing(self):
        m = mb()
        with mock.patch.object(m, "task_facts", side_effect=RuntimeError("x")):
            self.assertIn("Tasks: could not be read", m.text(data(), self.conn, local(9)))


class NoModelNoOutbound(Base):
    def test_source_has_no_model_network_or_send_path(self):
        src = SRC.read_text(encoding="utf-8")
        for needle in ("import brain", "brain_providers", "anthropic", "openai", "ollama", "local_models", "claude_cli",
                       "codex_cli", "urllib", "http.client", "requests", "smtplib", "socket", "subprocess", "outbound",
                       "send_cards", "self_send", "alerts.deliver", "ntfy", "push"):
            self.assertNotIn(needle, src, needle)

    def test_delivery_runs_with_network_and_spawn_forbidden(self):
        self.settings(enabled=True, time="08:00")  # setUp already forbids network and spawn
        self.assertEqual(mb().deliver_if_due(self.conn, lambda: data(), local(9)), "delivered")


class ChatCommand(Base):
    def test_morning_requests_are_recognised(self):
        for text in ("/morning", "/MORNING", "morning brief", "show me my morning brief please"):
            self.assertTrue(chat.is_morning_request(text), text)
        for text in ("/brief", "daily brief", "good morning", "/morning on", "/websearch best morning brief podcast"):
            self.assertFalse(chat.is_morning_request(text), text)

    def test_the_worker_path_answers_with_one_plain_sentence(self):
        self.assertIn("/morning", chat.MORNING_IN_DASHBOARD)

    def test_commands_parse_for_on_off_and_time(self):
        self.assertEqual(chat.morning_command("/morning on"), {"enabled": True})
        self.assertEqual(chat.morning_command("/morning on 07:15"), {"enabled": True, "time": "07:15"})
        self.assertEqual(chat.morning_command("/morning off"), {"enabled": False})
        self.assertEqual(chat.morning_command("/morning time 6:05"), {"time": "06:05"})
        self.assertIsNone(chat.morning_command("/morning"))
        self.assertIsNone(chat.morning_command("morning brief"))
        self.assertEqual(chat.morning_command("/morning on banana"), "bad")


class Wiring(unittest.TestCase):
    """The dashboard: /morning in chat (answered at send time, mail-marked, no model), CJ-only settings through chat,
    the scheduled pass, the Situation field. Built on the same fakes as the /brief tests."""

    def setUp(self):
        from test_brief_gui_answer import BriefCase
        self.case = BriefCase("setUp")
        self.case.setUp()
        self.addCleanup(self.case.doCleanups)

    def test_morning_in_chat_is_answered_at_send_with_the_new_sections_and_no_model(self):
        c = self.case
        c.connect()
        made, rows = c.gui_reply("/morning")
        text = rows[-1]["text"]
        self.assertTrue(text.startswith("Morning brief"))
        for part in ("Today's calendar", "Mail needing attention", "Tasks", "Pending cards and approvals"):
            self.assertIn(part, text)
        self.assertIn("Important question?", text)
        c.assert_no_model_and_no_mutation()

    def test_the_old_brief_is_unchanged_by_this_feature(self):
        c = self.case
        _, rows = c.gui_reply("/brief")
        self.assertTrue(rows[-1]["text"].startswith("Daily Operations Brief"))

    def test_morning_without_gmail_or_calendar_names_both_and_where_to_connect(self):
        _, rows = self.case.gui_reply("/morning")
        self.assertIn("Gmail is not connected", rows[-1]["text"])
        self.assertIn("Calendar is not connected", rows[-1]["text"])

    def test_chat_command_sets_the_schedule_and_is_logged_as_cj_gui(self):
        c = self.case
        v = c.view()
        _, rows = c.gui_reply("/morning on 07:30", view=v)
        self.assertIn("07:30", rows[-1]["text"])
        with c.c.store.connect() as conn:
            self.assertEqual(mb().settings(conn), {"enabled": True, "time": "07:30"})
        _, rows = c.gui_reply("/morning off", view=v)
        with c.c.store.connect() as conn:
            self.assertFalse(mb().settings(conn)["enabled"])
        c.assert_no_model_and_no_mutation()

    def test_the_worker_path_never_reads_a_source_for_morning(self):
        c = self.case
        _, row = c.engine_reply("/morning")
        self.assertEqual(row["text"], chat.MORNING_IN_DASHBOARD)

    def test_scheduled_pass_delivers_once_and_a_second_pass_does_not(self):
        c = self.case
        c.connect()
        v = c.view()
        with c.c.store.connect() as conn:
            mb().save_settings(conn, actionlog.ActionLog(conn, ()), {"enabled": True, "time": "00:00"}, "cj_gui")
            notifications.update_settings(conn, {"quiet_start": "00:00", "quiet_end": "00:00"})  # quiet hours off
        self.assertEqual(v.morning_brief("scheduled")["result"], "delivered")
        self.assertEqual(v.morning_brief("scheduled")["result"], "not_due")
        with c.c.store.connect() as conn:
            n = conn.execute("SELECT COUNT(*) FROM notification WHERE source='morning_brief'").fetchone()[0]
        self.assertEqual(n, 1)
        c.assert_no_model_and_no_mutation()

    def test_the_situation_carries_the_brief_status_for_the_dashboard(self):
        v = self.case.view()
        s = v.situation()
        self.assertEqual(set(s["morning_brief"]), {"enabled", "time", "last_day"})


if __name__ == "__main__":
    unittest.main()
