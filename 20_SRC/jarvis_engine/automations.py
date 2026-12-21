"""Declarative, fixed-action recipes. Real triggers create suggestions only."""
import datetime as dt
import json
import uuid

RECIPES = {
    "low_disk": ("Low disk", "suggest_file_review"),
    "receipt_email": ("Receipt email", "propose_receipt_task"),
    "reply_needed_email": ("Reply needed email", "propose_followup_task"),
    "upcoming_meeting": ("Upcoming meeting", "suggest_prep_reminder"),
    "overdue_task": ("Overdue task", "escalate_local_reminder"),
    "connector_failed": ("Failed connector", "notify_connector"),
    "backup_overdue": ("Backup overdue", "notify_backup"),
    "new_inbox_file": ("New inbox file", "suggest_organize_file"),
    "morning_evening": ("Morning or evening", "generate_local_brief"),
}
TRIGGERS=set(RECIPES); ACTIONS={v[1] for v in RECIPES.values()}


def ensure_starters(conn):
    stamp=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    for trigger,(name,action) in RECIPES.items():
        conn.execute("INSERT OR IGNORE INTO automation_recipe(id,name,trigger,action,conditions,enabled,created_at,updated_at) VALUES(?,?,?,?,?,0,?,?)",
                     ("starter-"+trigger,name,trigger,action,json.dumps({"source":"local event","mode":"suggest only"}),stamp,stamp))


def list_recipes(conn):
    ensure_starters(conn)
    rows=[]
    for r in conn.execute("SELECT id,name,trigger,action,conditions,enabled,created_at,updated_at FROM automation_recipe ORDER BY created_at,id"):
        h=conn.execute("SELECT state,detail,created_at FROM automation_history WHERE recipe_id=? ORDER BY created_at DESC LIMIT 1",(r[0],)).fetchone()
        rows.append({"id":r[0],"name":r[1],"trigger":r[2],"action":r[3],"conditions":json.loads(r[4]),"enabled":bool(r[5]),"created_at":r[6],"updated_at":r[7],"last_result":dict(zip(("state","detail","created_at"),h)) if h else None,"next_run":"When the configured local condition occurs" if r[5] else None})
    history=[dict(id=h[0],recipe_id=h[1],state=h[3],detail=h[4],created_at=h[5]) for h in conn.execute("SELECT id,recipe_id,trigger_key,state,detail,created_at FROM automation_history ORDER BY created_at DESC LIMIT 50")]
    return {"state":"current","recipes":rows,"history":history,"triggers":sorted(TRIGGERS),"actions":sorted(ACTIONS)}


def add(conn,name,trigger,action):
    if not isinstance(name,str) or not name.strip() or len(name)>80 or trigger not in TRIGGERS or action!=RECIPES[trigger][1]:raise ValueError("Choose one of the fixed safe recipe templates.")
    ident=uuid.uuid4().hex;stamp=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    conn.execute("INSERT INTO automation_recipe(id,name,trigger,action,conditions,enabled,created_at,updated_at) VALUES(?,?,?,?,?,0,?,?)",
                 (ident,name.strip(),trigger,action,json.dumps({"source":"local event","mode":"suggest only"}),stamp,stamp))
    return ident


def set_enabled(conn,ident,enabled):
    if not isinstance(ident,str) or type(enabled) is not bool:raise ValueError("Recipe state is invalid.")
    stamp=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    cur=conn.execute("UPDATE automation_recipe SET enabled=?,updated_at=? WHERE id=?",(int(enabled),stamp,ident))
    if not cur.rowcount:raise ValueError("Recipe was not found.")
    return {"state":"enabled" if enabled else "paused"}


def dry_run(conn,ident,fixture=None):
    recipe=conn.execute("SELECT name,trigger,action FROM automation_recipe WHERE id=?",(ident,)).fetchone()
    if not recipe:raise ValueError("Recipe was not found.")
    if fixture is not None and (not isinstance(fixture,str) or len(fixture)>200):raise ValueError("Dry-run fixture is invalid.")
    detail=(fixture or "Example local event")
    stamp=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    conn.execute("INSERT INTO automation_history(id,recipe_id,trigger_key,state,detail,created_at) VALUES(?,?,?,'dry_run',?,?)",
                 (uuid.uuid4().hex,ident,"dry-run:"+uuid.uuid4().hex,detail,stamp))
    return {"state":"dry_run","recipe":recipe[0],"trigger":recipe[1],"suggested_action":recipe[2],"detail":detail,"mutations":[]}


def suggest(conn,trigger,trigger_key,explanation):
    """Called only by local event sources. Records a suggestion notification; never performs action."""
    from . import notifications
    if trigger not in TRIGGERS or not isinstance(trigger_key,str) or not trigger_key or len(trigger_key)>200:raise ValueError("Automation trigger is invalid.")
    created=[];stamp=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    for ident,name,action in conn.execute("SELECT id,name,action FROM automation_recipe WHERE trigger=? AND enabled=1 LIMIT 50",(trigger,)):
        key=ident+":"+trigger_key
        existing=conn.execute("SELECT 1 FROM automation_history WHERE recipe_id=? AND trigger_key=?",(ident,trigger_key)).fetchone()
        if existing:continue
        detail=(str(explanation or "A configured local condition occurred.")+" Suggested: "+action.replace("_"," "))[:500]
        notice=notifications.emit(conn,priority="normal",category="automation",source="automation",source_key=key,title=name+" suggestion",explanation=detail)
        conn.execute("INSERT INTO automation_history(id,recipe_id,trigger_key,state,detail,created_at) VALUES(?,?,?,'suggested',?,?)",(uuid.uuid4().hex,ident,trigger_key,detail,stamp))
        created.append({"recipe_id":ident,"notification_id":notice.get("id"),"state":"suggested"})
    return created
