"""D33 part 1: the outbound inventory (10_DOCS/OUTBOUND_INVENTORY.md) is complete and current.

This is a CHANGE-DETECTION GATE for reviewers, not a security boundary. It catches the ordinary ways
a future change could add a network, mail, process-start or native-call site without updating the
inventory; it does not stop code that sets out to hide one (strings assembled at run time, exec(),
importlib with a computed name, a module loaded from elsewhere), and it says nothing about what a
same-user program can do.

Every .py file under 20_SRC is read as a syntax tree (nothing is imported or run). Each file's sites
must be exactly what ALLOWED lists, and every file in ALLOWED must be named in the inventory
document. A new site fails this test until the inventory and this list change together; a site that
disappeared fails it too, so the list never claims more than exists. A site is (audit A1-04 widened
the spellings): an import of a watched module, however spelled (import, import as, from ... import,
__import__ or importlib.import_module with a constant name); a watched os function (system,
startfile, popen, spawn*, exec*, posix_spawn*) reached as os.<f>, through an alias of os (or nt,
posix), through getattr with a constant name, or imported from os directly (or "from os import *");
and any name, attribute or string naming ShellExecute*, CreateProcess*, WinExec or shell32.
A1-05 added this PC's own-name lookups (socket.getfqdn, socket.gethostbyaddr) reached as
socket.<f>, through an alias of socket, through getattr, or imported from socket: they run outside
the D31 deadlines (see the inventory document). NegativeMutations runs this gate on a copy of
20_SRC with one extra file per spelling, and with a lookup added to a file that already imports socket.

ApprovedGoesNowhere: an approved approval-queue item reaches no network, mail or launch path. Only
the queue itself, the schema, the dashboard (view and reply text) and the CLI's listing name the "approved" state in
code; the queue imports no outbound module even indirectly; and approving under an audit hook that
refuses every socket and process start, with the launcher, the alert transports and the provider
transport replaced by tripwires, touches none of them.
"""
import ast
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import forbid_network_and_spawn, temp_home  # noqa: E402
from team_support import sample_payload  # noqa: E402
from jarvis_engine import actionlog, approval_queue as aq, channels, db, launcher, openai_compat, registry  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
SRC = REPO / "20_SRC"
INVENTORY = REPO / "10_DOCS" / "OUTBOUND_INVENTORY.md"
WATCHED = ("smtplib", "socket", "ssl", "http.client", "http.server", "socketserver", "urllib.request", "subprocess",
           "webbrowser", "ftplib", "telnetlib", "poplib", "imaplib", "xmlrpc", "asyncio", "multiprocessing", "ctypes",
           "_winapi", "_posixsubprocess", "nt", "posix")
OS_CALLS = ("system", "startfile", "popen", "spawnl", "spawnle", "spawnlp", "spawnlpe", "spawnv", "spawnve", "spawnvp",
            "spawnvpe", "execl", "execle", "execlp", "execlpe", "execv", "execve", "execvp", "execvpe", "posix_spawn",
            "posix_spawnp")
OS_MODULES = ("os", "nt", "posix")  # nt and posix hold the same functions os re-exports
LOOKUPS = ("getfqdn", "gethostbyaddr")  # A1-05: this PC's own-name lookups, outside every deadline
NATIVE = re.compile(r"ShellExecute|CreateProcess|WinExec|shell32", re.I)
ALLOWED = {
    "jarvis_engine/gmail_oauth.py": {"http.server", "socket", "socketserver", "urllib.request", "webbrowser"},  # fixed Google endpoints; bounded local PKCE callback
    "jarvis_engine/channels.py": {"http.client", "smtplib", "socket", "urllib.request"},
    "jarvis_engine/claude_cli.py": {"subprocess"},
    # v1.1.23 (D121): the codex exec lane adapter (TimeoutExpired only) and the one shared CLI process start
    "jarvis_engine/codex_cli.py": {"subprocess"},
    "jarvis_engine/subscription_lanes.py": {"subprocess"},
    "jarvis_engine/cli.py": {"subprocess"},
    "jarvis_engine/dataroot.py": {"ctypes"},
    "jarvis_engine/home_time.py": {"ctypes"},
    "jarvis_engine/jobobject.py": {"ctypes"},
    "jarvis_engine/keystore.py": {"ctypes"},
    "jarvis_engine/launcher.py": {"subprocess"},
    "jarvis_engine/local_context_mcp.py": {"ctypes"},
    "jarvis_engine/ollama.py": {"http.client", "socket", "urllib.request"},  # A109C: streamed replies
    "jarvis_engine/openai_compat.py": {"socket", "urllib.request"},
    "jarvis_engine/outbound.py": {"socket", "ssl"},
    "jarvis_engine/public_fetch.py": {"http.client", "socket"},
    "jarvis_engine/searxng_local.py": {"http.client"},  # D95 (v1.1.20): CJ's loopback SearXNG, search only
    # v1.1.37 (D154): the MCP client: CJ-registered stdio servers (one program start each) and loopback-only HTTP
    "jarvis_engine/mcp_client.py": {"http.client", "subprocess"},
    # D159: the local voice worker: one program start (CJ-set interpreter, stdin/stdout frames, own Job Object), no network
    "jarvis_engine/voice.py": {"subprocess"},
    "jarvis_engine/project_process.py": {"subprocess"},
    "jarvis_engine/project_changes.py": {"ctypes"},  # exclusive checked file handles only, no process/network API
    "jarvis_engine/supervisor.py": {"subprocess"},
    "jarvis_gui/collect.py": {"ctypes", "subprocess"},
    "jarvis_engine/project_guard.py": {"ctypes"},
    "jarvis_gui/private_access.py": {"socket"},  # deadline shutdown of accepted loopback request only
    "jarvis_gui/server.py": {"http.server", "socket", "socketserver"},
    "jarvis_gui/terminal.py": {"subprocess"},
    "jarvis_services/dashboard.py": {"http.client"},
    # v1.1.20 A1: the registered searxng service starts the verified SearXNG process (its own Job Object)
    # and checks it with one loopback GET /healthz and a loopback port probe; it opens nothing else
    "jarvis_services/searxng.py": {"http.client", "socket", "subprocess"},
    "jarvis_services/mount.py": {"ctypes"},
    # Vendored psutil ships platform implementations which are statically present but not
    # selected on Windows; _common's socket helpers inspect addresses and do not connect.
    "psutil/__init__.py": {"socket", "subprocess"},
    "psutil/_common.py": {"ctypes", "socket"},
    "psutil/_psaix.py": {"subprocess"},
    "psutil/_pslinux.py": {"socket"},
    "psutil/_pssunos.py": {"socket", "subprocess"},
}
OUTBOUND_MODULES = {"jarvis_engine/channels.py", "jarvis_engine/outbound.py", "jarvis_engine/launcher.py",
                    "jarvis_engine/claude_cli.py", "jarvis_engine/codex_cli.py", "jarvis_engine/subscription_lanes.py",
                    "jarvis_engine/openai_compat.py", "jarvis_engine/production.py",
                    "jarvis_engine/public_fetch.py", "jarvis_engine/searxng_local.py",
                    "jarvis_engine/project_process.py",
                    "jarvis_gui/terminal.py", "jarvis_gui/server.py", "jarvis_engine/gmail_oauth.py"}


def _watched(name):
    return name in WATCHED or name.split(".")[0] in ("smtplib", "socket", "ssl", "subprocess", "webbrowser", "ctypes",
                                                     "socketserver", "ftplib", "telnetlib", "poplib", "imaplib",
                                                     "xmlrpc", "asyncio", "multiprocessing", "_winapi",
                                                     "_posixsubprocess")


def _native(text):
    """native.<family> for a name, attribute or string naming a process-start native call or shell32."""
    out = set()
    for m in NATIVE.finditer(text):
        word = m.group(0)
        out.add("native." + ("shell32" if word.lower() == "shell32" else
                             next(w for w in ("ShellExecute", "CreateProcess", "WinExec") if w.lower() == word.lower())))
    return out


def sites(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    out = set()
    aliases = {"os": "os"}  # a name bound to os (or nt, posix) in this file -> that module; bare "os" always counts
    sockets = {"socket"}  # names bound to socket in this file (A1-05); bare "socket" always counts
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names:
                if a.name in OS_MODULES:
                    aliases[a.asname or a.name] = a.name
                if a.name == "socket":
                    sockets.add(a.asname or a.name)
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            out |= {a.name for a in n.names if _watched(a.name)}
        elif isinstance(n, ast.ImportFrom) and n.module:
            if _watched(n.module):
                out.add(n.module)
            if n.module in ("urllib", "http"):
                out |= {"%s.%s" % (n.module, a.name) for a in n.names if "%s.%s" % (n.module, a.name) in WATCHED}
            if n.module in OS_MODULES:  # from os import system [as s], or every name at once
                out |= {"%s.%s" % (n.module, a.name) for a in n.names if a.name in OS_CALLS or a.name == "*"}
            if n.module == "socket":  # from socket import getfqdn [as g], or every name at once
                out |= {"socket.%s" % a.name for a in n.names if a.name in LOOKUPS or a.name == "*"}
        elif isinstance(n, ast.Attribute):
            if isinstance(n.value, ast.Name) and n.value.id in aliases and n.attr in OS_CALLS:
                out.add("%s.%s" % (aliases[n.value.id], n.attr))
            if isinstance(n.value, ast.Name) and n.value.id in sockets and n.attr in LOOKUPS:
                out.add("socket." + n.attr)
            out |= _native(n.attr)
        elif isinstance(n, ast.Name):
            out |= _native(n.id)
        elif isinstance(n, ast.Constant) and isinstance(n.value, str):
            out |= _native(n.value)
        elif isinstance(n, ast.Call) and n.args and isinstance(n.args[0], ast.Name) and n.args[0].id in aliases and \
                isinstance(n.func, ast.Name) and n.func.id == "getattr" and len(n.args) > 1 and \
                isinstance(n.args[1], ast.Constant) and n.args[1].value in OS_CALLS:
            out.add("%s.%s" % (aliases[n.args[0].id], n.args[1].value))
        if isinstance(n, ast.Call) and len(n.args) > 1 and isinstance(n.func, ast.Name) and n.func.id == "getattr" and \
                isinstance(n.args[0], ast.Name) and n.args[0].id in sockets and \
                isinstance(n.args[1], ast.Constant) and n.args[1].value in LOOKUPS:
            out.add("socket." + n.args[1].value)
        if isinstance(n, ast.Call) and n.args and isinstance(n.args[0], ast.Constant) and \
                isinstance(n.args[0].value, str) and _watched(n.args[0].value) and \
                ((isinstance(n.func, ast.Name) and n.func.id == "__import__") or
                 (isinstance(n.func, ast.Attribute) and n.func.attr == "import_module")):
            out.add(n.args[0].value)
    return out


def code_strings(path):
    """String constants in code (docstrings and comments left out)."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    docs = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)) and n.body and \
                isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant):
            docs.add(id(n.body[0].value))
    return [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)
            and id(n) not in docs]


class Inventory(unittest.TestCase):
    def test_every_site_is_listed_and_every_listed_site_exists(self):
        found = {}
        for p in sorted(SRC.rglob("*.py")):
            s = sites(p)
            if s:
                found[p.relative_to(SRC).as_posix()] = s
        self.assertEqual(found, ALLOWED)

    def test_the_document_names_every_listed_file(self):
        doc = INVENTORY.read_text(encoding="utf-8")
        for f in ALLOWED:
            with self.subTest(file=f):
                self.assertIn("`%s`" % f, doc)

    def test_no_shell_execute_or_create_process(self):
        for p in sorted(SRC.rglob("*.py")):
            text = p.read_text(encoding="utf-8")
            with self.subTest(file=p.name):
                self.assertNotRegex(text, r"ShellExecute|CreateProcess|WinExec")

    def test_the_scan_is_not_vacuous(self):
        samples = {"import socket": {"socket"}, "from urllib import request": {"urllib.request"},
                   "import urllib.request as r": {"urllib.request"}, "from smtplib import SMTP": {"smtplib"},
                   "os.system('x')": {"os.system"}, "os.startfile('x')": {"os.startfile"},
                   "from http import client": {"http.client"}, "import ctypes.wintypes": {"ctypes.wintypes"},
                   "from urllib.parse import urlsplit": set()}
        samples.update(SPELLINGS)
        import tempfile
        from engine_support import remove_fixture
        folder = tempfile.mkdtemp(prefix="jx-inventory-")
        self.addCleanup(remove_fixture, folder)
        tmp = Path(folder) / "probe.py"
        for code, want in samples.items():
            tmp.write_text(code + "\n", encoding="utf-8")
            with self.subTest(code=code):
                self.assertEqual(sites(tmp), want)

    def test_ordinary_os_use_is_not_a_site(self):
        import tempfile
        from engine_support import remove_fixture
        folder = tempfile.mkdtemp(prefix="jx-inventory-")
        self.addCleanup(remove_fixture, folder)
        tmp = Path(folder) / "probe.py"
        for code in ("import os\nos.path.join('a', 'b')", "from os import path, environ", "import os.path as osp",
                     "import os as o\no.getcwd()", "getattr(os, 'O_BINARY', 0)"):
            tmp.write_text(code + "\n", encoding="utf-8")
            with self.subTest(code=code):
                self.assertEqual(sites(tmp), set())


# Audit A1-04: each spelling of a watched process start or native call, and what sites() reports for it.
# None of these fixture lines is ever executed: the files are only parsed.
SPELLINGS = {
    "from os import system\nsystem('x')": {"os.system"},
    "from os import startfile as s\ns('x')": {"os.startfile"},
    "from os import popen": {"os.popen"},
    "from os import spawnv, execv": {"os.spawnv", "os.execv"},
    "from os import *": {"os.*"},
    "import os as x\nx.system('x')": {"os.system"},
    "import os as x\nx.spawnl(0, 'x')": {"os.spawnl"},
    "import os as x\nx.execvp('x', [])": {"os.execvp"},
    "getattr(os, 'startfile')('x')": {"os.startfile"},
    "import nt\nnt.system('x')": {"nt", "nt.system"},
    "from subprocess import Popen\nPopen(['x'])": {"subprocess"},
    "from subprocess import run as r": {"subprocess"},
    "from webbrowser import open\nopen('x')": {"webbrowser"},
    "import webbrowser as w": {"webbrowser"},
    "__import__('subprocess')": {"subprocess"},
    "import _winapi": {"_winapi"},
    "import ctypes\nctypes.windll.shell32.ShellExecuteW(None, 'open', 'x', None, None, 1)":
        {"ctypes", "native.shell32", "native.ShellExecute"},
    "from ctypes import windll\nwindll.kernel32.CreateProcessW(None, 'x')": {"ctypes", "native.CreateProcess"},
    "import ctypes\ngetattr(ctypes.WinDLL('shell32'), 'ShellExecuteExW')":
        {"ctypes", "native.shell32", "native.ShellExecute"},
    "import ctypes\nctypes.windll.kernel32.WinExec(b'x', 1)": {"ctypes", "native.WinExec"},
    # A1-05: this PC's own-name lookups
    "import socket\nsocket.getfqdn()": {"socket", "socket.getfqdn"},
    "import socket as s\ns.gethostbyaddr('x')": {"socket", "socket.gethostbyaddr"},
    "from socket import getfqdn as g": {"socket", "socket.getfqdn"},
    "import socket\ngetattr(socket, 'gethostbyaddr')('x')": {"socket", "socket.gethostbyaddr"},
}


class MailSendPaths(unittest.TestCase):
    """Every place that hands a message to Gmail to SEND (transport.send_draft), and who may call each one. A new send
    path fails here until it is listed with its gate (and in OUTBOUND_INVENTORY.md)."""
    PATHS = {
        "confirm_send": ("chat.py", "send_cards.py"),  # CJ's click on an exact preview (ALWAYS_GATED send)
        "send_to_self": ("self_send.py",),        # v1.1.36 (D153): CJ's own address only
        "send_to_trusted": ("trusted_send.py",),  # v1.1.42 (D169): one trusted-list address, held with Undo first
    }

    def _files(self):
        return sorted((SRC / "jarvis_engine").glob("*.py")) + sorted((SRC / "jarvis_gui").glob("*.py"))

    def test_send_draft_only_inside_the_listed_workflow_methods(self):
        found = set()
        for path in self._files():
            text = path.read_text(encoding="utf-8")
            for m in re.finditer(r"\.send_draft\(", text):
                found.add((path.name, re.findall(r"\n\s*def (\w+)\(", text[:m.start()])[-1]))
        self.assertEqual(found, {("gmail_workflows.py", f) for f in self.PATHS})

    def test_each_send_method_is_called_only_from_its_gate(self):
        for method, allowed in self.PATHS.items():
            callers = {p.name for p in self._files() if p.name != "gmail_workflows.py" and
                       re.search(r"\.%s\(" % method, p.read_text(encoding="utf-8"))}
            with self.subTest(method=method):
                self.assertTrue(callers, method)
                self.assertLessEqual(callers, set(allowed))

    def test_the_document_names_the_trusted_list_path(self):
        self.assertIn("trusted_send.py", INVENTORY.read_text(encoding="utf-8"))


class NegativeMutations(unittest.TestCase):
    """Audit A1-04: the gate itself (the two Inventory tests below, unchanged) run against a copy of
    20_SRC with ONE extra parsed-only file per spelling. Each spelling must make the gate fail; the
    unchanged copy must pass, so the failures are caused by the mutation."""

    GATE = ("test_every_site_is_listed_and_every_listed_site_exists", "test_no_shell_execute_or_create_process")

    @classmethod
    def setUpClass(cls):
        import shutil
        import tempfile
        cls.folder = tempfile.mkdtemp(prefix="jx-inventory-mut-")
        cls.src = Path(cls.folder) / "src"
        shutil.copytree(SRC, cls.src, ignore=shutil.ignore_patterns("__pycache__"))

    @classmethod
    def tearDownClass(cls):
        from engine_support import remove_fixture
        remove_fixture(cls.folder)

    def gate_passes(self):
        import io
        out = io.StringIO()
        with mock.patch(__name__ + ".SRC", self.src):
            r = unittest.TextTestRunner(stream=out).run(unittest.TestSuite(Inventory(n) for n in self.GATE))
        return r.wasSuccessful()

    def test_the_unchanged_copy_passes(self):
        self.assertTrue(self.gate_passes())

    def test_every_spelling_fails_the_gate(self):
        extra = self.src / "jarvis_engine" / "unlisted_fixture.py"
        for code in SPELLINGS:
            with self.subTest(code=code):
                extra.write_text(code + "\n", encoding="utf-8")
                try:
                    self.assertFalse(self.gate_passes(), "the gate let this spelling through")
                finally:
                    extra.unlink()
        self.assertTrue(self.gate_passes(), "the copy is clean again")

    def test_an_own_name_lookup_in_a_file_that_imports_socket_fails_the_gate(self):
        """A1-05: channels.py already imports socket, so only the lookup itself can change its sites."""
        target = self.src / "jarvis_engine" / "channels.py"
        clean = target.read_bytes()
        for line in (b"socket.getfqdn()", b"socket.gethostbyaddr('x')", b"from socket import getfqdn"):
            with self.subTest(line=line):
                target.write_bytes(clean + b"\n" + line + b"\n")
                try:
                    self.assertFalse(self.gate_passes(), "the gate let this lookup through")
                finally:
                    target.write_bytes(clean)
        self.assertTrue(self.gate_passes(), "the copy is clean again")


class ApprovedGoesNowhere(unittest.TestCase):
    def test_only_the_queue_schema_dashboard_and_cli_name_the_approved_state(self):
        named = sorted(p.relative_to(SRC).as_posix() for p in SRC.rglob("*.py")
                       if any(s == "approved" or "'approved'" in s for s in code_strings(p)))
        self.assertEqual(named, ["jarvis_engine/action_approvals.py", "jarvis_engine/approval_queue.py", "jarvis_engine/backup_state.py", "jarvis_engine/cli.py", "jarvis_engine/db.py",
                                 "jarvis_engine/project_dispatch.py", "jarvis_engine/reply_drafts.py", "jarvis_engine/report.py", "jarvis_gui/runtime.py", "jarvis_gui/server.py"])
        # Project drafts have a separate exact-payload/one-use processor, tested by test_project_dispatch.
        # Outreach/research approvals below still reach no launcher or outbound dependency.
        # cli, report, runtime, server: counts and display text only

    def test_the_queue_imports_no_outbound_module_even_indirectly(self):
        closure = set(registry.closure(str(SRC), "jarvis_engine.approval_queue"))
        self.assertFalse(closure & OUTBOUND_MODULES, closure & OUTBOUND_MODULES)

    def test_approving_touches_no_launcher_transport_socket_or_process(self):
        calls = []

        def trip(name):
            def f(*a, **k):
                calls.append(name)
                raise AssertionError("approving reached " + name)
            return f
        with temp_home() as (base, home, vols):
            conn = db.Store(home, base, vols).open()
            try:
                log = actionlog.ActionLog(conn, ["sample-maker"])
                p = sample_payload(home, base, vols, 1)
                item, _ = aq.submit(conn, log, "sample-maker", 1, p["business"]["website"], p, True)
                code = aq.review_code(aq.get(conn, item)["payload_sha256"])
                with mock.patch.object(launcher, "launch", trip("launch")), \
                        mock.patch.object(launcher, "run_tool", trip("run_tool")), \
                        mock.patch.object(channels, "smtp_transport", trip("smtp")), \
                        mock.patch.object(channels, "http_transport", trip("http")), \
                        mock.patch.object(openai_compat, "urllib_transport", trip("provider")), \
                        forbid_network_and_spawn() as violations:
                    state = aq.decide(conn, log, item, "approve", code, "cj_cli",
                                      files_check=lambda pl: aq.files_ok(home, base, vols, pl))
                self.assertEqual((state, calls, violations), ("approved", [], []))
            finally:
                conn.close()


if __name__ == "__main__":
    unittest.main()
