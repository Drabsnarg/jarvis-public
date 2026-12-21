"""Persisted waits, six separate attempts and no automatic replay after tool activity."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_agents import AgentCase
from jarvis_engine import agents,agent_work


class Recovery(AgentCase):
    def job(self):
        self.make()
        ident=agents.task_create(self.conn,self.log,'planner','Draft only','cj_gui','cj_gui')
        return agents.get_task(self.conn,ident)

    def finish(self,t,reason,steps=0):
        agents.task_state(self.conn,t['id'],'running')
        agent_work.settle(self.conn,self.log,t,dict(reason=reason,result=None,steps=steps),'failed',1000)
        return agents.get_task(self.conn,t['id'])

    def test_busy_waits_persist_without_failure_count_and_cancel_wins(self):
        t=self.job()
        for _ in range(9):self.assertEqual(self.finish(t,'local_busy')['state'],'queued')
        self.assertEqual(tuple(self.conn.execute('SELECT attempts,not_before FROM agent_job_retry').fetchone()),(0,1000+agent_work.LOCAL_RETRY_S))  # v1.1.22 item 4: 30 s (was 300)
        agents.task_cancel(self.conn,self.log,t['id'],'cj_gui')
        self.assertEqual(agents.get_task(self.conn,t['id'])['state'],'cancelled')

    def test_six_failures_then_manual_retry_retains_attempt_history(self):
        t=self.job()
        for n in range(6):self.assertEqual(self.finish(t,'all_failed')['state'],'failed' if n==5 else 'queued')
        self.assertEqual(self.conn.execute('SELECT COUNT(*) FROM agent_job_attempt').fetchone()[0],6)
        agents.task_retry(self.conn,self.log,t['id'],'cj_gui')
        self.assertEqual(agents.get_task(self.conn,t['id'])['state'],'queued')
        self.assertEqual(self.conn.execute('SELECT COUNT(*) FROM agent_job_attempt').fetchone()[0],6)

    def test_tool_completion_uncertainty_forbids_automatic_or_manual_replay(self):
        t=self.job();self.assertEqual(self.finish(t,'all_failed',1)['state'],'failed')
        with self.assertRaises(agents.AgentRefused):agents.task_retry(self.conn,self.log,t['id'],'cj_gui')
        with self.assertRaises(agents.AgentRefused):agents.task_retry(self.conn,self.log,t['id'],'core')

    def test_cancel_during_provider_failure_does_not_requeue_or_count_failure(self):
        t=self.job();agents.task_state(self.conn,t['id'],'running')
        agents.task_cancel(self.conn,self.log,t['id'],'cj_gui')
        agent_work.settle(self.conn,self.log,t,dict(reason='cancelled',result=None,steps=0),'failed',1000)
        self.assertEqual(agents.get_task(self.conn,t['id'])['state'],'cancelled')
        self.assertEqual(self.conn.execute('SELECT attempts FROM agent_job_retry').fetchone()[0],0)
