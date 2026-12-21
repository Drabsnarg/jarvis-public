"""D33 part 4: memory and import staging (D6; 10_DOCS/FULLRUN_DESIGN.md part 4).

Real guarded DB on a temp data root; local temp files only; no network, no process start (audit
hook) except the GUI test's own 127.0.0.1 server. Covers: the secret scan and redaction; local-file
import of txt, md, jsonl and csv into STAGING only; the path rules (no URL, no UNC path, no link,
no other type, size); CJ-only decisions (a flagged item needs an explicit choice; decided items are
final, also in the DB); search with FTS5 and with the plain word index, and the data class (O1):
a public caller never sees a sensitive memory, results carry their class into a model call; the CLI,
the GUI panel (redacted previews only; token-protected decisions) and the report.
"""
import _winapi
import http.client
import io
import json
import os
import sqlite3
import sys
import tempfile
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from alert_support import FakeSecretBackend  # noqa: E402
from engine_support import forbid_network_and_spawn, remove_fixture, temp_home  # noqa: E402
from team_support import team_config  # noqa: E402
from jarvis_engine import actionlog, cli, config, db, keystore, lanes, memory as mem, report, secretscan  # noqa: E402

KEY = "sk-" + "A1b2C3d4E5f6G7h8I9j0K1l2"  # built here so no real-looking key sits in the file
CARD = "4111 1111 1111 1111"  # the well-known test number (passes Luhn)


class Scan(unittest.TestCase):
    def test_every_kind_is_found_and_redacted_without_keeping_the_secret(self):
        samples = {
            "private_key": "-----BEGIN RSA PRIVATE KEY-----\nMIIEow\n-----END RSA PRIVATE KEY-----",
            "aws_key": "AKIA" + "ABCDEFGHIJKLMNOP", "api_key": KEY, "github_token": "ghp_" + "a" * 36,
            "slack_token": "xoxb-" + "1234567890-abcdef", "google_key": "AIza" + "B" * 35,
            "bearer_token": "Authorization: Bearer " + "abcDEF123456789xyzzy", "jwt": "eyJhbGciOiJIUzI1.eyJzdWIiOiIxMjM0.abcdefghijklmnop",
            "password": "password = hunter22", "card_number": CARD}
        for kind, s in samples.items():
            with self.subTest(kind=kind):
                text = "before " + s + " after"
                found = secretscan.find(text)
                self.assertIn(kind, [f.kind for f in found])
                red = secretscan.redact(text, found)
                self.assertIn("[REDACTED", red)
                self.assertTrue(red.startswith("before ") and red.endswith(" after"))
                self.assertFalse(any(hasattr(f, "text") for f in found))

    def test_plain_text_and_non_luhn_numbers_are_left_alone(self):
        for text in ("Meeting at 10:30 about the bakery.", "Order 4111 1111 1111 1112 shipped", "phone 555-010-0199",
                     "the password policy changed", ""):
            with self.subTest(text=text):
                self.assertEqual(secretscan.find(text), [])


class MemCase(unittest.TestCase):
    isolate = True  # the GUI test talks to its own 127.0.0.1 server, so it runs without the hook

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
        self.dir = tempfile.mkdtemp(prefix="jx-memsrc-")
        self.addCleanup(remove_fixture, self.dir)

    def file(self, name, text):
        p = os.path.join(self.dir, name)
        Path(p).write_text(text, encoding="utf-8")
        return p

    def stage(self, name, text, **kw):
        return mem.import_file(self.conn, self.log, self.file(name, text), **kw)

    def staged(self):
        return mem.staging(self.conn)


class Import(MemCase):
    def test_four_file_types_land_in_staging_only(self):
        self.assertEqual(self.stage("a.txt", "First note.\n\nSecond note."), (2, 0))
        self.assertEqual(self.stage("b.md", "# Bakery\nRosa opens at 7.\n\n# Cakes\nCorner Cakes closes Mondays."), (2, 0))
        self.assertEqual(self.stage("c.jsonl", json.dumps({"text": "Gym at 6", "title": "Habits"}) + "\n"), (1, 0))
        self.assertEqual(self.stage("d.csv", "title,text\nCar,Oil change in March\n"), (1, 0))
        rows = self.staged()
        self.assertEqual([r["title"] for r in rows], ["", "", "Bakery", "Cakes", "Habits", "Car"])
        self.assertEqual({r["data_class"] for r in rows}, {"sensitive"}, "private unless CJ says public")
        self.assertEqual(mem.counts(self.conn)["memories"], 0, "nothing is merged by an import")
        self.assertIn(("approval", "cj_cli", "memory_staged"), [(r["kind"], r["actor"], r["code"])
                                                                for r in actionlog.rows(self.conn)])

    def test_secrets_are_flagged_and_previews_redacted(self):
        n, flagged = self.stage("s.txt", "My key is %s ok\n\nCard %s\n\nNothing here." % (KEY, CARD))
        self.assertEqual((n, flagged), (3, 2))
        rows = self.staged()
        self.assertEqual(rows[0]["findings"], {"api_key": 1})
        self.assertNotIn(KEY, json.dumps(rows))
        self.assertNotIn(CARD, json.dumps(rows))
        self.assertIn("[REDACTED api_key]", rows[0]["preview"])

    def test_only_local_files_of_the_four_types(self):
        exe = self.file("x.exe", "MZ")
        big = self.file("big.txt", "x" * (mem.MAX_FILE_BYTES + 1))
        for path, code in (("http://example.com/notes.txt", "not_a_local_path"),
                           ("\\\\server\\share\\notes.txt", "not_a_local_path"), ("notes.txt", "not_a_local_path"),
                           (os.path.join(self.dir, "..", "x.txt"), "not_a_local_path"), (exe, "unsupported_type"),
                           (big, "too_big"), (os.path.join(self.dir, "missing.txt"), "missing")):
            with self.subTest(path=path), self.assertRaises(mem.MemoryRefused) as cm:
                mem.import_file(self.conn, self.log, path)
            self.assertEqual(cm.exception.code, code)
        real = os.path.join(self.dir, "real")
        os.mkdir(real)
        Path(real, "n.txt").write_text("hello", encoding="utf-8")
        _winapi.CreateJunction(real, os.path.join(self.dir, "via"))
        with self.assertRaises(mem.MemoryRefused) as cm:
            mem.import_file(self.conn, self.log, os.path.join(self.dir, "via", "n.txt"))
        self.assertEqual(cm.exception.code, "link")
        with self.assertRaises(mem.MemoryRefused):
            mem.import_file(self.conn, self.log, self.file("ok.txt", "x"), actor="service")


class Decide(MemCase):
    def test_cj_only_and_a_flagged_item_needs_an_explicit_choice(self):
        self.stage("s.txt", "Key %s here\n\nClean note about Rosa's Bakery." % KEY)
        flagged, clean = [r["id"] for r in self.staged()]
        for actor in ("service", "core", "scheduler"):
            with self.assertRaises(mem.MemoryRefused):
                mem.decide(self.conn, self.log, clean, "merge", actor)
        with self.assertRaises(mem.MemoryRefused) as cm:
            mem.decide(self.conn, self.log, flagged, "merge", "cj_cli")
        self.assertEqual(cm.exception.code, "flagged_needs_choice")
        self.assertEqual(mem.decide(self.conn, self.log, flagged, "merge_redacted", "cj_gui"), "merged")
        self.assertEqual(mem.decide(self.conn, self.log, clean, "merge", "cj_cli"), "merged")
        texts = [r[0] for r in self.conn.execute("SELECT text FROM memory ORDER BY id")]
        self.assertEqual(texts[0], "Key [REDACTED api_key] here")
        with self.assertRaises(mem.MemoryRefused) as cm:
            mem.decide(self.conn, self.log, clean, "reject", "cj_cli")
        self.assertEqual(cm.exception.code, "already_decided")
        codes = [r["code"] for r in actionlog.rows(self.conn) if r["kind"] == "approval"]
        self.assertIn("memory_refused_flagged_needs_choice", codes)
        self.assertIn("memory_merge_redacted", codes)

    def test_merge_as_is_keeps_the_text_item_by_item_and_reject_merges_nothing(self):
        self.stage("s.txt", "Key %s here\n\nAnother key %s" % (KEY, KEY))
        a, b = [r["id"] for r in self.staged()]
        mem.decide(self.conn, self.log, a, "merge_as_is", "cj_cli")
        mem.decide(self.conn, self.log, b, "reject", "cj_cli")
        self.assertEqual([r[0] for r in self.conn.execute("SELECT text FROM memory")], ["Key %s here" % KEY])

    def test_the_database_keeps_decisions_final_and_cj_only(self):
        self.stage("a.txt", "one\n\ntwo")
        a, b = [r["id"] for r in self.staged()]
        with self.assertRaisesRegex(sqlite3.DatabaseError, "only CJ"):
            self.conn.execute("UPDATE memory_staging SET state = 'merged', decided_by = 'service' WHERE id = ?", (a,))
        mem.decide(self.conn, self.log, a, "reject", "cj_cli")
        with self.assertRaisesRegex(sqlite3.DatabaseError, "final"):
            self.conn.execute("UPDATE memory_staging SET state = 'staged' WHERE id = ?", (a,))


class Search(MemCase):
    def setUp(self):
        super().setUp()
        mem.add(self.conn, "notes", "public", "Rosa's Bakery opens at seven every morning", "Bakery")
        mem.add(self.conn, "diary", "sensitive", "My doctor appointment at the bakery corner on Friday", "Health")
        mem.add(self.conn, "notes", "public", "The gym closes early on Sundays")

    def test_both_backends_rank_and_respect_the_data_class(self):
        self.assertEqual(mem.ensure_index(self.conn), "fts5", "FTS5 is available on this PC (Python 3.12)")
        for backend in ("fts5", "terms"):
            with self.subTest(backend=backend):
                pub = mem.search(self.conn, "bakery", "public", backend=backend)
                self.assertEqual([r["source"] for r in pub], ["notes"], "a public caller never sees the diary")
                both = mem.search(self.conn, "bakery", "sensitive", backend=backend)
                self.assertEqual(sorted(r["data_class"] for r in both), ["public", "sensitive"])
                self.assertTrue(all(isinstance(r["item"], lanes.Tagged) for r in both))
                self.assertEqual(mem.search(self.conn, "", "sensitive", backend=backend), [])
                self.assertEqual(mem.search(self.conn, 'bakery" OR "x', "public", backend=backend)[0]["source"], "notes")

    def test_a_sensitive_result_keeps_a_model_call_sensitive(self):
        cfg = config.load(team_config())
        items = [r["item"] for r in mem.search(self.conn, "bakery", "sensitive")]
        cls, _ = lanes.effective_class(cfg, "prospecting", "jarvis", items)
        self.assertEqual(cls, "sensitive", "O1: a public lane carrying a private memory is a private call")
        pub = [r["item"] for r in mem.search(self.conn, "bakery", "public")]
        self.assertEqual(lanes.effective_class(cfg, "prospecting", "jarvis", pub)[0], "public")

    def test_without_fts5_the_word_index_is_used(self):
        self.conn.execute("DROP TABLE memory_fts")
        self.assertFalse(mem.has_fts(self.conn))
        self.assertEqual(len(mem.search(self.conn, "gym sundays", "public", backend="terms")), 1)


class CliGuiReport(MemCase):
    def cli(self, *argv):
        out = io.StringIO()
        code = cli.main(list(argv), environ={"JARVIS_HOME": self.home}, allowed_base=self.base, resolver=self.vols,
                        out=out, require_release=False, secrets=keystore.AlertSecrets(FakeSecretBackend()),
                        task_query=lambda: "n/a")
        return code, out.getvalue()

    def test_cli_import_staging_merge_search_status(self):
        p = self.file("n.md", "# Shop\nRosa's Bakery opens at 7.\n\nKey %s" % KEY)
        code, text = self.cli("memory", "import", p, "--source", "phone notes", "--class", "public")
        self.assertEqual(code, 0, text)
        self.assertIn("Staged 2 item(s)", text)
        text = self.cli("memory", "staging")[1]
        self.assertIn("[REDACTED api_key]", text)
        self.assertNotIn(KEY, text)
        ids = [r["id"] for r in self.staged()]
        self.assertEqual(self.cli("memory", "merge", "--id", str(ids[1]))[0], 2, "flagged: plain merge refused")
        self.assertEqual(self.cli("memory", "merge", "--id", str(ids[0]))[0], 0)
        self.assertIn("1 match(es)", self.cli("memory", "search", "bakery")[1])
        self.assertIn("Search uses SQLite full-text search (FTS5)", self.cli("memory", "status")[1])
        self.assertIn("1 imported memory item(s) wait for your OK", self.cli("doctor", "--report")[1])
        self.assertEqual(self.cli("memory", "import", "http://x.example/a.txt")[0], 2)



class Gui(MemCase):
    isolate = False

    def test_gui_panel_shows_redacted_previews_and_decisions_need_the_token(self):
        self.stage("s.txt", "Key %s\n\nRosa bakes bread." % KEY)
        from jarvis_gui import runtime, server
        root = tempfile.mkdtemp(prefix="jx-memgui-")
        self.addCleanup(remove_fixture, root)
        view = runtime.RuntimeView(self.home, allowed_base=self.base, resolver=self.vols)
        srv = server.GuiServer(0, root, label_reader=lambda p: "AITOOLS", runtime_view=view)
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
            out = (r.status, r.read())
            c.close()
            return out
        status, raw = req("GET", "/api/memory")
        self.assertEqual(status, 200)
        self.assertNotIn(KEY.encode(), raw, "the raw text never reaches the page")
        d = json.loads(raw)
        flagged, clean = [r["id"] for r in d["staging"]]
        self.assertEqual(req("POST", "/api/memory/decide", {"id": clean, "decision": "merge"}, token=False)[0], 403)
        self.assertEqual(req("POST", "/api/memory/decide", {"id": flagged, "decision": "merge"})[0], 409)
        self.assertEqual(req("POST", "/api/memory/decide", {"id": clean, "decision": "merge"})[0], 200)
        self.assertEqual(json.loads(req("GET", "/api/memory?q=rosa")[1])["results"][0]["text"], "Rosa bakes bread.")
        self.assertEqual(req("GET", "/api/memory?q=a&x=1")[0], 404)
        js = (Path(__file__).resolve().parents[1] / "20_SRC" / "jarvis_gui" / "static" / "memory.js").read_text(
            encoding="utf-8")
        self.assertNotRegex(js, r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|eval\(")


if __name__ == "__main__":
    unittest.main()
