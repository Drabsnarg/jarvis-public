"""Read-only, demand-sampled telemetry boundary.

Collectors implement collect() -> a dictionary in this module's schema. Only
explicitly allowlisted numeric metrics and process display fields leave the provider.
The installed dashboard supplies the pinned Windows adapter. Sampling is demand-driven and
serialized; history is bounded and remains in memory rather than growing the database.
"""
import copy
import math
import re
import threading
import time
from collections import deque

KEY = "ui:system-monitor"
DEFAULTS = {"enabled": True, "notifications": False, "refresh_s": 5, "history_limit": 120,
            "cpu_elevated": 85, "memory_elevated": 85, "disk_low_percent": 10,
            "critical": 95, "sustained_s": 180}
BOUNDS = {"refresh_s": (2, 60), "history_limit": (10, 360), "cpu_elevated": (50, 94),
          "memory_elevated": (50, 94), "disk_low_percent": (5, 25), "critical": (95, 100),
          "sustained_s": (60, 900)}
BOOLEAN_SETTINGS = {"enabled", "notifications"}
METRICS = {"cpu_percent": "%", "cpu_frequency_mhz": "MHz", "ram_installed_bytes": "bytes", "ram_total_bytes": "bytes",
           "ram_used_bytes": "bytes", "ram_available_bytes": "bytes", "memory_percent": "%",
           "gpu_percent": "%", "vram_used_bytes": "bytes", "vram_total_bytes": "bytes",
           "disk_total_bytes": "bytes", "disk_free_bytes": "bytes", "disk_active_percent": "%",
           "disk_read_bps": "bytes/s", "disk_write_bps": "bytes/s", "network_upload_bps": "bytes/s",
           "network_download_bps": "bytes/s", "uptime_s": "s", "responsiveness_ms": "ms",
           "temperature_c": "°C", "battery_percent": "%", "process_count": "count"}
DISABLED = "Host monitoring is disabled in Settings; no host telemetry was sampled."
UNAVAILABLE = "The packaged Windows telemetry backend is unavailable; host metrics were not sampled."
REASONS = {"warming": "Unavailable until two valid counter samples are available.",
           "unsupported": "The Windows API is unsupported, unavailable or access was denied.",
           "installed_ram": "Physical module capacity is not exposed by this backend; OS-usable RAM is shown separately.",
           "no_battery": "No supported battery reading is exposed on this computer.",
           "gpu": "GPU and VRAM require a separately qualified hardware-specific adapter.",
           "temperature": "No supported temperature sensor API is provided by this adapter.",
           "disk_activity": "Windows disk active-time percentage is not exposed by this adapter.",
           "responsiveness": "No system responsiveness probe is implemented; sampling time is not a responsiveness measurement."}


def settings(body=None):
    result = dict(DEFAULTS)
    if body is None:
        return result
    if not isinstance(body, dict) or set(body) - (set(BOUNDS) | BOOLEAN_SETTINGS):
        raise ValueError("Unknown monitor setting.")
    for key, value in body.items():
        if key in BOOLEAN_SETTINGS:
            if type(value) is not bool:
                raise ValueError("%s must be true or false." % key)
            result[key] = value
            continue
        lo, hi = BOUNDS[key]
        if type(value) is not int or not lo <= value <= hi:
            raise ValueError("%s must be a whole number from %s to %s." % (key, lo, hi))
        result[key] = value
    return result


def number(value, maximum=None):
    return (type(value) in (float, int) and math.isfinite(value) and value >= 0
            and (maximum is None or value <= maximum))


def metric(raw, unit, reason):
    if number(raw, 100 if unit == "%" else None):
        return {"value": raw, "unit": unit, "reason": ""}
    return {"value": None, "unit": unit, "reason": reason}


class TelemetryProvider:
    """One cache across all views/clients; no background thread or shell/network I/O.

    collector injection is for isolated tests only, never selected through HTTP.
    collect() must be bounded/nonblocking; the provider serializes calls and limits
    frequency, payload rows and retention. History is volatile and local only.
    """
    def __init__(self, collector=None, clock=time.monotonic, wall_clock=time.time):
        self.collector, self.clock, self.wall_clock = collector, clock, wall_clock
        self.lock = threading.Lock()
        self.last_attempt = None
        self.sampled_at = None
        self.latest = None
        self.history = deque(maxlen=360)
        self.error = ""
        self.monitor_enabled = None

    def snapshot(self, config=None):
        config = settings(config)
        with self.lock:
            now = self.clock()
            if not config["enabled"] and self.monitor_enabled is not False:
                self.latest = None
                self.sampled_at = None
                self.last_attempt = None
                self.error = ""
                self.history.clear()
                reset = getattr(self.collector, "reset", None)
                if callable(reset):
                    try:
                        reset()
                    except Exception:
                        pass
            self.monitor_enabled = config["enabled"]
            while len(self.history) > config["history_limit"]:
                self.history.popleft()
            if (config["enabled"] and self.collector is not None
                    and (self.last_attempt is None or now - self.last_attempt >= config["refresh_s"])):
                self.last_attempt = now
                try:
                    raw = self.collector.collect()
                    if not isinstance(raw, dict):
                        raise ValueError("invalid collector response")
                    reason = "The collector does not support or could not read this metric."
                    codes = raw.get("metric_reasons", {})
                    if not isinstance(codes, dict):
                        codes = {}
                    metrics = {k: metric(raw.get(k), u, REASONS.get(codes.get(k), reason) if isinstance(codes.get(k), str) else reason)
                               for k, u in METRICS.items()}
                    cores = raw.get("cores", [])
                    processes = raw.get("processes", [])
                    interfaces = raw.get("interfaces", [])
                    disks = raw.get("disks", [])
                    self.latest = {"metrics": metrics,
                        "cores": [metric(v, "%", reason) for v in cores[:256]] if isinstance(cores, list) else [],
                        "processes": [{"pid": p["pid"], "name": p["name"][:120],
                            "cpu_percent": metric(p.get("cpu_percent"), "%", reason),
                            "memory_bytes": metric(p.get("memory_bytes"), "bytes", reason)}
                            for p in processes[:500] if isinstance(p, dict) and type(p.get("pid")) is int
                            and p["pid"] >= 0 and isinstance(p.get("name"), str)] if isinstance(processes, list) else [],
                        "interfaces": [{"name": p["name"][:120], "status": p["status"]}
                            for p in interfaces[:64] if isinstance(p, dict) and isinstance(p.get("name"), str)
                            and p.get("status") in ("up", "down", "unknown")] if isinstance(interfaces, list) else [],
                        "disks": [{"name": p["name"], "total_bytes": p["total_bytes"], "free_bytes": p["free_bytes"]}
                            for p in disks[:32] if isinstance(p, dict) and isinstance(p.get("name"), str)
                            and re.fullmatch(r"[A-Z]:", p["name"]) and number(p.get("total_bytes"))
                            and number(p.get("free_bytes")) and p["free_bytes"] <= p["total_bytes"]]
                            if isinstance(disks, list) else [],
                        "os": raw.get("os", "Unavailable")[:200] if isinstance(raw.get("os"), str) else "Unavailable"}
                    self.sampled_at = now
                    self.error = ""
                    self.history.append({"at": now, "cpu": metrics["cpu_percent"]["value"],
                                         "memory": metrics["memory_percent"]["value"]})
                    while len(self.history) > config["history_limit"]:
                        self.history.popleft()
                except Exception:
                    # Exception text may contain private paths or collector internals.
                    self.error = "Telemetry provider failed. Last successful data, if any, is retained."
            age = None if self.sampled_at is None else max(0, now - self.sampled_at)
            stale = age is not None and age > max(15, config["refresh_s"] * 3)
            missing_reason = DISABLED if not config["enabled"] else UNAVAILABLE if self.collector is None else "No successful sample."
            data = copy.deepcopy(self.latest or {"metrics": {k: metric(None, u, missing_reason)
                                                           for k, u in METRICS.items()},
                                                "cores": [], "processes": [], "interfaces": [], "disks": [], "os": "Unavailable"})
            source = "local Windows" if getattr(self.collector, "source", None) == "local Windows" else "synthetic fixture"
            state = ("disabled" if not config["enabled"] else "unavailable" if self.collector is None else
                     "stale" if stale else "degraded" if self.error else "current")
            if not config["enabled"]:
                data = {"metrics": {k: metric(None, u, DISABLED) for k, u in METRICS.items()},
                        "cores": [], "processes": [], "interfaces": [], "disks": [], "os": "Unavailable"}
            elif self.collector is None:
                data = {"metrics": {k: metric(None, u, UNAVAILABLE) for k, u in METRICS.items()},
                        "cores": [], "processes": [], "interfaces": [], "disks": [], "os": "Unavailable"}
            data.update(source=source if self.collector is not None and config["enabled"] else state,
                        state=state,
                        reason=DISABLED if not config["enabled"] else UNAVAILABLE if self.collector is None else "Local Windows readings." if source == "local Windows" else "Synthetic collector; these are not host readings.",
                        sampled_at=(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(self.wall_clock() - age)) if age is not None else None),
                        age_s=age, stale=stale, error=self.error, settings=config,
                        history=copy.deepcopy(list(self.history)), explanations=self.explain(config, now, stale))
            return data

    def explain(self, config, now, stale):
        if stale:
            return ["Data is stale. Current computer health cannot be assessed."]
        if not self.latest or self.error:
            return ["Current computer health is unavailable."]
        out = []
        mem = self.latest["metrics"]["memory_percent"]["value"]
        if mem is not None:
            level = "critical" if mem >= config["critical"] else "elevated" if mem >= config["memory_elevated"] else "normal"
            out.append("Memory use is %s. %s" % (level, "The system may begin paging if available memory continues decreasing." if level != "normal" else "Available memory and workload determine remaining capacity."))
        for disk in self.latest.get("disks", [])[:32]:
            total, free = disk["total_bytes"], disk["free_bytes"]
            if total and free / total * 100 <= config["disk_low_percent"]:
                out.append("Disk space on %s is low (%.1f%% free). Open Health → Storage to review the drive." %
                           (disk["name"], free / total * 100))
        if self.latest["metrics"]["memory_percent"]["value"] is None:
            out.append("Memory use is unavailable; check the Windows telemetry permissions and backend status.")
        recent = [p for p in self.history if now - p["at"] <= config["sustained_s"] + config["refresh_s"]]
        sustained = (len(recent) > 1 and now - recent[0]["at"] >= config["sustained_s"]
                     and all(p["cpu"] is not None and p["cpu"] >= config["cpu_elevated"] for p in recent)
                     and all(b["at"] - a["at"] <= config["refresh_s"] * 3 for a, b in zip(recent, recent[1:])))
        if sustained:
            out.append("CPU utilization has remained %s for several minutes." % ("critical" if all(p["cpu"] >= config["critical"] for p in recent) else "elevated"))
        else:
            out.append("CPU samples alone do not establish a fault. A sustained observation window is required.")
        return out


def actionable_warnings(snapshot, health=None):
    """Stable, bounded warning records for the monitor and local browser notifications."""
    if not isinstance(snapshot, dict):
        return []
    timestamp = snapshot.get("sampled_at") or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    config, metrics = snapshot.get("settings", DEFAULTS), snapshot.get("metrics", {})
    out = []

    def warn(key, severity, message, destination="health"):
        out.append({"key": key, "severity": severity, "message": message,
                    "source": "system_monitor", "timestamp": timestamp, "action": destination})

    if snapshot.get("state") == "stale":
        warn("telemetry_stale", "warning", "System telemetry is stale. Refresh the System Monitor and check the dashboard service.")
    if snapshot.get("state") == "degraded":
        warn("telemetry_degraded", "warning", "The latest telemetry refresh failed. Review the dashboard service health.")
    if snapshot.get("state") == "current":
        memory = metrics.get("memory_percent", {}).get("value")
        if memory is not None and memory >= config.get("critical", 95):
            warn("memory_critical", "critical", "Memory use is critical. Close unnecessary applications and review available memory.", "monitor")
        elif memory is not None and memory >= config.get("memory_elevated", 85):
            warn("memory_elevated", "warning", "Memory use is high. Review the System Monitor before starting more work.", "monitor")
        for disk in snapshot.get("disks", [])[:32]:
            total, free = disk.get("total_bytes"), disk.get("free_bytes")
            name = disk.get("name", "")
            if (re.fullmatch(r"[A-Z]:", name) and number(total) and total > 0 and number(free)
                    and free <= total and free / total * 100 <= config.get("disk_low_percent", 10)):
                warn("disk_low_" + name, "warning", "%s has low free space. Open Health → Storage to review the drive." % name, "health")
        if not snapshot.get("disks"):
            total = metrics.get("disk_total_bytes", {}).get("value")
            free = metrics.get("disk_free_bytes", {}).get("value")
            if number(total) and total > 0 and number(free) and free <= total and free / total * 100 <= config.get("disk_low_percent", 10):
                warn("disk_low_aggregate", "warning", "Available disk space is low. Review Storage diagnostics.", "health")
        if any("remained elevated" in str(line).lower() for line in snapshot.get("explanations", [])):
            warn("cpu_sustained", "warning", "CPU load has remained high. Review the System Monitor and pause unnecessary work.", "monitor")
        if health and health.get("state") == "unhealthy":
            failed = [c.get("name") for c in health.get("components", []) if c.get("state") == "unhealthy"]
            if failed:
                warn("jarvis_unhealthy", "critical", "JARVIS components need attention: %s. Open Health for details." %
                     ", ".join(str(n)[:50] for n in failed[:4]), "health")
        elif health and health.get("state") == "unavailable":
            warn("jarvis_health_unavailable", "warning", "JARVIS component health is unavailable. Check the Health screen.", "health")
    return out[:12]
