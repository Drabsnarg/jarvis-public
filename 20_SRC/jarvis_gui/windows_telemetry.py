"""Bounded Windows telemetry adapter and production psutil factory.

Importing this module does not query the host. The production dashboard explicitly constructs
one collector from the dependency pinned into its approved service tree. Sampling remains
demand-driven by authenticated local dashboard requests.
"""
import itertools
import time
import os


class WindowsCollector:
    source = "local Windows"

    def __init__(self, backend, *, authorized=False, enabled=False, clock=time.monotonic,
                 wall_clock=time.time, os_description="Windows"):
        if authorized is not True or enabled is not True:
            raise PermissionError("Local monitoring must be authorized and enabled before attaching a backend.")
        self.api, self.clock, self.wall_clock = backend, clock, wall_clock
        self.os_description = os_description
        self.previous = {}
        self.process_previous = {}
        self.last_sample = None

    def collect(self):
        began = self.clock()
        elapsed = None if self.last_sample is None else began - self.last_sample
        raw = {"os": self.os_description, "metric_reasons": {}, "processes": [], "interfaces": []}
        reasons = raw["metric_reasons"]

        def read(call):
            try:
                return call()
            except Exception:
                return None  # Protected/exited processes and unsupported APIs are ordinary gaps.

        def rate(key, value):
            old = self.previous.get(key)
            if value is not None:
                self.previous[key] = value
            else:
                self.previous.pop(key, None)
            if value is None or old is None or not elapsed or elapsed <= 0 or value < old:
                reasons[key] = "warming" if value is not None else "unsupported"
                return None
            return (value - old) / elapsed

        cores = read(lambda: self.api.cpu_times(percpu=True))
        core_values = []
        if cores is not None:
            for index, times in enumerate(cores[:256]):
                # Windows user/system/idle counters are disjoint. DPC/interrupt are
                # already included in system; never double-count those fields.
                total = times.user + times.system + times.idle
                old = self.previous.get("core:%s" % index)
                self.previous["core:%s" % index] = (total, times.idle)
                delta = total - old[0] if old else 0
                core_values.append(max(0, min(100, 100 * (1 - (times.idle - old[1]) / delta)))
                                   if old and delta > 0 and times.idle >= old[1] else None)
        raw["cores"] = core_values
        if core_values and all(v is not None for v in core_values):
            raw["cpu_percent"] = sum(core_values) / len(core_values)
        else:
            reasons["cpu_percent"] = "warming"
        freq = read(lambda: self.api.cpu_freq())
        if freq is not None and freq.current > 0:
            raw["cpu_frequency_mhz"] = freq.current
        memory = read(lambda: self.api.virtual_memory())
        if memory is not None:
            raw.update(ram_total_bytes=memory.total, ram_used_bytes=memory.used,
                       ram_available_bytes=memory.available, memory_percent=memory.percent)
        # virtual_memory.total is OS-usable RAM, not physical installed module capacity.
        reasons["ram_installed_bytes"] = "installed_ram"
        partitions = read(lambda: self.api.disk_partitions(all=False))
        capacities = []
        raw["disks"] = []
        for part in (partitions or [])[:32]:
            # Do not probe removable/network mounts or enumerate their file contents.
            if "fixed" in part.opts.split(","):
                usage = read(lambda: self.api.disk_usage(part.mountpoint))
                if usage is not None:
                    capacities.append(usage)
                    drive = os.path.splitdrive(str(part.mountpoint))[0].upper()
                    if len(drive) == 2 and drive[1] == ":":
                        raw["disks"].append({"name": drive, "total_bytes": usage.total, "free_bytes": usage.free})
        if capacities:
            raw["disk_total_bytes"] = sum(d.total for d in capacities)
            raw["disk_free_bytes"] = sum(d.free for d in capacities)
        disk = read(lambda: self.api.disk_io_counters())
        for name in ("read", "write"):
            key = "disk_%s_bps" % name
            raw[key] = rate(key, getattr(disk, name + "_bytes", None))
        network = read(lambda: self.api.net_io_counters())
        for name, field in (("upload", "bytes_sent"), ("download", "bytes_recv")):
            key = "network_%s_bps" % name
            raw[key] = rate(key, getattr(network, field, None))
        interfaces = read(lambda: self.api.net_if_stats())
        raw["interfaces"] = [{"name": name, "status": "up" if stats.isup else "down"}
                             for name, stats in itertools.islice((interfaces or {}).items(), 64)]
        boot = read(lambda: self.api.boot_time())
        if boot is not None:
            raw["uptime_s"] = max(0, self.wall_clock() - boot)
        battery = read(lambda: self.api.sensors_battery())
        if battery is not None:
            raw["battery_percent"] = battery.percent
        reasons["battery_percent"] = "no_battery"
        reasons["gpu_percent"] = reasons["vram_used_bytes"] = reasons["vram_total_bytes"] = "gpu"
        reasons["temperature_c"] = "temperature"
        reasons["disk_active_percent"] = "disk_activity"
        reasons["responsiveness_ms"] = "responsiveness"
        pids = read(lambda: self.api.pids())
        if pids is not None:
            raw["process_count"] = len(pids)
        # One short bounded process pass per demand sample. No cmdline/exe/cwd/user fields.
        next_previous = {}
        process_iterator = read(lambda: self.api.process_iter())
        if process_iterator is not None:
            try:
                for process in itertools.islice(process_iterator, 500):
                    if self.clock() - began >= .15:
                        break
                    def process_row():
                        identity = (process.pid, process.create_time())
                        cpu = process.cpu_times()
                        total = cpu.user + cpu.system
                        old = self.process_previous.get(identity)
                        next_previous[identity] = (total, began)
                        percent = None
                        if old and began > old[1] and total >= old[0] and core_values:
                            percent = min(100, (total - old[0]) / (began - old[1]) / len(core_values) * 100)
                        return {"pid": process.pid, "name": process.name(), "cpu_percent": percent,
                                "memory_bytes": process.memory_info().rss}
                    row = read(process_row)
                    if row is not None:
                        raw["processes"].append(row)
            except Exception:
                pass
        self.process_previous = next_previous
        self.last_sample = began
        return raw

    def reset(self):
        """Forget counter baselines after monitoring is disabled; next rates warm up honestly."""
        self.previous.clear()
        self.process_previous.clear()
        self.last_sample = None


def production_collector():
    """Build the installed collector from the packaged psutil module, or return unavailable.

    The supervisor's isolated importer adds only registry-approved package trees, including the
    pinned psutil extension. This fallback remains useful for non-Windows development runs.
    """
    if os.name != "nt":
        return None
    try:
        import psutil
        return WindowsCollector(psutil, authorized=True, enabled=True, os_description="Windows")
    except Exception:
        # Do not put exception text, paths, or backend details in the local API.
        return None
