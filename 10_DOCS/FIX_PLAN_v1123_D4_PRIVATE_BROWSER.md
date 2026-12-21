# Fix plan: v1.1.23 Apply stopped at D4 (one browser test), 2026-11-20

Written by Claude Code (builder) under D123 after the ONE `-Apply` of v1.1.23 stopped. Labels: CONFIRMED (run and
seen), UNVERIFIED, HYPOTHESIS. Nothing here has been done yet except the reads and runs named as CONFIRMED.

## What happened (CONFIRMED)
- `RELEASE_v1123_STEP10.ps1 -Apply`, once, 08:11-08:49 EST: `DEPLOY FAILED (D4 tests)`, INSTALLED NO, STARTED NO,
  HEALTHY NO, exit 1 (`70_LOGS/v1123_apply.txt`, `C:\Jarvis\logs\install_20261120-084958.txt`).
- D4: `Ran 2375 tests`, `FAILED (failures=1, skipped=18)` (`70_LOGS/v1123_d4_release_tests.txt`). The one failure:
  `test_private_access_browser.PrivateBrowser.test_navigation_monitor_chat_logout_and_narrow_view`, probe result
  `'error': 'TypeError: Failed to fetch'`; the test's proxy got `RemoteDisconnected` from the fixture backend.
- D4 failed before promote, so nothing switched: live is still v1.1.22 / `e3ca75b`, VERIFIED, manifest `5B8C637E...4E2D`,
  `ok 46`, healthz 200, doctor "nothing wrong", 0 `.pyc`; no `pre-v1.1.23` database backup was made
  (`70_LOGS/v1123_after_failed_apply.txt`). No rollback is needed or was run.
- Left on disk (kept, not deleted; removing it needs CJ): `C:\Jarvis\releases\.staging-v1.1.23` (5,436 files, 0 reparse
  points) and `C:\Jarvis\scratch\u4-v1.1.23-20261120-081116`. The staging folder blocks a second Apply of the same tag.
- During D4 the LIVE v1.1.22 dashboard missed 5 of 75 healthz polls (5 s timeout) and the core heartbeat age reached
  135 s (`70_LOGS/v1123_d4_healthz_poll.txt`). For v1.1.22's D4 it was 52/52 and 15.9 s. WATCH LIST 8 recurrence.
- CJ's rule, the failed test alone on a fresh clone of the tag commit `e893129`: set 1 = 2 of 3 (run 1 failed, started
  one minute after D4 ended); set 2 on an idle machine = **0 of 3**, each run 129-141 s (`70_LOGS/v1123_gate_g.txt`,
  `v1123_gate_g2.txt`). This is a real failure, not a one-off.
- The same fixture backend WITHOUT Edge answers every route the probe uses in 0.04-0.16 s
  (`70_LOGS/v1123_diag_private.txt`).
- Two other Edge tests alone PASS but slowly: `test_every_node_double_click_and_shared_monitor` 185 s (10-12 s in the
  v1.1.20 gate G, 2026-11-16), `test_a109_sphere_browser` 7 tests 256 s (`70_LOGS/v1123_diag_browser_others.txt`).
- Headless Edge itself starts and renders a WebGL page in under 1 s with and without `--disable-gpu`. CPU idle (3%).
  Edge 157.0.4341.60, unchanged since 2026-11-14. The full suite passed on 2026-11-18 (run 2, this test included).

## What changed since the clean run (CONFIRMED)
The graphics card: Quadro RTX 5000 + driver 621.24 installed 2026-11-19 ~22:07 (System log). No code change
(`git diff 6dd3392 e893129 -- 20_SRC 30_SCRIPTS 40_TESTS` empty).

## Cause
HYPOTHESIS (not proven): since the card/driver change, headless Edge on the full dashboard page (three.js sphere with
`--use-angle=swiftshader`, virtual time budget) runs about 15x slower, and the private-access probe's fetches outlive the
proxy/backend window, so a request is cut (`Failed to fetch`). The live dashboard stalls under D4 load point the same
way but are not shown to share the cause.

## Plan (smallest first; no code change unless step 3 needs it)
1. **Diagnose the environment, no code change** (builder, needs nothing from CJ): time Edge on the real dashboard page
   (same flags as the test) with and without the GPU process, read `edge://gpu` in headless, check Windows
   "Hardware-accelerated GPU scheduling" and the NVIDIA control-panel settings for msedge.exe, and compare the
   test durations. Settles it: the 3 browser tests back near their 2026-11-16 times.
2. **If an environment setting restores normal speed:** gate G again (the failed test alone 3 of 3 on a fresh clone of
   `e893129`, plus `every_node` 3 of 3), live health after. Then **CJ amendment (D115-A1 pattern)**: remove ONLY
   `C:\Jarvis\releases\.staging-v1.1.23` after a reparse-point check, and ONE more `RELEASE_v1123_STEP10.ps1 -Apply` of
   the same tag v1.1.23 (the tag, audit and pins stay valid; its D4 is the full run). D4 fails again -> STOP, no third
   Apply.
3. **If not:** a code fix (the test's proxy timeouts/retry, or the dashboard behaviour under slow clients) becomes
   v1.1.24 (test-first, full suite, new READY audit, new tag), and v1.1.23 is skipped.
4. After any install: the step 11 / 11b checks, the GPU step 4 default switch (qwen3:14b, see below) and the live checks
   from the D123 prompt, then ACCEPTED.

## Step 1 results (D123-A1, 2026-11-20 11:00-11:20 EST, read-only; no setting changed)
| Check | Finding | Label | Log (70_LOGS) |
|---|---|---|---|
| CPU clock under sustained load (failed test running, 2 s samples) | i7-12700K at 106-132% of base (turbo), "% of max frequency" 95, machine busy 12-47%: **not throttling** | CONFIRMED | `v1123_machine_probe.txt` |
| Firmware speed-limit events (Kernel-Processor-Power 37) | E-cores 16-19 at each boot, about 4/day since 2026-10-21: routine, **not new** | CONFIRMED | `v1123_machine_fwlimit.txt` |
| CPU temperature | Windows exposes only the ACPI board zone (flat 27.9 C); core temperature not readable without admin/vendor tools | UNVERIFIED | `v1123_machine_probe.txt` |
| Power plan | High performance, min and max processor state 100% (AC) | CONFIRMED | `v1123_machine_probe.txt` |
| RAM vs rated | 4 x 16 GB G.Skill **F4-4000C18** (rated DDR4-4000 with XMP) running at **2666** (JEDEC): **XMP is off**. No earlier record of the speed, so whether the rebuild turned it off is unknown. BIOS: ASUS TUF GAMING Z690-PLUS WIFI D4, version 1720 (2022-08-11); 5 boots 21:35-21:51 on 11-19 | CONFIRMED (XMP off); before-state UNVERIFIED | `v1123_machine_probe.txt`, `v1123_machine_fwlimit.txt` |
| Memory integrity (HVCI/VBS) | running; its setting last written 2025-07-21: **not changed by the rebuild** | CONFIRMED | `v1123_machine_vbs.txt`, `v1123_machine_regtimes.txt` |
| Where the time goes | Edge **GPU process (SwiftShader) ~420 CPU-s** in one 143 s run; renderer ~5 s | CONFIRMED | `v1123_edge_cpu_breakdown.txt` |
| SwiftShader raw speed | WebGL renderer with the test flags = SwiftShader (Vulkan, Subzero), 1,691 clear+readback/s; pixel ratio 1, DPI 96 | CONFIRMED | `v1123_edge_renderer.txt` |
| Implicit Vulkan layers | Steam, Epic, Overwolf (all pre-swap, none NVIDIA); test with all implicit layers disabled for the process: still failed (117 s) -> **ruled out** | CONFIRMED | `v1123_vulkan_layers.txt`, `v1123_ab_vulkan_layers.txt` |
| Display adapters | Intel UHD 770 iGPU now listed beside the Quadro (iGPU enabled) | CONFIRMED (effect on SwiftShader HYPOTHESIS, unlikely) | `v1123_machine_probe.txt` |
| Windows/driver settings changed | **none** (so nothing to reverse) | CONFIRMED | this table |

Reading: the CPU is not throttling and no Windows setting was found that explains a ~15x slower SwiftShader page. XMP off
(2666 vs 4000) slows memory-bound software rendering, but probably not 15x (HYPOTHESIS). The BIOS may have been reset
during the rebuild; other reset BIOS settings are unknown. Gate G was not re-run (nothing changed), so the D123-A1
conditions for removing `.staging-v1.1.23` and the second Apply are NOT met; both are held.
Next: CJ checks the BIOS (XMP and CPU temperature); builder then re-times the browser tests and runs gate G. If still
slow, go to step 3 (code fix in v1.1.24).

## What could not run in this session (because v1.1.23 is not installed)
The model manager switch (GPU step 4), the subscription-lane calls, the keep_alive-follows-host check, the non-CJ refusal
probe of the manager, and the other v1.1.23 live checks. The scripts are ready in `70_LOGS/v1123_live/`.

## GPU numbers already measured (CONFIRMED, Quadro RTX 5000, OLLAMA_NUM_PARALLEL 1, KEEP_ALIVE 24h, unchanged)
From `70_LOGS/v1123_gpu_bench.json`, `v1123_gpu_bench_rerun14b.txt` (release planner code from the tag clone):
| Model | Largest context 100% GPU ("re-check fit" rule) | Load (cold, wall) | Chat tok/s | VRAM used (nvidia-smi, loaded) | First-try PLAN |
|---|---|---|---|---|---|
| qwen3:14b | 24576 (32768 = 92%) | 4.1-5.0 s | 31.2-31.8 steady (one first-call outlier 3.8) | 13.2 GB of 15.4 at 24576 | valid |
| gpt-oss:20b | 32768 | 5.7 s | 66.5 | 13.7 GB at 32768 | **not valid** (`no_plan`: answers with a native tool call, empty text) |
| qwen3:8b | 32768 | 2.9 s | 54.0 | 10.3 GB at 32768 | valid |
qwen3:14b meets CJ's condition for the switch (100% GPU at NUM_PARALLEL 1, valid plan first try). The switch waits for
an installed v1.1.23 (the model manager's documented path), so live stays on qwen3:8b.
