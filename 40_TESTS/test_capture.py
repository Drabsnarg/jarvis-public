import sqlite3
import unittest

from jarvis_engine import capture, db


class CaptureTests(unittest.TestCase):
    def setUp(self):
        self.conn=sqlite3.connect(":memory:")
        db.migrate(self.conn)

    def tearDown(self): self.conn.close()

    def test_capture_persists_source_category_context_and_enrichment(self):
        row=capture.add(self.conn,{"content":"Call Sam about renewal","category":"commitment","source":"palette","project":"renewal","contact":"Sam"})
        self.assertEqual((row["status"],row["source"],row["project"],row["contact"]),("captured","palette","renewal","Sam"))
        updated=capture.update(self.conn,row["id"],{"content":"Call Sam about renewal terms","status":"active"})
        self.assertEqual(updated["content"],"Call Sam about renewal terms")
        self.assertEqual(capture.list_items(self.conn,status="active")[0]["id"],row["id"])

    def test_task_capture_also_creates_linked_personal_task(self):
        row=capture.add(self.conn,{"content":"Send the proposal","category":"task","source":"situation"})
        task=self.conn.execute("SELECT title,source_reference FROM personal_task WHERE id=?",(row["linked_task_id"],)).fetchone()
        self.assertEqual(task,("Send the proposal","capture:"+row["id"]))

    def test_invalid_and_oversized_capture_refused(self):
        for body in ({"content":"","category":"idea"},{"content":"x","category":"shell"},{"content":"x"*1001,"category":"idea"}):
            with self.subTest(body=body.get("category")):
                with self.assertRaises(ValueError):capture.add(self.conn,body)
        self.assertEqual(capture.list_items(self.conn),[])


if __name__=="__main__":unittest.main()
