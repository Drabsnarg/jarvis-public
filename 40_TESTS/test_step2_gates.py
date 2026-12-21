"""Step 2 gates (D24 Step 2 items 2-3, D25 #1/#5/#6): process-start and network sites, read from
git and the working tree (read-only), and the CJ-run scripts parsed (never run) by PowerShell 5.1."""
import os
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SRC = REPO / "20_SRC"
SCRIPTS = REPO / "30_SCRIPTS"
MOVE_SUBJECT = "Step 2: restructure legacy into numbered folders"
# Real calls of, or references to, a process-start function (a word in a list or a comment does not count).
SPAWN = re.compile(r"\bsubprocess\.(run|Popen|call|check_call|check_output)\b|\bos\.(system|startfile|spawn\w*|exec\w*|posix_spawn)\(|"
                   r"\bPopen\(|CreateProcess")
NETWORK = re.compile(r"\burllib\.request\b|\bhttp\.client\b|\bsocket\.(create_connection|socket)\(|\brequests\b")
PSUTIL_PROCESS_START = re.compile(r"\bpsutil\s*\.\s*(?:Popen|run|call|check_call|check_output)\s*\(")


def git(*args):
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0")
    cp = subprocess.run(["git", "-C", str(REPO)] + list(args), capture_output=True, env=env)
    if cp.returncode:
        raise AssertionError(cp.stderr.decode(errors="replace"))
    return cp.stdout.decode("utf-8", errors="replace")


def py_files_at(rev):
    return [p for p in git("ls-tree", "-r", "--name-only", rev, "--", "20_SRC").splitlines() if p.endswith(".py")]


def spawn_files(rev=None):
    out = set()
    if rev:
        for p in py_files_at(rev):
            # Vendored psutil contains platform-specific implementations; those are
            # dependency internals, not JARVIS process-start call sites.
            if p.startswith("20_SRC/psutil/"):
                continue
            if SPAWN.search(git("show", "%s:%s" % (rev, p))):
                out.add(p)
    else:
        for p in SRC.rglob("*.py"):
            if p.relative_to(SRC).parts[0] == "psutil":
                continue
            if SPAWN.search(p.read_text(encoding="utf-8")):
                out.add(p.relative_to(REPO).as_posix())
    return out


def psutil_process_start_sites():
    out = set()
    for p in SRC.rglob("*.py"):
        if p.relative_to(SRC).parts[0] == "psutil":
            continue
        for line_number, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if PSUTIL_PROCESS_START.search(line):
                out.add((p.relative_to(REPO).as_posix(), line_number, line.strip()))
    return out


class SpawnSites(unittest.TestCase):
    def test_no_claude_spawn_site_at_the_move_commit(self):
        sha = git("log", "--format=%H", "-F", "--grep", MOVE_SUBJECT).split()
        if not sha:
            self.skipTest("the move commit is not in this history")
        rev = sha[-1]
        files = spawn_files(rev)
        self.assertEqual(files, {"20_SRC/jarvis_gui/collect.py", "20_SRC/jarvis_gui/terminal.py"})  # git reads, D17 shell
        for p in files:
            text = git("show", "%s:%s" % (rev, p))
            for line in text.splitlines():
                if SPAWN.search(line):
                    self.assertNotIn("claude", line.lower(), (p, line))
        self.assertFalse([p for p in py_files_at(rev) if "jarvis_engine" in p])  # no provider code yet

    def test_after_the_move_the_only_claude_spawn_site_is_the_claude_module(self):
        # + Step 3's one fixed service launcher (STEP3_DESIGN section 2)
        # + Step 4: the CLI doctor's one read-only schtasks /Query (STEP4_DESIGN section 8)
        # + v1.1.20 A1: the searxng service starts the one verified SearXNG process (OUTBOUND_INVENTORY.md)
        # v1.1.23 (D121): the one model-CLI start moved from claude_cli to subscription_lanes.run_cli, shared by the
        # claude -p and codex exec lanes (both adapters call it only through their injected runner)
        self.assertEqual(spawn_files(), {"20_SRC/jarvis_gui/collect.py", "20_SRC/jarvis_gui/terminal.py",
                                         "20_SRC/jarvis_engine/subscription_lanes.py", "20_SRC/jarvis_engine/launcher.py",
                                         "20_SRC/jarvis_engine/cli.py", "20_SRC/jarvis_engine/project_process.py",
                                         "20_SRC/jarvis_services/searxng.py",
                                         # v1.1.37 (D154): a CJ-registered MCP stdio server (OUTBOUND_INVENTORY.md)
                                         "20_SRC/jarvis_engine/mcp_client.py",
                                         # D159: the one local voice worker program CJ's voice interpreter runs (OUTBOUND_INVENTORY.md)
                                         "20_SRC/jarvis_engine/voice.py"})
        self.assertEqual(psutil_process_start_sites(), set())
        mentions = {p.relative_to(REPO).as_posix() for p in SRC.rglob("*.py")
                    if SPAWN.search(p.read_text(encoding="utf-8")) and "claude" in p.read_text(encoding="utf-8").lower()}
        self.assertEqual(mentions - {"20_SRC/jarvis_gui/collect.py"}, {"20_SRC/jarvis_engine/subscription_lanes.py", "20_SRC/jarvis_engine/project_process.py"})
        collect = (SRC / "jarvis_gui" / "collect.py").read_text(encoding="utf-8")
        spawn_lines = [l for l in collect.splitlines() if SPAWN.search(l)]
        self.assertTrue(spawn_lines and all("claude" not in l.lower() for l in spawn_lines))  # the GUI runs git only

    def test_engine_network_is_only_the_http_client(self):
        hits = {p.relative_to(REPO).as_posix() for p in (SRC / "jarvis_engine").rglob("*.py")
                if NETWORK.search(p.read_text(encoding="utf-8"))}
        # + Step 4's alert channels (email, push, watchdog; STEP4_DESIGN section 3), injected transports only
        # + S4B-03's deadline helper outbound.py: it names http.client responses and shuts sockets the
        #   transports opened, but never opens a connection itself (checked below)
        # + D34: the local Ollama adapter, loopback only (10_DOCS/OUTBOUND_INVENTORY.md, test_local_lane.py)
        # + D49: an agent's fetch_public_url transport, https GET to public addresses, wired only in production.py
        # + D95 (v1.1.20): CJ's loopback SearXNG, search only, literal 127.0.0.1 (OUTBOUND_INVENTORY.md)
        self.assertEqual(hits, {"20_SRC/jarvis_engine/openai_compat.py", "20_SRC/jarvis_engine/channels.py",
                                "20_SRC/jarvis_engine/outbound.py", "20_SRC/jarvis_engine/ollama.py",
                                "20_SRC/jarvis_engine/public_fetch.py", "20_SRC/jarvis_engine/gmail_oauth.py",
                                "20_SRC/jarvis_engine/searxng_local.py",
                                # v1.1.37 (D154): MCP over HTTP to a literal loopback address only (OUTBOUND_INVENTORY.md)
                                "20_SRC/jarvis_engine/mcp_client.py"})
        code = "\n".join(l for l in (SRC / "jarvis_engine" / "outbound.py").read_text(encoding="utf-8").splitlines()
                         if not l.lstrip().startswith("#"))
        for word in ("urlopen(", "create_connection(", "socket.socket(", "connect(", "SMTP(", "SMTP_SSL(", "HTTPConnection"):
            self.assertNotIn(word, code)

    def test_engine_imports_nothing_from_the_legacy_code_or_the_gui(self):
        """Every line of every engine file (the old check looked at the first line only). One exception,
        The shared project guard now belongs to the engine; no GUI exception is needed."""
        allowed = set()
        for p in (SRC / "jarvis_engine").rglob("*.py"):
            text = p.read_text(encoding="utf-8")
            with self.subTest(file=p.name):
                found = {(p.name, m.group(0).split("#")[0].strip()) for m in re.finditer(
                    r"^\s*(from|import)\s+(core|skills|jarvis_gui|main)\b.*$", text, re.M)}
                self.assertEqual(found - allowed, set())


POWERSHELL = shutil.which("powershell.exe") or shutil.which("powershell")
PARSE = ("$e = $null; $t = $null; [void][System.Management.Automation.Language.Parser]::ParseFile('%s', [ref]$t, [ref]$e); "
         "if ($e.Count) { $e | ForEach-Object { $_.Message }; exit 1 } else { 'parsed'; exit 0 }")


class CjScripts(unittest.TestCase):
    NAMES = ("setup-dev-venv.ps1", "set-provider-key.ps1", "probe-credential-store.ps1")

    def text(self, name):
        return (SCRIPTS / name).read_text(encoding="utf-8")

    @unittest.skipUnless(POWERSHELL, "Windows PowerShell is not on PATH")
    def test_parse_in_powershell_5_1_without_running(self):
        for name in self.NAMES:
            with self.subTest(name=name):
                path = str(SCRIPTS / name).replace("'", "''")
                cp = subprocess.run([POWERSHELL, "-NoProfile", "-NonInteractive", "-Command", PARSE % path],
                                    capture_output=True, timeout=120)
                self.assertEqual(cp.returncode, 0, cp.stdout.decode(errors="replace") + cp.stderr.decode(errors="replace"))

    def test_common_safety_lines(self):
        for name in self.NAMES:
            t = self.text(name)
            with self.subTest(name=name):
                self.assertIn("$ErrorActionPreference = 'Stop'", t)
                self.assertIn("-cne 'AITOOLS'", t)
                self.assertNotRegex(t, r"\b(Set-Content|Add-Content|Out-File|New-Item|Copy-Item|Move-Item|Remove-Item)\b")
                self.assertTrue(t.isascii(), "PowerShell 5.1 reads BOM-less files as ANSI")
        for name in ("setup-dev-venv.ps1", "probe-credential-store.ps1"):
            self.assertIn("$LASTEXITCODE", self.text(name))

    def test_venv_script(self):
        t = self.text("setup-dev-venv.ps1")
        self.assertIn("C:\\JarvisDev\\venv", t)
        self.assertIn("--no-deps --no-cache-dir", t)
        req = (SCRIPTS / "requirements-dev-venv.txt").read_text(encoding="utf-8")
        pins = [l for l in req.splitlines() if l and not l.startswith("#")]
        self.assertEqual(pins, ["openpyxl==3.1.5", "et-xmlfile==1.1.0", "python-dotenv==1.0.1"])

    @unittest.skipUnless(POWERSHELL, "Windows PowerShell is not on PATH")
    def test_venv_destination_guard_on_disposable_paths(self):
        """Audit S2-4: 40_TESTS/test_setup_dev_venv.ps1 loads only the script's functions (the script
        itself never runs) and checks them on disposable %TEMP% paths with fake AITOOLS answers."""
        before = os.path.lexists(r"C:\JarvisDev")
        cp = subprocess.run([POWERSHELL, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File",
                             str(REPO / "40_TESTS" / "test_setup_dev_venv.ps1")], capture_output=True, timeout=300)
        out = cp.stdout.decode(errors="replace") + cp.stderr.decode(errors="replace")
        self.assertEqual(cp.returncode, 0, out)
        self.assertIn("RESULT: PASS", out)
        self.assertNotIn("FAIL ", out)
        self.assertEqual(os.path.lexists(r"C:\JarvisDev"), before, "the tests must not create the real venv folder")

    def test_key_script(self):
        t = self.text("set-provider-key.ps1")
        self.assertIn("Read-Host -AsSecureString", t)
        self.assertIn("ValidateSet('groq', 'cerebras', 'openrouter')", t)
        self.assertIn("'Jarvis/provider/' + $Provider", t)
        self.assertNotRegex(t, r"ConvertFrom-SecureString|PtrToStringAuto|PtrToStringBSTR|NetworkCredential|\$env:")
        self.assertNotRegex(t, r"Write-Host[^\n]*\$secret")

    def test_probe_script(self):
        t = self.text("probe-credential-store.ps1")
        self.assertIn("-m jarvis_engine.credprobe", t)
        self.assertIn("JarvisTest:", t)
        self.assertIn("-B", t)


if __name__ == "__main__":
    unittest.main()
