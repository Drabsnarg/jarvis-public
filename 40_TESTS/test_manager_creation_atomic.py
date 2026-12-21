"""Creation/open regressions: safe pre-write retries, immutable files and atomic activation."""
import concurrent.futures
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import temp_home
from jarvis_engine import actionlog, agents, dataroot, db


class Creation(unittest.TestCase):
    def setUp(self):
        fixture = temp_home()
        self.base, self.home, self.vols = fixture.__enter__()
        self.addCleanup(fixture.__exit__, None, None, None)
        self.store = db.Store(self.home, self.base, self.vols)
        self.conn = self.store.open()
        self.addCleanup(self.conn.close)
        self.ah = agents.Home(self.home, self.base, self.vols)
        self.log = actionlog.ActionLog(self.conn, ['jarvis'])

    def test_logging_failure_rolls_back_activation_history_and_preserves_retry(self):
        original = self.log.write
        def fail(*a, **kw):
            original(*a, **kw)
            raise OSError('injected log failure')
        with mock.patch.object(self.log, 'write', side_effect=fail), self.assertRaises(OSError):
            agents.create(self.conn, self.log, self.ah, {'name':'helper'}, 'cj_gui')
        self.assertEqual(agents.names(self.conn), [])
        self.assertEqual(agents.history(self.conn, 'helper'), [])
        self.assertEqual(self.conn.execute('SELECT COUNT(*) FROM action_log').fetchone()[0], 0)
        orphan = Path(self.ah.folder('helper','versions'), '1.json').read_bytes()
        self.assertEqual(agents.create(self.conn, self.log, self.ah, {'name':'helper'}, 'cj_gui'), 2)
        self.assertEqual(Path(self.ah.folder('helper','versions'), '1.json').read_bytes(), orphan)
        self.assertEqual(agents.get(self.conn, self.ah, 'helper')['version'], 2)

    def test_simultaneous_creates_have_one_activation_and_semantic_duplicate(self):
        def create(_):
            with self.store.connect() as conn:
                try:
                    agents.create(conn, actionlog.ActionLog(conn, ['jarvis']), self.ah, {'name':'helper'}, 'cj_gui')
                    return 'created'
                except agents.AgentRefused as ex:
                    return ex.code
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            result = list(pool.map(create, range(6)))
        self.assertEqual(result.count('created'), 1)
        self.assertEqual(result.count('exists'), 5)
        self.assertEqual(len(agents.history(self.conn, 'helper')), 1)

    def test_stale_edit_is_refused_inside_write_lock(self):
        agents.create(self.conn, self.log, self.ah, {'name':'helper'}, 'cj_gui')
        agents.edit(self.conn, self.log, self.ah, 'helper', {'purpose':'New'}, 'cj_gui', expected_version=1)
        with self.assertRaises(agents.AgentRefused) as ex:
            agents.edit(self.conn, self.log, self.ah, 'helper', {'purpose':'Stale'}, 'cj_gui', expected_version=1)
        self.assertEqual(ex.exception.code, 'stale_version')
        self.assertEqual(agents.get(self.conn, self.ah, 'helper')['purpose'], 'New')


class ConnectionRetries(unittest.TestCase):
    def test_retry_is_pre_action_and_rechecks_all_guards(self):
        with temp_home() as (base, home, vols):
            store = db.Store(home, base, vols)
            original = store._open_once
            attempts=[]
            def opening():
                attempts.append(1)
                if len(attempts)==1:
                    raise dataroot.DataRootRefused('redirected','jarvis.db-shm resolves elsewhere')
                return original()
            with mock.patch.object(store, '_open_once', side_effect=opening):
                with store.connect() as conn:
                    conn.execute("INSERT INTO engine_state VALUES ('once','1','t')")
            self.assertEqual(len(attempts), 2)
            with store.connect() as conn:
                self.assertEqual(conn.execute("SELECT COUNT(*) FROM engine_state WHERE key='once'").fetchone()[0], 1)

    def test_persistent_sidecar_redirect_and_other_guard_failures_remain_refused(self):
        with temp_home() as (base, home, vols):
            store=db.Store(home,base,vols)
            for category, detail, count in [('redirected','jarvis.db-shm resolves elsewhere',3),
                                             ('redirected','jarvis.db resolves elsewhere',1),
                                             ('aitools_volume','not allowed',1)]:
                with self.subTest(category=category,detail=detail):
                    with mock.patch.object(store,'_open_once',side_effect=dataroot.DataRootRefused(category,detail)) as opened:
                        with self.assertRaises(dataroot.DataRootRefused): store.open()
                    self.assertEqual(opened.call_count,count)


if __name__=='__main__': unittest.main()
