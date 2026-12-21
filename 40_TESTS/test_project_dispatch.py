"""Payload approvals, bounded waivers and owned handles; real accounts are never invoked."""
import concurrent.futures
import json
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
from engine_support import temp_home,forbid_network_and_spawn
from jarvis_engine import actionlog,agents,db,action_approvals as aa,project_dispatch as pd,project_process


class Run:
    pid=991
    def __init__(self):self.stops=0;self.closes=0;self.code=None
    def poll(self):return self.code
    def stop(self):self.stops+=1;self.code=-1
    def close(self):self.closes+=1
    def result(self):return 'Fixture result'


class Dispatch(unittest.TestCase):
    def setUp(self):
        f=temp_home();self.base,self.home,self.vols=f.__enter__();self.addCleanup(f.__exit__,None,None,None)
        self.store=db.Store(self.home,self.base,self.vols);self.conn=self.store.open();self.addCleanup(self.conn.close)
        self.log=actionlog.ActionLog(self.conn,['jarvis']);self.time=1000.0
        self.root=Path(self.base,'projects');self.root.mkdir();Path(self.root,'DEMO').mkdir()
        Path(self.root,'DEMO','RESUME.md').write_text('ABOUT: A fixture.\nNEXT: Draft only.',encoding='utf-8')
        self.exe=Path(self.base,'codex.exe');self.exe.write_bytes(b'fixture, never executable')
        self.label=lambda p:'AITOOLS';self.cfg=dict(pd.DEFAULT);self.cfg.pop('version')
        self.cfg.update(enabled=True,executable=str(self.exe),permissions_profile='fixture',account_verified=True,share_prompt=True)
        pd.configure(self.conn,self.log,str(self.root),'DEMO',self.cfg,'cj_gui',self.label)
        self.launched=[]
        def launch(p,ident):
            self.launched.append((p,ident));return Run()
        self.owner=pd.Dispatcher(str(self.root),self.label,launch,clock=lambda:self.time)
        self.addCleanup(self.owner.close)

    def propose(self,text='Draft a summary.'):
        return pd.propose(self.conn,self.log,str(self.root),'DEMO',text,'cj_gui',self.label,clock=lambda:self.time)

    def approve(self,row):return aa.decide(self.conn,self.log,row['id'],row['sha256'],'approve','cj_gui',clock=lambda:self.time)

    def test_exact_approval_one_execution_no_repeat_and_only_held_handle_stopped(self):
        with forbid_network_and_spawn():
            request=self.propose();self.owner.tick(self.conn,self.log);self.assertEqual(self.launched,[])
            self.approve(request);self.owner.tick(self.conn,self.log)
            self.assertEqual(len(self.launched),1)
            unrelated=Run();ident=self.launched[0][1];owned=self.owner.owned[ident]
            self.owner.tick(self.conn,self.log);self.assertEqual(len(self.launched),1)
            pd.stop(self.conn,ident,'cj_gui');self.owner.tick(self.conn,self.log)
            self.assertEqual((owned.stops,owned.closes),(1,1))
            self.assertEqual((unrelated.stops,unrelated.closes),(0,0))
            with self.assertRaises(agents.AgentRefused):aa.consume(self.conn,self.log,request['id'],request['sha256'],'project_dispatch',clock=lambda:self.time)

    def test_changed_prompt_config_executable_or_hash_and_expiry_refuse(self):
        row=self.propose()
        with self.assertRaises(agents.AgentRefused):aa.decide(self.conn,self.log,row['id'],'0'*64,'approve','cj_gui',clock=lambda:self.time)
        self.approve(row);self.exe.write_bytes(b'changed binary')
        self.owner.tick(self.conn,self.log);self.assertEqual(self.launched,[])
        self.assertEqual(aa.get(self.conn,row['id'])['state'],'rejected')
        row=self.propose();self.time=row['expires']
        with self.assertRaises(agents.AgentRefused):self.approve(row)
        row=self.propose();self.approve(row)
        tampered=dict(row['payload']);tampered['request']=dict(tampered['request'],prompt='Changed')
        self.conn.execute('UPDATE managed_approval SET payload=? WHERE id=?',(aa.canonical(tampered),row['id']))
        self.owner.tick(self.conn,self.log);self.assertEqual(self.launched,[])

    def test_waiver_is_exact_bounded_expiring_and_revocable_before_launch(self):
        waiver=pd.set_waiver(self.conn,self.log,str(self.root),'DEMO','Draft only.',60,1,'cj_gui',self.label,clock=lambda:self.time)
        self.assertEqual(waiver['remaining'],1)
        self.assertEqual(self.propose('Different')['state'],'pending')
        granted=self.propose('Draft only.');self.assertEqual(granted['state'],'approved')
        self.assertEqual(self.propose('Draft only.')['state'],'pending')
        pd.revoke_waiver(self.conn,self.log,'DEMO','cj_gui')
        self.owner.tick(self.conn,self.log);self.assertEqual(self.launched,[])
        self.assertEqual(aa.get(self.conn,granted['id'])['state'],'rejected')

    def test_concurrent_consumers_cannot_launch_twice(self):
        row=self.propose();self.approve(row)
        launched=[]
        def tick(_):
            owner=pd.Dispatcher(str(self.root),self.label,lambda p,i:launched.append(i) or Run(),clock=lambda:self.time)
            with self.store.connect() as conn:owner.tick(conn,actionlog.ActionLog(conn,['jarvis']))
            owner.close()
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:list(pool.map(tick,range(2)))
        self.assertEqual(len(launched),1)
        self.assertEqual(self.conn.execute('SELECT COUNT(*) FROM project_dispatch_job').fetchone()[0],1)

    def test_failure_uncertainty_and_restart_never_relaunch_or_adopt_pid(self):
        row=self.propose();self.approve(row)
        self.owner.launch=lambda *a:(_ for _ in ()).throw(OSError('fixture spawn failure'))
        self.owner.tick(self.conn,self.log);self.owner.tick(self.conn,self.log)
        self.assertEqual(self.conn.execute('SELECT state FROM project_dispatch_job').fetchone()[0],'failed')
        self.conn.execute("UPDATE project_dispatch_job SET state='running',pid=999,owner='other'")
        self.owner.recover(self.conn)
        self.assertEqual(self.owner.owned,{})
        self.assertEqual(self.conn.execute('SELECT state FROM project_dispatch_job').fetchone()[0],'unknown')

    def test_paths_unconfigured_accounts_and_shell_text_are_data(self):
        for pid in ('../outside','999_PCARCHIVE','999_pcarchive'):
            with self.assertRaises((agents.AgentRefused,ValueError)):pd.project(str(self.root),pid,self.label)
        for field in ('enabled','account_verified','share_prompt'):
            values=dict(self.cfg,**{field:False});pd.configure(self.conn,self.log,str(self.root),'DEMO',values,'cj_gui',self.label)
            with self.assertRaises(agents.AgentRefused):self.propose()
        pd.configure(self.conn,self.log,str(self.root),'DEMO',self.cfg,'cj_gui',self.label)
        text='Draft literally: $(Remove-Item anything); `uname`; "quoted"\nSecond line.'
        row=self.propose(text);p=row['payload']['request']
        self.assertNotIn(text,project_process.arguments(p))
        self.assertEqual(p['prompt'],text)
        self.assertIn('A fixture.',pd.draft_prompt(str(self.root),'DEMO',self.label))


if __name__=='__main__':unittest.main()
