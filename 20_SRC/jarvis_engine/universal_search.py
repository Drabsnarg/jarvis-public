"""Bounded local search over explicitly enabled JARVIS sources."""
import datetime as dt
import json
import re

SOURCES = ("tasks", "captures", "commitments", "contacts", "contact_interactions", "ideas", "reply_drafts", "weekly_reviews", "research_reports", "notifications", "health", "operations", "local_context", "library", "gmail", "calendar", "drive")
DEFAULTS = {"enabled": {"tasks": True, "notifications": True, "health": True, "operations": True,
                         "captures": True, "commitments": True, "contacts": True, "contact_interactions": True, "ideas": True, "reply_drafts": True, "weekly_reviews": True, "research_reports": True,
                         "local_context": False, "library": False, "gmail": False, "calendar": False, "drive": False},
            "saved": []}


def settings(conn):
    row = conn.execute("SELECT value FROM engine_state WHERE key='universal_search'").fetchone()
    try:
        value = json.loads(row[0]) if row else {}
    except (TypeError, ValueError):
        value = {}
    enabled = dict(DEFAULTS["enabled"])
    if isinstance(value.get("enabled"), dict):
        enabled.update({k: v for k, v in value["enabled"].items() if k in SOURCES and type(v) is bool})
    saved = value.get("saved", [])
    if not isinstance(saved, list): saved = []
    return {"enabled": enabled, "saved": [x for x in saved if isinstance(x, str)][:20]}


def save_settings(conn, value):
    if not isinstance(value, dict) or set(value) - {"enabled", "saved"}:
        raise ValueError("Search settings are invalid.")
    current = settings(conn)
    enabled = value.get("enabled", current["enabled"])
    saved = value.get("saved", current["saved"])
    if not isinstance(enabled, dict) or set(enabled) - set(SOURCES) or any(type(x) is not bool for x in enabled.values()):
        raise ValueError("Search source settings are invalid.")
    if not isinstance(saved, list) or len(saved) > 20 or any(not isinstance(x, str) or not x.strip() or len(x) > 200 for x in saved):
        raise ValueError("Save at most 20 searches of up to 200 characters.")
    current["enabled"].update(enabled)
    current["saved"] = list(dict.fromkeys(x.strip() for x in saved))
    conn.execute("INSERT INTO engine_state(key,value,ts) VALUES('universal_search',?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value,ts=excluded.ts",
                 (json.dumps(current, separators=(",", ":")), dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")))
    return current


def _clean(s, n=400):
    s = re.sub(r"(?i)(api[_-]?key|token|password|secret|credential)\s*[:=]\s*\S+", r"\1=[redacted]", str(s or ""))
    s = re.sub(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", "[redacted email]", s, flags=re.I)
    return " ".join(s.split())[:n]


def search(conn, query, enabled=None, limit=50, start=None, end=None, external=None):
    if not isinstance(query, str) or len(query) > 200: raise ValueError("Search text must be at most 200 characters.")
    query = query.strip()
    if not query: return {"state": "empty", "results": [], "sources": {}}
    cfg = settings(conn); enabled = enabled or cfg["enabled"]
    terms = [x.lower() for x in re.findall(r"[\w@.-]+", query)][:12]
    if not terms: return {"state": "empty", "results": [], "sources": {}}
    rows, states = [], {}
    def add(source, identity, title, text, stamp, state="current", original=None):
        blob = (str(title) + " " + str(text)).lower()
        if not all(t in blob for t in terms): return
        try:
            when = dt.datetime.fromisoformat(str(stamp).replace("Z", "+00:00")) if stamp else None
        except ValueError: when = None
        if start and (not when or when.date().isoformat() < start): return
        if end and (not when or when.date().isoformat() > end): return
        exact = query.lower() in blob
        rows.append({"id": str(identity), "source": source, "title": _clean(title, 180), "snippet": _clean(text),
                     "timestamp": stamp, "state": state, "original": original,
                     "rank": (100 if exact else 0) + sum(blob.count(t) for t in terms)})
    if enabled.get("tasks"):
        try:
            for r in conn.execute("SELECT id,title,status,notes,updated_at,due_utc FROM personal_task ORDER BY updated_at DESC LIMIT 200"):
                add("tasks",r[0],r[1],r[3],r[4] or r[5],r[2],"board")
            states["tasks"]="current"
        except Exception: states["tasks"]="unavailable"
    if enabled.get("notifications"):
        try:
            for r in conn.execute("SELECT id,title,explanation,created_at,source_state FROM notification ORDER BY created_at DESC LIMIT 200"):
                add("notifications",r[0],r[1],r[2],r[3],r[4],"notify")
            states["notifications"]="current"
        except Exception: states["notifications"]="unavailable"
    for source,sql in (
        ("captures","SELECT id,content,category,status,source,updated_at FROM capture_item ORDER BY updated_at DESC LIMIT 200"),
        ("commitments","SELECT id,text,direction,status,owner,updated_at FROM commitment ORDER BY updated_at DESC LIMIT 200"),
        ("contacts","SELECT id,name,organization,notes,updated_at FROM contact ORDER BY updated_at DESC LIMIT 200"),
        ("contact_interactions","SELECT i.id,i.summary,i.kind,c.name,i.source,i.occurred_at FROM contact_interaction i JOIN contact c ON c.id=i.contact_id ORDER BY i.occurred_at DESC LIMIT 200"),
        ("ideas","SELECT id,title,stage,evidence,decision,outcome,updated_at FROM idea_path ORDER BY updated_at DESC LIMIT 200"),
        ("reply_drafts","SELECT id,subject,state,thread_id,updated_at FROM reply_draft ORDER BY updated_at DESC LIMIT 100"),
    ):
        if not enabled.get(source): continue
        try:
            for r in conn.execute(sql):
                if source=="captures": add(source,r[0],r[1],r[2]+" · "+r[4],r[5],r[3],"situation")
                elif source=="commitments": add(source,r[0],r[1],r[2]+" · owner "+r[4],r[5],r[3],"situation")
                elif source=="contacts": add(source,r[0],r[1],r[2]+" · "+r[3],r[4],"current","situation")
                elif source=="contact_interactions": add(source,r[0],r[1],r[2]+" · "+r[3]+" · "+r[4],r[5],"recorded","situation")
                elif source=="ideas": add(source,r[0],r[1],r[2]+" · "+r[3]+" · "+r[4]+" · "+r[5],r[6],r[2],"situation")
                else: add(source,r[0],r[1],"Local reply review · "+r[3],r[4],r[2],"gmail")
            states[source]="current"
        except Exception: states[source]="unavailable"
    if enabled.get("weekly_reviews"):
        try:
            for r in conn.execute("SELECT id,generated_at,payload FROM weekly_reality_review ORDER BY generated_at DESC LIMIT 12"):
                try: report=json.loads(r[2])
                except (TypeError,ValueError): continue
                report_terms=[]
                for key in ("completed_work","overdue_commitments","unanswered_items","upcoming_deadlines","system_backup_problems","contact_followups","reply_needed","idea_activity","unresolved_findings","next_actions"):
                    for item in report.get(key,[])[:30]:
                        if isinstance(item,dict): report_terms.extend(str(item.get(k,"")) for k in ("title","text","name","subject","content","explanation","stage"))
                add("weekly_reviews",r[0],"Weekly Reality review", " ".join(report_terms)[:12000],r[1],"saved","situation")
            states["weekly_reviews"]="current" if conn.execute("SELECT count(*) FROM weekly_reality_review").fetchone()[0] else "empty"
        except Exception: states["weekly_reviews"]="unavailable"
    if enabled.get("research_reports"):
        try:
            count = 0
            for r in conn.execute("SELECT id,question,generated_at,payload FROM research_report ORDER BY generated_at DESC LIMIT 100"):
                report = json.loads(r[3]); count += 1
                snippets = " ".join(x.get("claim", "") for x in report.get("sourced_facts", [])[:8] if isinstance(x, dict))
                add("research_reports", r[0], r[1], snippets, r[2], "saved", "research")
            states["research_reports"] = "current" if count else "empty"
        except Exception: states["research_reports"] = "unavailable"
    if enabled.get("health"):
        try:
            for r in conn.execute("SELECT id,ts,kind,node,code FROM action_log ORDER BY id DESC LIMIT 200"):
                if r[2] in ("health","alert","failed","watch","heartbeat","refuse"):
                    add("health",r[0],r[2]+" · "+r[3],r[4],r[1],"recorded","monitor")
            states["health"]="current"
        except Exception: states["health"]="unavailable"
    if enabled.get("operations"):
        try:
            for r in conn.execute("SELECT id,ts,kind,node,code FROM action_log ORDER BY id DESC LIMIT 200"):
                add("operations",r[0],r[2]+" · "+r[3],r[4],r[1],"recorded","health")
            states["operations"]="current"
        except Exception: states["operations"]="unavailable"
    if enabled.get("library"):
        try:
            for r in conn.execute("SELECT path,name,relative_path,content,indexed_at FROM knowledge_document ORDER BY indexed_at DESC LIMIT 300"):
                add("library",r[0],r[1],r[3],r[4],"indexed",r[0])
            states["library"]="current" if conn.execute("SELECT count(*) FROM knowledge_document").fetchone()[0] else "empty"
        except Exception: states["library"]="unavailable"
    external=external if isinstance(external,dict) else {}
    for src in ("calendar","drive"):
        if not enabled.get(src):continue
        package=external.get(src)
        if not isinstance(package,dict):states[src]="unavailable";continue
        states[src]=package.get("state","unavailable")
        for item in package.get("items",[])[:100]:
            add(src,item.get("id"),item.get("title"),item.get("snippet", ""),item.get("timestamp"),item.get("state","current"),item.get("url") or item.get("original"))
    for src in ("local_context","gmail"):
        if enabled.get(src): states[src]="unavailable" if src=="gmail" else "metadata_only"
    rows.sort(key=lambda r:(r["rank"],r["timestamp"] or ""),reverse=True)
    for r in rows: r.pop("rank",None)
    return {"state":"current" if rows else "empty", "results":rows[:max(1,min(int(limit),100))],"sources":states}
