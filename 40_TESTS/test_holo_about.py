"""D33 part 7: About confirmation (10_DOCS/FULLRUN_DESIGN.md part 7). The holosphere view this file also
tested was merged into the one 3D sphere (D45, sphere round PART 6; its tests are test_sphere.py).

About: writable only in a JARVIS-ENGINE development checkout with no link
on the path; Confirm and Edit through the token-protected route, logged; the real drafts file is
never touched by these tests (they use temp copies).
"""
import _winapi
import http.client
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import remove_fixture, temp_home  # noqa: E402
from jarvis_engine import actionlog, db  # noqa: E402
from jarvis_gui import about, runtime, server  # noqa: E402

STATIC = Path(__file__).resolve().parents[1] / "20_SRC" / "jarvis_gui" / "static"


def fake_nodes(n_inner, n_outer):
    nodes = [{"id": "jarvis", "kind": "root"}]
    nodes += [{"id": "svc-%03d" % i, "kind": "service"} for i in range(n_inner)]
    nodes += [{"id": "project:P%03d" % i, "kind": "project"} for i in range(n_outer)]
    return nodes


class About(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="jx-about-")
        self.addCleanup(remove_fixture, self.tmp)
        self.repo = Path(self.tmp, "JARVIS-ENGINE")
        (self.repo / ".git").mkdir(parents=True)
        (self.repo / "10_DOCS").mkdir()
        self.path = self.repo / "10_DOCS" / "PROJECT_ABOUT.json"
        self.path.write_text(json.dumps({"format": "jarvis-project-about/1", "projects": {
            "ALPHA": {"text": "Alpha draft.", "source": "drafted", "confirmed": False}}}), encoding="utf-8")
        self.real_before = about.DRAFTS_PATH.stat().st_mtime_ns

    def tearDown(self):
        self.assertEqual(about.DRAFTS_PATH.stat().st_mtime_ns, self.real_before, "the real file was not touched")

    def test_only_a_development_checkout_with_no_link_is_writable(self):
        self.assertTrue(about.writable(self.path))
        other = Path(self.tmp, "v1.0.0", "10_DOCS")
        other.mkdir(parents=True)
        (other.parent / ".git").mkdir()
        (other / "PROJECT_ABOUT.json").write_text("{}", encoding="utf-8")
        self.assertFalse(about.writable(other / "PROJECT_ABOUT.json"), "a release folder")
        shutil.rmtree(self.repo / ".git")
        self.assertFalse(about.writable(self.path), "no .git")
        (self.repo / ".git").mkdir()
        _winapi.CreateJunction(str(self.repo), os.path.join(self.tmp, "link"))
        self.assertFalse(about.writable(Path(self.tmp, "link", "10_DOCS", "PROJECT_ABOUT.json")))

    def test_confirm_and_edit(self):
        e = about.save("ALPHA", "confirm", path=self.path)
        self.assertEqual((e["confirmed"], e["text"], e["confirmed_by"]), (True, "Alpha draft.", "cj_gui"))
        e = about.save("ALPHA", "edit", "  Alpha does\nthings.  ", path=self.path)
        self.assertEqual(e["text"], "Alpha does things.")
        drafts, problem = about.load_drafts(self.path)
        self.assertEqual((problem, drafts["ALPHA"]["confirmed"]), ("", True))
        self.assertFalse(about.resolve("ALPHA", None, drafts)["draft"], "a confirmed line drops the draft tag")
        for args, code in ((("BETA", "confirm"), "unknown_project"), (("ALPHA", "edit", ""), "bad_text"),
                           (("ALPHA", "edit", "x" * 401), "bad_text"), (("ALPHA", "delete"), "bad_action")):
            with self.subTest(args=args), self.assertRaises(about.AboutRefused) as cm:
                about.save(*args, path=self.path)
            self.assertEqual(cm.exception.code, code)
        self.assertFalse(Path(str(self.path) + ".tmp").exists())

    def test_the_route_is_token_protected_and_logged(self):
        root = Path(self.tmp, "aitools")
        (root / "ALPHA" / ".git").mkdir(parents=True)
        with temp_home() as (base, home, vols):
            view = runtime.RuntimeView(home, allowed_base=base, resolver=vols)
            srv = server.GuiServer(0, str(root), label_reader=lambda p: "AITOOLS", about_path=self.path, runtime_view=view)
            threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
            try:
                def post(body, token=True):
                    c = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=10)
                    h = {"Host": "127.0.0.1:%d" % srv.server_port, "Content-Type": "application/json"}
                    if token:
                        h["X-Jarvis-Token"] = srv.token
                    c.request("POST", "/api/about", body=json.dumps(body), headers=h)
                    r = c.getresponse()
                    r.read()
                    c.close()
                    return r.status
                self.assertEqual(post({"project": "ALPHA", "action": "confirm"}, token=False), 403)
                self.assertEqual(post({"project": "../x", "action": "confirm"}), 404)
                self.assertEqual(post({"project": "ALPHA", "action": "confirm"}), 200)
            finally:
                srv.shutdown()
                srv.server_close()
            with db.Store(home, base, vols).connect() as conn:
                self.assertIn(("cj_gui", "about_confirmed", "project=ALPHA"),
                              [(r["actor"], r["code"], r["detail"]) for r in actionlog.rows(conn)])
        self.assertTrue(json.loads(self.path.read_text(encoding="utf-8"))["projects"]["ALPHA"]["confirmed"])
        js = (STATIC / "about.js").read_text(encoding="utf-8")
        self.assertNotRegex(js, r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|eval\(")


if __name__ == "__main__":
    unittest.main()
