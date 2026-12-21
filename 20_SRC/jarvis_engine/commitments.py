"""Compact local ledger for promises and items awaiting another person."""
import uuid
from datetime import datetime, timezone

DIRECTIONS={"owed","waiting"}
STATUSES={"open","fulfilled","cancelled"}
SOURCES={"dashboard","capture","gmail","calendar","manual"}

def now():return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z")

def _date(value,optional=True):
    if value in (None,"") and optional:return None
    if not isinstance(value,str) or len(value)>64:raise ValueError("Use a date and time with a timezone.")
    try: parsed=datetime.fromisoformat(value.replace("Z","+00:00"))
    except ValueError:raise ValueError("Use a valid date and time.") from None
    if parsed.tzinfo is None:raise ValueError("Date and time must include a timezone.")
    return parsed.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z")

def add(conn,body):
    if not isinstance(body,dict) or set(body)-{"text","direction","owner","contact","source","due_at","next_followup","contact_id","capture_id"} or set(body)<{"text","direction","owner","contact","source","due_at","next_followup"}:raise ValueError("Commitment fields are invalid.")
    text,direction,owner,contact,source=(body[k] for k in ("text","direction","owner","contact","source"))
    if not isinstance(text,str) or not text.strip() or len(text.strip())>500:raise ValueError("Describe the commitment in up to 500 characters.")
    if direction not in DIRECTIONS or not isinstance(owner,str) or not owner.strip() or len(owner)>120:raise ValueError("Choose who owes the next action.")
    if not isinstance(contact,str) or len(contact)>120 or source not in SOURCES:raise ValueError("Contact or source is invalid.")
    due,next_due=_date(body["due_at"]),_date(body["next_followup"])
    contact_id=body.get("contact_id")
    if contact_id is not None and (not isinstance(contact_id,str) or not conn.execute("SELECT 1 FROM contact WHERE id=?",(contact_id,)).fetchone()):raise ValueError("Choose an existing contact or leave it unlinked.")
    capture_id=body.get("capture_id")
    if capture_id is not None and (not isinstance(capture_id,str) or not conn.execute("SELECT 1 FROM capture_item WHERE id=? AND category='commitment'",(capture_id,)).fetchone()):raise ValueError("Choose an existing commitment capture.")
    stamp,ident=now(),uuid.uuid4().hex
    from . import personal_tasks
    task=personal_tasks.create(conn,{"title":text.strip()[:200],"notes":text.strip(),"source_type":"manual","source_reference":"commitment:"+ident,"due_utc":due,"timezone":"UTC"})["id"]
    if contact_id:conn.execute("UPDATE personal_task SET contact_id=? WHERE id=?",(contact_id,task))
    conn.execute("INSERT INTO commitment(id,text,direction,owner,contact,source,due_at,last_activity,next_followup,status,created_at,updated_at,linked_task_id,contact_id,capture_id) VALUES(?,?,?,?,?,?,?,?,?,'open',?,?,?,?,?)",
        (ident,text.strip(),direction,owner.strip(),contact.strip(),source,due,stamp,next_due,stamp,stamp,task,contact_id,capture_id))
    if capture_id:conn.execute("UPDATE capture_item SET status='active',updated_at=? WHERE id=?",(stamp,capture_id))
    from . import notifications
    notifications.emit(conn,priority="high" if direction=="owed" else "normal",category="commitment",source="commitments",source_key=ident,
        title=("You owe: " if direction=="owed" else "Waiting on ")+owner.strip(),
        explanation=text.strip()+(" · next follow-up "+next_due if next_due else ""),rate_limit=True)
    return get(conn,ident)

def get(conn,ident):
    cur=conn.execute("SELECT id,text,direction,owner,contact,source,due_at,last_activity,next_followup,status,created_at,updated_at,linked_task_id,contact_id,capture_id FROM commitment WHERE id=?",(ident,))
    row=cur.fetchone()
    if not row:raise ValueError("Commitment was not found.")
    return dict(zip((x[0] for x in cur.description),row))

def list_items(conn,view="all",limit=100):
    if view not in ("all","owed","waiting","due_soon","overdue","completed") or type(limit)is not int or not 1<=limit<=200:raise ValueError("Commitment filter is invalid.")
    stamp=now();upper=(datetime.now(timezone.utc).timestamp()+7*86400);upper_iso=datetime.fromtimestamp(upper,timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z")
    clauses={"all":"","owed":"status='open' AND direction='owed'","waiting":"status='open' AND direction='waiting'","due_soon":"status='open' AND COALESCE(next_followup,due_at)>=? AND COALESCE(next_followup,due_at)<=?","overdue":"status='open' AND COALESCE(next_followup,due_at) IS NOT NULL AND COALESCE(next_followup,due_at)<?","completed":"status IN ('fulfilled','cancelled')"}
    where=clauses[view];params=([stamp,upper_iso] if view=="due_soon" else [stamp] if view=="overdue" else [])+[limit]
    cur=conn.execute("SELECT id,text,direction,owner,contact,source,due_at,last_activity,next_followup,status,created_at,updated_at,linked_task_id,contact_id,capture_id FROM commitment"+(" WHERE "+where if where else "")+" ORDER BY CASE status WHEN 'open' THEN 0 ELSE 1 END,COALESCE(next_followup,due_at,'9999'),created_at DESC LIMIT ?",params)
    return [dict(zip((x[0] for x in cur.description),row)) for row in cur.fetchall()]

def update(conn,ident,body):
    if not isinstance(body,dict) or set(body)-{"status","next_followup","due_at","last_activity","contact","owner","text","contact_id","capture_id"}:raise ValueError("Commitment update is invalid.")
    current=get(conn,ident);value=dict(current);value.update(body)
    if value["status"] not in STATUSES or not isinstance(value["text"],str) or not value["text"].strip() or len(value["text"])>500:raise ValueError("Commitment values are invalid.")
    for key in ("owner","contact"):
        if not isinstance(value[key],str) or len(value[key])>120:raise ValueError("Owner and contact are limited to 120 characters.")
    due,next_due=_date(value["due_at"]),_date(value["next_followup"])
    contact_id=value.get("contact_id")
    if contact_id is not None and (not isinstance(contact_id,str) or not conn.execute("SELECT 1 FROM contact WHERE id=?",(contact_id,)).fetchone()):raise ValueError("Choose an existing contact or leave it unlinked.")
    capture_id=value.get("capture_id")
    if capture_id is not None and (not isinstance(capture_id,str) or not conn.execute("SELECT 1 FROM capture_item WHERE id=? AND category='commitment'",(capture_id,)).fetchone()):raise ValueError("Choose an existing commitment capture.")
    stamp=now();activity=_date(value["last_activity"],optional=False)
    conn.execute("UPDATE commitment SET text=?,owner=?,contact=?,due_at=?,last_activity=?,next_followup=?,status=?,updated_at=?,contact_id=?,capture_id=? WHERE id=?",
        (value["text"].strip(),value["owner"].strip(),value["contact"].strip(),due,activity,next_due,value["status"],stamp,contact_id,capture_id,ident))
    from . import notifications
    if current["status"]=="open" and value["status"] in ("fulfilled","cancelled") and current.get("linked_task_id"):
        task_id=current["linked_task_id"]
        if value["status"]=="fulfilled":
            from . import personal_tasks
            personal_tasks.act(conn,{"action":"complete","id":task_id})
        else:
            conn.execute("DELETE FROM personal_task_delivery WHERE task_id=?",(task_id,))
            conn.execute("UPDATE personal_task SET status='dismissed',updated_at=?,reminder_utc=NULL,snoozed_until=NULL,active_dedupe=NULL WHERE id=?",(stamp,task_id))
    if current.get("capture_id") and value["status"] in ("fulfilled","cancelled"):
        conn.execute("UPDATE capture_item SET status=?,updated_at=? WHERE id=?",("done" if value["status"]=="fulfilled" else "dismissed",stamp,current["capture_id"]))
    if value["status"]!="open":notifications.resolve_source(conn,"commitments",ident)
    else:notifications.emit(conn,priority="high" if value["direction"]=="owed" else "normal",category="commitment",source="commitments",source_key=ident,
        title=("You owe: " if value["direction"]=="owed" else "Waiting on ")+value["owner"].strip(),explanation=value["text"].strip(),rate_limit=True)
    return get(conn,ident)
