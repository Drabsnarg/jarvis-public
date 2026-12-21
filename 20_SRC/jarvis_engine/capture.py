"""Small local capture inbox for ideas, tasks, commitments and observations."""
import re
import uuid
from datetime import datetime, timezone

CATEGORIES = {"idea", "task", "commitment", "contact", "customer_observation", "expense_reminder", "problem"}
STATUSES = {"captured", "active", "done", "dismissed"}


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def add(conn, body):
    if not isinstance(body, dict) or set(body) - {"content", "category", "source", "project", "contact", "contact_id"}:
        raise ValueError("Capture fields are invalid.")
    content, category = body.get("content"), body.get("category", "idea")
    source = body.get("source", "dashboard")
    project, contact = body.get("project", ""), body.get("contact", "")
    contact_id=body.get("contact_id")
    if not isinstance(content, str) or not content.strip() or len(content.strip()) > 1000:
        raise ValueError("Enter a short capture (up to 1000 characters).")
    if category not in CATEGORIES or source not in ("dashboard", "palette", "gmail", "situation"):
        raise ValueError("Capture category or source is unsupported.")
    if not isinstance(project, str) or len(project) > 120 or not isinstance(contact, str) or len(contact) > 120:
        raise ValueError("Project and contact labels are limited to 120 characters.")
    if contact_id is not None and (not isinstance(contact_id,str) or not conn.execute("SELECT 1 FROM contact WHERE id=?",(contact_id,)).fetchone()):raise ValueError("Choose an existing contact or leave it unlinked.")
    stamp, ident, title = _now(), uuid.uuid4().hex, content.strip()
    linked_task = None
    if category == "task":
        from . import personal_tasks
        linked_task = personal_tasks.create(conn, {"title": title[:200], "notes": title[200:],
            "source_type": "manual", "source_reference": "capture:" + ident, "timezone": "local"})["id"]
        if contact_id:conn.execute("UPDATE personal_task SET contact_id=? WHERE id=?",(contact_id,linked_task))
    conn.execute("INSERT INTO capture_item(id,content,category,status,source,created_at,updated_at,project,contact,linked_task_id,contact_id) VALUES(?,?,?,'captured',?,?,?,?,?,?,?)",
                 (ident, title, category, source, stamp, stamp, project.strip(), contact.strip(), linked_task,contact_id))
    return {"id": ident, "content": title, "category": category, "status": "captured", "source": source,
            "created_at": stamp, "updated_at": stamp, "project": project.strip(), "contact": contact.strip(), "contact_id":contact_id,"linked_task_id": linked_task}


def list_items(conn, limit=100, status=None):
    if type(limit) is not int or not 1 <= limit <= 200 or (status is not None and status not in STATUSES):
        raise ValueError("Capture filter is invalid.")
    sql = "SELECT id,content,category,status,source,created_at,updated_at,project,contact,linked_task_id,contact_id FROM capture_item"
    args = ()
    if status:
        sql += " WHERE status=?"
        args = (status,)
    sql += " ORDER BY created_at DESC,id DESC LIMIT ?"
    return [dict(zip((d[0] for d in cur.description), row)) for cur in [conn.execute(sql, (*args, limit))] for row in cur.fetchall()]


def update(conn, ident, body):
    if not isinstance(body, dict) or set(body) - {"content", "category", "status", "project", "contact", "contact_id"}:
        raise ValueError("Capture update is invalid.")
    row = conn.execute("SELECT id,content,category,status,project,contact,contact_id FROM capture_item WHERE id=?", (ident,)).fetchone()
    if not row:
        raise ValueError("Capture item was not found.")
    names = ("content", "category", "status", "project", "contact", "contact_id")
    value = dict(zip(names, row[1:]))
    value.update(body)
    if not isinstance(value["content"], str) or not value["content"].strip() or len(value["content"].strip()) > 1000:
        raise ValueError("Capture text is invalid.")
    if value["category"] not in CATEGORIES or value["status"] not in STATUSES:
        raise ValueError("Capture category or status is invalid.")
    if any(not isinstance(value[k], str) or len(value[k]) > 120 for k in ("project", "contact")):
        raise ValueError("Project and contact labels are limited to 120 characters.")
    if value["contact_id"] is not None and (not isinstance(value["contact_id"],str) or not conn.execute("SELECT 1 FROM contact WHERE id=?",(value["contact_id"],)).fetchone()):raise ValueError("Choose an existing contact or leave it unlinked.")
    stamp = _now()
    conn.execute("UPDATE capture_item SET content=?,category=?,status=?,project=?,contact=?,contact_id=?,updated_at=? WHERE id=?",
                 (value["content"].strip(), value["category"], value["status"], value["project"].strip(), value["contact"].strip(),value["contact_id"],stamp, ident))
    return next(x for x in list_items(conn, 200) if x["id"] == ident)
