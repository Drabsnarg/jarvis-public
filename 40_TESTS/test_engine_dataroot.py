"""Data-root guard (audit O2, constraint 10, design section 3).

Volume answers are injected (engine_support.FakeVolumes); junctions are real but only inside temp
folders. One read-only test asks the real resolver about T: and checks the refusal happens before
anything is created. Nothing is ever written to T: by these tests.
"""
import ctypes
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import AITOOLS_VOL, C_VOL, FakeVolumes, temp_home  # noqa: E402
from jarvis_engine import dataroot  # noqa: E402
from jarvis_engine.dataroot import DataRootRefused, Volume  # noqa: E402


def junction(link, target):
    cp = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], capture_output=True)
    if cp.returncode != 0:
        raise unittest.SkipTest("could not create a junction: %r" % cp.stderr.decode(errors="replace"))


class Refusals(unittest.TestCase):
    def refused(self, home, base, resolver, category):
        existed = isinstance(home, str) and bool(home.strip()) and os.path.lexists(home)
        with self.assertRaises(DataRootRefused) as cm:
            dataroot.check(home, base, resolver)
        self.assertEqual(cm.exception.category, category, str(cm.exception))
        if isinstance(home, str) and home.strip() and not home.startswith("\\\\"):
            self.assertEqual(os.path.lexists(home), existed, "a refusal must create nothing")

    def test_safe_home_passes_and_creates_nothing(self):
        with temp_home() as (base, home, vols):
            self.assertEqual(dataroot.check(home, base, vols), os.path.normpath(home))
            self.assertFalse(os.path.exists(home))
            self.assertEqual(dataroot.check(base, base, vols), os.path.normpath(base))  # the base itself

    def test_unset_and_bad_shapes(self):
        with temp_home() as (base, home, vols):
            for value, cat in (("", "unset"), ("   ", "unset"), (None, "unset"),
                               (r"\\server\share\jarvis", "unc_or_device"), (r"\\?\C:\Jarvis", "unc_or_device"),
                               (r"\\.\C:\Jarvis", "unc_or_device"), ("Jarvis\\home", "not_absolute"),
                               ("C:Jarvis", "not_absolute"), (base + r"\..\x", "dotdot"),
                               (base + r"\a\..\..\x", "dotdot"), (base + r"\h:stream", "stream")):
                with self.subTest(value=value):
                    self.refused(value, base, vols, cat)

    def test_outside_the_base(self):
        with temp_home() as (base, home, vols):
            for value in (r"C:\Windows\Temp\jarvis", os.path.dirname(base), base + "x", r"D:\Jarvis"):
                with self.subTest(value=value):
                    self.refused(value, base, vols, "outside_base")

    def test_aitools_volume_under_any_letter_or_mount(self):
        with temp_home() as (base, home, vols):
            for vol in (AITOOLS_VOL,  # the same GUID and serial, so the letter does not matter
                        Volume(guid=AITOOLS_VOL.guid.upper(), serial=AITOOLS_VOL.serial, label="renamed"),
                        Volume(guid="\\\\?\\Volume{ffffffff-0000-0000-0000-000000000000}\\", serial=1,
                               label="AITOOLS")):
                with self.subTest(vol=vol):
                    self.refused(home, base, FakeVolumes(volume_fn=lambda p, v=vol: v), "aitools_volume")
            # the real AITOOLS path itself, with its answers injected: refused by volume, not by letter
            fake_t = FakeVolumes(volume_fn=lambda p: AITOOLS_VOL)
            self.refused(r"T:\010_AITOOLS\x", r"T:\010_AITOOLS", fake_t, "aitools_volume")
            self.refused(r"Q:\Jarvis\home", r"Q:\Jarvis", fake_t, "aitools_volume")

    def test_partial_match_is_ambiguous(self):
        with temp_home() as (base, home, vols):
            same_serial = Volume(guid="\\\\?\\Volume{12345678-0000-0000-0000-000000000000}\\",
                                 serial=AITOOLS_VOL.serial, label="Windows")
            same_guid = Volume(guid=AITOOLS_VOL.guid, serial=99, label="Windows")
            for vol in (same_serial, same_guid):
                with self.subTest(vol=vol):
                    self.refused(home, base, FakeVolumes(volume_fn=lambda p, v=vol: v), "volume_ambiguous")

    def test_unknown_volume_or_unreadable_list(self):
        with temp_home() as (base, home, vols):
            for vol in (None, Volume(guid=None, serial=1, label="x"), Volume(guid="g", serial=None, label="x")):
                with self.subTest(vol=vol):
                    self.refused(home, base, FakeVolumes(volume_fn=lambda p, v=vol: v), "volume_unknown")
            self.refused(home, base, FakeVolumes(aitools=None), "volume_list_unreadable")

    def test_base_and_home_on_different_volumes(self):
        with temp_home() as (base, home, vols):
            os.mkdir(home)
            other = Volume(guid="\\\\?\\Volume{0000000d-0000-0000-0000-000000000000}\\", serial=0x0D, label="Data")
            res = FakeVolumes(volume_fn=lambda p: other if os.path.normcase(p) == os.path.normcase(home) else C_VOL)
            self.refused(home, base, res, "volume_ambiguous")

    def test_redirected_through_a_junction(self):
        with temp_home() as (base, home, vols):
            target = os.path.join(base, "elsewhere")
            os.mkdir(target)
            link = os.path.join(base, "link")
            junction(link, target)
            try:
                self.refused(os.path.join(link, "home"), base, vols, "redirected")
                self.refused(link, base, vols, "redirected")
                with self.assertRaises(DataRootRefused):
                    dataroot.ensure_dir(os.path.join(link, "home"), "data", base, vols)
                self.assertEqual(os.listdir(target), [])  # nothing was created through the link
            finally:
                os.rmdir(link)  # removes the junction only

    def test_each_redirect_layer_alone(self):
        """The link check and the real-path check each refuse a junction without the other."""
        class NoRealpath(FakeVolumes):
            def realpath(self, path):
                return self.longpath(path)  # as if the real path did not see the link (short names expanded)

        class NoLinkSeen(FakeVolumes):
            def lstat(self, path):
                st = os.stat(path)  # follows the junction, so the link itself is not seen
                return st

        with temp_home() as (base, home, vols):
            target = os.path.join(base, "elsewhere")
            os.mkdir(target)
            link = os.path.join(base, "link")
            junction(link, target)
            try:
                for res in (NoRealpath(), NoLinkSeen()):
                    with self.subTest(layer=type(res).__name__):
                        self.refused(os.path.join(link, "home"), base, res, "redirected")
            finally:
                os.rmdir(link)

    def test_the_base_itself_redirected(self):
        with tempfile.TemporaryDirectory() as d:
            target = os.path.join(d, "real")
            os.mkdir(target)
            base = os.path.join(d, "base")
            junction(base, target)
            try:
                self.refused(os.path.join(base, "home"), base, FakeVolumes(), "redirected")
            finally:
                os.rmdir(base)

    def test_a_file_in_the_way(self):
        with temp_home() as (base, home, vols):
            Path(home).write_text("x")
            self.refused(os.path.join(home, "data"), base, vols, "not_a_folder")

    def test_no_override_exists(self):
        """Constraint 10: there is no flag, setting or approval parameter that skips a refusal."""
        import inspect
        for fn in (dataroot.check, dataroot.ensure_dir):
            params = set(inspect.signature(fn).parameters)
            self.assertLessEqual(params, {"home", "sub", "allowed_base", "resolver"}, fn.__name__)


class EnsureDir(unittest.TestCase):
    def test_creates_only_after_the_check(self):
        with temp_home() as (base, home, vols):
            out = dataroot.ensure_dir(home, "data", base, vols)
            self.assertTrue(os.path.isdir(out))
            self.assertEqual(out, os.path.join(home, "data"))
            self.assertEqual(dataroot.ensure_dir(home, "data", base, vols), out)  # idempotent

    def test_refusal_creates_nothing(self):
        with temp_home() as (base, home, vols):
            with self.assertRaises(DataRootRefused):
                dataroot.ensure_dir(home, "data", base, FakeVolumes(volume_fn=lambda p: AITOOLS_VOL))
            self.assertFalse(os.path.exists(home))
            for bad in ("..", "a/b", "a\\b", "", "x" * 40):
                with self.subTest(bad=bad), self.assertRaises(DataRootRefused):
                    dataroot.ensure_dir(home, bad, base, vols)
            self.assertFalse(os.path.exists(home))

    def test_two_processes_creating_it_at_once(self):
        """Step 3: the core and the CLI may open a fresh data root at the same moment. If the folder
        appears between the existence check and mkdir, that is fine when it is a plain folder, and
        still refused when it is a junction."""
        real_mkdir = os.mkdir
        for planted in ("folder", "junction"):
            with self.subTest(planted=planted), temp_home() as (base, home, vols):
                outside = os.path.join(base, "outside")
                os.mkdir(outside)

                def racing_mkdir(path, *a, **kw):
                    if os.path.normcase(path) == os.path.normcase(home):
                        if planted == "folder":
                            real_mkdir(path)
                        else:
                            junction(path, outside)
                        raise FileExistsError(183, "Cannot create a file when that file already exists", path)
                    return real_mkdir(path, *a, **kw)

                with mock.patch.object(dataroot.os, "mkdir", racing_mkdir):
                    if planted == "folder":
                        self.assertEqual(dataroot.ensure_dir(home, "data", base, vols), os.path.join(home, "data"))
                    else:
                        with self.assertRaises(DataRootRefused) as cm:
                            dataroot.ensure_dir(home, "data", base, vols)
                        self.assertEqual(cm.exception.category, "redirected")
                        self.assertEqual(os.listdir(outside), [])
                if planted == "junction":
                    os.rmdir(home)

    def test_env_has_no_default(self):
        self.assertEqual(dataroot.home_from_env({}), "")
        with self.assertRaises(DataRootRefused) as cm:
            dataroot.check(dataroot.home_from_env({}))
        self.assertEqual(cm.exception.category, "unset")


class FakeKernel:
    """Stands in for kernel32's volume enumeration (audit S2-3): hands out `volumes` in order, then
    ends FindNextVolumeW with `end_error` (18 = ERROR_NO_MORE_FILES is the normal end), or fails
    with `fail_error` after `fail_after` volumes. Nothing real is asked."""

    def __init__(self, volumes, end_error=18, fail_after=None, fail_error=5):
        self.volumes, self.end_error = list(volumes), end_error
        self.fail_after, self.fail_error = fail_after, fail_error
        self.i, self.closed = 0, 0

    def FindFirstVolumeW(self, buf, n):
        buf.value, self.i = self.volumes[0], 1
        return 77

    def FindNextVolumeW(self, h, buf, n):
        if self.fail_after is not None and self.i >= self.fail_after:
            ctypes.set_last_error(self.fail_error)
            return 0
        if self.i < len(self.volumes):
            buf.value = self.volumes[self.i]
            self.i += 1
            return 1
        ctypes.set_last_error(self.end_error)
        return 0

    def FindVolumeClose(self, h):
        self.closed += 1
        return 1


VOL_C = "\\\\?\\Volume{0000000c-0000-0000-0000-000000000000}\\"
VOL_T = "\\\\?\\Volume{000000a1-0000-0000-0000-000000000000}\\"
VOL_X = "\\\\?\\Volume{000000ee-0000-0000-0000-000000000000}\\"


class ScriptedVolumes(dataroot.WindowsVolumes):
    """The real enumeration code over a FakeKernel; _info answers from `infos` (None = unreadable).
    The data root's own volume and path answers are fixed, so only the enumeration is under test."""

    def __init__(self, kernel, infos):
        super().__init__()
        self._k32 = kernel
        self.infos = infos

    def _info(self, root):
        return self.infos.get(root)

    def volume_of(self, path):
        return C_VOL

    def longpath(self, path):
        return dataroot.WindowsVolumes().longpath(path)


class Enumeration(unittest.TestCase):
    """S2-3: only a normal end of the volume list (ERROR_NO_MORE_FILES) yields a usable list. Any
    other error, or any volume whose details cannot be read, refuses the data root with a reason."""

    INFOS = {VOL_C: ("Windows", 0x0C0C), VOL_X: ("Data", 0xEE), VOL_T: ("AITOOLS", 0xA1A1)}

    def test_normal_completion_gives_the_aitools_list(self):
        k = FakeKernel([VOL_C, VOL_X, VOL_T])
        got = ScriptedVolumes(k, self.INFOS).aitools_volumes()
        self.assertEqual(got, [Volume(guid=VOL_T, serial=0xA1A1, label="AITOOLS")])
        self.assertEqual(k.closed, 1)
        with temp_home() as (base, home, vols):  # and the data root passes with it
            self.assertEqual(dataroot.check(home, base, ScriptedVolumes(FakeKernel([VOL_C, VOL_T]), self.INFOS)),
                             os.path.normpath(home))

    def assert_refused(self, kernel, infos, *words):
        with temp_home() as (base, home, vols):
            with self.assertRaises(DataRootRefused) as cm:
                dataroot.check(home, base, ScriptedVolumes(kernel, infos))
            self.assertEqual(cm.exception.category, "volume_list_unreadable", str(cm.exception))
            for w in words:
                self.assertIn(w, str(cm.exception))
            self.assertFalse(os.path.exists(home))
        self.assertEqual(kernel.closed, 1)

    def test_error_5_mid_enumeration_fails_closed(self):
        # the audit's case: access denied after the first volume, before AITOOLS was seen
        self.assert_refused(FakeKernel([VOL_C, VOL_T], fail_after=1, fail_error=5), self.INFOS, "error 5")

    def test_any_other_ending_error_fails_closed(self):
        self.assert_refused(FakeKernel([VOL_C, VOL_T], end_error=21), self.INFOS, "error 21")

    def test_unreadable_volume_details_fail_closed(self):
        infos = dict(self.INFOS)
        infos[VOL_X] = None  # GetVolumeInformationW failed for this one
        self.assert_refused(FakeKernel([VOL_C, VOL_X, VOL_T]), infos, VOL_X)
        infos = dict(self.INFOS)
        infos[VOL_T] = None
        self.assert_refused(FakeKernel([VOL_C, VOL_T]), infos, VOL_T)


@unittest.skipUnless(os.name == "nt", "Windows volume APIs")
class RealResolverReadOnly(unittest.TestCase):
    """Read-only questions to Windows. The refusal of T: happens in check(), which creates nothing."""

    def test_real_answers(self):
        r = dataroot.WindowsVolumes()
        tmp = tempfile.gettempdir()
        cvol = r.volume_of(tmp)
        self.assertIsNotNone(cvol)
        self.assertNotEqual(cvol.label, "AITOOLS")
        ait = r.aitools_volumes()
        self.assertIsNotNone(ait)
        if not os.path.isdir("T:\\") or dataroot.WindowsVolumes().volume_of("T:\\") is None:
            self.skipTest("T: not present here")
        tvol = r.volume_of("T:\\")
        if tvol.label != "AITOOLS":
            self.skipTest("T: is not the AITOOLS volume here")
        self.assertIn(tvol.guid.lower(), [a.guid.lower() for a in ait])
        target = r"T:\010_AITOOLS\JARVIS-ENGINE\jx-must-not-exist"
        with self.assertRaises(DataRootRefused) as cm:
            dataroot.check(target, r"T:\010_AITOOLS\JARVIS-ENGINE", r)
        self.assertEqual(cm.exception.category, "aitools_volume")
        self.assertFalse(os.path.exists(target))
        with self.assertRaises(DataRootRefused) as cm:
            dataroot.check(target)  # the real allowed base is on C:, so T: is outside it anyway
        self.assertEqual(cm.exception.category, "outside_base")

    def test_real_resolver_accepts_a_temp_root(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(dataroot.check(os.path.join(d, "home"), d), os.path.join(d, "home"))


if __name__ == "__main__":
    unittest.main()
