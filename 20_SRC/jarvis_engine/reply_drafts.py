"""Local-only reply draft proposals over explicit synthetic Gmail conversations."""
import hashlib,json,uuid
from datetime import datetime,timezone

FAKE_ACCOUNT="fixture-gmail-account"
FIXTURES={
 "reply-needed-1":{"id":"reply-needed-1","thread_id":"fixture-thread-1","sender":"Avery Lane <avery@example.test>","subject":"Review timing for the sample","excerpt":"Could you send your thoughts on the sample by Thursday?","attachments":[]},
 "reply-needed-2":{"id":"reply-needed-2","thread_id":"fixture-thread-2","sender":"Morgan Lee <morgan@example.test>","subject":"Next steps after our discussion","excerpt":"I can prepare the outline if you confirm which two priorities matter most.","attachments":["outline.pdf (fixture metadata only)"]},
}
TONES={"friendly":"Thanks for checking in. I’ll review this and get back to you shortly.","professional":"Thank you for the update. I will review the details and follow up shortly.","brief":"Thanks. I’ll review and follow up shortly."}

def _now():return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z")
def _digest(row):return hashlib.sha256(json.dumps(row,sort_keys=True,separators=(",",":")).encode()).hexdigest()
def _map(cur,row):return dict(zip((x[0] for x in cur.description),row))
def fixtures():return {"provider":"fake","state":"fixture_only","account_id":FAKE_ACCOUNT,"items":[dict(x) for x in FIXTURES.values()]}
def _row(conn,ident):
    cur=conn.execute("SELECT d.id,d.account_id,d.fixture_id,d.thread_id,d.recipients,d.subject,d.body,d.attachments,d.tone,d.state,d.created_at,d.updated_at,d.contact_id,c.name,d.commitment_id,m.text,d.task_id,t.title FROM reply_draft d LEFT JOIN contact c ON c.id=d.contact_id LEFT JOIN commitment m ON m.id=d.commitment_id LEFT JOIN personal_task t ON t.id=d.task_id WHERE d.id=?",(ident,));raw=cur.fetchone()
    if not raw:raise ValueError("Reply draft was not found.")
    r=_map(cur,raw);r["recipients"]=json.loads(r["recipients"]);r["attachments"]=json.loads(r["attachments"]);r["contact_name"]=r.pop("name");r["commitment_title"]=r.pop("text");r["task_title"]=r.pop("title");r["digest"]=_digest(r)
    msg=FIXTURES.get(r["fixture_id"])
    if msg:r["source"]={"provider":"fake","message_id":r["fixture_id"],"thread_id":r["thread_id"],"sender":msg["sender"],"subject":msg["subject"],"excerpt":msg["excerpt"]}
    r["revisions"]=[dict(zip(("body","tone","contact_id","commitment_id","task_id","created_at"),x)) for x in conn.execute("SELECT body,tone,contact_id,commitment_id,task_id,created_at FROM reply_draft_revision WHERE draft_id=? ORDER BY id DESC LIMIT 20",(ident,))]
    return r
def list_items(conn,limit=50):
    if type(limit)is not int or not 1<=limit<=100:raise ValueError("Draft limit is invalid.")
    cur=conn.execute("SELECT id FROM reply_draft ORDER BY updated_at DESC LIMIT ?",(limit,));return [_row(conn,r[0]) for r in cur.fetchall()]
def create(conn,fixture_id,tone):
    if fixture_id not in FIXTURES or tone not in TONES:raise ValueError("Choose a listed fixture conversation and tone.")
    msg=FIXTURES[fixture_id];stamp=_now();ident=uuid.uuid4().hex
    recipients=[msg["sender"]]
    conn.execute("INSERT INTO reply_draft(id,account_id,fixture_id,thread_id,recipients,subject,body,attachments,tone,state,created_at,updated_at,contact_id,commitment_id,task_id) VALUES(?,?,?,?,?,?,?,?,?,'proposed',?,?,NULL,NULL,NULL)",
        (ident,FAKE_ACCOUNT,fixture_id,msg["thread_id"],json.dumps(recipients),msg["subject"],TONES[tone],json.dumps(msg["attachments"]),tone,stamp,stamp))
    conn.execute("INSERT INTO reply_draft_revision(draft_id,body,tone,created_at) VALUES(?,?,?,?)",(ident,TONES[tone],tone,stamp))
    out=_row(conn,ident);out["source"]={"provider":"fake","message_id":fixture_id,"thread_id":msg["thread_id"],"sender":msg["sender"],"subject":msg["subject"],"excerpt":msg["excerpt"]};return out
def update(conn,ident,body):
    if not isinstance(body,dict) or set(body)!={"body","tone","contact_id","commitment_id","task_id"}:raise ValueError("Draft edit fields are invalid.")
    if not isinstance(body["body"],str) or not body["body"].strip() or len(body["body"])>4000 or body["tone"] not in TONES:raise ValueError("Draft text or tone is invalid.")
    current=_row(conn,ident)
    if current["state"] in ("approved","discarded"):raise ValueError("Approved or discarded local drafts are read-only.")
    contact_id=body["contact_id"]
    if contact_id is not None and (not isinstance(contact_id,str) or not conn.execute("SELECT 1 FROM contact WHERE id=?",(contact_id,)).fetchone()):raise ValueError("Choose a contact that still exists.")
    commitment_id,task_id=body["commitment_id"],body["task_id"]
    if commitment_id is not None and (not isinstance(commitment_id,str) or not conn.execute("SELECT 1 FROM commitment WHERE id=?",(commitment_id,)).fetchone()):raise ValueError("Choose an existing commitment.")
    if task_id is not None and (not isinstance(task_id,str) or not conn.execute("SELECT 1 FROM personal_task WHERE id=?",(task_id,)).fetchone()):raise ValueError("Choose an existing task.")
    stamp=_now();conn.execute("UPDATE reply_draft SET body=?,tone=?,contact_id=?,commitment_id=?,task_id=?,state='edited',updated_at=? WHERE id=?",(body["body"].strip(),body["tone"],contact_id,commitment_id,task_id,stamp,ident))
    conn.execute("INSERT INTO reply_draft_revision(draft_id,body,tone,contact_id,commitment_id,task_id,created_at) VALUES(?,?,?,?,?,?,?)",(ident,body["body"].strip(),body["tone"],contact_id,commitment_id,task_id,stamp))
    return _row(conn,ident)

def mark_ready(conn,ident,digest):
    current=_row(conn,ident)
    if current["state"] in ("discarded","approved") or not isinstance(digest,str) or current["digest"]!=digest:raise ValueError("Refresh the exact local review preview.")
    stamp=_now();conn.execute("UPDATE reply_draft SET state='ready_for_review',updated_at=? WHERE id=?",(stamp,ident));return _row(conn,ident)

def discard(conn,ident,digest):
    current=_row(conn,ident)
    if current["state"]=="discarded" or not isinstance(digest,str) or current["digest"]!=digest:raise ValueError("Refresh the exact local draft before discarding.")
    stamp=_now();conn.execute("UPDATE reply_draft SET state='discarded',updated_at=? WHERE id=?",(stamp,ident));out=_row(conn,ident);out["note"]="Discarded locally and retained in the operation history. No Gmail draft was created or sent.";return out
def approve(conn,ident,digest):
    if not isinstance(digest,str) or len(digest)!=64:raise ValueError("Refresh the local approval preview.")
    current=_row(conn,ident)
    if current["state"]=="approved" or current["digest"]!=digest:raise ValueError("Draft changed; review a fresh local approval preview.")
    stamp=_now();conn.execute("UPDATE reply_draft SET state='approved',updated_at=? WHERE id=?",(stamp,ident))
    out=_row(conn,ident);out["approval_note"]="Approved locally only. No Gmail draft was created and nothing was sent.";return out
