"""v1.1.24 (D124): browser tests draw on the real GPU; SwiftShader only as a fallback.

browser_support selects the renderer once per process: JARVIS_TEST_RENDERER=auto|gpu|cpu (default
auto). That one selection runs up to two WebGL probes: auto probes with the hardware flags (D3D11) and
reads the renderer string; a software renderer (SwiftShader, Microsoft Basic Render Driver, llvmpipe)
means no hardware GPU is visible, so a second probe runs with the CPU flags (SwiftShader) and those are
used instead. Every Edge run carries the selected flags and records the selected renderer
(renderer_selected; the selection's probe result, not a per-run measurement). Tests never pass
renderer flags themselves.
"""
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import browser_support as bs  # noqa: E402
from engine_support import remove_fixture  # noqa: E402
from test_a109_sphere_browser import EDGE  # noqa: E402

QUADRO = "ANGLE (NVIDIA, NVIDIA Quadro RTX 5000 (0x00001EB0) Direct3D11 vs_5_0 ps_5_0, D3D11)"
UHD = "ANGLE (Intel, Intel(R) UHD Graphics 770 (0x00004680) Direct3D11 vs_5_0 ps_5_0, D3D11)"
SWIFT = "ANGLE (Google, Vulkan 1.3.0 (SwiftShader Device (Subzero) (0x0000C0DE)), SwiftShader driver)"
WARP = "ANGLE (Microsoft, Microsoft Basic Render Driver (0x0000008C) Direct3D11 vs_5_0 ps_5_0, D3D11)"
LLVM = "llvmpipe (LLVM 15.0.7, 256 bits)"
RENDERER_FLAGS = re.compile(r"--(use-angle|use-gl|disable-gpu|enable-unsafe-swiftshader|enable-gpu)\b")


class Probe:
    """Answers like the real probe: the renderer string Edge reports for the given flags."""

    def __init__(self, answers):
        self.answers, self.calls = answers, []

    def __call__(self, flags):
        self.calls.append(list(flags))
        return self.answers.get(tuple(flags))


class Classify(unittest.TestCase):
    def test_hardware_gpus_count_as_hardware(self):
        for name in (QUADRO, UHD):
            self.assertTrue(bs.is_hardware(name), name)

    def test_software_renderers_do_not(self):
        for name in (SWIFT, WARP, LLVM, "", None):
            self.assertFalse(bs.is_hardware(name), name)


class Choose(unittest.TestCase):
    def test_auto_with_a_hardware_gpu_uses_the_gpu(self):
        probe = Probe({tuple(bs.GPU_FLAGS): QUADRO})
        got = bs.choose_renderer("auto", probe)
        self.assertEqual((got.flags, got.renderer, got.fallback), (bs.GPU_FLAGS, QUADRO, False))
        self.assertEqual(probe.calls, [bs.GPU_FLAGS])

    def test_auto_without_a_hardware_gpu_falls_back_to_swiftshader(self):
        probe = Probe({tuple(bs.GPU_FLAGS): WARP, tuple(bs.CPU_FLAGS): SWIFT})
        got = bs.choose_renderer("auto", probe)
        self.assertEqual((got.flags, got.renderer, got.fallback), (bs.CPU_FLAGS, SWIFT, True))
        self.assertIn("Basic Render Driver", got.reason)
        self.assertEqual(probe.calls, [bs.GPU_FLAGS, bs.CPU_FLAGS])  # one selection, two probes (audit LOW-1)

    def test_auto_when_the_probe_gets_nothing_falls_back(self):
        got = bs.choose_renderer("auto", Probe({}))
        self.assertEqual((got.flags, got.fallback), (bs.CPU_FLAGS, True))
        self.assertIn("no renderer", got.reason)

    def test_forced_gpu_and_cpu(self):
        gpu = bs.choose_renderer("gpu", Probe({tuple(bs.GPU_FLAGS): WARP}))
        self.assertEqual((gpu.flags, gpu.renderer, gpu.fallback), (bs.GPU_FLAGS, WARP, False))
        cpu = bs.choose_renderer("cpu", Probe({tuple(bs.CPU_FLAGS): SWIFT}))
        self.assertEqual((cpu.flags, cpu.renderer, cpu.fallback), (bs.CPU_FLAGS, SWIFT, False))

    def test_the_flags_are_the_hardware_and_swiftshader_paths(self):
        self.assertEqual(bs.GPU_FLAGS, ["--use-angle=d3d11"])
        self.assertEqual(bs.CPU_FLAGS, ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])

    def test_an_unknown_mode_is_refused(self):
        with self.assertRaises(ValueError):
            bs.choose_renderer("fast", Probe({}))

    def test_the_mode_comes_from_the_environment_default_auto(self):
        old = os.environ.pop(bs.RENDERER_ENV, None)
        try:
            self.assertEqual(bs.renderer_mode(), "auto")
            os.environ[bs.RENDERER_ENV] = " CPU "
            self.assertEqual(bs.renderer_mode(), "cpu")
        finally:
            os.environ.pop(bs.RENDERER_ENV, None)
            if old is not None:
                os.environ[bs.RENDERER_ENV] = old

    def test_the_renderer_is_selected_once_per_process(self):
        probe = Probe({tuple(bs.GPU_FLAGS): QUADRO})
        saved = bs._renderer
        bs._renderer = None
        try:
            first = bs.renderer(probe)
            self.assertIs(bs.renderer(probe), first)
            self.assertEqual(len(probe.calls), 1)
        finally:
            bs._renderer = saved


class Command(unittest.TestCase):
    def setUp(self):
        self.choice = bs.Renderer("auto", list(bs.GPU_FLAGS), QUADRO, False, "hardware GPU")

    def test_the_flags_go_right_after_the_executable(self):
        got = bs.edge_command(["edge.exe", "--headless=new", "--dump-dom", "http://x/"], self.choice)
        self.assertEqual(got, ["edge.exe"] + bs.GPU_FLAGS + ["--headless=new", "--dump-dom", "http://x/"])

    def test_a_test_passing_its_own_renderer_flag_is_refused(self):
        for flag in ("--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--disable-gpu", "--use-gl=angle"):
            with self.assertRaises(ValueError, msg=flag):
                bs.edge_command(["edge.exe", flag, "http://x/"], self.choice)

    def test_the_run_record_names_the_renderer(self):
        folder = tempfile.mkdtemp(prefix="jx-v1124-")
        old = os.environ.get(bs.DIAG_ENV)
        os.environ[bs.DIAG_ENV] = folder
        try:
            run = bs.EdgeRun("x", [], 0, "", "", 1.5, None, renderer=self.choice)
            bs._record_time(run)
            with open(os.path.join(folder, "edge-times.jsonl"), encoding="utf-8") as f:
                row = json.loads(f.readline())
            self.assertEqual((row["renderer_selected"], row["renderer_flags"], row["fallback"]),
                             (QUADRO, bs.GPU_FLAGS, False))
            self.assertNotIn("renderer", row)
            self.assertIn("renderer selected: %s" % QUADRO, bs.report(run, "m"))
            self.assertIn("renderer_selected=%s" % QUADRO, bs.run_line(run))
            self.assertNotIn(" renderer=", bs.run_line(run))
        finally:
            if old is None:
                os.environ.pop(bs.DIAG_ENV, None)
            else:
                os.environ[bs.DIAG_ENV] = old
            remove_fixture(folder)


class NoTestPicksItsOwnRenderer(unittest.TestCase):
    def test_no_browser_test_passes_renderer_flags(self):
        here = Path(__file__).resolve().parent
        offenders = []
        for path in sorted(here.glob("*.py")):
            if path.name in ("browser_support.py", Path(__file__).name):
                continue
            for n, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                if RENDERER_FLAGS.search(line):
                    offenders.append("%s:%d" % (path.name, n))
        self.assertEqual(offenders, [], "renderer flags belong to browser_support only")


@unittest.skipUnless(EDGE and os.name == "nt", "Edge is not installed")
class RealProbe(unittest.TestCase):
    def test_the_real_probe_reads_a_renderer_string(self):
        got = bs.probe_renderer(bs.CPU_FLAGS)
        self.assertIn("SwiftShader", got or "", got)
        if os.environ.get("GITHUB_ACTIONS") == "true":
            self.skipTest("GitHub's computer has no graphics card; the software half of this check ran")
        hw = bs.probe_renderer(bs.GPU_FLAGS)
        self.assertTrue(hw, "the hardware-path probe read no renderer")
        print("RENDERER PROBE gpu-flags=%r hardware=%s" % (hw, bs.is_hardware(hw)), flush=True)


if __name__ == "__main__":
    unittest.main()
