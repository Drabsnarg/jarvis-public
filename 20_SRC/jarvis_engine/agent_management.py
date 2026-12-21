"""Owned DAG links, bounded delegation and recoverable lifecycle for custom agents.

Links grant no tools. Delegated jobs deliberately support AI drafting only: no child's standing
tools, imported secrets or spending authority are inherited by a parent. CJ must explicitly link
an existing shared child. Agent-created children start on demand with no standing grants.
"""
import datetime as dt
import json

from . import agents, control, grants

DEFAULTS = dict(enabled=False, max_children=5, max_depth=3, max_jobs_day=20, max_queue=20, max_calls=2)
BOUNDS = dict(max_children=(0, 20), max_depth=(1, 5), max_jobs_day=(0, 100), max_queue=(1, 100), max_calls=(1, 6))


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')


def lifecycle(conn, name):
    row = conn.execute('SELECT state FROM agent_lifecycle WHERE name=?', (name,)).fetchone()
    return row[0] if row else 'active'


def _active(conn, name):
    if not isinstance(name, str) or not agents.NAME.fullmatch(name) or name not in agents.names(conn):
        raise agents.AgentRefused('unknown')
    if lifecycle(conn, name) != 'active':
        raise agents.AgentRefused('inactive')


def policy(conn, parent):
    row = conn.execute('SELECT enabled,max_children,max_depth,max_jobs_day,max_queue,max_calls '
                       'FROM agent_management_policy WHERE parent=?', (parent,)).fetchone()
    return dict(zip(DEFAULTS, row)) if row else dict(DEFAULTS)


@agents.atomic
def set_policy(conn, log, parent, values, actor):
    agents._cj(actor)
    _active(conn, parent)
    if not isinstance(values, dict) or set(values) != set(DEFAULTS) or type(values['enabled']) is not bool:
        raise agents.AgentRefused('bad_management_policy')
    for key, (lo, hi) in BOUNDS.items():
        if type(values[key]) is not int or not lo <= values[key] <= hi:
            raise agents.AgentRefused('bad_management_policy')
    conn.execute('INSERT INTO agent_management_policy VALUES (?,?,?,?,?,?,?) ON CONFLICT(parent) DO UPDATE SET '
                 'enabled=excluded.enabled,max_children=excluded.max_children,max_depth=excluded.max_depth,'
                 'max_jobs_day=excluded.max_jobs_day,max_queue=excluded.max_queue,max_calls=excluded.max_calls',
                 (parent, *(values[k] for k in DEFAULTS)))
    log.write('setting', 'jarvis', actor, code='management_policy', detail='agent='+parent)


def _authority(conn, parent, actor):
    _active(conn, parent)
    p = policy(conn, parent)
    if actor in control.CJ_ACTORS:
        return p
    if actor != 'agent:'+parent or agents.stopped(conn, parent) or not p['enabled'] or not grants.live(conn, parent, 'manage_agents'):
        raise agents.AgentRefused('delegation_denied')
    return p


def links(conn):
    return [dict(zip(('id','parent','child','owner'), r)) for r in conn.execute(
        'SELECT id,parent,child,owner FROM agent_link WHERE active=1 ORDER BY id')]


def _depths(edges):
    children, parents = {}, {}
    for parent, child in edges:
        children.setdefault(parent, []).append(child)
        parents.setdefault(child, []).append(parent)
    memo, visiting = {}, set()
    def depth(node):
        if node in visiting:
            raise agents.AgentRefused('cycle')
        if node not in memo:
            visiting.add(node)
            memo[node] = 1 + max((depth(p) for p in parents.get(node, [])), default=0)
            visiting.remove(node)
        return memo[node]
    for node in set(children) | set(parents):
        depth(node)
    return memo


@agents.atomic
def link(conn, log, parent, child, actor):
    p = _authority(conn, parent, actor)
    _active(conn, child)
    if actor not in control.CJ_ACTORS:
        owner = conn.execute('SELECT created_by FROM agent_lifecycle WHERE name=?', (child,)).fetchone()
        if not owner or owner[0] != parent:
            raise agents.AgentRefused('shared_child_needs_cj')
    current = links(conn)
    if any(x['parent']==parent and x['child']==child for x in current):
        raise agents.AgentRefused('exists')
    if sum(x['parent']==parent for x in current) >= p['max_children']:
        raise agents.AgentRefused('creation_limit')
    edges = [(x['parent'],x['child']) for x in current] + [(parent,child)]
    depth = _depths(edges)
    # Check every affected existing parent's configured depth, not only the new edge's parent.
    for node, d in depth.items():
        if d > 6:
            raise agents.AgentRefused('creation_limit')
    def below(node, seen=None):
        seen = set() if seen is None else seen
        return max([0]+[1+below(c, seen | {node}) for a,c in edges if a==node and c not in seen])
    for a in {a for a,c in edges}:
        if below(a) > policy(conn,a)['max_depth']:
            raise agents.AgentRefused('creation_limit')
    cur = conn.execute('INSERT INTO agent_link(parent,child,created,owner) VALUES (?,?,?,?)',
                       (parent,child,now(),parent))
    log.write('setting','jarvis',actor if actor in control.CJ_ACTORS else 'core',code='agent_link',
              detail='parent=%s,child=%s' % (parent,child))
    return cur.lastrowid


@agents.atomic
def unlink(conn, log, parent, child, actor):
    _authority(conn, parent, actor)
    row = conn.execute('SELECT id FROM agent_link WHERE parent=? AND child=? AND active=1', (parent,child)).fetchone()
    if not row:
        raise agents.AgentRefused('unknown_link')
    conn.execute('UPDATE agent_link SET active=0 WHERE id=?', (row[0],))
    conn.execute('UPDATE agent_delegation SET cancelled=1 WHERE link_id=?', (row[0],))
    conn.execute("UPDATE agent_task SET state='cancelled',why='link_removed',finished_ts=? WHERE state='queued' AND id IN "
                 '(SELECT task_id FROM agent_delegation WHERE link_id=?)', (now(),row[0]))
    log.write('setting','jarvis',actor if actor in control.CJ_ACTORS else 'core',code='agent_unlink',
              detail='parent=%s,child=%s' % (parent,child))


remove_link=unlink  # explicit metadata operation for callers that also work with filesystem paths


@agents.atomic
def create_child(conn, log, ah, parent, spec, actor):
    p = _authority(conn,parent,actor)
    old = agents.get(conn,ah,parent)
    if not isinstance(spec,dict) or set(spec)-{'name','purpose','instructions','examples'}:
        raise agents.AgentRefused('bad_fields')
    spec = dict(spec, model=old['model'], data_class=old['data_class'], schedule={'kind':'on_demand'},
                caps=dict(old['caps'], runs_per_day=min(old['caps']['runs_per_day'],5),
                          ai_calls_per_day=min(old['caps']['ai_calls_per_day'],p['max_calls'])))
    # Pre-check total creations as well as live links: unlinking cannot reset creation authority.
    count = conn.execute('SELECT COUNT(*) FROM agent_lifecycle WHERE created_by=?', (parent,)).fetchone()[0]
    if count >= p['max_children']:
        raise agents.AgentRefused('creation_limit')
    agents._create_authorized(conn,log,ah,spec,actor)
    conn.execute('INSERT INTO agent_lifecycle VALUES (?,?,?,?)', (spec['name'],'active',parent,now()))
    link(conn,log,parent,spec['name'],actor)
    return spec['name']


@agents.atomic
def delegate(conn, log, ah, parent, child, text, actor):
    from . import permissions  # F0 (D107)
    if not permissions.check(conn, "subagent", "delegate", actor=actor, log=log):
        raise agents.AgentRefused('permission_refused')
    p = _authority(conn,parent,actor)
    if not p['enabled'] or not grants.live(conn,parent,'manage_agents'):
        raise agents.AgentRefused('delegation_denied')
    _active(conn,child)
    row=conn.execute('SELECT id FROM agent_link WHERE parent=? AND child=? AND active=1',(parent,child)).fetchone()
    if not row:
        raise agents.AgentRefused('unknown_link')
    if not grants.live(conn,parent,'use_ai'):
        raise agents.AgentRefused('no_ai_grant')
    today=now()[:10]
    if conn.execute('SELECT COUNT(*) FROM agent_delegation WHERE parent=? AND substr(created,1,10)=?',(parent,today)).fetchone()[0]>=p['max_jobs_day']:
        raise agents.AgentRefused('delegation_limit')
    if conn.execute("SELECT COUNT(*) FROM agent_task WHERE agent=? AND state IN ('queued','running')",(child,)).fetchone()[0]>=p['max_queue']:
        raise agents.AgentRefused('delegation_limit')
    text=agents._text(text,agents.LIMITS['task'],'task',required=True)
    from . import secretscan
    if secretscan.find(text):
        raise agents.AgentRefused('secret')
    task=agents._enqueue(conn,log,child,text,'delegation',actor if actor in control.CJ_ACTORS else 'core')
    conn.execute('INSERT INTO agent_delegation(task_id,parent,child,link_id,created,actor,max_calls) VALUES (?,?,?,?,?,?,?)',
                 (task,parent,child,row[0],now(),actor,p['max_calls']))
    log.write('task','jarvis',actor if actor in control.CJ_ACTORS else 'core',code='delegated',
              detail='parent=%s,child=%s,task=%d' % (parent,child,task))
    return task


def delegation(conn, task):
    r=conn.execute('SELECT task_id,parent,child,link_id,max_calls,calls,cancelled FROM agent_delegation WHERE task_id=?',(task,)).fetchone()
    return dict(zip(('task_id','parent','child','link_id','max_calls','calls','cancelled'),r)) if r else None


def job_result(conn,ah,parent,task,actor):
    _authority(conn,parent,actor)
    if type(task) is not int or task<1:
        raise agents.AgentRefused('delegation_denied')
    d=delegation(conn,task)
    if not d or d['parent']!=parent:
        raise agents.AgentRefused('delegation_denied')
    t=agents.get_task(conn,task)
    result=dict(task=task,child=d['child'],state=t['state'],why=t['why'],text=None)
    if t['state']=='done' and t['result']:
        result['text']=ah.read(ah.folder(d['child'],'output'),t['result'],512*1024)[:8000]
    return result


def check_job(conn, job):
    d=delegation(conn,job)
    if not d or d['cancelled'] or agents.stopped(conn,d['parent']) or agents.stopped(conn,d['child']):
        return None
    task=agents.get_task(conn,job)
    if not task or task['state']!='running' or agents.task_cancelled(conn,job):
        return None
    row=conn.execute('SELECT active FROM agent_link WHERE id=?',(d['link_id'],)).fetchone()
    if not row or not row[0] or not policy(conn,d['parent'])['enabled']:
        return None
    if not grants.live(conn,d['parent'],'manage_agents'):
        return None
    return d


def effective_ai(ctx, child):
    d=check_job(ctx.conn,ctx.delegation_task)
    if not d or d['child']!=child:
        return []
    rows=grants.live(ctx.conn,d['parent'],'use_ai')
    return [dict(rows[0],agent=child,delegated_from=d['parent'])] if rows else []


@agents.atomic
def reserve_ai(conn, log, ah, task_id, child, clock):
    d=check_job(conn,task_id)
    if not d or d['child']!=child or d['calls']>=min(d['max_calls'],policy(conn,d['parent'])['max_calls']):
        raise agents.AgentRefused('delegation_denied')
    rows=grants.live(conn,d['parent'],'use_ai')
    if not rows:
        raise agents.AgentRefused('no_ai_grant')
    grant=rows[0]
    parent=agents.get(conn,ah,d['parent'])
    # r6 (builder self-review #3): the daily AI cap is per agent (D112) - by_child rows excluded;
    # the grant rate caps below still count the children's uses.
    if grants.uses(conn,d['parent'],'use_ai',clock-dt.timedelta(days=1),own_only=True)>=parent['caps']['ai_calls_per_day']:
        raise agents.AgentRefused('delegation_limit')
    for interval,key in ((dt.timedelta(hours=1),'per_hour'),(dt.timedelta(days=1),'per_day')):
        if grants.uses(conn,d['parent'],'use_ai',clock-interval)>=grant[key]:
            raise agents.AgentRefused('delegation_limit')
    conn.execute('UPDATE agent_delegation SET calls=calls+1 WHERE task_id=?',(task_id,))
    conn.execute('INSERT INTO agent_tool_use(ts,agent,tool,ok,why) VALUES (?,?,?,?,?)',
                 (clock.isoformat(timespec='seconds'),d['parent'],'use_ai',1,'delegated'))
    return d


@agents.atomic
@control.withdraws(lambda a: "agent_stopped" if a.get("state") != "active" else None)
def change_lifecycle(conn, log, name, state, actor):
    agents._cj(actor)
    if name not in agents.names(conn) or state not in ('active','archived','trash'):
        raise agents.AgentRefused('bad_value')
    conn.execute('INSERT INTO agent_lifecycle VALUES (?,?,NULL,?) ON CONFLICT(name) DO UPDATE SET state=excluded.state,updated=excluded.updated',
                 (name,state,now()))
    agents._put(conn,agents.PAUSE+name,'paused')  # restore always remains paused
    if state!='active':
        for grant in grants.live(conn,name): grants.revoke(conn,log,name,grant['tool'],actor)
        conn.execute('UPDATE agent_delegation SET cancelled=1 WHERE parent=? OR child=?',(name,name))
        conn.execute("UPDATE agent_task SET state='cancelled',why='inactive',finished_ts=? WHERE state='queued' AND "
                     '(agent=? OR id IN (SELECT task_id FROM agent_delegation WHERE parent=?))',(now(),name,name))
    log.write('setting','jarvis',actor,code='agent_lifecycle',detail='name=%s,state=%s'%(name,state))


@agents.atomic
def duplicate(conn, log, ah, source, target, actor):
    agents._cj(actor)
    old=agents.get(conn,ah,source)
    raw={k:v for k,v in old.items() if k in agents.FIELDS and k not in ('knowledge','feedback')}
    raw.update(name=target,schedule={'kind':'on_demand'})
    agents.create(conn,log,ah,raw,actor)
    for fname in old['knowledge']:
        agents.add_knowledge(conn,log,ah,target,fname,ah.read(ah.folder(source,'knowledge'),fname,agents.LIMITS['knowledge_bytes']),actor)
    agents._put(conn,agents.PAUSE+target,'paused')
    return target


def export(conn, ah, name):
    spec=agents.get(conn,ah,name)
    return dict(format='jarvis-agent-archive/1',spec=spec,knowledge={f:ah.read(ah.folder(name,'knowledge'),f,agents.LIMITS['knowledge_bytes'])
                                                               for f in spec['knowledge']},
                note='Text/configuration only. No secrets, grants, jobs or active schedules are authorized by import.')


def view(conn, name):
    ls=links(conn)
    jobs=[dict(zip(('id','parent','child','created','actor','calls','cancelled','state','result','why'),r)) for r in conn.execute(
        'SELECT d.task_id,d.parent,d.child,d.created,d.actor,d.calls,d.cancelled,t.state,t.result,t.why '
        'FROM agent_delegation d JOIN agent_task t ON t.id=d.task_id WHERE d.parent=? OR d.child=? ORDER BY d.task_id DESC LIMIT 100',(name,name))]
    return dict(lifecycle=lifecycle(conn,name),policy=policy(conn,name),
                parents=[x for x in ls if x['child']==name],children=[x for x in ls if x['parent']==name],jobs=jobs)
