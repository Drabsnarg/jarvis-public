import json
import os
import tempfile
import unittest
from pathlib import Path
from engine_support import temp_home
from jarvis_engine import capture, commitments, contacts, idea_execution, knowledge_library, local_context_mcp, personal_tasks, reply_drafts, universal_search
from jarvis_gui.runtime import RuntimeView, RuntimeRefused


class SearchLibraryTests(unittest.TestCase):
    def setUp(self):
        self.fx=temp_home();self.base,self.home,self.volumes=self.fx.__enter__();self.view=RuntimeView(self.home,self.base,self.volumes)
        self.folder=tempfile.TemporaryDirectory(prefix="jarvis-library-");self.root=Path(self.folder.name)
        (self.root/"guide.md").write_text("Project launch checklist\nRestart the local service safely.\n",encoding="utf-8")
        (self.root/"secrets.txt").write_text("token=supersecretvalue\n",encoding="utf-8")
        (self.root/"large.bin").write_bytes(b"x")
        with self.view._store().connect() as c:
            local_context_mcp.save_settings(c,{"allowed_folders":[str(self.root)],"sources":local_context_mcp.DEFAULT_SETTINGS["sources"],"recency_days":14})
            personal_tasks.create(c,{"title":"Launch checklist task"})

    def tearDown(self):
        self.view.close();self.folder.cleanup();self.fx.__exit__(None,None,None)

    def test_search_is_bounded_local_and_explicitly_gated(self):
        with self.view._store().connect() as c:
            self.assertIn("Launch checklist task",[x["title"] for x in universal_search.search(c,"launch checklist")["results"]])
            cfg=universal_search.save_settings(c,{"enabled":{"library":True,"gmail":True}})
            self.assertTrue(cfg["enabled"]["gmail"])
            with self.assertRaises(ValueError):universal_search.search(c,"x"*201)
            (self.root/"guide.md").write_text("Unique fixture needle: migration marker.\n",encoding="utf-8")
            rid=knowledge_library.add_root(c,str(self.root));result=knowledge_library.rebuild(c,rid)
            self.assertEqual(result["state"],"current");self.assertEqual(result["files"],1)
            found=universal_search.search(c,"migration marker",limit=5)
            self.assertEqual(found["results"][0]["source"],"library")
            self.assertEqual(found["sources"]["gmail"],"unavailable")

    def test_library_extracts_cited_lines_redacts_secrets_and_removes_index(self):
        with self.view._store().connect() as c:
            rid=knowledge_library.add_root(c,str(self.root));knowledge_library.rebuild(c,rid)
            result=knowledge_library.ask(c,"restart service")
            self.assertEqual(result["citations"][0]["line"],2)
            secret=knowledge_library.ask(c,"supersecretvalue")
            self.assertEqual(secret["state"],"empty");self.assertNotIn("supersecretvalue",secret["answer"])
            with self.assertRaises(ValueError):knowledge_library.add_root(c,str(Path(self.folder.name).parent))
            knowledge_library.remove(c,rid)
            self.assertEqual(c.execute("SELECT count(*) FROM knowledge_document").fetchone()[0],0)

    def test_new_local_workflows_are_searchable_with_source_links_and_redaction(self):
        with self.view._store().connect() as c:
            person=contacts.add(c,{"name":"Tessa Example","organization":"Northwind","notes":"roadmap alignment tessa@example.test","last_interaction":None,"follow_up":None})["contact"]
            contacts.add_interaction(c,person["id"],{"kind":"call","summary":"Discussed ultraviolet support plan","source":"manual"})
            saved=capture.add(c,{"content":"Midnight expansion signal","category":"idea","source":"situation"})
            commitments.add(c,{"text":"Provide sample roadmap","direction":"waiting","owner":"Tessa","contact":"Tessa Example","source":"manual","due_at":None,"next_followup":None,"contact_id":person["id"]})
            idea=idea_execution.create(c,{"title":"Roadmap expansion idea","stage":"captured","capture_id":saved["id"],"contact_id":person["id"]})["item"]
            reply_drafts.create(c,"reply-needed-1","friendly")
            c.execute("INSERT INTO weekly_reality_review(id,generated_at,payload) VALUES('weekly-fixture','2026-11-09T12:00:00Z',?)",(json.dumps({"completed_work":[{"title":"Ultraviolet onboarding milestone"}]}),))
            for query,source in (("Midnight expansion","captures"),("sample roadmap","commitments"),("Tessa Example","contacts"),("ultraviolet support","contact_interactions"),("Roadmap expansion","ideas"),("Review timing","reply_drafts"),("Ultraviolet onboarding","weekly_reviews")):
                result=universal_search.search(c,query)
                self.assertIn(source,[x["source"] for x in result["results"]],query+repr(result))
                if query=="sample roadmap":
                    hit=next(x for x in result["results"] if x["source"]==source)
                    linked=idea_execution.link_search_evidence(c,idea["id"],{k:hit.get(k) or "" for k in ("source","timestamp","title","snippet","original")} | {"source_id":hit["id"]})
                    self.assertTrue(linked["linked"]);self.assertIn("Provide sample roadmap",linked["item"]["evidence"])
            contact_result=universal_search.search(c,"Tessa Example")
            hit=next(x for x in contact_result["results"] if x["source"]=="contacts")
            self.assertNotIn("tessa@example.test",hit["snippet"].lower());self.assertIn("[redacted email]",hit["snippet"])

    def test_runtime_routes_work_and_offline_is_recoverable(self):
        result=self.view.universal_search("Launch")
        self.assertTrue(result["connected"])
        self.assertEqual(self.view.knowledge_library()["roots"],[])
        with self.assertRaises(RuntimeRefused):RuntimeView().universal_search("Launch")


if __name__=="__main__":unittest.main()
