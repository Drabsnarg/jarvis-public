"""Pinned psutil source, native extension, license and dashboard-tree packaging checks."""
import hashlib
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "20_SRC"))

from jarvis_engine import registry
from jarvis_engine import core
import psutil


class MonitorPackaging(unittest.TestCase):
    def test_pinned_wheel_files_and_license_are_shipped(self):
        extension = ROOT / "20_SRC" / "psutil" / "_psutil_windows.pyd"
        license_file = ROOT / "20_SRC" / "psutil-7.2.2.dist-info" / "LICENSE"
        self.assertEqual(psutil.__version__, "7.2.2")
        self.assertEqual(hashlib.sha256(extension.read_bytes()).hexdigest(),
                         "0035450801bd7d938e9e146c5ec28e619cb5a5f4a18cdc53ac7e9734c7f94f78")
        self.assertEqual(hashlib.sha256(license_file.read_bytes()).hexdigest(),
                         "c7adc4d5d1337a548b967421f1fbe258b93033a0417708fd6f4e38f8ecbceb80")
        lock = (ROOT / "30_SCRIPTS" / "requirements-monitor-win-py312.lock").read_text(encoding="utf-8")
        self.assertRegex(lock, r"(?m)^psutil==7\.2\.2 --hash=sha256:eb7e81434c8d223ec4a219b5fc1c47d0417b12be7ea866e24fb5ad6e84b3d988$")
        self.assertIn("BSD", license_file.read_text(encoding="utf-8"))

    def test_dashboard_registry_pins_native_extension(self):
        reg = registry.load(job_functions=tuple(core.JOB_FUNCTIONS))
        dashboard = reg.entries["dashboard"]
        self.assertIn("psutil", dashboard.packages)
        self.assertIn("psutil/_psutil_windows.pyd", registry.manifest(reg.code_root, dashboard.packages,
                                                                        dashboard.extra_files))
        self.assertIsNone(registry.verify(reg, dashboard))
        self.assertTrue(hasattr(psutil, "cpu_times"))


if __name__ == "__main__":
    unittest.main()
