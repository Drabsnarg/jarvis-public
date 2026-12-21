"""AI Brains & Providers: CJ's runtime provider registry, credential vault and brain-role routing.

Providers CJ adds here (Anthropic Claude, OpenAI, xAI Grok, Google Gemini, OpenRouter, a checked
custom OpenAI-compatible endpoint) live as runtime settings in the guarded DB's engine_state
(never in the committed config, D23). Their API keys go ONLY into Windows Credential Manager
under Jarvis/provider/<entry id>; the DB keeps the provider identity and that opaque reference.
Keys are read by the one wrapper (keystore.read) for one attempt, and by Test Connection for one
bounded request, then dropped: they are never stored elsewhere, logged, or returned to any page.

Role routing: CJ assigns an ordered provider chain per role (general chat, planning, email
classification, drafting, summarization, calendar and tasks, technical, vision, offline
fallback) and decides per role whether content may go to a hosted provider at all. Saving a key
never authorizes sending content anywhere: a hosted non-Anthropic provider serves sensitive
content only when the role's own permission says so, Anthropic follows the existing Claude lane
policy, and local Ollama always remains the offline fallback. Local-only mode and the hosted
master switch cut every hosted provider off at once; so does removing a credential (the wrapper
reads it fresh per attempt). Repeated failures put a provider in a short cooldown.

All execution still goes through the one wrapper (wrapper.call with a role): pause, caps, the
call log, the $0 spend policy and the brain mode apply unchanged. A runtime provider's own daily
budget is enforced atomically in the same reservation step. Enabling a provider CJ pays for is
CJ's explicit spending approval for it (D84): the UI says so next to the key field.
"""
import datetime as dt
import json
import re
import time
import uuid
from dataclasses import dataclass, field

from . import control, secretscan
from .brain import MODEL_NAME

REG_KEY = "providers:registry"
ROLES_KEY = "providers:roles"
LOCAL_ONLY_KEY = "providers:local_only"
HOSTED_KEY = "providers:hosted_enabled"
CHECK_PREFIX = "providers:check:"
FAILS_PREFIX = "providers:fails:"
COOLDOWN_PREFIX = "providers:cooldown:"
MODELS_PREFIX = "providers:models:"

MAX_PROVIDERS = 20
COOLDOWN_AFTER = 3        # consecutive failed attempts
COOLDOWN_S = 600
DEFAULT_TIMEOUT_S = 60.0
TIMEOUT_RANGE = (5.0, 300.0)
DEFAULT_BUDGET = 200      # calls per day per provider
BUDGET_RANGE = (0, 5000)
DEFAULT_MAX_TOKENS = 4096
MAX_TOKENS_RANGE = (256, 32768)
_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._()/-]{0,59}$")

ROLES = ("general_chat", "planning", "email_classification", "drafting", "summarization",
         "calendar_tasks", "technical", "vision", "offline_fallback", "agents")
# The built-in config providers a role may name (set_role accepts exactly these besides saved providers).
# fix round 5: the form's dropdown is built from this, so Claude (CLI) can be picked from the page.
BUILTIN_CHOICES = [["ollama", "Local AI on this PC — Recommended"], ["claude", "Claude (CLI on this PC, your subscription)"]]
ROLE_LABELS = {"general_chat": "General chat", "planning": "Planning and difficult reasoning",
               "email_classification": "Email classification", "drafting": "Email and document drafting",
               "summarization": "Summarization", "calendar_tasks": "Calendar and task assistance",
               "technical": "Technical and coding work", "vision": "Vision (when supported)",
               "offline_fallback": "Offline fallback",
               "agents": "Agents and their tools (D94: capped by the agents lanes' daily limit)"}

BILLING_NOTE = ("Consumer subscriptions and API access are billed separately: an API key here uses "
                "the provider's API billing, whatever subscription you also have. Enabling a provider "
                "you pay for is your spending approval for it.")

# Base URLs are fixed per preset; model names are starting suggestions CJ can change (UNVERIFIED
# until CJ's own Test Connection lists the real ones; a manual model id is always kept as typed).
PRESETS = {
    "anthropic": {"label": "Anthropic Claude", "adapter": "anthropic", "kind": "claude",
                  "base_url": "https://api.anthropic.com", "model": "claude-sonnet-4-5",
                  "docs": "https://docs.claude.com/en/api/overview", "hosted": True},
    "openai": {"label": "OpenAI", "adapter": "openai_compat", "kind": "hosted",
               "base_url": "https://api.openai.com/v1", "model": "gpt-5-mini",
               "docs": "https://platform.openai.com/docs", "hosted": True},
    "xai": {"label": "xAI Grok", "adapter": "openai_compat", "kind": "hosted",
            "base_url": "https://api.x.ai/v1", "model": "grok-4",
            "docs": "https://docs.x.ai", "hosted": True},
    "gemini": {"label": "Google Gemini", "adapter": "openai_compat", "kind": "hosted",
               "base_url": "https://generativelanguage.googleapis.com/v1beta/openai", "model": "gemini-2.5-flash",
               "docs": "https://ai.google.dev/gemini-api/docs", "hosted": True},
    "openrouter": {"label": "OpenRouter", "adapter": "openai_compat", "kind": "hosted",
                   "base_url": "https://openrouter.ai/api/v1", "model": "",
                   "docs": "https://openrouter.ai/docs", "hosted": True},
    "custom": {"label": "Custom OpenAI-compatible endpoint", "adapter": "openai_compat", "kind": "hosted",
               "base_url": "", "model": "", "docs": "", "hosted": True},
}


class ProvidersRefused(ValueError):
    def __init__(self, code, detail=""):
        super().__init__(code)
        self.code, self.detail = code, detail


@dataclass(frozen=True)
class RuntimeProviderConfig:
    """What the wrapper reads for one runtime attempt; `runtime` marks the budget-cap rules."""
    id: str
    kind: str
    model: str
    enabled: bool = True
    needs_key: bool = True
    base_url: str | None = None
    price_in_per_mtok: float | None = 0
    price_out_per_mtok: float | None = 0
    cap_per_day: int = DEFAULT_BUDGET
    executable: str | None = None
    timeout_s: float = DEFAULT_TIMEOUT_S
    runtime: bool = True
    max_tokens: int = DEFAULT_MAX_TOKENS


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
        raise ProvidersRefused("not_cj")


def new_id():
    """A fresh entry id valid as BOTH the Credential Manager application target
    (Jarvis/provider/<32 hex>) and the keystore provider id (must start with a letter)."""
    while True:
        ident = uuid.uuid4().hex
        if ident[0] in "abcdef":
            return ident


def classify_endpoint(base_url):
    """"local", "lan" or "internet" for a checked base URL. Raises ProvidersRefused for anything
    unsafe: credentials in the URL, fragments/queries, a non-http(s) scheme, or plain http to the
    internet."""
    from urllib.parse import urlsplit
    if not isinstance(base_url, str) or not 1 <= len(base_url) <= 300 or any(ord(c) < 33 for c in base_url):
        raise ProvidersRefused("bad_endpoint", "write the full base URL")
    try:
        parts = urlsplit(base_url)
    except ValueError:
        raise ProvidersRefused("bad_endpoint") from None
    if parts.scheme not in ("http", "https") or parts.username or parts.password or parts.fragment or parts.query:
        raise ProvidersRefused("bad_endpoint", "https (or http to this PC or your LAN), no sign-in parts")
    host = (parts.hostname or "").lower()
    if not host:
        raise ProvidersRefused("bad_endpoint", "the URL needs a host")
    if host in ("127.0.0.1", "localhost", "::1"):
        where = "local"
    elif host.startswith(("10.", "192.168.")) or re.match(r"^172\.(1[6-9]|2[0-9]|3[01])\.", host) or host.endswith(".local"):
        where = "lan"
    else:
        where = "internet"
    if parts.scheme == "http" and where == "internet":
        raise ProvidersRefused("bad_endpoint", "an internet endpoint must use https")
    return where


# ---------------------------------------------------------------- the registry
def registry(conn):
    try:
        rows = json.loads(_get(conn, REG_KEY) or "[]")
    except ValueError:
        return []
    return [r for r in rows if isinstance(r, dict) and isinstance(r.get("id"), str)] if isinstance(rows, list) else []


def entry(conn, ident):
    for row in registry(conn):
        if row["id"] == ident:
            return row
    raise ProvidersRefused("unknown_provider")


def _write_registry(conn, rows):
    _put(conn, REG_KEY, json.dumps(rows, sort_keys=True))


def save(conn, log, values, actor):
    """Create or update one provider entry (metadata only; the key goes through set_secret)."""
    _cj(actor)
    if not isinstance(values, dict):
        raise ProvidersRefused("bad_values")
    allowed = {"id", "preset", "name", "base_url", "model", "timeout_s", "budget_day", "warn_at",
               "max_tokens", "acknowledge_remote"}
    if set(values) - allowed:
        raise ProvidersRefused("bad_values", "unknown provider fields")
    rows = registry(conn)
    ident = values.get("id")
    if ident is None:
        preset = values.get("preset")
        if preset not in PRESETS:
            raise ProvidersRefused("bad_values", "pick a listed provider type")
        if len(rows) >= MAX_PROVIDERS:
            raise ProvidersRefused("bad_values", "at most %d providers" % MAX_PROVIDERS)
        row = {"id": new_id(), "preset": preset, "adapter": PRESETS[preset]["adapter"],
               "kind": PRESETS[preset]["kind"], "base_url": PRESETS[preset]["base_url"],
               "model": PRESETS[preset]["model"], "name": PRESETS[preset]["label"],
               "enabled": False, "network": "internet", "acknowledged_remote": False,
               "timeout_s": DEFAULT_TIMEOUT_S, "budget_day": DEFAULT_BUDGET, "warn_at": 0,
               "max_tokens": DEFAULT_MAX_TOKENS,
               "created": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}
    else:
        row = dict(entry(conn, ident))
        rows = [r for r in rows if r["id"] != ident]
    name = values.get("name", row["name"])
    if not isinstance(name, str) or not _NAME.fullmatch(name) or secretscan.find(name):
        raise ProvidersRefused("bad_values", "a plain provider name, without keys or tokens")
    row["name"] = name
    if "base_url" in values:
        if row["preset"] != "custom" and values["base_url"] != row["base_url"]:
            raise ProvidersRefused("bad_values", "only a custom endpoint's base URL can change")
        if row["preset"] == "custom":
            row["network"] = classify_endpoint(values["base_url"])
            row["base_url"] = values["base_url"].rstrip("/")
    elif row["preset"] == "custom" and not row["base_url"]:
        raise ProvidersRefused("bad_endpoint", "a custom endpoint needs its base URL")
    if "model" in values:
        model = values["model"]
        if model and (not isinstance(model, str) or not MODEL_NAME.match(model)):
            raise ProvidersRefused("bad_values", "that is not a model name")
        row["model"] = model or row["model"]
    if "timeout_s" in values:
        t = values["timeout_s"]
        if not isinstance(t, (int, float)) or isinstance(t, bool) or not TIMEOUT_RANGE[0] <= t <= TIMEOUT_RANGE[1]:
            raise ProvidersRefused("bad_values", "timeout is %d to %d seconds" % TIMEOUT_RANGE)
        row["timeout_s"] = float(t)
    for key, rng in (("budget_day", BUDGET_RANGE), ("warn_at", BUDGET_RANGE), ("max_tokens", MAX_TOKENS_RANGE)):
        if key in values:
            v = values[key]
            if not isinstance(v, int) or isinstance(v, bool) or not rng[0] <= v <= rng[1]:
                raise ProvidersRefused("bad_values", "%s is %d to %d" % (key, rng[0], rng[1]))
            row[key] = v
    if values.get("acknowledge_remote") is True:
        row["acknowledged_remote"] = True
    row["updated"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    rows.append(row)
    _write_registry(conn, rows)
    log.write("setting", "jarvis", actor, code="provider_saved", detail="preset=%s" % row["preset"])
    return row["id"]


def set_secret(conn, log, ident, secret, actor, backend):
    """Store or replace one provider key in Windows Credential Manager, nothing else. The caller
    (the page) clears its input; the value is never redisplayed or returned."""
    _cj(actor)
    row = entry(conn, ident)
    if not isinstance(secret, str) or not 1 <= len(secret) <= 2048 or "\x00" in secret:
        raise ProvidersRefused("bad_secret", "enter the provider's API key")
    backend.write_application("Jarvis/provider/" + row["id"], secret.encode("utf-8"))
    # fix round 5: "metadata only" (with a space) failed the action-log label rule and was stored as "invalid"
    log.write("setting", "jarvis", actor, code="provider_key_saved", detail="metadata_only")
    return True


def remove(conn, log, ident, actor, backend):
    """Remove a provider: its registry entry, its vault credential and its place in every role."""
    _cj(actor)
    row = entry(conn, ident)
    try:
        backend.delete_application("Jarvis/provider/" + row["id"])
    except Exception:
        raise ProvidersRefused("vault_error", "the saved key could not be removed; nothing was deleted")
    _write_registry(conn, [r for r in registry(conn) if r["id"] != ident])
    role_map = roles(conn)
    changed = False
    for role, cfg in role_map.items():
        if ident in cfg["chain"]:
            cfg["chain"] = [p for p in cfg["chain"] if p != ident]
            changed = True
    if changed:
        _put(conn, ROLES_KEY, json.dumps(role_map, sort_keys=True))
    for prefix in (CHECK_PREFIX, FAILS_PREFIX, COOLDOWN_PREFIX, MODELS_PREFIX):
        _put(conn, prefix + ident, None)
    log.write("setting", "jarvis", actor, code="provider_removed", detail="metadata_only")


def set_enabled(conn, log, ident, on, actor):
    _cj(actor)
    if not isinstance(on, bool):
        raise ProvidersRefused("bad_values")
    rows = registry(conn)
    row = entry(conn, ident)
    if on and row["preset"] == "custom" and row.get("network") == "internet" and not row.get("acknowledged_remote"):
        raise ProvidersRefused("acknowledge_remote",
                               "This custom endpoint is on the internet. Confirm you trust it before enabling.")
    for r in rows:
        if r["id"] == ident:
            r["enabled"] = on
    _write_registry(conn, rows)
    log.write("setting", "jarvis", actor, code="provider_" + ("enabled" if on else "disabled"), detail=row["preset"])
    return on


# ---------------------------------------------------------------- roles and modes
def roles(conn):
    try:
        raw = json.loads(_get(conn, ROLES_KEY) or "{}")
    except ValueError:
        raw = {}
    out = {}
    for role in ROLES:
        cfg = raw.get(role) if isinstance(raw, dict) else None
        cfg = cfg if isinstance(cfg, dict) else {}
        chain = [p for p in cfg.get("chain", []) if isinstance(p, str)][:6]
        out[role] = {"chain": chain, "hosted_allowed": bool(cfg.get("hosted_allowed"))}
    return out


def set_role(conn, log, role, values, actor):
    _cj(actor)
    if role not in ROLES or not isinstance(values, dict) or set(values) - {"chain", "hosted_allowed"}:
        raise ProvidersRefused("bad_values")
    known = {r["id"] for r in registry(conn)} | {c[0] for c in BUILTIN_CHOICES}  # the built-in config providers
    chain = values.get("chain", [])
    if not isinstance(chain, list) or len(chain) > 6 or any(p not in known for p in chain):
        raise ProvidersRefused("bad_values", "a role's chain lists saved providers (or ollama), primary first")
    role_map = roles(conn)
    role_map[role] = {"chain": list(dict.fromkeys(chain)), "hosted_allowed": bool(values.get("hosted_allowed"))}
    _put(conn, ROLES_KEY, json.dumps(role_map, sort_keys=True))
    log.write("setting", "jarvis", actor, code="provider_role", detail="role=%s,chain=%d" % (role, len(chain)))


def local_only(conn):
    return _get(conn, LOCAL_ONLY_KEY) == "on"


def hosted_enabled(conn):
    return _get(conn, HOSTED_KEY) != "off"


def set_local_only(conn, log, on, actor):
    _cj(actor)
    _put(conn, LOCAL_ONLY_KEY, "on" if on else None)
    log.write("setting", "jarvis", actor, code="provider_local_only", detail="on" if on else "off")


def set_hosted_enabled(conn, log, on, actor):
    _cj(actor)
    _put(conn, HOSTED_KEY, None if on else "off")
    log.write("setting", "jarvis", actor, code="provider_hosted", detail="on" if on else "off")


# ---------------------------------------------------------------- health, cooldown, usage
def note_result(conn, ident, ok, category=""):
    """The wrapper's note after each runtime attempt; repeated failures start a short cooldown."""
    now = time.time()
    if ok:
        _put(conn, FAILS_PREFIX + ident, None)
        _put(conn, COOLDOWN_PREFIX + ident, None)
        _put(conn, CHECK_PREFIX + ident, json.dumps({"ok": True, "why": "", "at": now}))
        return
    try:
        fails = int(_get(conn, FAILS_PREFIX + ident) or 0) + 1
    except ValueError:
        fails = 1
    _put(conn, FAILS_PREFIX + ident, str(fails))
    _put(conn, CHECK_PREFIX + ident, json.dumps({"ok": False, "why": str(category)[:40], "at": now}))
    if fails >= COOLDOWN_AFTER:
        _put(conn, COOLDOWN_PREFIX + ident, str(now + COOLDOWN_S))


def cooling_down(conn, ident, clock=time.time):
    try:
        until = float(_get(conn, COOLDOWN_PREFIX + ident) or 0)
    except ValueError:
        return False
    return until > clock()


def last_check(conn, ident):
    try:
        d = json.loads(_get(conn, CHECK_PREFIX + ident) or "null")
    except ValueError:
        return None
    return d if isinstance(d, dict) else None


def used_today(conn, ident):
    day = dt.datetime.now(dt.timezone.utc).date().isoformat()
    return conn.execute("SELECT COUNT(*) FROM call_log WHERE day = ? AND attempt_no > 0 AND provider = ?",
                        (day, ident)).fetchone()[0]


# ---------------------------------------------------------------- what the wrapper runs
def _adapter(row, pcfg, transport):
    from .anthropic_api import AnthropicProvider
    from .openai_compat import HttpProvider
    if row["adapter"] == "anthropic":
        return AnthropicProvider(pcfg, transport=transport)
    return HttpProvider(pcfg, transport=transport)


def _eligible(row, role_cfg, data_class):
    """May this provider see this call? Anthropic follows the existing Claude policy (sensitive
    allowed); every other hosted provider needs the role's explicit data-sharing permission for
    sensitive content. Saving a key never granted this."""
    if row["kind"] == "claude":
        return True
    return data_class == "public" or bool(role_cfg.get("hosted_allowed"))


def candidates(conn, role, data_class, transport, clock=time.time):
    """The ordered runtime chain for one call: ("runtime", pcfg, adapter) and ("builtin", pid)
    markers, primary first. Excludes disabled, cooled-down, over-budget and unpermitted entries;
    missing keys are left for the wrapper to refuse visibly. Never raises."""
    try:
        role_cfg = roles(conn).get(role)
        if not role_cfg or not role_cfg["chain"]:
            return []
        rows = {r["id"]: r for r in registry(conn)}
        lonly, hosted_on = local_only(conn), hosted_enabled(conn)
        out = []
        for pid in role_cfg["chain"]:
            if pid in ("ollama", "claude"):
                out.append(("builtin", pid, None))
                continue
            row = rows.get(pid)
            if not row or not row.get("enabled") or not callable(transport):
                continue
            if lonly or not hosted_on:
                continue  # every runtime entry here is hosted; local stays via the builtin ids
            if not _eligible(row, role_cfg, data_class):
                continue
            if cooling_down(conn, pid, clock):
                continue
            budget = int(row.get("budget_day", DEFAULT_BUDGET))
            if budget <= 0 or used_today(conn, pid) >= budget:
                continue
            pcfg = RuntimeProviderConfig(id=row["id"], kind=row["kind"], model=row.get("model") or "",
                                         base_url=row.get("base_url"), cap_per_day=budget,
                                         timeout_s=float(row.get("timeout_s", DEFAULT_TIMEOUT_S)),
                                         max_tokens=int(row.get("max_tokens", DEFAULT_MAX_TOKENS)))
            out.append(("runtime", pcfg, _adapter(row, pcfg, transport)))
        return out
    except Exception:
        return []  # fail closed to the static chain


def display_names(conn):
    """{provider id: shown name} for chat attribution."""
    out = {r["id"]: r.get("name") or r.get("preset") or r["id"] for r in registry(conn)}
    return out


# ---------------------------------------------------------------- Test Connection
def _models_request(row):
    base = (row.get("base_url") or "").rstrip("/")
    if row["adapter"] == "anthropic":
        return base + "/v1/models", "x-api-key"
    return base + "/models", "bearer"


def test_connection(conn, log, ident, transport, backend, actor, clock=time.time):
    """One bounded models-list request with the saved key (used once, dropped). Stores the check
    outcome and, where the provider lists models, the names; a manually typed model id is always
    kept. Errors are stored as a category only, never provider text."""
    _cj(actor)
    row = entry(conn, ident)
    raw = backend.read("Jarvis/provider/" + ident)
    if not raw:
        _put(conn, CHECK_PREFIX + ident, json.dumps({"ok": False, "why": "no_key", "at": clock()}))
        raise ProvidersRefused("no_key", "Save the provider's API key first.")
    key = bytes(raw).decode("utf-8", "replace").strip()
    url, header_kind = _models_request(row)
    headers = {"User-Agent": "jarvis-engine", "Accept": "application/json"}
    if header_kind == "x-api-key":
        headers["x-api-key"] = key
        headers["anthropic-version"] = "2023-06-01"
    else:
        headers["Authorization"] = "Bearer " + key
    why, names = "", []
    try:
        status, data = transport(url, headers, None, min(20.0, float(row.get("timeout_s", DEFAULT_TIMEOUT_S))),
                                 method="GET")
        if status in (401, 403):
            why = "auth_error"
        elif status == 429:
            why = "rate_limited"
        elif status != 200:
            why = "http_error"
        else:
            obj = json.loads(bytes(data).decode("utf-8"))
            listed = obj.get("data") if isinstance(obj, dict) else None
            if isinstance(listed, list):
                names = sorted({m.get("id") for m in listed if isinstance(m, dict)
                                and isinstance(m.get("id"), str) and MODEL_NAME.match(m["id"])})[:200]
    except Exception as ex:
        why = getattr(ex, "category", None) or "network_error"
    finally:
        key = None
        headers = None
    _put(conn, CHECK_PREFIX + ident, json.dumps({"ok": not why, "why": why, "at": clock()}))
    if not why:
        _put(conn, FAILS_PREFIX + ident, None)
        _put(conn, COOLDOWN_PREFIX + ident, None)
        if names:
            _put(conn, MODELS_PREFIX + ident, json.dumps(names))
    log.write("setting", "jarvis", actor, code="provider_tested", detail=("ok" if not why else why))
    return {"ok": not why, "why": why, "models": names}


# ---------------------------------------------------------------- the page's view
FAILURE_WORDS = {"auth_error": "The key was not accepted. Replace it and test again.",
                 "rate_limited": "The provider says it is receiving too many calls right now.",
                 "http_error": "The provider answered with an error.",
                 "network_error": "The provider could not be reached.",
                 "timeout": "The provider did not answer in time.",
                 "bad_response": "The provider answered in a way Jarvis did not understand.",
                 "no_key": "No API key is saved yet."}


def status_of(row, key_present, check):
    if not key_present:
        return "setup_required"
    if check and not check.get("ok"):
        return "error"
    if not row.get("enabled"):
        return "disabled"
    return "connected"


def listing(conn, backend):
    """Everything the AI Brains & Providers page shows. Labels, states and numbers only; never a
    key, a URL with credentials, or raw provider text."""
    out = []
    for row in registry(conn):
        try:
            present = bool(backend.read("Jarvis/provider/" + row["id"]))
            vault_state = "saved" if present else "missing"
        except Exception:
            present, vault_state = False, "unavailable"
        check = last_check(conn, row["id"])
        try:
            models = json.loads(_get(conn, MODELS_PREFIX + row["id"]) or "[]")
        except ValueError:
            models = []
        out.append({"id": row["id"], "preset": row["preset"], "name": row["name"],
                    "adapter": row["adapter"], "kind": row["kind"],
                    "local": row.get("network") in ("local", "lan"),
                    "network": row.get("network", "internet"), "base_url": row.get("base_url", ""),
                    "model": row.get("model", ""), "models": models if isinstance(models, list) else [],
                    "enabled": bool(row.get("enabled")), "vault": vault_state,
                    "status": status_of(row, present, check),
                    "last_check": check, "last_failure": FAILURE_WORDS.get((check or {}).get("why"), "")
                    if check and not check.get("ok") else "",
                    "cooldown": cooling_down(conn, row["id"]),
                    "timeout_s": row.get("timeout_s", DEFAULT_TIMEOUT_S),
                    "budget_day": row.get("budget_day", DEFAULT_BUDGET), "warn_at": row.get("warn_at", 0),
                    "max_tokens": row.get("max_tokens", DEFAULT_MAX_TOKENS),
                    "used_today": used_today(conn, row["id"]),
                    "docs": PRESETS.get(row["preset"], {}).get("docs", ""),
                    "acknowledged_remote": bool(row.get("acknowledged_remote"))})
    return {"providers": out, "roles": roles(conn), "role_labels": ROLE_LABELS, "builtin_choices": BUILTIN_CHOICES,
            "local_only": local_only(conn), "hosted_enabled": hosted_enabled(conn),
            "billing_note": BILLING_NOTE, "presets": {k: {"label": v["label"], "docs": v["docs"],
                                                          "base_url": v["base_url"], "model": v["model"]}
                                                      for k, v in PRESETS.items()}}
