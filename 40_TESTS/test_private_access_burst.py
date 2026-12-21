"""Bounded private admission: transient asset bursts, overload and shutdown."""
import concurrent.futures
import contextlib
import threading
import time
import unittest
from unittest import mock

import test_private_access as fixtures
from jarvis_gui import private_access as access


class PrivateBurst(unittest.TestCase):
    def setUp(self):
        self.case = fixtures.PrivateAccess()
        self.case.setUp()
        self.addCleanup(self.case.doCleanups)
        self.assertEqual(self.case.login()[0], 303)

    @contextlib.contextmanager
    def saturated(self):
        """Occupy all real handler slots before allowing one more asset connection."""
        release = threading.Event()
        full = threading.Event()
        lock = threading.Lock()
        entered = []
        original = access.PrivateHandler._host_ok

        def hold(handler):
            if not getattr(handler, '_burst_observed', False):
                handler._burst_observed = True
                with lock:
                    entered.append(handler)
                    if len(entered) == 16:
                        full.set()
                if not release.wait(8):
                    raise TimeoutError('Disposable burst gate was not released')
            return original(handler)

        def request():
            return self.case.request('/shell.js')[0]

        with mock.patch.object(access.PrivateHandler, '_host_ok', hold):
            with concurrent.futures.ThreadPoolExecutor(max_workers=18) as pool:
                holders = [pool.submit(request) for _ in range(16)]
                try:
                    self.assertTrue(full.wait(5), 'Sixteen fixture handlers never entered')
                    self.assertFalse(self.case.srv.request_slots.acquire(False),
                                     'Sixteen real handlers must hold all worker slots')
                    yield pool, request, holders, release, entered
                finally:
                    release.set()
                self.assertEqual([f.result(timeout=5) for f in holders], [200] * 16)

    def test_short_asset_burst_waits_for_a_worker(self):
        with self.saturated() as (pool, request, holders, release, entered):
            overflow = pool.submit(request)
            time.sleep(.15)
            self.assertFalse(overflow.done(), 'Transient asset burst was dropped immediately')
            self.assertEqual(len(entered), 16, 'Active handler cap exceeded before admission')
            release.set()
            self.assertEqual(overflow.result(timeout=4), 200)

    def test_overload_refusal_is_bounded_and_recovers_without_authority(self):
        with self.saturated() as (pool, request, holders, release, entered):
            started = time.monotonic()
            overflow = pool.submit(request)
            with self.assertRaises((ConnectionError, OSError)):
                overflow.result(timeout=3)
            elapsed = time.monotonic() - started
            self.assertGreaterEqual(elapsed, self.case.srv.admission_wait_s * .75)
            self.assertLess(elapsed, 2.5, 'Overload admission exceeded its bounded wait')
            self.assertEqual(len(entered), 16)
            release.set()
        self.assertEqual(self.case.request('/shell.js', cookie=False)[0], 401)
        self.assertEqual(self.case.request('/shell.js')[0], 200)

    def test_shutdown_does_not_wait_for_saturated_handlers(self):
        with self.saturated() as (pool, request, holders, release, entered):
            overflow = pool.submit(request)
            time.sleep(.15)
            started = time.monotonic()
            self.case.srv.shutdown()
            self.assertLess(time.monotonic() - started, 2,
                            'Shutdown blocked behind handler completion')
            release.set()
            with self.assertRaises((ConnectionError, OSError)):
                overflow.result(timeout=3)


if __name__ == '__main__':
    unittest.main()
