"""D156 (B1, B2, B7): the delegate-and-report loop.

- B1: a task CJ started from a chat card gets ONE template reply in chat when it ends (code-written, no model call, by a
  writer that is not chat's answer path); exactly once, across passes and a restart; a Clear never lets a reused message
  id receive the old report; a mail-derived or memory-using task never has its result or evidence text quoted.
- B2: the confirm click stays CJ-only; the link row is written in the same transaction as the task; a read-only chat
  facts tool answers "how is that going" from the task record (steps, current step, children), no evidence text.
- B7: waiting_on_cj(conn, task) says where CJ acts and what happens after, from code only; the agent page carries it.
- schema 52 (chat_task) upgrades an older database and keeps its link rows fixed.
"""
import json
import sqlite3
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20_SRC"))
from engine_support import FakeKeyBackend, forbid_network_and_spawn, temp_home  # noqa: E402
from runtime_support import FakeClock  # noqa: E402
from test_local_lane import FakeLocal  # noqa: E402
from test_sphere_grants import tiny_registry  # noqa: E402
from jarvis_engine import actionlog, agents, chat, config, core, db, job_checkpoint, local, pause, task_record, wrapper  # noqa: E402
from jarvis_engine.keystore import KeyStore  # noqa: E402

RESULT = "RESULT_SENTINEL_9f3"
EVIDENCE = "EVIDENCE_SENTINEL_77a"
ARGS = "ARGS_SENTINEL_c01"
WHY = "WHY_SENTINEL_5be"


def report_mod():
    from jarvis_engine import chat_report  # imported inside the tests: a missing module fails each test, not collection
    return chat_report


class Base(unittest.TestCase):
    def setUp(self):
        self._iso = forbid_network_and_spawn()
        self._iso.__enter__()
        self.addCleanup(self._iso.__exit__, None, None, None)
        h = temp_home()
        self.base, self.home, self.vols = h.__enter__()
        self.addCleanup(h.__exit__, None, None, None)
        self.store = db.Store(self.home, self.base, self.vols)
        self.fake = FakeLocal("ok")
        self.c = core.Core(self.home, tiny_registry(), allowed_base=self.base, resolver=self.vols, clock=FakeClock(),
                           cfg=config.load(), grace_s=1.0, jobs={}, models_engine=self.engine())
        self.c.start()
        self.addCleanup(self.c.shutdown)
        self.conn = self.c.conn
        self.log = actionlog.ActionLog(self.conn, ())
        local.switch(self.conn, self.log, True, "cj_cli")
        self.ah = agents.Home(self.home, self.base, self.vols)
        agents.create(self.conn, self.log, self.ah, {"name": "planner"}, "cj_gui")

    def engine(self):
        return wrapper.Engine(config.load(), self.store, pause.PauseSwitch(self.store), KeyStore(FakeKeyBackend({})),
                              transport=lambda *a: (500, b""), runner=lambda *a: (1, ""), local_transport=self.fake)

    def ask(self, text):
        mid = chat.send(self.conn, self.log, text, "cj_gui", origin=None)
        self.c.tick()
        self.assertTrue(self.c.settle(10))
        return mid, chat.history(self.conn)[-1]

    def chat_task(self, text="Plan Friday"):
        """A task started the real way: a drafted card and CJ's confirm click. Returns (card row, task id)."""
        self.fake.text = 'Sure.\nDRAFT_TASK {"agent": "planner", "text": "%s"}' % text
        _, card = self.ask("Have planner do it")
        tid = chat.confirm(self.conn, self.log, self.ah, card["id"], "cj_gui")
        return card, tid

    def finish(self, tid, state="done", why="ok", result=RESULT, steps=1):
        agents.task_state(self.conn, tid, state, why=why, result=result, steps=steps)

    def record(self, tid, taint=None):
        task_record.create(self.conn, tid, "planner", "goal text",
                           [{"tool": "web_search", "op": None, "args": {"q": ARGS}, "check_kind": "tool_ok"}])
        task_record.finish_step(self.conn, tid, 1, True, {"ok": True, "view": EVIDENCE})
        if taint is not None:
            task_record.set_state(self.conn, tid, "done", taint=taint)

    def jarvis_rows(self):
        return [m for m in chat.history(self.conn) if m["role"] == "jarvis"]

    def reports(self):
        return [m for m in self.jarvis_rows() if "Open its record" in m["text"] or "Waiting on you" in m["text"]]


class Link(Base):
    def test_confirm_writes_the_link_with_the_task(self):
        card, tid = self.chat_task()
        row = self.conn.execute("SELECT task_id, qid, question_id, reply_id, reported_ts, report_id FROM chat_task").fetchall()
        gen = (self.conn.execute("SELECT value FROM engine_state WHERE key = ?", (chat.GEN_KEY,)).fetchone() or [""])[0]
        self.assertEqual(row, [(tid, "%s:%d" % (gen, card["id"]), card["reply_to"], card["id"], None, None)])

    def test_a_failed_link_leaves_no_task_and_the_card_waiting(self):
        self.fake.text = 'Sure.\nDRAFT_TASK {"agent": "planner", "text": "Plan"}'
        _, card = self.ask("do it")
        with mock.patch.object(report_mod(), "link_task", side_effect=sqlite3.IntegrityError("boom")):
            with self.assertRaises(sqlite3.IntegrityError):
                chat.confirm(self.conn, self.log, self.ah, card["id"], "cj_gui")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM agent_task").fetchone()[0], 0)
        self.assertEqual(chat.history(self.conn)[-1]["draft_state"], "waiting")

    def test_confirm_stays_cj_only(self):
        self.fake.text = 'Sure.\nDRAFT_TASK {"agent": "planner", "text": "Plan"}'
        _, card = self.ask("do it")
        for actor in ("core", "agent", "schedule"):
            with self.assertRaises(chat.ChatRefused):
                chat.confirm(self.conn, self.log, self.ah, card["id"], actor)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM agent_task").fetchone()[0], 0)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM chat_task").fetchone()[0], 0)

    def test_a_task_not_started_from_chat_has_no_link(self):
        agents.task_create(self.conn, self.log, "planner", "x", "cj_gui", "cj_gui")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM chat_task").fetchone()[0], 0)


class Report(Base):
    def test_one_report_across_two_passes_and_a_restart(self):
        r = report_mod()
        card, tid = self.chat_task()
        self.assertEqual(r.report_pass(self.conn, self.log), 0, "a queued task has nothing to report")
        self.finish(tid)
        self.assertEqual(r.report_pass(self.conn, self.log), 1)
        self.assertEqual(r.report_pass(self.conn, self.log), 0)
        again = self.store.open()  # a restart: a new connection on the same file
        try:
            self.assertEqual(r.report_pass(again, actionlog.ActionLog(again, ())), 0)
        finally:
            again.close()
        reports = self.reports()
        self.assertEqual(len(reports), 1)
        link = self.conn.execute("SELECT reported_ts, report_id FROM chat_task WHERE task_id = ?", (tid,)).fetchone()
        self.assertEqual(link[1], reports[0]["id"])
        self.assertIsNotNone(link[0])
        self.assertEqual((reports[0]["role"], reports[0]["state"], reports[0]["reply_to"]), ("jarvis", "done", card["id"]))
        self.assertTrue(reports[0]["text"].startswith("Your task for planner"), reports[0]["text"])
        self.assertIn("Agents", reports[0]["text"])
        self.assertIn("Tasks", reports[0]["text"])

    def test_the_core_tick_writes_it_without_a_model_call(self):
        card, tid = self.chat_task()
        self.finish(tid)
        calls = len(self.fake.__dict__.get("calls", []))
        self.c.tick()
        self.assertTrue(self.c.settle(10))
        self.assertEqual(len(self.reports()), 1)
        self.c.tick()
        self.assertTrue(self.c.settle(10))
        self.assertEqual(len(self.reports()), 1)
        self.assertEqual(len(self.fake.__dict__.get("calls", [])), calls)

    def test_every_terminal_state_is_reported_once(self):
        r = report_mod()
        for state in ("failed", "refused", "cancelled", "dropped"):
            with self.subTest(state=state):
                card, tid = self.chat_task("task " + state)
                self.finish(tid, state, why="paused")
                self.assertEqual(r.report_pass(self.conn, self.log), 1)
                text = self.reports()[-1]["text"]
                self.assertIn(("Task %d" % tid) if False else "planner", text)

    def test_clear_then_a_reused_id_never_gets_the_old_report(self):
        r = report_mod()
        card, tid = self.chat_task()
        chat.clear(self.conn, self.log, "cj_gui")
        self.fake.text = "Hello again."
        _, answer = self.ask("a new question")
        self.assertEqual(answer["id"], card["id"], "the fixture reuses the old card's id")
        self.finish(tid)
        self.assertEqual(r.report_pass(self.conn, self.log), 1)
        report = self.reports()[-1]
        self.assertIsNone(report["reply_to"])
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM chat_message WHERE reply_to = ?", (answer["id"],)).fetchone()[0], 0)

    def test_mail_tainted_task_never_quotes_result_or_evidence(self):
        r = report_mod()
        card, tid = self.chat_task()
        self.record(tid, taint=[job_checkpoint.MAIL_MARKER])
        self.finish(tid, why=WHY)
        r.report_pass(self.conn, self.log)
        text = self.reports()[-1]["text"]
        for sentinel in (RESULT, EVIDENCE, ARGS, WHY):
            self.assertNotIn(sentinel, text)
        self.assertIn("1 of 1", text, "state and counts only")

    def test_a_task_that_used_memory_never_quotes(self):
        r = report_mod()
        card, tid = self.chat_task()
        self.record(tid)
        self.finish(tid)
        with mock.patch("jarvis_engine.memory_facts.task_used", return_value=[1]):
            r.report_pass(self.conn, self.log)
        text = self.reports()[-1]["text"]
        for sentinel in (RESULT, EVIDENCE, ARGS):
            self.assertNotIn(sentinel, text)

    def test_a_missing_record_fails_closed(self):
        r = report_mod()
        card, tid = self.chat_task()
        self.finish(tid)  # no task_record row: the taint is unknown
        r.report_pass(self.conn, self.log)
        self.assertNotIn(RESULT, self.reports()[-1]["text"])

    def test_a_clean_task_shows_a_short_redacted_result(self):
        r = report_mod()
        card, tid = self.chat_task()
        self.record(tid, taint=[])
        self.finish(tid, result=RESULT + " key sk-ABCDEFGHIJKLMNOPQRSTUVWX12345 " + "x" * 3000)
        r.report_pass(self.conn, self.log)
        text = self.reports()[-1]["text"]
        self.assertIn(RESULT, text)
        self.assertNotIn("sk-ABCDEFGHIJKLMNOPQRSTUVWX12345", text)
        self.assertLess(len(text), 1500)

    def test_a_task_held_on_cj_is_reported_once_and_not_again_when_it_ends(self):
        r = report_mod()
        card, tid = self.chat_task()
        agents.task_state(self.conn, tid, "queued", why="waiting_paused")
        self.assertEqual(r.report_pass(self.conn, self.log), 1)
        self.assertIn("Waiting on you", self.reports()[-1]["text"])
        self.finish(tid)
        self.assertEqual(r.report_pass(self.conn, self.log), 0)
        self.assertEqual(len(self.reports()), 1)

    def test_a_wait_that_ends_by_itself_is_not_reported(self):
        r = report_mod()
        card, tid = self.chat_task()
        agents.task_state(self.conn, tid, "queued", why="waiting_provider:cap")
        self.assertEqual(r.report_pass(self.conn, self.log), 0)

    def test_the_report_is_not_written_by_the_answer_path(self):
        src = (Path(__file__).resolve().parents[1] / "20_SRC" / "jarvis_engine" / "chat_report.py").read_text(encoding="utf-8")
        for word in ("models_engine", "wrapper", "brain", ".answer(", "send("):
            self.assertNotIn(word, src)


class Progress(Base):
    def test_the_progress_tool_has_steps_and_children_and_no_evidence(self):
        card, tid = self.chat_task()
        self.record(tid)
        agents.task_state(self.conn, tid, "running")
        task_record.add_step(self.conn, tid, "helper", "web_fetch", None, {"url": ARGS}, origin="added", parent_step=1)
        text = chat.TOOLS["task_progress"](self.conn, self.c)
        self.assertIn("planner", text)
        self.assertIn("web_search", text)
        self.assertIn("pass", text)
        self.assertIn("helper", text, "the child's rows")
        self.assertIn("step", text)
        for sentinel in (EVIDENCE, ARGS, "goal text"):
            self.assertNotIn(sentinel, text)
        self.assertIn("task_progress", chat.facts(self.conn, self.c))

    def test_a_task_not_started_from_chat_is_not_listed(self):
        agents.task_create(self.conn, self.log, "planner", "x", "cj_gui", "cj_gui")
        self.assertNotIn("Task", chat.TOOLS["task_progress"](self.conn, self.c).replace("No chat", ""))


class Waiting(Base):
    def task(self, tid):
        return agents.get_task(self.conn, tid)

    def test_a_pending_send_card(self):
        r = report_mod()
        card, tid = self.chat_task()
        self.finish(tid)
        self.assertIsNone(r.waiting_on_cj(self.conn, self.task(tid)))
        self.conn.execute("INSERT INTO send_proposal (id, agent, task_id, account_id, draft_id, preview, digest, expires, state, "
                          "card, created) VALUES ('p1','planner',?,'a','d','{}','x',?,'pending',NULL,?)",
                          (tid, time.time() + 600, time.time()))
        text = r.waiting_on_cj(self.conn, self.task(tid))
        self.assertIn("Notifications", text)
        self.assertIn("sent once", text)
        self.conn.execute("UPDATE send_proposal SET expires = ?", (time.time() - 5,))
        self.assertIsNone(r.waiting_on_cj(self.conn, self.task(tid)), "an expired card is not waited on")

    def test_gmail_sign_in_failed(self):
        from jarvis_engine import gmail_auth
        r = report_mod()
        card, tid = self.chat_task()
        with mock.patch.object(gmail_auth, "agent_paused", return_value=True):
            text = r.waiting_on_cj(self.conn, self.task(tid))
        self.assertIn(gmail_auth.FIX, text)

    def test_cap_and_budget(self):
        r = report_mod()
        for why in ("cap", "ai_budget"):
            card, tid = self.chat_task("t " + why)
            self.finish(tid, "refused", why=why)
            text = r.waiting_on_cj(self.conn, self.task(tid))
            self.assertIn("Limits", text)

    def test_waiting_provider_resumes_on_its_own(self):
        r = report_mod()
        card, tid = self.chat_task()
        agents.task_state(self.conn, tid, "queued", why="waiting_provider:x")
        self.assertIn("on its own", r.waiting_on_cj(self.conn, self.task(tid)))

    def test_paused_says_resume(self):
        r = report_mod()
        card, tid = self.chat_task()
        agents.task_state(self.conn, tid, "queued", why="waiting_paused")
        text = r.waiting_on_cj(self.conn, self.task(tid))
        self.assertIn("Resume", text)
        self.assertIn("planner", text)

    def test_nothing_to_wait_for(self):
        r = report_mod()
        card, tid = self.chat_task()
        self.assertIsNone(r.waiting_on_cj(self.conn, self.task(tid)))
        self.finish(tid)
        self.assertIsNone(r.waiting_on_cj(self.conn, self.task(tid)))

    def test_the_agent_page_carries_it(self):
        from jarvis_gui import runtime
        card, tid = self.chat_task()
        agents.task_state(self.conn, tid, "queued", why="waiting_paused")
        view = runtime.RuntimeView(self.home, self.base, self.vols)
        self.addCleanup(view.close)
        d = view.agent_detail("planner")
        row = [t for t in d["tasks"] if t["id"] == tid][0]
        self.assertIn("Resume", row["waiting_on_cj"])
        js = (Path(__file__).resolve().parents[1] / "20_SRC" / "jarvis_gui" / "static" / "agent-console.js").read_text(encoding="utf-8")
        self.assertIn("Waiting on you", js)


class Migration(unittest.TestCase):
    def test_52_upgrades_an_older_database(self):
        h = temp_home()
        base, home, vols = h.__enter__()
        self.addCleanup(h.__exit__, None, None, None)
        conn = sqlite3.connect(":memory:", isolation_level=None)
        with mock.patch.object(db, "MIGRATIONS", [m for m in db.MIGRATIONS if m[0] <= 51]):
            db.migrate(conn)
        conn.execute("INSERT INTO agent_task (ts, agent, text, source) VALUES ('t', 'a', 'x', 'chat')")
        self.assertEqual(db.migrate(conn), db.SCHEMA_VERSION)
        self.assertGreaterEqual(db.SCHEMA_VERSION, 52)
        conn.execute("INSERT INTO chat_task (task_id, qid, question_id, reply_id) VALUES (1, 'g:2', 1, 2)")
        conn.execute("UPDATE chat_task SET reported_ts = 't', report_id = 5 WHERE task_id = 1")
        for sql in ("UPDATE chat_task SET report_id = 6", "UPDATE chat_task SET reported_ts = 'u'",
                    "UPDATE chat_task SET qid = 'x'", "DELETE FROM chat_task"):
            with self.subTest(sql=sql):
                with self.assertRaises(sqlite3.IntegrityError):
                    conn.execute(sql)
        self.assertEqual(conn.execute("SELECT report_id FROM chat_task").fetchone()[0], 5)


if __name__ == "__main__":
    unittest.main()
