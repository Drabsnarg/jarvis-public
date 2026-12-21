"""Production stdio MCP. Read-only, rooted only in folders explicitly configured by CJ."""
import datetime as dt
import json
import os
import re
import stat
import time
from . import control, dashboard

_CTRL = re.compile(r"[\x00-\x1f\x7f-\x9f]+")
_SECRET_VALUE = re.compile(r"(?i)(?:api[_-]?key|client[_-]?secret|token|password|credential|secret)\s*[:=]\s*[^\s,;]+")
_EMAIL = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I)
TOOL_NAMES = ("jarvis_health", "today_status", "project_summary", "recent_files", "upcoming_tasks",
              "connector_status", "storage_warnings", "pending_reviews", "recent_failures", "draft_task_proposal")
SOURCE_KEYS = ("health", "project_status", "recent_files", "tasks", "connectors", "storage", "reviews", "failures", "drafts")
DEFAULT_SETTINGS = {"allowed_folders": [], "sources": {"health": True, "project_status": True,
    "recent_files": False, "tasks": True, "connectors": True, "storage": True,
    "reviews": True, "failures": True, "drafts": True}, "recency_days": 14}
_SECRET_NAME = re.compile(r"(?:secret|credential|password|token|oauth|private|config|\.env|authorized[_-]?keys?|id[_-]?rsa|\.pem|\.key|\.pfx)", re.I)
SCHEMAS = {
    name: {"type": "object", "properties": {}, "additionalProperties": False}
    for name in TOOL_NAMES if name != "draft_task_proposal"
}
SCHEMAS["draft_task_proposal"] = {"type": "object", "properties": {"title": {"type": "string"},
    "reason": {"type": "string"}}, "required": ["title", "reason"], "additionalProperties": False}


def _safe(value, limit=120):
    text = _CTRL.sub(" ", str(value or ""))
    text = _SECRET_VALUE.sub("[redacted]", text)
    text = _EMAIL.sub("[redacted email]", text)
    return " ".join(text.split())[:limit]


def load_settings(conn):
    row = conn.execute("SELECT value FROM local_context_settings WHERE id=1").fetchone()
    if not row:
        return {"allowed_folders": [], "sources": dict(DEFAULT_SETTINGS["sources"]), "recency_days": 14}
    try:
        value = json.loads(row[0])
        return validate_settings(value, require_existing=False)
    except (TypeError, ValueError):
        return {"allowed_folders": [], "sources": dict(DEFAULT_SETTINGS["sources"]), "recency_days": 14}


def _safe_root(path, require_existing=True):
    if not isinstance(path, str) or not path or len(path) > 512 or "\0" in path:
        raise ValueError("Folder path is invalid.")
    if not os.path.isabs(path) or path.startswith(("\\\\", "//")):
        raise ValueError("Only absolute local folder paths are allowed.")
    full = os.path.abspath(path)
    drive, tail = os.path.splitdrive(full)
    if not drive or os.path.normpath(full).rstrip("\\/") == drive.rstrip("\\/"):
        raise ValueError("Choose a folder below a drive root.")
    if require_existing and not os.path.isdir(full):
        raise ValueError("The configured folder is unavailable or is not a folder.")
    if os.name == "nt":
        import ctypes
        get_drive_type = ctypes.WinDLL("kernel32", use_last_error=True).GetDriveTypeW
        get_drive_type.argtypes = [ctypes.c_wchar_p]; get_drive_type.restype = ctypes.c_uint
        drive_type = get_drive_type(drive + os.sep)
        if drive_type == 4:
            raise ValueError("Network drives are not allowed in Local Context.")
    cur = drive + os.sep
    for part in [x for x in tail.replace("\\", "/").split("/") if x]:
        cur = os.path.join(cur, part)
        try:
            st = os.lstat(cur)
        except OSError:
            if require_existing:
                raise
            break
        if stat.S_ISLNK(st.st_mode) or getattr(st, "st_file_attributes", 0) & 0x400:
            raise ValueError("Folders reached through a symbolic link or junction are not allowed.")
    return os.path.normcase(os.path.realpath(full))


def validate_settings(value, require_existing=True):
    if not isinstance(value, dict) or set(value) - {"allowed_folders", "sources", "recency_days"}:
        raise ValueError("Local Context settings are invalid.")
    folders = value.get("allowed_folders", [])
    sources = value.get("sources", DEFAULT_SETTINGS["sources"])
    days = value.get("recency_days", 14)
    if not isinstance(folders, list) or len(folders) > 10:
        raise ValueError("Configure at most 10 allowed folders.")
    roots, seen = [], set()
    for folder in folders:
        resolved = _safe_root(folder, require_existing=require_existing)
        if resolved not in seen:
            roots.append(os.path.normpath(folder)); seen.add(resolved)
    if not isinstance(sources, dict) or set(sources) - set(SOURCE_KEYS) or any(type(v) is not bool for v in sources.values()):
        raise ValueError("Local Context source preferences are invalid.")
    merged = dict(DEFAULT_SETTINGS["sources"]); merged.update(sources)
    if type(days) is not int or not 1 <= days <= 365:
        raise ValueError("File recency must be from 1 to 365 days.")
    return {"allowed_folders": roots, "sources": merged, "recency_days": days}


def save_settings(conn, value):
    settings = validate_settings(value, require_existing=True)
    conn.execute("INSERT INTO local_context_settings(id,value,updated_at) VALUES(1,?,?) ON CONFLICT(id) DO UPDATE SET value=excluded.value,updated_at=excluded.updated_at",
                 (json.dumps(settings, ensure_ascii=False, separators=(",", ":")), dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")))
    return settings


def _folder_files(root, started, clock, recency_days, check):
    """Read directory metadata only; no file contents, commands, links, or path escapes."""
    root = _safe_root(root)
    cutoff = time.time() - recency_days * 86400
    found, count, limited = [], 0, False
    stack = [(root, 0)]
    while stack and count < 1000:
        check(started)
        directory, depth = stack.pop()
        try:
            with os.scandir(directory) as entries:
                for entry in entries:
                    count += 1
                    if count > 1000 or clock() - started >= 2:
                        limited = True
                        break
                    if _SECRET_NAME.search(entry.name) or entry.name in (".", ".."):
                        continue
                    try:
                        info = entry.stat(follow_symlinks=False)
                        if entry.is_symlink() or getattr(info, "st_file_attributes", 0) & 0x400:
                            continue
                        if stat.S_ISDIR(info.st_mode) and depth < 2:
                            stack.append((entry.path, depth + 1))
                        elif stat.S_ISREG(info.st_mode) and info.st_mtime >= cutoff:
                            relative = os.path.relpath(entry.path, root)
                            if relative == os.pardir or relative.startswith(os.pardir + os.sep):
                                continue
                            found.append({"name": _safe(relative.replace(os.sep, "/"), 180),
                                          "modified_at": dt.datetime.fromtimestamp(info.st_mtime).astimezone().isoformat(timespec="seconds")})
                    except (OSError, PermissionError):
                        continue
        except (OSError, PermissionError):
            raise PermissionError("Configured folder is inaccessible.")
    found.sort(key=lambda item: item["modified_at"], reverse=True)
    return found[:20], limited


class Context:
    def __init__(self, conn, watcher=None, cancel=None, clock=time.monotonic, wall_clock=time.time, settings_override=None):
        self.conn, self.watcher, self.cancel, self.clock = conn, watcher or {}, cancel, clock
        self.wall_clock, self.settings_override = wall_clock, settings_override

    def _check(self, started):
        if self.clock() - started > 3 or (self.cancel is not None and self.cancel.is_set()):
            raise ValueError("Context request timed out or cancelled")

    def _settings(self):
        return self.settings_override or load_settings(self.conn)

    def _envelope(self, source, state, data, timestamp=None):
        return {"source": source, "timestamp": timestamp or dt.datetime.fromtimestamp(self.wall_clock(), dt.timezone.utc).isoformat(timespec="seconds"),
                "state": state, "data": data}

    def _recent_files(self, started, settings):
        roots = settings["allowed_folders"]
        if not roots:
            return self._envelope("Configured local folders", "empty", [])
        items, states = [], []
        for root in roots:
            self._check(started)
            label = _safe(os.path.basename(os.path.normpath(root)), 80) or "Configured folder"
            try:
                rows, limited = _folder_files(root, started, self.clock, settings["recency_days"], self._check)
                states.append("degraded" if limited else "current" if rows else "empty")
                items.extend({"name": row["name"], "modified_at": row["modified_at"],
                              "source": "Configured folder: " + label} for row in rows)
            except PermissionError:
                states.append("denied")
            except (OSError, ValueError):
                states.append("unavailable")
        items.sort(key=lambda row: row["modified_at"], reverse=True)
        state = ("degraded" if "degraded" in states or ("current" in states and any(s not in ("current", "empty") for s in states))
                 else "current" if "current" in states else "denied" if "denied" in states
                 else "unavailable" if "unavailable" in states else "empty")
        return self._envelope("Configured local folders", state, items[:20])

    def call(self, name, args):
        if name not in TOOL_NAMES or not isinstance(args, dict):
            raise ValueError("Unknown local context tool")
        schema = SCHEMAS[name]
        if not set(schema.get("required", ())) <= set(args) or not set(args) <= set(schema["properties"]):
            raise ValueError("Unexpected context arguments")
        started = self.clock(); self._check(started)
        settings = self._settings()
        source_key = {"jarvis_health":"health", "today_status":"health", "project_summary":"project_status",
            "recent_files":"recent_files", "upcoming_tasks":"tasks", "connector_status":"connectors",
            "storage_warnings":"storage", "pending_reviews":"reviews", "recent_failures":"failures",
            "draft_task_proposal":"drafts"}[name]
        if not settings["sources"].get(source_key, False):
            result = self._envelope(source_key, "disabled", None)
        elif name == "jarvis_health":
            last = self.conn.execute("SELECT code,ts FROM action_log WHERE kind='health' ORDER BY id DESC LIMIT 1").fetchone()
            value = {"engine": _safe(control.engine_state(self.conn), 30),
                     "dashboard_beat_age_s": dashboard.beat_age_s(self.conn),
                     "last_health": {"code": _safe(last[0], 40), "timestamp": _safe(last[1], 64)} if last else None}
            result = self._envelope("JARVIS health database", "current" if last else "unavailable", value)
        elif name == "today_status":
            rows = self.conn.execute("SELECT due_utc FROM personal_task WHERE status IN ('open','snoozed') LIMIT 1000").fetchall()
            today = dt.datetime.now().astimezone().date()
            tasks_today = 0
            for row in rows:
                try:
                    due = dt.datetime.fromisoformat(row[0].replace("Z", "+00:00")) if row[0] else None
                    if due is None or due.astimezone().date() == today:
                        tasks_today += 1
                except (TypeError, ValueError):
                    continue
            value = {"personal_tasks": tasks_today,
                     "pending_reviews": self.conn.execute("SELECT COUNT(*) FROM approval_item WHERE state IN ('ready','held')").fetchone()[0],
                     "failed_events": self.conn.execute("SELECT COUNT(*) FROM action_log WHERE code NOT IN ('','ok') AND kind IN ('health','exit')").fetchone()[0]}
            result = self._envelope("JARVIS local database", "current", value)
        elif name == "project_summary":
            projects = self.watcher.get("projects", [])
            if not isinstance(projects, list): projects = []
            stamp = _safe(self.watcher.get("generated_at"), 64)
            state = "unavailable" if not stamp else "stale"
            try:
                generated = dt.datetime.fromisoformat(stamp.replace("Z", "+00:00"))
                if generated.tzinfo and self.wall_clock() - generated.timestamp() <= settings["recency_days"] * 86400:
                    state = "current"
            except (ValueError, TypeError): pass
            value = [{"id": _safe(p.get("id"),60), "summary": _safe(p.get("summary"),160),
                      "source": "AITOOLS watcher", "timestamp": stamp} for p in projects[:10] if isinstance(p,dict)]
            result = self._envelope("AITOOLS watcher", state if value else ("empty" if state == "current" else state), value, stamp or None)
        elif name == "recent_files":
            result = self._recent_files(started, settings)
        elif name == "upcoming_tasks":
            rows = self.conn.execute("SELECT title,due_utc,timezone,priority,status,updated_at FROM personal_task WHERE status IN ('open','snoozed') AND due_utc IS NOT NULL ORDER BY due_utc LIMIT 20")
            value = [{"title":_safe(t[0],120),"due":t[1],"timezone":_safe(t[2],80),
                      "priority":_safe(t[3],20),"state":_safe(t[4],20),"source":"Personal tasks","timestamp":_safe(t[5],64)} for t in rows]
            result = self._envelope("Personal tasks", "current" if value else "empty", value)
        elif name == "connector_status":
            rows = self.conn.execute("SELECT status FROM connected_account ORDER BY status LIMIT 20").fetchall()
            value = [{"state":_safe(r[0],30),"source":"Connector settings"} for r in rows]
            result = self._envelope("Connector settings", "current" if value else "empty", value)
        elif name == "storage_warnings":
            import shutil
            roots=settings["allowed_folders"]
            value=[]; unavailable=False
            for root in roots:
                try:
                    total, used, free=shutil.disk_usage(root)
                    if total and free/total <= .10:
                        value.append({"folder":_safe(os.path.basename(os.path.normpath(root)),80),"free_bytes":free,
                                      "total_bytes":total,"source":"Configured folder storage"})
                except OSError: unavailable=True
            result=self._envelope("Configured folder storage", "unavailable" if unavailable and not value else "degraded" if unavailable else "current" if value else "empty", value)
        elif name == "pending_reviews":
            rows = self.conn.execute("SELECT id,ts,node,action,state FROM approval_item WHERE state IN ('ready','held') ORDER BY id LIMIT 20")
            value = [{"id":r[0],"timestamp":_safe(r[1],64),"node":_safe(r[2],60),"action":_safe(r[3],60),
                      "state":_safe(r[4],20),"source":"JARVIS review queue"} for r in rows]
            result = self._envelope("JARVIS review queue", "current" if value else "empty", value)
        elif name == "recent_failures":
            rows = self.conn.execute("SELECT id,ts,node,code FROM action_log WHERE code NOT IN ('','ok') AND kind IN ('health','exit') ORDER BY id DESC LIMIT 20")
            value = [{"id":r[0],"timestamp":_safe(r[1],64),"node":_safe(r[2],60),"code":_safe(r[3],80),
                      "source":"JARVIS action log"} for r in rows]
            result = self._envelope("JARVIS action log", "current" if value else "empty", value)
        else:
            title, reason = args["title"], args["reason"]
            if not isinstance(title,str) or not isinstance(reason,str) or not title.strip() or not reason.strip() or len(title)>120 or len(reason)>400:
                raise ValueError("Bounded draft text required")
            result = self._envelope("MCP draft only", "draft_only", {"title":_safe(title),"reason":_safe(reason,400),
                "executed":False,"approval_granted":False})
        self._check(started)
        if len(json.dumps(result,ensure_ascii=False,default=list).encode("utf-8"))>8192:
            raise ValueError("Context response exceeded 8192 bytes")
        return result


def dispatch(context, request):
    if not isinstance(request, dict) or request.get("jsonrpc") != "2.0":
        raise ValueError("Invalid JSON-RPC request")
    method = request.get("method")
    if method == "initialize":
        return {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}},
                "serverInfo": {"name": "jarvis-local-context", "version": "0.1.0"}}
    if method == "notifications/initialized":
        return None
    if method == "tools/list":
        return {"tools": [{"name": name, "description": "Bounded read-only local context",
                           "inputSchema": SCHEMAS[name]} for name in TOOL_NAMES]}
    if method != "tools/call" or not isinstance(request.get("params"), dict):
        raise ValueError("Unsupported method")
    params = request["params"]
    if set(params) != {"name", "arguments"}:
        raise ValueError("Exact tool parameters required")
    value = context.call(params["name"], params["arguments"])
    return {"content": [{"type": "text", "text": json.dumps(value, ensure_ascii=False, default=list)}],
            "isError": False}


def serve(context, source, target):
    for line in source:
        if len(line) > 16384:
            continue
        request = None
        try:
            request = json.loads(line)
            result = dispatch(context, request)
            if result is None:
                continue
            output = {"jsonrpc": "2.0", "id": request.get("id"), "result": result}
        except Exception:
            output = {"jsonrpc": "2.0", "id": request.get("id") if isinstance(request, dict) else None,
                      "error": {"code": -32602, "message": "Invalid or unavailable context request"}}
        target.write(json.dumps(output, ensure_ascii=False) + "\n")
        target.flush()
