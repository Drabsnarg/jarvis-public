import sqlite3
import unittest
from datetime import datetime,timedelta,timezone
from jarvis_engine import capture,commitments,contacts,db

class ContactsTests(unittest.TestCase):
    def setUp(self):self.conn=sqlite3.connect(":memory:");db.migrate(self.conn)
    def tearDown(self):self.conn.close()
    def add(self,name="Mira Chen"):
        return contacts.add(self.conn,{"name":name,"organization":"Cedar Labs","notes":"Prefers concise updates","last_interaction":None,"follow_up":None})["contact"]
    def test_same_name_requires_explicit_separate_record(self):
        first=self.add();values={"name":" mira   chen ","organization":"Other","notes":"Different person","last_interaction":None,"follow_up":None}
        preview=contacts.add(self.conn,values)
        self.assertTrue(preview["requires_confirmation"]);self.assertEqual(len(contacts.list_items(self.conn)),1)
        second=contacts.add(self.conn,values,allow_duplicate=True)["contact"]
        self.assertNotEqual(first["id"],second["id"]);self.assertEqual(len(contacts.list_items(self.conn)),2)
    def test_contact_links_to_waiting_commitment_and_task(self):
        person=self.add("Alex Rivera");due=(datetime.now(timezone.utc)+timedelta(days=2)).isoformat().replace("+00:00","Z")
        item=commitments.add(self.conn,{"text":"Review the quote","direction":"waiting","owner":"Alex Rivera","contact":"Alex Rivera","contact_id":person["id"],"source":"dashboard","due_at":due,"next_followup":due})
        self.assertEqual(item["contact_id"],person["id"])
        self.assertEqual(self.conn.execute("SELECT contact_id FROM personal_task WHERE id=?",(item["linked_task_id"],)).fetchone()[0],person["id"])
        self.assertEqual(contacts.list_items(self.conn)[0]["open_commitments"],1)
    def test_capture_task_can_link_contact_without_merging(self):
        person=self.add("Pat Kim")
        item=capture.add(self.conn,{"content":"Ask Pat to review","category":"task","source":"situation","contact_id":person["id"]})
        self.assertEqual(item["contact_id"],person["id"])
        self.assertEqual(self.conn.execute("SELECT contact_id FROM personal_task WHERE id=?",(item["linked_task_id"],)).fetchone()[0],person["id"])

    def test_interaction_history_updates_last_contact_and_relationship_counts(self):
        person=self.add("Sam Lee")
        meeting=contacts.add_interaction(self.conn,person["id"],{"kind":"meeting","summary":"Discussed Cedar launch","source":"manual"})
        self.assertEqual(meeting["source_reference"],"");self.assertEqual(contacts.history(self.conn,person["id"])[0]["summary"],"Discussed Cedar launch")
        row=contacts.list_items(self.conn)[0];self.assertEqual(row["last_interaction"],meeting["occurred_at"]);self.assertEqual(row["interactions"],1)
        with self.assertRaises(ValueError):contacts.add_interaction(self.conn,person["id"],{"kind":"shell","summary":"no"})

if __name__=="__main__":unittest.main()
