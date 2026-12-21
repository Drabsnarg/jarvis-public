"""Explicit local contact records. Similar names are surfaced; records are never merged."""
import uuid
from datetime import datetime,timezone

def _stamp(value,optional=True):
    if value in (None,"") and optional:return None
    if not isinstance(value,str) or len(value)>64:raise ValueError("Use a date and time with timezone information.")
    try:d=datetime.fromisoformat(value.replace("Z","+00:00"))
    except ValueError:raise ValueError("Use a valid date and time.") from None
    if d.tzinfo is None:raise ValueError("Date and time must include a timezone.")
    return d.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z")

def _validate(values):
    if not isinstance(values,dict) or set(values)-{"name","organization","notes","last_interaction","follow_up"}:raise ValueError("Contact fields are invalid.")
    out={k:values.get(k,"") for k in ("name","organization","notes")}
    if not isinstance(out["name"],str) or not out["name"].strip() or len(out["name"].strip())>120:raise ValueError("Contact name is required (up to 120 characters).")
    if not isinstance(out["organization"],str) or len(out["organization"])>160 or not isinstance(out["notes"],str) or len(out["notes"])>4000:raise ValueError("Organization or notes exceed their limits.")
    out["last_interaction"]=_stamp(values.get("last_interaction"));out["follow_up"]=_stamp(values.get("follow_up"));return out

def _row(conn,ident):
    cur=conn.execute("SELECT c.id,c.name,c.organization,c.notes,c.last_interaction,c.follow_up,c.created_at,c.updated_at,(SELECT COUNT(*) FROM commitment m WHERE m.contact_id=c.id AND m.status='open') open_commitments,(SELECT COUNT(*) FROM commitment m WHERE m.contact_id=c.id AND m.status='open' AND m.direction='waiting') waiting_items,(SELECT COUNT(*) FROM personal_task t WHERE t.contact_id=c.id AND t.status IN ('open','snoozed')) linked_tasks,(SELECT COUNT(*) FROM capture_item x WHERE x.contact_id=c.id) linked_captures,(SELECT COUNT(*) FROM reply_draft d WHERE d.contact_id=c.id) linked_drafts,(SELECT COUNT(*) FROM contact_interaction i WHERE i.contact_id=c.id) interactions FROM contact c WHERE c.id=?",(ident,))
    row=cur.fetchone()
    if not row:raise ValueError("Contact was not found.")
    return dict(zip((x[0] for x in cur.description),row))

def list_items(conn,limit=100):
    if type(limit)is not int or not 1<=limit<=200:raise ValueError("Contact limit is invalid.")
    cur=conn.execute("SELECT c.id,c.name,c.organization,c.notes,c.last_interaction,c.follow_up,c.created_at,c.updated_at,(SELECT COUNT(*) FROM commitment m WHERE m.contact_id=c.id AND m.status='open') open_commitments,(SELECT COUNT(*) FROM commitment m WHERE m.contact_id=c.id AND m.status='open' AND m.direction='waiting') waiting_items,(SELECT COUNT(*) FROM personal_task t WHERE t.contact_id=c.id AND t.status IN ('open','snoozed')) linked_tasks,(SELECT COUNT(*) FROM capture_item x WHERE x.contact_id=c.id) linked_captures,(SELECT COUNT(*) FROM reply_draft d WHERE d.contact_id=c.id) linked_drafts,(SELECT COUNT(*) FROM contact_interaction i WHERE i.contact_id=c.id) interactions FROM contact c ORDER BY c.name COLLATE NOCASE,c.id LIMIT ?",(limit,))
    return [dict(zip((x[0] for x in cur.description),row)) for row in cur.fetchall()]

def add(conn,values,allow_duplicate=False):
    if type(allow_duplicate)is not bool:raise ValueError("Duplicate confirmation must be explicit.")
    item=_validate(values);key=" ".join(item["name"].casefold().split())
    cur=conn.execute("SELECT id,name,organization FROM contact ORDER BY name COLLATE NOCASE LIMIT 100")
    matches=[{"id":ident,"name":name,"organization":org} for ident,name,org in cur.fetchall() if " ".join(name.casefold().split())==key]
    if matches and not allow_duplicate:return {"created":False,"requires_confirmation":True,"possible_matches":matches}
    stamp=datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z");ident=uuid.uuid4().hex
    conn.execute("INSERT INTO contact(id,name,organization,notes,last_interaction,follow_up,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?)",
        (ident,item["name"].strip(),item["organization"].strip(),item["notes"],item["last_interaction"],item["follow_up"],stamp,stamp))
    return {"created":True,"contact":_row(conn,ident),"possible_matches":matches}

def update(conn,ident,values):
    current=_row(conn,ident);item=_validate({k:values.get(k,current[k]) for k in ("name","organization","notes","last_interaction","follow_up")})
    stamp=datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z")
    conn.execute("UPDATE contact SET name=?,organization=?,notes=?,last_interaction=?,follow_up=?,updated_at=? WHERE id=?",
        (item["name"].strip(),item["organization"].strip(),item["notes"],item["last_interaction"],item["follow_up"],stamp,ident))
    return _row(conn,ident)

def add_interaction(conn,ident,body):
    if not isinstance(body,dict) or set(body)-{"occurred_at","kind","summary","source","source_reference"}:raise ValueError("Interaction fields are invalid.")
    contact=_row(conn,ident);kind=body.get("kind","note");summary=body.get("summary");source=body.get("source","manual");ref=body.get("source_reference","")
    if not isinstance(kind,str) or kind not in ("meeting","call","email","note","task","calendar"):raise ValueError("Choose a supported interaction type.")
    if not isinstance(summary,str) or not summary.strip() or len(summary)>1000:raise ValueError("Interaction summary is required (up to 1000 characters).")
    if not isinstance(source,str) or len(source)>64 or not isinstance(ref,str) or len(ref)>200:raise ValueError("Interaction source is invalid.")
    occurred=_stamp(body.get("occurred_at"),optional=True) or datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z")
    stamp=datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z");ident2=uuid.uuid4().hex
    conn.execute("INSERT INTO contact_interaction(id,contact_id,occurred_at,kind,summary,source,source_reference,created_at) VALUES(?,?,?,?,?,?,?,?)",(ident2,ident,occurred,kind,summary.strip(),source,ref,stamp))
    latest=max(x for x in (contact["last_interaction"],occurred) if x)
    conn.execute("UPDATE contact SET last_interaction=?,updated_at=? WHERE id=?",(latest,stamp,ident))
    return {"id":ident2,"contact_id":ident,"occurred_at":occurred,"kind":kind,"summary":summary.strip(),"source":source,"source_reference":ref,"created_at":stamp}

def history(conn,ident,limit=50):
    _row(conn,ident)
    if type(limit)is not int or not 1<=limit<=100:raise ValueError("Interaction history limit is invalid.")
    cur=conn.execute("SELECT id,contact_id,occurred_at,kind,summary,source,source_reference,created_at FROM contact_interaction WHERE contact_id=? ORDER BY occurred_at DESC,id DESC LIMIT ?",(ident,limit))
    return [dict(zip((x[0] for x in cur.description),r)) for r in cur.fetchall()]
