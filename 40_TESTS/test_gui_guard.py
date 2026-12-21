"""GUI alpha: containment guard (audit M1). Real junctions in a temp dir; nothing outside it is touched.

Layout: <tmp>/root is the observed root; <tmp>/outside holds files that must never be read.
Every linked case must be refused by collection (snapshot) and by serving (/api/file).
Junctions are made with `mklink /J` (no admin needed). A file symlink needs a privilege this
account may not hold; that test skips and says so instead of pretending.
"""
import http.client
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20_SRC"))
from jarvis_gui import collect, guard, server  # noqa: E402
from test_gui_collect import LABEL_OK, NORMAL, git, write  # noqa: E402

SECRET = "OUTSIDE-SECRET"
OUT_HANDOFF = "# Handoff\n\n%s-HANDOFF\n\n## Needs CJ decision\n1. %s-NEED\n" % (SECRET, SECRET)
OUT_AUDIT = "# Audit\n\n## Verdict\n\n**READY.** %s-AUDIT\n" % SECRET
OUT_RESUME = "PLAIN SUMMARY: %s-RESUME\nNEEDS FROM CJ:\n- %s-RESUME-NEED\n" % (SECRET, SECRET)


def junction(link, target):
    cp = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], capture_output=True)
    if cp.returncode != 0:
        raise unittest.SkipTest("could not create a junction: %r" % cp.stderr.decode(errors="replace"))


def repo(path):
    path.mkdir(parents=True)
    git(path, "init", "-q")
    write(path / "RESUME.md", NORMAL)
    git(path, "add", "-A")
    git(path, "commit", "-q", "-m", "start", when="2026-10-17T10:00:00-04:00")
    return path


@unittest.skipUnless(os.name == "nt", "junctions are a Windows feature")
class LinkedPathsRefused(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        base = Path(cls.tmp.name)
        cls.root = base / "root"
        cls.root.mkdir()
        out = base / "outside"
        write(out / "handoffs" / "HANDOFF_20991231_evil.md", OUT_HANDOFF)
        write(out / "audits" / "AUDIT_20991231_evil.md", OUT_AUDIT)
        write(out / "resume_dir" / "RESUME.md", OUT_RESUME)
        write(out / "RESUME.md", OUT_RESUME)
        realproj = out / "realproj"
        (realproj / ".git").mkdir(parents=True)
        write(realproj / "RESUME.md", OUT_RESUME)
        cls.outside_files = [p for p in out.rglob("*.md")]
        cls.links = []

        def link(name, target):
            junction(name, target)
            cls.links.append(name)

        # 1. 50_HANDOFF is a junction to an outside folder
        link(repo(cls.root / "p_handoff") / "50_HANDOFF", out / "handoffs")
        # 2. 60_AUDIT is a junction to an outside folder
        link(repo(cls.root / "p_audit") / "60_AUDIT", out / "audits")
        # 3. the project folder itself is a junction
        link(cls.root / "linked", realproj)
        # 4b. RESUME.md is a reparse point (a directory junction under that name)
        p = repo(cls.root / "p_resume_junction")
        os.remove(p / "RESUME.md")
        link(p / "RESUME.md", out / "resume_dir")
        # 5a. nested: 50_HANDOFF is a junction to a real folder INSIDE the same project
        p = repo(cls.root / "p_nested_inside")
        write(p / "inside" / "HANDOFF_20991231_inside.md", "# Handoff\n\n%s-INSIDE\n" % SECRET)
        link(p / "50_HANDOFF", p / "inside")
        # 5b. nested: 60_AUDIT -> <tmp>/hop (a junction) -> outside
        link(base / "hop", out / "audits")
        link(repo(cls.root / "p_nested_chain") / "60_AUDIT", base / "hop")
        # a normal project next to them, which must still work
        p = repo(cls.root / "p_ok")
        write(p / "50_HANDOFF" / "HANDOFF_20261018_ok.md", "# ok handoff\n")
        git(p, "add", "-A")
        git(p, "commit", "-q", "-m", "handoff", when="2026-10-17T11:00:00-04:00")

        cls.srv = server.GuiServer(0, cls.root, label_reader=LABEL_OK)
        cls.port = cls.srv.server_port
        cls.thread = threading.Thread(target=cls.srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        cls.thread.join(5)
        for name in reversed(cls.links):
            os.rmdir(name)  # removes the junction only, never its target
        missing = [str(p) for p in cls.outside_files if not p.is_file()]
        cls.tmp.cleanup()
        assert not missing, "outside files were removed: %r" % missing

    def get(self, path):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        c.request("GET", path)
        r = c.getresponse()
        body = r.read()
        c.close()
        return r.status, body

    def project(self, pid):
        return collect.collect_project(self.root, pid)

    # ------------------------------------------------------------ discovery
    def test_project_junction_is_not_a_project(self):
        ids = collect.discover_projects(self.root)
        self.assertNotIn("linked", ids)
        self.assertIn("p_ok", ids)
        with self.assertRaises(guard.Refused):
            guard.project_dir(self.root, "linked")
        p = self.project("linked")
        self.assertTrue(p["error"])
        self.assertNotIn(SECRET, json.dumps(p))

    # ------------------------------------------------------------ collection
    def test_collection_refuses_each_linked_case(self):
        cases = {"p_handoff": ("handoff", "50_HANDOFF"), "p_audit": ("audit", "60_AUDIT"),
                 "p_nested_inside": ("handoff", "50_HANDOFF"), "p_nested_chain": ("audit", "60_AUDIT")}
        for pid, (key, folder) in cases.items():
            with self.subTest(pid=pid):
                p = self.project(pid)
                self.assertIsNone(p[key])
                self.assertTrue(any(r.startswith(folder) for r in p["refused"]), p["refused"])
                self.assertIn("doc_refused", [a["kind"] for a in p["alerts"]])
                self.assertNotIn(SECRET, json.dumps(p))

    def test_collection_refuses_linked_resume(self):
        p = self.project("p_resume_junction")
        self.assertFalse(p["resume_present"])
        self.assertTrue(any(r.startswith("RESUME.md") for r in p["refused"]), p["refused"])
        self.assertNotIn(SECRET, json.dumps(p))

    def test_snapshot_never_contains_outside_text(self):
        snap = collect.build_snapshot(self.root, "test", label_reader=LABEL_OK)
        self.assertNotIn(SECRET, json.dumps(snap))
        ok = [p for p in snap["projects"] if p["id"] == "p_ok"][0]
        self.assertEqual(ok["handoff"]["name"], "HANDOFF_20261018_ok.md")
        self.assertEqual(ok["refused"], [])
        status, body = self.get("/api/workspaces")
        self.assertEqual(status, 200)
        self.assertNotIn(SECRET.encode(), body)

    # ------------------------------------------------------------ serving
    def test_serving_refuses_each_linked_case(self):
        for pid, doc in (("p_handoff", "handoff"), ("p_audit", "audit"), ("linked", "resume"),
                         ("p_resume_junction", "resume"), ("p_nested_inside", "handoff"),
                         ("p_nested_chain", "audit")):
            with self.subTest(pid=pid, doc=doc):
                status, body = self.get("/api/file?project=%s&doc=%s" % (pid, doc))
                self.assertEqual(status, 404)
                self.assertNotIn(SECRET.encode(), body)

    def test_serving_still_works_for_real_files(self):
        status, body = self.get("/api/file?project=p_ok&doc=handoff")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["name"], "50_HANDOFF/HANDOFF_20261018_ok.md")
        self.assertEqual(self.get("/api/file?project=p_handoff&doc=resume")[0], 200)  # its real RESUME is fine

    # ------------------------------------------------------------ after open
    def test_file_swapped_after_the_check_is_refused(self):
        """Simulates a swap between the check and the open: the handle must point at the checked place."""
        outside = Path(self.tmp.name) / "outside" / "RESUME.md"
        with mock.patch.object(guard, "_open", lambda path: open(outside, "rb")):
            with self.assertRaises(guard.Refused) as cm:
                guard.read_text(self.root, "p_ok", "", "RESUME.md")
        self.assertIn("moved outside", cm.exception.reason)
        self.assertIn("Codex audits the plan", guard.read_text(self.root, "p_ok", "", "RESUME.md"))

    def test_handle_path_matches_expected(self):
        with open(guard.doc_path(self.root, "p_ok", "", "RESUME.md"), "rb") as f:
            got = guard._handle_path(f)
        self.assertTrue(guard._same(got, guard.expected_path(self.root, "p_ok", "", "RESUME.md")), got)


@unittest.skipUnless(os.name == "nt", "Windows symlink privilege check")
class ResumeSymlink(unittest.TestCase):
    """RESUME.md as a real file symlink. Needs SeCreateSymbolicLinkPrivilege (admin or Developer Mode)."""

    def test_resume_symlink_refused_by_collection_and_serving(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            root = base / "root"
            write(base / "outside" / "RESUME.md", OUT_RESUME)
            p = repo(root / "p_symlink")
            os.remove(p / "RESUME.md")
            try:
                os.symlink(base / "outside" / "RESUME.md", p / "RESUME.md")
            except OSError as ex:
                self.skipTest("cannot create a file symlink on this account: %s" % ex)
            try:
                c = collect.collect_project(root, "p_symlink")
                self.assertFalse(c["resume_present"])
                self.assertNotIn(SECRET, json.dumps(c))
                with self.assertRaises(guard.Refused):
                    server.resolve_doc(root, "p_symlink", "resume")
                with self.assertRaises(guard.Refused):
                    guard.read_text(root, "p_symlink", "", "RESUME.md")
            finally:
                os.remove(p / "RESUME.md")  # the link only
            self.assertTrue((base / "outside" / "RESUME.md").is_file())


if __name__ == "__main__":
    unittest.main()


class SharedGuardIdentity(unittest.TestCase):
    def test_gui_guard_is_the_shared_engine_guard(self):
        from jarvis_engine import project_guard
        from jarvis_gui import guard
        self.assertIs(guard,project_guard)
