"""SP-01..06 correction regressions. All effects are fake or disposable."""
import datetime as dt
import json
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_sphere_grants import Case, Script
from test_sphere_chat import ChatCase
from test_deploy_ps import shells
from engine_support import remove_fixture
from jarvis_engine import actionlog, agent_work, agents, alerts, backup, chat, config, grants, launcher, page_requests, worker
from jarvis_gui import runtime

REPO = Path(__file__).resolve().parents[1]
# A109D (CJ approved): a fixed daytime clock for the dispatch tests; the real clock put them inside the
# default quiet hours (22:00-07:00) at night, where non-critical notices are held and the tests failed.
NOON = lambda: dt.datetime(2026, 10, 29, 12).timestamp()  # noqa: E731


class AgentCorrections(Case):
    def task_core(self, opener=None):
        w = worker.Worker('sp-correction', opener or self.store.open)
        self.addCleanup(w.close)
        return SimpleNamespace(conn=self.conn, home=self.home, allowed_base=self.base, resolver=self.vols,
            models_engine=self.engine(), tree=SimpleNamespace(nodes=lambda: ['jarvis']),
            agent_fetch=self.fake_fetch, label_of=lambda p: 'OTHER', agent_worker=w,
            wall=NOON, log=lambda *a, **kw: None)

    def queue(self, name='helper', source='cj_gui'):
        return agents.task_create(self.conn, self.log, name, 'Do it', source, 'cj_gui')

    def test_unexpected_output_failure_finishes_and_schedule_can_continue(self):
        c = self.task_core()
        c.log = self.log.write  # like Core.log: belongs to the tick thread, not the worker
        tid = self.queue()
        original = agents.Home.write_new
        def denied(ah, folder, name, data):
            if Path(folder).name == 'output':
                raise PermissionError('fixture only')
            return original(ah, folder, name, data)
        with mock.patch.object(agents.Home, 'write_new', denied), mock.patch('jarvis_engine.wrapper.call', Script(['Done'])):
            agent_work.apply(c)
            self.assertTrue(c.agent_worker.wait(5))
        self.assertIsNone(c.agent_worker.take_error(), 'logging must use the worker connection')
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM action_log WHERE code='agent_task_failed'").fetchone()[0], 1)
        agent_work.apply(c)
        t = agents.get_task(self.conn, tid)
        self.assertEqual((t['state'], t['why']), ('failed', 'error_PermissionError'))
        self.assertTrue(t['finished_ts'])
        agents.edit(self.conn, self.log, self.ah, 'helper', {'schedule': {'kind': 'interval', 'minutes': 60, 'task': 'Next'}}, 'cj_gui')
        agent_work.schedule(c, agent_work._now(c))
        self.assertEqual(len(agents.tasks(self.conn, 'helper')), 2)

    def test_worker_connection_and_submission_failure_recover(self):
        def bad_open():
            raise PermissionError('fixture connection')
        c = self.task_core(bad_open)
        tid = self.queue()
        agent_work.apply(c)
        self.assertTrue(c.agent_worker.wait(5))
        agent_work.apply(c)
        self.assertEqual(agents.get_task(self.conn, tid)['state'], 'failed')
        for failure in (False, RuntimeError('fixture submit')):
            tid = self.queue()
            with mock.patch.object(c.agent_worker, 'submit', side_effect=failure if isinstance(failure, Exception) else None,
                                   return_value=False):
                agent_work.apply(c)
            self.assertEqual(agents.get_task(self.conn, tid)['state'], 'failed')

    def test_malformed_model_url_is_logged_on_real_worker(self):
        grants.give(self.conn, self.log, 'helper', 'fetch_public_url', {'domains': ['example.com']}, 'cj_gui')
        c = self.task_core()
        tid = self.queue()
        # v1.1.20 s3 F1 (policy flip): the task runner makes a planned run, so the model plans first; the
        # refused tool now fails its step check and ends the run (was: the model continued and the task was done)
        script = Script(['PLAN {"steps":[{"tool":"fetch_public_url","args":null,"expect":"the page","check":{"kind":"tool_ok"}}]}',
                         'TOOL {"tool":"fetch_public_url","args":{"url":"https://example.com:bad/"}}', 'Done'])
        with mock.patch('jarvis_engine.wrapper.call', script):
            agent_work.apply(c)
            self.assertTrue(c.agent_worker.wait(5))
        self.assertEqual((agents.get_task(self.conn, tid)['state'], agents.get_task(self.conn, tid)['why']),
                         ('failed', 'step_check_failed'))
        self.assertEqual(self.conn.execute("SELECT ok, why FROM agent_tool_use WHERE tool='fetch_public_url'").fetchall()[0][:], (0, 'bad_url'))
        self.assertTrue(any(r['code'] == 'tool_refused' for r in actionlog.rows(self.conn)))
        self.assertEqual(self.fetched, [])

    def test_denied_tool_write_is_logged(self):
        grants.give(self.conn, self.log, 'helper', 'write_output', {}, 'cj_gui')
        with mock.patch.object(agents.Home, 'folder', side_effect=PermissionError('fixture')):
            r = self.use('write_output', {'name': 'note.md', 'text': 'hello'})
        self.assertEqual((r['ok'], r['why']), (False, 'io_error'))
        self.assertEqual(self.conn.execute('SELECT COUNT(*) FROM agent_tool_use').fetchone()[0], 1)

    def test_quiet_agent_does_not_block_scheduled_work_and_run_now_wins(self):
        agents.edit(self.conn, self.log, self.ah, 'helper', {'quiet': {'from': '22:00', 'to': '07:00'}}, 'cj_gui')
        held = self.queue()
        agents.create(self.conn, self.log, self.ah, {'name': 'readyone', 'schedule': {'kind': 'interval', 'minutes': 60, 'task': 'Ready'}}, 'cj_gui')
        grants.give(self.conn, self.log, 'readyone', 'use_ai', {}, 'cj_gui')
        c = self.task_core()
        c.wall=lambda: dt.datetime(2026,10,29,23).timestamp()
        agents.edit(self.conn,self.log,self.ah,'readyone',{'quiet':{'from':'00:00','to':'00:01'}},'cj_gui')
        with mock.patch('jarvis_engine.wrapper.call', Script(['Done', 'Done'])):
            agent_work.apply(c)
            self.assertTrue(c.agent_worker.wait(5))
            self.assertEqual(agents.tasks(self.conn, 'readyone')[0]['state'], 'done')
            self.assertEqual(agents.get_task(self.conn, held)['state'], 'queued')
            agents.task_run_now(self.conn, self.log, held, 'cj_gui')
            agent_work.apply(c)
            self.assertTrue(c.agent_worker.wait(5))
        self.assertEqual(agents.get_task(self.conn, held)['state'], 'done')

    def test_notification_routes_selected_channels_without_escalation(self):
        for channels in (['email'], ['push'], ['email', 'push']):
            with self.subTest(channels=channels):
                grants.give(self.conn, self.log, 'helper', 'notify_cj', {'channels': channels}, 'cj_gui', per_hour=10, per_day=10)
                self.ctx.raise_alert = lambda n,c,l,t: alerts.raise_alert(self.conn, self.log, n,c,l,tried=t,dedupe_min=0)
                result = self.use('notify_cj', {'text': 'PRIVATE NOTE TEXT'})
                self.assertTrue(result['ok'])
                sent = []
                def sink(name):
                    return SimpleNamespace(send=lambda *a, **kw: sent.append((name, a, kw)) or 'sent')
                d = alerts.Dispatcher(self.conn, self.log, SimpleNamespace(email=sink('email'), push=sink('push')), config.load().alerts,
                                     wall=NOON)
                d.run()
                d.run()
                self.assertEqual(sorted(n for n,_,_ in sent), sorted(channels))
                self.assertNotIn('PRIVATE NOTE TEXT', repr(sent))
                self.assertEqual(alerts.listing(self.conn, ('closed',))[0]['escalations'], 0)

    def test_scoped_notices_do_not_merge_while_held_and_keep_delivery_policy(self):
        ids = []
        self.ctx.raise_alert = lambda n,c,l,t: alerts.raise_alert(self.conn, self.log, n,c,l,tried=t,dedupe_min=0)
        for channels in (['push'], ['email']):
            grants.give(self.conn, self.log, 'helper', 'notify_cj', {'channels': channels}, 'cj_gui')
            ids.append(self.use('notify_cj', {'text': 'Private note'})['result']['alert'])
        self.assertNotEqual(*ids)
        sent = []
        sinks = SimpleNamespace(**{name: SimpleNamespace(send=lambda *a, n=name, **kw: sent.append(n) or 'sent')
                                    for name in ('email', 'push')})
        alerts.set_setting(self.conn, self.log, 'live_production', True, 'cj_gui')
        d = alerts.Dispatcher(self.conn, self.log, sinks, config.load().alerts, wall=NOON)
        self.assertEqual(d.run()['held'], 2)
        self.assertEqual(sent, [])
        alerts.set_setting(self.conn, self.log, 'live_production', False, 'cj_gui')
        self.assertEqual(d.run()['sent'], 2)
        self.assertEqual(sorted(sent), ['email', 'push'])
        self.assertEqual(d.run()['sent'], 0)

    def test_push_failure_keeps_notice_open_without_repeating_successful_email(self):
        grants.give(self.conn, self.log, 'helper', 'notify_cj', {'channels': ['email', 'push']}, 'cj_gui')
        self.ctx.raise_alert = lambda n,c,l,t: alerts.raise_alert(self.conn, self.log, n,c,l,tried=t,dedupe_min=0)
        aid = self.use('notify_cj', {'text': 'A note'})['result']['alert']
        sent = []
        outcomes = iter(['failed', 'sent'])
        sinks = SimpleNamespace(email=SimpleNamespace(send=lambda *a: sent.append('email') or 'sent'),
            push=SimpleNamespace(send=lambda *a, **kw: sent.append('push') or next(outcomes)))
        now = [dt.datetime(2026, 10, 29, 12).timestamp()]
        d = alerts.Dispatcher(self.conn, self.log, sinks, config.load().alerts, wall=lambda: now[0])
        self.assertEqual(d.run()['failed'], 1)
        self.assertEqual(alerts.get(self.conn, aid)['state'], 'open')
        self.assertEqual(d.run()['sent'], 0)
        now[0] += config.load().alerts.retry_min * 60 + 1
        self.assertEqual(d.run()['sent'], 1)
        self.assertEqual(sent, ['email', 'push', 'push'])
        self.assertEqual(alerts.get(self.conn, aid)['state'], 'closed')

    def test_dashboard_alert_dispatches_both_once(self):
        sent = []
        sink = SimpleNamespace(send=lambda *a, **kw: sent.append(a) or 'sent')
        page_requests.ask(self.conn, self.log, 'test_alert', 'cj_gui')
        c = SimpleNamespace(conn=self.conn, alog=self.log, log=lambda *a, **kw: None)
        page_requests.apply(c)
        d = alerts.Dispatcher(self.conn, self.log, SimpleNamespace(email=sink, push=sink), config.load().alerts, wall=NOON)
        self.assertEqual(d.run()['sent'], 2)
        self.assertEqual(d.run()['sent'], 0)


class ChatCorrection(ChatCase):
    def test_recent_history_includes_current_and_excludes_future_and_pending(self):
        conn = self.c.conn
        conn.executemany("INSERT INTO chat_message(ts,role,text,state) VALUES ('2026-10-29','user',?,'done')",
                         [('OLD %d' % n,) for n in range(1005)])
        chat.send(conn, self.log, 'EARLIER PENDING', 'cj_gui', origin=None)
        mid = chat.send(conn, self.log, 'CURRENT ZEBRA', 'cj_gui', origin=None)
        future = chat.send(conn, self.log, 'FUTURE COMPLETED', 'cj_gui', origin=None)
        conn.execute("UPDATE chat_message SET state='done' WHERE id=?", (future,))
        script = Script(['Answer'])
        with mock.patch('jarvis_engine.wrapper.call', script):
            chat.answer(self.c, conn, {'id': mid})
        prompt = script.prompts[0][0]
        self.assertTrue(prompt.endswith('CJ: CURRENT ZEBRA'), prompt)
        self.assertNotIn('PENDING', prompt)
        self.assertNotIn('FUTURE', prompt)
        self.assertNotIn('OLD 995', prompt)
        self.assertIn('OLD 1004', prompt)


def fail_start(times=1):
    """SP-02-R1: the next `times` thread starts raise, as if no thread could be had; later starts are real."""
    real, failed = threading.Thread.start, []
    def start(thread):
        if len(failed) < times:
            failed.append(thread.name)
            raise RuntimeError('injected thread start failure')
        return real(thread)
    return mock.patch.object(threading.Thread, 'start', start)


class WorkerStartFailure(Case):
    """SP-02-R1, through the real Worker: a failed thread start accepts nothing and keeps nothing."""
    task_core, queue = AgentCorrections.task_core, AgentCorrections.queue

    def assert_no_task_without_thread(self, w):
        running = self.conn.execute("SELECT COUNT(*) FROM agent_task WHERE state = 'running'").fetchone()[0]
        if running or w.busy():
            self.assertTrue(w.alive(), 'a running task needs a live worker thread')

    def test_refused_submit_keeps_no_thread_and_close_is_safe(self):
        w = worker.Worker('sp-r1', self.store.open)
        with fail_start():
            self.assertFalse(w.submit(lambda conn: 'never'))
        self.assertEqual(w.refused, 'thread_start_RuntimeError')
        self.assertIsNone(w._thread)
        self.assertFalse(w.busy())
        self.assertFalse(w.alive())
        self.assertTrue(w.wait(0))
        self.assertTrue(w.close(timeout=5), 'close after a failed start has nothing to join')
        self.assertFalse(w.submit(lambda conn: 'never'))
        self.assertEqual(w.refused, 'closed')

    def test_one_start_failure_then_next_task_completes(self):
        c = self.task_core()
        first = self.queue()
        with fail_start():
            agent_work.apply(c)
        t = agents.get_task(self.conn, first)
        self.assertEqual((t['state'], t['why']), ('failed', 'submit_thread_start_RuntimeError'))
        self.assertIsNone(c.agent_active_task)
        self.assert_no_task_without_thread(c.agent_worker)
        second = self.queue()
        with mock.patch('jarvis_engine.wrapper.call', Script(['Done'])):
            agent_work.apply(c)
            self.assertTrue(c.agent_worker.alive())
            self.assertTrue(c.agent_worker.wait(5))
        self.assertEqual(agents.get_task(self.conn, second)['state'], 'done')
        self.assertFalse(c.agent_worker.busy())
        self.assertTrue(c.agent_worker.close(timeout=5))
        self.assertFalse(c.agent_worker.alive())

    def test_several_tasks_after_a_start_failure_all_complete(self):
        c = self.task_core()
        first = self.queue()
        with fail_start():
            agent_work.apply(c)
        self.assertEqual(agents.get_task(self.conn, first)['state'], 'failed')
        later = [self.queue() for _ in range(3)]
        with mock.patch('jarvis_engine.wrapper.call', Script(['Done'] * 3)):
            for _ in later:
                agent_work.apply(c)
                self.assert_no_task_without_thread(c.agent_worker)
                self.assertTrue(c.agent_worker.wait(5))
            agent_work.apply(c)
        self.assertEqual([agents.get_task(self.conn, t)['state'] for t in later], ['done'] * 3)
        self.assertFalse(c.agent_worker.busy())
        self.assertEqual(c.agent_worker.runs, 3)
        self.assertTrue(c.agent_worker.close(timeout=5))

    def test_repeated_start_failures_never_leave_a_running_task(self):
        c = self.task_core()
        tids = [self.queue() for _ in range(3)]
        with fail_start(times=3):
            for _ in tids:
                agent_work.apply(c)
                self.assert_no_task_without_thread(c.agent_worker)
        self.assertEqual([agents.get_task(self.conn, t)['state'] for t in tids], ['failed'] * 3)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM agent_task WHERE state = 'running'").fetchone()[0], 0)
        self.assertTrue(c.agent_worker.close(timeout=5))

    def test_a_thread_that_dies_mid_pass_is_not_busy_and_is_replaced(self):
        c = self.task_core()
        lost = self.queue()
        with mock.patch.object(agent_work, 'run_task', side_effect=SystemExit('fixture: thread ends')):
            agent_work.apply(c)
            c.agent_worker._thread.join(5)
        self.assertFalse(c.agent_worker.alive())
        self.assertFalse(c.agent_worker.busy(), 'a pass without a live thread is not in flight')
        nxt = self.queue()
        with mock.patch('jarvis_engine.wrapper.call', Script(['Done'])):
            agent_work.apply(c)
            self.assertTrue(c.agent_worker.wait(5))
        t = agents.get_task(self.conn, lost)
        self.assertEqual((t['state'], t['why']), ('failed', 'worker_incomplete'))
        self.assertEqual(agents.get_task(self.conn, nxt)['state'], 'done')
        self.assertTrue(c.agent_worker.close(timeout=5))

    def test_other_worker_users_report_refusal_and_recover(self):
        # heartbeat and digest share offload()
        w = worker.Worker('sp-r1-offload', self.store.open)
        self.addCleanup(w.close)
        c = SimpleNamespace(dispatch_wait_s=5.0)
        with fail_start():
            out = worker.offload(c, w, lambda conn: {'code': 'ok', 'detail': 'pass'}, None, overrun_s=60)
        self.assertEqual(out, {'code': 'error', 'detail': 'submit_thread_start_RuntimeError'})
        self.assertEqual(worker.offload(c, w, lambda conn: {'code': 'ok', 'detail': 'pass'}, None, overrun_s=60),
                         {'code': 'ok', 'detail': 'pass'})

        dw = worker.Worker('sp-r1-dispatch', self.store.open)
        self.addCleanup(dw.close)
        dc = SimpleNamespace(channels=object(), dispatch_worker=dw, dispatch_wait_s=5.0, dispatch_unreported=False)
        res = {'sent': 1, 'failed': 0, 'held': 0, 'stopped': ''}
        with mock.patch.object(alerts, 'dispatch_pass', return_value=res):
            with fail_start():
                self.assertEqual(alerts.dispatch_job(dc), {'code': 'error', 'detail': 'submit_thread_start_RuntimeError'})
            self.assertEqual(alerts.dispatch_job(dc), {'code': 'ok', 'detail': 'sent=1,failed=0,held=0'})

        bw = worker.Worker('sp-r1-backup', self.store.open)
        self.addCleanup(bw.close)
        bc = SimpleNamespace(backup_worker=bw, conn=self.conn)
        ran, lost = [], []
        with mock.patch.object(backup, 'backup_pass', side_effect=lambda core, conn, actor='scheduler': ran.append(actor)), \
                mock.patch.object(backup, 'report_lost', side_effect=lambda core, conn, err: lost.append(err)):
            with fail_start():
                self.assertEqual(backup.backup_job(bc), {'code': 'error', 'detail': 'submit_thread_start_RuntimeError'})
            self.assertEqual(lost, ['submit_thread_start_RuntimeError'], 'the backup that never started is recorded')
            self.assertEqual(backup.backup_job(bc), {'code': 'ok', 'detail': 'started'})
            self.assertTrue(bw.wait(5))
        self.assertEqual(ran, ['scheduler'])
        for each in (w, dw, bw):
            self.assertFalse(each.busy())
            self.assertTrue(each.close(timeout=5))


class ChatStartFailure(ChatCase):
    def test_chat_message_waits_then_is_answered_after_a_start_failure(self):
        state = lambda: self.c.conn.execute('SELECT state FROM chat_message WHERE id = ?', (mid,)).fetchone()[0]
        mid = chat.send(self.c.conn, self.log, 'Hello', 'cj_gui', origin=None)
        with fail_start():
            chat.apply(self.c)
        self.assertFalse(self.c.chat_worker.busy())
        self.assertFalse(self.c.chat_worker.alive())
        self.assertEqual(state(), 'pending')
        chat.apply(self.c)
        self.assertTrue(self.c.chat_worker.wait(10))
        self.assertNotEqual(state(), 'pending')
        self.assertTrue(self.c.chat_worker.close(timeout=5))


class ScriptLocations(unittest.TestCase):
    def test_repo_bootstrap_and_missing_script_locations(self):
        folder = tempfile.mkdtemp(prefix='jx-sp-path-')
        self.addCleanup(remove_fixture, folder)
        for relative in ("other-drive/John's repo", 'Jarvis/source', 'Jarvis/releases/v1.0.5'):
            root = Path(folder, relative)
            scripts = root / '30_SCRIPTS'
            scripts.mkdir(parents=True)
            for name in runtime.COPY_SCRIPTS:
                (scripts / name).write_text('# fixture', encoding='utf-8')
            result = runtime.script_commands(root)
            self.assertEqual(result['folder'], str(scripts.resolve()))
            with mock.patch.object(runtime, '__file__', str(root / '20_SRC/jarvis_gui/runtime.py')):
                self.assertEqual(runtime.script_commands(), result)
            self.assertEqual(set(result['commands']), set(runtime.COPY_SCRIPTS))
            for name, command in result['commands'].items():
                self.assertIn(str(scripts / name).replace("'", "''"), command)
                self.assertIn("-File '", command)

            (scripts / 'restore-jarvis.ps1').unlink()
            self.assertIsNone(runtime.script_commands(root)['folder'])


class ProcessIdentity(unittest.TestCase):
    def test_in_both_powershell_versions(self):
        folder = tempfile.mkdtemp(prefix='jx-sp-process-')
        self.addCleanup(remove_fixture, folder)
        root = Path(folder, 'Jarvis Space')
        code = root / 'releases/v1.0.5/20_SRC'
        (code / 'jarvis_engine').mkdir(parents=True)
        (code / 'jarvis_engine/launcher.py').write_text((REPO / '20_SRC/jarvis_engine/launcher.py').read_text(), encoding='utf-8')
        exe = r'C:\Python312\python.exe'
        home = str(root / 'home')
        entry = str(code / 'jarvis_engine/run_jarvis.py')
        service = [exe, '-I', '-B', '-c', launcher.BOOT, str(code), 'jarvis_engine,jarvis_gui,jarvis_services',
                   'jarvis_services.dashboard', '--name', 'dashboard', '--home', home]
        core_cmd = [exe, '-I', '-B', entry, '--home', home, 'core']
        commands = [core_cmd, service, [exe, '-B', str(root / 'current/20_SRC/jarvis_engine/run_jarvis.py'), '--home', home, 'status'],
                    [exe, r'C:\OtherApp\report.py', '--destination', home + 'work'],
                    [exe, r'C:\OtherApp\report.py', '--destination', home],
                    [exe, r'C:\OtherApp\report.py', '--source', entry],
                    [exe, '-c', 'print("not Jarvis")', '--home', home],
                    [exe, '-m', 'otherapp', '--source', str(code)],
                    [exe, '-B', entry + '.evil', '--home', home],
                    core_cmd[:-2] + [home + 'work', 'core'],
                    [exe, '-I', '-B', '-c', 'print("not Jarvis")'] + service[5:],
                    [exe, '-I', '-B', '-c', launcher.BOOT] + service[5:7] + ['otherapp'] + service[8:]]
        processes = [dict(ProcessId=101+i, Name='python.exe', ExecutablePath=exe,
                          CreationDate='2026-10-29T09:00:00', CommandLine=subprocess.list2cmdline(argv))
                     for i, argv in enumerate(commands)]
        fixture = Path(folder, 'processes.json')
        fixture.write_text(json.dumps(dict(root=str(root), processes=processes,
            reused=dict(processes[0], CreationDate='2026-10-29T10:00:00'))), encoding='utf-8')
        for shell in shells():
            with self.subTest(shell=shell):
                cp = subprocess.run([shell, '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
                    str(REPO / '40_TESTS/test_sp_process.ps1'), '-FixtureJson', str(fixture)],
                    capture_output=True, text=True, timeout=30)
                self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr)
