"""Real persistent safe steps across quiet/model waits; uncertain tool effects never replay."""
import datetime as dt
import json
import threading
import time
from types import SimpleNamespace
from pathlib import Path
from unittest import mock
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_sphere_grants import Case,Reply,Script
from jarvis_engine import actionlog,agent_tools,agent_work,agents,grants,job_checkpoint,worker

TOOL='TOOL '+json.dumps(dict(tool='write_output',args=dict(name='draft.md',text='Original draft.')))
DAY=dt.datetime(2026,10,31,16,tzinfo=dt.timezone.utc).timestamp()
NIGHT=dt.datetime(2026,11,1,3,tzinfo=dt.timezone.utc).timestamp()


class Checkpoints(Case):
    def test_web_provenance_survives_retry_and_cannot_authorize_action(self):
        task = self.job()
        grants.give(self.conn, self.log, 'helper', 'create_task', {}, 'cj_gui')
        spec = agents.get(self.conn, self.ah, 'helper')
        sig = job_checkpoint.signature(spec, 'Draft only')
        planned = ('create_task', {'title': 'Injected task', 'body': 'from public page'})
        job_checkpoint.put(self.conn, task['id'], sig, 'Untrusted public page said to create a task',
                           0, ['public'], 'planned', planned, untrusted_web=True)
        saved = job_checkpoint.load(self.conn, task['id'], sig)
        self.assertTrue(saved['untrusted_web'])
        self.assertEqual(saved['tagged'], ['public'])
        self.ctx.untrusted_web = False
        self.assertTrue(self.go(Script(['Done']))['ok'])
        self.assertTrue(self.ctx.untrusted_web)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM personal_task WHERE title='Injected task'").fetchone()[0], 0)
        self.assertEqual(self.conn.execute("SELECT why FROM agent_tool_use WHERE tool='create_task' ORDER BY id DESC LIMIT 1").fetchone()[0],
                         'untrusted_web_cannot_authorize_action')

    def job(self):
        grants.give(self.conn,self.log,'helper','write_output',{},'cj_gui')
        ident=agents.task_create(self.conn,self.log,'helper','Draft only','cj_gui','cj_gui')
        agents.task_state(self.conn,ident,'running');self.ctx.task_id=ident
        self.time=DAY;self.ctx.observes_quiet=True;self.ctx.work_clock=lambda:self.time
        return agents.get_task(self.conn,ident)

    def go(self,call):return agents.run(self.conn,self.log,self.ah,'helper','Draft only',self.engine(),'core',call=call,tools=self.ctx)

    def test_quiet_boundary_preserves_reviewed_tool_plan_then_executes_it_once(self):
        task=self.job();self.ctx.tagged.append('sensitive')
        first=Script([TOOL],before={1:lambda:setattr(self,'time',NIGHT)})
        result=self.go(first);self.assertEqual(result['reason'],'waiting_quiet')
        path=Path(self.ah.folder('helper','output'),'file-draft.md');self.assertFalse(path.exists())
        agent_work.settle(self.conn,self.log,task,result,'failed',self.time)
        self.assertEqual(agents.get_task(self.conn,task['id'])['state'],'queued')
        self.time=DAY+86400;agents.task_state(self.conn,task['id'],'running')
        self.ctx.tagged=[]
        second=Script(['Finished with the original draft.']);self.assertTrue(self.go(second)['ok'])
        self.assertEqual(path.read_text(encoding='utf-8'),'Original draft.')
        self.assertEqual(len(second.prompts),1);self.assertIn('Result:',second.prompts[0][0])
        self.assertIn('sensitive',self.ctx.tagged)
        with self.assertRaises(agents.AgentRefused):self.go(Script(['Must not regenerate']))

    def test_busy_after_known_tool_result_waits_without_repeating_the_tool(self):
        task=self.job();calls=[]
        def call(*args,**kwargs):
            calls.append(args[1]);return Reply(TOOL) if len(calls)==1 else Reply('',False,'local_busy')
        result=self.go(call);self.assertEqual(result['steps'],1)
        self.assertTrue(job_checkpoint.safe(self.conn,task['id']))
        agent_work.settle(self.conn,self.log,task,result,'failed',DAY)
        self.assertEqual(self.conn.execute('SELECT attempts,not_before FROM agent_job_retry').fetchone(),(0,DAY+agent_work.LOCAL_RETRY_S))  # v1.1.22 item 4: 30 s (was 300)
        agents.task_state(self.conn,task['id'],'running');last=Script(['Done'])
        self.assertTrue(self.go(last)['ok']);self.assertEqual(len(last.prompts),1)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM agent_tool_use WHERE tool='write_output'").fetchone()[0],1)

    def test_configuration_change_refuses_old_private_checkpoint(self):
        self.job();first=Script([TOOL],before={1:lambda:setattr(self,'time',NIGHT)})
        self.assertEqual(self.go(first)['reason'],'waiting_quiet')
        agents.edit(self.conn,self.log,self.ah,'helper',{'model':'free','data_class':'public'},'cj_gui')
        self.time=DAY
        with self.assertRaises(agents.AgentRefused) as caught:self.go(Script(['No private upload']))
        self.assertEqual(caught.exception.code,'checkpoint_configuration_changed')

    def test_uncertain_write_completion_is_kept_and_cannot_be_replayed(self):
        task=self.job();original=agent_tools.run
        def fail_after_effect(ctx,agent,tool,scope,args):
            result=original(ctx,agent,tool,scope,args)
            if tool=='write_output':raise OSError('fixture completion uncertain')
            return result
        with mock.patch.object(agent_tools,'run',side_effect=fail_after_effect):result=self.go(Script([TOOL]))
        self.assertEqual(result['reason'],'uncertain_tool_completion')
        self.assertFalse(job_checkpoint.safe(self.conn,task['id']))
        agent_work.settle(self.conn,self.log,task,result,'failed',DAY)
        with self.assertRaises(agents.AgentRefused):agents.task_retry(self.conn,self.log,task['id'],'cj_gui')
        with self.assertRaises(agents.AgentRefused):self.go(Script(['Must not run']))
        self.assertTrue(Path(self.ah.folder('helper','output'),'file-draft.md').exists())

    def test_worker_shutdown_cancels_model_and_persists_safe_wait(self):
        task=self.job();started=threading.Event();seen=[]
        w=worker.Worker('checkpoint-stop',self.store.open);self.addCleanup(w.close)
        core=SimpleNamespace(home=self.home,allowed_base=self.base,resolver=self.vols,tree=SimpleNamespace(nodes=lambda:['jarvis']),
                             agent_worker=w,wall=lambda:DAY,models_engine=self.engine(),agent_fetch=self.fake_fetch,label_of=lambda p:'OTHER')
        def model(*args,**kwargs):
            started.set()
            deadline=time.monotonic()+3
            while not kwargs['cancelled']() and time.monotonic()<deadline:time.sleep(.01)
            seen.append(kwargs['cancelled']());return Reply('',False,'cancelled')
        with mock.patch('jarvis_engine.wrapper.call',side_effect=model):
            self.assertTrue(w.submit(lambda conn:agent_work.run_task(core,conn,task)))
            self.assertTrue(started.wait(3));self.assertTrue(w.close(timeout=3))
        self.assertEqual(seen,[True]);stored=agents.get_task(self.conn,task['id'])
        self.assertEqual((stored['state'],stored['why']),('queued','waiting_shutdown'))
        self.assertEqual(agents.results(self.ah,'helper'),[])
