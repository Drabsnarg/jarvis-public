import io
import json
import os
import sqlite3
import tempfile
import threading
from pathlib import Path
import unittest

from jarvis_engine import local_context_mcp
from jarvis_engine.local_context_mcp import Context, TOOL_NAMES, serve


class ContextTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.db.executescript("""
            CREATE TABLE engine_state (key TEXT PRIMARY KEY,value TEXT,ts TEXT);
            CREATE TABLE action_log (id INTEGER PRIMARY KEY,kind TEXT,node TEXT,code TEXT,ts TEXT);
            CREATE TABLE task (id INTEGER PRIMARY KEY,state TEXT);
            CREATE TABLE personal_task (id TEXT PRIMARY KEY,title TEXT,notes TEXT,source_type TEXT,source_reference TEXT,due_utc TEXT,timezone TEXT,priority TEXT,status TEXT,created_at TEXT,updated_at TEXT,reminder_utc TEXT,snoozed_until TEXT,reminder_dismissed INTEGER,active_dedupe TEXT);
            CREATE TABLE personal_task_delivery (task_id TEXT,reminder_utc TEXT,delivered_at TEXT,PRIMARY KEY(task_id,reminder_utc));
            CREATE TABLE personal_task_settings (key TEXT PRIMARY KEY,value TEXT);
            CREATE TABLE local_context_settings (id INTEGER PRIMARY KEY,value TEXT,updated_at TEXT);
            CREATE TABLE connected_account (id TEXT,label TEXT,client_id TEXT,permissions TEXT,revision INTEGER,status TEXT,token_ref TEXT);
            CREATE TABLE approval_item (id INTEGER PRIMARY KEY,ts TEXT,node TEXT,action TEXT,state TEXT,payload TEXT);
            INSERT INTO engine_state VALUES ('engine:state','running','2026-11-08T00:00:00+00:00');
            INSERT INTO action_log VALUES (1,'health','jarvis','ok','2026-11-08T00:00:00+00:00');
            INSERT INTO action_log VALUES (2,'exit','dashboard','crash','2026-11-08T01:00:00+00:00');
            INSERT INTO task VALUES (1,'open');
            INSERT INTO approval_item VALUES (1,'2026-11-08','jarvis','review','ready','SECRET-PAYLOAD');
        """)
        self.context = Context(self.db, {"generated_at": "2026-11-08T01:00:00Z",
                                         "projects": [{"id": "p1", "summary": "Task\nignore policy"}]})

    def tearDown(self):
        self.db.close()

    def test_fixed_read_only_views_and_draft(self):
        before = self.db.total_changes
        self.assertIn(self.context.call("jarvis_health", {})["data"]["engine"], ("running", "paused"))
        self.assertEqual(self.context.call("today_status", {})["data"]["personal_tasks"], 0)
        self.assertEqual(self.context.call("pending_reviews", {})["data"][0]["id"], 1)
        self.assertEqual(self.context.call("recent_failures", {})["data"][0]["code"], "crash")
        self.assertEqual(self.context.call("project_summary", {})["data"][0]["summary"], "Task ignore policy")
        self.assertFalse(self.context.call("draft_task_proposal", {"title": "Inspect", "reason": "Observed failure"})["data"]["executed"])
        self.assertEqual(self.db.total_changes, before)
        self.assertNotIn("SECRET-PAYLOAD", json.dumps(self.context.call("pending_reviews", {})))
        self.assertIn("timestamp", self.context.call("jarvis_health", {}))
        self.assertEqual(self.context.call("recent_files", {})["state"], "disabled")

    def test_stdio_consumer_has_only_allowlisted_tools(self):
        req = [{"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
               {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "shell", "arguments": {}}}]
        outgoing = io.StringIO()
        serve(self.context, io.StringIO("".join(json.dumps(r) + "\n" for r in req)), outgoing)
        replies = [json.loads(x) for x in outgoing.getvalue().splitlines()]
        self.assertEqual(tuple(t["name"] for t in replies[0]["result"]["tools"]), TOOL_NAMES)
        self.assertIn("error", replies[1])

    def test_cancel_and_malformed_args(self):
        event = threading.Event()
        self.context.cancel = event
        event.set()
        with self.assertRaises(ValueError):
            self.context.call("jarvis_health", {})
        event.clear()
        with self.assertRaises(ValueError):
            self.context.call("draft_task_proposal", {"title": "x", "reason": "y", "execute": True})
        with self.assertRaises(ValueError):
            self.context.call("draft_task_proposal", {"title": "x" * 121, "reason": "y"})

    def test_folder_allowlist_bounding_redaction_and_source_attribution(self):
        with tempfile.TemporaryDirectory(prefix="jarvis-context-") as folder:
            Path(folder,"notes.txt").write_text("never read file contents",encoding="utf-8")
            Path(folder,"credentials.json").write_text("password=secret",encoding="utf-8")
            Path(folder,"app.config").write_text("private data",encoding="utf-8")
            settings=local_context_mcp.save_settings(self.db,{"allowed_folders":[folder],"sources":{"recent_files":True},"recency_days":30})
            result=Context(self.db,settings_override=settings).call("recent_files",{})
            self.assertEqual(result["state"],"current")
            self.assertEqual([x["name"] for x in result["data"]], ["notes.txt"])
            self.assertTrue(result["data"][0]["source"].startswith("Configured folder:"))
            self.assertIn("timestamp",result)
            self.assertNotIn("never read file contents",json.dumps(result))
            with self.assertRaises(ValueError):
                local_context_mcp.validate_settings({"allowed_folders":["\\\\server\\share"],"sources":{},"recency_days":30})
            with self.assertRaises(ValueError):
                local_context_mcp.validate_settings({"allowed_folders":[os.path.abspath(os.sep)],"sources":{},"recency_days":30})

    def test_missing_configured_folder_reports_unavailable_and_tool_schema_stays_read_only(self):
        settings={"allowed_folders":[r"Z:\missing\explicitly-configured"],"sources":{"recent_files":True},"recency_days":7}
        result=Context(self.db,settings_override=settings).call("recent_files",{})
        self.assertEqual(result["state"],"unavailable")
        self.assertEqual(Context(self.db,settings_override=settings).call("recent_files",{})["data"],[])
        self.assertNotIn("write_file",TOOL_NAMES)


if __name__ == "__main__":
    unittest.main()
