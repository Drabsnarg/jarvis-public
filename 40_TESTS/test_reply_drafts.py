import sqlite3
import unittest
from jarvis_engine import commitments,contacts,db,personal_tasks,reply_drafts

class ReplyDraftTests(unittest.TestCase):
    def setUp(self):self.conn=sqlite3.connect(":memory:");db.migrate(self.conn)
    def tearDown(self):self.conn.close()
    def test_fake_source_edit_preview_and_local_approval(self):
        fixture=reply_drafts.fixtures()["items"][0];draft=reply_drafts.create(self.conn,fixture["id"],"professional")
        self.assertEqual(draft["source"]["thread_id"],fixture["thread_id"]);self.assertEqual(draft["recipients"],[fixture["sender"]]);self.assertEqual(draft["attachments"],[])
        person=contacts.add(self.conn,{"name":"Avery Lane","organization":"Fixture Co","notes":"","last_interaction":None,"follow_up":None})["contact"]
        old=draft["digest"];edited=reply_drafts.update(self.conn,draft["id"],{"body":"I will reply after reviewing the sample.","tone":"brief","contact_id":person["id"],"commitment_id":None,"task_id":None})
        self.assertEqual(edited["contact_name"],"Avery Lane")
        self.assertEqual(len(edited["revisions"]),2)
        with self.assertRaises(ValueError):reply_drafts.approve(self.conn,draft["id"],old)
        approved=reply_drafts.approve(self.conn,draft["id"],edited["digest"])
        self.assertEqual(approved["state"],"approved");self.assertIn("No Gmail draft was created",approved["approval_note"])
        self.assertEqual(reply_drafts.list_items(self.conn)[0]["body"],"I will reply after reviewing the sample.")
    def test_fixture_allowlist_and_approved_draft_cannot_be_rewritten(self):
        with self.assertRaises(ValueError):reply_drafts.create(self.conn,"real-message-id","friendly")
        draft=reply_drafts.create(self.conn,"reply-needed-2","friendly")
        approved=reply_drafts.approve(self.conn,draft["id"],draft["digest"])
        with self.assertRaises(ValueError):reply_drafts.update(self.conn,draft["id"],{"body":"replace","tone":"brief","contact_id":None,"commitment_id":None,"task_id":None})
        self.assertEqual(approved["attachments"],["outline.pdf (fixture metadata only)"])

    def test_links_ready_review_and_soft_discard_are_persistent(self):
        contact=contacts.add(self.conn,{"name":"Avery Lane","organization":"Cedar","notes":"","last_interaction":None,"follow_up":None})["contact"]
        task=personal_tasks.create(self.conn,{"title":"Reply after reviewing sample"})
        commitment=commitments.add(self.conn,{"text":"Send a response","direction":"owed","owner":"CJ","contact":"Avery","source":"manual","due_at":None,"next_followup":None})
        draft=reply_drafts.create(self.conn,"reply-needed-1","friendly")
        edited=reply_drafts.update(self.conn,draft["id"],{"body":"Thanks, I will follow up.","tone":"brief","contact_id":contact["id"],"commitment_id":commitment["id"],"task_id":task["id"]})
        self.assertEqual((edited["contact_name"],edited["commitment_title"],edited["task_title"]),("Avery Lane","Send a response","Reply after reviewing sample"))
        ready=reply_drafts.mark_ready(self.conn,draft["id"],edited["digest"]);self.assertEqual(ready["state"],"ready_for_review")
        discarded=reply_drafts.discard(self.conn,draft["id"],ready["digest"]);self.assertEqual(discarded["state"],"discarded");self.assertEqual(reply_drafts.list_items(self.conn)[0]["state"],"discarded")
        with self.assertRaises(ValueError):reply_drafts.update(self.conn,draft["id"],{"body":"rewrite","tone":"brief","contact_id":None,"commitment_id":None,"task_id":None})

if __name__=="__main__":unittest.main()
