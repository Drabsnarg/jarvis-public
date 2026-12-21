"""Synthetic monitor contract, persistent preferences, guarded API and internal queues."""
import concurrent.futures
import http.client
import json
import sys
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import forbid_network_and_spawn, temp_home
from jarvis_engine import db
from jarvis_gui import runtime, server, telemetry


class Clock:
    value = 0
    def __call__(self):
        return self.value


class Collector:
    def __init__(self):
        self.calls = 0
        self.fail = False
    def collect(self):
        self.calls += 1
        if self.fail:
            raise OSError("private collector exception must not escape")
        return {"cpu_percent": 90, "memory_percent": 86, "ram_used_bytes": 2**30,
                "cores": [25, 75], "process_count": 2, "os": "Synthetic Windows",
                "processes": [{"pid": 1, "name": "Fixture A", "cpu_percent": 30, "memory_bytes": 4096,
                               "command_line": "private", "credentials": "private"},
                              {"pid": 2, "name": "Fixture B", "cpu_percent": 10, "memory_bytes": 8192}],
                "interfaces": [{"name": "Fixture adapter", "status": "up", "address": "private"}],
                "private": "excluded"}


class Provider(unittest.TestCase):
    def setUp(self):
        self.clock, self.collector = Clock(), Collector()
        self.provider = telemetry.TelemetryProvider(self.collector, self.clock)

    def test_disabled_does_not_sample_or_transmit(self):
        with forbid_network_and_spawn():
            p = telemetry.TelemetryProvider()
            for _ in range(10):
                data = p.snapshot()
                self.assertEqual(data["source"], "unavailable")
                self.assertEqual(data["state"], "unavailable")
                self.assertTrue(all(m["value"] is None and m["reason"] for m in data["metrics"].values()))
            self.assertEqual(len(data["history"]), 0)

    def test_setting_disables_sampling_and_clears_live_values(self):
        with forbid_network_and_spawn():
            self.provider.snapshot()
            self.assertEqual(self.collector.calls, 1)
            disabled = self.provider.snapshot({"enabled": False})
            self.assertEqual((disabled["state"], disabled["source"]), ("disabled", "disabled"))
            self.assertEqual(self.collector.calls, 1)
            self.assertEqual(disabled["history"], [])
            self.assertTrue(all(m["value"] is None and m["reason"] for m in disabled["metrics"].values()))

    def test_frequency_shared_concurrent_reads_and_bounds(self):
        with forbid_network_and_spawn():
            with concurrent.futures.ThreadPoolExecutor(8) as pool:
                list(pool.map(lambda _: self.provider.snapshot(), range(40)))
            self.assertEqual(self.collector.calls, 1)
            for i in range(1, 500):
                self.clock.value = i * 5
                data = self.provider.snapshot({"history_limit": 10})
            self.assertEqual(len(data["history"]), 10)
            self.assertLessEqual(len(self.provider.history), 360)

    def test_allowlist_and_unavailable(self):
        with forbid_network_and_spawn():
            data = self.provider.snapshot()
        self.assertNotIn("private", json.dumps(data))
        self.assertNotIn("command_line", json.dumps(data))
        self.assertNotIn("address", data["interfaces"][0])
        self.assertEqual(data["metrics"]["gpu_percent"]["value"], None)
        self.assertTrue(data["metrics"]["gpu_percent"]["reason"])
        self.assertEqual(len(data["cores"]), 2)

    def test_failure_retains_last_success_and_becomes_stale(self):
        self.provider.snapshot()
        self.clock.value = 5
        self.collector.fail = True
        data = self.provider.snapshot()
        self.assertTrue(data["error"])
        self.assertEqual(data["state"], "degraded")
        self.assertFalse(data["stale"])
        self.clock.value = 16
        data = self.provider.snapshot()
        self.assertTrue(data["stale"])
        self.assertEqual(data["state"], "stale")
        self.assertEqual(data["metrics"]["cpu_percent"]["value"], 90)
        self.assertNotIn("private", json.dumps(data))
        self.clock.value = 21
        self.collector.fail = False
        self.assertFalse(self.provider.snapshot()["stale"])

    def test_single_high_sample_is_not_sustained_fault(self):
        data = self.provider.snapshot()
        self.assertNotIn("remained elevated", " ".join(data["explanations"]))
        for value in range(5, 185, 5):
            self.clock.value = value
            data = self.provider.snapshot()
        self.assertIn("remained elevated", " ".join(data["explanations"]))
        self.assertIn("Memory use is elevated", " ".join(data["explanations"]))

    def test_gaps_do_not_claim_continuous_high_cpu(self):
        self.provider.snapshot()
        self.clock.value = 180
        self.assertNotIn("remained elevated", " ".join(self.provider.snapshot()["explanations"]))

    def test_invalid_values_and_payload_caps(self):
        class Malformed:
            def collect(self):
                return {"cpu_percent": float("nan"), "gpu_percent": 101, "memory_percent": True,
                        "ram_used_bytes": -1, "cores": [1] * 1000,
                        "processes": [{"pid": 1, "name": "x" * 1000}] * 2000,
                        "interfaces": [{"name": "x", "status": "up"}] * 1000}
        data = telemetry.TelemetryProvider(Malformed()).snapshot()
        self.assertEqual(len(data["cores"]), 256)
        self.assertEqual(len(data["processes"]), 500)
        self.assertEqual(len(data["interfaces"]), 64)
        self.assertEqual(len(data["processes"][0]["name"]), 120)
        for key in ("cpu_percent", "gpu_percent", "memory_percent", "ram_used_bytes"):
            self.assertIsNone(data["metrics"][key]["value"])

    def test_settings_limits(self):
        for key, (lo, hi) in telemetry.BOUNDS.items():
            for value in (lo - 1, hi + 1, 3.5, True, None, "5"):
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    telemetry.settings({key: value})
        for body in ([], {"command": "whoami"}):
            with self.assertRaises(ValueError):
                telemetry.settings(body)
        for body in ({"enabled": 1}, {"notifications": "yes"}):
            with self.assertRaises(ValueError):
                telemetry.settings(body)

    def test_disk_warning_is_per_drive_and_bounded(self):
        snapshot = {"state": "current", "sampled_at": "2026-11-09T12:00:00Z", "settings": telemetry.settings(),
                    "metrics": {"memory_percent": {"value": 40}}, "disks": [
                        {"name": "C:", "total_bytes": 100, "free_bytes": 5},
                        {"name": "D:", "total_bytes": 100, "free_bytes": 50},
                        {"name": "C:\\\\private", "total_bytes": 100, "free_bytes": 0}],
                    "explanations": []}
        warnings = telemetry.actionable_warnings(snapshot, {"state": "healthy", "components": []})
        self.assertEqual([w["key"] for w in warnings], ["disk_low_C:"])
        self.assertEqual(warnings[0]["source"], "system_monitor")


class PersistenceAndHTTP(unittest.TestCase):
    def test_reopen_preferences_and_internal_job_records(self):
        with temp_home() as (base, home, vols), forbid_network_and_spawn():
            view = runtime.RuntimeView(home, base, vols)
            view.monitor_settings({"refresh_s": 10, "history_limit": 20})
            fresh = runtime.RuntimeView(home, base, vols)
            self.assertEqual(fresh.monitor_settings()["refresh_s"], 10)
            self.assertTrue(fresh.monitor_settings()["enabled"])
            self.assertFalse(fresh.monitor_settings()["notifications"])
            with self.assertRaises(runtime.RuntimeRefused):
                fresh.monitor_settings({"unknown": True})
            self.assertEqual(fresh.monitor_settings()["history_limit"], 20)
            with db.Store(home, base, vols).connect() as conn:
                for state in ("queued", "running", "failed", "done"):
                    conn.execute("INSERT INTO agent_task(ts,agent,text,source,state,started_ts) VALUES (?,?,?,?,?,?)",
                                 ("2026-11-01T00:00:00+00:00", "fixture", "Synthetic task", "cj_gui", state, "2026-11-01T00:00:00+00:00"))
                conn.execute("INSERT INTO team_work(ts,team,worker,kind,state) VALUES ('now','team','site-finder','search','claimed')")
            activity = fresh.monitor_activity()
            self.assertEqual(activity["counts"], {"running": 2, "queued": 1, "failed": 1, "failed_24h": 0, "failed_7d": 0})
            self.assertEqual(activity["running_agents"], 1)
            self.assertEqual(len(activity["jobs"]), 5)
            self.assertIsNotNone(activity["jobs"][0]["duration_s"])

    def test_http_permission_and_shared_provider(self):
        with temp_home() as (base, home, vols):
            collector = Collector()
            view = runtime.RuntimeView(home, base, vols)
            # A fixed provider clock: how many collections happen must not depend on how long the machine takes.
            srv = server.GuiServer(0, base, runtime_view=view,
                                   telemetry_provider=telemetry.TelemetryProvider(collector, clock=Clock()))
            threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": .01}, daemon=True).start()
            def request(method="GET", path="/api/system-monitor", body=None, token=True, origin=None, host=None):
                conn = http.client.HTTPConnection("127.0.0.1", srv.server_port, timeout=10)
                headers = {"Host": host or "127.0.0.1:%d" % srv.server_port, "Content-Type": "application/json"}
                if token:
                    headers["X-Jarvis-Token"] = srv.token
                if origin:
                    headers["Origin"] = origin
                conn.request(method, path, json.dumps(body) if body is not None else None, headers)
                response = conn.getresponse()
                result = response.status, json.loads(response.read())
                conn.close()
                return result
            try:
                self.assertEqual(request(token=False)[0], 403)
                self.assertEqual(request(origin="https://external.invalid")[0], 403)
                self.assertEqual(request(host="external.invalid")[0], 404)
                self.assertEqual(request(path="/api/system-monitor?command=foo")[0], 404)
                # serve_forever starts the dashboard's own refresh thread (server.py "jarvis-notification-sync"),
                # which takes the ONE startup sample from this shared provider at a machine-dependent moment.
                # Wait for that sample (the real condition), then the four refused requests must add none.
                deadline = time.monotonic() + 30
                while collector.calls < 1 and time.monotonic() < deadline:
                    time.sleep(0.01)
                self.assertEqual(collector.calls, 1, "the server's own startup sample")
                self.assertEqual(request(token=False)[0], 403)
                self.assertEqual(request(origin="https://external.invalid")[0], 403)
                self.assertEqual(request(host="external.invalid")[0], 404)
                self.assertEqual(request(path="/api/system-monitor?command=foo")[0], 404)
                self.assertEqual(collector.calls, 1, "refused requests never collect")
                for _ in range(3):
                    response = request()[1]
                    self.assertEqual(response["source"], "synthetic fixture")
                    self.assertEqual(response["state"], "current")
                    self.assertIn("timestamp", response["health"])
                    self.assertIsInstance(response["warnings"], list)
                self.assertEqual(collector.calls, 1)
                self.assertEqual(request("POST", "/api/system-monitor/settings", {"refresh_s": 8}, token=False)[0], 403)
                self.assertEqual(request("POST", "/api/system-monitor/settings", {"refresh_s": 1})[0], 400)
                self.assertEqual(request("POST", "/api/system-monitor/settings", {"enabled": True})[0], 200)
                self.assertEqual(request("POST", "/api/system-monitor/settings", {"refresh_s": 8})[0], 200)
                self.assertEqual(request()[1]["settings"]["refresh_s"], 8)
                self.assertEqual(runtime.RuntimeView(home, base, vols).monitor_settings()["refresh_s"], 8)
            finally:
                srv.shutdown()
                srv.server_close()


if __name__ == "__main__":
    unittest.main()
