"""Small, local idea pipeline with validated transitions and linked work."""
import functools,re,uuid
from datetime import datetime,timezone

STAGES=("captured","researching","validated","planned","building","released","measured","rejected","archived")
FORWARD=STAGES[:7]
FIELDS=("problem","expected_value","evidence","decision","milestone","outcome","next_action")
def _now():return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z")
def _bounded(value,name,maximum):
    if not isinstance(value,str) or len(value)>maximum:raise ValueError(name+" text is too long or invalid.")
    return value
def _atomic(fn):
    """The row and its stage journal are written in ONE transaction. The store connection is autocommit, so without this
    the UPDATE/INSERT of the row and the journal INSERT were separate commits: a reader (or a crash) between them saw the
    new stage with the old history. BEGIN IMMEDIATE reserves the writer slot before the reads in `fn`; a caller that
    already owns a transaction gets a SAVEPOINT (link_search_evidence calls update)."""
    @functools.wraps(fn)
    def wrapped(conn,*args,**kwargs):
        outer=not conn.in_transaction;name="idea_change"
        conn.execute("BEGIN IMMEDIATE" if outer else "SAVEPOINT "+name)
        try:
            out=fn(conn,*args,**kwargs);conn.execute("COMMIT" if outer else "RELEASE "+name);return out
        except BaseException:
            if outer:
                if conn.in_transaction:conn.execute("ROLLBACK")
            else:conn.execute("ROLLBACK TO "+name);conn.execute("RELEASE "+name)
            raise
    return wrapped
def _get(conn,ident):
    cur=conn.execute("SELECT p.id,p.title,p.stage,p.capture_id,p.contact_id,p.task_id,p.commitment_id,p.problem,p.expected_value,p.evidence,p.decision,p.milestone,p.outcome,p.next_action,p.created_at,p.updated_at,c.name,t.title,m.text FROM idea_path p LEFT JOIN contact c ON c.id=p.contact_id LEFT JOIN personal_task t ON t.id=p.task_id LEFT JOIN commitment m ON m.id=p.commitment_id WHERE p.id=?",(ident,));row=cur.fetchone()
    if not row:raise ValueError("Idea record was not found.")
    return dict(zip(("id","title","stage","capture_id","contact_id","task_id","commitment_id","problem","expected_value","evidence","decision","milestone","outcome","next_action","created_at","updated_at","contact_name","task_title","commitment_title"),row))
def list_items(conn,limit=100):
    if type(limit)is not int or not 1<=limit<=200:raise ValueError("Idea list limit is invalid.")
    return [_get(conn,r[0]) for r in conn.execute("SELECT id FROM idea_path ORDER BY updated_at DESC LIMIT ?",(limit,))]
def list_with_history(conn,limit=100,history_limit=20):
    """The list and each item's journal from ONE read snapshot (a save committing between the two reads could otherwise
    show the old stage next to the new history). A caller already inside a transaction keeps its own snapshot."""
    outer=not conn.in_transaction
    if outer:conn.execute("BEGIN")
    try:
        rows=list_items(conn,limit)
        for row in rows:row["stage_history"]=history(conn,row["id"],history_limit)
        return rows
    finally:
        if outer and conn.in_transaction:conn.execute("COMMIT")
def history(conn,ident,limit=100):
    if not isinstance(ident,str) or not conn.execute("SELECT 1 FROM idea_path WHERE id=?",(ident,)).fetchone():raise ValueError("Idea record was not found.")
    if type(limit)is not int or not 1<=limit<=200:raise ValueError("Idea history limit is invalid.")
    return [dict(zip(("from_stage","to_stage","changed_at"),r)) for r in conn.execute("SELECT from_stage,to_stage,changed_at FROM idea_stage_journal WHERE idea_id=? ORDER BY id DESC LIMIT ?",(ident,limit))]
@_atomic
def create(conn,body):
    allowed={"title","stage","capture_id","contact_id","task_id","commitment_id",*FIELDS}
    if not isinstance(body,dict) or set(body)-allowed or not {"title","stage"}<=set(body):raise ValueError("Idea record fields are invalid.")
    title,stage=body["title"],body["stage"]
    if not isinstance(title,str) or not title.strip() or len(title.strip())>200 or stage!="captured":raise ValueError("New ideas start at the Captured stage.")
    links=(body.get("capture_id"),body.get("contact_id"),body.get("task_id"),body.get("commitment_id"))
    tables=("capture_item","contact","personal_task","commitment")
    for ident,table in zip(links,tables):
        if ident is not None and (not isinstance(ident,str) or not conn.execute("SELECT 1 FROM "+table+" WHERE id=?",(ident,)).fetchone()):raise ValueError("Choose an existing linked record.")
    if links[0]:
        if not conn.execute("SELECT 1 FROM capture_item WHERE id=? AND category='idea'",(links[0],)).fetchone():raise ValueError("Link to a captured idea.")
        existing=conn.execute("SELECT id FROM idea_path WHERE capture_id=?",(links[0],)).fetchone()
        if existing:return {"created":False,"item":_get(conn,existing[0])}
    values={k:_bounded(body.get(k,""),k.replace("_"," "),5000) for k in FIELDS};stamp,ident=_now(),uuid.uuid4().hex
    conn.execute("INSERT INTO idea_path(id,title,stage,capture_id,contact_id,task_id,commitment_id,problem,expected_value,evidence,decision,milestone,outcome,next_action,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",(ident,title.strip(),stage,*links,*[values[k] for k in FIELDS],stamp,stamp))
    conn.execute("INSERT INTO idea_stage_journal(idea_id,from_stage,to_stage,changed_at) VALUES(?,NULL,?,?)",(ident,stage,stamp))
    return {"created":True,"item":_get(conn,ident)}
@_atomic
def update(conn,ident,values):
    allowed={"title","stage","capture_id","contact_id","task_id","commitment_id",*FIELDS}
    if not isinstance(values,dict) or set(values)-allowed:raise ValueError("Idea update fields are invalid.")
    current=_get(conn,ident);out={k:current[k] for k in allowed};out.update(values)
    if not isinstance(out["title"],str) or not out["title"].strip() or len(out["title"].strip())>200 or out["stage"] not in STAGES:raise ValueError("Idea title or stage is invalid.")
    old,new=current["stage"],out["stage"]
    if old in ("rejected","archived") and new!=old:raise ValueError("Rejected or archived ideas are closed.")
    if new!=old and new not in ("rejected","archived") and (old not in FORWARD or new not in FORWARD or abs(FORWARD.index(new)-FORWARD.index(old))!=1):raise ValueError("Move one pipeline stage at a time, or close the idea as rejected or archived.")
    for key in FIELDS:out[key]=_bounded(out[key],key.replace("_"," "),5000)
    if out["capture_id"] is not None and (not isinstance(out["capture_id"],str) or not conn.execute("SELECT 1 FROM capture_item WHERE id=? AND category='idea'",(out["capture_id"],)).fetchone()):raise ValueError("Link to a captured idea.")
    if out["capture_id"] and conn.execute("SELECT 1 FROM idea_path WHERE capture_id=? AND id<>?",(out["capture_id"],ident)).fetchone():raise ValueError("That capture already belongs to another idea.")
    for key,table in (("contact_id","contact"),("task_id","personal_task"),("commitment_id","commitment")):
        value=out[key]
        if value is not None and (not isinstance(value,str) or not conn.execute("SELECT 1 FROM "+table+" WHERE id=?",(value,)).fetchone()):raise ValueError("Choose an existing linked record.")
    stamp=_now();conn.execute("UPDATE idea_path SET title=?,stage=?,capture_id=?,contact_id=?,task_id=?,commitment_id=?,problem=?,expected_value=?,evidence=?,decision=?,milestone=?,outcome=?,next_action=?,updated_at=? WHERE id=?",(out["title"].strip(),new,out["capture_id"],out["contact_id"],out["task_id"],out["commitment_id"],*[out[k] for k in FIELDS],stamp,ident))
    if new!=old:conn.execute("INSERT INTO idea_stage_journal(idea_id,from_stage,to_stage,changed_at) VALUES(?,?,?,?)",(ident,old,new,stamp))
    return _get(conn,ident)

def link_search_evidence(conn,idea_id,body):
    from . import universal_search
    if not isinstance(body,dict) or set(body)!={"source","source_id","title","timestamp","snippet","original"}:raise ValueError("Search evidence fields are invalid.")
    source,source_id=body["source"],body["source_id"]
    if not isinstance(source,str) or not isinstance(source_id,str) or len(source_id)>512:raise ValueError("Choose a local Search result.")
    title,stamp,snippet,original=(body[k] for k in ("title","timestamp","snippet","original"))
    if any(not isinstance(v,str) for v in (title,stamp,snippet,original)) or len(title)>180 or len(stamp)>64 or len(snippet)>400 or len(original)>512:raise ValueError("Search evidence exceeds its limits.")
    if source not in ("tasks","captures","commitments","contacts","contact_interactions","ideas","reply_drafts","weekly_reviews","notifications","health","operations","library"):raise ValueError("Only local Search results can be linked.")
    matches=universal_search.search(conn,title,limit=100)["results"]
    result=next((x for x in matches if x["source"]==source and x["id"]==source_id),None)
    if not result:raise ValueError("That Search result is no longer available; search again.")
    item=_get(conn,idea_id);stamp=result.get("timestamp") or stamp;original=result.get("original") or original
    citation="[Search evidence · "+source+" · "+source_id+" · "+stamp+"]\n"+result["title"]+"\n"+result["snippet"]+("\nOriginal: "+str(original) if original else "")
    if citation in item["evidence"]:return {"linked":False,"item":item,"message":"This result is already included in the evidence."}
    evidence=(item["evidence"]+"\n\n"+citation).strip()
    if len(evidence)>5000:raise ValueError("The evidence field is full. Edit it before linking another result.")
    saved=update(conn,idea_id,{"evidence":evidence})
    return {"linked":True,"item":saved,"message":"Search result linked in local idea evidence."}
