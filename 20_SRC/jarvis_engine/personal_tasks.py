"""Local, user-owned tasks and reminders. Kept separate from agent job recovery."""
import hashlib
import json
import re
import time
import uuid
from datetime import datetime, timezone

DEFAULTS = {"default_reminder_minutes": 15, "quiet_start": "22:00", "quiet_end": "08:00",
            "notifications": True, "retention_days": 90, "missed_behavior": "deliver"}
PRIORITIES = {"low", "normal", "high"}
SOURCES = {"manual", "gmail_fixture", "jarvis_result"}
VIEWS = {"today", "upcoming", "overdue", "snoozed", "completed", "all"}


def _now():
    return datetime.now(timezone.utc)


def _iso(value=None):
    value = value or _now()
    if value.tzinfo is None:
        raise ValueError("A timezone is required.")
    return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _parse(value, optional=False):
    if value is None and optional:
        return None
    if not isinstance(value, str) or len(value) > 64:
        raise ValueError("Use a valid date and time.")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise ValueError("Use a valid date and time.")
    if parsed.tzinfo is None:
        raise ValueError("Date and time must include a timezone offset.")
    return _iso(parsed)


def _mapping(cursor, row):
    return dict(zip((column[0] for column in cursor.description), row))


def settings(conn):
    result = dict(DEFAULTS)
    for key, value in conn.execute("SELECT key,value FROM personal_task_settings"):
        if key not in result:
            continue
        try:
            result[key] = json.loads(value)
        except (TypeError, ValueError):
            pass
    return result


def update_settings(conn, body):
    if not isinstance(body, dict) or set(body) - set(DEFAULTS):
        raise ValueError("Unknown task setting.")
    merged = settings(conn)
    merged.update(body)
    mins = merged["default_reminder_minutes"]
    retention = merged["retention_days"]
    if type(mins) is not int or not 0 <= mins <= 10080:
        raise ValueError("Default reminder must be from 0 to 10080 minutes.")
    if type(retention) is not int or not 1 <= retention <= 3650:
        raise ValueError("Completed task retention must be from 1 to 3650 days.")
    for key in ("quiet_start", "quiet_end"):
        if not isinstance(merged[key], str) or not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", merged[key]):
            raise ValueError("Quiet hours must use 24-hour HH:MM times.")
    if type(merged["notifications"]) is not bool:
        raise ValueError("Task notifications must be true or false.")
    if merged["missed_behavior"] not in ("deliver", "skip"):
        raise ValueError("Missed reminder behavior must be deliver or skip.")
    for key, value in body.items():
        conn.execute("INSERT INTO personal_task_settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                     (key, json.dumps(value, separators=(",", ":"))))
    return merged


def _dedupe(title, due):
    text = " ".join(title.casefold().split()) + "\0" + (due or "")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def create(conn, body):
    if not isinstance(body, dict):
        raise ValueError("Task must be an object.")
    title = body.get("title")
    notes = body.get("notes", "")
    source = body.get("source_type", "manual")
    ref = body.get("source_reference")
    priority = body.get("priority", "normal")
    zone = body.get("timezone") or "local"
    due = _parse(body.get("due_utc"), optional=True)
    if not isinstance(title, str) or not title.strip() or len(title.strip()) > 200:
        raise ValueError("Task title is required (up to 200 characters).")
    if not isinstance(notes, str) or len(notes) > 4000:
        raise ValueError("Notes must be at most 4000 characters.")
    if not isinstance(source, str) or source not in SOURCES or not isinstance(priority, str) or priority not in PRIORITIES:
        raise ValueError("Task source or priority is not supported.")
    if ref is not None and (not isinstance(ref, str) or len(ref) > 200):
        raise ValueError("Task source reference is too long.")
    if not isinstance(zone, str) or len(zone) > 100 or any(ord(c) < 32 for c in zone):
        raise ValueError("Timezone name is invalid.")
    now = _iso()
    minutes = body.get("reminder_minutes", settings(conn)["default_reminder_minutes"])
    if type(minutes) is not int or not 0 <= minutes <= 10080:
        raise ValueError("Reminder lead time must be from 0 to 10080 minutes.")
    reminder = None
    if due and minutes:
        from datetime import timedelta
        reminder = _iso(datetime.fromisoformat(due.replace("Z", "+00:00")) - timedelta(minutes=minutes))
    elif due:
        reminder = due
    dedupe = _dedupe(title.strip(), due)
    old = conn.execute("SELECT id FROM personal_task WHERE active_dedupe=?", (dedupe,)).fetchone()
    if old:
        return {"id": old[0], "duplicate": True}
    ident = uuid.uuid4().hex
    conn.execute("INSERT INTO personal_task(id,title,notes,source_type,source_reference,due_utc,timezone,priority,status,created_at,updated_at,reminder_utc,active_dedupe) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                 (ident, title.strip(), notes, source, ref, due, zone, priority, "open", now, now, reminder, dedupe))
    return {"id": ident, "duplicate": False}


def _get(conn, ident):
    if not isinstance(ident, str) or not re.fullmatch(r"[a-f0-9]{32}", ident):
        raise ValueError("Task not found.")
    cursor = conn.execute("SELECT * FROM personal_task WHERE id=?", (ident,))
    row = cursor.fetchone()
    if not row:
        raise ValueError("Task not found.")
    return _mapping(cursor, row)


def edit(conn, body):
    task = _get(conn, body.get("id"))
    if task["status"] in ("completed", "dismissed"):
        raise ValueError("Reopen this task before editing it.")
    values = {k: body.get(k, task[k]) for k in ("title", "notes", "priority", "timezone", "source_type", "source_reference")}
    values["due_utc"] = _parse(body.get("due_utc", task["due_utc"]), optional=True)
    values["title"] = values["title"].strip() if isinstance(values["title"], str) else ""
    if not values["title"] or len(values["title"]) > 200 or not isinstance(values["notes"], str) or len(values["notes"]) > 4000:
        raise ValueError("Task title or notes are invalid.")
    if not isinstance(values["priority"], str) or values["priority"] not in PRIORITIES or not isinstance(values["source_type"], str) or values["source_type"] not in SOURCES:
        raise ValueError("Task priority or source is not supported.")
    if not isinstance(values["timezone"], str) or not values["timezone"] or len(values["timezone"]) > 100:
        raise ValueError("Task timezone is invalid.")
    if values["source_reference"] is not None and (not isinstance(values["source_reference"], str) or len(values["source_reference"]) > 200):
        raise ValueError("Task source reference is too long.")
    dedupe = _dedupe(values["title"], values["due_utc"])
    conflict = conn.execute("SELECT id FROM personal_task WHERE active_dedupe=? AND id<>?", (dedupe, task["id"])).fetchone()
    if conflict:
        raise ValueError("An active task with the same title and due time already exists.")
    mins = body.get("reminder_minutes", settings(conn)["default_reminder_minutes"])
    if type(mins) is not int or not 0 <= mins <= 10080:
        raise ValueError("Reminder lead time must be from 0 to 10080 minutes.")
    due = values["due_utc"]
    reminder = None
    if due:
        from datetime import timedelta
        reminder = _iso(datetime.fromisoformat(due.replace("Z", "+00:00")) - timedelta(minutes=mins))
    conn.execute("DELETE FROM personal_task_delivery WHERE task_id=?", (task["id"],))
    now = _iso()
    conn.execute("UPDATE personal_task SET title=?,notes=?,priority=?,timezone=?,source_type=?,source_reference=?,due_utc=?,updated_at=?,reminder_utc=?,snoozed_until=NULL,status='open',active_dedupe=? WHERE id=?",
                 (values["title"], values["notes"], values["priority"], values["timezone"], values["source_type"], values["source_reference"], due, now, reminder, dedupe, task["id"]))
    return _get(conn, task["id"])


def act(conn, body):
    if not isinstance(body, dict):
        raise ValueError("Task action must be an object.")
    action = body.get("action")
    if action == "create":
        return create(conn, body)
    if action == "settings":
        return {"settings": update_settings(conn, body.get("settings"))}
    if action == "edit":
        return edit(conn, body)
    task = _get(conn, body.get("id"))
    now = _iso()
    if action == "complete":
        conn.execute("UPDATE personal_task SET status='completed',updated_at=?,active_dedupe=NULL,snoozed_until=NULL,reminder_utc=NULL WHERE id=?", (now, task["id"]))
    elif action == "reopen":
        dedupe = _dedupe(task["title"], task["due_utc"])
        if conn.execute("SELECT 1 FROM personal_task WHERE active_dedupe=?", (dedupe,)).fetchone():
            raise ValueError("A matching active task already exists.")
        due = task["due_utc"]
        reminder = None
        if due:
            from datetime import timedelta
            reminder = _iso(datetime.fromisoformat(due.replace("Z", "+00:00")) - timedelta(minutes=settings(conn)["default_reminder_minutes"]))
        conn.execute("DELETE FROM personal_task_delivery WHERE task_id=?", (task["id"],))
        conn.execute("UPDATE personal_task SET status='open',updated_at=?,active_dedupe=?,reminder_dismissed=0,reminder_utc=? WHERE id=?", (now, dedupe, reminder, task["id"]))
    elif action == "snooze":
        until = _parse(body.get("until_utc"))
        if until <= now:
            raise ValueError("Snooze time must be in the future.")
        conn.execute("DELETE FROM personal_task_delivery WHERE task_id=?", (task["id"],))
        conn.execute("UPDATE personal_task SET status='snoozed',updated_at=?,snoozed_until=?,reminder_utc=?,reminder_dismissed=0 WHERE id=?", (now, until, until, task["id"]))
    elif action == "dismiss_reminder":
        conn.execute("DELETE FROM personal_task_delivery WHERE task_id=?", (task["id"],))
        conn.execute("UPDATE personal_task SET updated_at=?,reminder_utc=NULL,reminder_dismissed=1 WHERE id=?", (now, task["id"]))
    elif action == "delete":
        conn.execute("DELETE FROM personal_task_delivery WHERE task_id=?", (task["id"],))
        conn.execute("DELETE FROM personal_task WHERE id=?", (task["id"],))
        return {"deleted": True, "id": task["id"]}
    else:
        raise ValueError("Task action is not supported.")
    return _get(conn, task["id"])


def list_tasks(conn, view="all", now=None, maintain=True):
    if view not in VIEWS:
        raise ValueError("Task view is not supported.")
    now = now or _now()
    now_s = _iso(now)
    cursor = conn.execute("SELECT * FROM personal_task ORDER BY COALESCE(due_utc,'9999'),created_at DESC LIMIT 1000")
    rows = [_mapping(cursor, row) for row in cursor]
    today = now.date()
    out = []
    for row in rows:
        due = datetime.fromisoformat(row["due_utc"].replace("Z", "+00:00")) if row["due_utc"] else None
        state = row["status"]
        is_overdue = bool(due and due < now and state in ("open", "snoozed"))
        if state == "snoozed" and row["snoozed_until"] and row["snoozed_until"] <= now_s:
            if maintain:
                conn.execute("UPDATE personal_task SET status='open',snoozed_until=NULL,updated_at=? WHERE id=?", (now_s, row["id"]))
            row["status"] = state = "open"
        local_due = due.astimezone() if due else None
        matches = ((view == "all" and state != "dismissed") or (view == "completed" and state == "completed") or
                   (view == "snoozed" and state == "snoozed") or
                   (view == "overdue" and is_overdue) or
                   (view == "today" and state in ("open", "snoozed") and (local_due is None or local_due.date() == today)) or
                   (view == "upcoming" and state in ("open", "snoozed") and local_due and local_due.date() > today))
        if matches:
            row["overdue"] = is_overdue
            out.append(row)
    retention = settings(conn)["retention_days"]
    # Retention is bounded and applied during normal reads; active tasks are never purged.
    from datetime import timedelta
    expiry = _iso(now - timedelta(days=retention))
    if maintain:
        conn.execute("DELETE FROM personal_task_delivery WHERE task_id IN (SELECT id FROM personal_task WHERE status='completed' AND updated_at<?)", (expiry,))
        conn.execute("DELETE FROM personal_task WHERE status IN ('completed','dismissed') AND updated_at<?", (expiry,))
    return out[:500]


def claim_notifications(conn, now=None, local_minutes=None):
    """Claim each due reminder once, honoring local quiet hours and missed-reminder policy."""
    now = now or _now()
    now_s = _iso(now)
    cfg = settings(conn)
    from datetime import timedelta
    expiry = _iso(now - timedelta(days=cfg["retention_days"]))
    conn.execute("DELETE FROM personal_task_delivery WHERE task_id IN (SELECT id FROM personal_task WHERE status='completed' AND updated_at<?)", (expiry,))
    conn.execute("DELETE FROM personal_task WHERE status IN ('completed','dismissed') AND updated_at<?", (expiry,))
    if not cfg["notifications"]:
        return []
    if local_minutes is None:
        local_minutes = time.localtime().tm_hour * 60 + time.localtime().tm_min
    start = int(cfg["quiet_start"][:2]) * 60 + int(cfg["quiet_start"][3:])
    end = int(cfg["quiet_end"][:2]) * 60 + int(cfg["quiet_end"][3:])
    quiet = (False if start == end else
             start <= local_minutes < end if start < end else (local_minutes >= start or local_minutes < end))
    if quiet:
        return []
    cursor = conn.execute("SELECT t.id,t.title,t.notes,t.reminder_utc,t.due_utc FROM personal_task t WHERE t.status IN ('open','snoozed') AND t.reminder_dismissed=0 AND t.reminder_utc IS NOT NULL AND t.reminder_utc<=? AND NOT EXISTS (SELECT 1 FROM personal_task_delivery d WHERE d.task_id=t.id AND d.reminder_utc=t.reminder_utc) ORDER BY t.reminder_utc LIMIT 1", (now_s,))
    rows = [_mapping(cursor, row) for row in cursor.fetchall()]
    out = []
    for row in rows:
        if cfg["missed_behavior"] == "skip" and row["due_utc"] and row["due_utc"] < now_s:
            conn.execute("UPDATE personal_task SET reminder_utc=NULL,reminder_dismissed=1,updated_at=? WHERE id=?", (now_s, row["id"]))
            continue
        cur = conn.execute("INSERT OR IGNORE INTO personal_task_delivery(task_id,reminder_utc,delivered_at) VALUES(?,?,?)",
                           (row["id"], row["reminder_utc"], now_s))
        if cur.rowcount == 1:
            out.append({"id": row["id"], "title": row["title"], "reminder_utc": row["reminder_utc"]})
    return out
