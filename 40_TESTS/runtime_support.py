"""Shared helpers for the Step 3 runtime tests (not a test module itself).

- FixtureCode: a disposable code root in a jx-* temp folder holding a tiny stdlib package
  `fx_services` (sleeper, crasher, spawner, stubborn, writer) and a registry file for it, with
  real pins. Fixture services never touch anything outside their temp folders.
- only_launcher_spawns(): while active, an audit hook refuses any process start on this thread
  that is not this interpreter running `-m fx_services.*` or `-m jarvis_services.*` (the fixed
  launcher's shape), and every socket/urllib event.
- alive(pid) and wait_dead(): check fixture processes are gone (OpenProcess + GetExitCodeProcess).
- FakeClock: a settable monotonic clock for backoff and scheduling.
"""
import contextlib
import ctypes
import json
import os
import sys
import tempfile
import textwrap
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import remove_fixture  # noqa: E402,F401
from jarvis_engine import registry  # noqa: E402

FX_PREFIX = "fx_services."

_STOP_ON_EOF = '''
import os, sys, threading, time
def _args():
    out, a = {}, sys.argv[1:]
    for i, x in enumerate(a):
        if x.startswith("--") and i + 1 < len(a):
            out[x[2:]] = a[i + 1]
    return out
ARGS = _args()
DONE = threading.Event()
def _watch():
    try:
        sys.stdin.buffer.read()
    except Exception:
        pass
    DONE.set()
threading.Thread(target=_watch, daemon=True).start()
def mark(name, text):
    d = ARGS.get("out")
    if d:
        with open(os.path.join(d, name), "w") as f:
            f.write(text)
'''

FIXTURES = {
    "sleeper": _STOP_ON_EOF + '''
mark("sleeper.%d.pid" % os.getpid(), str(os.getpid()))
DONE.wait()
sys.exit(0)
''',
    "crasher": _STOP_ON_EOF + '''
time.sleep(float(ARGS.get("after", "0.2")))
os._exit(int(ARGS.get("code", "3")))  # not sys.exit: the stdin reader thread is still blocked
''',
    "spawner": _STOP_ON_EOF + '''
import subprocess
child = subprocess.Popen([sys.executable, "-B", "-c", "import time; time.sleep(600)"],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
mark("grandchild.pid", str(child.pid))
DONE.wait()
time.sleep(600)  # ignores the graceful stop on purpose: only the forced (job) stop ends it
''',
    "orphaner": _STOP_ON_EOF + '''
import subprocess
child = subprocess.Popen([sys.executable, "-B", "-c", "import time; time.sleep(600)"],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
mark("grandchild.pid", str(child.pid))
if ARGS.get("exit-after"):
    time.sleep(float(ARGS["exit-after"]))
else:
    DONE.wait()
os._exit(0)  # leaves its child behind on purpose
''',
    # Runs the REAL jarvis_services module named by --run under an audit hook that records every
    # write-like event and process start to --audit (through a raw fd, so the hook never re-enters).
    "audited": '''
import json, os, sys
argv, own = [], {}
a = sys.argv[1:]
i = 0
while i < len(a):
    if a[i] in ("--src", "--run", "--audit", "--out") and i + 1 < len(a):
        own[a[i][2:]] = a[i + 1]
        i += 2
    else:
        argv.append(a[i])
        i += 1
sys.path.insert(0, own["src"])
fd = os.open(own["audit"], os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_BINARY", 0))
WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC
EVENTS = {"os.mkdir", "os.rename", "os.replace", "os.remove", "os.rmdir", "os.chmod", "os.utime", "os.truncate",
          "os.link", "os.symlink", "shutil.rmtree", "shutil.copyfile", "shutil.move", "sqlite3.connect",
          "subprocess.Popen", "os.system", "os.startfile"}
busy = [False]
def hook(event, args):
    if busy[0]:
        return
    rec = None
    if event == "open" and isinstance(args[0], (str, bytes, os.PathLike)):
        mode, flags = args[1], args[2] or 0
        if (isinstance(mode, str) and any(c in mode for c in "wax+")) or (flags & WRITE_FLAGS):
            rec = {"event": "open", "path": os.fspath(args[0]) if not isinstance(args[0], bytes) else args[0].decode()}
    elif event in EVENTS:
        rec = {"event": event, "args": [os.fspath(x) if isinstance(x, os.PathLike) else x
                                        for x in args if isinstance(x, (str, os.PathLike, list, tuple))]}
    if rec:
        busy[0] = True
        try:
            os.write(fd, (json.dumps(rec, default=str) + "\\n").encode("utf-8"))
        finally:
            busy[0] = False
sys.addaudithook(hook)
import importlib
mod = importlib.import_module(own["run"])
code = mod.main(argv)
os._exit(code or 0)
''',
    "stubborn": _STOP_ON_EOF + '''
mark("stubborn.pid", str(os.getpid()))
time.sleep(600)
''',
    "argecho": _STOP_ON_EOF + '''
import json
flags = {k: getattr(sys.flags, k) for k in ("isolated", "dont_write_bytecode", "no_user_site", "ignore_environment")}
mark("argv.json", json.dumps({"argv": sys.argv[1:], "env": sorted(os.environ), "cwd": os.getcwd(), "path": sys.path,
                              "flags": flags}))
DONE.wait()
''',
}


class FixtureCode:
    """A disposable code root with fx_services and a registry. Use as a context manager."""

    def __init__(self):
        self.root = tempfile.mkdtemp(prefix="jx-code-")
        self.out = os.path.join(self.root, "out")
        os.mkdir(self.out)
        pkg = Path(self.root, "fx_services")
        pkg.mkdir()
        (pkg / "__init__.py").write_text("", encoding="utf-8")
        for name, body in FIXTURES.items():
            (pkg / (name + ".py")).write_text(textwrap.dedent(body), encoding="utf-8")

    def service(self, module, parent="jarvis", args=(), **kw):
        """A registry entry approving the whole fx_services tree as it is NOW (the pin is taken here)."""
        d = {"module": FX_PREFIX + module, "args": list(args) + ["--out", self.out], "packages": ["fx_services"],
             "sha256": registry.tree_pin(self.root, ["fx_services"]), "parent": parent, "restart": "always",
             "max_restarts": 3, "window_s": 600, "autostart": True}
        d.update(kw)
        return d

    def write_registry(self, services=None, jobs=None, name="registry.json"):
        path = os.path.join(self.root, name)
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"format": registry.FORMAT, "services": services or {}, "jobs": jobs or {}}, f, indent=1)
        return path

    def load(self, services=None, jobs=None, agents=("jarvis",), job_functions=()):
        path = self.write_registry(services, jobs)
        return registry.load(path, code_root=self.root, module_prefix=FX_PREFIX, agents=agents,
                             job_functions=job_functions)

    def pid_file(self, name, timeout=20):
        """The pid a fixture wrote to out/<name> (waits for it)."""
        p = os.path.join(self.out, name)
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            try:
                text = Path(p).read_text().strip()
                if text:
                    return int(text)
            except (OSError, ValueError):
                pass
            time.sleep(0.05)
        raise AssertionError("fixture did not write %s" % name)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        remove_fixture(self.root)


class FakeClock:
    def __init__(self, t=1000.0):
        self.t = t

    def __call__(self):
        return self.t

    def advance(self, s):
        self.t += s


# ---------------------------------------------------------------- processes

_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
_STILL_ACTIVE = 259


def alive(pid):
    """True while a process with this pid is running (Windows)."""
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.OpenProcess.restype = ctypes.c_void_p
    k.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
    h = k.OpenProcess(_PROCESS_QUERY_LIMITED_INFORMATION, 0, pid)
    if not h:
        return False
    try:
        code = ctypes.c_uint32(0)
        k.GetExitCodeProcess.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32)]
        if not k.GetExitCodeProcess(h, ctypes.byref(code)):
            return False
        return code.value == _STILL_ACTIVE
    finally:
        k.CloseHandle.argtypes = [ctypes.c_void_p]
        k.CloseHandle(h)


def wait_dead(pid, timeout=15):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if not alive(pid):
            return True
        time.sleep(0.05)
    return False


def wait_for(cond, timeout=15, step=0.05):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        v = cond()
        if v:
            return v
        time.sleep(step)
    return cond()


# ---------------------------------------------------------------- spawn guard

_state = threading.local()
_violations = []
_installed = False
_ALLOWED_MODULES = (FX_PREFIX, "jarvis_services.")


def split_cmdline(cmd):
    """The argv Windows itself makes of a command line (CommandLineToArgvW)."""
    from ctypes import wintypes
    s32 = ctypes.WinDLL("shell32")
    s32.CommandLineToArgvW.restype = ctypes.POINTER(wintypes.LPWSTR)
    s32.CommandLineToArgvW.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(ctypes.c_int)]
    n = ctypes.c_int(0)
    arr = s32.CommandLineToArgvW(cmd, ctypes.byref(n))
    try:
        return [arr[i] for i in range(n.value)]
    finally:
        k = ctypes.WinDLL("kernel32")
        k.LocalFree.argtypes = [ctypes.c_void_p]
        k.LocalFree(ctypes.cast(arr, ctypes.c_void_p))


def _launcher_shaped(args):
    """On Windows the audit event carries the command line already joined by list2cmdline. The
    fixed launcher's shape: [python, -I, -B, -c, BOOT, code root, names, module, ...]."""
    import subprocess
    from jarvis_engine import launcher
    try:
        cmd = args[1]
    except (IndexError, TypeError):
        return False
    argv = split_cmdline(cmd) if isinstance(cmd, str) else list(cmd)
    if (len(argv) >= 7 and argv[:6] == [launcher.powershell_exe(), "-NoProfile", "-NonInteractive", "-ExecutionPolicy",
                                        "Bypass", "-File"]
            and os.path.normcase(argv[6]).endswith(os.path.normcase(os.path.join("jarvis_engine", "backup_crypto.ps1")))):
        return True  # the launcher's second fixed form (D30): the pinned backup cipher tool
    return (len(argv) >= 8 and argv[:5] == [sys.executable, "-I", "-B", "-c", launcher.BOOT]
            and argv[7].startswith(_ALLOWED_MODULES))


def _hook(event, args):
    if not getattr(_state, "active", 0):
        return
    blocked = event in ("socket.connect", "socket.getaddrinfo", "socket.gethostbyname", "urllib.Request",
                        "os.system", "os.startfile", "os.posix_spawn", "webbrowser.open")
    if event == "subprocess.Popen" and not _launcher_shaped(args):
        blocked = True
    if blocked:
        _violations.append(event)
        raise PermissionError("runtime test isolation: %s blocked" % event)


@contextlib.contextmanager
def only_launcher_spawns():
    """Refuse every process start on this thread except the fixed launcher's shape, and all network."""
    global _installed
    if not _installed:
        sys.addaudithook(_hook)
        _installed = True
    _state.active = getattr(_state, "active", 0) + 1
    start = len(_violations)
    try:
        yield _violations
    finally:
        _state.active -= 1
    if len(_violations) > start:
        raise AssertionError("blocked during the test: %s" % _violations[start:])
