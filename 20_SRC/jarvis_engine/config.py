"""Engine config: providers, lanes, agents, purposes and the spend policy (D3, D8, D18, D25).

load() validates everything and refuses the WHOLE config on any problem (ConfigError): fail closed.
- Chain (D25 #2, D34): at most MAX_CHAIN = 5 entries, counting disabled ones. A longer chain refuses
  the config; it is never truncated. Disabled entries load and are skipped at call time.
- Spend policy (D25 #4): $0 until v1. spend_policy must be {"max_usd": 0, "until": "v1"}. Every
  provider must declare a price of exactly 0 in and out; a "paid_cloud" provider, a missing or
  non-zero price, or an OpenRouter model that is not a ":free" model refuses the config. The same
  rule (spend_problem) is checked again by the wrapper before every attempt.
- D16: an enabled "local" provider refuses the config (no local models on this host for now).
- Lanes and agents default to "sensitive" (only CJ marks "public"); caps default to 0.
- Agents form one tree under one root; a child may not declare a wider data class or a higher cap
  than its parent ("a child can never widen", D21).
- Alerts (Step 4, STEP4_DESIGN sections 2-3): quiet hours, escalation, dedupe and rate limits, the
  ntfy server and the Gmail SMTP endpoint. `twilio_enabled` must be false: no Twilio adapter is built.
  No address, topic, password or URL secret is ever in this file (they live in Credential Manager).
"""
import json
import math
import os
import re
from dataclasses import dataclass, field
from urllib.parse import urlsplit

MAX_CHAIN = 6  # v1.1.23 (D121; was 5, D34): public lanes are local, Groq, Cerebras, OpenRouter, Claude, Codex
MAX_CONFIG_BYTES = 256 * 1024
DATA_CLASSES = ("public", "sensitive")          # least to most restrictive
CLASS_RANK = {"public": 0, "sensitive": 1}
PROVIDER_KINDS = ("local", "claude", "codex", "free_cloud", "paid_cloud")  # codex: v1.1.23 (D121)
SPEND_UNTIL = "v1"
LOCAL_MODELS_ALLOWED = True                      # D34 (supersedes D16's block)
DEFAULT_CONFIG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "default_config.json")

_ID = re.compile(r"^[a-z][a-z0-9_-]{0,31}$")
_PURPOSE = re.compile(r"^[a-z][a-z0-9_]{0,39}$")
_MODEL = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}$")
_TOP_KEYS = {"format", "note", "spend_policy", "providers", "lanes", "agents", "purposes", "alerts", "backup", "outbound",
             "prospecting", "permissions_profile"}
_PROSPECTING_KEYS = {"areas", "categories", "search_every_h", "max_results", "weak_score", "slow_ms", "old_years",
                     "review_days", "ai_step", "ai_retry_min", "stuck_min", "max_attempts", "tick_s", "note"}
_PLACE = re.compile(r"^[A-Za-z0-9 ,.'&()/-]{1,60}$")
_OUTBOUND_KEYS = {"max_workers", "stuck_warn_min", "note"}
_BACKUP_KEYS = {"local_dir", "keep", "offsite_dir", "note"}
_BACKUP_DIR = re.compile(r'^[A-Za-z]:[\\/][^\x00-\x1f<>:"|?*]{0,200}$')
_ALERT_KEYS = {"quiet_hours", "escalate_min", "max_repeats", "dedupe_min", "max_email_per_hour", "max_push_per_hour",
               "max_sends_per_pass", "dispatch_budget_s", "retry_min", "twilio_enabled", "ntfy_server", "smtp_host", "smtp_port", "gui_url", "note"}
_HHMM = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
_PROVIDER_KEYS = {"kind", "model", "enabled", "needs_key", "base_url", "price_in_per_mtok", "price_out_per_mtok",
                  "cap_per_day", "executable", "timeout_s", "note"}
_LANE_KEYS = {"data_class", "chain", "enabled", "cap_per_day", "note"}
_AGENT_KEYS = {"parent", "data_class", "cap_per_day", "note"}


class ConfigError(ValueError):
    """The config is refused as a whole."""


@dataclass(frozen=True)
class ProviderConfig:
    id: str
    kind: str
    model: str
    enabled: bool = False
    needs_key: bool = False
    base_url: str | None = None
    price_in_per_mtok: float | None = None
    price_out_per_mtok: float | None = None
    cap_per_day: int = 0
    executable: str | None = None
    timeout_s: float = 60.0


@dataclass(frozen=True)
class LaneConfig:
    id: str
    chain: tuple
    data_class: str = "sensitive"
    enabled: bool = False
    cap_per_day: int = 0


@dataclass(frozen=True)
class AgentConfig:
    id: str
    parent: str | None
    data_class: str = "sensitive"
    cap_per_day: int = 0


@dataclass(frozen=True)
class AlertsConfig:
    quiet_start: str = "23:00"
    quiet_end: str = "05:30"
    escalate_min: int = 15
    max_repeats: int = 8
    dedupe_min: int = 15
    max_email_per_hour: int = 10
    max_push_per_hour: int = 20
    max_sends_per_pass: int = 10   # S4-02: one dispatch pass sends at most this many messages
    dispatch_budget_s: int = 60    # S4-02: and starts no new send after this long
    retry_min: int = 5             # S4-04: a channel that failed is tried again after this long, on its own
    twilio_enabled: bool = False
    ntfy_server: str = "https://ntfy.sh"
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 465
    gui_url: str = "http://127.0.0.1:8765/"


@dataclass(frozen=True)
class BackupConfig:
    """D30: where the nightly encrypted copies go. offsite_dir None = off (the default)."""
    local_dir: str = "C:\\JarvisBackup"
    keep: int = 14
    offsite_dir: str = None


@dataclass(frozen=True)
class OutboundConfig:
    """D31 (audit S4BR-01): at most max_workers outbound workers at once, abandoned ones included,
    for all outbound work together; a cap still full after stuck_warn_min raises one WARN."""
    max_workers: int = 4
    stuck_warn_min: int = 5


@dataclass(frozen=True)
class ProspectingConfig:
    """Step 5 (STEP5_DESIGN sections 3, 4, 7): where the prospecting team looks and how it judges a
    site. Empty areas or categories = nothing is searched (CJ chooses them)."""
    areas: tuple = ()
    categories: tuple = ()
    search_every_h: int = 24      # one search per area and category this often
    max_results: int = 10         # results looked at per search
    weak_score: int = 3           # a site this weak or weaker is flagged
    slow_ms: int = 3000           # slower than this in the check counts against it
    old_years: int = 3            # a copyright notice this old counts against it
    review_days: int = 7          # an item not decided by then is held
    ai_step: bool = True          # the optional model step; refused -> the item waits for AI
    ai_retry_min: int = 60        # a waiting item is tried again this often
    stuck_min: int = 10           # a worker silent this long is restarted
    max_attempts: int = 3         # a work order failing this often is given up, with a suggested fix
    tick_s: int = 30              # the manager's planning pass


@dataclass(frozen=True)
class Config:
    providers: dict
    lanes: dict
    agents: dict
    purposes: frozenset
    spend_max_usd: float = 0
    spend_until: str = SPEND_UNTIL
    root_agent: str = "jarvis"
    max_chain: int = MAX_CHAIN
    sources: tuple = field(default_factory=tuple)
    alerts: AlertsConfig = field(default_factory=AlertsConfig)
    backup: BackupConfig = field(default_factory=BackupConfig)
    outbound: OutboundConfig = field(default_factory=OutboundConfig)
    prospecting: ProspectingConfig = field(default_factory=ProspectingConfig)
    permissions_profile: str = "live"  # F0 (D107): "live" (shipped) or "dev"; unknown = live


def is_openrouter(p):
    host = (urlsplit(p.base_url).hostname or "") if p.base_url else ""
    return p.id == "openrouter" or host == "openrouter.ai" or host.endswith(".openrouter.ai")


def _zero(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) and x == 0


def spend_problem(p, spend_max_usd=0):
    """Why a provider may not be called under the $0 policy, or "" if it may (D25 #4)."""
    if not _zero(spend_max_usd):
        return "the spend ceiling is not $0"
    if p.kind == "paid_cloud":
        return "a paid provider"
    if not (_zero(p.price_in_per_mtok) and _zero(p.price_out_per_mtok)):
        return "its price is not $0"
    if is_openrouter(p) and not str(p.model).endswith(":free"):
        return "not an OpenRouter free model"
    return ""


def _need(cond, msg):
    if not cond:
        raise ConfigError(msg)


def _bool(d, key, where, default=False):
    v = d.get(key, default)
    _need(isinstance(v, bool), "%s: %s must be true or false" % (where, key))
    return v


def _cap(d, where):
    v = d.get("cap_per_day", 0)
    _need(isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= 100000, "%s: cap_per_day must be a whole number >= 0" % where)
    return v


def _class(d, where):
    v = d.get("data_class", "sensitive")
    _need(v in DATA_CLASSES, "%s: data_class must be one of %s" % (where, ", ".join(DATA_CLASSES)))
    return v


def _port_ok(u):
    try:
        return u.port is None or 1 <= u.port <= 65535
    except ValueError:
        return False


def _provider(pid, d):
    where = "provider %s" % pid
    _need(_ID.match(pid), "%s: bad id" % where)
    _need(isinstance(d, dict), "%s: must be an object" % where)
    _need(set(d) <= _PROVIDER_KEYS, "%s: unknown keys %s" % (where, sorted(set(d) - _PROVIDER_KEYS)))
    kind = d.get("kind")
    _need(kind in PROVIDER_KINDS, "%s: kind must be one of %s" % (where, ", ".join(PROVIDER_KINDS)))
    model = d.get("model")
    _need(isinstance(model, str) and _MODEL.match(model), "%s: bad model name" % where)
    enabled = _bool(d, "enabled", where)
    needs_key = _bool(d, "needs_key", where)
    base_url = d.get("base_url")
    if kind in ("free_cloud", "paid_cloud"):
        _need(isinstance(base_url, str) and urlsplit(base_url).scheme == "https" and urlsplit(base_url).hostname,
              "%s: base_url must be an https:// URL" % where)
    elif kind == "local":  # D34: this PC only
        u = urlsplit(base_url) if isinstance(base_url, str) else None
        _need(u is not None and u.scheme == "http" and u.hostname == "127.0.0.1" and not u.username
              and u.path in ("", "/") and not u.query and not u.fragment and _port_ok(u),
              "%s: base_url must be http://127.0.0.1:<port> (local models stay on this PC)" % where)
    else:
        _need(base_url is None, "%s: base_url is only for cloud providers" % where)
    executable = d.get("executable")
    if kind in ("claude", "codex"):  # v1.1.23 (D121): both subscription CLI lanes
        _need(not needs_key, "%s: a subscription lane uses the subscription, never a key" % where)
        _need(executable is None or (isinstance(executable, str) and os.path.isabs(executable)),
              "%s: executable must be an absolute path (never a PATH lookup)" % where)
    else:
        _need(executable is None, "%s: executable is only for a subscription lane" % where)
    timeout = d.get("timeout_s", 60.0)
    _need(isinstance(timeout, (int, float)) and not isinstance(timeout, bool) and 1 <= timeout <= 600,
          "%s: timeout_s must be between 1 and 600" % where)
    p = ProviderConfig(id=pid, kind=kind, model=model, enabled=enabled, needs_key=needs_key, base_url=base_url,
                       price_in_per_mtok=d.get("price_in_per_mtok"), price_out_per_mtok=d.get("price_out_per_mtok"),
                       cap_per_day=_cap(d, where), executable=executable, timeout_s=float(timeout))
    problem = spend_problem(p)
    _need(not problem, "%s: refused by the $0 spend policy (%s)" % (where, problem))
    _need(not (kind == "local" and enabled and not LOCAL_MODELS_ALLOWED),
          "%s: local models are not allowed on this host (D16)" % where)
    return p


def _lane(lid, d, providers):
    where = "lane %s" % lid
    _need(_ID.match(lid), "%s: bad id" % where)
    _need(isinstance(d, dict), "%s: must be an object" % where)
    _need(set(d) <= _LANE_KEYS, "%s: unknown keys %s" % (where, sorted(set(d) - _LANE_KEYS)))
    chain = d.get("chain")
    _need(isinstance(chain, list) and chain, "%s: chain must be a non-empty list" % where)
    _need(len(chain) <= MAX_CHAIN, "%s: chain has %d entries; the maximum is %d. Refused, not truncated"
          % (where, len(chain), MAX_CHAIN))
    _need(all(isinstance(c, str) and c in providers for c in chain), "%s: chain names an unknown provider" % where)
    _need(len(set(chain)) == len(chain), "%s: chain repeats a provider" % where)
    return LaneConfig(id=lid, chain=tuple(chain), data_class=_class(d, where), enabled=_bool(d, "enabled", where),
                      cap_per_day=_cap(d, where))


def _agents(raw):
    _need(isinstance(raw, dict) and raw, "agents must be a non-empty object")
    agents = {}
    for aid, d in raw.items():
        where = "agent %s" % aid
        _need(_ID.match(aid), "%s: bad id" % where)
        _need(isinstance(d, dict), "%s: must be an object" % where)
        _need(set(d) <= _AGENT_KEYS, "%s: unknown keys %s" % (where, sorted(set(d) - _AGENT_KEYS)))
        parent = d.get("parent")
        _need(parent is None or (isinstance(parent, str) and parent in raw), "%s: unknown parent" % where)
        agents[aid] = AgentConfig(id=aid, parent=parent, data_class=_class(d, where), cap_per_day=_cap(d, where))
    roots = [a for a in agents.values() if a.parent is None]
    _need(len(roots) == 1, "agents must have exactly one root (found %d)" % len(roots))
    for a in agents.values():  # no cycles: every chain of parents reaches the root
        seen, cur = set(), a
        while cur.parent is not None:
            _need(cur.id not in seen, "agent %s: its parents form a loop" % a.id)
            seen.add(cur.id)
            cur = agents[cur.parent]
        if a.parent is not None:
            par = agents[a.parent]
            _need(CLASS_RANK[a.data_class] >= CLASS_RANK[par.data_class],
                  "agent %s: a child may not be less restricted than its parent (D21)" % a.id)
            _need(a.cap_per_day <= par.cap_per_day,
                  "agent %s: a child's cap may not exceed its parent's (D18, D21)" % a.id)
    return agents, roots[0].id


def _alerts(raw):
    if raw is None:
        return AlertsConfig()
    where = "alerts"
    _need(isinstance(raw, dict), "alerts must be an object")
    _need(set(raw) <= _ALERT_KEYS, "alerts: unknown keys %s" % sorted(set(raw) - _ALERT_KEYS))
    d = AlertsConfig()
    q = raw.get("quiet_hours", {"start": d.quiet_start, "end": d.quiet_end})
    _need(isinstance(q, dict) and set(q) == {"start", "end"} and all(isinstance(q[k], str) and _HHMM.match(q[k]) for k in q),
          'alerts: quiet_hours must be {"start": "HH:MM", "end": "HH:MM"}')

    def num(key, lo, hi):
        v = raw.get(key, getattr(d, key))
        _need(isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi, "%s: %s must be %d..%d" % (where, key, lo, hi))
        return v
    twilio = _bool(raw, "twilio_enabled", where)
    _need(not twilio, "alerts: twilio_enabled must be false; no Twilio adapter is built (D13 switch, STEP4_DESIGN)")
    urls = {}
    for key in ("ntfy_server", "gui_url"):
        v = raw.get(key, getattr(d, key))
        parts = urlsplit(v) if isinstance(v, str) else None
        ok = parts is not None and parts.hostname and not parts.username and not parts.query and not parts.fragment
        if key == "ntfy_server":
            ok = ok and parts.scheme == "https" and parts.path in ("", "/")
        else:
            ok = ok and parts.scheme == "http" and parts.hostname == "127.0.0.1"
        _need(ok, "alerts: %s is not an allowed URL" % key)
        urls[key] = v.rstrip("/") if key == "ntfy_server" else v
    host = raw.get("smtp_host", d.smtp_host)
    _need(isinstance(host, str) and re.fullmatch(r"[a-z0-9.-]{1,100}", host), "alerts: smtp_host must be a host name")
    return AlertsConfig(quiet_start=q["start"], quiet_end=q["end"], escalate_min=num("escalate_min", 1, 1440),
                        max_repeats=num("max_repeats", 0, 100), dedupe_min=num("dedupe_min", 0, 1440),
                        max_email_per_hour=num("max_email_per_hour", 1, 100), max_push_per_hour=num("max_push_per_hour", 1, 200),
                        max_sends_per_pass=num("max_sends_per_pass", 1, 100),
                        dispatch_budget_s=num("dispatch_budget_s", 5, 600), retry_min=num("retry_min", 1, 1440),
                        twilio_enabled=False, ntfy_server=urls["ntfy_server"], smtp_host=host,
                        smtp_port=num("smtp_port", 1, 65535), gui_url=urls["gui_url"])


def _outbound(raw):
    if raw is None:
        return OutboundConfig()
    _need(isinstance(raw, dict) and set(raw) <= _OUTBOUND_KEYS, "outbound: unknown keys")
    d = OutboundConfig()

    def num(key, lo, hi):
        v = raw.get(key, getattr(d, key))
        _need(isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi, "outbound: %s must be %d..%d" % (key, lo, hi))
        return v
    return OutboundConfig(max_workers=num("max_workers", 1, 16), stuck_warn_min=num("stuck_warn_min", 1, 1440))


def _prospecting(raw):
    if raw is None:
        return ProspectingConfig()
    _need(isinstance(raw, dict) and set(raw) <= _PROSPECTING_KEYS, "prospecting: unknown keys")
    d = ProspectingConfig()

    def num(key, lo, hi):
        v = raw.get(key, getattr(d, key))
        _need(isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi,
              "prospecting: %s must be %d..%d" % (key, lo, hi))
        return v

    def places(key):
        v = raw.get(key, [])
        _need(isinstance(v, list) and len(v) <= 20 and all(isinstance(x, str) and _PLACE.match(x) for x in v)
              and len(set(v)) == len(v), "prospecting: %s must be a short list of plain words" % key)
        return tuple(v)
    return ProspectingConfig(areas=places("areas"), categories=places("categories"),
                             search_every_h=num("search_every_h", 1, 24 * 30), max_results=num("max_results", 1, 50),
                             weak_score=num("weak_score", 1, 9), slow_ms=num("slow_ms", 500, 60000),
                             old_years=num("old_years", 1, 30), review_days=num("review_days", 1, 90),
                             ai_step=_bool(raw, "ai_step", "prospecting", d.ai_step),
                             ai_retry_min=num("ai_retry_min", 5, 1440), stuck_min=num("stuck_min", 2, 1440),
                             max_attempts=num("max_attempts", 1, 10), tick_s=num("tick_s", 1, 3600))


def _backup(raw):
    """Paths are checked here only as text (an absolute drive path, no "..", no stream); the full
    guard (links, junctions, volume identity, never AITOOLS) runs before every write (backup.py)."""
    if raw is None:
        return BackupConfig()
    _need(isinstance(raw, dict) and set(raw) <= _BACKUP_KEYS, "backup: unknown keys")
    d = BackupConfig()

    def folder(key, allow_none):
        v = raw.get(key, getattr(d, key))
        if v is None and allow_none:
            return None
        _need(isinstance(v, str) and _BACKUP_DIR.match(v) and ".." not in re.split(r"[\\/]+", v),
              "backup: %s must be an absolute folder on a drive (no network path)" % key)
        return v.replace("/", "\\").rstrip("\\")
    keep = raw.get("keep", d.keep)
    _need(isinstance(keep, int) and not isinstance(keep, bool) and 1 <= keep <= 100, "backup: keep must be 1..100")
    local, off = folder("local_dir", False), folder("offsite_dir", True)
    _need(off is None or off.lower() != local.lower(), "backup: the offsite folder must differ from the local one")
    return BackupConfig(local_dir=local, keep=keep, offsite_dir=off)


def load(source=None):
    """A validated Config from a dict, a JSON file path, or the shipped default. Raises ConfigError."""
    origin = "dict"
    if source is None:
        source = DEFAULT_CONFIG
    if isinstance(source, (str, os.PathLike)):
        origin = str(source)
        try:
            with open(source, "rb") as f:
                raw = f.read(MAX_CONFIG_BYTES + 1)
        except OSError as ex:
            raise ConfigError("config unreadable: %s" % type(ex).__name__)
        _need(len(raw) <= MAX_CONFIG_BYTES, "config is too big")
        try:
            source = json.loads(raw.decode("utf-8-sig"))
        except (UnicodeDecodeError, ValueError):
            raise ConfigError("config is not valid JSON")
    _need(isinstance(source, dict), "config must be an object")
    _need(set(source) <= _TOP_KEYS, "unknown top-level keys %s" % sorted(set(source) - _TOP_KEYS))
    sp = source.get("spend_policy")
    _need(isinstance(sp, dict) and set(sp) == {"max_usd", "until"} and _zero(sp.get("max_usd"))
          and sp.get("until") == SPEND_UNTIL,
          'spend_policy must be {"max_usd": 0, "until": "v1"}: paid routing is refused until v1 (D25 #4)')
    raw_p = source.get("providers")
    _need(isinstance(raw_p, dict), "providers must be an object")
    providers = {pid: _provider(pid, d) for pid, d in raw_p.items()}
    raw_l = source.get("lanes")
    _need(isinstance(raw_l, dict), "lanes must be an object")
    lanes = {lid: _lane(lid, d, providers) for lid, d in raw_l.items()}
    agents, root = _agents(source.get("agents"))
    purposes = source.get("purposes", [])
    _need(isinstance(purposes, list) and all(isinstance(x, str) and _PURPOSE.match(x) for x in purposes),
          "purposes must be a list of short lower-case labels")
    prof = source.get("permissions_profile", "live")
    _need(isinstance(prof, str) and len(prof) <= 16, "permissions_profile must be \"live\" or \"dev\"")
    from . import permissions
    prof = permissions.configure(prof)  # F0 (D107): config only; an unknown name is live
    return Config(permissions_profile=prof, providers=providers, lanes=lanes, agents=agents, purposes=frozenset(purposes),
                  spend_max_usd=0, spend_until=SPEND_UNTIL, root_agent=root, sources=(origin,),
                  alerts=_alerts(source.get("alerts")), backup=_backup(source.get("backup")),
                  outbound=_outbound(source.get("outbound")), prospecting=_prospecting(source.get("prospecting")))
