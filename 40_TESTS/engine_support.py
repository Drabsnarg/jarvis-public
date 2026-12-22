"""Shared helpers for the jarvis_engine tests (not a test module itself).

- FakeVolumes: injected volume answers (GUID, serial, label), with real lstat/realpath so real
  junctions in temp folders are still seen. No test asks the real T: to create anything.
- forbid_network_and_spawn(): while active, an audit hook refuses every socket connect/lookup,
  urllib request and process start (subprocess, os.system/exec/spawn/startfile), so a test that
  reached a real provider or a real `claude` would fail loudly. Audit hooks cannot be removed, so
  the hook is installed once and does nothing outside the context.
- temp_home(): a disposable data root under a disposable allowed base, removed afterwards.
- remove_fixture() / fixture_dir(): bounded cleanup of a test's own jx-* temp folder: up to 5
  tries with a short backoff, links removed as links and never followed, leftovers reported.
"""
import contextlib
import datetime
import os
import stat
import sys
import tempfile
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20_SRC"))
from jarvis_engine import dataroot  # noqa: E402

C_VOL = dataroot.Volume(guid="\\\\?\\Volume{0000000c-0000-0000-0000-000000000000}\\", serial=0x0C0C, label="Windows")
AITOOLS_VOL = dataroot.Volume(guid="\\\\?\\Volume{000000a1-0000-0000-0000-000000000000}\\", serial=0xA1A1,
                              label="AITOOLS")


class FakeVolumes(dataroot.WindowsVolumes):
    """volume_of(path) answers from `by_drive` (drive letter -> Volume or None) or a function."""

    def __init__(self, by_drive=None, aitools=(AITOOLS_VOL,), volume_fn=None):
        super().__init__()
        self.by_drive = {k.upper(): v for k, v in (by_drive or {}).items()}
        self.aitools = None if aitools is None else list(aitools)
        self.volume_fn = volume_fn
        self.asked = []

    def volume_of(self, path):
        self.asked.append(path)
        if self.volume_fn:
            return self.volume_fn(path)
        return self.by_drive.get(os.path.splitdrive(path)[0].upper(), C_VOL)

    def aitools_volumes(self):
        return None if self.aitools is None else list(self.aitools)


_BLOCKED = {"socket.connect", "socket.getaddrinfo", "socket.gethostbyname", "urllib.Request",
            "subprocess.Popen", "os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.startfile",
            "webbrowser.open"}
_state = threading.local()
_violations = []
_installed = False


def _hook(event, args):
    if getattr(_state, "active", 0) and event in _BLOCKED:
        _violations.append(event)
        raise PermissionError("engine test isolation: %s blocked" % event)


@contextlib.contextmanager
def forbid_network_and_spawn():
    """Refuse sockets, urllib and process starts on this thread while the block runs."""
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


class FakeKeyBackend:
    """In-memory stand-in for Credential Manager: {target: bytes}. fail=True raises like an outage."""

    def __init__(self, keys=None, fail=False):
        from jarvis_engine import keystore
        self.keys = {keystore.TARGET_PREFIX + k: v.encode("utf-8") for k, v in (keys or {}).items()}
        self.fail = fail
        self.reads = []

    def read(self, target):
        from jarvis_engine.keystore import KeyStoreUnavailable
        self.reads.append(target)
        if self.fail:
            raise KeyStoreUnavailable("CredReadW error 1312")
        return self.keys.get(target)


def config_dict(enabled=True, lane_class="public", root_class="public", caps=5, chain=None, claude_enabled=False):
    """A valid test config: the D25 chain, every free provider enabled with cap `caps`, Claude off
    (cap 0) unless asked, one lane, and a small agent tree: jarvis -> manager -> worker."""
    def prov(kind, model, url, needs_key=True):
        d = {"kind": kind, "model": model, "enabled": enabled, "needs_key": needs_key,
             "price_in_per_mtok": 0, "price_out_per_mtok": 0, "cap_per_day": caps}
        if url:
            d["base_url"] = url
        return d
    claude = prov("claude", "claude-cli-subscription", None, needs_key=False)
    claude.update(enabled=claude_enabled, cap_per_day=caps if claude_enabled else 0,
                  executable="C:\\fake\\claude.exe")
    return {
        "spend_policy": {"max_usd": 0, "until": "v1"},
        "providers": {
            "groq": prov("free_cloud", "llama-3.1-8b-instant", "https://api.groq.com/openai/v1"),
            "cerebras": prov("free_cloud", "llama3.1-8b", "https://api.cerebras.ai/v1"),
            "openrouter": prov("free_cloud", "meta-llama/llama-3.1-8b-instruct:free", "https://openrouter.ai/api/v1"),
            "claude": claude},
        "lanes": {"web": {"data_class": lane_class, "enabled": True, "cap_per_day": caps,
                          "chain": chain or ["groq", "cerebras", "openrouter", "claude"]}},
        "agents": {"jarvis": {"parent": None, "data_class": root_class, "cap_per_day": caps},
                   "manager": {"parent": "jarvis", "data_class": root_class, "cap_per_day": caps},
                   "worker": {"parent": "manager", "data_class": root_class, "cap_per_day": caps}},
        "purposes": ["summary", "test_probe"],
    }


FIXTURE_PREFIX = "jx-"
CLEANUP_TRIES = 5
CLEANUP_BACKOFF_S = 0.1  # doubled after each failed try: 0.1, 0.2, 0.4, 0.8 s
LEFTOVERS = []           # (path, reason) for anything a fixture could not remove; also printed


def _is_reparse(st):
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, "st_file_attributes", 0) & 0x400)


def _remove_tree(path):
    """Remove `path` bottom-up without ever following a link: a junction or symlink inside is
    removed itself (rmdir / unlink), never entered. Raises OSError on the first failure."""
    for e in os.scandir(path):
        st = e.stat(follow_symlinks=False)
        if _is_reparse(st):
            if stat.S_ISDIR(st.st_mode) or getattr(st, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_DIRECTORY:
                os.rmdir(e.path)  # a junction or directory symlink: removes the link only
            else:
                os.unlink(e.path)
        elif stat.S_ISDIR(st.st_mode):
            _remove_tree(e.path)
        else:
            if not st.st_mode & stat.S_IWRITE:
                os.chmod(e.path, stat.S_IWRITE)
            os.unlink(e.path)
    os.rmdir(path)


def remove_fixture(path, prefix=FIXTURE_PREFIX, tries=CLEANUP_TRIES, backoff_s=CLEANUP_BACKOFF_S, sleep=None,
                   report=True):
    """Remove a folder a test created with tempfile.mkdtemp(prefix=...) and return [] or a list of
    (path, reason) left over (also added to LEFTOVERS and printed to stderr, unless report=False,
    which only the tests of this function use for leftovers they cause on purpose).

    Only a plain folder directly in the system temp folder whose name starts with `prefix` is
    touched; anything else is refused and reported, never deleted. Retries up to `tries` times
    with a short doubling backoff (a file held for a moment by another process, HYPOTHESIS from
    the 2026-10-19 leftovers). Links are removed as links and never followed."""
    import time
    sleep = sleep or time.sleep
    path = os.path.abspath(path)
    tmp = os.path.normcase(os.path.realpath(tempfile.gettempdir()))
    reason = None
    if not os.path.basename(path).startswith(prefix):
        reason = "refused: the name does not start with %r" % prefix
    elif os.path.normcase(os.path.realpath(os.path.dirname(path))) != tmp:
        reason = "refused: not directly in the temp folder"
    elif os.path.lexists(path) and _is_reparse(os.lstat(path)):
        reason = "refused: the fixture folder itself is a link"
    if reason is None:
        delay = backoff_s
        for attempt in range(1, tries + 1):
            if not os.path.lexists(path):
                return []
            try:
                _remove_tree(path)
                return []
            except OSError as ex:
                reason = "%d tries, last: %s" % (attempt, ex.strerror or ex)
                if attempt < tries:
                    sleep(delay)
                    delay *= 2
        if not os.path.lexists(path):
            return []
    left = [(path, reason)]
    if report:
        LEFTOVERS.extend(left)
        print("FIXTURE LEFTOVER: %s (%s)" % left[0], file=sys.stderr, flush=True)
    return left


@contextlib.contextmanager
def fixture_dir(prefix=FIXTURE_PREFIX + "fixture-"):
    """A disposable folder in %TEMP% named with the jx- prefix, removed with remove_fixture."""
    base = tempfile.mkdtemp(prefix=prefix)
    try:
        yield base
    finally:
        remove_fixture(base)


@contextlib.contextmanager
def temp_home(sub="home"):
    """(allowed_base, home, resolver): a disposable base and data root on C:, with fake volumes."""
    base = tempfile.mkdtemp(prefix="jx-engine-")
    try:
        yield base, os.path.join(base, sub), FakeVolumes()
    finally:
        remove_fixture(base)


HOME_EDT = datetime.timezone(datetime.timedelta(hours=-4), "EDT")


def home_epoch(year, month, day, hour=0, minute=0, second=0):
    """D176: epoch seconds of a wall-clock time in Jarvis's default home zone (US Eastern), whatever zone the PC is
    in. The product decides "07:00" in that zone, so a test's clock must too. Written with the fixed summer offset, on
    purpose not with the product's own conversion; so only for dates in summer time."""
    when = datetime.datetime(year, month, day, hour, minute, second, tzinfo=HOME_EDT)
    if not (4 <= month <= 10):
        raise ValueError("home_epoch is for April to October only")
    return when.timestamp()


def keep_dashboard_off(home, base, reg, resolver=None):
    """D37: the demos and soaks run a core on the SHIPPED registry, whose dashboard service would take
    127.0.0.1:8765 (a deployed Jarvis's port). It is paused on their disposable data root first,
    the same per-service pause CJ uses, so it never starts there."""
    from jarvis_engine import control, db
    if "dashboard" in reg.entries:
        with db.Store(home, base, resolver).connect() as conn:
            control.pause(conn, "dashboard", "cj_cli", list(reg.entries))
