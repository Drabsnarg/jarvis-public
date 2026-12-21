"""Supervised project drafts with exact approval, bounded waivers and held process ownership.

Production account/sandbox verification is deliberately unconfigured. Tests inject disposable
launchers. No arbitrary command, PID, shell expression or provider model text is an invocation.
"""
import hashlib
import json
import os
import stat
from pathlib import Path
import time
import uuid

from . import action_approvals as approval, agents, control, dataroot, secretscan

DEFAULT = dict(enabled=False,engine='codex',executable='',permissions_profile='',account_verified=False,
               share_prompt=False,max_seconds=120,version=0)
LIMITS = 'Draft from reviewed text only, in an isolated Jarvis folder. Repository editing is not enabled. No tools, commands, secrets, sends, publishing, terms, spending or deletion.'


def project(root,pid,label_reader):
    from . import agent_tools
    if not isinstance(pid,str) or pid.casefold()=='999_pcarchive' or any(x.casefold()=='999_pcarchive' for x in Path(root).parts) or label_reader(root)!='AITOOLS':
        raise agents.AgentRefused('project_not_allowed')
    return agent_tools.checked_project(root,pid)


def _get(conn,key,default):
    r=conn.execute('SELECT value FROM engine_state WHERE key=?',(key,)).fetchone()
    return json.loads(r[0]) if r else default


def _put(conn,key,value):
    agents._put(conn,key,json.dumps(value,ensure_ascii=False))


def config(conn,pid):
    return _get(conn,'project_dispatch:'+pid,dict(DEFAULT))


def program_hash(path):
    if not isinstance(path,str) or not os.path.isabs(path) or not path.lower().endswith('.exe'):
        raise agents.AgentRefused('dispatch_unconfigured')
    current=os.path.abspath(path)
    while current:
        st=os.lstat(current)
        if stat.S_ISLNK(st.st_mode) or getattr(st,'st_file_attributes',0)&0x400:
            raise agents.AgentRefused('project_not_allowed')
        parent=os.path.dirname(current)
        if parent==current:break
        current=parent
    if os.path.normcase(os.path.realpath(path))!=os.path.normcase(os.path.abspath(path)):
        raise agents.AgentRefused('project_not_allowed')
    if os.path.getsize(path)>256*1024*1024:raise agents.AgentRefused('too_big')
    with open(path,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


@agents.atomic
def configure(conn,log,root,pid,values,actor,label_reader):
    agents._cj(actor);project(root,pid,label_reader)
    if not isinstance(values,dict) or set(values)!=set(DEFAULT)-{'version'}:
        raise agents.AgentRefused('bad_dispatch_config')
    if any(type(values[k])is not bool for k in ('enabled','account_verified','share_prompt')):
        raise agents.AgentRefused('bad_dispatch_config')
    if values['engine'] not in ('codex','claude') or type(values['max_seconds'])is not int or not 30<=values['max_seconds']<=1800:
        raise agents.AgentRefused('bad_dispatch_config')
    if not isinstance(values['permissions_profile'],str) or len(values['permissions_profile'])>80 or any(
            c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-' for c in values['permissions_profile']):
        raise agents.AgentRefused('bad_dispatch_config')
    if values['executable']:
        if os.path.basename(values['executable']).lower()!=values['engine']+'.exe':
            raise agents.AgentRefused('bad_dispatch_config')
        program_hash(values['executable'])
    old=config(conn,pid)
    _put(conn,'project_dispatch:'+pid,dict(values,version=old['version']+1))
    _put(conn,'project_waiver:'+pid,None)  # config changes revoke every prior scope
    log.write('setting','jarvis',actor,code='dispatch_config',detail='version=%d'%(old['version']+1))


def payload(conn,root,pid,prompt,label_reader):
    folder=project(root,pid,label_reader)
    cfg=config(conn,pid)
    if not cfg['enabled'] or not cfg['account_verified'] or not cfg['share_prompt']:
        raise agents.AgentRefused('dispatch_unconfigured')
    if cfg['engine']=='codex' and not cfg['permissions_profile'].strip():
        raise agents.AgentRefused('dispatch_unconfigured')
    prompt=agents._text(prompt,16000,'task',required=True)
    if secretscan.find(prompt):raise agents.AgentRefused('secret')
    return dict(project_id=pid,project=folder,prompt=prompt,engine=cfg['engine'],executable=cfg['executable'],
                executable_sha256=program_hash(cfg['executable']),permissions_profile=cfg['permissions_profile'],
                bridge_sha256=hashlib.sha256(Path(__file__).with_name('project_dispatch_bridge.ps1').read_bytes()).hexdigest(),
                config_version=cfg['version'],max_seconds=cfg['max_seconds'],intent='draft',limits=LIMITS)


@agents.atomic
def propose(conn,log,root,pid,prompt,actor,label_reader,clock=time.time):
    agents._cj(actor)
    p=payload(conn,root,pid,prompt,label_reader)
    row=approval.request(conn,log,'project_dispatch',p,actor,clock=clock)
    waiver=_get(conn,'project_waiver:'+pid,None)
    if waiver and clock()<waiver['expires'] and waiver['remaining']>0 and waiver['scope_sha256']==approval.digest(p):
        conn.execute("UPDATE managed_approval SET state='approved',decided_by=?,grant_id=? WHERE id=?",(actor,waiver['id'],row['id']))
        waiver['remaining']-=1;_put(conn,'project_waiver:'+pid,waiver)
        log.write('approval','jarvis',actor,code='dispatch_waiver',detail='bounded_draft')
    return approval.get(conn,row['id'])


@agents.atomic
def set_waiver(conn,log,root,pid,prompt,seconds,count,actor,label_reader,clock=time.time):
    agents._cj(actor)
    if type(seconds)is not int or not 30<=seconds<=3600 or type(count)is not int or not 1<=count<=10:
        raise agents.AgentRefused('bad_dispatch_config')
    p=payload(conn,root,pid,prompt,label_reader)
    # Exact draft, executable, configuration and time limits. Never a wildcard job grant.
    waiver=dict(id=uuid.uuid4().hex,scope_sha256=approval.digest(p),expires=clock()+seconds,remaining=count,scope=p)
    _put(conn,'project_waiver:'+pid,waiver)
    log.write('approval','jarvis',actor,code='waiver_created',detail='bounded_draft')
    return waiver


def revoke_waiver(conn,log,pid,actor):
    agents._cj(actor);_put(conn,'project_waiver:'+pid,None)
    log.write('setting','jarvis',actor,code='waiver_revoked')


def view(conn,pid=None):
    jobs=[dict(zip(('id','approval_id','payload','state','created','started','finished','owner','pid','result','stop_requested'),r))
          for r in conn.execute('SELECT * FROM project_dispatch_job ORDER BY created DESC LIMIT 100')]
    for job in jobs:job['payload']=json.loads(job['payload'])
    approvals=approval.listing(conn)
    for item in approvals:
        if item['kind']=='project_file_write':item['execution']=_get(conn,'project_write:'+item['id'],None)
    return dict(config=config(conn,pid) if pid else None,waiver=_get(conn,'project_waiver:'+pid,None) if pid else None,
                prompt_drafter=_get(conn,'gpt_prompt_drafter',dict(enabled=False,account_ref='',model='',cost_cap=0)),
                approvals=approvals,jobs=jobs,limits=LIMITS,
                integration='Unconfigured until CJ verifies an existing CLI account and its permission profile. No billing fallback.')


def configure_drafter(conn,log,values,actor):
    agents._cj(actor)
    if not isinstance(values,dict) or set(values)!={'enabled','account_ref','model','cost_cap'} or values['enabled'] is not False:
        raise agents.AgentRefused('dispatch_unconfigured')
    if not all(isinstance(values[k],str) and len(values[k])<=128 and not secretscan.find(values[k]) for k in ('account_ref','model')):
        raise agents.AgentRefused('bad_dispatch_config')
    if type(values['cost_cap'])not in (int,float) or not 0<=values['cost_cap']<=100:
        raise agents.AgentRefused('bad_dispatch_config')
    _put(conn,'gpt_prompt_drafter',values)
    log.write('setting','jarvis',actor,code='gpt_drafter_config')


def draft_prompt(root,pid,label_reader):
    """Local deterministic drafting from selected notes; never send a repository wholesale."""
    from . import agent_tools
    project(root,pid,label_reader)
    parts=['Read the supplied project context and draft a bounded next-task proposal. '+LIMITS]
    parts.extend(agent_tools.project_notes(root,pid))
    return '\n\n'.join(parts)[:16000]


def stop(conn,job_id,actor):
    agents._cj(actor)
    if not isinstance(job_id,str) or len(job_id)!=32:raise agents.AgentRefused('unknown')
    row=conn.execute('SELECT state FROM project_dispatch_job WHERE id=?',(job_id,)).fetchone()
    if not row:raise agents.AgentRefused('unknown')
    conn.execute('UPDATE project_dispatch_job SET stop_requested=1 WHERE id=?',(job_id,))


class Dispatcher:
    """One core session owns live handles. Never adopts PIDs from persistent rows."""
    def __init__(self,root,label_reader,launch,clock=time.time):
        self.root,self.label_reader,self.launch,self.clock=root,label_reader,launch,clock
        self.session=uuid.uuid4().hex
        self.owned={}

    def recover(self,conn):
        conn.execute("UPDATE project_dispatch_job SET state='unknown',result='Previous owner disconnected; no automatic relaunch',finished=? "
                     "WHERE state IN ('launching','running')",(self.clock(),))

    def tick(self,conn,log):
        for ident,run in list(self.owned.items()):
            row=conn.execute('SELECT stop_requested,started,payload,owner FROM project_dispatch_job WHERE id=?',(ident,)).fetchone()
            if not row or row[3]!=self.session:continue
            p=json.loads(row[2]);exit_code=run.poll()
            cancelled=bool(row[0]) or control.engine_state(conn)!='running' or self.clock()-row[1]>=p['max_seconds']
            if cancelled:run.stop()
            if cancelled or exit_code is not None:
                text=run.result()[:8000]
                conn.execute('UPDATE project_dispatch_job SET state=?,finished=?,result=? WHERE id=?',
                             ('stopped' if cancelled else 'done' if exit_code==0 else 'failed',self.clock(),text,ident))
                run.close();del self.owned[ident]
        if self.owned or control.engine_state(conn)!='running':return
        row=conn.execute("SELECT id,sha256 FROM managed_approval WHERE kind='project_dispatch' AND state='approved' ORDER BY created LIMIT 1").fetchone()
        if not row:return
        ident=uuid.uuid4().hex
        try:
            conn.execute('BEGIN IMMEDIATE')
            approved=approval.get(conn,row[0])
            if approved['grant_id']:
                waiver=_get(conn,'project_waiver:'+approved['payload']['request']['project_id'],None)
                if not waiver or waiver['id']!=approved['grant_id'] or self.clock()>=waiver['expires']:
                    raise agents.AgentRefused('approval_expired')
            p=approval.consume(conn,log,row[0],row[1],'project_dispatch',clock=self.clock)
            current=payload(conn,self.root,p['project_id'],p['prompt'],self.label_reader)
            if 'file_work' in p:
                from . import project_changes
                project_changes.validate_work(self.root,p['project_id'],p['file_work'],self.label_reader)
                current['file_work']=p['file_work']
            if current!=p:raise agents.AgentRefused('approval_changed')
            conn.execute("INSERT INTO project_dispatch_job(id,approval_id,payload,state,created,started,owner) VALUES (?,?,?,'launching',?,?,?)",
                         (ident,row[0],approval.canonical(p),self.clock(),self.clock(),self.session))
            conn.execute('COMMIT')
        except (agents.AgentRefused,ValueError,OSError):
            if conn.in_transaction:conn.execute('ROLLBACK')
            conn.execute("UPDATE managed_approval SET state='rejected' WHERE id=? AND state='approved'",(row[0],))
            return
        except BaseException:
            if conn.in_transaction:conn.execute('ROLLBACK')
            raise
        try:
            run=self.launch(p,ident)
            self.owned[ident]=run
            conn.execute("UPDATE project_dispatch_job SET state='running',pid=? WHERE id=?",(run.pid,ident))
        except Exception as ex:
            run=self.owned.pop(ident,None)
            if run is not None:
                try:run.stop()
                finally:run.close()
            conn.execute("UPDATE project_dispatch_job SET state='failed',finished=?,result=? WHERE id=?",
                         (self.clock(),'Launch failed: '+type(ex).__name__,ident))
        log.write('run','jarvis','core',code='project_dispatch',detail='job='+ident)

    def close(self,conn=None):
        for ident,run in self.owned.items():
            try:run.stop()
            finally:run.close()
            if conn is not None:
                conn.execute("UPDATE project_dispatch_job SET state='stopped',finished=?,result='Owner shutdown' WHERE id=?",
                             (self.clock(),ident))
        self.owned.clear()
