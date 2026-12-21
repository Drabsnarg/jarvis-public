"""Fixed-worker lifecycle uses durable holds; copies contain configuration, never authority."""
import concurrent.futures
from unittest import mock
from test_worker_management import WorkerCase
from jarvis_engine import worker_config as wc,control,team
from jarvis_services.prospecting import work,manager


class Lifecycle(WorkerCase):
    def change(self,node,action,state='active',version=0,actor='cj_gui'):
        return wc.lifecycle_action(self.conn,self.log,node,action,version,state,self.s,actor)

    def test_archive_and_trash_recover_paused_keep_jobs_links_and_content(self):
        ident=team.add_order(self.conn,'search',{'area':'Queens','category':'plumber'})
        original=wc.export_config(self.conn,team.FINDER,self.s)
        self.change(team.FINDER,'archive')
        self.assertTrue(control.paused(self.conn,team.FINDER,(team.MANAGER,)))
        self.assertIsNone(team.claim(self.conn,team.FINDER))
        control.resume(self.conn,team.FINDER,'cj_gui',team.MEMBERS,log=self.log)
        self.assertTrue(control.node_paused(self.conn,team.FINDER),'ordinary Resume cannot bypass archive')
        with self.store.connect() as conn:self.assertEqual(control.node_lifecycle(conn,team.FINDER),'archived')
        self.change(team.FINDER,'trash','archived');self.change(team.FINDER,'recover','trashed')
        self.assertTrue(control.node_paused(self.conn,team.FINDER))
        self.assertEqual(wc.export_config(self.conn,team.FINDER,self.s),original)
        self.assertEqual(team.orders(self.conn)[0]['id'],ident)
        control.resume(self.conn,team.FINDER,'cj_gui',team.MEMBERS,log=self.log)
        self.assertEqual(team.claim(self.conn,team.FINDER)['id'],ident)
        self.assertFalse(control.node_paused(self.conn,team.MAKER),'sibling untouched')

    def test_manager_archive_holds_descendants_without_altering_custom_links(self):
        self.change(team.MANAGER,'archive')
        self.assertTrue(control.paused(self.conn,team.MAKER,(team.MANAGER,)))
        team.add_order(self.conn,'build',{'prospect':1})
        self.assertIsNone(team.claim(self.conn,team.MAKER))
        self.assertEqual(control.node_lifecycle(self.conn,team.MAKER),'active')
        self.assertEqual(self.conn.execute('SELECT COUNT(*) FROM agent_link').fetchone()[0],0)

    def test_running_safe_stop_retains_queue_without_attempt_and_no_new_planning(self):
        from team_support import daytime_availability
        daytime_availability(self.conn)
        ident=team.add_order(self.conn,'search',{'area':'Queens','category':'plumber'})
        def handler(order,stop):
            self.change(team.FINDER,'archive')
            self.assertTrue(stop());return False,'stopped'
        worker=work.TeamWorker(self.conn,self.log,team.FINDER,handler,ancestors=(team.MANAGER,))
        self.assertEqual(worker.step(),'queued')
        order=team.orders(self.conn)[0]
        self.assertEqual((order['id'],order['state'],order['attempts']),(ident,'queued',0))
        planner=manager.Manager(self.conn,self.log,self.s)
        self.assertEqual(planner.plan_searches(1e9),0)
        self.assertEqual(worker.step(),'paused')

    def test_stale_non_cj_and_failed_log_roll_back(self):
        with self.assertRaises(wc.Refused):self.change(team.FINDER,'archive',actor='service')
        with mock.patch.object(type(self.log),'__call__',side_effect=OSError('fixture log unavailable')):
            with self.assertRaises(OSError):self.change(team.FINDER,'archive')
        self.assertEqual(control.node_lifecycle(self.conn,team.FINDER),'active')
        self.assertFalse(control.node_paused(self.conn,team.FINDER))
        self.change(team.FINDER,'archive')
        with self.assertRaises(wc.Refused):self.change(team.FINDER,'trash')

    def test_duplicate_is_inert_independent_config_and_survives_reopen(self):
        ident=wc.duplicate_config(self.conn,self.log,team.MAKER,0,'Private copy',self.s,'cj_gui')
        copy=wc.preset(self.conn,team.MAKER,ident)
        self.assertFalse(copy['configuration']['active'])
        self.assertEqual(set(copy['configuration']),{'format','node','purpose','values','source_version','active'})
        changed=wc.current(self.conn,team.MAKER,self.s)['values'];changed['instructions']='New settings'
        wc.save(self.conn,self.log,team.MAKER,self.s,changed,0,'cj_gui')
        with self.store.connect() as conn:
            old=wc.preset(conn,team.MAKER,ident)
            self.assertNotEqual(old['configuration']['values']['instructions'],'New settings')
        wc.save(self.conn,self.log,team.MAKER,self.s,old['configuration']['values'],1,'cj_gui')
        self.assertEqual(wc.current(self.conn,team.MAKER,self.s)['version'],2)
        self.assertEqual(self.conn.execute('SELECT COUNT(*) FROM agent_grant').fetchone()[0],0)
        with self.assertRaises(wc.Refused):wc.duplicate_config(self.conn,self.log,team.MAKER,0,'Stale',self.s,'cj_gui')

    def test_competing_claims_remain_serial(self):
        team.add_order(self.conn,'search',{'area':'Queens','category':'plumber'})
        team.add_order(self.conn,'search',{'area':'Brooklyn','category':'plumber'})
        def claim(_):
            with self.store.connect() as conn:return team.claim(conn,team.FINDER)
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(claim,range(2)))
        self.assertEqual(sum(r is not None for r in results),1)


from test_worker_management import Api as WorkerApi

class LifecycleApi(WorkerApi):
    def test_real_http_lifecycle_copy_export_and_early_guards(self):
        body=dict(action='archive',node=team.MAKER,version=0,expected_state='active')
        for kwargs in ({'token':False},{'origin':'https://foreign.invalid'}):
            self.assertEqual(self.request('POST',body,**kwargs)[0],403)
        self.assertEqual(self.request()[1]['lifecycle'],'active')
        self.assertEqual(self.request('POST',body)[0],200)
        self.assertEqual(self.request()[1]['lifecycle'],'archived')
        self.assertEqual(self.request('POST',body)[0],409)
        self.assertEqual(self.request('POST',dict(action='duplicate',node=team.MAKER,version=0,label='Saved settings'))[0],200)
        copies=self.request()[1]['presets'];self.assertEqual(len(copies),1)
        self.assertFalse(copies[0]['configuration']['active'])
        status,data=self.request('POST',dict(action='export',node=team.MAKER,version=0))
        self.assertEqual(status,200);self.assertEqual(data['state']['export'],copies[0]['configuration'])
        self.assertEqual(self.request('POST',dict(action='recover',node=team.MAKER,version=0,expected_state='archived'))[0],200)
        detail=self.request()[1];self.assertEqual(detail['lifecycle'],'active');self.assertTrue(detail['paused'])
