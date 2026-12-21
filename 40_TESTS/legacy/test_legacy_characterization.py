"""Characterization tests for the legacy engine: they pin down CURRENT behaviour, bugs included.

The legacy code (20_SRC/main.py, 20_SRC/core/, 20_SRC/skills/, 30_SCRIPTS/; moved in Step 2) is not changed. Every test runs it in a child
Python (`-I -B -X utf8`) whose cwd is a fresh temp dir, with HOME/USERPROFILE/TEMP pointed there:
- core/config.py's DB_PATH and TEST_TRACKER_PATH (fixed next to the code, under <repo>/data/) are
  re-pointed into the temp dir BEFORE core.memory or skills import them (they copy the values with
  `from core.config import ...`);
- python-dotenv (not installed) is replaced by a stub that records its call and reads nothing, so
  the repo's .env is never read;
- openpyxl (not installed) is replaced by an import-only stand-in that fails loudly on any use,
  unless a test installs the small in-memory double of the five openpyxl calls TrackerSkill makes.
  The double is NOT a workbook: these tests characterize the skill's row logic, not .xlsx I/O;
- an audit hook (sys.addaudithook) refuses any write, mkdir, rename or delete outside the temp dir,
  any SQLite file outside it, any socket and any process spawn (so `claude` can never start).
setUpModule/tearDownModule snapshot the repo tree (HEAD, git status --porcelain --ignored, and every
file's size and mtime outside .git and 70_LOGS) and fail the run if anything changed.
Python 3.12, stdlib only.
"""
import datetime as dt
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
LOGS = REPO / "70_LOGS"
HAVE_OPENPYXL = importlib.util.find_spec("openpyxl") is not None
HAVE_DOTENV = importlib.util.find_spec("dotenv") is not None

# Runs first in every child. argv[1] = repo root. cwd = the child's own temp dir.
PRELUDE = r'''
import json, os, sys, types
from pathlib import Path
sys.dont_write_bytecode = True
TMP = os.path.normcase(os.path.realpath(os.getcwd()))
REPO = sys.argv[1]

def _inside(p):
    try:
        p = os.path.normcase(os.path.realpath(os.fsdecode(p)))
        return os.path.commonpath([p, TMP]) == TMP
    except (TypeError, ValueError):  # not a path, or another drive
        return False

_WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC
_ONE_PATH = {"os.mkdir", "os.remove", "os.rmdir", "os.truncate", "os.chmod", "os.utime", "shutil.rmtree"}
_TWO_PATHS = {"os.rename", "os.replace", "os.symlink", "os.link", "shutil.copyfile", "shutil.move"}
_BLOCKED = {"socket.connect", "socket.bind", "socket.getaddrinfo", "socket.gethostbyname",
            "subprocess.Popen", "os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.startfile",
            "os.fork", "urllib.Request", "webbrowser.open", "ctypes.dlopen"}

def _hook(event, args):
    if event == "open":
        path, mode, flags = args
        if path is None or isinstance(path, int):
            return
        writing = (isinstance(mode, str) and any(c in mode for c in "wax+")) or bool((flags or 0) & _WRITE_FLAGS)
        if writing and not _inside(path):
            raise PermissionError("isolation: write outside the temp dir: %r" % (path,))
    elif event == "sqlite3.connect":
        if not _inside(args[0]):
            raise PermissionError("isolation: SQLite outside the temp dir: %r" % (args[0],))
    elif event in _ONE_PATH or event in _TWO_PATHS:
        for p in args[:2 if event in _TWO_PATHS else 1]:
            if not _inside(p):
                raise PermissionError("isolation: %s outside the temp dir: %r" % (event, p))
    elif event in _BLOCKED:
        raise PermissionError("isolation: %s blocked" % event)

sys.addaudithook(_hook)

DOTENV_CALLS = []
if os.environ.get("LEGACY_REAL_DOTENV") != "1":
    _dotenv = types.ModuleType("dotenv")
    def _load_dotenv(dotenv_path=None, *a, **k):
        DOTENV_CALLS.append(str(dotenv_path))
        return False
    _dotenv.load_dotenv = _load_dotenv
    sys.modules["dotenv"] = _dotenv

class _NoOpenpyxl(types.ModuleType):
    """Import-only stand-in: openpyxl is not installed. Any use fails loudly."""
    def __getattr__(self, name):
        raise RuntimeError("openpyxl is not installed (import-only stand-in): %s" % name)
if os.environ.get("LEGACY_STUB_OPENPYXL") == "1":
    sys.modules["openpyxl"] = _NoOpenpyxl("openpyxl")

sys.path.insert(0, os.path.join(REPO, "20_SRC"))  # main.py, core/, skills/ live here since the Step 2 move

def patch_config():
    import core.config as cfg
    orig = {"DB_PATH": str(cfg.DB_PATH), "TEST_TRACKER_PATH": str(cfg.TEST_TRACKER_PATH)}
    cfg.DB_PATH = Path(TMP) / "data" / "jarvis.db"
    cfg.TEST_TRACKER_PATH = Path(TMP) / "data" / "test_tracker.xlsx"
    return cfg, orig

def rows(sql="SELECT id, type, text, timestamp FROM events ORDER BY id"):
    import sqlite3
    db = Path(TMP) / "data" / "jarvis.db"
    if not db.exists():
        return None
    c = sqlite3.connect(db)
    try:
        return [list(r) for r in c.execute(sql)]
    finally:
        c.close()

def result(obj):
    sys.stdout.write("\nRESULT " + json.dumps(obj, default=str) + "\n")
    sys.stdout.flush()
'''

# In-memory double of the openpyxl calls TrackerSkill makes: load_workbook(path), wb["Work Items"],
# ws.iter_rows(min_row=2, values_only=True), ws.append(row), wb.save(path). Not a workbook format.
DOUBLE = r'''
import openpyxl
class Sheet:
    def __init__(self, rows):
        self.rows, self.appended = [list(r) for r in rows], []
    def iter_rows(self, min_row=1, values_only=False):
        assert values_only and min_row == 2
        return iter([tuple(r) for r in self.rows[1:]])
    def append(self, row):
        self.rows.append(list(row)); self.appended.append(list(row))
class Book:
    def __init__(self, rows, sheet="Work Items", save_error=None):
        self.ws, self.sheet, self.saved, self.save_error = Sheet(rows), sheet, [], save_error
    def __getitem__(self, name):
        if name != self.sheet:
            raise KeyError("Worksheet %s does not exist." % name)  # what openpyxl raises
        return self.ws
    def save(self, path):
        if self.save_error:
            raise self.save_error
        self.saved.append(str(path))
CALLS = []
def install(book=None, load_error=None):
    def load_workbook(path):
        CALLS.append(str(path))
        if load_error:
            raise load_error
        return book
    openpyxl.load_workbook = load_workbook
HEADER = ["Item ID", "Project", "Type", "Parent Item", "Title / What needs doing", "Status", "Priority",
          "Date Added", "Due Date", "Notes"]
'''

ASK_TITLE = "What should I add? Try: add tracker: <title>"
DONT_KNOW = "I don't know how to do that yet."


def _snapshot():
    """HEAD, git status (incl. ignored files) and (size, mtime) of every file/folder outside .git and 70_LOGS."""
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0")
    git = ["git", "-c", "core.fsmonitor=false", "-C", str(REPO)]
    status = subprocess.run(git + ["status", "--porcelain", "--ignored"], capture_output=True, text=True,
                            env=env, check=True).stdout
    head = subprocess.run(git + ["rev-parse", "HEAD"], capture_output=True, text=True, env=env, check=True).stdout.strip()
    files = {}
    for dirpath, dirnames, filenames in os.walk(REPO):
        if os.path.samefile(dirpath, REPO):
            dirnames[:] = [d for d in dirnames if d not in (".git", "70_LOGS")]
        for d in dirnames:
            files[os.path.relpath(os.path.join(dirpath, d), REPO) + os.sep] = "dir"
        for name in filenames:
            p = os.path.join(dirpath, name)
            s = os.stat(p, follow_symlinks=False)
            files[os.path.relpath(p, REPO)] = (s.st_size, s.st_mtime_ns)
    return {"head": head, "status": status, "files": files}


_BEFORE = None


def setUpModule():
    global _BEFORE
    _BEFORE = _snapshot()


def tearDownModule():
    after = _snapshot()
    b, a = _BEFORE["files"], after["files"]
    changed = sorted(k for k in set(b) | set(a) if b.get(k) != a.get(k))
    same = _BEFORE["head"] == after["head"] and _BEFORE["status"] == after["status"] and not changed
    verdict = "IDENTICAL" if same else "CHANGED"
    lines = ["Legacy characterization isolation proof %s" % dt.datetime.now().astimezone().isoformat(timespec="seconds"),
             "repo: %s" % REPO,
             "head: before=%s after=%s" % (_BEFORE["head"], after["head"]),
             "git status --porcelain --ignored: %s" % ("same" if _BEFORE["status"] == after["status"] else "DIFFERENT"),
             "status lines: %d" % len(after["status"].splitlines()),
             "files and folders compared (outside .git and 70_LOGS): %d" % len(a),
             "changed: %s" % (", ".join(changed) or "none"),
             "RESULT: %s" % verdict]
    try:
        LOGS.mkdir(exist_ok=True)
        out = LOGS / ("legacy_isolation_proof_%s.txt" % dt.datetime.now().strftime("%Y%m%d-%H%M%S"))
        out.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print("\n  legacy isolation proof written to %s: RESULT: %s" % (out, verdict))
    except OSError as ex:
        print("\n  legacy isolation proof not written (%s): RESULT: %s" % (ex, verdict))
    if not same:
        raise AssertionError("legacy tests changed the repo tree: " + "; ".join(lines[2:]))


class LegacyCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="jx-legacy-")
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def run_child(self, body, stdin="", stub_openpyxl=True, real_dotenv=False, extra_env=None, double=False):
        env = {k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR", "PATH", "COMSPEC") if k in os.environ}
        env.update({"HOME": str(self.tmp), "USERPROFILE": str(self.tmp), "TEMP": str(self.tmp), "TMP": str(self.tmp)})
        if stub_openpyxl:
            env["LEGACY_STUB_OPENPYXL"] = "1"
        if real_dotenv:
            env["LEGACY_REAL_DOTENV"] = "1"
        env.update(extra_env or {})
        code = PRELUDE + "\n" + (DOUBLE if double else "") + "\n" + textwrap.dedent(body)
        cp = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", "-c", code, str(REPO)], cwd=self.tmp,
                            env=env, input=stdin, capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertNotIn("isolation:", cp.stderr, cp.stderr)
        res = None
        for line in cp.stdout.splitlines():
            if line.startswith("RESULT "):
                res = json.loads(line[len("RESULT "):])
        return cp, res

    def child(self, body, **kw):
        cp, res = self.run_child(body, **kw)
        self.assertEqual(cp.returncode, 0, cp.stderr)
        self.assertIsNotNone(res, cp.stdout + cp.stderr)
        return res

    def inside_tmp(self, path):
        return os.path.normcase(os.path.realpath(path)).startswith(os.path.normcase(os.path.realpath(self.tmp)) + os.sep)


class Isolation(LegacyCase):
    def test_guard_refuses_outside_writes_network_and_spawns(self):
        """The audit hook is not vacuous: each forbidden action is refused in the child."""
        with tempfile.TemporaryDirectory(prefix="jx-legacy-outside-") as outside:
            body = '''
                out = {}
                def attempt(name, fn):
                    try:
                        fn()
                        out[name] = "allowed"
                    except PermissionError as ex:
                        out[name] = "refused" if "isolation:" in str(ex) else "other: " + str(ex)
                import socket, sqlite3, subprocess
                attempt("write", lambda: open(__TARGET__, "w").write("x"))
                attempt("mkdir", lambda: os.mkdir(__DIR__))
                attempt("sqlite", lambda: sqlite3.connect(__DB__))
                attempt("socket", lambda: socket.create_connection(("127.0.0.1", 9), timeout=1))
                attempt("spawn", lambda: subprocess.run(["claude", "--version"]))
                attempt("inside", lambda: open("inside.txt", "w").write("ok"))
                result(out)
            '''
            for token, p in (("__TARGET__", "must_not_exist.txt"), ("__DIR__", "d"), ("__DB__", "x.db")):
                body = body.replace(token, repr(str(Path(outside) / p)))
            cp, res = self.run_child(body)
            self.assertEqual(cp.returncode, 0, cp.stderr)
            self.assertEqual(res, {"write": "refused", "mkdir": "refused", "sqlite": "refused", "socket": "refused",
                                   "spawn": "refused", "inside": "allowed"})
            self.assertEqual(list(Path(outside).iterdir()), [])


class Config(LegacyCase):
    def test_paths_are_next_to_the_code_not_the_cwd(self):
        res = self.child('''
            cfg, orig = patch_config()
            result({"orig": orig, "dotenv": DOTENV_CALLS, "key": cfg.ANTHROPIC_API_KEY,
                    "project": cfg.DEFAULT_PROJECT, "root": str(cfg.ROOT)})
        ''')
        self.assertEqual(Path(res["root"]), REPO)
        self.assertEqual(Path(res["orig"]["DB_PATH"]), REPO / "data" / "jarvis.db")  # not under the cwd
        self.assertEqual(Path(res["orig"]["TEST_TRACKER_PATH"]), REPO / "data" / "test_tracker.xlsx")
        self.assertEqual([Path(p) for p in res["dotenv"]], [REPO / ".env"])  # once, with the repo's own .env
        self.assertEqual(res["key"], "")  # unset -> empty string (loaded, never used: Q6)
        self.assertEqual(res["project"], "Jarvis")

    def test_api_key_is_read_from_the_environment(self):
        res = self.child('''
            cfg, _ = patch_config()
            result({"key": cfg.ANTHROPIC_API_KEY})
        ''', extra_env={"ANTHROPIC_API_KEY": "fixture-value-not-a-key"})
        self.assertEqual(res["key"], "fixture-value-not-a-key")

    @unittest.skipIf(HAVE_DOTENV, "python-dotenv is installed here, so the missing-dependency case cannot occur")
    def test_import_fails_without_python_dotenv(self):
        res = self.child('''
            try:
                import core.config
                result({"error": None})
            except ModuleNotFoundError as ex:
                result({"error": ex.name})
        ''', real_dotenv=True)
        self.assertEqual(res, {"error": "dotenv"})


class Router(LegacyCase):
    def test_fallback_tokens_and_skill_list(self):
        res = self.child('''
            patch_config()
            from core.router import route, _PUNCT
            from skills import SKILLS
            out = {}
            for text in ("hello there", "", "add to trackers", "   ", "tracker"):
                r = route(text)
                out[repr(text)] = [r.success, r.response, r.data]
            raw = "Add, TRACKER: Buy milk."
            out["tokens"] = [s for t in raw.lower().split() if (s := t.strip(_PUNCT))]
            out["skills"] = [type(s).__name__ + ":" + s.name for s in SKILLS]
            out["db"] = rows()
            result(out)
        ''')
        for text in ("hello there", "", "add to trackers", "   ", "tracker"):
            self.assertEqual(res[repr(text)], [False, DONT_KNOW, None], text)  # "trackers" is not the token "tracker"
        self.assertEqual(res["tokens"], ["add", "tracker", "buy", "milk"])
        self.assertEqual(res["skills"], ["TrackerSkill:tracker"])
        self.assertIsNone(res["db"])  # routing alone writes nothing

    def test_dispatch_to_tracker_is_order_and_case_insensitive(self):
        res = self.child('''
            patch_config()
            from core.router import route
            out = {}
            for text in ("add tracker", "Add, TRACKER :", "please add this to the tracker", "TRACKER add"):
                install(Book([HEADER]))
                r = route(text)
                out[text] = [r.success, r.response]
            result(out)
        ''', double=True)
        for text in ("add tracker", "Add, TRACKER :", "please add this to the tracker"):
            self.assertEqual(res[text], [False, ASK_TITLE], text)  # reached the tracker; nothing after "tracker"
        self.assertEqual(res["TRACKER add"], [True, "Added T-0001 to the tracker: add"])  # bug kept: "add" becomes the title


class TrackerSkillLogic(LegacyCase):
    """Row logic through the openpyxl double. Real .xlsx read/save is not covered (openpyxl absent)."""

    def test_new_row_numbering_columns_and_event(self):
        res = self.child('''
            cfg, _ = patch_config()
            import datetime
            from skills.tracker.skill import TrackerSkill
            from skills.base import SkillInput
            book = Book([HEADER, ["T-0001"], ["T-0009"], ["X-0050"], ["T-abc"], [None], [7], ["T-0003"]])
            install(book)
            raw = "Add tracker:  Buy milk "
            r = TrackerSkill().handle(SkillInput(raw_text=raw, tokens=raw.lower().split()))
            result({"r": [r.success, r.response], "data": r.data, "loaded": CALLS, "saved": book.saved,
                    "appended": book.ws.appended, "today": datetime.date.today().isoformat(),
                    "tracker_path": str(cfg.TEST_TRACKER_PATH), "db": rows()})
        ''', double=True)
        self.assertEqual(res["r"], [True, "Added T-0010 to the tracker: Buy milk"])  # max T-number + 1, 4 digits
        self.assertTrue(self.inside_tmp(res["tracker_path"]))
        self.assertEqual(res["loaded"], [res["tracker_path"]])
        self.assertEqual(res["saved"], [res["tracker_path"]])
        row = ["T-0010", "Jarvis", "Task", None, "Buy milk", "To Do", "Medium", res["today"], None, None]
        self.assertEqual(res["appended"], [row])
        self.assertEqual(list(res["data"].values()), row)
        self.assertEqual(len(res["db"]), 1)
        self.assertEqual(res["db"][0][1:3], ["tracker_add", "T-0010: Buy milk"])

    def test_title_parsing_quirks(self):
        res = self.child('''
            patch_config()
            from skills.tracker.skill import TrackerSkill
            from skills.base import SkillInput
            out = {}
            for raw in ("add tracker tracker stuff", "ADD TRACKER::  Buy milk ", "add tracker!",
                        "add to the tracker: a: b", "tracker add: x"):
                install(Book([HEADER]))
                out[raw] = TrackerSkill().handle(SkillInput(raw_text=raw, tokens=[])).response
            result(out)
        ''', double=True)
        added = "Added T-0001 to the tracker: "
        self.assertEqual(res["add tracker tracker stuff"], added + "tracker stuff")  # after the FIRST "tracker"
        self.assertEqual(res["ADD TRACKER::  Buy milk "], added + "Buy milk")
        self.assertEqual(res["add tracker!"], added + "!")  # bug kept: a punctuation-only title is accepted
        self.assertEqual(res["add to the tracker: a: b"], added + "a: b")
        self.assertEqual(res["tracker add: x"], added + "add: x")  # "add" before the title stays in it

    def test_error_branches_log_nothing(self):
        res = self.child('''
            patch_config()
            from skills.tracker.skill import TrackerSkill
            from skills.base import SkillInput
            inp = SkillInput(raw_text="add tracker: x", tokens=["add", "tracker", "x"])
            out = {}
            install(load_error=FileNotFoundError("no file"))
            r = TrackerSkill().handle(inp)
            out["missing"] = [r.success, r.response]
            install(load_error=PermissionError("locked"))
            out["locked_load"] = TrackerSkill().handle(inp).response
            book = Book([HEADER], save_error=PermissionError("locked"))
            install(book)
            out["locked_save"] = TrackerSkill().handle(inp).response
            out["appended_before_save_failed"] = len(book.ws.appended)
            out["empty"] = TrackerSkill().handle(SkillInput(raw_text="add tracker :  ", tokens=[])).response
            out["db"] = rows()
            result(out)
        ''', double=True)
        self.assertEqual(res["missing"], [False, "Test tracker not found. Run 30_SCRIPTS/make_test_tracker.py first."])
        self.assertEqual(res["locked_load"], "The tracker file is open — close it and try again.")
        self.assertEqual(res["locked_save"], "The tracker file is open — close it and try again.")
        self.assertEqual(res["appended_before_save_failed"], 1)  # the row is appended in memory before the save
        self.assertEqual(res["empty"], ASK_TITLE)
        self.assertIsNone(res["db"])  # no event on any failure branch, so no DB is created

    @unittest.skipUnless(HAVE_OPENPYXL, "openpyxl is not installed and installing is not allowed; "
                                        "the tracker's real .xlsx read/save is not characterized")
    def test_real_xlsx_in_temp(self):
        res = self.child('''
            cfg, _ = patch_config()
            from openpyxl import Workbook, load_workbook
            cfg.TEST_TRACKER_PATH.parent.mkdir(parents=True, exist_ok=True)
            wb = Workbook(); ws = wb.active; ws.title = "Work Items"
            ws.append(["Item ID", "Project", "Type", "Parent Item", "Title / What needs doing", "Status",
                       "Priority", "Date Added", "Due Date", "Notes"])
            ws.append(["T-0002"]); wb.save(cfg.TEST_TRACKER_PATH)
            from core.router import route
            r = route("add tracker: from a test")
            ws2 = load_workbook(cfg.TEST_TRACKER_PATH)["Work Items"]
            result({"r": r.response, "last": [c.value for c in ws2[ws2.max_row]][:2]})
        ''', stub_openpyxl=False)
        self.assertEqual(res, {"r": "Added T-0003 to the tracker: from a test", "last": ["T-0003", "Jarvis"]})


class Memory(LegacyCase):
    def test_log_event_creates_the_db_and_rows(self):
        res = self.child('''
            cfg, _ = patch_config()
            from core import memory
            existed = (Path(TMP) / "data").exists()
            memory.log_event("input", "hello")
            memory.log_event("note", "second ✓")
            import sqlite3
            c = sqlite3.connect(cfg.DB_PATH)
            cols = [r[1] for r in c.execute("PRAGMA table_info(events)")]
            jm = c.execute("PRAGMA journal_mode").fetchone()[0]
            c.close()
            result({"existed": existed, "db": rows(), "cols": cols, "journal": jm,
                    "files": sorted(os.listdir(Path(TMP) / "data")), "db_path": str(memory.DB_PATH)})
        ''')
        self.assertFalse(res["existed"])  # data/ is created on the first write
        self.assertTrue(self.inside_tmp(res["db_path"]))
        self.assertEqual(res["cols"], ["id", "type", "text", "timestamp"])
        self.assertEqual([r[:3] for r in res["db"]], [[1, "input", "hello"], [2, "note", "second ✓"]])
        for r in res["db"]:
            self.assertEqual(dt.datetime.fromisoformat(r[3]).utcoffset(), dt.timedelta(0))  # UTC ISO 8601, +00:00
        self.assertEqual(res["journal"], "delete")  # no WAL today (Phase 1 step 1.3 adds it)
        self.assertEqual(res["files"], ["jarvis.db"])

    def test_connections_are_left_open(self):
        """Bug kept: `with conn:` commits but does not close (Phase 1 step 1.3: "Connections closed")."""
        res = self.child('''
            patch_config()
            from core import memory
            conn = memory._connect()
            with conn:
                conn.execute("INSERT INTO events (type, text, timestamp) VALUES ('t', 'x', 'now')")
            n = conn.execute("SELECT count(*) FROM events").fetchone()[0]  # still usable after the with block
            conn.close()
            result({"after_with": n})
        ''')
        self.assertEqual(res["after_with"], 1)


class ConsoleLoop(LegacyCase):
    BODY = '''
        patch_config()
        import main
        main.main()
        result({"db": rows()})
    '''

    def console(self, stdin, body=None, double=False):
        cp, res = self.run_child(body or self.BODY, stdin=stdin, double=double)
        return cp, res, cp.stdout.split("\nRESULT ")[0]

    def test_piped_session(self):
        cp, res, out = self.console("hello\n\nadd tracker\n  QUIT  \nnever read\n")
        self.assertEqual(cp.returncode, 0, cp.stderr)
        self.assertEqual(out, "Jarvis online.\n> " + DONT_KNOW + "\n> " + DONT_KNOW + "\n> " + ASK_TITLE + "\n> Goodbye.\n")
        # every line before the stop word is logged, the empty one too; the stop word is not
        self.assertEqual([r[1:3] for r in res["db"]], [["input", "hello"], ["input", ""], ["input", "add tracker"]])

    def test_stop_word_and_end_of_input(self):
        cp, res, out = self.console("exit\n")
        self.assertEqual(out, "Jarvis online.\n> Goodbye.\n")
        self.assertIsNone(res["db"])  # nothing logged, no DB created
        cp, res, out = self.console("hi")  # no newline, then end of input
        self.assertEqual(out, "Jarvis online.\n> " + DONT_KNOW + "\n> Goodbye.\n")
        self.assertEqual([r[1:3] for r in res["db"]], [["input", "hi"]])

    def test_skill_exception_ends_the_console(self):
        """Bug kept: route() is not guarded, so a tracker file without a "Work Items" sheet ends the console."""
        body = '''
            patch_config()
            install(Book([["x"]], sheet="Sheet1"))
            import main
            main.main()
            result({"db": rows()})
        '''
        cp, res, out = self.console("add tracker: x\nhello\n", body=body, double=True)
        self.assertNotEqual(cp.returncode, 0)
        self.assertIn("KeyError: 'Worksheet Work Items does not exist.'", cp.stderr)
        self.assertIsNone(res)  # never got past the traceback; "hello" was never read
        self.assertEqual(out, "Jarvis online.\n> ")
        import sqlite3
        c = sqlite3.connect(self.tmp / "data" / "jarvis.db")  # the child's temp DB, read after it exited
        try:
            logged = [list(r) for r in c.execute("SELECT type, text FROM events ORDER BY id")]
        finally:
            c.close()
        self.assertEqual(logged, [["input", "add tracker: x"]])  # logged before route() raised

    @unittest.skipIf(HAVE_OPENPYXL, "openpyxl is installed here, so the missing-dependency case cannot occur")
    def test_console_cannot_start_without_openpyxl(self):
        res = self.child('''
            patch_config()
            try:
                import main
                result({"error": None})
            except ModuleNotFoundError as ex:
                result({"error": ex.name})
        ''', stub_openpyxl=False)
        self.assertEqual(res, {"error": "openpyxl"})  # skills/__init__ imports the tracker, which imports openpyxl


class SkillBase(LegacyCase):
    def test_contract(self):
        res = self.child('''
            patch_config()
            from skills.base import BaseSkill, SkillInput, SkillResult
            out = {}
            for m in ("can_handle", "handle"):
                try:
                    getattr(BaseSkill(), m)(SkillInput(raw_text="", tokens=[]))
                    out[m] = "returned"
                except NotImplementedError:
                    out[m] = "NotImplementedError"
            a, b = SkillInput(raw_text="", tokens=[]), SkillInput(raw_text="", tokens=[])
            a.context["k"] = 1
            result({"m": out, "other_context": b.context, "data": SkillResult(success=True, response="ok").data,
                    "name": BaseSkill.name})
        ''')
        self.assertEqual(res, {"m": {"can_handle": "NotImplementedError", "handle": "NotImplementedError"},
                               "other_context": {}, "data": None, "name": ""})


GENERATOR = REPO / "30_SCRIPTS" / "make_test_tracker.py"
SEED_TITLES = ["Set up project repository and initial skeleton", "Implement core routing loop and I/O interfaces",
               "Build test tracker file and verify skill end-to-end"]
# Runs the generator as __main__ in the child, after TEST_TRACKER_PATH points into the temp dir.
GENERATOR_BODY = '''
    cfg, _ = patch_config()
    import runpy
    runpy.run_path(__GENERATOR__, run_name="__main__")
'''


class Generator(LegacyCase):
    """The test-tracker generator (D25 #1): its rows through a Workbook double now; real .xlsx once openpyxl exists."""

    def test_make_test_tracker_rows_with_a_double(self):
        body = '''
            BOOKS = []
            class Ws:
                def __init__(self):
                    self.title, self.rows = "Sheet", []
                def append(self, row):
                    self.rows.append([None if v is None else str(v) for v in row])
            class Workbook:
                def __init__(self):
                    self.active, self.saved = Ws(), []
                    BOOKS.append(self)
                def save(self, path):
                    self.saved.append(str(path))
            double = types.ModuleType("openpyxl")  # the import-only stand-in refuses "from openpyxl import"
            double.Workbook = Workbook
            sys.modules["openpyxl"] = double
        '''
        tail = '''
            b = BOOKS[0]
            result({"title": b.active.title, "rows": b.active.rows, "saved": b.saved,
                    "dir": os.path.isdir(cfg.TEST_TRACKER_PATH.parent), "path": str(cfg.TEST_TRACKER_PATH)})
        '''
        body = "".join(textwrap.dedent(x) for x in (body, GENERATOR_BODY, tail))
        cp, res = self.run_child(body.replace("__GENERATOR__", repr(str(GENERATOR))))
        self.assertEqual(cp.returncode, 0, cp.stderr)
        self.assertTrue(self.inside_tmp(res["path"]))
        self.assertEqual(res["title"], "Work Items")
        self.assertEqual(res["rows"][0], ["Item ID", "Project", "Type", "Parent Item", "Title / What needs doing",
                                          "Status", "Priority", "Date Added", "Due Date", "Notes"])
        self.assertEqual([r[0] for r in res["rows"][1:]], ["T-0001", "T-0002", "T-0003"])
        self.assertEqual([r[4] for r in res["rows"][1:]], SEED_TITLES)
        self.assertEqual([r[5] for r in res["rows"][1:]], ["Done", "Done", "In Progress"])
        self.assertEqual([r[7] for r in res["rows"][1:]], ["2026-05-01", "2026-05-10", "2026-05-25"])
        self.assertEqual(res["saved"], [res["path"]])
        self.assertTrue(res["dir"])  # it creates data/ itself (in the temp dir here)
        out = cp.stdout.split("\nRESULT ")[0]
        self.assertIn("Created: " + res["path"], out)
        self.assertIn("Seed rows: 3", out)


class Scripts(unittest.TestCase):
    """The four scripts are not run. The reasons are recorded here so they appear in every test report."""

    @unittest.skip("30_SCRIPTS/download_piper_voice.py downloads from huggingface.co (network) and writes data/models/")
    def test_download_piper_voice(self):
        pass

    @unittest.skipUnless(HAVE_OPENPYXL, "30_SCRIPTS/make_test_tracker.py needs openpyxl, which is not installed "
                                        "(runs in the C:\\JarvisDev\\venv dev venv, D25 #1)")
    def test_make_test_tracker(self):
        case = LegacyCase("run_child")
        case.setUp()
        try:
            body = textwrap.dedent(GENERATOR_BODY) + textwrap.dedent('''
                from openpyxl import load_workbook
                ws = load_workbook(cfg.TEST_TRACKER_PATH)["Work Items"]
                result({"rows": [[c.value for c in r][:6] for r in ws.iter_rows()], "path": str(cfg.TEST_TRACKER_PATH)})
            ''')
            cp, res = case.run_child(body.replace("__GENERATOR__", repr(str(GENERATOR))), stub_openpyxl=False)
            self.assertEqual(cp.returncode, 0, cp.stderr)
            self.assertTrue(case.inside_tmp(res["path"]))
            self.assertEqual(res["rows"][0][:2], ["Item ID", "Project"])
            self.assertEqual([r[0] for r in res["rows"][1:]], ["T-0001", "T-0002", "T-0003"])
            self.assertEqual([r[4] for r in res["rows"][1:]], SEED_TITLES)
        finally:
            case.tearDown()

    @unittest.skip("30_SCRIPTS/test_stt.py needs numpy, sounddevice and faster-whisper (not installed), a microphone, "
                   "input(), and downloads a ~145 MB model on first run")
    def test_stt(self):
        pass

    @unittest.skip("30_SCRIPTS/test_tts.py needs numpy, sounddevice and piper-tts (not installed), speakers and a voice model")
    def test_tts(self):
        pass


if __name__ == "__main__":
    unittest.main()
