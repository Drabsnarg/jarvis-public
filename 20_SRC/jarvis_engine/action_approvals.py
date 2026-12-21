"""Exact-action approvals: expiring, one-use, payload-bound and local CJ-only.

Approval is separate from consumption. An execution owner consumes once before launch; an
uncertain launch is never automatically retried. Remote membership is not authentication.
"""
import hashlib
import json
import re
import time
import uuid

from . import agents


def canonical(payload):
    return json.dumps(payload,sort_keys=True,separators=(',',':'),ensure_ascii=False)


def digest(payload):
    return hashlib.sha256(canonical(payload).encode('utf-8')).hexdigest()


def get(conn,ident):
    if not isinstance(ident,str) or not re.fullmatch('[0-9a-f]{32}',ident):raise agents.AgentRefused('unknown_approval')
    r=conn.execute('SELECT id,kind,payload,sha256,created,expires,state,decided_by,grant_id FROM managed_approval WHERE id=?',(ident,)).fetchone()
    if not r:raise agents.AgentRefused('unknown_approval')
    d=dict(zip(('id','kind','payload','sha256','created','expires','state','decided_by','grant_id'),r))
    try:d['payload']=json.loads(d['payload'])
    except ValueError:raise agents.AgentRefused('approval_changed')
    return d


@agents.atomic
def request(conn,log,kind,payload,actor,ttl=900,clock=time.time):
    agents._cj(actor)
    if kind not in ('project_dispatch','project_file_write','external_send','publish','permanent_delete') or type(ttl)is not int or not 30<=ttl<=3600:
        raise agents.AgentRefused('bad_action')
    ident=uuid.uuid4().hex
    created=clock(); expires=created+ttl
    bound=dict(action=kind,nonce=ident,expires=expires,request=payload)
    raw=canonical(bound)
    if len(raw.encode('utf-8'))>128*1024:raise agents.AgentRefused('too_big')
    sha=digest(bound)
    conn.execute('INSERT INTO managed_approval(id,kind,payload,sha256,created,expires) VALUES (?,?,?,?,?,?)',
                 (ident,kind,raw,sha,created,expires))
    log.write('approval','jarvis',actor,code='action_requested',detail='kind='+kind)
    return get(conn,ident)


def _validate(row,sha,clock):
    if row['payload'].get('nonce')!=row['id'] or row['payload'].get('action')!=row['kind']:
        raise agents.AgentRefused('approval_changed')
    if not isinstance(sha,str) or sha!=row['sha256'] or digest(row['payload'])!=sha:
        raise agents.AgentRefused('approval_changed')
    if clock()>=row['expires'] or row['payload'].get('expires')!=row['expires']:
        raise agents.AgentRefused('approval_expired')


@agents.atomic
def decide(conn,log,ident,sha,decision,actor,clock=time.time):
    agents._cj(actor)
    row=get(conn,ident);_validate(row,sha,clock)
    if row['state']!='pending' or decision not in ('approve','reject'):
        raise agents.AgentRefused('approval_used')
    state='approved' if decision=='approve' else 'rejected'
    conn.execute('UPDATE managed_approval SET state=?,decided_by=? WHERE id=?',(state,actor,ident))
    log.write('approval','jarvis',actor,code='action_'+state,detail='kind='+row['kind'])
    return get(conn,ident)


@agents.atomic
def consume(conn,log,ident,sha,kind,clock=time.time):
    row=get(conn,ident);_validate(row,sha,clock)
    if row['kind']!=kind or row['state']!='approved':raise agents.AgentRefused('approval_used')
    from . import permissions  # F0 (D107): an approved action is executed only through the one layer
    action='send' if kind=='external_send' else kind
    if not permissions.check(conn,'approval',action,actor=row.get('decided_by') or '',
                             approval=permissions.Approval(action,row.get('decided_by') or '',ident,sha),log=log):
        raise agents.AgentRefused('permission_refused')
    conn.execute("UPDATE managed_approval SET state='consumed' WHERE id=?",(ident,))
    log.write('approval','jarvis','core',code='action_consumed',detail='kind='+kind)
    return row['payload']['request']


def listing(conn,clock=time.time):
    conn.execute("UPDATE managed_approval SET state='expired' WHERE state IN ('pending','approved') AND expires<=?",(clock(),))
    return [get(conn,r[0]) for r in conn.execute('SELECT id FROM managed_approval ORDER BY created DESC LIMIT 100')]
