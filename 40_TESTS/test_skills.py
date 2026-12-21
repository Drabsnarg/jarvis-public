"""D33 part 5: the skills library and import quarantine (D5; 10_DOCS/FULLRUN_DESIGN.md part 5).

Local temp folders and zips only; a real guarded DB; no network and no process start (audit hook)
except the GUI test's own 127.0.0.1 server. Covers: folder and zip import into quarantine with the
files kept only in the DB; the static scan; every refusal (links and junctions, zip-slip names, link
entries, zip bombs, sizes, counts, missing or bad SKILL.md); CJ-only enabling bound to the reviewed
content; any change re-quarantines (re-import or a stored file changed); the DB's own rules; skills
are never executed; the CLI and the GUI panel.
"""
import _winapi
import ast
import http.client
import io
import json
import os
import sqlite3
import sys
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from alert_support import FakeSecretBackend  # noqa: E402
from engine_support import forbid_network_and_spawn, remove_fixture, temp_home  # noqa: E402
from jarvis_engine import actionlog, cli, db, keystore, skills as sk  # noqa: E402

SRC = Path(__file__).resolve().parents[1] / "20_SRC"
SKILL_MD = "---\nname: bakery-helper\ndescription: Writes friendly bakery copy.\n---\n# Bakery helper\n<script>x</script>\n"


class SkillCase(unittest.TestCase):
    isolate = True

    def setUp(self):
        if self.isolate:
            self._iso = forbid_network_and_spawn()
            self._iso.__enter__()
            self.addCleanup(self._iso.__exit__, None, None, None)
        h = temp_home()
        self.base, self.home, self.vols = h.__enter__()
        self.addCleanup(h.__exit__, None, None, None)
        self.conn = db.Store(self.home, self.base, self.vols).open()
        self.addCleanup(self.conn.close)
        self.log = actionlog.ActionLog(self.conn, ["jarvis"])
        self.dir = tempfile.mkdtemp(prefix="jx-skillsrc-")
        self.addCleanup(remove_fixture, self.dir)

    def folder(self, files, name="skill"):
        root = os.path.join(self.dir, name)
        for rel, data in files.items():
            p = os.path.join(root, *rel.split("/"))
            os.makedirs(os.path.dirname(p), exist_ok=True)
            Path(p).write_bytes(data if isinstance(data, bytes) else data.encode())
        return root

    def zipfile(self, entries, name="skill.zip", raw=None):
        p = os.path.join(self.dir, name)
        with zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED) as z:
            for n, data in entries.items():
                z.writestr(n, data)
            for info, data in raw or ():
                z.writestr(info, data)
        return p

    def imp(self, path):
        return sk.import_source(self.conn, self.log, path)


class Import(SkillCase):
    def test_a_folder_lands_in_quarantine_with_its_files_only_in_the_db(self):
        root = self.folder({"SKILL.md": SKILL_MD, "tools/run.py": "import subprocess\nsubprocess.run(['x'])\n",
                            "notes/links.md": "see https://example.com", "bin/tool.exe": b"MZ\x90\x00"})
        name, state, findings = self.imp(root)
        self.assertEqual((name, state), ("bakery-helper", "quarantined"))
        self.assertEqual(findings, {"script_or_program_file": ["bin/tool.exe", "tools/run.py"],
                                    "executable_content": ["bin/tool.exe"], "network_use": ["notes/links.md"],
                                    "starts_programs_or_evaluates_code": ["tools/run.py"]})
        row = sk.listing(self.conn)[0]
        self.assertEqual((row["state"], row["files"], row["reviewed_sha256"]), ("quarantined", 4, ""))
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM skill_file").fetchone()[0], 4)
        self.assertFalse(os.path.exists(os.path.join(self.home, "skills")), "nothing is unpacked on disk")
        self.assertEqual(self.imp(root)[1], "unchanged")

    def test_a_zip_with_one_top_folder(self):
        p = self.zipfile({"bakery/SKILL.md": SKILL_MD, "bakery/readme.txt": "hi"})
        self.assertEqual(self.imp(p)[:2], ("bakery-helper", "quarantined"))
        self.assertEqual(sorted(r[0] for r in self.conn.execute("SELECT path FROM skill_file")), ["SKILL.md", "readme.txt"])

    def test_zip_slip_link_entries_bombs_and_sizes_are_refused(self):
        link = zipfile.ZipInfo("SKILL2.md")
        link.external_attr = (0o120777 << 16)
        cases = {"../SKILL.md": "bad_name", "/abs/SKILL.md": "bad_name", "C:/x/SKILL.md": "bad_name",
                 "a\\..\\SKILL.md": "bad_name", "a/../../SKILL.md": "bad_name"}
        for n, code in cases.items():
            with self.subTest(name=n), self.assertRaises(sk.SkillRefused) as cm:
                self.imp(self.zipfile({"SKILL.md": SKILL_MD, n: "x"}, name="slip.zip"))
            self.assertEqual(cm.exception.code, code)
        with self.assertRaises(sk.SkillRefused) as cm:
            self.imp(self.zipfile({"SKILL.md": SKILL_MD}, name="link.zip", raw=[(link, "/etc/passwd")]))
        self.assertEqual(cm.exception.code, "link")
        with self.assertRaises(sk.SkillRefused) as cm:
            self.imp(self.zipfile({"SKILL.md": SKILL_MD, "zeros.bin": b"\0" * (1024 * 1024)}, name="bomb.zip"))
        self.assertEqual(cm.exception.code, "zip_bomb")
        with self.assertRaises(sk.SkillRefused) as cm:
            self.imp(self.zipfile({"SKILL.md": SKILL_MD, "big.bin": os.urandom(sk.MAX_FILE_BYTES + 1)}, name="big.zip"))
        self.assertEqual(cm.exception.code, "file_too_big")
        many = {"SKILL.md": SKILL_MD}
        many.update({"f%03d.txt" % i: str(i) for i in range(sk.MAX_FILES)})
        with self.assertRaises(sk.SkillRefused) as cm:
            self.imp(self.zipfile(many, name="many.zip"))
        self.assertEqual(cm.exception.code, "too_big")
        Path(self.dir, "notzip.zip").write_bytes(b"not a zip")
        with self.assertRaises(sk.SkillRefused) as cm:
            self.imp(os.path.join(self.dir, "notzip.zip"))
        self.assertEqual(cm.exception.code, "bad_zip")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM skill").fetchone()[0], 0)

    def test_links_sources_and_skill_md_rules(self):
        real = self.folder({"SKILL.md": SKILL_MD}, name="real")
        _winapi.CreateJunction(real, os.path.join(self.dir, "via"))
        with self.assertRaises(sk.SkillRefused) as cm:
            self.imp(os.path.join(self.dir, "via"))
        self.assertEqual(cm.exception.code, "link")
        outer = self.folder({"SKILL.md": SKILL_MD}, name="outer")
        _winapi.CreateJunction(real, os.path.join(outer, "inner"))
        with self.assertRaises(sk.SkillRefused) as cm:
            self.imp(outer)
        self.assertEqual(cm.exception.code, "link")
        for files, code in (({"README.md": "x"}, "no_skill_md"), ({"SKILL.md": "# no front matter"}, "no_front_matter"),
                            ({"SKILL.md": "---\nname: Bad Name\ndescription: x\n---\n"}, "bad_skill_name"),
                            ({"SKILL.md": "---\nname: ok\n---\n"}, "bad_description")):
            with self.subTest(code=code), self.assertRaises(sk.SkillRefused) as cm:
                self.imp(self.folder(files, name=code))
            self.assertEqual(cm.exception.code, code)
        for path in ("http://x.example/skill.zip", "\\\\server\\share\\s.zip", "relative\\s.zip",
                     self.folder({"a.txt": "x"}, name="file") + "\\a.txt"):
            with self.subTest(path=path), self.assertRaises(sk.SkillRefused):
                self.imp(path)
        with self.assertRaises(sk.SkillRefused):
            sk.import_source(self.conn, self.log, real, actor="service")


class Enable(SkillCase):
    def setUp(self):
        super().setUp()
        self.root = self.folder({"SKILL.md": SKILL_MD, "a.txt": "one"})
        self.imp(self.root)

    def code(self):
        return sk.listing(self.conn)[0]["tree_sha256"]

    def test_cj_only_bound_to_the_reviewed_content(self):
        for actor in ("service", "core"):
            with self.assertRaises(sk.SkillRefused):
                sk.decide(self.conn, self.log, "bakery-helper", "enable", self.code(), actor)
        with self.assertRaises(sk.SkillRefused) as cm:
            sk.decide(self.conn, self.log, "bakery-helper", "enable", "0" * 12, "cj_cli")
        self.assertEqual(cm.exception.code, "changed")
        self.assertEqual(sk.decide(self.conn, self.log, "bakery-helper", "enable", self.code()[:12], "cj_cli"), "enabled")
        row = sk.listing(self.conn)[0]
        self.assertEqual((row["state"], row["reviewed_sha256"], row["decided_by"]), ("enabled", row["tree_sha256"], "cj_cli"))
        self.assertEqual(sk.decide(self.conn, self.log, "bakery-helper", "disable", None, "cj_gui"), "disabled")
        codes = [r["code"] for r in actionlog.rows(self.conn) if r["kind"] == "approval"]
        self.assertEqual(codes, ["skill_quarantined", "skill_refused_changed", "skill_enabled", "skill_disabled"])

    def test_any_content_change_requarantines(self):
        sk.decide(self.conn, self.log, "bakery-helper", "enable", self.code(), "cj_cli")
        Path(self.root, "a.txt").write_text("two", encoding="utf-8")
        self.assertEqual(self.imp(self.root)[1], "quarantined")
        self.assertEqual(sk.listing(self.conn)[0]["state"], "quarantined")
        sk.decide(self.conn, self.log, "bakery-helper", "enable", self.code(), "cj_cli")
        self.conn.execute("UPDATE skill_file SET content = ? WHERE path = 'a.txt'", (b"tampered",))
        self.assertEqual(sk.listing(self.conn, self.log)[0]["state"], "quarantined", "a stored change is caught too")
        self.assertIn("skill_requarantined", [r["code"] for r in actionlog.rows(self.conn)])

    def test_the_database_keeps_the_rules(self):
        with self.assertRaisesRegex(sqlite3.DatabaseError, "only CJ"):
            self.conn.execute("UPDATE skill SET state = 'enabled', decided_by = 'service', reviewed_sha256 = tree_sha256")
        with self.assertRaisesRegex(sqlite3.DatabaseError, "only CJ"):
            self.conn.execute("UPDATE skill SET state = 'enabled', decided_by = 'cj_cli', reviewed_sha256 = 'x'")
        with self.assertRaisesRegex(sqlite3.DatabaseError, "quarantined"):
            self.conn.execute("INSERT INTO skill (name, description, source, tree_sha256, state, imported_ts, files, bytes) "
                              "VALUES ('x', 'd', 's', 'h', 'enabled', 't', 0, 0)")


class NeverRun(unittest.TestCase):
    def test_the_skills_module_runs_nothing(self):
        tree = ast.parse((SRC / "jarvis_engine" / "skills.py").read_text(encoding="utf-8"))
        calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)]
        bare = {n.func.id for n in calls if isinstance(n.func, ast.Name)}
        attrs = {n.func.attr for n in calls if isinstance(n.func, ast.Attribute)}
        self.assertFalse(bare & {"exec", "eval", "compile", "__import__"}, bare)  # (re.compile is an attribute call)
        self.assertFalse(attrs & {"run", "Popen", "system", "startfile", "import_module", "run_path", "run_module",
                                  "load_module", "exec_module", "spawnv", "call", "check_output"}, attrs)


class CliGui(SkillCase):
    isolate = False

    def cli(self, *argv):
        out = io.StringIO()
        code = cli.main(list(argv), environ={"JARVIS_HOME": self.home}, allowed_base=self.base, resolver=self.vols,
                        out=out, require_release=False, secrets=keystore.AlertSecrets(FakeSecretBackend()),
                        task_query=lambda: "n/a")
        return code, out.getvalue()

    def test_cli_and_gui(self):
        root = self.folder({"SKILL.md": SKILL_MD, "go.ps1": "Invoke-WebRequest https://x.example"})
        code, text = self.cli("skills", "import", root)
        self.assertEqual(code, 0, text)
        self.assertIn("imported into quarantine", text)
        self.assertIn("network use (go.ps1)", text)
        self.assertIn("quarantined", self.cli("skills", "list")[1])
        self.assertIn("<script>x</script>", self.cli("skills", "show", "bakery-helper")[1])
        self.assertEqual(self.cli("skills", "enable", "bakery-helper")[0], 2, "needs the check code")
        self.assertEqual(self.cli("skills", "import", "http://x.example/s.zip")[0], 2)
        from jarvis_gui import runtime, server
        groot = tempfile.mkdtemp(prefix="jx-skillgui-")
        self.addCleanup(remove_fixture, groot)
        srv = server.GuiServer(0, groot, label_reader=lambda p: "AITOOLS",
                               runtime_view=runtime.RuntimeView(self.home, allowed_base=self.base, resolver=self.vols))
        threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)

        def req(method, path, body=None, token=True):
            c = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=10)
            h = {"Host": "127.0.0.1:%d" % srv.server_port}
            if token:
                h["X-Jarvis-Token"] = srv.token
            if body is not None:
                h["Content-Type"] = "application/json"
            c.request(method, path, body=json.dumps(body) if body is not None else None, headers=h)
            r = c.getresponse()
            out = (r.status, json.loads(r.read() or b"{}"))
            c.close()
            return out
        status, d = req("GET", "/api/skills?name=bakery-helper")
        self.assertEqual((status, d["skills"][0]["state"]), (200, "quarantined"))
        self.assertIn("<script>x</script>", d["text"], "returned as JSON text; the page shows it with textContent")
        sha = d["skills"][0]["tree_sha256"]
        self.assertEqual(req("GET", "/api/skills?name=../x")[0], 404)
        self.assertEqual(req("POST", "/api/skills/decide", {"name": "bakery-helper", "action": "enable", "sha256": sha},
                             token=False)[0], 403)
        self.assertEqual(req("POST", "/api/skills/decide", {"name": "bakery-helper", "action": "enable",
                                                            "sha256": "0" * 64})[0], 409)
        self.assertEqual(req("POST", "/api/skills/decide", {"name": "bakery-helper", "action": "enable",
                                                            "sha256": sha})[0], 200)
        self.assertEqual(sk.listing(self.conn)[0]["state"], "enabled")
        js = (SRC / "jarvis_gui" / "static" / "skills.js").read_text(encoding="utf-8")
        self.assertNotRegex(js, r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|eval\(")


if __name__ == "__main__":
    unittest.main()
