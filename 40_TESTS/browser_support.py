"""Shared harness for the real-Edge tests: run Edge, and say exactly what happened when a page's
result marker is missing (audit v1.1.8 M1).

A missing marker has several causes that look the same from the outside: Edge died, a script never
loaded, the page threw, or the virtual-time budget ran out first. So the failure message carries
Edge's return code, how long it ran, the full DOM, what the page asked the server for, every script
the DOM names that the server never answered, and Edge's console and network error lines.

With JARVIS_BROWSER_DIAG set to a folder, each run also keeps its files there (a run that found its
marker deletes them): <name>.txt with the same report, and <name>.netlog.json, Edge's own network
log. Repetition runs use this so a rare failure leaves its evidence behind.

The wait is deterministic and bounded. Edge's crashpad handler can outlive Edge and keep its output
handles open, which blocked a pipe reader with Edge already gone (seen under load, 2026-11-06). So
output goes to files, Edge runs in its own Job Object, and the wait ends on the first of: Edge
exits; the dump is complete, plus EXIT_GRACE_S for Edge to leave; or EDGE_TIMEOUT_S. Anything left
in the job is then ended, with EXIT_WAIT_S for it to go: under load Edge was seen taking over 20 s
to leave after finishing, even once ended. A timeout, or an exit nobody saw (return code None), is
reported in the run, never raised, so it gets the same report as a missing marker.

Nothing retries, with one exception. D90 (CJ, 2026-11-06): the tests M1 has hit, named in M1_TESTS and
marked @m1_retry, run again from the top, up to M1_ATTEMPTS in all, when an attempt ends in M1's own
signature (m1_signature). Every attempt rebuilds what its test body builds, runs every assertion, and
is logged with its report. A test passes only if one whole attempt passes. Anything else stays a
failure at once, including a failed assertion on a page that loaded. D90 expires when v1.1.11's M1 fix
ships: remove m1_retry, M1Stall, M1_TESTS and their tests then.

Renderer (v1.1.24, D124): browser tests draw on the real GPU. The renderer is selected once per
process from JARVIS_TEST_RENDERER=auto|gpu|cpu (default auto); that one selection runs up to two WebGL
probes. auto probes with GPU_FLAGS (D3D11) and reads the renderer string; if it is not a hardware GPU
(SwiftShader, Microsoft Basic Render Driver, llvmpipe, or nothing read), no hardware GPU is visible
(e.g. a sandbox), a second probe runs with CPU_FLAGS (SwiftShader), and those are used instead. gpu and
cpu probe once. run_edge puts the selected flags right after the executable, refuses a test's own
renderer flag, and prints and keeps the selected renderer (renderer_selected) on every run and its
report. That is the selection's probe result, not a fresh measurement of each browser (audit LOW-2).
"""
import functools
import html
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20_SRC"))
from engine_support import remove_fixture  # noqa: E402
from jarvis_engine import jobobject, launcher  # noqa: E402

# Sized from measured runs, stated in 50_HANDOFF/HANDOFF_20261106_v118_fixes.md.
EDGE_TIMEOUT_S = 180
EXIT_GRACE_S = 15
EXIT_WAIT_S = 60
POLL_S = 0.1
DIAG_ENV = "JARVIS_BROWSER_DIAG"
LOG_LINE = re.compile(r"CONSOLE|ERR_[A-Z_]+|net::|Uncaught|Failed to load|Refused to", re.I)
M1_ATTEMPTS = 3
M1_TESTS = frozenset({
    "test_a109_sphere_browser.test_collapsed_at_1280",
    "test_a109_sphere_browser.test_everything_expanded",
    "test_a109_sphere_browser.test_hover_and_keyboard_reveal_labels",
    "test_private_access_browser.test_navigation_monitor_chat_logout_and_narrow_view",
    "test_system_monitor_browser.test_every_node_double_click_and_shared_monitor",
    "test_worker_management_browser.test_sphere_overlay_creation_requires_review_and_worker_route_is_shared",
})
_m1 = None  # (test id, attempt number) while a test marked @m1_retry is running

RENDERER_ENV = "JARVIS_TEST_RENDERER"
RENDERER_MODES = ("auto", "gpu", "cpu")
GPU_FLAGS = ["--use-angle=d3d11"]
CPU_FLAGS = ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"]
RENDERER_FLAG = re.compile(r"^--(use-angle|use-gl|disable-gpu|enable-unsafe-swiftshader|enable-gpu)\b")
SOFTWARE = re.compile(r"swiftshader|subzero|basic render driver|llvmpipe|softpipe|software|\bwarp\b", re.I)
PROBE_TIMEOUT_S = 60
PROBE_PAGE = """<!doctype html><html><body><pre id="renderer-probe"></pre><script>
var gl=document.createElement('canvas').getContext('webgl'),o={renderer:''};
if(gl){var e=gl.getExtension('WEBGL_debug_renderer_info');o.renderer=e?gl.getParameter(e.UNMASKED_RENDERER_WEBGL):gl.getParameter(gl.RENDERER);}
document.getElementById('renderer-probe').textContent=JSON.stringify(o);</script></body></html>"""
EDGES = [os.path.join(os.environ.get("ProgramFiles(x86)", ""), r"Microsoft\Edge\Application\msedge.exe"),
         os.path.join(os.environ.get("ProgramFiles", ""), r"Microsoft\Edge\Application\msedge.exe"),
         os.path.join(os.environ.get("LOCALAPPDATA", ""), r"Microsoft\Edge\Application\msedge.exe")]
_renderer = None  # this process's Renderer, chosen on the first Edge run


class Renderer:
    def __init__(self, mode, flags, renderer, fallback, reason):
        self.mode, self.flags, self.renderer = mode, list(flags), renderer
        self.fallback, self.reason = fallback, reason

    def describe(self):
        return "mode=%s flags=%s renderer=%s fallback=%s reason=%s" % (
            self.mode, " ".join(self.flags), self.renderer or "(none read)", "yes" if self.fallback else "no", self.reason)


def edge_path():
    return next((p for p in EDGES if p and os.path.isfile(p)), None)


def is_hardware(renderer_string):
    """A WebGL renderer string that names a hardware GPU (not a software rasterizer, not empty)."""
    return bool(renderer_string) and not SOFTWARE.search(renderer_string)


def renderer_mode():
    mode = (os.environ.get(RENDERER_ENV) or "auto").strip().lower()
    if mode not in RENDERER_MODES:
        raise ValueError("%s must be one of %s, not %r" % (RENDERER_ENV, "|".join(RENDERER_MODES), mode))
    return mode


def choose_renderer(mode, probe):
    """`probe(flags)` returns the WebGL renderer string Edge reports with those flags, or None.
    One selection, up to two probes: auto without a hardware GPU probes GPU_FLAGS, then CPU_FLAGS."""
    if mode not in RENDERER_MODES:
        raise ValueError("unknown renderer mode %r" % mode)
    if mode == "cpu":
        return Renderer(mode, CPU_FLAGS, probe(CPU_FLAGS), False, "forced by %s=cpu" % RENDERER_ENV)
    seen = probe(GPU_FLAGS)
    if mode == "gpu":
        return Renderer(mode, GPU_FLAGS, seen, False, "forced by %s=gpu%s" % (
            RENDERER_ENV, "" if is_hardware(seen) else " (the probe saw no hardware GPU)"))
    if is_hardware(seen):
        return Renderer(mode, GPU_FLAGS, seen, False, "hardware GPU")
    why = "no hardware GPU visible: probe read %r" % seen if seen else "no hardware GPU visible: no renderer read"
    return Renderer(mode, CPU_FLAGS, probe(CPU_FLAGS), True, why)


def probe_renderer(flags):
    """One headless Edge run of a WebGL page with `flags`; the renderer string it reports, or None."""
    edge = edge_path()
    if not edge:
        return None
    folder = tempfile.mkdtemp(prefix="jx-edge-probe-")
    try:
        page = os.path.join(folder, "probe.html")
        with open(page, "w", encoding="utf-8") as f:
            f.write(PROBE_PAGE)
        args = [edge] + list(flags) + ["--headless=new", "--user-data-dir=" + os.path.join(folder, "profile"),
                                       "--no-first-run", "--disable-extensions", "--disable-background-networking",
                                       "--disable-sync", "--disable-component-update", "--no-pings",
                                       "--virtual-time-budget=2000", "--dump-dom", Path(page).as_uri()]
        run = _run("renderer-probe", args, None, PROBE_TIMEOUT_S, None)
        m = re.search(r'<pre id="renderer-probe">(.*?)</pre>', run.stdout, re.S)
        if not m:
            return None
        return json.loads(html.unescape(m.group(1))).get("renderer") or None
    finally:
        remove_fixture(folder)


def renderer(probe=None):
    """This process's renderer, selected once (up to two probes, see choose_renderer) and printed once."""
    global _renderer
    if _renderer is None:
        _renderer = choose_renderer(renderer_mode(), probe or probe_renderer)
        print("EDGE RENDERER: %s" % _renderer.describe(), file=sys.stderr, flush=True)
    return _renderer


def edge_command(args, choice):
    """`args` with the chosen renderer flags right after the executable. A test never picks its own."""
    own = [a for a in args[1:] if RENDERER_FLAG.match(a)]
    if own:
        raise ValueError("renderer flags belong to browser_support (%s), not the test: %s" % (RENDERER_ENV, own))
    return [args[0]] + list(choice.flags) + list(args[1:])


def run_line(run):
    r = run.renderer
    return "EDGE RUN: %s %.1fs renderer_selected=%s%s" % (run.name, run.seconds, (r.renderer or "(none read)") if r else "(unknown)",
                                                 " FALLBACK" if r and r.fallback else "")


class M1Stall(Exception):
    """An attempt ended in M1's signature and attempts remain. Only m1_retry catches it."""


def attempt_name(name):
    """`name` on a first attempt, else a name of that attempt's own, so nothing of an earlier one is reused."""
    return name if _m1 is None or _m1[1] == 1 else "%s-try%d" % (name, _m1[1])


def _log_m1(line, report_text=None):
    """To stderr, which the suite log and deploy's D4 both keep. The report is indented, so no line of
    it can look like the runner's own summary."""
    lines = ["", "M1 RETRY: %s" % line]
    if report_text:
        lines.extend("    | " + ln for ln in report_text.splitlines())
    print("\n".join(lines), file=sys.stderr, flush=True)


def m1_retry(test):
    """D90. Run a test again from the top when settle() finds M1's signature. See the module docstring."""
    @functools.wraps(test)
    def attempts(self, *args, **kwargs):
        global _m1
        for attempt in range(1, M1_ATTEMPTS + 1):
            _m1 = (self.id(), attempt)
            try:
                result = test(self, *args, **kwargs)
            except M1Stall:
                continue
            finally:
                _m1 = None
            if attempt > 1:
                _log_m1("attempt %d of %d passed: %s" % (attempt, M1_ATTEMPTS, self.id()))
            return result
    return attempts


class Requests:
    """What the fixture server answered, in order, from any handler thread."""

    def __init__(self):
        self._lock = threading.Lock()
        self._seen = []
        self._received = []  # request lines read, answered or not (a request stuck in the server shows only here)
        self._connections = 0

    def add(self, path, code):
        with self._lock:
            self._seen.append((path, str(code)))

    def received(self, path):
        with self._lock:
            self._received.append(path)

    def connected(self):
        with self._lock:
            self._connections += 1

    def unanswered(self):
        """Paths the server read a request line for but has not answered (yet)."""
        with self._lock:
            left = list(self._received)
            for path, _ in self._seen:
                if path in left:
                    left.remove(path)
            return left

    def connections(self):
        """(connections the server accepted, request lines it read)."""
        with self._lock:
            return self._connections, len(self._received)

    def all(self):
        with self._lock:
            return list(self._seen)

    def clear(self):
        with self._lock:
            self._seen.clear()
            self._received.clear()
            self._connections = 0

    def paths(self):
        return [path for path, _ in self.all()]


def recording(handler, requests):
    """A subclass of the server's handler that records every answer; behaviour is unchanged."""

    class Recording(handler):
        def setup(self):
            requests.connected()
            super().setup()

        def parse_request(self):
            ok = super().parse_request()
            if ok:
                requests.received(self.path)
            return ok

        def log_request(self, code="-", size="-"):
            requests.add(self.path, code)
            super().log_request(code, size)

    return Recording


def preload_scripts(page, paths):
    """Start fetching selected page scripts from the head before the stylesheet and font requests."""
    links = b"".join(b'<link rel="preload" as="script" href="' + path.encode("ascii") + b'">'
                     for path in paths)
    return page.replace(b"<head>", b"<head>" + links, 1)


def retain_scripts(page, paths):
    """Keep only the selected external scripts in a full dashboard fixture page."""
    keep = {path.encode("ascii") for path in paths}

    def selected(match):
        return match.group(0) if match.group(1) in keep else b""

    return re.sub(rb'<script\b[^>]*\bsrc="([^"]+)"[^>]*>\s*</script>', selected, page)


class EdgeRun:
    def __init__(self, name, args, returncode, stdout, stderr, seconds, requests, netlog=None, timed_out=False,
                 renderer=None):
        self.name, self.args, self.returncode = name, args, returncode
        self.stdout, self.stderr, self.seconds = stdout, stderr, seconds
        self.requests, self.netlog, self.timed_out = requests, netlog, timed_out
        self.renderer = renderer
        self.unanswered, self.connections = None, None


def _diag_file(name, suffix):
    folder = os.environ.get(DIAG_ENV)
    if not folder:
        return None
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, re.sub(r"[^A-Za-z0-9._-]", "_", name) + suffix)


def _dump_done(path):
    """Has --dump-dom finished writing? It writes the page in one go, ending at </html>."""
    size = os.path.getsize(path)
    if not size:
        return False
    with open(path, "rb") as f:
        f.seek(max(0, size - 64))
        return b"</html>" in f.read().lower()


def _wait(proc, out_path, timeout):
    """(timed out?) Ends on the first of: the process exits; the dump is done and the grace passes;
    the deadline."""
    deadline = time.monotonic() + timeout
    leave_by = None
    while proc.poll() is None:
        now = time.monotonic()
        if leave_by is None and _dump_done(out_path):
            leave_by = now + EXIT_GRACE_S
        if leave_by is not None and now >= leave_by:
            return False
        if now >= deadline:
            return True
        time.sleep(POLL_S)
    return False


def _end_job(job, proc):
    """End whatever is left, and give it EXIT_WAIT_S to go. Closing the job ends it for certain."""
    job.terminate()
    end = time.monotonic() + EXIT_WAIT_S
    while (job.active() or (proc is not None and proc.poll() is None)) and time.monotonic() < end:
        time.sleep(0.05)
    job.close()


def _record_time(run):
    folder = os.environ.get(DIAG_ENV)
    if folder:
        os.makedirs(folder, exist_ok=True)
        r = run.renderer
        with open(os.path.join(folder, "edge-times.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps({"name": run.name, "seconds": round(run.seconds, 2), "rc": run.returncode,
                                "timed_out": run.timed_out, "renderer_selected": r.renderer if r else None,
                                "renderer_flags": r.flags if r else None,
                                "fallback": r.fallback if r else None}) + "\n")


def run_edge(name, args, requests=None, timeout=None):
    """Run Edge once, capturing everything. `args` is the whole command line with the URL last; the
    renderer flags are this process's choice (renderer()), never the test's."""
    timeout = EDGE_TIMEOUT_S if timeout is None else timeout
    choice = renderer()
    args = edge_command(args, choice)
    run = _run(name, args, requests, timeout, _diag_file("%s-%d" % (attempt_name(name), os.getpid()), ".netlog.json"))
    run.renderer = choice
    print(run_line(run), file=sys.stderr, flush=True)
    _record_time(run)
    return run


# Variables an Edge child must not inherit. __COMPAT_LAYER is an AppCompat shim list that a parent can pass down
# (an agent host sets __COMPAT_LAYER=DetectorsAppHealth): with it set, headless Edge exits with code 0 after about
# 0.1 s and an EMPTY dump (found 2026-12-09, identical command lines pass without it), so every browser test
# fails and even the renderer probe reads nothing. PowerShell 5.1 happens to drop it; Git Bash and some hosts do not.
EDGE_ENV_DROP = ("__COMPAT_LAYER",)


def edge_env(environ=None):
    """The environment Edge is started with: ours, minus EDGE_ENV_DROP."""
    return {k: v for k, v in (os.environ if environ is None else environ).items() if k.upper() not in EDGE_ENV_DROP}


def _run(name, args, requests, timeout, netlog):
    if netlog:
        args = args[:-1] + ["--log-net-log=" + netlog, args[-1]]
    if requests is not None:
        requests.clear()
    folder = tempfile.mkdtemp(prefix="jx-edge-io-")
    try:
        out_path, err_path = os.path.join(folder, "out.txt"), os.path.join(folder, "err.txt")
        job = jobobject.JobObject()
        proc = None
        try:
            with open(out_path, "wb") as out, open(err_path, "wb") as err:
                started = time.monotonic()
                proc = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                                        creationflags=launcher.CREATE_SUSPENDED, env=edge_env())
                job.assign(proc.pid)
                jobobject.resume_process(proc.pid)
                timed_out = _wait(proc, out_path, timeout)
                seconds = time.monotonic() - started
        finally:
            _end_job(job, proc)  # also ends a leftover child, so the files below are complete and free
        run = EdgeRun(name, args, proc.poll(), Path(out_path).read_text(encoding="utf-8", errors="replace"),
                      Path(err_path).read_text(encoding="utf-8", errors="replace"), seconds,
                      requests.all() if requests is not None else None, netlog, timed_out)
        if requests is not None:  # what the server saw, for the report (taken now: the fixture outlives this run)
            run.unanswered, run.connections = requests.unanswered(), requests.connections()
    finally:
        remove_fixture(folder)
    return run


def scripts_in_dom(dom):
    return re.findall(r'<script\b[^>]*\bsrc="([^"]+)"', dom)


def m1_signature(run):
    """Why this run looks like M1, or None. Only the two shapes M1 has shown: Edge ran out of time, or
    it left while the server had never answered scripts the page names. A page that loaded is neither."""
    if run.timed_out:
        return "edge timed out"
    if run.requests is not None:
        answered = {path for path, _ in run.requests}
        missing = [s for s in scripts_in_dom(run.stdout) if s not in answered]
        if missing:
            return "scripts never answered: %s" % json.dumps(missing)
    return None


def report(run, marker):
    """Everything known about one Edge run, as text."""
    lines = ["MARKER MISSING: %s" % marker,
             "edge return code: %s" % run.returncode,
             "edge ran for: %.3f s" % run.seconds,
             "edge timed out: %s" % run.timed_out,
             "renderer selected: %s" % ((run.renderer.renderer or "(none read)") if run.renderer else "(unknown)"),
             "renderer selection: %s" % (run.renderer.describe() if run.renderer else "(unknown)"),
             "command: %s" % json.dumps(run.args),
             "dom length: %d" % len(run.stdout)]
    if run.requests is None:
        lines.append("requests: not recorded")
    else:
        answered = {path for path, _ in run.requests}
        lines.append("requests answered: %d" % len(run.requests))
        lines.append("scripts in the DOM the server never answered: %s"
                     % json.dumps([s for s in scripts_in_dom(run.stdout) if s not in answered]))
        if run.connections is not None:
            lines.append("server side: %d connections accepted, %d request lines read; read but not answered when Edge left: %s"
                         % (run.connections[0], run.connections[1], json.dumps(run.unanswered)))
        lines.append("answers that were not 200: %s" % json.dumps([r for r in run.requests if r[1] != "200"]))
        lines.append("request order: %s" % json.dumps([p for p, _ in run.requests]))
    console = [ln for ln in run.stderr.splitlines() if LOG_LINE.search(ln)]
    lines.append("edge console and network lines: %d" % len(console))
    lines.extend(console[-200:])
    lines.append("---- full DOM ----")
    lines.append(run.stdout)
    lines.append("---- end of stderr ----")
    lines.append(run.stderr[-4000:])
    return "\n".join(lines)


def settle(run, found, marker):
    """Called once per run. Returns None if the marker was found, else the failure text to assert with."""
    path = _diag_file("%s-%d" % (attempt_name(run.name), os.getpid()), ".txt")
    if found:
        if run.netlog and os.path.exists(run.netlog):
            os.remove(run.netlog)
        return None
    text = report(run, marker)
    if path:
        with open(path, "w", encoding="utf-8", errors="replace") as f:
            f.write(text)
            f.write("\n---- full stderr ----\n")
            f.write(run.stderr)
    why = m1_signature(run) if _m1 is not None else None
    if why:
        test, attempt = _m1
        last = attempt >= M1_ATTEMPTS
        _log_m1("attempt %d of %d stalled%s: %s: %s" % (attempt, M1_ATTEMPTS, ", no attempts left" if last else "", test, why), text)
        if not last:
            raise M1Stall(why)
    return text
