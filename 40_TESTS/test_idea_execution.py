import sqlite3
import unittest
from jarvis_engine import capture,commitments,contacts,db,idea_execution,personal_tasks

class IdeaExecutionTests(unittest.TestCase):
    def setUp(self):self.conn=sqlite3.connect(":memory:");db.migrate(self.conn)
    def tearDown(self):self.conn.close()
    def test_capture_links_evidence_decision_contact_task_and_outcome(self):
        idea=capture.add(self.conn,{"content":"Explore a Cedar onboarding guide","category":"idea","source":"situation"})
        person=contacts.add(self.conn,{"name":"Rae Chen","organization":"Cedar","notes":"","last_interaction":None,"follow_up":None})["contact"]
        task=personal_tasks.create(self.conn,{"title":"Interview onboarding users"})
        created=idea_execution.create(self.conn,{"title":"Explore a Cedar onboarding guide","stage":"captured","capture_id":idea["id"],"contact_id":person["id"],"task_id":task["id"]})
        self.assertTrue(created["created"]);item=created["item"]
        self.assertEqual(item["contact_name"],"Rae Chen");self.assertEqual(item["task_title"],"Interview onboarding users")
        same=idea_execution.create(self.conn,{"title":"Ignore edited title","stage":"captured","capture_id":idea["id"]})
        self.assertFalse(same["created"]);self.assertEqual(same["item"]["id"],item["id"])
        changed=idea_execution.update(self.conn,item["id"],{"stage":"researching","evidence":"Three user interviews requested","decision":"Interview before planning","outcome":""})
        self.assertEqual((changed["stage"],changed["evidence"],changed["decision"]),("researching","Three user interviews requested","Interview before planning"))
    def test_stage_and_foreign_links_are_bounded(self):
        with self.assertRaises(ValueError):idea_execution.create(self.conn,{"title":"X","stage":"shell"})
        with self.assertRaises(ValueError):idea_execution.create(self.conn,{"title":"X","stage":"captured","task_id":"0"*32})

    def test_full_pipeline_fields_journal_and_terminal_transition(self):
        person=contacts.add(self.conn,{"name":"Mina Park","organization":"Cedar","notes":"","last_interaction":None,"follow_up":None})["contact"]
        commitment=commitments.add(self.conn,{"text":"Validate onboarding need","direction":"owed","owner":"CJ","contact":"Mina Park","source":"manual","due_at":None,"next_followup":None,"contact_id":person["id"]})
        item=idea_execution.create(self.conn,{"title":"Onboarding guide","stage":"captured","problem":"Users repeat setup","expected_value":"Save support time","contact_id":person["id"],"commitment_id":commitment["id"]})["item"]
        self.assertEqual(item["commitment_title"],"Validate onboarding need")
        with self.assertRaises(ValueError):idea_execution.update(self.conn,item["id"],{"stage":"planned"})
        researching=idea_execution.update(self.conn,item["id"],{"stage":"researching","evidence":"Three interviews","next_action":"Ask Mina"})
        self.assertEqual(researching["next_action"],"Ask Mina")
        closed=idea_execution.update(self.conn,item["id"],{"stage":"rejected","decision":"Need not validated"})
        self.assertEqual(closed["stage"],"rejected")
        with self.assertRaises(ValueError):idea_execution.update(self.conn,item["id"],{"stage":"captured"})
        self.assertEqual([x["to_stage"] for x in idea_execution.history(self.conn,item["id"])],["rejected","researching","captured"])
        self.conn.commit();self.conn.execute("PRAGMA foreign_keys=ON")
        self.assertEqual(self.conn.execute("PRAGMA foreign_keys").fetchone()[0],1)
        with self.assertRaises(sqlite3.IntegrityError):self.conn.execute("DELETE FROM contact WHERE id=?",(person["id"],))

if __name__=="__main__":unittest.main()
