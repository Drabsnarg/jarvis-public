"""v1.1.23 item 3 (D122, changes D71): the local model manager and switch.

CJ may add ANY Ollama model by name. Each added model is digest-pinned when added and can be selected only while its
digest still matches; a changed digest shows as "changed" until CJ re-approves it. qwen3:8b stays the fallback: when
the chosen model is missing or changed, every local call uses qwen3:8b. Only a CJ actor (control.CJ_ACTORS) may add,
remove, re-approve, switch, test or re-check fit; agents, plans, tools and chat have no path here (no tool, grant,
chat command or route without CJ reaches this module's writers).

State (engine_state, the guarded DB):
- "local_models:list": [{name, digest, approved_digest, added_by, added_at, fit, ctx, test}] (the switch list);
- the selection itself stays brain's "brain:local_model" (chat) with "brain:routine_model" cleared on a switch, so
  chat and the agents' local lane use the same model;
- "local_models:pull": the last add's progress ({name, state, why, at}) for the dashboard.
All Ollama calls go through an injected api (ollama.LocalApi in production; a fake in tests), loopback only.
"""
import datetime as dt
import json
import os
import shutil

from . import control

LIST_KEY = "local_models:list"
PULL_KEY = "local_models:pull"
FALLBACK = "qwen3:8b"
SEED = ("qwen3:8b", "qwen3:14b", "gpt-oss:20b")
MIN_FREE_BYTES = 25 * 1024 ** 3   # an add needs this much free space where Ollama keeps its models
CTX_STEPS = (2048, 4096, 8192, 12288, 16384, 24576, 32768)
OK_WORD = "Reply with the single word OK."
PLAN_TOOLS = ("web_search", "web_fetch")
PLAN_TASK = "Task from CJ: Find the latest stable Python release and cite the page you read."
# reasoning models (gpt-oss) think before every answer: a 16-token budget read as "no answer" (CONFIRMED 2026-11-18)
CHECK_TOKENS, PLAN_TOKENS = 512, 1536


class ModelRefused(ValueError):
    def __init__(self, code, detail=""):
        super().__init__(code)
        self.code, self.detail = code, detail


def _now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def _cj(actor):
    if actor not in control.CJ_ACTORS:
        raise ModelRefused("not_cj", "Only CJ adds, removes or switches local models.")


def _get(conn, key):
    row = conn.execute("SELECT value FROM engine_state WHERE key = ?", (key,)).fetchone()
    return row[0] if row else None


def _put(conn, key, value):
    conn.execute("INSERT INTO engine_state (key, value, ts) VALUES (?, ?, datetime('now')) ON CONFLICT(key) DO UPDATE "
                 "SET value = excluded.value, ts = excluded.ts", (key, value))


def _name(name):
    from .brain import MODEL_NAME
    if not isinstance(name, str) or not MODEL_NAME.match(name):
        raise ModelRefused("bad_model", "That is not an Ollama model name.")
    return name


def entries(conn):
    try:
        rows = json.loads(_get(conn, LIST_KEY) or "[]")
    except (ValueError, TypeError):
        return []
    return [r for r in rows if isinstance(r, dict) and isinstance(r.get("name"), str)] if isinstance(rows, list) else []


def entry(conn, name):
    return next((r for r in entries(conn) if r["name"] == name), None)


def _write(conn, rows):
    _put(conn, LIST_KEY, json.dumps(rows, sort_keys=True))


def _update(conn, name, **fields):
    rows = entries(conn)
    for r in rows:
        if r["name"] == name:
            r.update(fields)
    _write(conn, rows)


def seed(conn, installed):
    """First run only (no list yet): the seed models Ollama has installed are added with the digest they have now
    (added_by "seed"). `installed` is {name: digest}. Never re-seeds, never pulls."""
    if _get(conn, LIST_KEY) is not None:
        return False
    rows = [{"name": n, "digest": installed[n], "approved_digest": installed[n], "added_by": "seed", "added_at": _now(),
             "fit": None, "ctx": None, "test": None} for n in SEED if installed.get(n)]
    _write(conn, rows)
    return True


def state(row, installed):
    """"ok", "changed" (digest differs from the approved one) or "missing" (not installed)."""
    now = (installed or {}).get(row["name"])
    if not now:
        return "missing"
    return "ok" if now == row.get("approved_digest") else "changed"


def models_dir():
    return os.environ.get("OLLAMA_MODELS") or os.path.join(os.path.expanduser("~"), ".ollama", "models")


def _free_bytes(path):
    probe = path
    while probe and not os.path.exists(probe):
        probe = os.path.dirname(probe)
    return shutil.disk_usage(probe or os.path.expanduser("~")).free


def add(conn, log, name, actor, api, free_bytes=None):
    """CJ adds a model: free disk space is checked, `ollama pull` runs, the digest is recorded, it joins the list."""
    _cj(actor)
    name = _name(name)
    if entry(conn, name):
        raise ModelRefused("already_added", "That model is already on the list.")
    free = _free_bytes(models_dir()) if free_bytes is None else free_bytes
    if free < MIN_FREE_BYTES:
        raise ModelRefused("no_space", "Not enough free disk space for a new model (%d GB free, %d GB needed)." % (
            free // 1024 ** 3, MIN_FREE_BYTES // 1024 ** 3))
    _put(conn, PULL_KEY, json.dumps({"name": name, "state": "pulling", "why": "", "at": _now()}))
    try:
        api.pull(name)
        digest = api.tags().get(name)
    except Exception as ex:
        _put(conn, PULL_KEY, json.dumps({"name": name, "state": "failed", "why": getattr(ex, "category", "error"),
                                          "at": _now()}))
        raise ModelRefused("pull_failed", "Ollama could not download that model.") from None
    if not digest:
        _put(conn, PULL_KEY, json.dumps({"name": name, "state": "failed", "why": "no_digest", "at": _now()}))
        raise ModelRefused("pull_failed", "Ollama did not report the model after the download.")
    rows = entries(conn)
    rows.append({"name": name, "digest": digest, "approved_digest": digest, "added_by": actor, "added_at": _now(),
                 "fit": None, "ctx": None, "test": None})
    _write(conn, rows)
    _put(conn, PULL_KEY, json.dumps({"name": name, "state": "done", "why": "", "at": _now()}))
    log.write("setting", "jarvis", actor, code="local_model_added", detail="%s,digest=%s" % (name, digest[:19]))
    return digest


def remove(conn, log, name, actor, api=None, delete_files=False):
    """CJ takes a model off the switch list; Ollama's files are deleted only when CJ also asked (delete_files)."""
    from . import brain
    _cj(actor)
    name = _name(name)
    if name == FALLBACK:
        raise ModelRefused("fallback", "qwen3:8b is the fallback and stays on the list.")
    if not entry(conn, name):
        raise ModelRefused("unknown_model", "That model is not on the list.")
    if brain.local_model(conn) == name or brain.routine_model(conn) == name:
        raise ModelRefused("selected", "Switch to another model first.")
    if delete_files:
        if api is None:
            raise ModelRefused("no_api")
        api.delete(name)
    _write(conn, [r for r in entries(conn) if r["name"] != name])
    log.write("setting", "jarvis", actor, code="local_model_removed",
              detail="%s,files=%s" % (name, "deleted" if delete_files else "kept"))
    return True


def reapprove(conn, log, name, actor, installed):
    """CJ accepts a model's new digest (after an `ollama pull` changed it)."""
    _cj(actor)
    row = entry(conn, _name(name))
    if row is None:
        raise ModelRefused("unknown_model", "That model is not on the list.")
    now = (installed or {}).get(name)
    if not now:
        raise ModelRefused("missing", "Ollama does not have that model installed.")
    _update(conn, name, digest=now, approved_digest=now)
    log.write("setting", "jarvis", actor, code="local_model_reapproved",
              detail="%s,from=%s,to=%s" % (name, (row.get("approved_digest") or "")[:15], now[:15]))
    return now


def selectable(conn, name, installed):
    row = entry(conn, name)
    return row is not None and state(row, installed) == "ok"


def context(conn, name):
    """The measured Jarvis context for this model (stays 100% on GPU), or None (Ollama's default)."""
    row = entry(conn, name)
    ctx = (row or {}).get("ctx") or {}
    n = ctx.get("num_ctx") if isinstance(ctx, dict) else None
    return n if isinstance(n, int) and not isinstance(n, bool) and n > 0 else None


def effective(conn, chosen, installed):
    """The model a local call uses: `chosen` while it is on the list and its digest still matches (a chosen model not
    managed here, from before v1.1.23, is used as before); otherwise the fallback qwen3:8b. `installed` is the last
    {name: digest} the core saw (None = not known: the choice stands)."""
    if not chosen or installed is None:
        return chosen
    row = entry(conn, chosen)
    if row is None:
        return chosen if chosen in installed else (FALLBACK if FALLBACK in installed else chosen)
    return chosen if state(row, installed) == "ok" else FALLBACK


def _keep_alive(conn):
    """v1.1.25 item 3: a manager load (Test, switch) keeps the model loaded as CJ's brain setting says: "host" (the
    default) sends none, so Ollama's own OLLAMA_KEEP_ALIVE (24h on CJ's PC) applies. "off" would unload before the
    GPU fit is read, so that one load stays 5 minutes (as re-check fit does)."""
    from . import brain, ollama
    value = ollama.KEEP_ALIVE.get(brain.keep_alive(conn))
    return "5m" if value == 0 else value


def _answers(api, name, num_ctx=None, keep_alive=None):
    try:
        return "OK" in (api.generate(name, OK_WORD, num_ctx=num_ctx, keep_alive=keep_alive,
                                     num_predict=CHECK_TOKENS) or "").upper()
    except Exception:
        return False


def switch(conn, log, name, actor, api, installed):
    """CJ switches the local model for chat and the agents' local lane: load the new one, confirm it answers, unload
    the old one. If it fails to load or answer, nothing changes and the reason is given."""
    from . import brain
    _cj(actor)
    name = _name(name)
    if not selectable(conn, name, installed):
        row = entry(conn, name)
        why = "not on the list" if row is None else state(row, installed)
        raise ModelRefused("not_selectable", "%s cannot be selected (%s)." % (name, why))
    old = brain.routine_model(conn) or brain.local_model(conn)
    if not _answers(api, name, context(conn, name), _keep_alive(conn)):
        raise ModelRefused("no_answer", "%s did not load or answer; Jarvis stays on %s." % (name, old or "the current model"))
    brain._put(conn, brain.MODEL_KEY, name)
    brain._put(conn, brain.ROUTINE_KEY, None)
    if old and old != name:
        try:
            api.generate(old, "", keep_alive=0, num_predict=1)
        except Exception:
            pass  # unloading is best effort; Ollama frees it on its own timer
    # the action-log label alphabet is [A-Za-z0-9_.:,=-], at most 80 characters
    log.write("setting", "jarvis", actor, code="local_model_switch", detail="old=%s,od=%s,new=%s,nd=%s" % (
        (old or "config")[:20], ((installed or {}).get(old) or "")[:13], name[:20],
        ((installed or {}).get(name) or "")[:13]))
    return name


def gpu_fit(ps_row):
    """(percent on GPU, plain text) from one `ollama ps` row."""
    size, vram = ps_row.get("size") or 0, ps_row.get("size_vram") or 0
    if size <= 0:
        return None, "not loaded"
    pct = round(100.0 * vram / size)
    if pct >= 100:
        return 100, "100% GPU"
    return pct, "%d%% CPU overflow: part of this model runs on the processor, so answers are slower" % (100 - pct)


def test(conn, log, name, actor, api):
    """CJ's Test button: loads the model at its stored context, reads the GPU fit, checks it answers and writes one
    valid Jarvis PLAN line. Informational only: it never blocks a selection."""
    from . import planner, task_record as tr
    _cj(actor)
    if entry(conn, _name(name)) is None:
        raise ModelRefused("unknown_model", "That model is not on the list.")
    ctx = context(conn, name)
    keep = _keep_alive(conn)
    answers = _answers(api, name, ctx, keep)
    plan_ok, why = False, ""
    try:
        text = api.generate(name, PLAN_TASK, system=planner.plan_system(set(PLAN_TOOLS)), num_ctx=ctx,
                            keep_alive=keep, num_predict=PLAN_TOKENS)
        tr.parse_plan(text, set(PLAN_TOOLS), 10)
        plan_ok = True
    except tr.PlanRefused as ex:
        why = ex.code
    except Exception as ex:
        why = getattr(ex, "category", "error")
    row = (api.ps() or {}).get(name) or {}
    pct, text = gpu_fit(row)
    result = {"answers": answers, "plan_ok": plan_ok, "plan_why": why, "gpu_pct": pct, "fit": text,
              "num_ctx": ctx, "at": _now()}
    _update(conn, name, test=result, fit={"gpu_pct": pct, "text": text, "at": result["at"]})
    log.write("setting", "jarvis", actor, code="local_model_tested", detail="%s,answers=%s,plan=%s,gpu=%s" % (
        name[:30], answers, plan_ok, pct))
    return result


def recheck_fit(conn, log, name, actor, api):
    """CJ's "re-check fit" button: the largest context in CTX_STEPS that keeps the whole model on the GPU of THIS card
    (Ollama running one request at a time), stored for the model. Re-run after a graphics card change."""
    _cj(actor)
    if entry(conn, _name(name)) is None:
        raise ModelRefused("unknown_model", "That model is not on the list.")
    best, seen = None, []
    for n in CTX_STEPS:
        try:
            api.generate(name, "", num_ctx=n, keep_alive="5m", num_predict=1)
            row = (api.ps() or {}).get(name) or {}
        except Exception:
            break
        pct, _ = gpu_fit(row)
        seen.append({"num_ctx": n, "gpu_pct": pct})
        if pct != 100:
            break
        best = n
    _update(conn, name, ctx={"num_ctx": best, "steps": seen, "at": _now()})
    log.write("setting", "jarvis", actor, code="local_model_fit", detail="%s,num_ctx=%s" % (name[:40], best))
    return best


def listing(conn, installed):
    """What the dashboard and `jarvis brain models` show (names, digests, states and numbers only)."""
    from . import brain
    chosen = brain.routine_model(conn) or brain.local_model(conn)
    out = []
    for r in entries(conn):
        out.append({"name": r["name"], "digest": (r.get("approved_digest") or "")[:12],
                    "state": state(r, installed or {}), "selected": r["name"] == chosen,
                    "fallback": r["name"] == FALLBACK, "fit": r.get("fit"), "ctx": r.get("ctx"), "test": r.get("test")})
    try:
        pull = json.loads(_get(conn, PULL_KEY) or "null")
    except ValueError:
        pull = None
    return {"models": out, "selected": chosen, "effective": effective(conn, chosen, installed),
            "fallback": FALLBACK, "pull": pull}
