"""v1.1.20 part A1: Jarvis's own SearXNG, native on Windows (no Docker, no WSL).

Jarvis owns its search provider: a pinned SearXNG commit, run by the registered `searxng` service
(jarvis_services/searxng.py) on 127.0.0.1:8891 with the config shipped here (JSON output on, loopback
only, no limiter, no image proxy, no metrics, valkey off). It is never CJ's own WSL SearXNG on 8888.

Licence: SearXNG is AGPL-3.0-or-later. Jarvis does not ship SearXNG's source: the installer
(30_SCRIPTS/searxng_provision.py, run by install-searxng.ps1, never by the running engine) downloads the
pinned commit from GitHub, checks it against TREE_PIN, and installs its Python dependencies from the
hash-locked file 30_SCRIPTS/requirements-searxng-win-py312.lock with uv into a private virtual
environment in Jarvis's data root (<data root>\\searxng\\<commit>). Nothing is installed
system-wide and nothing needs admin. This module opens no connection and starts no program. SearXNG runs unmodified; Jarvis adds two files beside
it: `searx/version_frozen.py` (so it never calls git) and a `shim/pwd.py` stand-in for the Unix-only
`pwd` module, which SearXNG imports but only uses in a valkey-failure log line.

`verify()` re-checks the installed tree before every start: the install, src\\ and shim\\ folders hold
only their expected entries, the lock file's digest equals the manifest's lock_sha256, the source pin,
the environment pin (every file in the venv, pyvenv.cfg and .pth files included), settings and shim; a changed file refuses to start (the D21/D23 rule for Jarvis's own code,
applied to this helper). `status()` is what the dashboard and the Research Desk show.
"""
import hashlib
import json
import os

PORT = 8891  # SearXNG's own port for Jarvis; CJ's WSL instance keeps 8888
HOST = "127.0.0.1"
COMMIT = "a7128d5d1d5af2837a68fbeaaee9c3e8391aa9cf"  # searxng/searxng master, 2026-11-14 10:17 +0100
ARCHIVE_URL = "https://codeload.github.com/searxng/searxng/zip/" + COMMIT
TREE_PIN = "044d71433f49a33e2f8bdbf1ef079eaf55140e6e9693779b9e53f8214b3f0782"  # tree_pin() of the pinned commit's searx/ (GitHub zip, 2026-11-14)
LOCK_NAME = "requirements-searxng-win-py312.lock"
FOLDER = "searxng"  # under the data root; the service's only fs_write folder
ARCHIVE_MAX = 64 * 1024 * 1024
LICENSE = "AGPL-3.0-or-later"
VERSION_FROZEN = ('VERSION_STRING = "2026.11.14+{c}"\nVERSION_TAG = "2026.11.14+{c}"\n'
                  'DOCKER_TAG = "2026.11.14-{c}"\nGIT_URL = "https://github.com/searxng/searxng"\n'
                  'GIT_BRANCH = "master"\n').format(c=COMMIT[:9])
PWD_SHIM = '''"""Windows stand-in for the Unix-only pwd module (Jarvis). SearXNG's valkeydb imports pwd, but
calls it only to name the user in a log line when a valkey connection fails; Jarvis runs SearXNG
with valkey off, so this is never reached in normal use."""
import collections
import getpass

struct_passwd = collections.namedtuple("struct_passwd", "pw_name pw_passwd pw_uid pw_gid pw_gecos pw_dir pw_shell")


def getpwuid(uid):
    return struct_passwd(getpass.getuser(), "x", uid, uid, "", "", "")
'''


class SearxngError(Exception):
    def __init__(self, code, detail=""):
        super().__init__(code if not detail else "%s: %s" % (code, detail))
        self.code, self.detail = code, detail


REASONS = {"not_installed": "Jarvis's built-in search is not installed yet. Run 30_SCRIPTS\\install-searxng.ps1 "
                            "(it downloads the pinned SearXNG and its locked dependencies).",
           "wrong_version": "The installed built-in search is a different version; run install-searxng.ps1 again.",
           "source_changed": "A built-in search file changed after install, so it will not start. "
                             "Run install-searxng.ps1 again.",
           "shim_changed": "A built-in search file changed after install, so it will not start.",
           "settings_changed": "The built-in search settings changed after install, so it will not start.",
           "environment_changed": "A built-in search dependency changed after install, so it will not start.",
           "unexpected_file": "An extra file appeared in the built-in search folder after install, so it will "
                              "not start. Run install-searxng.ps1 again.",
           "lock_changed": "The built-in search dependency list changed since it was installed, so it will not "
                           "start. Run install-searxng.ps1 again.",
           "unreadable": "The built-in search files could not be read.",
           "offline": "Offline-only mode is on, so the built-in search is not running.",
           "port_in_use": "Another program is using port 8891, so the built-in search did not start."}


CHANGED = ("wrong_version", "source_changed", "shim_changed", "settings_changed", "environment_changed",
           "unexpected_file", "lock_changed", "unreadable")


def endpoint():
    """The search address Research Desk uses for the built-in SearXNG (searxng_local's form)."""
    return "http://%s:%d/search" % (HOST, PORT)


def settings_yaml(secret_key):
    """The shipped SearXNG config: JSON on, this PC only, nothing public-facing."""
    if not isinstance(secret_key, str) or len(secret_key) < 32 or not secret_key.isalnum():
        raise SearxngError("bad_secret")
    return ("use_default_settings: true\n"
            "general:\n  instance_name: \"Jarvis search\"\n  enable_metrics: false\n"
            "server:\n  secret_key: \"%s\"\n  bind_address: \"%s\"\n  port: %d\n  limiter: false\n"
            "  public_instance: false\n  image_proxy: false\n  method: \"GET\"\n"
            "search:\n  safe_search: 1\n  autocomplete: \"\"\n  formats:\n    - html\n    - json\n"
            "valkey:\n  url: false\n"
            "ui:\n  static_use_hash: true\n"
            # More general web engines than SearXNG's default four, so one engine that rate-limits this
            # PC (seen 2026-11-14: brave and google cse answered "rate limited") does not empty the results.
            "engines:\n  - name: mojeek\n    disabled: false\n  - name: startpage\n    disabled: false\n"
            "  - name: bing\n    disabled: false\n") % (secret_key, HOST, PORT)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _pin_all(root, exclude=()):
    """sha256 over every file below `root` (relative path and content hash, sorted), with no folder
    skipped: __pycache__ is included, because Python reads a cached .pyc there even when it writes
    none (PYTHONDONTWRITEBYTECODE)."""
    rows = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in dirnames:
            # os.walk does not descend into a directory symlink, so without this row a new symlinked
            # package folder would leave no trace. A link (symlink or junction) is recorded as itself.
            path = os.path.join(dirpath, name)
            if os.path.islink(path) or os.path.isjunction(path):
                try:
                    target = os.readlink(path)
                except OSError:
                    target = "?"
                rows.append("%s LINK %s" % (os.path.relpath(path, root).replace("\\", "/"), target))
        for name in sorted(filenames):
            if name in exclude:
                continue
            path = os.path.join(dirpath, name)
            rel = os.path.relpath(path, root).replace("\\", "/")
            with open(path, "rb") as f:
                rows.append("%s %s" % (rel, _sha(f.read())))
    return _sha("\n".join(sorted(rows)).encode("utf-8"))


def tree_pin(root, exclude=("version_frozen.py",)):
    """sha256 over every file below `root`; `exclude` names are skipped (version_frozen.py is checked
    by exact content instead). The pinned archive has no __pycache__, so TREE_PIN is unchanged by
    including those folders; a cached .pyc added later changes the pin."""
    return _pin_all(root, exclude)


def venv_pin(venv):
    """sha256 over EVERY file in the private environment: pyvenv.cfg, the venv root and
    Lib\\site-packages (both are site directories, so their .pth files run at startup), sitecustomize /
    usercustomize, cached .pyc files, the python executables and every package file. Adding, removing
    or changing any of them refuses to start. The base interpreter that pyvenv.cfg's `home` names is
    trusted, not pinned (it is CJ's own Python install, outside Jarvis's data root)."""
    return _pin_all(venv)


# The install folder holds exactly these; src\ and shim\ are on PYTHONPATH and the install folder is
# SearXNG's working directory (sys.path[0] under -m), so any other file there could be imported at startup.
INSTALL_ENTRIES = ("manifest.json", "settings.yml", "shim", "src", "venv")
SRC_ENTRIES = ("LICENSE", "requirements.txt", "searx")
SHIM_ENTRIES = ("pwd.py",)


def lock_path():
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.normpath(os.path.join(here, "..", "..", "30_SCRIPTS", LOCK_NAME))


def lock_digest(path):
    """sha256 of the lock file with line endings made LF, so a git checkout with autocrlf (CRLF) and
    one without give the same digest; any other change gives a different one."""
    with open(path, "rb") as f:
        return _sha(f.read().replace(b"\r\n", b"\n"))


# ---------------------------------------------------------------- where it lives
def folder(home):
    return os.path.join(home, FOLDER)


def install_dir(home):
    return os.path.join(folder(home), COMMIT[:12])


def _read_json(path):
    try:
        with open(path, "rb") as f:
            return json.loads(f.read().decode("utf-8"))
    except (OSError, ValueError):
        return None


def verify(home):
    """(ok, reason). Checks the installed tree before a start: manifest, the source pin, the lock it
    was installed from, the environment pin, the shipped settings, the shim."""
    base = install_dir(home)
    manifest = _read_json(os.path.join(base, "manifest.json"))
    if manifest is None:
        return False, "not_installed"
    if manifest.get("commit") != COMMIT or manifest.get("tree_pin") != TREE_PIN:
        return False, "wrong_version"
    try:
        if sorted(os.listdir(base)) != sorted(INSTALL_ENTRIES):
            return False, "unexpected_file"
        if sorted(os.listdir(os.path.join(base, "shim"))) != sorted(SHIM_ENTRIES):
            return False, "shim_changed"
        if sorted(os.listdir(os.path.join(base, "src"))) != sorted(SRC_ENTRIES):
            return False, "source_changed"
        try:
            lock_ok = lock_digest(lock_path()) == manifest.get("lock_sha256")
        except OSError:
            lock_ok = False  # the lock the install came from is gone: fail closed
        if not lock_ok:
            return False, "lock_changed"
        if tree_pin(os.path.join(base, "src", "searx")) != TREE_PIN:
            return False, "source_changed"
        with open(os.path.join(base, "shim", "pwd.py"), "rb") as f:
            if f.read().decode("utf-8") != PWD_SHIM:
                return False, "shim_changed"
        with open(os.path.join(base, "src", "searx", "version_frozen.py"), "rb") as f:
            if f.read().decode("utf-8") != VERSION_FROZEN:
                return False, "source_changed"
        with open(os.path.join(base, "settings.yml"), "rb") as f:
            text = f.read().decode("utf-8")
        if text != settings_yaml(_secret(text)):
            return False, "settings_changed"
        if not os.path.isfile(python_exe(home)) or venv_pin(os.path.join(base, "venv")) != manifest.get("venv_pin"):
            return False, "environment_changed"
    except (OSError, UnicodeDecodeError, SearxngError):
        return False, "unreadable"
    return True, "ok"


def _secret(settings_text):
    for line in settings_text.splitlines():
        line = line.strip()
        if line.startswith("secret_key:"):
            return line.split(":", 1)[1].strip().strip('"')
    return ""


def python_exe(home):
    return os.path.join(install_dir(home), "venv", "Scripts", "python.exe")


def command(home):
    """(argv, env additions, cwd) for the SearXNG process."""
    base = install_dir(home)
    env = {"SEARXNG_SETTINGS_PATH": os.path.join(base, "settings.yml"),
           "PYTHONPATH": os.path.join(base, "shim") + os.pathsep + os.path.join(base, "src"),
           "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1"}
    return [python_exe(home), "-m", "searx.webapp"], env, base


def installed(home):
    """(ok, why) by the manifest alone (cheap: no hashing). verify() is the full check."""
    manifest = _read_json(os.path.join(install_dir(home), "manifest.json"))
    if manifest is None:
        return False, "not_installed"
    if manifest.get("commit") != COMMIT or manifest.get("tree_pin") != TREE_PIN:
        return False, "wrong_version"
    if not os.path.isfile(python_exe(home)):
        return False, "environment_changed"
    return True, "ok"


def status(home, full=False):
    """What the dashboard and Research Desk show: the service's last written status (the service runs
    the full verify() before every start and writes why it waits) plus the cheap manifest check, or
    the full verify() when `full` (Research Desk's "Use the built-in search"). Never raises."""
    ok, why = verify(home) if full else installed(home)
    written = _read_json(os.path.join(folder(home), "status.json")) or {}
    if ok and written.get("state") == "degraded" and written.get("reason") in CHANGED:  # the service's full check failed
        ok, why = False, written["reason"]
    written = _read_json(os.path.join(folder(home), "status.json")) or {}
    state = written.get("state") if ok else ("not_installed" if why == "not_installed" else "degraded")
    out = {"state": state or "stopped", "port": PORT, "endpoint": endpoint(), "commit": COMMIT[:12],
           "license": LICENSE, "installed": ok}
    if not ok:
        out["reason"] = REASONS.get(why, why)
    elif written.get("reason"):
        out["reason"] = written["reason"]
    if written.get("checked_at"):
        out["checked_at"] = written["checked_at"]
    return out
