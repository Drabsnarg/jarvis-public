import sqlite3
import unittest
from datetime import datetime,timedelta,timezone
from jarvis_engine import capture,commitments,db

class CommitmentTests(unittest.TestCase):
    def setUp(self):self.conn=sqlite3.connect(":memory:");db.migrate(self.conn)
    def tearDown(self):self.conn.close()
    def test_owed_waiting_link_tasks_and_notification_lifecycle(self):
        due=(datetime.now(timezone.utc)+timedelta(days=3)).isoformat().replace("+00:00","Z")
        row=commitments.add(self.conn,{"text":"Send reviewed quote","direction":"owed","owner":"CJ","contact":"Mira","source":"dashboard","due_at":due,"next_followup":due})
        self.assertEqual(commitments.list_items(self.conn,"owed")[0]["id"],row["id"])
        self.assertEqual(commitments.list_items(self.conn,"waiting"),[])
        self.assertEqual(self.conn.execute("SELECT title FROM personal_task WHERE id=?",(row["linked_task_id"],)).fetchone()[0],"Send reviewed quote")
        self.assertEqual(self.conn.execute("SELECT source FROM notification WHERE source_key=?",(row["id"],)).fetchone()[0],"commitments")
        changed=commitments.update(self.conn,row["id"],{"status":"fulfilled"})
        self.assertEqual(changed["status"],"fulfilled")
        self.assertEqual(self.conn.execute("SELECT source_state FROM notification WHERE source_key=?",(row["id"],)).fetchone()[0],"resolved")
    def test_waiting_person_requires_owner_and_dates_are_timezone_aware(self):
        body={"text":"Send the sample","direction":"waiting","owner":"Lee","contact":"Lee","source":"gmail","due_at":None,"next_followup":None}
        row=commitments.add(self.conn,body)
        self.assertEqual(commitments.list_items(self.conn,"waiting")[0]["owner"],"Lee")
        body["owner"]=""
        with self.assertRaises(ValueError):commitments.add(self.conn,body)
        body["owner"]="Lee";body["due_at"]="2026-11-10T10:00:00"
        with self.assertRaises(ValueError):commitments.add(self.conn,body)

    def test_capture_link_due_views_and_resolution_update_related_records(self):
        past=(datetime.now(timezone.utc)-timedelta(days=2)).isoformat().replace("+00:00","Z")
        due=(datetime.now(timezone.utc)+timedelta(days=2)).isoformat().replace("+00:00","Z")
        cap=capture.add(self.conn,{"content":"Send the onboarding findings","category":"commitment","source":"situation"})
        soon=commitments.add(self.conn,{"text":"Send the onboarding findings","direction":"owed","owner":"CJ","contact":"","source":"capture","due_at":due,"next_followup":due,"capture_id":cap["id"]})
        old=commitments.add(self.conn,{"text":"Review overdue draft","direction":"waiting","owner":"Rae","contact":"","source":"manual","due_at":past,"next_followup":past})
        self.assertEqual(soon["capture_id"],cap["id"]);self.assertEqual(commitments.list_items(self.conn,"due_soon")[0]["id"],soon["id"]);self.assertEqual(commitments.list_items(self.conn,"overdue")[0]["id"],old["id"])
        self.assertEqual(capture.list_items(self.conn)[0]["status"],"active")
        commitments.update(self.conn,soon["id"],{"status":"fulfilled"})
        self.assertEqual(self.conn.execute("SELECT status FROM personal_task WHERE id=?",(soon["linked_task_id"],)).fetchone()[0],"completed")
        self.assertEqual(self.conn.execute("SELECT status FROM capture_item WHERE id=?",(cap["id"],)).fetchone()[0],"done")
        self.assertEqual(commitments.list_items(self.conn,"completed")[0]["id"],soon["id"])
    
if __name__=="__main__":unittest.main()
