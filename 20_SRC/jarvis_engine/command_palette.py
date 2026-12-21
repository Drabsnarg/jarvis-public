"""Bounded local command-palette preferences. Action IDs are data, never executable input."""
import json
import re

DEFAULTS = {"shortcut": "Ctrl+Alt+Space", "history_enabled": True, "startup": "dashboard",
            "groups": ["actions", "pages", "settings", "tasks", "notifications", "health", "context", "connectors"],
            "favorites": [], "recent": [], "shortcut_state": "unknown"}
GROUPS = set(DEFAULTS["groups"])
ACTION_IDS = {"today", "now", "evening", "daily-brief", "gmail", "calendar", "search", "research", "monitor", "backup", "files", "automation", "settings", "notify", "board", "chat", "agents", "health", "create-task", "palette-settings", "pause-all", "resume-all", "backup-now", "test-alert", "recenter", "edit-layout", "theme", "refresh"}
ACTION_IDS.update("page:" + x for x in ("chat", "situation", "research", "notify", "board", "agents", "settings", "health"))
ACTION_IDS.update("setting:" + x for x in ("set-connectors", "set-brain", "set-providers", "set-appearance", "set-calls", "set-memory", "set-skills", "set-profiles", "set-backups", "set-alerts", "set-scripts"))
SHORTCUT = re.compile(r"^(?:(?:Ctrl|Alt|Shift|Win)\+){1,3}(?:[A-Z0-9]|F(?:[1-9]|1[0-2])|Space)$")
SPHERE_ID = re.compile(r"^sphere:[A-Za-z0-9][A-Za-z0-9:_-]{0,95}$")


def _action_id(value):
    return isinstance(value, str) and (value in ACTION_IDS or SPHERE_ID.fullmatch(value) is not None)


def load(conn):
    row = conn.execute("SELECT value FROM command_palette_settings WHERE id=1").fetchone()
    try:
        value = json.loads(row[0]) if row else {}
    except (TypeError, ValueError):
        value = {}
    out = dict(DEFAULTS)
    if isinstance(value, dict):
        out.update({k: v for k, v in value.items() if k in DEFAULTS})
    out["favorites"] = [x for x in out["favorites"] if _action_id(x)][:30] if isinstance(out["favorites"], list) else []
    out["recent"] = [x for x in out["recent"] if _action_id(x)][:20] if isinstance(out["recent"], list) else []
    out["groups"] = [x for x in out["groups"] if x in GROUPS] if isinstance(out["groups"], list) else list(DEFAULTS["groups"])
    if not SHORTCUT.fullmatch(str(out["shortcut"])): out["shortcut"] = DEFAULTS["shortcut"]
    if out["startup"] not in ("dashboard", "palette"): out["startup"] = "dashboard"
    if out["shortcut_state"] not in ("unknown", "active", "conflict", "disabled"): out["shortcut_state"] = "unknown"
    out["history_enabled"] = out["history_enabled"] is True
    return out


def save(conn, body):
    if not isinstance(body, dict) or set(body) != {"settings"} or not isinstance(body["settings"], dict):
        raise ValueError("Palette settings are invalid.")
    raw = body["settings"]
    if set(raw) - {"shortcut", "history_enabled", "startup", "groups", "favorites", "recent"}:
        raise ValueError("Palette settings contain an unsupported field.")
    current = load(conn)
    new = dict(current)
    new.update(raw)
    if not isinstance(new["shortcut"], str) or not SHORTCUT.fullmatch(new["shortcut"]): raise ValueError("Use a shortcut such as Ctrl+Alt+Space.")
    mods = new["shortcut"].split("+")[:-1]
    if len(set(mods)) != len(mods): raise ValueError("A shortcut cannot repeat a modifier.")
    if new["shortcut"] != current["shortcut"]: new["shortcut_state"] = "unknown"
    if type(new["history_enabled"]) is not bool: raise ValueError("History setting must be true or false.")
    if new["startup"] not in ("dashboard", "palette"): raise ValueError("Startup behavior is invalid.")
    for field, limit in (("groups", len(GROUPS)), ("favorites", 30), ("recent", 20)):
        values = new[field]
        allowed = GROUPS if field == "groups" else None
        if not isinstance(values, list) or len(values) > limit or any(not isinstance(v, str) or (v not in allowed if allowed is not None else not _action_id(v)) for v in values):
            raise ValueError("Palette %s are invalid." % field)
        new[field] = list(dict.fromkeys(values))
    conn.execute("UPDATE command_palette_settings SET value=?,updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id=1",
                 (json.dumps(new, sort_keys=True, separators=(",", ":")),))
    return new


def record(conn, action_id):
    if not _action_id(action_id): return load(conn)
    value = load(conn)
    if value["history_enabled"]:
        value["recent"] = [action_id] + [x for x in value["recent"] if x != action_id]
        value["recent"] = value["recent"][:20]
        conn.execute("UPDATE command_palette_settings SET value=?,updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id=1",
                     (json.dumps(value, sort_keys=True, separators=(",", ":")),))
    return value


def shortcut_state(conn, state):
    if state not in ("unknown", "active", "conflict", "disabled"): raise ValueError("Shortcut state is invalid.")
    value = load(conn); value["shortcut_state"] = state
    conn.execute("UPDATE command_palette_settings SET value=?,updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id=1",
                 (json.dumps(value, sort_keys=True, separators=(",", ":")),))
    return value
