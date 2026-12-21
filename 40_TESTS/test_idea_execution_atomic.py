"""An idea save is ONE transaction: the row and its stage journal are never visible apart.

The store connection is autocommit (isolation_level=None), so before this change `update` committed the
UPDATE and the journal INSERT as two statements (a reader, or a crash, between them saw the new stage
with the old history; create() had the same shape). The readers below run on a SECOND connection at the
instant the journal INSERT starts, so the window is hit every time, not by luck."""
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"20_SRC"))
from engine_support import temp_home
from jarvis_engine import capture,db,idea_execution

class IdeaSaveIsAtomic(unittest.TestCase):
    def setUp(self):
        self.temp=temp_home();base,home,volumes=self.temp.__enter__();self.store=db.Store(home,base,volumes)
    def tearDown(self):self.temp.__exit__(None,None,None)
    def _watch(self,writer):
        """Record what a second connection sees when the writer starts the journal INSERT."""
        seen=[]
        def trace(sql):
            if sql.lstrip().startswith("INSERT INTO idea_stage_journal"):
                with self.store.connect() as reader:
                    for item in idea_execution.list_items(reader):seen.append((item["stage"],[h["to_stage"] for h in idea_execution.history(reader,item["id"])]))
        writer.set_trace_callback(trace);return seen
    def test_update_row_and_journal_are_visible_together(self):
        with self.store.connect() as conn:
            cap=capture.add(conn,{"content":"Atomic idea","category":"idea","source":"situation"})
            item=idea_execution.create(conn,{"title":"Atomic idea","stage":"captured","capture_id":cap["id"]})["item"]
            seen=self._watch(conn);idea_execution.update(conn,item["id"],{"stage":"researching","next_action":"Ask three customers"});conn.set_trace_callback(None)
        self.assertTrue(seen,"the journal INSERT was never observed: the probe did not run")
        for stage,history in seen:self.assertEqual(history[0],stage,"a reader saw stage %r with newest journal entry %r"%(stage,history[0]))
    def test_create_row_and_first_journal_entry_are_visible_together(self):
        with self.store.connect() as conn:
            seen=self._watch(conn);idea_execution.create(conn,{"title":"Fresh idea","stage":"captured"});conn.set_trace_callback(None)
            self.assertEqual([h["to_stage"] for h in idea_execution.history(conn,idea_execution.list_items(conn)[0]["id"])],["captured"])
        for stage,history in seen:self.assertEqual(history,["captured"],"a reader saw a new idea with no journal entry")
    def test_a_failed_journal_write_leaves_the_row_unchanged(self):
        with self.store.connect() as conn:
            item=idea_execution.create(conn,{"title":"Rollback idea","stage":"captured"})["item"]
            conn.execute("CREATE TRIGGER fail_journal BEFORE INSERT ON idea_stage_journal WHEN NEW.to_stage='researching' BEGIN SELECT RAISE(ABORT,'journal refused'); END")
            with self.assertRaises(Exception):idea_execution.update(conn,item["id"],{"stage":"researching","next_action":"x"})
            self.assertFalse(conn.in_transaction)
            after=idea_execution.list_items(conn)[0];self.assertEqual((after["stage"],after["next_action"]),("captured",""))
    def test_update_inside_a_callers_transaction_still_works(self):
        with self.store.connect() as conn:
            item=idea_execution.create(conn,{"title":"Nested idea","stage":"captured"})["item"]
            conn.execute("BEGIN IMMEDIATE");idea_execution.update(conn,item["id"],{"stage":"researching"});self.assertTrue(conn.in_transaction);conn.execute("ROLLBACK")
            self.assertEqual(idea_execution.list_items(conn)[0]["stage"],"captured")
    def test_a_list_read_is_one_snapshot_even_if_a_save_commits_in_the_middle(self):
        with self.store.connect() as conn,self.store.connect() as other:
            item=idea_execution.create(conn,{"title":"Snapshot idea","stage":"captured"})["item"];fired=[]
            def trace(sql):
                if sql.lstrip().startswith("SELECT from_stage,to_stage") and not fired:
                    fired.append(1);idea_execution.update(other,item["id"],{"stage":"researching"})
            conn.set_trace_callback(trace);rows=idea_execution.list_with_history(conn);conn.set_trace_callback(None)
            self.assertTrue(fired,"the concurrent save never ran: the probe did not fire")
            self.assertEqual((rows[0]["stage"],rows[0]["stage_history"][0]["to_stage"]),("captured","captured"))
            self.assertEqual(idea_execution.list_with_history(conn)[0]["stage"],"researching")

if __name__=="__main__":unittest.main()
