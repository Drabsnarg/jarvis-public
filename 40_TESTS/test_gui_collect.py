"""GUI alpha: parser, logic and guard tests. Every fixture is created here, in a temp dir."""
import datetime as dt
import http.client
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20_SRC"))
from jarvis_gui import collect, guard, server  # noqa: E402

LABEL_OK = lambda root: "AITOOLS"  # noqa: E731  (fixture roots live on C:, so the label is injected)

NORMAL = ("# RESUME - DEMO\n\nUpdated: 2026-10-18\n\nPROJECT: x\n"
          "STAGE: PLANNING (Phase 0)\nLAST COMPLETED STEP: wrote the plan\n\n"
          "NEXT SINGLE ACTION AND OWNER: Codex audits the plan. Owner: CJ to dispatch.\n")


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))


def git(cwd, *args, when=None):
    env = os.environ.copy()
    env["GIT_OPTIONAL_LOCKS"] = "0"
    if when:
        env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = when
    cp = subprocess.run(["git", "-c", "user.name=fixture", "-c", "user.email=fixture@example.invalid",
                         "-c", "commit.gpgsign=false", "-c", "init.defaultBranch=main", "-C", str(cwd)] + list(args),
                        capture_output=True, env=env)
    if cp.returncode:
        raise RuntimeError(cp.stderr.decode())
    return cp.stdout.decode().strip()


class ResumeParsing(unittest.TestCase):
    def test_normal(self):
        r = collect.parse_resume(NORMAL)
        self.assertEqual(r["updated"], "2026-10-18")
        self.assertEqual(r["stage"], "PLANNING (Phase 0)")
        self.assertEqual(r["last_completed_step"], "wrote the plan")
        self.assertEqual(r["next_action"], "Codex audits the plan. Owner: CJ to dispatch.")

    def test_missing_fields(self):
        r = collect.parse_resume("# RESUME\n\nOnly free text here.\n")
        self.assertEqual(set(r.values()), {collect.NOT_FOUND})

    def test_crlf_file(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "RESUME.md"
            write(p, NORMAL.replace("\n", "\r\n"))
            self.assertEqual(collect.parse_resume(collect.read_text(p)), collect.parse_resume(NORMAL))

    def test_bom_file_first_line_field(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "RESUME.md"
            write(p, b"\xef\xbb\xbf" + "Updated: 2026-10-11\r\nSTAGE: BUILD\r\n".encode("utf-8"))
            r = collect.parse_resume(collect.read_text(p))
            self.assertEqual(r["updated"], "2026-10-11")
            self.assertEqual(r["stage"], "BUILD")

    def test_bom_in_string(self):
        self.assertEqual(collect.parse_resume("\ufeffUpdated: 2026-01-02\n")["updated"], "2026-01-02")

    def test_empty_label_takes_bullet_lines(self):
        text = "NEXT SINGLE ACTION AND OWNER:\n- CJ: play one run\n- Codex: audit v1.8\n\nWAITING: x\n"
        self.assertEqual(collect.parse_resume(text)["next_action"], "- CJ: play one run\n- Codex: audit v1.8")

    def test_empty_label_without_value(self):
        self.assertEqual(collect.parse_resume("NEXT SINGLE ACTION AND OWNER:\n\nOTHER: y\n")["next_action"],
                         collect.EMPTY)

    def test_fallback_label_and_markdown_bold(self):
        r = collect.parse_resume("**Stage:** BUILD\nNEXT SINGLE ACTION: Claude Code - resume M6.\n")
        self.assertEqual(r["stage"], "BUILD")
        self.assertEqual(r["next_action"], "Claude Code - resume M6.")

    def test_updated_date(self):
        self.assertEqual(collect.updated_date("2026-10-16 late afternoon (Opus 5.5)"), dt.date(2026, 10, 16))
        self.assertIsNone(collect.updated_date("not found"))
        self.assertIsNone(collect.updated_date("2026-13-45"))


class VerdictParsing(unittest.TestCase):
    CASES = [
        ("# Audit\n\n## Verdict\n\n**NEEDS CORRECTIONS.** F5 and F6 are FIXED.\n", "NEEDS CORRECTIONS"),
        ("## Verdict: NOT READY\n\nA write path can destroy RAW.\n", "NOT READY"),
        ("## 1. Verdict\n\n**READY WITH MINOR FIXES.** Two wording corrections remain.\n", "READY WITH MINOR FIXES"),
        ("## Verdict\n\n**READY.** Both findings are resolved.\n", "READY"),
        ("**Verdict:** READY for a SECOND controlled pilot\n", "READY"),
        ("verdict: NEEDS CORRECTIONS\n", "NEEDS CORRECTIONS"),
        ("## Verdict\n\nThe work is fine overall.\n", collect.UNPARSED),
        ("# Audit\n\nNo verdict heading anywhere. NOT READY appears in prose.\n", collect.UNPARSED),
    ]

    def test_cases(self):
        for text, want in self.CASES:
            with self.subTest(text=text[:40]):
                self.assertEqual(collect.parse_verdict(text)[0], want)

    def test_crlf(self):
        self.assertEqual(collect.parse_verdict("## Verdict\r\n\r\n**NOT READY.**\r\n")[0], "NOT READY")


def H(t, name="HANDOFF_x.md"):
    return {"name": name, "time": t}


def A(t, verdict, name="AUDIT_x.md"):
    return {"name": name, "time": t, "verdict": verdict}


class WhoseTurn(unittest.TestCase):
    def test_no_handoff_no_audit(self):
        self.assertEqual(collect.derive_turn(None, None)[0], "unknown")

    def test_handoff_newer_than_audit(self):
        self.assertEqual(collect.derive_turn(H(200), A(100, "NEEDS CORRECTIONS"))[0], "Codex")

    def test_handoff_only(self):
        self.assertEqual(collect.derive_turn(H(200), None)[0], "Codex")

    def test_audit_newer_not_ready_variants(self):
        for v in ("NEEDS CORRECTIONS", "NOT READY", "READY WITH MINOR FIXES"):
            with self.subTest(v=v):
                self.assertEqual(collect.derive_turn(H(100), A(200, v))[0], "Claude Code")

    def test_audit_newer_ready(self):
        self.assertEqual(collect.derive_turn(H(100), A(200, "READY"))[0], "CJ")

    def test_audit_only_ready(self):
        self.assertEqual(collect.derive_turn(None, A(200, "READY"))[0], "CJ")

    def test_audit_newer_unparsed(self):
        owner, reason = collect.derive_turn(H(100), A(200, collect.UNPARSED))
        self.assertEqual(owner, "CJ")
        self.assertIn("no parseable verdict", reason)

    def test_same_time(self):
        self.assertEqual(collect.derive_turn(H(100), A(100, "READY"))[0], "unknown")


def project(**kw):
    p = {"id": "P", "error": None, "audit": None, "handoff": None, "has_remote": True,
         "git": {"dirty_count": 0, "ahead": 0, "behind": 0, "upstream": "origin/main"},
         "resume": {"updated": "2026-10-18"}}
    p.update(kw)
    return p


class AlertRules(unittest.TestCase):
    TODAY = dt.date(2026, 10, 18)

    def levels(self, p):
        return [a["level"] for a in collect.compute_alerts(p, self.TODAY)]

    def test_clean_project_has_no_alerts(self):
        self.assertEqual(self.levels(project()), [])
        self.assertEqual(collect.status_color([]), "green")

    def test_red_needs_corrections_and_not_ready(self):
        for v in ("NEEDS CORRECTIONS", "NOT READY"):
            with self.subTest(v=v):
                alerts = collect.compute_alerts(project(audit=A(1, v)), self.TODAY)
                self.assertEqual([a["level"] for a in alerts], ["red"])
                self.assertIn(v, alerts[0]["text"])
                self.assertTrue(alerts[0]["fix"])

    def test_ready_variants_are_not_red(self):
        for v in ("READY", "READY WITH MINOR FIXES", collect.UNPARSED):
            self.assertEqual(self.levels(project(audit=A(1, v))), [])

    def test_amber_rules(self):
        self.assertEqual(self.levels(project(git={"dirty_count": 3, "ahead": 0})), ["amber"])
        self.assertEqual(self.levels(project(git={"dirty_count": 0, "ahead": 2, "upstream": "origin/main"})), ["amber"])
        self.assertEqual(self.levels(project(has_remote=False)), ["amber"])
        self.assertEqual(self.levels(project(resume={"updated": "2026-10-10 (x)"})), ["amber"])

    def test_resume_age_boundary(self):
        self.assertEqual(self.levels(project(resume={"updated": "2026-10-11"})), [])  # 7 days: not older
        self.assertEqual(self.levels(project(resume={"updated": "2026-10-10"})), ["amber"])  # 8 days
        self.assertEqual(self.levels(project(resume={"updated": collect.NOT_FOUND})), [])

    def test_red_sorted_first_and_color(self):
        alerts = collect.compute_alerts(project(git={"dirty_count": 1, "ahead": 0}, audit=A(1, "NOT READY")), self.TODAY)
        self.assertEqual([a["level"] for a in alerts], ["red", "amber"])
        self.assertEqual(collect.status_color(alerts), "red")
        self.assertEqual(collect.status_color([{"level": "amber"}]), "amber")

    def test_every_alert_has_text_and_fix(self):
        p = project(git={"dirty_count": 1, "ahead": 1, "upstream": "o/m"}, has_remote=False,
                    resume={"updated": "2020-01-01"}, audit=A(1, "NOT READY"), error="boom")
        for a in collect.compute_alerts(p, self.TODAY):
            self.assertTrue(a["text"] and a["fix"], a)


class PathGuards(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.p = self.root / "proj"
        (self.p / ".git").mkdir(parents=True)
        write(self.p / "RESUME.md", NORMAL)
        write(self.p / "CLAUDE.md", "secret-ish rules")
        write(self.p / "50_HANDOFF" / "HANDOFF_20261018_a.md", "# handoff")
        write(self.p / "50_HANDOFF" / "notes.txt", "not markdown")
        (self.p / "50_HANDOFF" / "dir.md").mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def doc(self, name, folder="50_HANDOFF"):
        return guard.doc_path(self.root, "proj", folder, name)

    def test_allowed_file(self):
        self.assertEqual(self.doc("HANDOFF_20261018_a.md").name, "HANDOFF_20261018_a.md")

    def test_traversal_names_rejected(self):
        bad = ["../RESUME.md", "..\\RESUME.md", "..", ".", "sub/x.md", "50_HANDOFF\\HANDOFF_20261018_a.md",
               "C:\\Windows\\win.ini.md", "\\\\server\\share\\x.md", ".hidden.md", "x.md\x00", "", None,
               "..\\..\\CLAUDE.md", "%2e%2e/RESUME.md"]
        for name in bad:
            with self.subTest(name=name):
                with self.assertRaises(server.NotAllowed):
                    self.doc(name)

    def test_disallowed_extension_rejected(self):
        with self.assertRaises(server.NotAllowed):
            self.doc("notes.txt")

    def test_root_folder_allows_only_resume_and_readme(self):
        self.assertEqual(self.doc("RESUME.md", folder="").name, "RESUME.md")
        for name, folder in (("CLAUDE.md", ""), ("RESUME.md", ".git"), ("x.md", "70_LOGS"), ("x.md", "10_DOCS")):
            with self.subTest(name=name, folder=folder):
                with self.assertRaises(server.NotAllowed):
                    self.doc(name, folder)

    def test_directory_named_md_rejected(self):
        with self.assertRaises(server.NotAllowed):
            self.doc("dir.md")

    def test_oversize_rejected(self):
        big = b"x" * (collect.MAX_FILE_BYTES + 1)
        write(self.p / "50_HANDOFF" / "HANDOFF_big.md", big)
        write(self.p / "README.md", big)
        with self.assertRaises(server.NotAllowed):
            self.doc("HANDOFF_big.md")
        with self.assertRaises(server.NotAllowed):
            server.resolve_doc(self.root, "proj", "readme")
        with self.assertRaises(ValueError):
            collect.read_text(self.p / "README.md")

    def test_exactly_max_size_allowed(self):
        write(self.p / "README.md", b"x" * collect.MAX_FILE_BYTES)
        self.assertEqual(server.resolve_doc(self.root, "proj", "readme").name, "README.md")

    def test_unknown_project_ids_rejected(self):
        for pid in ["..", "", "proj/..", "proj\\..\\proj", "C:\\", "nonexistent", "PROJ ", "proj/../proj"]:
            with self.subTest(pid=pid):
                with self.assertRaises(server.NotAllowed):
                    server.resolve_project(self.root, pid)
        self.assertEqual(server.resolve_project(self.root, "proj"), self.p)

    def test_doc_kinds(self):
        self.assertEqual(server.resolve_doc(self.root, "proj", "resume").name, "RESUME.md")
        for kind in ("claude", "../CLAUDE.md", "CLAUDE.md", "audit", ""):
            with self.subTest(kind=kind):
                with self.assertRaises(server.NotAllowed):
                    server.resolve_doc(self.root, "proj", kind)


class FixtureRepos(unittest.TestCase):
    """Real git repos in a temp root: whose turn, STATUS.json freshness, error isolation, label gate."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        a = cls.root / "alpha"
        a.mkdir()
        git(a, "init", "-q")
        write(a / "RESUME.md", NORMAL)
        write(a / "50_HANDOFF" / "HANDOFF_20261017_one.md", "# handoff one")
        git(a, "add", "-A")
        git(a, "commit", "-q", "-m", "handoff", when="2026-10-17T10:00:00-04:00")
        write(a / "60_AUDIT" / "AUDIT_20261017_one.md", "# Audit\n\n## Verdict\n\n**NEEDS CORRECTIONS.** F1.\n")
        git(a, "add", "-A")
        git(a, "commit", "-q", "-m", "audit", when="2026-10-17T12:00:00-04:00")
        broken = cls.root / "broken"
        (broken / ".git").mkdir(parents=True)  # not a valid repository
        write(broken / "RESUME.md", NORMAL)
        (cls.root / "plainfolder").mkdir()  # no .git: not a node
        cls.today = dt.date(2026, 10, 18)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def snap(self, label_reader=LABEL_OK):
        return collect.build_snapshot(self.root, "test", label_reader=label_reader, today=self.today)

    def test_discovery_and_turn(self):
        s = self.snap()
        ids = [p["id"] for p in s["projects"]]
        self.assertEqual(ids, ["alpha", "broken"])
        alpha = s["projects"][0]
        self.assertIsNone(alpha["error"])
        self.assertEqual(alpha["audit"]["verdict"], "NEEDS CORRECTIONS")
        self.assertTrue(alpha["handoff"]["committed"] and alpha["audit"]["committed"])
        self.assertEqual(alpha["turn"]["owner"], "Claude Code")
        self.assertTrue(alpha["turn"]["method"].startswith("from handoff/audit order"), alpha["turn"]["method"])
        self.assertEqual(alpha["turn"]["source"], "files")
        self.assertEqual(alpha["git"]["branch"], "main")
        self.assertEqual(len(alpha["commits"]), 2)
        self.assertEqual(alpha["color"], "red")
        self.assertIn("amber", [x["level"] for x in alpha["alerts"]])  # no remote

    def test_one_broken_project_does_not_break_others(self):
        s = self.snap()
        broken = s["projects"][1]
        self.assertTrue(broken["error"])
        self.assertEqual(broken["color"], "red")
        self.assertEqual(broken["resume"]["stage"], "PLANNING (Phase 0)")
        self.assertIsNone(s["projects"][0]["error"])
        json.dumps(s)  # the snapshot is serializable

    def test_label_mismatch_reads_nothing(self):
        for reader in (lambda r: "OTHER", lambda r: None, lambda r: "aitools"):
            s = self.snap(label_reader=reader)
            self.assertEqual(s["projects"], [])
            self.assertEqual(s["overall"], "red")
            self.assertIn("Nothing under", s["error"])
            self.assertFalse(s["label"]["ok"])

    def test_status_json_fresh_then_stale(self):
        a = self.root / "alpha"
        g = collect.git_state(a)
        status = {"schema": "aitools-status/1", "project": "alpha", "generated_at": "2026-10-18T09:00:00-04:00",
                  "inputs": {"rule": "aitools-fp/1", "head": g["head"], "head_ref": g["head_ref"],
                             "index": collect.index_fingerprint(a), "loop_card": collect.loop_card_fingerprint(a),
                             "worktree": None},
                  "turn": {"owner": "CODEX", "reason": "fixture says Codex"}}
        write(a / "70_LOGS" / "STATUS.json", b"\xef\xbb\xbf" + json.dumps(status).encode("utf-8"))
        p = collect.collect_project(self.root, "alpha", self.today)
        self.assertEqual(p["turn"]["owner"], "Codex")
        self.assertTrue(p["turn"]["method"].startswith("STATUS.json"))
        write(a / "notes.md", "x")
        git(a, "add", "notes.md")
        git(a, "commit", "-q", "-m", "later", when="2026-10-17T13:00:00-04:00")
        p = collect.collect_project(self.root, "alpha", self.today)
        self.assertEqual(p["turn"]["owner"], "Claude Code")
        self.assertIn("STATUS.json is stale", p["turn"]["method"])
        self.assertIn("new commit(s)", p["turn"]["method"])
        write(a / "70_LOGS" / "STATUS.json", "{not json")
        p = collect.collect_project(self.root, "alpha", self.today)
        self.assertIn("STATUS.json unreadable", p["turn"]["method"])

    def test_git_wrapper_refuses_write_commands(self):
        for args in (("fetch",), ("pull",), ("commit", "-m", "x"), ("checkout", "main"), ("gc",)):
            with self.assertRaises(collect.GitError):
                collect._git(self.root / "alpha", *args)


class ServerBehaviour(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        p = cls.root / "proj"
        (p / ".git").mkdir(parents=True)
        write(p / "RESUME.md", NORMAL)
        write(p / "CLAUDE.md", "must never be served")
        cls.srv = server.GuiServer(0, cls.root, label_reader=LABEL_OK)
        cls.port = cls.srv.server_port
        cls.thread = threading.Thread(target=cls.srv.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        cls.thread.join(5)
        cls.tmp.cleanup()

    def request(self, path, method="GET", host=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        headers = {"Host": host} if host else {}
        c.request(method, path, headers=headers)
        r = c.getresponse()
        body = r.read()
        c.close()
        return r.status, body

    def test_binds_loopback_only(self):
        self.assertEqual(self.srv.server_address[0], "127.0.0.1")

    def test_resume_served(self):
        status, body = self.request("/api/file?project=proj&doc=resume")
        self.assertEqual(status, 200)
        self.assertIn("Codex audits the plan", json.loads(body)["text"])

    def test_rejections_are_404(self):
        for path in ["/api/file?project=proj&doc=../CLAUDE.md", "/api/file?project=proj&doc=claude",
                     "/api/file?project=..&doc=resume", "/api/file?project=proj%2F..&doc=resume",
                     "/api/file?project=proj&doc=resume&doc=readme", "/api/file?project=proj&doc=readme",
                     "/CLAUDE.md", "/proj/RESUME.md", "/..%2f..%2fCLAUDE.md", "/app.js/../CLAUDE.md",
                     "/static/index.html", "/api/file"]:
            with self.subTest(path=path):
                status, body = self.request(path)
                self.assertEqual(status, 404)
                self.assertNotIn(b"must never be served", body)

    def test_other_methods_and_bad_host_rejected(self):
        self.assertEqual(self.request("/api/workspaces", method="POST")[0], 404)
        self.assertEqual(self.request("/api/workspaces", method="DELETE")[0], 404)
        self.assertEqual(self.request("/api/workspaces", host="evil.example:%d" % self.port)[0], 404)

    def test_busy_port_refused(self):
        s = socket.socket()
        try:
            s.bind(("127.0.0.1", 0))
            s.listen(1)
            with self.assertRaises(server.PortBusy):
                server.GuiServer(s.getsockname()[1], self.root, label_reader=LABEL_OK)
        finally:
            s.close()


if __name__ == "__main__":
    unittest.main()


class ArchiveBoundary(unittest.TestCase):
    def test_discovery_never_stats_or_enters_archived_root_entry(self):
        from unittest import mock
        entry=mock.Mock();entry.name='999_PCARCHIVE'
        entry.stat.side_effect=AssertionError('Archive entry must not be inspected')
        with mock.patch.object(collect.os,'scandir',return_value=[entry]):
            self.assertEqual(collect.discover_projects('fixture-root'),[])
        with self.assertRaises(collect.guard.Refused):collect.guard.project_dir('fixture-root','999_PCARCHIVE')
