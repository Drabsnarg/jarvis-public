"""Service registry (D21, D25 #7; STEP3_DESIGN section 2): the only services and jobs Jarvis may run.

The registry file lists each service (a separate supervised process) and each job (a short
function run by the core's scheduler). An entry is CJ-approved by being committed: the core never
writes this file (D23), and load() refuses the WHOLE registry on any problem (fail closed).

A service entry approves whole package trees (audit S3-1): `packages` names top-level package
folders under the code root and `extra_files` any single top-level modules. `sha256` is tree_pin():
SHA-256 over the manifest of EVERY .py and .pyd file under those folders plus the extra files (sorted, CRLF
read as LF), so a new, removed or changed file anywhere in an approved tree changes the pin.
verify() recomputes it, and also refuses a code root holding a module or folder named like a
standard-library module (a shadow). The registry records verify()'s answer for each service at
load (load_problems), and the supervisor asks it again right before every start and restart, so a
changed program is never started without a re-pinned, committed entry. The launcher's interpreter
can import only the approved names from the code root, from .py source and pinned native extensions (launcher.BOOT).
Jobs name a function from a fixed table the caller passes in (no dynamic import).
Tools (D30): a short PowerShell script inside the code root that a job may run, ONLY through
launcher.run_tool. Each tool entry names the script and pins it (sha256 = pin() over that one
file); verify_tool() recomputes it right before every run, and a changed, missing or linked file
refuses. Tools are not services or jobs: they are never started on their own.
"""
import hashlib
import json
import os
import re
import stat
import sys
from dataclasses import asdict, dataclass

from . import config

CODE_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # 20_SRC
REGISTRY_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "registry.json")
SERVICE_PREFIX = "jarvis_services."
MAX_REGISTRY_BYTES = 64 * 1024
MAX_PINNED_BYTES = 2 * 1024 * 1024
FORMAT = 2  # 2: services approve whole package trees (audit S3-1); 1 listed single files
KINDS = ("service", "job")
RESTART = ("always", "on-failure", "never")
JOB_EFFECTS = ("none", "local", "heartbeat", "alerts")  # heartbeat: grant (a); alerts: grant (b)
RUNS_WHILE_PAUSED_EFFECTS = ("none", "heartbeat")  # D21: heartbeats continue while paused (they say PAUSED)
MISSED = ("run_once",)

_NAME = re.compile(r"^[a-z][a-z0-9-]{0,31}$")
_MODULE_PART = re.compile(r"^[a-z_][a-z0-9_]{0,39}$")
_ARG = re.compile(r"^[A-Za-z0-9_.:~\\/=-]{1,200}$")  # plain tokens only; an argument list, never shell text
_EXTRA = re.compile(r"^[a-z_][a-z0-9_]{0,39}\.py$")  # a top-level module file
MAX_TREE_FILES = 2000
# Any name the import system could load from a folder on the path: a stdlib name among these shadows.
_IMPORTABLE = (".py", ".pyw", ".pyc", ".pyd", ".dll", ".so")
_FS = re.compile(r"^[A-Za-z0-9_-]{1,32}$")
_DAILY = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
_SHA = re.compile(r"^[0-9a-f]{64}$")
_TOP_KEYS = {"format", "note", "services", "jobs", "tools"}
_TOOL_KEYS = {"script", "sha256", "description", "note"}
_TOOL_SCRIPT = re.compile(r"^[a-z_][a-z0-9_]{0,39}/[a-z_][a-z0-9_]{0,39}\.ps1$")
_COMMON = {"parent", "data_class", "cap_per_day", "fs_write", "description", "note"}
_SERVICE_KEYS = _COMMON | {"module", "args", "packages", "extra_files", "sha256", "restart", "max_restarts",
                          "window_s", "autostart", "optional"}
_JOB_KEYS = _COMMON | {"function", "every_s", "daily", "runs_while_paused", "effects", "missed"}


class RegistryError(ValueError):
    """The registry is refused as a whole."""


@dataclass(frozen=True)
class Entry:
    name: str
    kind: str
    parent: str
    data_class: str = "sensitive"
    cap_per_day: int = 0
    fs_write: tuple = ()
    description: str = ""
    # services
    module: str = ""
    args: tuple = ()
    packages: tuple = ()
    extra_files: tuple = ()
    sha256: str = ""
    restart: str = "never"
    max_restarts: int = 0
    window_s: int = 600
    autostart: bool = False
    optional: bool = False  # D37: never required; its failure alerts at WARN, not CRITICAL
    # jobs
    function: str = ""
    every_s: int = 0
    daily: str = ""
    runs_while_paused: bool = False
    effects: str = "local"
    missed: str = "run_once"


@dataclass(frozen=True)
class Registry:
    entries: dict
    code_root: str
    module_prefix: str
    source_sha256: str
    path: str
    load_problems: dict = None  # service name -> "changed" | "shadowed", from verify() at load
    tools: dict = None          # tool name -> Tool (D30)

    def services(self):
        return [e for e in self.entries.values() if e.kind == "service"]

    def jobs(self):
        return [e for e in self.entries.values() if e.kind == "job"]


@dataclass(frozen=True)
class Tool:
    name: str
    script: str   # '/'-separated, relative to the code root
    sha256: str
    description: str = ""


def _need(cond, msg):
    if not cond:
        raise RegistryError(msg)


def _plain_file(path, root, what):
    """lstat-check every component from `root` down to `path`: no link, `path` a regular file inside root."""
    root_n = os.path.normcase(os.path.realpath(root))
    _need(os.path.normcase(os.path.realpath(path)).startswith(root_n.rstrip("\\/") + os.sep),
          "%s is outside the code folder" % what)
    rel = os.path.relpath(path, root)
    cur = root
    for part in rel.split(os.sep):
        cur = os.path.join(cur, part)
        try:
            st = os.lstat(cur)
        except OSError:
            raise RegistryError("%s is missing" % what)
        _need(not (stat.S_ISLNK(st.st_mode) or getattr(st, "st_file_attributes", 0) & 0x400),
              "%s is reached through a link" % what)
    _need(stat.S_ISREG(st.st_mode), "%s is not a regular file" % what)
    _need(st.st_size <= MAX_PINNED_BYTES, "%s is too big" % what)
    return st


def pin(code_root, files):
    """SHA-256 over the given files (paths relative to code_root, '/'-separated), sorted, with
    CRLF read as LF so a Windows checkout and the committed text pin the same. Each file's name is
    hashed too, so adding or removing a file changes the result."""
    h = hashlib.sha256()
    for rel in sorted(files):
        path = os.path.join(code_root, *rel.split("/"))
        _plain_file(path, code_root, rel)
        with open(path, "rb") as f:
            data = f.read(MAX_PINNED_BYTES + 1)
        if rel.lower().endswith((".py", ".ps1")):
            data = data.replace(b"\r\n", b"\n")
        h.update(rel.encode("utf-8") + b"\0" + str(len(data)).encode("ascii") + b"\0" + data)
    return h.hexdigest()


def closure(code_root, module):
    """The in-repo files a module runs: itself, every module it imports from packages under
    code_root (followed recursively, relative imports included) and each package's __init__.py.
    Read with ast only; nothing is imported. Used to check a service's pinned `files`."""
    import ast
    seen, todo = set(), [module]

    def file_of(mod):
        parts = mod.split(".")
        for cand in (os.path.join(code_root, *parts) + ".py", os.path.join(code_root, *parts, "__init__.py")):
            if os.path.isfile(cand):
                return cand
        return None

    while todo:
        mod = todo.pop()
        path = file_of(mod)
        if path is None or path in seen:
            continue
        seen.add(path)
        parts = mod.split(".")
        pkg_parts = parts if path.endswith("__init__.py") else parts[:-1]  # the package relative imports start from
        todo += [".".join(parts[:i]) for i in range(1, len(parts))]  # each parent package's __init__.py
        with open(path, "rb") as f:
            tree = ast.parse(f.read())
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                todo += [a.name for a in n.names]
            elif isinstance(n, ast.ImportFrom):
                if n.level:
                    base = pkg_parts[:len(pkg_parts) - (n.level - 1)]
                    prefix = ".".join(base + ([n.module] if n.module else []))
                else:
                    prefix = n.module or ""
                todo.append(prefix)
                todo += [prefix + "." + a.name for a in n.names if a.name != "*"]
    return sorted(os.path.relpath(p, code_root).replace(os.sep, "/") for p in seen)


def _no_link(path, what):
    try:
        st = os.lstat(path)
    except OSError:
        raise RegistryError("%s is missing" % what)
    _need(not (stat.S_ISLNK(st.st_mode) or getattr(st, "st_file_attributes", 0) & 0x400),
          "%s is reached through a link" % what)
    return st


def manifest(code_root, packages, extra_files=()):
    """Every .py and .pyd file under each approved package folder (recursively; __pycache__ is skipped
    because the launcher never reads compiled files), plus the extra files: '/'-separated paths
    relative to code_root, sorted. A link or junction anywhere in a tree refuses."""
    out = []
    for pkg in sorted(packages):
        top = os.path.join(code_root, pkg)
        _need(stat.S_ISDIR(_no_link(top, pkg).st_mode), "%s is not a folder" % pkg)
        _need(os.path.isfile(os.path.join(top, "__init__.py")), "%s has no __init__.py" % pkg)
        for dirpath, dirs, files in os.walk(top, followlinks=False):
            for d in list(dirs):
                _no_link(os.path.join(dirpath, d), d)
                if d == "__pycache__":
                    dirs.remove(d)
            dirs.sort()
            for f in sorted(files):
                if f.endswith((".py", ".pyd")):
                    out.append(os.path.relpath(os.path.join(dirpath, f), code_root).replace(os.sep, "/"))
            _need(len(out) <= MAX_TREE_FILES, "%s holds too many files" % pkg)
    return sorted(out + list(extra_files))


def tree_pin(code_root, packages, extra_files=()):
    """The pin a service entry carries: pin() over manifest()."""
    return pin(code_root, manifest(code_root, packages, extra_files))


def shadowed(code_root):
    """Names directly in the code root that a standard-library import could resolve to (a module
    file or folder named like a stdlib module). The launcher keeps the code root off sys.path, so
    such a file cannot be imported there; it is still refused, as a sign of tampering (S3-1)."""
    std = set(sys.stdlib_module_names)
    out = []
    try:
        names = os.listdir(code_root)
    except OSError:
        return ["unreadable"]
    for n in names:
        stem, ext = os.path.splitext(n)
        stem = stem.split(".")[0]  # name.cp312-win_amd64.pyd
        if (ext.lower() in _IMPORTABLE or (not ext and os.path.isdir(os.path.join(code_root, n)))) and stem in std:
            out.append(n)
    return sorted(out)


def verify(reg, entry):
    """None if a service's code is exactly what its committed entry approved; else "shadowed" (a
    stdlib-named module in the code root) or "changed" (any file in an approved tree new, removed,
    changed or unreadable). Asked at load and right before every start and restart."""
    if entry.kind != "service":
        return "changed"
    if shadowed(reg.code_root):
        return "shadowed"
    try:
        return None if tree_pin(reg.code_root, entry.packages, entry.extra_files) == entry.sha256 else "changed"
    except RegistryError:
        return "changed"


def tool_path(reg, tool):
    return os.path.join(reg.code_root, *tool.script.split("/"))


def verify_tool(reg, name):
    """None if the tool's script is exactly what its committed entry pins; else "unregistered" or
    "changed" (a changed, missing or linked file). Asked right before every run."""
    tool = (reg.tools or {}).get(name)
    if tool is None:
        return "unregistered"
    try:
        return None if pin(reg.code_root, [tool.script]) == tool.sha256 else "changed"
    except RegistryError:
        return "changed"


def _tool(name, d, code_root):
    where = "tool %s" % name
    _need(isinstance(d, dict) and set(d) <= _TOOL_KEYS, "%s: unknown keys" % where)
    script = d.get("script")
    _need(isinstance(script, str) and _TOOL_SCRIPT.match(script), "%s: script must be <package>/<name>.ps1" % where)
    _plain_file(os.path.join(code_root, *script.split("/")), code_root, script)
    sha = d.get("sha256")
    _need(isinstance(sha, str) and _SHA.match(sha), "%s: sha256 must be 64 lower-case hex digits" % where)
    desc = d.get("description", "")
    _need(isinstance(desc, str) and len(desc) <= 300 and desc.isprintable(), "%s: description must be short plain text" % where)
    return Tool(name=name, script=script, sha256=sha, description=desc)


def program_ok(reg, entry):
    """True if verify() finds nothing wrong."""
    return verify(reg, entry) is None


def importable(entry):
    """The top-level names the launcher's interpreter may import from the code root."""
    return tuple(sorted(set(entry.packages) | {f[:-3] for f in entry.extra_files}))


def fingerprint(entry):
    """What "the same program" means for a restart: the entry itself (module, args, pin, limits)
    and the interpreter that runs it."""
    blob = json.dumps(asdict(entry), sort_keys=True) + "\0" + sys.executable
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def _common(name, d, where):
    _need(isinstance(d.get("parent"), str) and d["parent"], "%s: parent must be a node name" % where)
    cls = d.get("data_class", "sensitive")
    _need(cls in config.DATA_CLASSES, "%s: data_class must be one of %s" % (where, ", ".join(config.DATA_CLASSES)))
    cap = d.get("cap_per_day", 0)
    _need(isinstance(cap, int) and not isinstance(cap, bool) and 0 <= cap <= 100000, "%s: cap_per_day must be >= 0" % where)
    fs = d.get("fs_write", [])
    _need(isinstance(fs, list) and all(isinstance(x, str) and _FS.match(x) for x in fs) and len(fs) <= 8,
          "%s: fs_write must be a list of plain folder names" % where)
    desc = d.get("description", "")
    _need(isinstance(desc, str) and len(desc) <= 300 and desc.isprintable(), "%s: description must be short plain text" % where)
    return dict(name=name, parent=d["parent"], data_class=cls, cap_per_day=cap, fs_write=tuple(fs), description=desc)


def _int(d, key, lo, hi, where, default):
    v = d.get(key, default)
    _need(isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi, "%s: %s must be %d..%d" % (where, key, lo, hi))
    return v


def _service(name, d, code_root, module_prefix):
    where = "service %s" % name
    _need(set(d) <= _SERVICE_KEYS, "%s: unknown keys %s" % (where, sorted(set(d) - _SERVICE_KEYS)))
    out = _common(name, d, where)
    module = d.get("module")
    _need(isinstance(module, str) and module.startswith(module_prefix), "%s: module must be in %s" % (where, module_prefix))
    parts = module.split(".")
    _need(all(_MODULE_PART.match(p) for p in parts), "%s: bad module name" % where)
    args = d.get("args", [])
    _need(isinstance(args, list) and len(args) <= 20 and all(isinstance(a, str) and _ARG.match(a) for a in args),
          "%s: args must be a short list of plain tokens" % where)
    _need(not any(a in ("--name", "--home", "--allowed-base", "--fs-write") for a in args),
          "%s: the launcher sets --name, --home, --allowed-base and --fs-write itself" % where)
    packages = d.get("packages")
    _need(isinstance(packages, list) and packages and len(packages) <= 10
          and all(isinstance(p, str) and _MODULE_PART.match(p) for p in packages),
          "%s: packages must list the approved top-level package folders" % where)
    extra = d.get("extra_files", [])
    _need(isinstance(extra, list) and len(extra) <= 10 and all(isinstance(f, str) and _EXTRA.match(f) for f in extra),
          "%s: extra_files must list top-level module files" % where)
    names = list(packages) + [f[:-3] for f in extra]
    _need(len(set(names)) == len(names), "%s: packages repeat a name" % where)
    std = set(sys.stdlib_module_names)
    _need(not any(n in std for n in names), "%s: an approved name is a standard-library module name" % where)
    _need(parts[0] in packages, "%s: its module must be inside one of its packages" % where)
    _need(os.path.isfile(os.path.join(code_root, *parts) + ".py"), "%s: the module file is missing" % where)
    for f in extra:
        _plain_file(os.path.join(code_root, f), code_root, f)
    manifest(code_root, packages, extra)  # every tree readable, no links
    sha = d.get("sha256")
    _need(isinstance(sha, str) and _SHA.match(sha), "%s: sha256 must be 64 lower-case hex digits" % where)
    restart = d.get("restart", "never")
    _need(restart in RESTART, "%s: restart must be one of %s" % (where, ", ".join(RESTART)))
    autostart = d.get("autostart", False)
    _need(isinstance(autostart, bool), "%s: autostart must be true or false" % where)
    optional = d.get("optional", False)
    _need(isinstance(optional, bool), "%s: optional must be true or false" % where)
    return Entry(kind="service", module=module, args=tuple(args), packages=tuple(sorted(packages)),
                 extra_files=tuple(sorted(extra)), sha256=sha, restart=restart,
                 max_restarts=_int(d, "max_restarts", 0, 100, where, 0), window_s=_int(d, "window_s", 1, 86400, where, 600),
                 autostart=autostart, optional=optional, **out)


def _job(name, d, job_functions):
    where = "job %s" % name
    _need(set(d) <= _JOB_KEYS, "%s: unknown keys %s" % (where, sorted(set(d) - _JOB_KEYS)))
    out = _common(name, d, where)
    fn = d.get("function")
    _need(isinstance(fn, str) and fn in job_functions, "%s: function must be one of the core's job functions" % where)
    every, daily = d.get("every_s"), d.get("daily")
    _need((every is None) != (daily is None), "%s: give exactly one of every_s or daily" % where)
    if every is not None:
        _int(d, "every_s", 1, 7 * 86400, where, 0)
    else:
        _need(isinstance(daily, str) and _DAILY.match(daily), "%s: daily must be HH:MM" % where)
    effects = d.get("effects", "local")
    _need(effects in JOB_EFFECTS, "%s: effects must be one of %s" % (where, ", ".join(JOB_EFFECTS)))
    rwp = d.get("runs_while_paused", False)
    _need(isinstance(rwp, bool), "%s: runs_while_paused must be true or false" % where)
    _need(not rwp or effects in RUNS_WHILE_PAUSED_EFFECTS,
          "%s: only a job with no effects, or the heartbeat, may run while paused" % where)
    missed = d.get("missed", "run_once")
    _need(missed in MISSED, "%s: missed must be run_once" % where)
    return Entry(kind="job", function=fn, every_s=every or 0, daily=daily or "", runs_while_paused=rwp,
                 effects=effects, missed=missed, **out)


def _read(path):
    try:
        st = os.lstat(path)
    except OSError:
        raise RegistryError("registry unreadable")
    _need(not (stat.S_ISLNK(st.st_mode) or getattr(st, "st_file_attributes", 0) & 0x400) and stat.S_ISREG(st.st_mode),
          "the registry is not a plain file")
    with open(path, "rb") as f:
        raw = f.read(MAX_REGISTRY_BYTES + 1)
    _need(len(raw) <= MAX_REGISTRY_BYTES, "the registry is too big")
    return raw


def load(path=REGISTRY_PATH, code_root=CODE_ROOT, module_prefix=SERVICE_PREFIX, agents=("jarvis",), job_functions=()):
    """A validated Registry. `agents` are the engine config's agent ids (valid parents);
    `job_functions` the core's fixed job table. Raises RegistryError."""
    raw = _read(path)
    try:
        doc = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, ValueError):
        raise RegistryError("the registry is not valid JSON")
    _need(isinstance(doc, dict) and set(doc) <= _TOP_KEYS, "the registry has unknown top-level keys")
    _need(doc.get("format") == FORMAT, "the registry format must be %d" % FORMAT)
    services, jobs = doc.get("services", {}), doc.get("jobs", {})
    _need(isinstance(services, dict) and isinstance(jobs, dict), "services and jobs must be objects")
    entries = {}
    for name, d in list(services.items()) + list(jobs.items()):
        _need(isinstance(name, str) and _NAME.match(name), "bad entry name")
        _need(name not in entries and name not in agents, "entry %s: the name is already used" % name)
        _need(isinstance(d, dict), "entry %s must be an object" % name)
        entries[name] = (_service(name, d, code_root, module_prefix) if name in services
                         else _job(name, d, frozenset(job_functions)))
    for e in entries.values():  # parents exist and reach an agent without a loop
        seen, cur = set(), e
        while cur.name not in agents:
            _need(cur.name not in seen, "entry %s: its parents form a loop" % e.name)
            seen.add(cur.name)
            _need(cur.parent in entries or cur.parent in agents, "entry %s: unknown parent %s" % (e.name, cur.parent))
            if cur.parent in agents:
                break
            cur = entries[cur.parent]
            _need(cur.kind == "service", "entry %s: only a service may be a parent" % e.name)
    tools_raw = doc.get("tools", {})
    _need(isinstance(tools_raw, dict), "tools must be an object")
    tools = {}
    for name, d in tools_raw.items():
        _need(isinstance(name, str) and _NAME.match(name), "bad tool name")
        _need(name not in entries and name not in agents, "tool %s: the name is already used" % name)
        tools[name] = _tool(name, d, code_root)
    reg = Registry(entries=entries, code_root=os.path.abspath(code_root), module_prefix=module_prefix,
                   source_sha256=hashlib.sha256(raw).hexdigest(), path=os.path.abspath(path), load_problems={},
                   tools=tools)
    for e in reg.services():  # the pin is recomputed now, not only at a start (S3-1)
        why = verify(reg, e)
        if why:
            reg.load_problems[e.name] = why
    return reg
