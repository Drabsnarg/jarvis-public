"""Durable safe steps: known tool results resume; an uncertain tool call never replays."""
import hashlib
import json

WEB_MARKER = "__untrusted_web__"
MAIL_MARKER = "__untrusted_mail__"  # v1.1.20 row 5: mail text entered the run (its read IDs are not kept)
# r6 (ultrareview 7): the shared sub-agent run state rides in the tagged list as one marker entry, so
# a legacy-loop resume cannot reset the child count, budgets or the run-wide ceiling (no schema change).
SUBRUN_MARKER = "__subrun__"


def signature(spec,task):return hashlib.sha256(json.dumps([spec,task],sort_keys=True,ensure_ascii=False).encode()).hexdigest()


def load(conn,task_id,signature):
    if task_id is None:return None
    row=conn.execute('SELECT spec_hash,transcript,steps,tagged,state,plan FROM agent_job_checkpoint WHERE task_id=?',(task_id,)).fetchone()
    if not row:return None
    from .agents import AgentRefused
    if row[0]!=signature:raise AgentRefused('checkpoint_configuration_changed')
    if row[4] not in ('prompt','planned'):raise AgentRefused('uncertain_tool_completion')
    tagged = json.loads(row[3])
    # Older checkpoints predate the marker. A public tag may have come from a
    # web result; treating it as untrusted is the safe upgrade behavior.
    web = WEB_MARKER in tagged or "public" in tagged
    sub = next((t for t in tagged if t.startswith(SUBRUN_MARKER)), None)
    return dict(transcript=row[1],steps=row[2],
                tagged=[t for t in tagged if t not in (WEB_MARKER, MAIL_MARKER) and not t.startswith(SUBRUN_MARKER)],
                untrusted_web=web,untrusted_mail=MAIL_MARKER in tagged,state=row[4],
                plan=json.loads(row[5]) if row[5] else None,
                subrun=json.loads(sub[len(SUBRUN_MARKER):]) if sub else None)


def put(conn,task_id,signature,transcript,steps,tagged,state='prompt',plan=None,untrusted_web=False,untrusted_mail=False,subrun=None):
    if task_id is None:return
    markers = ({WEB_MARKER} if untrusted_web else set()) | ({MAIL_MARKER} if untrusted_mail else set())
    if subrun is not None:
        markers |= {SUBRUN_MARKER + json.dumps(subrun, sort_keys=True)}
    conn.execute('INSERT INTO agent_job_checkpoint VALUES (?,?,?,?,?,?,?) ON CONFLICT(task_id) DO UPDATE SET spec_hash=excluded.spec_hash,transcript=excluded.transcript,steps=excluded.steps,tagged=excluded.tagged,state=excluded.state,plan=excluded.plan',
                 (task_id,signature,transcript,steps,json.dumps(sorted(set(tagged) | markers)),state,json.dumps(plan) if plan else None))


def safe(conn,task_id):
    row=conn.execute('SELECT state FROM agent_job_checkpoint WHERE task_id=?',(task_id,)).fetchone()
    return bool(row and row[0] in ('prompt','planned'))
