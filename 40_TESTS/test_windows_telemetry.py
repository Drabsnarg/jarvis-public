"""Windows adapter uses only a fake backend; no host sampling or backend installation."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import forbid_network_and_spawn
from test_system_monitor import Clock
from jarvis_gui.telemetry import TelemetryProvider
from jarvis_gui.windows_telemetry import WindowsCollector


class Process:
    pid = 12
    generation = 1
    value = 0
    def create_time(self): return self.generation
    def name(self): return "Fake application"
    def cpu_times(self): return NS(user=self.value, system=0)
    def memory_info(self): return NS(rss=2048)
    def cmdline(self): raise AssertionError("command-line collection forbidden")
    def exe(self): raise AssertionError("path collection forbidden")
    def cwd(self): raise AssertionError("private path collection forbidden")


class Backend:
    def __init__(self):
        self.value = 0
        self.process = Process()
        self.mounts = []
    def cpu_times(self, percpu):
        return [NS(user=self.value, system=self.value, idle=self.value * 2, dpc=999, interrupt=999)] * 2
    def cpu_freq(self): return NS(current=3000)
    def virtual_memory(self): return NS(total=8192, used=4096, available=4096, percent=50)
    def disk_partitions(self, all):
        return [NS(opts="rw,fixed", mountpoint="fixed-fixture"), NS(opts="rw,remote", mountpoint="do-not-read")]
    def disk_usage(self, path):
        self.mounts.append(path)
        return NS(total=16384, free=8192)
    def disk_io_counters(self): return NS(read_bytes=self.value * 100, write_bytes=self.value * 50)
    def net_io_counters(self): return NS(bytes_sent=self.value * 10, bytes_recv=self.value * 20)
    def net_if_stats(self): return {"fake-adapter": NS(isup=True)}
    def boot_time(self): return 100
    def sensors_battery(self): return None
    def pids(self): return [12]
    def process_iter(self): return iter([self.process])


class WindowsAdapter(unittest.TestCase):
    def test_authorization_gates_before_any_backend_call(self):
        class Denied:
            def __getattr__(self, name): raise AssertionError("unauthorized backend access")
        with forbid_network_and_spawn():
            for args in ({}, {"enabled": True}, {"authorized": True}, {"enabled": 1, "authorized": True}):
                with self.assertRaises(PermissionError):
                    WindowsCollector(Denied(), **args)

    def test_counter_warmup_rates_memory_and_safe_process_fields(self):
        with forbid_network_and_spawn():
            clock, backend = Clock(), Backend()
            collector = WindowsCollector(backend, authorized=True, enabled=True, clock=clock, wall_clock=lambda: 1000)
            provider = TelemetryProvider(collector, clock)
            first = provider.snapshot()
            self.assertIsNone(first["metrics"]["cpu_percent"]["value"])
            self.assertIn("two valid", first["metrics"]["cpu_percent"]["reason"])
            self.assertIsNone(first["processes"][0]["cpu_percent"]["value"])
            backend.value = 10
            backend.process.value = 2
            clock.value = 5
            second = provider.snapshot()
            self.assertEqual(second["metrics"]["cpu_percent"]["value"], 50)
            self.assertEqual(second["metrics"]["disk_read_bps"]["value"], 200)
            self.assertEqual(second["metrics"]["network_download_bps"]["value"], 40)
            self.assertEqual(second["metrics"]["uptime_s"]["value"], 900)
            self.assertEqual(second["processes"][0]["cpu_percent"]["value"], 20)
            self.assertEqual(second["metrics"]["ram_total_bytes"]["value"], 8192)
            self.assertIsNone(second["metrics"]["ram_installed_bytes"]["value"])
            self.assertEqual(set(backend.mounts), {"fixed-fixture"})
            self.assertEqual(second["source"], "local Windows")
            for key in ("gpu_percent", "vram_used_bytes", "temperature_c", "disk_active_percent", "battery_percent", "responsiveness_ms"):
                self.assertIsNone(second["metrics"][key]["value"])
                self.assertTrue(second["metrics"][key]["reason"])

    def test_process_pid_reuse_and_counter_reset_require_warmup(self):
        clock, backend = Clock(), Backend()
        collector = WindowsCollector(backend, authorized=True, enabled=True, clock=clock)
        collector.collect()
        clock.value = 5
        backend.process.generation = 2
        backend.process.value = 2
        backend.value = 10
        data = collector.collect()
        self.assertIsNone(data["processes"][0]["cpu_percent"])
        clock.value = 10
        backend.value = 0
        self.assertIsNone(collector.collect()["disk_read_bps"])

    def test_backend_failures_and_process_cap(self):
        class Broken(Backend):
            def cpu_freq(self): raise PermissionError("private")
            def virtual_memory(self): raise OSError("private")
            def process_iter(self): return iter([self.process] * 1000)
        with forbid_network_and_spawn():
            backend = Broken()
            collector = WindowsCollector(backend, authorized=True, enabled=True, clock=lambda: 0)
            data = collector.collect()
            self.assertEqual(len(data["processes"]), 500)
            self.assertNotIn("ram_used_bytes", data)
            self.assertNotIn("cpu_frequency_mhz", data)
            self.assertLessEqual(len(collector.process_previous), 500)
