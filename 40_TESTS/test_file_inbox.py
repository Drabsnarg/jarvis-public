import hashlib
import tempfile
import unittest
from pathlib import Path
from engine_support import temp_home
from jarvis_engine import file_inbox,local_context_mcp
from jarvis_gui.runtime import RuntimeView,RuntimeRefused


class FileInboxTests(unittest.TestCase):
    def setUp(self):
        self.fx=temp_home();self.base,self.home,self.volumes=self.fx.__enter__();self.view=RuntimeView(self.home,self.base,self.volumes)
        self.files=tempfile.TemporaryDirectory(prefix="jarvis-file-inbox-fixture-");self.root=Path(self.files.name)
        (self.root/"invoice.txt").write_text("disposable fixture",encoding="utf-8");(self.root/"invoice-copy.txt").write_text("disposable fixture",encoding="utf-8")
        (self.root/"private-secret.txt").write_text("must not be listed",encoding="utf-8")
        with self.view._store().connect() as c:
            local_context_mcp.save_settings(c,{"allowed_folders":[str(self.root)],"sources":local_context_mcp.DEFAULT_SETTINGS["sources"],"recency_days":14})
            self.root_id=file_inbox.add_root(c,str(self.root))

    def tearDown(self):self.view.close();self.files.cleanup();self.fx.__exit__(None,None,None)

    def test_scan_detects_exact_duplicates_and_excludes_sensitive_names(self):
        with self.view._store().connect() as c:
            result=file_inbox.scan(c,self.root_id);self.assertEqual(result["state"],"current")
            byname={x["name"]:x for x in result["files"]}
            self.assertTrue(byname["invoice.txt"]["duplicate"]);self.assertTrue(byname["invoice-copy.txt"]["duplicate"])
            self.assertNotIn("private-secret.txt",byname)
            file_inbox.exclude(c,self.root_id,"invoice.txt","file")
            self.assertNotIn("invoice.txt",{x["name"] for x in file_inbox.scan(c,self.root_id)["files"]})

    def test_exact_preview_confirmation_journal_undo_and_collision(self):
        with self.view._store().connect() as c:
            proposal=file_inbox.preview(c,self.root_id,"invoice.txt","Documents/invoice.txt")
            self.assertEqual(proposal["operation"],"move");self.assertFalse((self.root/"Documents/invoice.txt").exists())
            result=file_inbox.confirm(c,proposal["id"],proposal["digest"])
            self.assertEqual(result["state"],"applied");moved=self.root/"Documents/invoice.txt";self.assertTrue(moved.exists())
            with self.assertRaises(ValueError):file_inbox.preview(c,self.root_id,"invoice-copy.txt","Documents/invoice.txt")
            self.assertEqual(file_inbox.undo(c,result["operation_id"])["state"],"undone")
            self.assertTrue((self.root/"invoice.txt").exists());self.assertFalse(moved.exists())

    def test_changed_source_escape_collision_and_offline_are_refused(self):
        with self.view._store().connect() as c:
            with self.assertRaises(ValueError):file_inbox.preview(c,self.root_id,"invoice.txt","../../outside.txt")
            proposal=file_inbox.preview(c,self.root_id,"invoice.txt","renamed.txt")
            (self.root/"invoice.txt").write_text("changed fixture",encoding="utf-8")
            with self.assertRaisesRegex(ValueError,"changed since preview"):file_inbox.confirm(c,proposal["id"],proposal["digest"])
            self.assertTrue((self.root/"invoice.txt").exists())
        with self.assertRaises(RuntimeRefused):RuntimeView().file_inbox()


if __name__=="__main__":unittest.main()
