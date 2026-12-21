"""Owned links, bounded child creation/delegation, cancellation and lifecycle with fake AI."""
import concurrent.futures
import json
import sqlite3
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_sphere_grants import Case, Script
from jarvis_engine import agents, agent_management as m, grants, actionlog, agent_work, worker, db
from jarvis_gui import runtime


class Management(Case):
    def setUp(self):
        super().setUp()
        self.authorize('helper')

    def authorize(self,name,**limits):
        if name!='helper': agents.create(self.conn,self.log,self.ah,{'name':name},'cj_gui')
        grants.give(self.conn,self.log,name,'manage_agents',{},'cj_gui')
        if not grants.live(self.conn,name,'use_ai'): grants.give(self.conn,self.log,name,'use_ai',{},'cj_gui')
        m.set_policy(self.conn,self.log,name,dict(m.DEFAULTS,enabled=True,**limits),'cj_gui')

    def child(self,name='writer'):
        return m.create_child(self.conn,self.log,self.ah,'helper',{'name':name,'instructions':'Draft clearly.'},'agent:helper')

    def delegate(self,parent='helper',child='writer'):
        return m.delegate(self.conn,self.log,self.ah,parent,child,'Draft a short summary.','agent:'+parent)

    def test_creation_has_actual_provenance_no_standing_grants_and_no_auto_schedule(self):
        self.child()
        s=agents.get(self.conn,self.ah,'writer')
        self.assertEqual(s['schedule'],{'kind':'on_demand'})
        self.assertEqual(grants.live(self.conn,'writer'),[])
        self.assertEqual(agents.history(self.conn,'writer')[0]['actor'],'agent:helper')
        self.assertEqual(m.links(self.conn)[0]['owner'],'helper')
        self.assertEqual(self.conn.execute("SELECT created_by FROM agent_lifecycle WHERE name='writer'").fetchone()[0],'helper')

    def test_shared_parents_cannot_remove_each_others_links_or_self_authorize_existing_child(self):
        self.child();self.authorize('rival')
        with self.assertRaises(agents.AgentRefused):m.link(self.conn,self.log,'rival','writer','agent:rival')
        m.link(self.conn,self.log,'rival','writer','cj_gui')
        with self.assertRaises(agents.AgentRefused):m.unlink(self.conn,self.log,'rival','writer','agent:helper')
        self.assertEqual({x['parent'] for x in m.links(self.conn)},{'helper','rival'})
        first=self.delegate(); second=self.delegate('rival')
        m.unlink(self.conn,self.log,'helper','writer','agent:helper')
        self.assertEqual(agents.get_task(self.conn,first)['state'],'cancelled')
        self.assertEqual(agents.get_task(self.conn,second)['state'],'queued')
        self.assertEqual([x['parent'] for x in m.links(self.conn)],['rival'])

    def test_cycles_and_limits_and_unlink_creation_churn_are_refused_atomically(self):
        m.set_policy(self.conn,self.log,'helper',dict(m.DEFAULTS,enabled=True,max_children=1),'cj_gui')
        self.child()
        with self.assertRaises(agents.AgentRefused) as error:m.link(self.conn,self.log,'writer','helper','cj_gui')
        self.assertEqual(error.exception.code,'cycle')
        m.unlink(self.conn,self.log,'helper','writer','agent:helper')
        with self.assertRaises(agents.AgentRefused):self.child('another')
        self.assertNotIn('another',agents.names(self.conn))

    def test_concurrent_delegation_has_one_daily_slot_and_persists_on_reopen(self):
        self.child()
        m.set_policy(self.conn,self.log,'helper',dict(m.DEFAULTS,enabled=True,max_jobs_day=1),'cj_gui')
        def queue(_):
            with self.store.connect() as conn:
                try:return m.delegate(conn,actionlog.ActionLog(conn,['jarvis']),self.ah,'helper','writer','Draft','agent:helper')
                except agents.AgentRefused:return None
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:result=list(pool.map(queue,range(5)))
        self.assertEqual(sum(x is not None for x in result),1)
        with self.store.connect() as conn:
            view=m.view(conn,'writer')
            self.assertEqual(len(view['jobs']),1)
            self.assertEqual(view['jobs'][0]['state'],'queued')

    def test_delegated_ai_is_capped_by_parent_and_child_tools_are_unavailable(self):
        self.child()
        agents.edit(self.conn,self.log,self.ah,'writer',{'model':'free','data_class':'public'},'cj_gui')
        grants.give(self.conn,self.log,'writer','write_output',{},'cj_gui')
        task=self.delegate();agents.task_state(self.conn,task,'running')
        ctx=grants.Context(conn=self.conn,log=self.log,actor='core',home=self.home,allowed_base=self.base,
                           resolver=self.vols,delegation_task=task,task_id=task)
        script=Script(['TOOL {"tool":"write_output","args":{"name":"unsafe.md","text":"No"}}','Finished draft.'])
        result=agents.run(self.conn,self.log,self.ah,'writer','Draft',self.engine(),'core',call=script,tools=ctx)
        self.assertEqual(result['reason'],'tool_refused:no_grant')
        self.assertFalse(Path(self.ah.folder('writer','output'),'unsafe.md').exists())
        self.assertEqual(script.prompts[0][1]['mode'],'local')
        self.assertIn('sensitive',[x.data_class for x in script.prompts[0][1]['context']])
        self.assertEqual(m.delegation(self.conn,task)['calls'],1)
        self.assertEqual(grants.uses_today(self.conn,'helper')['use_ai'],1)
        self.assertEqual(grants.live(self.conn,'writer','use_ai'),[])

    def test_live_revocation_and_running_cancel_drop_answer_and_do_not_restore_grants(self):
        self.child();task=self.delegate();agents.task_state(self.conn,task,'running')
        ctx=grants.Context(conn=self.conn,log=self.log,actor='core',home=self.home,allowed_base=self.base,
                           resolver=self.vols,delegation_task=task,task_id=task)
        script=Script(['Do not keep this.'],before={1:lambda: m.unlink(self.conn,self.log,'helper','writer','agent:helper')})
        r=agents.run(self.conn,self.log,self.ah,'writer','Draft',self.engine(),'core',call=script,tools=ctx)
        self.assertFalse(r['ok']);self.assertIsNone(r['result'])
        m.link(self.conn,self.log,'helper','writer','agent:helper')
        self.assertIsNone(m.check_job(self.conn,task),'a new link cannot revive the old job')

    def test_archive_trash_recover_and_duplicate_are_isolated(self):
        self.child();self.authorize('rival');m.link(self.conn,self.log,'rival','writer','cj_gui')
        agents.add_knowledge(self.conn,self.log,self.ah,'writer','note.md','A private note.','cj_gui')
        grants.give(self.conn,self.log,'writer','use_ai',{},'cj_gui')
        agents.edit(self.conn,self.log,self.ah,'writer',{'schedule':{'kind':'daily','at':'12:00','task':'Draft'}},'cj_gui')
        m.duplicate(self.conn,self.log,self.ah,'writer','copywriter','cj_gui')
        copy=agents.get(self.conn,self.ah,'copywriter')
        self.assertEqual(copy['schedule'],{'kind':'on_demand'})
        self.assertTrue(agents.paused(self.conn,'copywriter'))
        self.assertEqual(grants.live(self.conn,'copywriter'),[])
        self.assertEqual(agents.tasks(self.conn,'copywriter'),[])
        self.assertEqual(m.view(self.conn,'copywriter')['parents'],[])
        self.assertEqual(self.ah.read(self.ah.folder('copywriter','knowledge'),'note.md',1000),'A private note.')
        agents.edit(self.conn,self.log,self.ah,'copywriter',{'instructions':'Independent'},'cj_gui')
        self.assertEqual(agents.get(self.conn,self.ah,'writer')['instructions'],'Draft clearly.')
        job=self.delegate();unrelated=agents.task_create(self.conn,self.log,'rival','Own task','cj_gui','cj_gui')
        m.change_lifecycle(self.conn,self.log,'writer','trash','cj_gui')
        self.assertEqual(agents.get_task(self.conn,job)['state'],'cancelled')
        self.assertEqual(agents.get_task(self.conn,unrelated)['state'],'queued')
        self.assertEqual(len(m.view(self.conn,'writer')['parents']),2)
        self.assertEqual(grants.live(self.conn,'writer'),[])
        self.assertEqual(agents.stopped(self.conn,'writer'),'inactive')
        archive=m.export(self.conn,self.ah,'writer')
        self.assertNotIn('grants',archive)
        m.change_lifecycle(self.conn,self.log,'writer','active','cj_gui')
        self.assertTrue(agents.paused(self.conn,'writer'))
        self.assertEqual(grants.live(self.conn,'writer'),[])

    def test_real_runtime_controls_and_shared_graph_use_same_database(self):
        view=runtime.RuntimeView(self.home,self.base,self.vols)
        view.agent_action({'action':'management','name':'helper','op':'create','args':{'spec':{'name':'writer'}}})
        d=view.agent_detail('writer')
        self.assertEqual(d['management']['parents'][0]['parent'],'helper')
        self.assertIn(['agent:helper','agent:writer'],view.graph()['sphere']['extra_edges'])
        view.agent_action({'action':'management','name':'writer','op':'lifecycle','args':{'state':'archived'}})
        self.assertNotIn('agent:writer',[n['id'] for n in view.graph()['nodes']])
        self.assertEqual(view.agent_detail('writer')['management']['lifecycle'],'archived')

    def test_shared_child_jobs_run_serially_on_real_worker_with_isolated_results(self):
        self.child();self.authorize('rival');m.link(self.conn,self.log,'rival','writer','cj_gui')
        a=self.delegate();b=self.delegate('rival')
        w=worker.Worker('shared-child-test',self.store.open)
        self.addCleanup(w.close)
        c=SimpleNamespace(conn=self.conn,home=self.home,allowed_base=self.base,resolver=self.vols,
            tree=SimpleNamespace(nodes=lambda:['jarvis']),models_engine=self.engine(),agent_worker=w,
            agent_fetch=None,label_of=lambda p:'OTHER',wall=lambda:1793361600,log=self.log.write)
        script=Script(['First isolated result.','Second isolated result.'])
        with mock.patch('jarvis_engine.wrapper.call',script):
            agent_work.apply(c)
            self.assertTrue(w.wait(5))
            self.assertEqual(agents.get_task(self.conn,b)['state'],'queued')
            agent_work.apply(c)
            self.assertTrue(w.wait(5))
            agent_work.apply(c)
        ta,tb=agents.get_task(self.conn,a),agents.get_task(self.conn,b)
        self.assertEqual((ta['state'],tb['state']),('done','done'))
        self.assertNotEqual(ta['result'],tb['result'])
        self.assertIn('First isolated result.',m.job_result(self.conn,self.ah,'helper',a,'agent:helper')['text'])
        with self.assertRaises(agents.AgentRefused):m.job_result(self.conn,self.ah,'rival',a,'agent:rival')

    def test_running_task_cancel_is_observable_to_provider_and_keeps_no_answer(self):
        self.child();task=self.delegate();agents.task_state(self.conn,task,'running')
        ctx=grants.Context(conn=self.conn,log=self.log,actor='core',home=self.home,allowed_base=self.base,
                          resolver=self.vols,delegation_task=task,task_id=task)
        seen=[]
        def call(*a,**kw):
            agents.task_cancel(self.conn,self.log,task,'cj_gui')
            seen.append(kw['cancelled']())
            return SimpleNamespace(ok=True,text='Discard',provider='fake',model='fake')
        r=agents.run(self.conn,self.log,self.ah,'writer','Draft',self.engine(),'core',call=call,tools=ctx)
        self.assertEqual(seen,[True])
        self.assertFalse(r['ok']);self.assertIsNone(r['result'])


class Upgrade(unittest.TestCase):
    def test_version_13_tasks_and_grants_are_preserved_and_new_tool_is_checked(self):
        conn=sqlite3.connect(':memory:',isolation_level=None)
        self.addCleanup(conn.close)
        conn.execute('CREATE TABLE schema_version(version INTEGER NOT NULL,applied TEXT NOT NULL)')
        for v,statements in db.MIGRATIONS:
            if v>13:break
            for sql in statements:conn.execute(sql.replace(", 'manage_agents'",''))
            conn.execute('INSERT INTO schema_version VALUES (?,?)',(v,'fixture'))
        conn.execute("INSERT INTO agent_task(ts,agent,text,source) VALUES ('t','writer','Keep','cj_gui')")
        conn.execute("INSERT INTO agent_grant(agent,tool,per_hour,per_day,given_by,given_ts) VALUES ('writer','use_ai',2,3,'cj_gui','t')")
        with self.assertRaises(sqlite3.IntegrityError):
            conn.execute("INSERT INTO agent_grant(agent,tool,per_hour,per_day,given_by,given_ts) VALUES ('writer','manage_agents',2,3,'cj_gui','t')")
        db.migrate(conn)
        self.assertEqual(conn.execute('SELECT id,text,source FROM agent_task').fetchall(),[(1,'Keep','cj_gui')])
        self.assertEqual(conn.execute('SELECT tool,per_hour,per_day FROM agent_grant').fetchall(),[('use_ai',2,3)])
        conn.execute("INSERT INTO agent_grant(agent,tool,per_hour,per_day,given_by,given_ts) VALUES ('writer','manage_agents',2,3,'cj_gui','t')")
        with self.assertRaises(sqlite3.IntegrityError):
            conn.execute("INSERT INTO agent_grant(agent,tool,per_hour,per_day,given_by,given_ts) VALUES ('writer','run_code',2,3,'cj_gui','t')")


if __name__=='__main__': unittest.main()
