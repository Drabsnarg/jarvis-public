"""Candidate integration gates and offline manager recovery, disposable roots only."""
import datetime as dt
import hashlib
import http.client
import io
import json
import os
from pathlib import Path
import sqlite3
import threading
import unittest
import zipfile
import importlib.util
from contextlib import closing
from unittest import mock
from engine_support import temp_home
from jarvis_engine import backup,backup_state,db,dataroot,release_policy
from jarvis_gui import server


class Candidate(unittest.TestCase):
    def test_deferred_routes_cannot_be_enabled_by_http_or_stored_settings(self):
        view=mock.Mock()
        srv=server.GuiServer(0,'C:\\fixture',runtime_view=view,key_present=lambda p:False)
        t=threading.Thread(target=srv.serve_forever,daemon=True);t.start()
        self.addCleanup(srv.server_close);self.addCleanup(srv.shutdown)
        for path in release_policy.DEFERRED_ROUTES:
            c=http.client.HTTPConnection('127.0.0.1',srv.server_port,timeout=3)
            self.addCleanup(c.close)
            c.request('GET',path);r=c.getresponse();self.assertEqual(r.status,200);self.assertTrue(json.loads(r.read())['release_disabled'])
            c.request('POST',path,json.dumps({'enabled':True}),{'Content-Type':'application/json','X-Jarvis-Token':srv.token})
            r=c.getresponse();self.assertEqual(r.status,409);self.assertTrue(json.loads(r.read())['release_disabled'])
        self.assertFalse(release_policy.INTEGRATION_PREVIEWS)
        self.assertEqual(view.mock_calls,[])
        for path in ('/project-dispatch.js',):
            c=http.client.HTTPConnection('127.0.0.1',srv.server_port,timeout=3)
            self.addCleanup(c.close);c.request('GET',path);r=c.getresponse()
            self.assertEqual(r.status,200);script=r.read().decode()
            self.assertNotIn('function open(project)',script)
            if path=='/project-dispatch.js':self.assertIn('JarvisProjectDispatch = null',script)
        c=http.client.HTTPConnection('127.0.0.1',srv.server_port,timeout=3)
        self.addCleanup(c.close);c.request('GET','/voice.js');r=c.getresponse()
        self.assertEqual(r.status,200);self.assertIn('getUserMedia',r.read().decode())


class Recovery(unittest.TestCase):
    def setUp(self):
        fixture=temp_home();self.base,self.home,self.vols=fixture.__enter__();self.addCleanup(fixture.__exit__,None,None,None)
        self.conn=db.Store(self.home,self.base,self.vols).open();self.addCleanup(self.conn.close)
        self.work=dataroot.ensure_dir(self.home,'restore-test',self.base,self.vols)
    def content(self,text='original instructions'):
        agents=dataroot.ensure_dir(self.home,'agents',self.base,self.vols)
        name=dataroot.ensure_dir(agents,'fixture',self.base,self.vols)
        versions=dataroot.ensure_dir(name,'versions',self.base,self.vols)
        Path(versions,'1.json').write_text(text)
        return Path(versions,'1.json')
    def bundle(self):
        snap,version=backup.snapshot(self.conn,self.work,self.base,self.vols)
        src=Path(__file__).resolve().parents[1]/'20_SRC'
        return backup.make_bundle(self.work,snap,version,str(src),'candidate',dt.datetime.now(dt.timezone.utc),self.home,self.base,self.vols)
    def test_complete_manager_files_hashes_and_empty_roots_round_trip(self):
        path=self.content();bundle=self.bundle()
        dest=dataroot.ensure_dir(self.home,'unpack-test',self.base,self.vols)
        self.assertEqual(backup_state.unpack(bundle,dest,self.base,self.vols),'jarvis-backup/2')
        self.assertEqual(Path(dest,'manager','agents','fixture','versions','1.json').read_text(),'original instructions')
        self.assertTrue(Path(dest,'manager','accounts').is_dir())
        path.write_text('later instructions')
        backup_state.restore_files(self.home,dest,self.base,self.vols,lambda:'restored')
        self.assertEqual(path.read_text(),'original instructions')
        self.assertFalse(Path(self.home,backup_state.MARKER).exists())
        kept=list(Path(self.home).glob('restore-kept-*/agents/fixture/versions/1.json'))
        self.assertEqual(len(kept),1);self.assertEqual(kept[0].read_text(),'later instructions')
    def test_database_failure_reverses_files_and_leaves_startup_guard(self):
        path=self.content();bundle=self.bundle();dest=dataroot.ensure_dir(self.home,'unpack-test',self.base,self.vols)
        backup_state.unpack(bundle,dest,self.base,self.vols);path.write_text('later instructions')
        def failed():raise OSError('Disposable simulated database failure')
        with self.assertRaises(OSError):backup_state.restore_files(self.home,dest,self.base,self.vols,failed)
        self.assertEqual(path.read_text(),'later instructions')
        with self.assertRaises(db.DbRefused):db.Store(self.home,self.base,self.vols).open()
        self.assertTrue(Path(self.home,backup_state.MARKER).exists())
    def test_hardlinked_manager_file_refused_before_archive(self):
        path=self.content();os.link(path,path.with_name('linked.json'))
        with self.assertRaises(dataroot.DataRootRefused):self.bundle()
    def test_untrusted_manifest_path_hash_and_duplicate_refused_before_write(self):
        for name,bad_hash,duplicate in [('manager/agents/../outside.txt',False,False),('manager/agents/x.txt',True,False),('manager/agents/x.txt',False,True)]:
            with self.subTest(name=name,bad_hash=bad_hash,duplicate=duplicate):
                raw=b'disposable';data=io.BytesIO()
                with zipfile.ZipFile(data,'w') as z:
                    z.writestr(name,raw)
                    if duplicate:z.writestr(name.upper(),raw)
                    z.writestr('BACKUP.json',json.dumps(dict(format='jarvis-backup/2',state_roots=list(backup_state.ROOTS),files={name:'bad' if bad_hash else hashlib.sha256(raw).hexdigest()})))
                data.seek(0)
                with self.assertRaises(ValueError):backup_state.unpack(data,self.work,self.base,self.vols)
                self.assertEqual(os.listdir(self.work),[])
    def test_restore_pauses_expires_approvals_and_does_not_adopt_processes(self):
        self.conn.execute("INSERT INTO managed_approval VALUES ('fixture','project_dispatch','{}','sha',0,9999999999,'approved',NULL,NULL)")
        self.conn.execute("INSERT INTO project_dispatch_job(id,approval_id,payload,state,created,owner,pid) VALUES ('job','fixture','{}','running',0,'old owner',123)")
        self.conn.execute("INSERT INTO agent_task(id,ts,agent,text,source,state) VALUES (51,'t','fixture','reviewed before backup','cj_gui','queued')")
        self.conn.execute("INSERT INTO team_work(id,ts,team,worker,kind) VALUES (52,'t','prospecting','site-finder','search')")
        snap,version=backup.snapshot(self.conn,self.work,self.base,self.vols)
        backup_state.safe_database(snap)
        with closing(sqlite3.connect(snap)) as restored:
            self.assertEqual(restored.execute("SELECT value FROM engine_state WHERE key='pause'").fetchone(),('paused',))
            self.assertEqual(restored.execute('SELECT state FROM managed_approval').fetchone(),('expired',))
            self.assertEqual(restored.execute('SELECT state,pid,owner FROM project_dispatch_job').fetchone(),('unknown',None,None))
            self.assertEqual(restored.execute('SELECT state FROM agent_task WHERE id=51').fetchone(),('cancelled',))
            self.assertEqual(restored.execute('SELECT state FROM team_work WHERE id=52').fetchone(),('failed',))

    def test_future_schema_and_legacy_missing_agent_files_refused_before_mutation(self):
        from jarvis_engine import agents,actionlog
        agents.create(self.conn,actionlog.ActionLog(self.conn,['jarvis']),agents.Home(self.home,self.base,self.vols),{'name':'fixture','instructions':'Preserve me'},'cj_gui')
        snap,_=backup.snapshot(self.conn,self.work,self.base,self.vols)
        with self.assertRaises(ValueError):backup_state.safe_database(snap)
        with closing(sqlite3.connect(snap)) as state:
            self.assertIsNone(state.execute("SELECT value FROM engine_state WHERE key='pause'").fetchone())
        backup_state.safe_database(snap,self.home,self.base,self.vols)
        with closing(sqlite3.connect(snap)) as state,state:
            state.execute("INSERT INTO schema_version VALUES (999,'fixture')")
            state.execute("UPDATE engine_state SET value='running' WHERE key='pause'")
        with self.assertRaises(ValueError):backup_state.safe_database(snap,self.home,self.base,self.vols)
        with closing(sqlite3.connect(snap)) as state:
            self.assertEqual(state.execute("SELECT value FROM engine_state WHERE key='pause'").fetchone(),('running',))

    def test_full_files_and_real_database_restore_is_consistent(self):
        from deploy_support import jarvis_release
        path=self.content();self.conn.execute("INSERT INTO engine_state VALUES ('fixture','before','t')")
        bundle=self.bundle();dest=dataroot.ensure_dir(self.home,'unpack-test',self.base,self.vols)
        backup_state.unpack(bundle,dest,self.base,self.vols);backup_state.safe_database(os.path.join(dest,'jarvis.db'))
        self.conn.execute("UPDATE engine_state SET value='after' WHERE key='fixture'");self.conn.close();path.write_text('after')
        backups=dataroot.ensure_dir(self.home,'backups',self.base,self.vols)
        result=backup_state.restore_files(self.home,dest,self.base,self.vols,lambda:jarvis_release.restore_db(self.home,os.path.join(dest,'jarvis.db'),'v1.0.0',backups,self.base,self.vols,wait_s=0))
        self.assertEqual(result[1],db.SCHEMA_VERSION);self.assertEqual(path.read_text(),'original instructions')
        with db.Store(self.home,self.base,self.vols).connect() as restored:
            self.assertEqual(restored.execute("SELECT value FROM engine_state WHERE key='fixture'").fetchone(),('before',))
            self.assertEqual(restored.execute("SELECT value FROM engine_state WHERE key='pause'").fetchone(),('paused',))

    def test_schema13_upgrade_and_matching_database_rollback_preserve_rows(self):
        from deploy_support import jarvis_release
        legacy=dataroot.ensure_dir(self.home,'legacy',self.base,self.vols)
        data=dataroot.ensure_dir(legacy,'data',self.base,self.vols)
        pin=dataroot.pin_file(data,'jarvis.db',self.base,self.vols)
        try:
            with closing(sqlite3.connect(pin.path)) as old, old:
                old.execute('CREATE TABLE schema_version(version INTEGER NOT NULL,applied TEXT NOT NULL)')
                for version,sqls in db.MIGRATIONS:
                    if version>13:break
                    for sql in sqls:old.execute(sql)
                    old.execute("INSERT INTO schema_version VALUES (?,'fixture')",(version,))
                old.execute("INSERT INTO engine_state VALUES ('fixture','preserved','t')")
                old.execute("INSERT INTO agent_task(id,ts,agent,text,source) VALUES (41,'t','fixture','Preserve queued draft','cj_gui')")
                old.execute("INSERT INTO agent_grant(id,agent,tool,scope,per_hour,per_day,given_by,given_ts) VALUES (42,'fixture','use_ai','{}',1,2,'cj_gui','t')")
        finally:pin.close()
        oldcopy=os.path.join(self.work,'before.db')
        with closing(sqlite3.connect(os.path.join(data,'jarvis.db'))) as old:
            with closing(sqlite3.connect(oldcopy)) as before:old.backup(before)
        with db.Store(legacy,self.base,self.vols).connect() as upgraded:
            self.assertEqual(upgraded.execute('SELECT MAX(version) FROM schema_version').fetchone()[0],db.SCHEMA_VERSION)
            self.assertEqual(upgraded.execute("SELECT value FROM engine_state WHERE key='fixture'").fetchone(),('preserved',))
            self.assertEqual(upgraded.execute('SELECT id,text,state FROM agent_task').fetchone(),(41,'Preserve queued draft','queued'))
            self.assertEqual(upgraded.execute('SELECT id,tool,per_day FROM agent_grant').fetchone(),(42,'use_ai',2))
            with mock.patch.object(db,'SCHEMA_VERSION',13):
                with self.assertRaises(db.DbRefused):db.migrate(upgraded)
        backups=dataroot.ensure_dir(self.home,'backups',self.base,self.vols)
        jarvis_release.restore_db(legacy,oldcopy,'v1.0.0',backups,self.base,self.vols,wait_s=0)
        with closing(sqlite3.connect(os.path.join(data,'jarvis.db'))) as rolled_back:
            self.assertEqual(rolled_back.execute('SELECT MAX(version) FROM schema_version').fetchone(),(13,))
            self.assertEqual(rolled_back.execute("SELECT value FROM engine_state WHERE key='fixture'").fetchone(),('preserved',))
            self.assertEqual(rolled_back.execute('SELECT id,text,state FROM agent_task').fetchone(),(41,'Preserve queued draft','queued'))
            self.assertEqual(rolled_back.execute('SELECT id,tool,per_day FROM agent_grant').fetchone(),(42,'use_ai',2))

    def test_deployment_rollback_restores_matched_files_and_retains_newer_agent_content(self):
        from jarvis_engine import agents,actionlog
        from deploy_support import jarvis_release
        spec=importlib.util.spec_from_file_location('manager_recovery_fixture',Path(__file__).resolve().parents[1]/'30_SCRIPTS'/'manager-recovery.py')
        helper=importlib.util.module_from_spec(spec);spec.loader.exec_module(helper)
        ah=agents.Home(self.home,self.base,self.vols);log=actionlog.ActionLog(self.conn,['jarvis'])
        agents.create(self.conn,log,ah,{'name':'original','instructions':'Version one'},'cj_gui')
        # The production deploy root is the parent of home; fixture root is self.base.
        backups=dataroot.ensure_dir(self.base,'backups',self.base,self.vols)
        before=os.path.join(backups,'before.db')
        with closing(sqlite3.connect(before)) as saved:self.conn.backup(saved)
        helper.deployment_snapshot(before,self.base,self.vols)
        agents.edit(self.conn,log,ah,'original',{'instructions':'Newer version two'},'cj_gui')
        agents.create(self.conn,log,ah,{'name':'new-agent'},'cj_gui')
        self.conn.close()
        helper.deployment_restore(before,self.base,'v1.1.0',self.vols,wait=0)
        self.assertFalse(Path(self.home,'agents','original','versions','2.json').exists())
        self.assertFalse(Path(self.home,'agents','new-agent').exists())
        self.assertTrue(list(Path(self.home).glob('restore-kept-*/agents/original/versions/2.json')))
        with db.Store(self.home,self.base,self.vols).connect() as restored:
            rlog=actionlog.ActionLog(restored,['jarvis'])
            self.assertEqual(agents.get(restored,ah,'original')['instructions'],'Version one')
            agents.edit(restored,rlog,ah,'original',{'instructions':'Reviewed after rollback'},'cj_gui')
            agents.create(restored,rlog,ah,{'name':'new-agent'},'cj_gui')
            self.assertEqual(agents.get(restored,ah,'original')['version'],2)

