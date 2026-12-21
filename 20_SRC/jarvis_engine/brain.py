"""The AI brain selector (D38): which kind of model may answer, globally and per lane.

Modes: auto (the lane's chain, in order: local -> free cloud -> Claude), local, free, claude (a
FORCED kind: only providers of that kind are tried; there is never a fall back to another kind, and
a forced call that fails raises one WARN), and off (every call refused before any provider).
A lane's own mode, when CJ set one, wins over the global mode. D106 (CJ, 2026-11-14): sensitive work
may use free cloud too (before D106 "free" on a sensitive call was refused, D8). Paid cloud stays
refused (D25 #4). In auto mode a capped cloud provider on sensitive work passes to the next in line.

Runtime settings, not committed config (Jarvis never edits its config, D23), in the guarded DB's
engine_state:
- "brain:mode" and "brain:mode:<lane>": the modes (absent = auto / inherit);
- "brain:local_model": CJ's pick among the models Ollama really has (absent = the config's model);
- v1.1.23 (D121): Claude's daily cap is the subscription lane cap "brain:sub_cap:claude"
  (subscription_lanes; absent = 0, off; only CJ sets it); the old "brain:claude_cap" key is no longer read;
- "brain:models": the core's last answer from Ollama's model list (models_job), as JSON.
A109-01, the local model's own settings (absent = the default):
- "brain:think:<model>" "on": let that model think (default off: every call sends think false);
- "brain:think_budget": the thinking budget, added to the answer's as one combined reply budget (D50;
  default 4096);
- "brain:keep_alive": keep the local model loaded: host (default, v1.1.23: no keep_alive is sent, so the
  Ollama host's own OLLAMA_KEEP_ALIVE applies) / off / 30m / 4h / always;
- "brain:chat_turns": how many recent messages Jarvis Chat sends (default 10);
- "brain:routine_model": the local model agents use (absent = the chat's model);
- "brain:keep_thinking" "on": keep the thinking text (default off: it is never stored or logged);
- "brain:last_speed": the wrapper's note of the last local reply's speed (Health shows it).
Only CJ changes them (cj_cli or cj_gui), each change one "setting brain" action-log row. An unknown
stored mode counts as off (fail closed). The local switch itself (local.py, D34) is unchanged: even
"local" runs nothing until CJ switches local AI on.
"""
import datetime as dt
import json
import re

from . import control

# v1.1.31 (D142 built; D144 / D145): claude_first = the Claude subscription lane, then the built-in Groq (public work,
# never mail), then local; it falls back on refusal, cap, timeout or error like Auto and never alerts as forced
MODES = ("auto", "claude_first", "local", "free", "claude", "off")
LABELS = {"auto": "Auto", "claude_first": "Claude first (then Groq, then local)", "local": "Local only",
          "free": "Free cloud only", "claude": "Claude only", "off": "Off"}
FORCED_KIND = {"local": "local", "free": "free_cloud", "claude": "claude"}
GLOBAL_KEY = "brain:mode"
LANE_PREFIX = "brain:mode:"
MODEL_KEY = "brain:local_model"
CAP_KEY = "brain:claude_cap"
MODELS_KEY = "brain:models"
DEFAULT_CLAUDE_CAP = 0  # v1.1.23 (D121): off until CJ sets a cap (was 20, D38)
MAX_CLAUDE_CAP = 500
MAX_MODELS = 200
MODEL_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/+-]{0,127}$")
# A109-01: budgets (tokens). Thinking off keeps the answer budgets; D50: thinking on adds its budget to
# the answer's as ONE combined reply budget (Ollama's single limit), shared by thinking and answer.
CHAT_MAX_TOKENS, AGENT_MAX_TOKENS = 800, 1024
CLOUD_MAX_TOKENS, LOCAL_MAX_TOKENS = 4096, 8192  # an agent's ceiling: local is free, so it may go higher
THINK_PREFIX, THINK_BUDGET_KEY, KEEP_ALIVE_KEY = "brain:think:", "brain:think_budget", "brain:keep_alive"
CHAT_TURNS_KEY, ROUTINE_KEY, KEEP_THINKING_KEY, SPEED_KEY = ("brain:chat_turns", "brain:routine_model",
                                                             "brain:keep_thinking", "brain:last_speed")
DEFAULT_THINK_BUDGET, THINK_BUDGET_RANGE = 4096, (256, 16384)
# v1.1.23 item 2a: the default follows the host setting (OLLAMA_KEEP_ALIVE, 24h on CJ's PC) instead of 30 minutes
DEFAULT_KEEP_ALIVE, KEEP_ALIVE_CHOICES = "host", ("host", "off", "30m", "4h", "always")
KEEP_ALIVE_LABELS = {"host": "This PC's Ollama setting (the default: Jarvis sends no keep-alive, so Ollama's own "
                             "OLLAMA_KEEP_ALIVE decides how long the model stays loaded)",
                     "off": "Off: unload right after each answer (frees the graphics card at once; every answer "
                            "waits for the model to load again)",
                     "30m": "30 minutes (quick answers while you work; the graphics card memory is "
                            "freed after 30 quiet minutes)",
                     "4h": "4 hours (quick all day; holds the graphics card memory longer)",
                     "always": "Always (fastest; the model keeps its graphics card memory until Ollama stops, so "
                               "games or other AI tools get less)"}
DEFAULT_CHAT_TURNS, CHAT_TURNS_RANGE = 10, (2, 50)


class BrainRefused(ValueError):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def _get(conn, key):
    row = conn.execute("SELECT value FROM engine_state WHERE key = ?", (key,)).fetchone()
    return row[0] if row else None


def _put(conn, key, value):
    if value is None:
        conn.execute("DELETE FROM engine_state WHERE key = ?", (key,))
        return
    conn.execute("INSERT INTO engine_state (key, value, ts) VALUES (?, ?, datetime('now')) ON CONFLICT(key) DO UPDATE "
                 "SET value = excluded.value, ts = excluded.ts", (key, value))


def _cj(actor):
    if actor not in control.CJ_ACTORS:
        raise control.ControlRefused("not_cj")


# ---------------------------------------------------------------- reads
def stored_mode(conn, lane=None):
    """The mode stored for the lane (lane=None: the global one), or None when none is set."""
    v = _get(conn, LANE_PREFIX + lane if lane else GLOBAL_KEY)
    if v is None:
        return None
    return v if v in MODES else "off"  # fail closed on a value Jarvis never writes


def mode(conn, lane=None):
    """The mode that applies to a call on `lane`: the lane's own, else the global, else auto.
    Unreadable counts as off (fail closed)."""
    try:
        if lane:
            own = stored_mode(conn, lane)
            if own is not None:
                return own
        return stored_mode(conn) or "auto"
    except Exception:
        return "off"


def local_model(conn):
    """CJ's chosen local model, or None (then the config's model is used)."""
    try:
        v = _get(conn, MODEL_KEY)
    except Exception:
        return None
    return v if isinstance(v, str) and MODEL_NAME.match(v) else None


def claude_cap(conn, default=DEFAULT_CLAUDE_CAP):
    """Claude's attempts per day: CJ's runtime subscription lane cap (v1.1.23, D121), 0 when unset. `default`
    is kept for old callers and no longer used: the config's cap_per_day never switches the lane on."""
    from . import subscription_lanes
    return subscription_lanes.cap(conn, "claude")


def codex_cap(conn):
    from . import subscription_lanes
    return subscription_lanes.cap(conn, "codex")


def models(conn):
    """The core's last look at Ollama: {"ok", "models", "why", "at"}; never seen = ok False."""
    try:
        raw = _get(conn, MODELS_KEY)
        data = json.loads(raw) if raw else None
    except Exception:
        data = None
    if not isinstance(data, dict):
        return {"ok": False, "models": [], "why": "not_checked", "at": None}
    names = [m for m in data.get("models") or [] if isinstance(m, str) and MODEL_NAME.match(m)][:MAX_MODELS]
    return {"ok": bool(data.get("ok")), "models": names, "why": data.get("why") if isinstance(data.get("why"), str) else "",
            "at": data.get("at") if isinstance(data.get("at"), str) else None}


def _int_setting(conn, key, default, lo, hi):
    try:
        v = _get(conn, key)
        n = default if v is None else int(v)
    except Exception:
        return default
    return n if lo <= n <= hi else default


def thinks(conn, model):
    """A109-01: may this local model think? Off unless CJ turned it on (unreadable = off)."""
    try:
        return isinstance(model, str) and _get(conn, THINK_PREFIX + model) == "on"
    except Exception:
        return False


def think_budget(conn):
    return _int_setting(conn, THINK_BUDGET_KEY, DEFAULT_THINK_BUDGET, *THINK_BUDGET_RANGE)


def keep_alive(conn):
    """The Settings choice (off / 30m / 4h / always); anything else is the default."""
    try:
        v = _get(conn, KEEP_ALIVE_KEY)
    except Exception:
        v = None
    return v if v in KEEP_ALIVE_CHOICES else DEFAULT_KEEP_ALIVE


def chat_turns(conn):
    return _int_setting(conn, CHAT_TURNS_KEY, DEFAULT_CHAT_TURNS, *CHAT_TURNS_RANGE)


def routine_model(conn):
    """The local model agents use, or None (then the chat's model)."""
    try:
        v = _get(conn, ROUTINE_KEY)
    except Exception:
        return None
    return v if isinstance(v, str) and MODEL_NAME.match(v) else None


def keep_thinking(conn):
    try:
        return _get(conn, KEEP_THINKING_KEY) == "on"
    except Exception:
        return False


def note_speed(conn, model, stats):
    """The wrapper's note of the last local reply's speed (numbers only)."""
    if not isinstance(stats, dict):
        return
    _put(conn, SPEED_KEY, json.dumps({"model": model, "tokens_per_s": stats.get("tokens_per_s"),
                                      "load_ms": stats.get("load_ms"), "tokens": stats.get("tokens"),
                                      "at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}))


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def last_speed(conn):
    try:
        d = json.loads(_get(conn, SPEED_KEY) or "null")
    except Exception:
        return None
    if not isinstance(d, dict):
        return None
    return {"model": d["model"] if isinstance(d.get("model"), str) and MODEL_NAME.match(d["model"]) else None,
            "tokens_per_s": _num(d.get("tokens_per_s")), "load_ms": _num(d.get("load_ms")), "tokens": _num(d.get("tokens")),
            "at": d.get("at") if isinstance(d.get("at"), str) else None}


def local_options(conn):
    """A109-01: the local model settings as the Settings panel and the CLI show them."""
    seen = models(conn)["models"]
    return {"think": {m: True for m in seen if thinks(conn, m)}, "think_budget": think_budget(conn),
            "think_budget_range": list(THINK_BUDGET_RANGE), "keep_alive": keep_alive(conn),
            "keep_alive_choices": [{"value": k, "label": KEEP_ALIVE_LABELS[k]} for k in KEEP_ALIVE_CHOICES],
            "chat_turns": chat_turns(conn), "chat_turns_range": list(CHAT_TURNS_RANGE),
            "routine_model": routine_model(conn), "keep_thinking": keep_thinking(conn),
            "budgets": {"chat": CHAT_MAX_TOKENS, "agent_default": AGENT_MAX_TOKENS, "agent_local_max": LOCAL_MAX_TOKENS,
                        "agent_cloud_max": CLOUD_MAX_TOKENS},
            "last_speed": last_speed(conn)}


# ---------------------------------------------------------------- CJ's changes
def set_preset(conn,log,preset,model,actor):
    _cj(actor)
    if preset not in ('fast','thorough'):raise BrainRefused('bad_value')
    conn.execute('SAVEPOINT brain_preset')
    try:
        set_local_option(conn,log,'think',preset=='thorough',actor,model=model)
        if preset=='thorough':set_local_option(conn,log,'think_budget',4096,actor)
        conn.execute('RELEASE brain_preset')
    except BaseException:
        conn.execute('ROLLBACK TO brain_preset');conn.execute('RELEASE brain_preset');raise


def set_local_option(conn, log, name, value, actor, model=None):
    """A109-01: CJ changes one local model setting (each change one "setting brain" row).
    name: think (with model; true/false), think_budget, keep_alive, chat_turns, routine_model
    (an installed model or None), keep_thinking (true/false)."""
    _cj(actor)
    if name == "think":
        if not isinstance(model, str) or not MODEL_NAME.match(model) or not isinstance(value, bool):
            raise BrainRefused("bad_value")
        _put(conn, THINK_PREFIX + model, "on" if value else None)
        detail = "think:%s=%s" % (model, "on" if value else "off")
    elif name in ("think_budget", "chat_turns"):
        lo, hi = THINK_BUDGET_RANGE if name == "think_budget" else CHAT_TURNS_RANGE
        if not isinstance(value, int) or isinstance(value, bool) or not lo <= value <= hi:
            raise BrainRefused("bad_" + name)
        _put(conn, THINK_BUDGET_KEY if name == "think_budget" else CHAT_TURNS_KEY, str(value))
        detail = "%s=%d" % (name, value)
    elif name == "keep_alive":
        if value not in KEEP_ALIVE_CHOICES:
            raise BrainRefused("bad_value")
        _put(conn, KEEP_ALIVE_KEY, value)
        detail = "keep_alive=%s" % value
    elif name == "routine_model":
        if value is not None:
            if not isinstance(value, str) or not MODEL_NAME.match(value):
                raise BrainRefused("bad_model")
            if value not in models(conn)["models"]:
                raise BrainRefused("not_installed")
            _selectable_check(conn, value)
        _put(conn, ROUTINE_KEY, value)
        detail = "routine_model=%s" % (value or "chat")
    elif name == "keep_thinking":
        if not isinstance(value, bool):
            raise BrainRefused("bad_value")
        _put(conn, KEEP_THINKING_KEY, "on" if value else None)
        detail = "keep_thinking=%s" % ("on" if value else "off")
    else:
        raise BrainRefused("bad_value")
    log.write("setting", "jarvis", actor, code="brain", detail=detail)
    return value


def set_mode(conn, log, new_mode, actor, lane=None, lanes=()):
    """CJ sets the global mode, or a lane's own ("inherit" clears the lane's)."""
    _cj(actor)
    if lane is not None and lane not in lanes:
        raise BrainRefused("unknown_lane")
    if new_mode not in MODES and not (lane is not None and new_mode == "inherit"):
        raise BrainRefused("bad_mode")
    _put(conn, LANE_PREFIX + lane if lane else GLOBAL_KEY, None if new_mode == "inherit" else new_mode)
    log.write("setting", "jarvis", actor, code="brain", detail="%s=%s" % ("lane:" + lane if lane else "global", new_mode))
    return new_mode


def set_local_model(conn, log, name, actor):
    """CJ picks one of the models Ollama reported as installed (or None for the config's)."""
    _cj(actor)
    if name is not None:
        if not isinstance(name, str) or not MODEL_NAME.match(name):
            raise BrainRefused("bad_model")
        if name not in models(conn)["models"]:
            raise BrainRefused("not_installed")
        _selectable_check(conn, name)
    _put(conn, MODEL_KEY, name)
    log.write("setting", "jarvis", actor, code="brain", detail="local_model=%s" % (name or "config"))
    return name


def set_claude_cap(conn, log, n, actor, lane="claude"):
    """v1.1.23 (D121): CJ's daily cap for a subscription lane (claude or codex), 0 = off."""
    from . import subscription_lanes
    _cj(actor)
    if not isinstance(n, int) or isinstance(n, bool) or not 0 <= n <= MAX_CLAUDE_CAP:
        raise BrainRefused("bad_cap")
    return subscription_lanes.set_cap(conn, log, lane, n, actor)


def set_lane_exe(conn, log, lane, path, actor):
    """v1.1.23 (D121): CJ's full path to claude.exe / codex.exe for that subscription lane."""
    from . import subscription_lanes
    _cj(actor)
    try:
        return subscription_lanes.set_exe(conn, log, lane, path, actor)
    except ValueError:
        raise BrainRefused("bad_exe") from None


def record_models(conn, ok, names, why="", digests=None):
    """The core's models_job writes what Ollama answered (or why it could not ask). v1.1.23 (D122): with the
    digest of each installed model when the lister gave them, which the local model manager pins against."""
    clean = sorted({n for n in names or () if isinstance(n, str) and MODEL_NAME.match(n)})[:MAX_MODELS]
    row = {"ok": bool(ok), "models": clean, "why": why or "",
           "at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}
    if isinstance(digests, dict):
        row["digests"] = {n: d for n, d in digests.items() if n in clean and isinstance(d, str)}
    _put(conn, MODELS_KEY, json.dumps(row))


def installed(conn):
    """v1.1.23 (D122): {name: digest} from the core's last look at Ollama, or None when no digests are known."""
    try:
        data = json.loads(_get(conn, MODELS_KEY) or "null")
    except Exception:
        return None
    d = data.get("digests") if isinstance(data, dict) and data.get("ok") else None
    return dict(d) if isinstance(d, dict) else None


def _selectable_check(conn, name):
    """v1.1.23 (D122): once the switch list exists, only a listed model whose digest still matches may be chosen."""
    from . import local_models
    if not local_models.entries(conn):
        return
    if not local_models.selectable(conn, name, installed(conn) or {}):
        raise BrainRefused("not_selectable")


# ---------------------------------------------------------------- the wrapper's rule
def apply(mode_now, providers, data_class, allowed):
    """(kept providers, refusal or None) for one call. `allowed(kind, cls)` is lanes.allowed.
    off -> ([], "refused_brain_off"); forced free on a class free cloud may not serve ->
    ([], "refused_forced_class"); forced -> only that kind, in chain order; auto -> unchanged."""
    if mode_now == "off" or mode_now not in MODES:
        return [], "refused_brain_off"
    if mode_now == "claude_first":
        return claude_first(providers, data_class, allowed), None
    kind = FORCED_KIND.get(mode_now)
    if kind is None:
        return list(providers), None
    if not allowed(kind, data_class):
        return [], "refused_forced_class"
    return [p for p in providers if p.cfg.kind == kind], None


def claude_first(providers, data_class, allowed):
    """v1.1.31 (D144 / D145): the Claude-first chain from a call's candidates: the built-in Claude subscription lane,
    then the built-in Groq where the data class allows free cloud, then the local model(s). Codex, Cerebras,
    OpenRouter and every runtime (API-key) provider are left out (the wrapper logs them refused_disabled)."""
    from . import lanes

    def builtin(p):
        return not getattr(p.cfg, "runtime", False)
    first = [p for p in providers if builtin(p) and p.cfg.kind == "claude"]
    groq = [p for p in providers if builtin(p) and p.cfg.kind == "free_cloud" and lanes.private_research_ok(p.cfg)
            and allowed("free_cloud", data_class)]
    local_ = [p for p in providers if p.cfg.kind == "local"]
    return first + groq + local_


def effective_chains(cfg, conn, agents_info=None):
    """v1.1.31 (D144 / D145): the provider order each job uses, from the configuration and CJ's settings: chat, each
    agent's planner (agents_info {name: {"model", "data_class", "mail"}}), research public / private / private with
    mail, the spam judge and the research support check. Each item {"job", "lane", "mode", "chain", "notes"}. It shows
    the configured order (a provider may still refuse at the call: its cap, key, switch or the privacy check).
    Labels only."""
    from . import lanes as lanes_mod

    class _P:
        def __init__(self, pc):
            self.cfg = pc

    def order(lane_id, mode_now, mail=False, private=False):
        lane = cfg.lanes.get(lane_id)
        if lane is None:
            return None
        provs = [cfg.providers[p] for p in lane.chain if p in cfg.providers]
        provs = [p for p in provs if lanes_mod.allowed(p.kind, lane.data_class)]
        if private:
            route = lanes_mod.private_research_chain(cfg, mail=mail)
            provs = sorted([p for p in provs if p.id in route], key=lambda p: route.index(p.id))
        if mail:
            provs = [p for p in provs if lanes_mod.mail_ok(p)]
        kept, refusal = apply(mode_now, [_P(p) for p in provs], lane.data_class, lanes_mod.allowed)
        return [] if refusal else [p.cfg.id for p in kept]

    notes = []
    if claude_cap(conn, config_claude_cap(cfg)) <= 0:
        notes.append("Claude's daily limit is 0, so the Claude lane is off and the next in line answers.")
    out = []

    def add(job, lane_id, mode_now, **kw):
        chain = order(lane_id, mode_now, **kw)
        if chain is not None:
            out.append({"job": job, "lane": lane_id, "mode": mode_now, "chain": chain, "notes": list(notes)})

    add("chat", "chat", mode(conn, "chat"))
    info = agents_info or {}
    for name in sorted(info):
        a = info[name] or {}
        lane_id = "agents_public" if a.get("data_class") == "public" else "agents"
        m = a.get("model") if a.get("model") not in (None, "auto") else mode(conn, lane_id)
        add("planner: " + name, lane_id, m, mail=bool(a.get("mail")))
    rh = info.get("research-helper") or {}
    rmode = rh.get("model") if rh.get("model") not in (None, "auto") else mode(conn, "agents_public")
    add("research (public)", "agents_public", rmode)
    add("research (private)", "agents_public", rmode, private=True)
    add("research (private, mail)", "agents_public", rmode, private=True, mail=True)
    add("spam judge", "agents", "local", mail=True)
    add("research support check", "agents_public", "local")
    return out


def forced_failure_text(mode_now, reason):
    """The alert's detail for a forced call that failed (labels only, never a prompt or reply)."""
    return "mode=%s,reason=%s" % (mode_now, reason)


# ---------------------------------------------------------------- the core's model list
def models_job(store, lister, local_on):
    """Ask Ollama which models are installed, through `lister` (production wires the loopback GET;
    tests inject a fake) and only while CJ's local switch is on. Never raises."""
    try:
        with store.connect() as conn:
            if not local_on(conn):
                record_models(conn, False, [], "local_off")
                return "local_off"
        digests = None
        try:
            names = lister()
            ok, why = True, ""
            if isinstance(names, dict):  # v1.1.23 (D122): {name: digest}
                digests, names = dict(names), list(names)
        except Exception as ex:
            names, ok, why = [], False, getattr(ex, "category", None) or "not_answering"
        with store.connect() as conn:
            record_models(conn, ok, names, why, digests=digests)
            if digests:
                from . import local_models
                local_models.seed(conn, digests)  # first run only: the seed models present, at today's digest
        return "ok" if ok else why
    except Exception:
        return "unreadable"


# ---------------------------------------------------------------- what the dashboard shows
WHY = {"local_off": "Local AI is switched off. Turn it on in Settings first.",
       "not_checked": "Jarvis has not asked Ollama yet (it asks about once a minute while local AI is on).",
       "not_answering": "Ollama is not answering on this PC (127.0.0.1:11434). Start Ollama, then wait a minute.",
       "network_error": "Ollama is not answering on this PC (127.0.0.1:11434). Start Ollama, then wait a minute.",
       "timeout": "Ollama did not answer in time on this PC.",
       "bad_response": "Ollama answered in a way Jarvis did not understand.",
       "no_models": "Ollama has no models installed yet. Pull one (for example: ollama pull qwen3:8b), then wait a minute.",
       "no_free_keys": "No free cloud service has a key stored yet, so this cannot work. Kept in the chain, unused.",
       "free_off": "The free cloud services are switched off in Jarvis's settings file.",
       "claude_off": "Claude is switched off in Jarvis's settings file.",
       "claude_cap_zero": "Claude's daily limit is 0."}


def options(cfg, conn, local_on, key_present):
    """The selector's five choices, each {"mode", "label", "ok", "why"}: why is a plain reason when
    the choice cannot work right now (the page greys it out)."""
    seen = models(conn)
    if not local_on:
        local_why = WHY["local_off"]
    elif not seen["ok"]:
        local_why = WHY.get(seen["why"], WHY["not_answering"])
    elif not seen["models"]:
        local_why = WHY["no_models"]
    else:
        local_why = ""
    free = [p for p in cfg.providers.values() if p.kind == "free_cloud"]
    if not any(p.enabled for p in free):
        free_why = WHY["free_off"]
    elif not any(p.enabled and _safe(key_present, p.id) for p in free):
        free_why = WHY["no_free_keys"]
    else:
        free_why = ""
    claude = [p for p in cfg.providers.values() if p.kind == "claude"]
    if not any(p.enabled for p in claude):
        claude_why = WHY["claude_off"]
    elif claude_cap(conn, config_claude_cap(cfg)) <= 0:
        claude_why = WHY["claude_cap_zero"]
    else:
        claude_why = ""
    why = {"auto": "", "claude_first": "", "local": local_why, "free": free_why, "claude": claude_why, "off": ""}
    return [{"mode": m, "label": LABELS[m], "ok": not why[m], "why": why[m]} for m in MODES]


def _local_listing(conn):
    try:
        from . import local_models
        return local_models.listing(conn, installed(conn))
    except Exception:
        return None


def config_claude_cap(cfg):
    return next((p.cap_per_day for p in cfg.providers.values() if p.kind == "claude"), 0)


def _safe(key_present, pid):
    try:
        return bool(key_present(pid))
    except Exception:
        return False


def status(cfg, conn, local_on, key_present):
    """Everything the AI brain node and its Settings panel show. Labels and numbers only."""
    seen = models(conn)
    config_model = next((p.model for p in cfg.providers.values() if p.kind == "local"), None)
    chosen = local_model(conn)
    lanes_out = []
    for lid, lane in sorted(cfg.lanes.items()):
        lanes_out.append({"lane": lid, "data_class": lane.data_class, "enabled": lane.enabled,
                          "cap_per_day": lane.cap_per_day, "own_mode": stored_mode(conn, lid),
                          "mode": mode(conn, lid), "chain": list(lane.chain),
                          "free_refused": lane.data_class != "public"})
    opts = options(cfg, conn, local_on, key_present)
    g = mode(conn)
    ready = next(o for o in opts if o["mode"] == g)
    return {"mode": g, "label": LABELS[g], "options": opts, "lanes": lanes_out, "local_on": bool(local_on),
            "ollama": seen, "local_model": chosen or config_model, "local_model_chosen": chosen,
            "config_model": config_model, "claude_cap": claude_cap(conn, config_claude_cap(cfg)),
            "codex_cap": codex_cap(conn),
            "local_models": _local_listing(conn),
            "state": "off" if g == "off" else ("ready" if ready["ok"] else "blocked"),
            "why": ready["why"], "local_options": local_options(conn)}


# ---------------------------------------------------------------- jarvis brain (the command line)
def add_cli(sub):
    p = sub.add_parser("brain")
    p.add_argument("action", nargs="?", default="show", choices=("show", "mode", "model", "claude-cap", "codex-cap", "lane-exe", "models", "model-add",
                                                                    "model-remove", "model-reapprove", "model-switch",
                                                                    "model-test", "model-fit", "think", "think-budget",
                                                                    "keep-alive", "chat-turns", "routine-model",
                                                                    "keep-thinking"))
    p.add_argument("value", nargs="?", default=None)
    p.add_argument("--lane", default=None)
    p.add_argument("--model", default=None, help="think: which local model (default: the chat's)")
    p.add_argument("--path", default=None, help="lane-exe: the full path to claude.exe or codex.exe")
    p.add_argument("--delete-files", action="store_true", help="model-remove: also delete the model's files from Ollama")


CLI_REFUSED = {"unknown_lane": "there is no lane by that name", "bad_mode": "that is not a brain mode "
                 "(auto, local, free, claude, off; for a lane also inherit)", "bad_model": "that is not a model name",
                 "not_installed": "Ollama did not list that model as installed (see: brain show)",
                 "bad_cap": "the Claude or Codex limit must be a whole number from 0 to 500",
                 "bad_exe": "lane-exe takes claude or codex and --path with the full path to claude.exe or codex.exe",
                 "not_selectable": "that model is not on the local model list, or its digest changed (re-approve it first)",
                 "bad_value": "that value is not allowed (think and keep-thinking: on or off; keep-alive: off, 30m, "
                              "4h, always or host)",
                 "bad_think_budget": "the thinking budget must be a whole number from 256 to 16384",
                 "bad_chat_turns": "chat turns must be a whole number from 2 to 50"}


def _cli_value(action, value):
    """A109-01: the command line's words for one local setting, as set_local_option takes them."""
    if action in ("think", "keep-thinking"):
        if value not in ("on", "off"):
            raise BrainRefused("bad_value")
        return value == "on"
    if action in ("think-budget", "chat-turns"):
        try:
            return int(value)
        except (TypeError, ValueError):
            raise BrainRefused("bad_" + action.replace("-", "_"))
    if action == "routine-model":
        return None if value == "chat" else value
    return value


MODEL_OPS = ("models", "model-add", "model-remove", "model-reapprove", "model-switch", "model-test", "model-fit")


def _model_cli(ctx, conn, log, args, say):
    """v1.1.23 item 3 (D122): CJ's local model manager on the command line (actor cj_cli)."""
    from . import local_models, ollama
    base = next((p.base_url for p in ctx.cfg.providers.values() if p.kind == "local"), None)
    api = ollama.LocalApi(base or "http://127.0.0.1:11434")
    try:
        have = api.tags()
    except Exception:
        have = installed(conn)
    if args.action == "models":
        local_models.seed(conn, have or {})
    elif args.action == "model-add":
        local_models.add(conn, log, args.value, "cj_cli", api)
    elif args.action == "model-remove":
        local_models.remove(conn, log, args.value, "cj_cli", api, delete_files=args.delete_files)
    elif args.action == "model-reapprove":
        local_models.reapprove(conn, log, args.value, "cj_cli", have)
    elif args.action == "model-switch":
        local_models.switch(conn, log, args.value, "cj_cli", api, have)
    elif args.action == "model-test":
        r = local_models.test(conn, log, args.value, "cj_cli", api)
        say("Test %s: answers %s, PLAN line %s%s, %s, context %s" % (
            args.value, "yes" if r["answers"] else "no", "valid" if r["plan_ok"] else "not valid",
            "" if r["plan_ok"] else " (%s)" % r["plan_why"], r["fit"], r["num_ctx"] or "Ollama default"))
    elif args.action == "model-fit":
        n = local_models.recheck_fit(conn, log, args.value, "cj_cli", api)
        say("Largest context that stays 100%% on the GPU for %s: %s" % (args.value, n or "none of the tested sizes"))
    view = local_models.listing(conn, have)
    for m in view["models"]:
        fit = (m.get("fit") or {}).get("text") or "not tested"
        ctxn = (m.get("ctx") or {}).get("num_ctx")
        say("  %s%-14s %-8s digest %s  %s  context %s%s" % ("* " if m["selected"] else "  ", m["name"], m["state"],
                                                          m["digest"], fit, ctxn or "default",
                                                          "  (fallback)" if m["fallback"] else ""))
    say("Local calls use: %s" % (view["effective"] or "the settings file's model"))


def cli_command(ctx, args, say, ok, refused):
    """D38: the AI brain selector. show (default), mode <m> [--lane L], model <name|config>, claude-cap <n>;
    v1.1.23: codex-cap <n>, lane-exe, and the local model manager (models, model-add/remove/reapprove/switch/test/fit)."""
    from . import actionlog, keystore, local as local_mod, local_models
    if args.action in MODEL_OPS:
        with ctx.store().connect() as conn:
            log = actionlog.ActionLog(conn, ctx.tree.nodes())
            try:
                _model_cli(ctx, conn, log, args, say)
            except local_models.ModelRefused as ex:
                say("Refused: %s" % (ex.detail or ex.code))
                return refused
        return ok
    with ctx.store().connect() as conn:
        log = actionlog.ActionLog(conn, ctx.tree.nodes())
        try:
            if args.action == "mode":
                set_mode(conn, log, args.value, "cj_cli", lane=args.lane, lanes=tuple(ctx.cfg.lanes))
            elif args.action == "model":
                set_local_model(conn, log, None if args.value == "config" else args.value, "cj_cli")
            elif args.action in ("claude-cap", "codex-cap"):
                try:
                    n = int(args.value)
                except (TypeError, ValueError):
                    raise BrainRefused("bad_cap")
                set_claude_cap(conn, log, n, "cj_cli", lane=args.action.split("-")[0])
            elif args.action == "lane-exe":
                if args.value not in ("claude", "codex"):
                    raise BrainRefused("bad_exe")
                set_lane_exe(conn, log, args.value, args.path, "cj_cli")
            elif args.action != "show":
                chosen = args.model or local_model(conn) or next(
                    (p.model for p in ctx.cfg.providers.values() if p.kind == "local"), None)
                set_local_option(conn, log, args.action.replace("-", "_"), _cli_value(args.action, args.value), "cj_cli",
                                 model=chosen)
        except BrainRefused as ex:
            say("Refused: %s." % CLI_REFUSED.get(ex.code, "that is not allowed"))
            return refused
        ks = keystore.KeyStore()
        st = status(ctx.cfg, conn, local_mod.on(conn), ks.present)
    say("AI brain: %s%s" % (st["label"], "" if not st["why"] else " (cannot work right now: %s)" % st["why"]))
    for o in st["options"]:
        say("  %-16s %s" % (o["label"], "available" if o["ok"] else "not available: " + o["why"]))
    seen = st["ollama"]
    say("Local model: %s%s" % (st["local_model"], "" if st["local_model_chosen"] else " (from the settings file)"))
    say("Ollama's installed models: %s" % (", ".join(seen["models"]) if seen["ok"] and seen["models"] else
                                                 WHY.get(seen["why"] or "no_models", seen["why"])))
    say("Claude's daily limit: %d (subscription lane; 0 = off)" % st["claude_cap"])
    say("Codex's daily limit: %d (subscription lane; 0 = off)" % st["codex_cap"])
    lo = st["local_options"]
    say("Local thinking: %s (thinking budget %d tokens, added to the answer's as one shared reply budget; chat answers %d, "
        "agents %d by default)"
        % (", ".join(sorted(lo["think"])) + " may think" if lo["think"] else "off for every model", lo["think_budget"],
           lo["budgets"]["chat"], lo["budgets"]["agent_default"]))
    say("Keep the local model loaded: %s" % KEEP_ALIVE_LABELS[lo["keep_alive"]])
    say("Chat sends the last %d messages; agents use %s" % (lo["chat_turns"], lo["routine_model"] or "the chat's model"))
    sp = lo["last_speed"]
    if sp and sp["tokens_per_s"] is not None:
        say("Last local reply: %s tokens/s%s" % (sp["tokens_per_s"], "" if sp["load_ms"] is None else
                                                  ", load %d ms" % sp["load_ms"]))
    for ln in st["lanes"]:
        say("  lane %s (%s, %s, limit %d a day): %s%s" % (
            ln["lane"], ln["data_class"], "on" if ln["enabled"] else "off", ln["cap_per_day"], LABELS[ln["mode"]],
            "" if ln["own_mode"] is None else " (its own setting)"))
    return ok
