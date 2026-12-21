"""The one fixed launcher for registered services (STEP3_DESIGN section 2; D21, D25 #7).

It starts exactly one kind of program: this interpreter running a registered service module, with
an argument list built only from the loaded registry entry and the core's own data root. Never a
shell, never a PATH lookup, never text from a request. The child gets a minimal environment (no
keys, no PYTHONPATH), a stdin pipe (closing it is the graceful stop: services exit on EOF), and no
window. Besides the D17 terminal button this is the only place Jarvis starts a program. Its one
other fixed form (D30) is run_tool(): a registered, pinned PowerShell tool (the backup cipher).

Audit S3-1: the child runs `python -I -B -c BOOT <code root> <approved names> <module> ...`. -I
ignores the environment and the user's site folder and adds no script or current folder to the
path. BOOT then keeps only the interpreter's own standard library on sys.path (no site-packages,
no code root) and installs one finder for the approved top-level names: those, and only those,
load from the code root. Python source is compiled at import time (a cached, planted or source-less
.pyc is never read); native extensions load only from approved, registry-pinned trees. Any other
name resolves to the standard library or fails, so an unapproved module cannot be imported.
"""
import os
import subprocess
import sys
import time
from dataclasses import dataclass, field

from . import jobobject

CREATE_NO_WINDOW = 0x08000000
CREATE_SUSPENDED = 0x00000004
# What a child Python and the watcher's read-only git queries need; nothing else is passed on.
ENV_KEEP = ("SYSTEMROOT", "WINDIR", "TEMP", "TMP", "PATH", "PATHEXT", "COMSPEC", "USERPROFILE", "HOMEDRIVE",
            "HOMEPATH", "APPDATA", "LOCALAPPDATA", "PROGRAMDATA", "COMPUTERNAME", "USERNAME", "NUMBER_OF_PROCESSORS")


class LaunchError(Exception):
    """The service was not started (or was stopped again at once). `reason` is a fixed word."""

    def __init__(self, reason, detail=""):
        super().__init__("%s%s" % (reason, ": " + detail if detail else ""))
        self.reason = reason


@dataclass
class Launched:
    name: str
    proc: object
    fingerprint: str
    started: float = field(default_factory=time.monotonic)
    job: object = None

    @property
    def pid(self):
        return self.proc.pid


def child_env(environ=None):
    environ = os.environ if environ is None else environ
    return {k: v for k, v in environ.items() if k.upper() in ENV_KEEP}


BOOT = r"""
import os, sys
root, names, mod = sys.argv[1], frozenset(sys.argv[2].split(",")), sys.argv[3]
base = os.path.normcase(os.path.abspath(sys.base_prefix))
def _std(p):
    n = os.path.normcase(os.path.abspath(p))
    return n.startswith(base + os.sep) and "site-packages" not in n.split(os.sep)
sys.path[:] = [p for p in sys.path if _std(p)]
from importlib import machinery
class _Source(machinery.SourceFileLoader):
    def get_code(self, fullname):
        path = self.get_filename(fullname)
        return compile(self.get_data(path), path, "exec", dont_inherit=True)
class _Approved:
    @classmethod
    def find_spec(cls, fullname, path=None, target=None):
        if fullname.partition(".")[0] not in names:
            return None
        for d in ([root] if "." not in fullname else list(path or ())):
            # Native modules are allowed only inside a registry-approved tree;
            # registry.tree_pin hashes .pyd bytes as well as Python source.
            spec = machinery.FileFinder(d, (_Source, [".py"]),
                                        (machinery.ExtensionFileLoader, machinery.EXTENSION_SUFFIXES)).find_spec(fullname)
            if spec is not None and spec.loader is not None:
                return spec
        raise ModuleNotFoundError("not in the approved code: " + fullname, name=fullname)
    @classmethod
    def invalidate_caches(cls):
        pass
sys.meta_path.insert(0, _Approved)
sys.argv[:] = [mod] + sys.argv[4:]
import runpy
runpy.run_module(mod, run_name="__main__", alter_sys=True)
"""


def build_argv(entry, home, allowed_base, fs_write=(), code_root=None, names=None):
    """[python, -I -B, -c BOOT, code root, approved names, module, registry args..., --name N,
    --home H, --allowed-base B, --fs-write F]."""
    if entry.kind != "service" or not entry.module:
        raise LaunchError("not_a_service")
    names = tuple(names if names is not None else entry.packages)
    if code_root is None or not names:
        raise LaunchError("no_code_root")
    argv = [sys.executable, "-I", "-B", "-c", BOOT, str(code_root), ",".join(names), entry.module] + list(entry.args)
    argv += ["--name", entry.name, "--home", str(home), "--allowed-base", str(allowed_base),
             "--fs-write", ",".join(fs_write) or "-"]
    return argv


TOOL_ARG_MAX = 10


def powershell_exe(environ=None):
    """Windows PowerShell 5.1 by its absolute path (never a PATH lookup)."""
    root = (environ if environ is not None else os.environ).get("SystemRoot", r"C:\Windows")
    return os.path.join(root, "System32", "WindowsPowerShell", "v1.0", "powershell.exe")


def run_tool(reg, name, args, stdin_text, timeout_s=300, popen=subprocess.Popen, environ=None):
    """D30: run one registered, pinned tool (registry "tools") and return (exit code, last output
    line). The second fixed form of this launcher: Windows PowerShell 5.1 by absolute path,
    -NoProfile -NonInteractive -ExecutionPolicy Bypass -File <the pinned script>, then `args` (plain
    tokens only), inside its own Job Object, no window, the minimal environment, `stdin_text` as its
    only input (a secret goes there, never on the command line), and a time limit after which the
    whole job is ended. The pin is recomputed right before the start. Raises LaunchError."""
    from . import registry
    why = registry.verify_tool(reg, name)
    if why:
        raise LaunchError("tool_" + why)
    if len(args) > TOOL_ARG_MAX or not all(isinstance(a, str) and registry._ARG.match(a) for a in args):
        raise LaunchError("bad_tool_args")
    tool = reg.tools[name]
    argv = [powershell_exe(environ), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File",
            registry.tool_path(reg, tool)] + list(args)
    try:
        job = jobobject.JobObject()
    except jobobject.JobError as ex:
        raise LaunchError("job_failed", str(ex))
    try:
        try:
            proc = popen(argv, cwd=reg.code_root, env=child_env(environ), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL, creationflags=CREATE_NO_WINDOW | CREATE_SUSPENDED, close_fds=True,
                         shell=False)
        except OSError as ex:
            raise LaunchError("spawn_failed", type(ex).__name__)
        try:
            job.assign(proc.pid)
            jobobject.resume_process(proc.pid)
        except jobobject.JobError as ex:
            try:
                proc.kill()
                proc.wait(10)
            except (OSError, subprocess.TimeoutExpired):
                pass
            raise LaunchError("job_failed", str(ex))
        try:
            out, _ = proc.communicate((stdin_text + "\n").encode("ascii"), timeout=timeout_s)
        except subprocess.TimeoutExpired:
            job.terminate()
            try:
                proc.communicate(timeout=10)
            except subprocess.TimeoutExpired:
                pass
            raise LaunchError("timeout")
        lines = [l.strip() for l in out.decode("utf-8", "replace").splitlines() if l.strip()]
        return proc.returncode, (lines[-1] if lines else "")
    finally:
        job.close()


def launch(reg, entry, home, allowed_base, fingerprint, fs_write=(), stderr=None, popen=subprocess.Popen,
           environ=None):
    """Start one registered service inside its own Job Object (jobobject.py): created suspended,
    assigned to the job, then resumed, so its whole process tree is in the job from the first
    instruction. Returns Launched. Raises LaunchError; nothing is left running then."""
    from . import registry
    argv = build_argv(entry, home, allowed_base, fs_write, code_root=reg.code_root, names=registry.importable(entry))
    try:
        job = jobobject.JobObject()
    except jobobject.JobError as ex:
        raise LaunchError("job_failed", str(ex))
    try:
        proc = popen(argv, cwd=reg.code_root, env=child_env(environ), stdin=subprocess.PIPE,
                     stdout=subprocess.DEVNULL, stderr=stderr if stderr is not None else subprocess.DEVNULL,
                     creationflags=CREATE_NO_WINDOW | CREATE_SUSPENDED, close_fds=True, shell=False)
    except OSError as ex:
        job.close()
        raise LaunchError("spawn_failed", type(ex).__name__)
    try:
        job.assign(proc.pid)
        jobobject.resume_process(proc.pid)
    except jobobject.JobError as ex:
        try:
            proc.kill()  # still suspended: it never ran a line
            proc.wait(10)
        except (OSError, subprocess.TimeoutExpired):
            pass
        job.close()
        raise LaunchError("job_failed", str(ex))
    return Launched(name=entry.name, proc=proc, fingerprint=fingerprint, job=job)
