"""Personal reminders are independent of agent-process recovery tasks."""
import datetime as dt
import http.client
import io
import json
import sys
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20_SRC"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import temp_home
from jarvis_engine import cli, db, notifications, personal_tasks as pt
from jarvis_gui import runtime, server


class PersonalTasks(unittest.TestCase):
    def setUp(self):
        self.tmp = temp_home()
        self.base, self.home, self.vols = self.tmp.__enter__()
        self.store = db.Store(self.home, self.base, self.vols)
        self.conn_cm = self.store.connect()
        self.conn = self.conn_cm.__enter__()

    def tearDown(self):
        self.conn_cm.__exit__(None, None, None)
        self.tmp.__exit__(None, None, None)

    def add(self, title="Call dentist", due="2026-11-10T14:00:00-05:00", **more):
        return pt.create(self.conn, dict(title=title, due_utc=due, timezone="America/New_York", **more))

    def test_migration_duplicate_create_persistence_and_views(self):
        self.assertEqual(self.conn.execute("SELECT max(version) FROM schema_version").fetchone()[0], db.SCHEMA_VERSION)
        created = self.add()
        duplicate = self.add("  CALL   dentist ")
        self.assertTrue(duplicate["duplicate"])
        self.assertEqual(duplicate["id"], created["id"])
        due = dt.datetime.fromisoformat("2026-11-10T19:00:00+00:00")
        self.assertEqual(len(pt.list_tasks(self.conn, "upcoming", now=dt.datetime(2026, 11, 9, tzinfo=dt.timezone.utc))), 1)
        # The stored UTC instant remains stable across a local zone or DST offset change.
        self.assertEqual(pt.list_tasks(self.conn)[0]["due_utc"], "2026-11-10T19:00:00Z")
        pt.act(self.conn, {"action": "complete", "id": created["id"]})
        self.assertEqual(len(pt.list_tasks(self.conn, "completed")), 1)
        pt.act(self.conn, {"action": "reopen", "id": created["id"]})
        self.assertEqual(len(pt.list_tasks(self.conn, "all")), 1)
        self.assertEqual(pt.create(self.conn, {"title": "Call dentist", "due_utc": "2026-11-10T19:00:00Z"})["duplicate"], True)

    def test_snooze_complete_edit_dismiss_delete(self):
        created = self.add()
        future = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=1)).isoformat().replace("+00:00", "Z")
        pt.act(self.conn, {"action": "snooze", "id": created["id"], "until_utc": future})
        self.assertEqual(len(pt.list_tasks(self.conn, "snoozed")), 1)
        pt.act(self.conn, {"action": "dismiss_reminder", "id": created["id"]})
        self.assertIsNone(pt.list_tasks(self.conn)[0]["reminder_utc"])
        edited = pt.act(self.conn, {"action": "edit", "id": created["id"], "title": "Call dentist office",
                                    "notes": "Ask about the appointment", "due_utc": None, "timezone": "UTC"})
        self.assertEqual(edited["title"], "Call dentist office")
        pt.act(self.conn, {"action": "delete", "id": created["id"]})
        self.assertEqual(pt.list_tasks(self.conn), [])

    def test_notification_claim_is_unique_and_quiet_hours_are_local(self):
        created = self.add(due="2026-11-09T12:00:00Z", reminder_minutes=0)
        now = dt.datetime(2026, 11, 9, 13, 0, tzinfo=dt.timezone.utc)
        self.assertEqual(pt.claim_notifications(self.conn, now, local_minutes=23 * 60), [])
        first = pt.claim_notifications(self.conn, now, local_minutes=12 * 60)
        self.assertEqual([x["id"] for x in first], [created["id"]])
        self.assertEqual(pt.claim_notifications(self.conn, now, local_minutes=12 * 60), [])

    def test_dst_instants_and_reopened_task_reminder(self):
        spring_before = self.add("Before DST jump", due="2026-03-08T01:30:00-05:00", reminder_minutes=0)
        spring_after = self.add("After DST jump", due="2026-03-08T03:30:00-04:00", reminder_minutes=0)
        tasks = {t["id"]: t for t in pt.list_tasks(self.conn)}
        self.assertEqual(tasks[spring_before["id"]]["due_utc"], "2026-03-08T06:30:00Z")
        self.assertEqual(tasks[spring_after["id"]]["due_utc"], "2026-03-08T07:30:00Z")
        pt.act(self.conn, {"action": "complete", "id": spring_before["id"]})
        pt.act(self.conn, {"action": "reopen", "id": spring_before["id"]})
        self.assertIsNotNone(pt._get(self.conn, spring_before["id"])["reminder_utc"])

    def test_authenticated_local_api_persists_separate_personal_tasks(self):
        view = runtime.RuntimeView(self.home, self.base, self.vols)
        srv = server.GuiServer(0, self.base, runtime_view=view)
        thread = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": .01}, daemon=True)
        thread.start()
        def request(method, path, body=None, token=True):
            conn = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=10)
            headers = {"Host": "127.0.0.1:%d" % srv.server_port, "Content-Type": "application/json"}
            if token:
                headers["X-Jarvis-Token"] = srv.token
            conn.request(method, path, json.dumps(body) if body is not None else None, headers)
            response = conn.getresponse()
            result = response.status, json.loads(response.read())
            conn.close()
            return result
        try:
            self.assertEqual(request("POST", "/api/personal-tasks", {"action":"create","title":"Local follow-up"}, token=False)[0], 403)
            due=(dt.datetime.now(dt.timezone.utc)+dt.timedelta(minutes=30)).isoformat()
            code, created = request("POST", "/api/personal-tasks", {"action":"create","title":"Local follow-up","source_type":"gmail_fixture","source_reference":"fixture-42","due_utc":due})
            self.assertEqual(code, 200)
            ident = created["result"]["id"]
            self.assertEqual(created["tasks"][0]["source_type"], "gmail_fixture")
            self.assertEqual(request("GET", "/api/personal-tasks?view=all")[1]["tasks"][0]["id"], ident)
            cards=request("GET","/api/useful-now")[1]["cards"]
            self.assertTrue(any(c.get("kind")=="personal_task" and c.get("task_id")==ident for c in cards))
            self.assertEqual(request("POST", "/api/personal-tasks", {"action":"complete","id":ident})[0], 200)
            self.assertEqual(request("GET", "/api/personal-tasks?view=completed")[1]["tasks"][0]["status"], "completed")
        finally:
            srv.shutdown(); srv.server_close(); thread.join(2); view.close()

    def test_tray_command_emits_one_fixture_title_once_and_no_notes(self):
        pt.update_settings(self.conn, {"quiet_start":"00:00", "quiet_end":"00:00"})
        notifications.update_settings(self.conn, {"quiet_start":"00:00", "quiet_end":"00:00"})
        now=dt.datetime.now(dt.timezone.utc)
        due=pt._iso(now-dt.timedelta(minutes=20))
        created=self.add("Fixture follow-up",due=due,reminder_minutes=0,notes="private fixture notes")
        self.conn.commit()
        class Context:
            def store(inner): return self.store
        output=io.StringIO()
        self.assertEqual(cli.cmd_task_reminders(Context(),None,output),cli.EXIT_OK)
        self.assertIn("Fixture follow-up",output.getvalue())
        self.assertNotIn("private fixture notes",output.getvalue())
        self.assertEqual(cli.cmd_task_reminders(Context(),None,io.StringIO()),cli.EXIT_OK)
        with self.store.connect() as conn:
            self.assertEqual(conn.execute("SELECT count(*) FROM personal_task_delivery WHERE task_id=?",(created["id"],)).fetchone()[0],1)
            self.assertEqual(conn.execute("SELECT count(*) FROM notification WHERE source='personal_tasks' AND title='Fixture follow-up'").fetchone()[0],1)
        self.conn_cm.__exit__(None, None, None)
        with self.store.connect() as reopened:
            self.assertEqual(reopened.execute("SELECT count(*) FROM notification WHERE source='personal_tasks' AND title='Fixture follow-up'").fetchone()[0],1)
        self.conn_cm = self.store.connect()
        self.conn = self.conn_cm.__enter__()

    def test_restart_recovery_and_missed_skip_preference(self):
        created = self.add(due="2026-11-09T10:00:00Z", reminder_minutes=0)
        # Reopening the same SQLite store preserves the pending reminder.
        self.conn_cm.__exit__(None, None, None)
        with self.store.connect() as reopened:
            due = pt.claim_notifications(reopened, dt.datetime(2026, 11, 9, 11, tzinfo=dt.timezone.utc), local_minutes=12 * 60)
        self.assertEqual(due[0]["id"], created["id"])
        self.conn_cm = self.store.connect()
        self.conn = self.conn_cm.__enter__()
        self.add("Another task", due="2026-11-09T10:00:00Z", reminder_minutes=0)
        pt.update_settings(self.conn, {"missed_behavior": "skip"})
        # This next item is not claimed after its due time when missed reminders are configured to skip.
        row = self.add("A later task", due="2026-11-09T10:00:00Z", reminder_minutes=0)
        for _ in range(3):
            self.assertEqual(pt.claim_notifications(self.conn, dt.datetime(2026, 11, 9, 12, tzinfo=dt.timezone.utc), local_minutes=12 * 60), [])
        self.assertEqual(pt._get(self.conn, row["id"])["reminder_dismissed"], 1)


if __name__ == "__main__":
    unittest.main()
