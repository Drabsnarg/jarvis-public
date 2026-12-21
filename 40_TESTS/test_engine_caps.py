"""Caps (D3, D18, D21 grant (c)): per agent with every ancestor's ceiling, per lane, per provider;
refusals do not count; an atomic reservation lets only one of several threads take the last slot;
in-flight recovery. Temp data roots only."""
import datetime as dt
import sys
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import config_dict, temp_home  # noqa: E402
from jarvis_engine import caps, config, db  # noqa: E402

DAY = "2026-10-19"


def row(agent="worker", ancestors="manager/jarvis", lane="web", provider="groq", attempt_no=1, ts=None):
    return {"call_id": "c", "attempt_no": attempt_no, "ts_start": ts or caps.utc_now(), "day": DAY, "agent": agent,
            "ancestors": ancestors, "lane": lane, "data_class": "public", "purpose": "summary", "caller": "t.t",
            "provider": provider, "provider_kind": "free_cloud", "model": "m", "spawned": 0}


def cfg_caps(root=5, manager=5, worker=5, lane=5, groq=5):
    d = config_dict(caps=5)
    d["agents"]["jarvis"]["cap_per_day"] = root
    d["agents"]["manager"]["cap_per_day"] = manager
    d["agents"]["worker"]["cap_per_day"] = worker
    d["lanes"]["web"]["cap_per_day"] = lane
    d["providers"]["groq"]["cap_per_day"] = groq
    return config.load(d)


class Caps(unittest.TestCase):
    def setUp(self):
        self._ctx = temp_home()
        base, home, vols = self._ctx.__enter__()
        self.store = db.Store(home, base, vols)
        self.conn = self.store.open()

    def tearDown(self):
        self.conn.close()
        self._ctx.__exit__(None, None, None)

    def take(self, cfg, agent="worker", chain=("worker", "manager", "jarvis"), lane="web", provider="groq"):
        limits = caps.limits_for(cfg, list(chain), lane, provider)
        return caps.reserve(self.conn, row(agent, "/".join(chain[1:]), lane, provider), limits)

    def test_cap_zero_refuses_and_writes_nothing(self):
        cfg = config.load(config_dict(caps=0))
        rid, full = self.take(cfg)
        self.assertIsNone(rid)
        self.assertEqual(full, ("agent", "worker"))
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM call_log").fetchone()[0], 0)

    def test_cap_n(self):
        cfg = cfg_caps(worker=2)
        self.assertIsNotNone(self.take(cfg)[0])
        self.assertIsNotNone(self.take(cfg)[0])
        self.assertEqual(self.take(cfg), (None, ("agent", "worker")))

    def test_child_counts_against_every_ancestor(self):
        cfg = cfg_caps(root=3, manager=3, worker=3)
        self.take(cfg)
        self.take(cfg, agent="manager", chain=("manager", "jarvis"))
        self.take(cfg, agent="jarvis", chain=("jarvis",))
        self.assertEqual(caps.used(self.conn, DAY, "agent", "jarvis"), 3)   # all three
        self.assertEqual(caps.used(self.conn, DAY, "agent", "manager"), 2)  # itself and the worker
        self.assertEqual(caps.used(self.conn, DAY, "agent", "worker"), 1)
        rid, full = self.take(cfg)  # the worker has room, its root does not
        self.assertEqual((rid, full), (None, ("agent", "jarvis")))

    def test_parent_ceiling_is_never_raised_by_a_child(self):
        cfg = cfg_caps(root=1, manager=1, worker=1)
        self.assertIsNotNone(self.take(cfg, agent="manager", chain=("manager", "jarvis"))[0])
        self.assertEqual(self.take(cfg)[1], ("agent", "manager"))

    def test_lane_and_provider_caps(self):
        self.assertEqual(self.take(cfg_caps(lane=0))[1], ("lane", "web"))
        self.assertEqual(self.take(cfg_caps(groq=0))[1], ("provider", "groq"))
        cfg = config.load(config_dict())
        self.assertEqual(self.take(cfg, provider="claude")[1], ("provider", "claude"))  # Claude cap 0

    def test_refusal_rows_do_not_count(self):
        cfg = cfg_caps(worker=1)
        r = row(attempt_no=0)
        self.conn.execute("INSERT INTO call_log (call_id, attempt_no, ts_start, day, agent, ancestors, lane, data_class, "
                          "purpose, caller, outcome) VALUES (?,?,?,?,?,?,?,?,?,?, 'refused_class')",
                          [r[k] for k in ("call_id", "attempt_no", "ts_start", "day", "agent", "ancestors", "lane",
                                          "data_class", "purpose", "caller")])
        self.assertIsNotNone(self.take(cfg)[0])

    def test_failed_and_finished_attempts_still_count(self):
        cfg = cfg_caps(worker=1)
        rid, _ = self.take(cfg)
        caps.finish(self.conn, rid, "rate_limited", http_status=429)
        self.assertEqual(self.take(cfg)[1], ("agent", "worker"))
        self.assertEqual(self.conn.execute("SELECT outcome, http_status FROM call_log").fetchall(), [("rate_limited", 429)])

    def test_threads_race_for_the_last_slot(self):
        cfg = cfg_caps(worker=1)
        results, start = [], threading.Barrier(8)

        def worker():
            conn = self.store.open()
            try:
                start.wait()
                limits = caps.limits_for(cfg, ["worker", "manager", "jarvis"], "web", "groq")
                results.append(caps.reserve(conn, row(), limits)[0])
            finally:
                conn.close()

        threads = [threading.Thread(target=worker) for _ in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(60)
        self.assertEqual(len(results), 8)
        self.assertEqual(sum(1 for r in results if r is not None), 1)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM call_log").fetchone()[0], 1)

    def test_in_flight_recovery_still_counts(self):
        cfg = cfg_caps(worker=2)
        old = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=2)).isoformat(timespec="milliseconds")
        caps.reserve(self.conn, row(ts=old), caps.limits_for(cfg, ["worker", "manager", "jarvis"], "web", "groq"))
        self.take(cfg)  # a fresh in-flight one
        self.assertEqual(caps.recover(self.conn, older_than_s=600), 1)
        outcomes = sorted(r[0] for r in self.conn.execute("SELECT outcome FROM call_log"))
        self.assertEqual(outcomes, ["abandoned", "in_flight"])
        self.assertEqual(self.take(cfg)[1], ("agent", "worker"))  # both still count


if __name__ == "__main__":
    unittest.main()
