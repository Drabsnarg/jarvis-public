"""Open in terminal: the GUI's one launcher (D17 exception, constraint-10 "empty terminal on your click").

It opens a NEW terminal window whose current directory is a project folder, and nothing else.
Jarvis types nothing into it and runs nothing in it. The folder comes only from the server's own
project list (looked up by ID); the drive label and the direct-child rule are re-checked right
before every launch. Programs are started with an argument list, never through a shell.
"""
import os
import shutil
import stat
import subprocess
import threading
import time
from pathlib import Path

from . import collect

RATE_LIMIT_S = 2.0
# Set by run-gui-alpha.ps1 for the GUI process only; not passed on to CJ's terminal.
_ENV_DROP = ("PYTHONPATH", "PYTHONDONTWRITEBYTECODE", "GIT_OPTIONAL_LOCKS", "GIT_TERMINAL_PROMPT")


class LaunchRefused(Exception):
    """Refused before anything was started. `code` is the HTTP status the server answers with."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def _powershell_exe():
    found = shutil.which("powershell.exe")
    if found:
        return found
    sysroot = os.environ.get("SystemRoot", r"C:\Windows")
    return os.path.join(sysroot, "System32", "WindowsPowerShell", "v1.0", "powershell.exe")


def terminal_env():
    env = os.environ.copy()
    for k in _ENV_DROP:
        env.pop(k, None)
    return env


def build_command(project_path, which=shutil.which):
    """(launcher name, args list, Popen keyword arguments) for an empty terminal at project_path."""
    # Always use Windows PowerShell as requested. The untrusted-looking folder string is never
    # passed as a command argument; it is only the already-validated process working directory.
    return ("powershell.exe", [_powershell_exe(), "-NoExit", "-NoLogo"],
            {"cwd": str(project_path), "env": terminal_env(),
             "creationflags": getattr(subprocess, "CREATE_NEW_CONSOLE", 0x10)})


def checked_project_dir(root, pid, label_reader=collect.volume_label):
    """The project folder, after the label and direct-child checks. Raises LaunchRefused."""
    label = collect.label_check(root, label_reader)
    if not label["ok"]:
        raise LaunchRefused(409, "Drive %s isn't the AITOOLS drive, so nothing was opened." % label["drive"])
    if not isinstance(pid, str) or pid not in collect.discover_projects(root):
        raise LaunchRefused(404, "There's no project by that name.")
    root_real = os.path.normcase(os.path.realpath(root))
    p = Path(root) / pid
    try:
        st = os.lstat(p)
    except OSError:
        raise LaunchRefused(404, "That project folder is gone.")
    if not stat.S_ISDIR(st.st_mode) or (getattr(st, "st_file_attributes", 0) & collect._REPARSE):
        raise LaunchRefused(409, "That project folder is a link, not a real folder, so nothing was opened.")
    real = os.path.realpath(p)
    if os.path.normcase(os.path.dirname(real)) != root_real:
        raise LaunchRefused(409, "That project folder isn't directly inside %s, so nothing was opened." % root)
    return real


class Launcher:
    """Rate-limited launcher. popen/which/clock/label_reader are injectable for tests."""

    def __init__(self, label_reader=collect.volume_label, popen=subprocess.Popen, which=shutil.which,
                 clock=time.monotonic, log=print):
        self.label_reader = label_reader
        self.popen = popen
        self.which = which
        self.clock = clock
        self.log = log
        self._last = {}
        self._lock = threading.Lock()

    def open(self, root, pid):
        """Open an empty terminal at root/pid. Returns the launcher name. Raises LaunchRefused."""
        path = checked_project_dir(root, pid, self.label_reader)
        with self._lock:
            now = self.clock()
            last = self._last.get(pid)
            if last is not None and now - last < RATE_LIMIT_S:
                raise LaunchRefused(429, "A terminal for %s was just opened. Wait a moment and try again." % pid)
            self._last[pid] = now
        name, args, kwargs = build_command(path, self.which)
        try:
            self.popen(args, **kwargs)
        except OSError as ex:
            self.log("Open in terminal FAILED for %s via %s: %s" % (pid, name, ex), flush=True)
            raise LaunchRefused(500, "Windows couldn't start %s (%s)." % (name, ex.strerror or ex))
        self.log("Open in terminal: %s via %s at %s" % (pid, name, path), flush=True)
        return name
