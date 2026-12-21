"""Shared local notification inbox. Notifications describe work; they never execute it."""
import json
import time
import uuid
from datetime import datetime, timezone

PRIORITIES = {"low", "normal", "high", "critical"}
STATES = {"current", "stale", "unavailable", "resolved", "error"}
DEFAULTS = {"quiet_start": "22:00", "quiet_end": "08:00", "retention_days": 90, "rate_per_minute": 12}


def _iso(now=None):
    return datetime.fromtimestamp(time.time() if now is None else now, timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def settings(conn):
    out = dict(DEFAULTS)
    for key, raw in conn.execute("SELECT key,value FROM notification_settings"):
        if key in out:
            try:
                out[key] = json.loads(raw)
            except (TypeError, ValueError):
                pass
    return out


def update_settings(conn, values):
    import re
    if not isinstance(values, dict) or set(values) - set(DEFAULTS):
        raise ValueError("Unknown notification setting.")
    merged = settings(conn)
    merged.update(values)
    for name in ("quiet_start", "quiet_end"):
        if not isinstance(merged[name], str) or not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", merged[name]):
            raise ValueError("Quiet hours must use 24-hour HH:MM times.")
    if type(merged["retention_days"]) is not int or not 1 <= merged["retention_days"] <= 3650:
        raise ValueError("Notification retention must be from 1 to 3650 days.")
    if type(merged["rate_per_minute"]) is not int or not 1 <= merged["rate_per_minute"] <= 120:
        raise ValueError("Notification rate limit must be from 1 to 120 per minute.")
    for key in values:
        conn.execute("INSERT INTO notification_settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                     (key, json.dumps(merged[key], separators=(",", ":"))))
    return merged


def quiet_now(cfg, local_minutes=None):
    if local_minutes is None:
        local = time.localtime()
        local_minutes = local.tm_hour * 60 + local.tm_min
    start = int(cfg["quiet_start"][:2]) * 60 + int(cfg["quiet_start"][3:])
    end = int(cfg["quiet_end"][:2]) * 60 + int(cfg["quiet_end"][3:])
    return False if start == end else (start <= local_minutes < end if start < end else local_minutes >= start or local_minutes < end)


def emit(conn, *, priority="normal", category, source, source_key, title, explanation,
         state="current", now=None, rate_limit=True):
    if priority not in PRIORITIES or state not in STATES:
        raise ValueError("Notification priority or state is invalid.")
    fields = (category, source, source_key, title, explanation)
    if any(not isinstance(v, str) or not v.strip() or len(v) > limit for v, limit in zip(fields, (64, 64, 256, 240, 1000))):
        raise ValueError("Notification fields are invalid or too long.")
    stamp = _iso(now)
    current = conn.execute("SELECT id,last_seen_at,duplicate_count FROM notification WHERE source=? AND source_key=? AND source_state!='resolved' ORDER BY created_at DESC LIMIT 1", (source, source_key)).fetchone()
    if current:
        older_than_minute = current[1] < _iso((time.time() if now is None else now) - 60)
        conn.execute("UPDATE notification SET last_seen_at=?,duplicate_count=?,priority=?,category=?,title=?,explanation=?,source_state=? WHERE id=?",
                     (stamp, current[2] + (1 if older_than_minute else 0), priority, category, title.strip(), explanation.strip(), state, current[0]))
        return {"id": current[0], "created": False}
    cfg = settings(conn)
    if rate_limit:
        since = _iso((time.time() if now is None else now) - 60)
        count = conn.execute("SELECT COUNT(*) FROM notification WHERE created_at>=?", (since,)).fetchone()[0]
        if count >= cfg["rate_per_minute"]:
            return {"id": None, "created": False, "rate_limited": True}
    ident = uuid.uuid4().hex
    conn.execute("INSERT INTO notification(id,priority,category,source,source_key,title,explanation,source_state,created_at,last_seen_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
                 (ident, priority, category, source, source_key, title.strip(), explanation.strip(), state, stamp, stamp))
    return {"id": ident, "created": True}


def sync_monitor(conn, warnings, now=None):
    seen = set()
    for warning in warnings:
        key = warning.get("key")
        if not isinstance(key, str) or not key or len(key) > 200:
            continue
        seen.add(key)
        severity = warning.get("severity")
        emit(conn, priority="critical" if severity == "critical" else "high", category="system",
             source="system_monitor", source_key=key, title="System Monitor warning",
             explanation=warning.get("message") or "System Monitor reported a warning.",
             state="stale" if warning.get("key", "").startswith("telemetry_stale") else "current", now=now)
    stamp = _iso(now)
    rows = conn.execute("SELECT id,source_key FROM notification WHERE source='system_monitor' AND source_key NOT LIKE 'legacy-alert-%' AND source_state NOT IN ('resolved','error')").fetchall()
    for ident, key in rows:
        if key not in seen:
            conn.execute("UPDATE notification SET source_state='resolved',resolved_at=?,last_seen_at=? WHERE id=?", (stamp, stamp, ident))


def resolve_source(conn, source, source_key, now=None):
    stamp = _iso(now)
    conn.execute("UPDATE notification SET source_state='resolved',resolved_at=?,last_seen_at=? WHERE source=? AND source_key=? AND source_state!='resolved'",
                 (stamp, stamp, source, source_key))


def ingest_task_reminders(conn, reminders, now=None):
    out = []
    for item in reminders:
        ident = item.get("id")
        reminder = item.get("reminder_utc")
        title = item.get("title")
        if not all(isinstance(v, str) and v for v in (ident, reminder, title)):
            continue
        result = emit(conn, priority="normal", category="task", source="personal_tasks",
                      source_key=ident + ":" + reminder, title=title,
                      explanation="A personal task reminder is due.", now=now)
        if result["created"]:
            out.append({"id": result["id"], "title": title})
    return out


def list_items(conn, *, limit=100, now=None, maintain=True):
    if type(limit) is not int or not 1 <= limit <= 500:
        raise ValueError("Notification result limit is invalid.")
    current = time.time() if now is None else now
    cfg = settings(conn)
    cutoff = _iso(current - cfg["retention_days"] * 86400)
    now_iso = _iso(current)
    if maintain:
        conn.execute("DELETE FROM notification WHERE created_at<? AND (source_state='resolved' OR dismissed_at IS NOT NULL OR (read_at IS NOT NULL AND (snoozed_until IS NULL OR snoozed_until<=?)))", (cutoff, now_iso))
    rows = conn.execute("SELECT id,priority,category,source,source_key,title,explanation,source_state,created_at,last_seen_at,read_at,snoozed_until,dismissed_at,resolved_at,duplicate_count FROM notification WHERE dismissed_at IS NULL ORDER BY CASE priority WHEN 'critical' THEN 0 WHEN 'high' THEN 1 WHEN 'normal' THEN 2 ELSE 3 END,created_at DESC LIMIT ?", (limit,)).fetchall()
    names = ("id", "priority", "category", "source", "source_key", "title", "explanation", "state", "timestamp", "last_seen_at", "read_at", "snoozed_until", "dismissed_at", "resolved_at", "duplicate_count")
    items = [dict(zip(names, row)) for row in rows]
    for item in items:
        item["unread"] = item["read_at"] is None and item["state"] != "resolved" and (not item["snoozed_until"] or item["snoozed_until"] <= now_iso)
    return {"items": items, "unread": sum(1 for item in items if item["unread"]), "connected": True,
            "state": "current" if items else "empty", "settings": cfg, "generated_at": now_iso}


def act(conn, body, now=None):
    if not isinstance(body, dict) or not isinstance(body.get("action"), str):
        raise ValueError("Notification action is invalid.")
    action = body["action"]
    stamp = _iso(now)
    if action == "settings" and set(body) == {"action", "settings"}:
        return {"settings": update_settings(conn, body.get("settings"))}
    if action == "dismiss_all_read" and set(body) == {"action"}:
        cur = conn.execute("UPDATE notification SET dismissed_at=? WHERE read_at IS NOT NULL AND dismissed_at IS NULL", (stamp,))
        return {"dismissed": cur.rowcount}
    ident = body.get("id")
    if not isinstance(ident, str) or len(ident) > 64:
        raise ValueError("Notification was not found.")
    row = conn.execute("SELECT id FROM notification WHERE id=? AND dismissed_at IS NULL", (ident,)).fetchone()
    if not row:
        raise ValueError("Notification was not found.")
    if action == "read" and set(body) == {"action", "id"}:
        conn.execute("UPDATE notification SET read_at=COALESCE(read_at,?),snoozed_until=NULL WHERE id=?", (stamp, ident))
    elif action == "snooze" and set(body) == {"action", "id", "until_utc"}:
        from .personal_tasks import _parse
        until = _parse(body["until_utc"])
        if until <= stamp:
            raise ValueError("Snooze time must be in the future.")
        conn.execute("UPDATE notification SET snoozed_until=? WHERE id=?", (until, ident))
    elif action == "dismiss" and set(body) == {"action", "id"}:
        conn.execute("UPDATE notification SET dismissed_at=?,read_at=COALESCE(read_at,?) WHERE id=?", (stamp, stamp, ident))
    else:
        raise ValueError("Notification action is not supported.")
    return {"id": ident, "action": action}


def unread_count(conn, now=None):
    stamp = _iso(now)
    return conn.execute("SELECT COUNT(*) FROM notification WHERE read_at IS NULL AND dismissed_at IS NULL AND source_state!='resolved' AND (snoozed_until IS NULL OR snoozed_until<=?)", (stamp,)).fetchone()[0]
