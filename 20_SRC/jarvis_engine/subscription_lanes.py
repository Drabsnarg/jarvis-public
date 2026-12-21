"""v1.1.23 item 1 (D121): the subscription AI lanes, `claude -p` (CJ's signed-in Claude subscription) and
`codex exec` (CJ's ChatGPT sign-in). Shared rules for both, applied by the one wrapper (wrapper._call)
before any process starts:

- Behind the central permission check: permissions.check(path "model_lane", action "subscription:<id>").
- Runtime caps: each lane's daily cap is CJ's runtime setting ("brain:sub_cap:<id>"), default 0 = off; only a
  CJ actor sets it. The config's cap_per_day does not switch a lane on.
- Never for mail-tainted content (D105/D105a): the caller states mail_tainted; anything but an explicit
  False (None = unknown) is refused.
- Query privacy by origin (D100r1): CJ-typed text is sent as typed, only an accidental secret is
  refused; AI-authored text (ai_chat, agent, watchlist, pilot) gets the full tiers, and CONFIRM counts as
  a refusal (nobody approves a model call). v1.1.29 r3 (D143): a private RESEARCH call (wrapper.call's
  private_route) may bring private text to the Claude lane (never Codex); mail taint and secrets are still refused.
- Fall back per the lane's chain on any refusal, limit or timeout, never to a paid API: once a
  subscription lane has been considered in a call, a runtime (API-key) provider or a paid kind is skipped.

The real process start (run_cli) puts the child in a kill-on-close Windows job before it runs, so a
timeout or CJ's cancel ends the whole process tree. The working folder is a fresh empty temporary folder,
removed afterwards; every CLI tool is switched off on the command line (see claude_cli / codex_cli), so
model text can never run commands or read files.
"""
import os
import shutil
import subprocess
import tempfile
import threading
import time

from . import control

KINDS = ("claude", "codex")
CAP_PREFIX = "brain:sub_cap:"
EXE_PREFIX = "brain:sub_exe:"
MAX_CAP = 500
EXE_NAMES = {"claude": "claude.exe", "codex": "codex.exe"}
MAX_OUTPUT = 2 * 1024 * 1024
POLL_S = 0.2
# The plain reasons a refused lane gives (the call log records the nearest fixed outcome).
LOGGED = {"refused_mail_taint": "refused_class", "refused_privacy": "refused_class",
          "refused_permission": "refused_config", "refused_origin": "refused_config"}


def is_lane(pcfg):
    """A built-in subscription CLI lane (never a runtime API provider, which may share the kind)."""
    return getattr(pcfg, "kind", None) in KINDS and not getattr(pcfg, "runtime", False)


def _get(conn, key):
    row = conn.execute("SELECT value FROM engine_state WHERE key = ?", (key,)).fetchone()
    return row[0] if row else None


def _put(conn, key, value):
    conn.execute("INSERT INTO engine_state (key, value, ts) VALUES (?, ?, datetime('now')) ON CONFLICT(key) DO UPDATE "
                 "SET value = excluded.value, ts = excluded.ts", (key, value))


def cap(conn, pid):
    """CJ's runtime daily cap for this lane; absent or unreadable = 0 (off)."""
    try:
        v = _get(conn, CAP_PREFIX + pid)
        n = int(v) if v is not None and str(v).isdigit() else 0
    except Exception:
        return 0
    return n if 0 <= n <= MAX_CAP else 0


def set_cap(conn, log, pid, n, actor):
    if actor not in control.CJ_ACTORS:
        raise ValueError("only CJ sets a subscription lane cap")
    if pid not in KINDS:
        raise ValueError("unknown subscription lane")
    if type(n) is not int or not 0 <= n <= MAX_CAP:
        raise ValueError("a subscription lane cap is 0 to %d calls a day" % MAX_CAP)
    _put(conn, CAP_PREFIX + pid, str(n))
    log.write("setting", "jarvis", actor, code="brain", detail="sub_cap_%s=%d" % (pid, n))
    return n


def check_exe(pid, path):
    """An absolute path to an existing file named claude.exe / codex.exe (never a PATH lookup)."""
    return (isinstance(path, str) and os.path.isabs(path) and os.path.basename(path).lower() == EXE_NAMES.get(pid)
            and os.path.isfile(path))


def exe(conn, pid, configured=None):
    """CJ's runtime executable for this lane, else the config's; None when neither is usable."""
    try:
        v = _get(conn, EXE_PREFIX + pid)
    except Exception:
        v = None
    for path in (v, configured):
        if isinstance(path, str) and os.path.isabs(path) and os.path.basename(path).lower() == EXE_NAMES.get(pid):
            return path
    return None


def set_exe(conn, log, pid, path, actor):
    if actor not in control.CJ_ACTORS:
        raise ValueError("only CJ sets a subscription lane program")
    if pid not in KINDS or not check_exe(pid, path):
        raise ValueError("give the full path of %s" % EXE_NAMES.get(pid, "the program"))
    _put(conn, EXE_PREFIX + pid, path)
    log.write("setting", "jarvis", actor, code="brain", detail="sub_exe_%s" % pid)
    return path


def admit(conn, pid, prompt, system, origin, mail_tainted, private_research=False, public_web=None, memory=False):
    """None when this call may go to the subscription lane, else a plain refusal reason. Never raises (admit_detail)."""
    return admit_detail(conn, pid, prompt, system, origin, mail_tainted, private_research, public_web, memory)[0]


def _public_web_rest(prompt, public_web):
    """v1.1.35 (D152 item 2; fix round 1, AUDIT_20261202_v1135_r1 HIGH): the prompt without the excerpt entries of a
    REGISTERED public_web token (cited_research.public_web_token: passages of pages a public run fetched), or None (the
    call is refused): a text list, an unknown or a used token, or an entry not in the prompt is never an exemption."""
    from . import cited_research
    entries = cited_research.public_web_entries(public_web) if isinstance(public_web, str) else None
    if not entries:
        return None
    rest = prompt
    public_web = entries
    for piece in public_web:
        if not isinstance(piece, str) or not piece or piece not in rest:
            return None
        rest = rest.replace(piece, " ")
    return rest


def admit_detail(conn, pid, prompt, system, origin, mail_tainted, private_research=False, public_web=None, memory=False):
    """(None, None) when this call may go to the subscription lane, else (plain refusal reason, route-reason code:
    trace.ROUTE_REASONS). Never raises.
    private_research (v1.1.29 r3, D143; only wrapper.call's private_route sets it): CJ lets private research text reach
    the Claude lane only; mail taint, the origin, the permission check and the secret check still apply.
    public_web (v1.1.35, D152 item 2; fix round 1): a one-call token cited_research registered for the excerpt entries of
    pages its PUBLIC run fetched from its own search results (the wrapper forwards it only from that code path). They are public by provenance, so the AI-authored privacy
    tiers read the prompt without them (live task 627: page text such as "we help parents keep their children safe" read
    as personal context and pushed 2 answers off the Claude lane). The rest of the prompt is classified as before; an
    accidental secret anywhere in the prompt still refuses; an entry that is not in the prompt refuses. A private research
    call, a mail call and CJ-typed text ignore it (their rules are unchanged)."""
    try:
        from . import permissions, query_privacy, secretscan
        mail = mail_tainted is True and pid == "claude"  # v1.1.31 (D142 built): mail may reach the Claude lane only
        if mail_tainted is not False and not mail:
            return "refused_mail_taint", "mail_taint"  # D105/D105a; unknown counts as tainted (fail closed); Codex never takes mail
        if origin not in query_privacy.ORIGINS:
            return "refused_origin", "origin"
        if not permissions.check(conn, "model_lane", "subscription:" + pid, actor="core"):
            return "refused_permission", "permission"
        if origin in query_privacy.UNATTENDED:  # v1.1.40 audit r5 M1 (D166): the AI area never touches CJ's typing or chat
            from . import autonomy
            if autonomy.refuses(conn, "agent_tool", "tool:use_ai", "core"):
                return "refused_permission", "permission"
        if mail:  # mail holds addresses and names by nature; the one privacy rule left is: an accidental secret stays
            return ("refused_privacy", "secret") if secretscan.find(prompt) or secretscan.find(system or "") else (None, None)
        if memory:  # v1.1.38 (D154 / D155): CJ's memory facts go to the Claude lane only, never Codex; an accidental secret never
            if pid != "claude":
                return "refused_privacy", "memory_not_allowed"
            return ("refused_privacy", "secret") if secretscan.find(prompt) or secretscan.find(system or "") else (None, None)
        if private_research:  # D143: the Claude subscription lane, never Codex; an accidental secret never
            if pid != "claude":
                return "refused_privacy", "private_route"
            if secretscan.find(prompt) or secretscan.find(system or ""):
                return "refused_privacy", "secret"
            return None, None
        if origin in query_privacy.CJ_AUTHORED:
            if secretscan.find(prompt) or secretscan.find(system or ""):
                return "refused_privacy", "secret"
            return None, None
        if secretscan.find(system or ""):
            return "refused_privacy", "secret"
        text = prompt
        if public_web is not None:
            if secretscan.find(prompt):
                return "refused_privacy", "secret"
            text = _public_web_rest(prompt, public_web)
            if text is None:
                return "refused_privacy", "public_web_mismatch"
        names = [r[0] for r in conn.execute("SELECT name FROM contact LIMIT 5000")]
        tier, reason = query_privacy.classify(text, names, authored="ai")
        if tier == query_privacy.ALLOW:
            return None, None
        return "refused_privacy", ("secret" if reason == "secret" else "privacy_" + str(reason))
    except Exception:
        return "refused_permission", "permission"


class empty_workdir:
    """A fresh, empty temporary working folder for one CLI run, removed afterwards."""

    def __enter__(self):
        self.path = tempfile.mkdtemp(prefix="jarvis-lane-")
        if os.listdir(self.path):
            raise OSError("the lane working folder is not empty")
        return self.path

    def __exit__(self, *exc):
        shutil.rmtree(self.path, ignore_errors=True)
        return False


def _asked(cancelled):
    """v1.1.33 (D147): a cancel check that raises counts as not cancelled (it must never end the answer)."""
    try:
        return bool(cancelled())
    except Exception:
        return False


def run_cli(argv, stdin_text, env, timeout, cwd=None, cancelled=None, merge_stderr=False):
    """(return code, stdout text). The one real process start for both lanes: the child starts suspended,
    joins a kill-on-close job, then runs; a timeout or cancel ends the whole job. Raises
    subprocess.TimeoutExpired on timeout and InterruptedError on cancel. merge_stderr: also read stderr
    (`codex login status` writes its answer there)."""
    from . import jobobject
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | 0x00000004  # CREATE_SUSPENDED
    job = jobobject.JobObject()
    try:
        proc = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT if merge_stderr else subprocess.DEVNULL,
                                env=env, cwd=cwd, creationflags=flags)
        try:
            job.assign(proc.pid)
        except Exception:
            proc.kill()
            raise
        jobobject.resume_process(proc.pid)
        box = {}

        def talk():
            try:
                box["out"] = proc.communicate(input=(stdin_text or "").encode("utf-8"))[0]
            except Exception as ex:  # the job was ended under it
                box["err"] = ex
        t = threading.Thread(target=talk, daemon=True)
        t.start()
        end = time.monotonic() + timeout
        while t.is_alive():
            t.join(POLL_S)
            if not t.is_alive():
                break
            if callable(cancelled) and _asked(cancelled):
                job.terminate()
                t.join(5)
                raise InterruptedError("cancelled")
            if time.monotonic() >= end:
                job.terminate()
                t.join(5)
                raise subprocess.TimeoutExpired(argv[0], timeout)
        out = box.get("out") or b""
        return proc.returncode, out[:MAX_OUTPUT].decode("utf-8", "replace")
    finally:
        job.close()  # kill-on-close: nothing the CLI started outlives this call
