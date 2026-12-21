"""Notification Center persistence, migration, deduplication and explicit actions."""
import sqlite3
import json
import unittest
import sys
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20_SRC"))
from jarvis_engine import actionlog, accounts, backup, db, keystore, notifications
from jarvis_gui.runtime import RuntimeView

BASE = 1_800_000_000


def at_version(conn, target):
    conn.execute("CREATE TABLE schema_version(version INTEGER NOT NULL,applied TEXT NOT NULL)")
    for version, statements in db.MIGRATIONS:
        if version > target:
            break
        for statement in statements:
            conn.execute(statement)
        conn.execute("INSERT INTO schema_version VALUES(?, 'fixture')", (version,))


class NotificationStore(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        db.migrate(self.conn)

    def tearDown(self):
        self.conn.close()

    def test_dedupe_persistence_and_explicit_read_snooze_dismiss(self):
        a = notifications.emit(self.conn, source="calendar", category="meeting", source_key="event-1",
                               title="Meeting", explanation="Starts soon.", now=BASE)
        b = notifications.emit(self.conn, source="calendar", category="meeting", source_key="event-1",
                               title="Meeting", explanation="Starts soon.", now=BASE + 30)
        self.assertTrue(a["created"])
        self.assertFalse(b["created"])
        self.assertEqual(a["id"], b["id"])
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM notification").fetchone()[0], 1)
        self.assertEqual(notifications.list_items(self.conn, now=BASE + 31)["unread"], 1)
        notifications.act(self.conn, {"action": "read", "id": a["id"]}, now=BASE + 40)
        self.assertEqual(notifications.list_items(self.conn, now=BASE + 41)["unread"], 0)
        notifications.act(self.conn, {"action": "snooze", "id": a["id"],
                                       "until_utc": "2027-01-15T08:30:00Z"}, now=BASE + 50)
        self.assertEqual(notifications.list_items(self.conn, now=BASE + 60)["items"][0]["snoozed_until"], "2027-01-15T08:30:00Z")
        notifications.act(self.conn, {"action": "dismiss", "id": a["id"]}, now=BASE + 70)
        self.assertEqual(notifications.list_items(self.conn, now=BASE + 71)["items"], [])

    def test_rate_limit_settings_and_quiet_hours_across_midnight(self):
        notifications.update_settings(self.conn, {"rate_per_minute": 1, "quiet_start": "22:00", "quiet_end": "08:00"})
        first = notifications.emit(self.conn, source="test", category="test", source_key="a", title="A", explanation="A", now=BASE)
        limited = notifications.emit(self.conn, source="test", category="test", source_key="b", title="B", explanation="B", now=BASE + 1)
        self.assertTrue(first["created"])
        self.assertTrue(limited["rate_limited"])
        cfg = notifications.settings(self.conn)
        self.assertTrue(notifications.quiet_now(cfg, 23 * 60))
        self.assertTrue(notifications.quiet_now(cfg, 7 * 60))
        self.assertFalse(notifications.quiet_now(cfg, 12 * 60))
        with self.assertRaises(ValueError):
            notifications.update_settings(self.conn, {"retention_days": 0})

    def test_monitor_warning_updates_resolves_and_new_occurrence_is_distinct(self):
        warning = {"key": "disk_low_C:", "severity": "critical", "message": "Disk is low."}
        notifications.sync_monitor(self.conn, [warning], now=BASE)
        original = self.conn.execute("SELECT id FROM notification").fetchone()[0]
        notifications.sync_monitor(self.conn, [warning], now=BASE + 10)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM notification").fetchone()[0], 1)
        self.assertEqual(self.conn.execute("SELECT duplicate_count FROM notification").fetchone()[0], 1)
        notifications.sync_monitor(self.conn, [], now=BASE + 20)
        self.assertEqual(self.conn.execute("SELECT source_state FROM notification WHERE id=?", (original,)).fetchone()[0], "resolved")
        notifications.sync_monitor(self.conn, [warning], now=BASE + 30)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM notification").fetchone()[0], 2)

    def test_task_reminder_is_moved_to_center_once(self):
        reminder = {"id": "task-uuid", "title": "Review plan", "reminder_utc": "2026-11-09T14:00:00Z"}
        once = notifications.ingest_task_reminders(self.conn, [reminder], now=BASE)
        twice = notifications.ingest_task_reminders(self.conn, [reminder], now=BASE + 10)
        self.assertEqual(len(once), 1)
        self.assertEqual(twice, [])
        self.assertEqual(notifications.list_items(self.conn, now=BASE + 20)["unread"], 1)

    def test_v24_open_alerts_migrate_once_into_notification_center(self):
        conn = sqlite3.connect(":memory:")
        at_version(conn, 24)
        conn.execute("INSERT INTO alert(ts,node,code,level,state,count,last_ts) VALUES('2026-11-09T00:00:00Z','jarvis','service_restarted','warn','open',3,'2026-11-09T00:01:00Z')")
        for statement in db.MIGRATIONS[24][1]:
            conn.execute(statement)
        conn.execute("INSERT INTO schema_version VALUES(25,'fixture')")
        row = conn.execute("SELECT priority,source_key,title,explanation,duplicate_count FROM notification").fetchone()
        self.assertEqual(row, ("high", "legacy-alert-1", "System alert: service_restarted", "Existing warn alert for jarvis", 3))
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM notification").fetchone()[0], 1)
        notifications.sync_monitor(conn, [], now=BASE)
        self.assertEqual(conn.execute("SELECT source_state FROM notification").fetchone()[0], "current")
        conn.close()

    def test_cleanup_only_removes_resolved_or_dismissed_expired_items(self):
        old = notifications.emit(self.conn, source="test", category="test", source_key="old", title="Old", explanation="old", now=BASE)
        notifications.act(self.conn, {"action": "read", "id": old["id"]}, now=BASE + 10)
        notifications.act(self.conn, {"action": "dismiss", "id": old["id"]}, now=BASE + 20)
        live = notifications.emit(self.conn, source="test", category="test", source_key="live", title="Live", explanation="live", now=BASE + 30)
        error = notifications.emit(self.conn, source="test", category="test", source_key="error", title="Error", explanation="error", state="error", now=BASE + 30)
        self.assertEqual(len(notifications.list_items(self.conn, now=BASE + 30 + 91 * 86400)["items"]), 2)
        self.assertEqual(set(row[0] for row in self.conn.execute("SELECT id FROM notification")), {live["id"], error["id"]})

    def test_backup_overdue_success_and_failure_status_transitions(self):
        RuntimeView._sync_backup_notification_status(self.conn, notifications)
        row = self.conn.execute("SELECT source_state,title FROM notification WHERE source='backup'").fetchone()
        self.assertEqual(row, ("stale", "Backup is overdue"))
        log = actionlog.ActionLog(self.conn, ["jarvis", backup.NODE])
        log.write("job_run", backup.NODE, "scheduler", code="ok", detail="file=fixture,offsite=off")
        RuntimeView._sync_backup_notification_status(self.conn, notifications)
        self.assertEqual(self.conn.execute("SELECT source_state FROM notification WHERE source='backup'").fetchone()[0], "resolved")
        log.write("job_run", backup.NODE, "scheduler", code="failed", detail="fixture failure")
        RuntimeView._sync_backup_notification_status(self.conn, notifications)
        self.assertEqual(self.conn.execute("SELECT source_state FROM notification WHERE source='backup' AND source_state='error'").fetchone()[0], "error")

    def test_gmail_status_uses_local_credentials_only_and_redacts_failures(self):
        account_id = "a" * 32
        permissions = {key: key == "read" for key in accounts.SCOPES}
        self.conn.execute("INSERT INTO connected_account(id,label,client_id,permissions,revision,status,token_ref) VALUES(?,?,?,?,1,'connected',NULL)",
                          (account_id, "Fixture Gmail", "fixture.apps.googleusercontent.com", json.dumps(permissions)))
        class GoodBackend:
            def read(self, target):
                if target.endswith("/client"):
                    return b"fixture-client-secret"
                return json.dumps({"refresh_token": "fixture-refresh-token"}).encode("utf-8")
        with mock.patch("jarvis_engine.keystore.WinCredBackend", GoodBackend):
            RuntimeView._sync_gmail_notification_status(None, self.conn, notifications)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM notification WHERE source='gmail'").fetchone()[0], 0)
        self.conn.execute("UPDATE connected_account SET status='pending' WHERE id=?", (account_id,))
        with mock.patch("jarvis_engine.keystore.WinCredBackend", GoodBackend):
            RuntimeView._sync_gmail_notification_status(None, self.conn, notifications)
        row = self.conn.execute("SELECT title,explanation,source_state FROM notification WHERE source='gmail'").fetchone()
        self.assertEqual(row[0], "Gmail connection needs attention")
        self.assertNotIn("fixture", " ".join(row))
        self.assertEqual(row[2], "error")
        class MissingBackend:
            def read(self, _target):
                raise keystore.KeyStoreUnavailable("fixture")
        with mock.patch("jarvis_engine.keystore.WinCredBackend", MissingBackend):
            RuntimeView._sync_gmail_notification_status(None, self.conn, notifications)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM notification WHERE source='gmail'").fetchone()[0], 1)
        self.assertEqual(self.conn.execute("SELECT source_state FROM notification WHERE source='gmail'").fetchone()[0], "unavailable")


if __name__ == "__main__":
    unittest.main()
