"""Production local setup and owned listener transitions, disposable state only."""
import http.client
import json
import contextlib
import os
import sqlite3
import socket
import threading
import unittest
from unittest import mock
from urllib.parse import urlencode
from engine_support import temp_home
from jarvis_engine import availability, db, release_policy
from jarvis_gui import private_access as access, runtime, server

ORIGIN = 'https://fixture.tail123.ts.net'

def free_port():
    with socket.socket() as peer:
        peer.bind(('127.0.0.1', 0))
        return peer.getsockname()[1]

class Activation(unittest.TestCase):
    def setUp(self):
        fixture = temp_home()
        self.base, self.home, self.vols = fixture.__enter__()
        self.addCleanup(fixture.__exit__, None, None, None)
        self.view = runtime.RuntimeView(self.home, self.base, self.vols)
        self.owner = access.ListenerOwner(self.base, self.view, mock.Mock())
        self.view.private_listener_owner = self.owner
        self.addCleanup(self.owner.close)

    def save(self, enabled=True, port=None, password='fixture strong passphrase'):
        cfg = self.view.private_access()
        return self.view.private_access(dict(action='save', values=dict(
            enabled=enabled, port=port or cfg['port'], origin=ORIGIN,
            password=password, revision=cfg['revision'])))

    def test_outer_atomic_reserves_writer_before_read_snapshot(self):
        store = self.view._store()
        with store.connect() as setup:
            setup.execute('CREATE TABLE atomic_probe (id INTEGER PRIMARY KEY, value INTEGER NOT NULL)')
            setup.execute('INSERT INTO atomic_probe(value) VALUES (0)')
        path = os.path.join(self.home, 'data', db.DB_NAME)
        read_done = threading.Event()
        writer_done = threading.Event()
        writer_result = []

        def competing_writer():
            conn = sqlite3.connect(path, timeout=0, isolation_level=None)
            try:
                conn.execute('PRAGMA journal_mode=WAL')
                conn.execute('PRAGMA busy_timeout=0')
                if not read_done.wait(3):
                    writer_result.append('reader did not start')
                    return
                try:
                    conn.execute('BEGIN IMMEDIATE')
                    conn.execute('UPDATE atomic_probe SET value=1 WHERE id=1')
                    conn.execute('COMMIT')
                    writer_result.append('writer acquired')
                except sqlite3.OperationalError as exc:
                    writer_result.append(str(exc))
                    if conn.in_transaction:
                        conn.execute('ROLLBACK')
            finally:
                conn.close()
                writer_done.set()

        @availability.atomic
        def read_then_write(conn):
            self.assertEqual(conn.execute('SELECT value FROM atomic_probe WHERE id=1').fetchone()[0], 0)
            read_done.set()
            if not writer_done.wait(3):
                raise AssertionError('competing writer did not finish')
            conn.execute('UPDATE atomic_probe SET value=2 WHERE id=1')

        worker = threading.Thread(target=competing_writer, name='atomic-lock-probe')
        worker.start()
        with store.connect() as conn:
            read_then_write(conn)
            self.assertFalse(conn.in_transaction)
        worker.join(3)
        self.assertFalse(worker.is_alive())
        self.assertEqual(writer_result, ['database is locked'])
        with store.connect() as conn:
            self.assertEqual(conn.execute('SELECT value FROM atomic_probe WHERE id=1').fetchone()[0], 2)

    def test_atomic_rolls_back_exception_cancellation_and_preserves_nested_owner(self):
        store = self.view._store()
        with store.connect() as conn:
            conn.execute('CREATE TABLE atomic_cleanup_probe (value INTEGER NOT NULL)')
            conn.execute('INSERT INTO atomic_cleanup_probe(value) VALUES (0)')

            @availability.atomic
            def fail_after_write(dbconn, error):
                dbconn.execute('UPDATE atomic_cleanup_probe SET value=1')
                raise error

            for error in (ValueError('failure'), KeyboardInterrupt('cancel')):
                with self.assertRaises(type(error)):
                    fail_after_write(conn, error)
                self.assertFalse(conn.in_transaction)
                self.assertEqual(conn.execute('SELECT value FROM atomic_cleanup_probe').fetchone()[0], 0)

            conn.execute('BEGIN IMMEDIATE')
            @availability.atomic
            def nested(dbconn):
                dbconn.execute('UPDATE atomic_cleanup_probe SET value=3')
            nested(conn)
            self.assertTrue(conn.in_transaction)
            conn.execute('ROLLBACK')
            self.assertEqual(conn.execute('SELECT value FROM atomic_cleanup_probe').fetchone()[0], 0)

    def test_default_off_enable_revoke_rebind_disable_and_shutdown(self):
        self.owner.reconcile()
        self.assertFalse(self.owner.status()['running'])
        port = free_port()
        result = self.save(port=port)
        self.assertTrue(result['listener']['running'])
        first = self.owner.listener
        self.assertEqual(first.server_address, ('127.0.0.1', port))
        with self.view._store().connect() as conn:cfg = access.settings(conn)
        token, _ = first.sessions.login('fixture strong passphrase', cfg)
        self.assertTrue(first.sessions.authorized(token, cfg))
        self.save(port=port, password='')
        with self.view._store().connect() as conn:cfg = access.settings(conn)
        self.assertFalse(first.sessions.authorized(token, cfg))
        self.assertIs(first, self.owner.listener)
        other = free_port()
        self.save(port=other, password='')
        self.assertEqual(self.owner.listener.server_address, ('127.0.0.1', other))
        self.assertEqual(first.fileno(), -1)
        worker = self.owner.thread
        self.save(enabled=False, password='')
        self.assertFalse(self.owner.status()['running'])
        self.assertFalse(worker.is_alive())
        self.save(port=port, password='')
        worker = self.owner.thread
        self.owner.close()
        self.assertFalse(worker.is_alive())
        self.owner.reconcile()
        self.assertFalse(self.owner.status()['running'])

    def test_busy_port_visible_retry_local_gui_survives(self):
        local = server.GuiServer(0, self.base, runtime_view=self.view)
        worker = threading.Thread(target=local.serve_forever, daemon=True)
        worker.start()
        self.addCleanup(local.server_close)
        self.addCleanup(local.shutdown)
        result = self.save(port=local.server_port)
        self.assertFalse(result['listener']['running'])
        self.assertIn('unavailable', result['listener']['error'])
        peer = http.client.HTTPConnection('127.0.0.1', local.server_port, timeout=3)
        self.addCleanup(peer.close)
        peer.request('GET', '/healthz')
        self.assertEqual(peer.getresponse().status, 200)
        self.assertTrue(self.save(port=free_port(), password='')['listener']['running'])

    def test_notification_sync_write_cannot_interrupt_private_save_and_shutdown(self):
        local = server.GuiServer(0, self.base, runtime_view=self.view)
        server_thread = threading.Thread(target=local.serve_forever, daemon=True)
        main_read = threading.Event()
        save_call_started = threading.Event()
        notifier_waiting = threading.Event()
        first_feed_done = threading.Event()
        save_done = threading.Event()
        retry_done = threading.Event()
        feed_results = []
        notifier_connections = []
        original_settings = access.settings
        original_feed = self.view.notification_feed
        original_connect = db.Store.connect

        self.addCleanup(local.server_close)
        self.addCleanup(local.shutdown)
        self.addCleanup(main_read.set)
        self.addCleanup(save_done.set)

        def settings_with_interleave(conn):
            result = original_settings(conn)
            if (save_call_started.is_set() and threading.current_thread() is threading.main_thread()
                    and conn.in_transaction and not main_read.is_set()):
                main_read.set()
                if not first_feed_done.wait(5):
                    raise AssertionError('notification sync did not finish its conflicting write attempt')
            return result

        def notification_feed_with_barrier(warnings=()):
            if threading.current_thread().name != 'jarvis-notification-sync':
                return original_feed(warnings)
            first = original_feed(warnings)
            feed_results.append(first)
            first_feed_done.set()
            if not save_done.wait(5):
                raise AssertionError('private settings save did not finish')
            retry = original_feed(warnings)
            feed_results.append(retry)
            retry_done.set()
            return retry

        @contextlib.contextmanager
        def fast_notifier_connection(store):
            with original_connect(store) as conn:
                if threading.current_thread().name == 'jarvis-notification-sync':
                    conn.execute('PRAGMA busy_timeout=0')
                    notifier_connections.append(conn)
                    if not main_read.is_set():
                        notifier_waiting.set()
                        if not main_read.wait(5):
                            raise AssertionError('private settings read did not reach the transaction')
                yield conn

        snapshot = {'state': 'degraded', 'sampled_at': '2026-11-10T00:00:00Z',
                    'settings': {}, 'metrics': {}, 'disks': []}
        with mock.patch.object(access, 'settings', side_effect=settings_with_interleave), \
             mock.patch.object(self.view, 'notification_feed', side_effect=notification_feed_with_barrier), \
             mock.patch.object(self.view, 'monitor_settings', return_value={}), \
             mock.patch.object(db.Store, 'connect', new=fast_notifier_connection), \
             mock.patch.object(local.telemetry, 'snapshot', return_value=snapshot):
            server_thread.start()  # only now: a worker already inside the real snapshot would never see the fixture's
            self.assertTrue(notifier_waiting.wait(5), 'notification worker did not start')
            cfg = self.view.private_access()
            values = dict(enabled=True, port=local.server_port, origin=ORIGIN,
                          password='fixture strong passphrase', revision=cfg['revision'])
            save_call_started.set()
            try:
                result = self.view.private_access(dict(action='save', values=values))
            finally:
                save_done.set()

            self.assertTrue(first_feed_done.is_set())
            self.assertEqual(feed_results[0]['state'], 'error')
            self.assertTrue(retry_done.wait(5), 'notification sync did not retry after the save')
            self.assertTrue(feed_results[1]['connected'])
            self.assertGreaterEqual(len(notifier_connections), 2)
            for conn in notifier_connections:
                with self.assertRaises(sqlite3.ProgrammingError):
                    conn.execute('SELECT 1')

            self.assertFalse(result['listener']['running'])
            with self.view._store().connect() as conn:
                count = conn.execute("SELECT COUNT(*) FROM notification WHERE source='system_monitor' AND source_key='telemetry_degraded'").fetchone()[0]
            self.assertEqual(count, 1)

            notification_thread = local._notification_thread
            local.shutdown()
            server_thread.join(3)
            self.assertFalse(server_thread.is_alive())
            self.assertFalse(notification_thread.is_alive())
            self.assertIsNone(local._notification_thread)

    def test_production_local_configuration_available_other_integrations_blocked(self):
        self.assertTrue(release_policy.PRIVATE_ACCESS)
        self.assertFalse(release_policy.INTEGRATION_PREVIEWS)
        local = server.GuiServer(0, self.base, runtime_view=self.view)
        threading.Thread(target=local.serve_forever, daemon=True).start()
        self.addCleanup(local.server_close)
        self.addCleanup(local.shutdown)
        peer = http.client.HTTPConnection('127.0.0.1', local.server_port, timeout=3)
        self.addCleanup(peer.close)
        peer.request('GET', '/api/private-access')
        response = peer.getresponse()
        self.assertNotIn('release_disabled', json.loads(response.read()))
        for route in release_policy.DEFERRED_ROUTES:
            peer.request('GET', route)
            self.assertTrue(json.loads(peer.getresponse().read())['release_disabled'])
        peer.request('POST', '/api/private-access', '{}', {'Content-Type': 'application/json'})
        self.assertEqual(peer.getresponse().status, 403)

    def test_separate_gate_blocks_local_setup_without_enabling_previews(self):
        local = server.GuiServer(0, self.base, runtime_view=self.view)
        threading.Thread(target=local.serve_forever, daemon=True).start()
        self.addCleanup(local.server_close)
        self.addCleanup(local.shutdown)
        peer = http.client.HTTPConnection('127.0.0.1', local.server_port, timeout=3)
        self.addCleanup(peer.close)
        with mock.patch.object(release_policy, 'PRIVATE_ACCESS', False):
            peer.request('GET', '/api/private-access')
            response = peer.getresponse()
            self.assertTrue(json.loads(response.read())['release_disabled'])
            peer.request('POST', '/api/private-access', '{}', {
                'Content-Type': 'application/json', 'X-Jarvis-Token': local.token})
            response = peer.getresponse()
            self.assertEqual(response.status, 409)
            response.read()
        self.assertFalse(self.view.private_access()['enabled'])

    def test_stored_enable_starts_on_dashboard_owner_reconcile(self):
        del self.view.private_listener_owner
        port = free_port()
        self.save(port=port)
        self.assertFalse(self.owner.status()['running'])
        self.view.private_listener_owner = self.owner
        self.owner.reconcile()
        self.assertEqual(self.owner.listener.server_address, ('127.0.0.1', port))

    def test_production_private_login_cannot_save_configuration_or_administer(self):
        self.save(port=free_port())
        private = self.owner.listener
        self.assertFalse(private.integration_preview)
        peer = http.client.HTTPConnection('127.0.0.1', private.server_port, timeout=3)
        self.addCleanup(peer.close)
        headers = {'Host': ORIGIN[8:], 'Origin': ORIGIN, 'X-Forwarded-Proto': 'https',
                   'Content-Type': 'application/x-www-form-urlencoded'}
        peer.request('POST', '/login', urlencode({'password': 'fixture strong passphrase'}), headers)
        response = peer.getresponse()
        self.assertEqual(response.status, 303)
        cookie = response.getheader('Set-Cookie').split(';')[0]
        response.read()
        headers.update({'Cookie': cookie, 'Content-Type': 'application/json',
                        'X-Jarvis-Token': private.token})
        before = self.view.private_access()
        for route in ('/api/private-access', '/api/local', '/api/control', '/api/approvals/decide',
                      '/api/open-terminal', '/api/projects/dispatch'):
            peer.request('POST', route, '{}', headers)
            response = peer.getresponse()
            self.assertEqual(response.status, 403, route)
            response.read()
        self.assertEqual(self.view.private_access()['revision'], before['revision'])
        peer.request('GET', '/api/runtime', headers=headers)
        response = peer.getresponse()
        self.assertEqual(response.status, 200)
        response.read()
        self.save(enabled=False, password='')
        self.assertFalse(self.owner.status()['running'])

    def test_shutdown_wins_over_late_saved_enable(self):
        self.owner.close()
        result = self.save(port=free_port())
        self.assertTrue(result['enabled'])
        self.assertFalse(result['listener']['running'])
        self.assertIsNone(self.owner.thread)
