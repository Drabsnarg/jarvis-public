"""Only admitted body-free project reads receive the measured long-work budget."""
import contextlib
import http.client
import json
import time
import unittest
from unittest import mock

import test_private_access as fixtures
from jarvis_gui import private_access as access


class PrivateReadBudget(unittest.TestCase):
    def setUp(self):
        self.case = fixtures.PrivateAccess()
        self.case.setUp()
        self.addCleanup(self.case.doCleanups)

    @contextlib.contextmanager
    def observe_budget(self):
        budgets = []
        original = access.PrivateHandler.arm_deadline
        def observed(handler, seconds):
            budgets.append(seconds)
            return original(handler, seconds)
        with mock.patch.object(access.PrivateHandler, 'arm_deadline', observed):
            yield budgets

    def test_unauthorized_or_wrong_proxy_metadata_cannot_start_long_read(self):
        with mock.patch.object(access.server.collect, 'build_snapshot') as collector:
            for kwargs, expected in (({}, 401), ({'headers': {'Host': 'wrong.ts.net'}}, 403),
                    ({'headers': {'Origin': 'https://wrong.ts.net'}}, 403)):
                with self.subTest(kwargs=kwargs), self.observe_budget() as budgets:
                    self.assertEqual(self.case.request('/api/workspaces', **kwargs)[0], expected)
                    self.assertNotIn(30, budgets)
                    collector.assert_not_called()
            self.assertEqual(self.case.login()[0], 303)
            for headers in ({'Host': 'wrong.ts.net'}, {'Origin': 'https://wrong.ts.net'}):
                with self.subTest(authenticated_headers=headers), self.observe_budget() as budgets:
                    self.assertEqual(self.case.request('/api/workspaces', headers=headers)[0], 403)
                    self.assertNotIn(30, budgets)
                    collector.assert_not_called()
            self.case.now += access.SESSION_SECONDS + 1  # v1.1.41: 12-hour sessions
            with self.observe_budget() as budgets:
                self.assertEqual(self.case.request('/api/workspaces')[0], 401)
                self.assertNotIn(30, budgets)
                collector.assert_not_called()

    def test_only_authenticated_workspaces_read_gets_thirty_seconds(self):
        self.assertEqual(self.case.login()[0], 303)
        with mock.patch.object(access.server.collect, 'build_snapshot', return_value={'projects': []}) as collector:
            with self.observe_budget() as budgets:
                self.assertEqual(self.case.request('/api/workspaces')[0], 200)
                self.assertIn(5, budgets)
                self.assertIn(10, budgets)
                self.assertEqual(budgets.count(30), 1)
                collector.assert_called_once()
            for route in ('/shell.js', '/api/runtime', '/login', '/api/workspaces-extra'):
                with self.subTest(route=route), self.observe_budget() as budgets:
                    self.case.request(route)
                    self.assertIn(10, budgets)
                    self.assertNotIn(30, budgets)
            collector.assert_called_once()

    def test_workspaces_post_remains_forbidden_and_does_not_get_long_budget(self):
        self.assertEqual(self.case.login()[0], 303)
        with mock.patch.object(access.server.collect, 'build_snapshot') as collector, \
                self.observe_budget() as budgets:
            self.assertEqual(self.case.request('/api/workspaces', method='POST', body={})[0], 403)
            self.assertNotIn(30, budgets)
            collector.assert_not_called()

    def test_slow_authenticated_snapshot_delivers_complete_json(self):
        self.assertEqual(self.case.login()[0], 303)
        def slow_snapshot(*args, **kwargs):
            time.sleep(10.4)
            return {'projects': [], 'fixture_complete': True}
        conn = http.client.HTTPConnection('127.0.0.1', self.case.srv.server_port, timeout=15)
        self.addCleanup(conn.close)
        with mock.patch.object(access.server.collect, 'build_snapshot', side_effect=slow_snapshot):
            conn.request('GET', '/api/workspaces', headers={
                'Host': fixtures.ORIGIN[8:], 'X-Forwarded-Proto': 'https', 'Cookie': self.case.cookie})
            started = time.monotonic()
            response = conn.getresponse()
            self.assertEqual(response.status, 200)
            self.assertTrue(json.loads(response.read())['fixture_complete'])
            self.assertGreater(time.monotonic() - started, 10)


if __name__ == '__main__':
    unittest.main()
