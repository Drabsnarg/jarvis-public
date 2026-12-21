# HANDOFF 2026-11-20 — v1.1.24 BUILD DONE (D124): browser tests on the real GPU + per-process CPU recorder; Full suite CLEAN (2401 OK); ready for Codex audit; v1.1.22 stays live

Builder: Claude Code (Opus 5.5) under D124 (recorded first, `0d1f813`). Labels: CONFIRMED (run and seen), UNVERIFIED,
HYPOTHESIS. This is fix plan step 3 (`10_DOCS/FIX_PLAN_v1123_D4_PRIVATE_BROWSER.md`). Nothing was tagged or installed;
C:\Jarvis was only read (healthz, heartbeat age, two folder listings).

## For the auditor
- **Code candidate: `adc54f9`** (the commit the Full suite ran on). Commits after it are docs/logs only; check with
  `git diff adc54f9 HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` (expect empty).
- **v1.1.24 = v1.1.23 + test-harness changes only:** `git diff e893129 adc54f9 -- 20_SRC 30_SCRIPTS` is empty
  (CONFIRMED). `e893129` is the v1.1.23 tag commit; tag v1.1.23 not moved or touched. All changes are in `40_TESTS`.

## What changed and why
D124: since the GPU swap, headless Edge forced onto SwiftShader (CPU software drawing) ran the dashboard tests about 15x
slower. The private-access test then failed 0/3 and v1.1.23's D4 stopped. The tests now draw on the real GPU.
1. `40_TESTS/browser_support.py`: the renderer is selected **once per process** from `JARVIS_TEST_RENDERER=auto|gpu|cpu`
   (default auto; any other value raises); that one selection runs **up to two probes** (corrected 2026-11-20, audit
   LOW-1: the D3D11 probe, then a SwiftShader probe only on the fallback path). auto runs a WebGL probe (`probe_renderer`, a local file page, headless,
   60 s cap) with `GPU_FLAGS = --use-angle=d3d11` and reads `WEBGL_debug_renderer_info`. A software renderer
   (SwiftShader/Subzero, Microsoft Basic Render Driver, llvmpipe, softpipe, "software", WARP) or no string at all means
   no hardware GPU is visible, and `CPU_FLAGS = --use-angle=swiftshader --enable-unsafe-swiftshader` are used and
   marked FALLBACK. `run_edge` puts the chosen flags right after the executable (`edge_command`) and **refuses a test's own
   renderer flag** (`--use-angle`, `--use-gl`, `--disable-gpu`, `--enable-unsafe-swiftshader`, `--enable-gpu`). Every run
   prints `EDGE RUN: <name> <s> renderer_selected=<string>[ FALLBACK]` to stderr (field renamed from `renderer=` in
   `de321a7`, audit LOW-2: it is the selection's probe result, not a per-run measurement) (once per process also `EDGE RENDERER: ...`),
   keeps it on `EdgeRun.renderer`, in `report()` and in `edge-times.jsonl` (JARVIS_BROWSER_DIAG). The wait/job logic moved
   unchanged into `_run`. The sphere's `#selftest` timed-frame path (`sphere.js`) is untouched.
2. Six call sites lost their SwiftShader flags: `test_a109_sphere_browser.py:113`, `test_private_access_browser.py:118`,
   `test_sphere_refresh_browser.py:83`, `test_system_monitor_browser.py:190,211`, `test_worker_management_browser.py:185`.
3. `test_browser_support.py` BoundedWait (4 tests, fake "Edge" = Python): pinned to a no-flag renderer in `setUp`, since
   `--use-angle=d3d11` would be read by Python as an option. Their assertions are unchanged.
4. `40_TESTS/suite_cpu_recorder.py` (new, not a `test_` module, not shipped): every 10 s one CSV row with total CPU %, top 5
   processes `name:pid:pct` (percent of the whole machine, 20 logical CPUs), nvidia-smi GPU util/VRAM, live healthz (5 s
   timeout) and the core heartbeat age (read-only SQLite). Only process names and numbers are recorded: no command lines,
   no titles, no mail text. `summarize` gives the peak and its processes, worst beat age, missed healthz, leaders.
5. Tests: `test_v1124_renderer.py` (15) and `test_v1124_suite_recorder.py` (11).

## Step 1: every Edge/Chromium launch found (CONFIRMED, grep of 20_SRC, 30_SCRIPTS, 40_TESTS)
| Where | Flags before | Now |
|---|---|---|
| 6 test call sites above | `--use-angle=swiftshader --enable-unsafe-swiftshader` | browser_support's choice (GPU first) |
| 21 other test call sites (a109c_gui, automations, backup_center, calendar, capture, contacts, file_inbox, gmail_review, idea_execution, notifications, palette, personal_tasks, project_changes, reply_drafts, research_desk x2, situation, universal_search, worker_management:231) | none (Edge's default, which on this PC is the Quadro too) | browser_support's choice, explicitly |
| `30_SCRIPTS/take-a109-screens.ps1:64`, `take-ui-screens.ps1:50` (manual screenshot helpers, shipped scripts, not in the suite) | `--use-angle=swiftshader --enable-unsafe-swiftshader` | **unchanged** (out of the suite; changing shipped scripts was not needed for D124). Suggested later. |
| `20_SRC/jarvis_tray/jarvis-tray-lib.ps1`, `30_SCRIPTS/jarvis-install-lib.ps1` | Edge `--app=` shortcuts for CJ (normal GPU) | unchanged (product, not tests) |
No test launches Edge outside `run_edge` (grep for `[EDGE`, CONFIRMED).

## Test evidence
| Stage | Result | Evidence (70_LOGS) | Label |
|---|---|---|---|
| Flag probe (scratch, before any change) | no flag / `--use-angle=d3d11` -> Quadro RTX 5000 D3D11; swiftshader flags -> SwiftShader; `--disable-gpu` -> Basic Render Driver | this handoff | CONFIRMED |
| RED renderer tests on 0d1f813 code | 15 tests: 14 errors (API missing), 1 failure (scan found the 6 flag sites) | `v1124_red_renderer.txt` | CONFIRMED |
| GREEN | renderer 15 OK + test_browser_support 26 OK (41) | commit `1875d1f` | CONFIRMED |
| Renderer the test browser gets (step 3) | `ANGLE (NVIDIA, NVIDIA Quadro RTX 5000 (0x00001EB0) Direct3D11 vs_5_0 ps_5_0, D3D11)`, fallback no. It is the Quadro, not the Intel UHD 770; no Windows/driver setting changed | `v1124_gate_g.txt` | CONFIRMED |
| Gate G, fresh clone of `1875d1f`, each test alone x3 | private-access **3/3, 7-8 s** (Edge 4.7-4.9 s); every_node **3/3, 8 s** (Edge 3.4-3.6 + 1.9-2.1 s); 0 M1 retries; healthz 200 after | `v1124_gate_g.txt`, `v1124_gate_g.ps1` | CONFIRMED |
| vs earlier | private: 0/3 at 129-141 s (2026-11-20). every_node: 185 s (2026-11-20), 10-12 s (2026-11-16) | `v1123_gate_g2.txt`, `v1123_diag_browser_others.txt` | CONFIRMED |
| All Edge test modules (27 + a109c_gui + project_changes) | 78 tests OK in 106 s; 36 Edge runs all on the Quadro, 0 FALLBACK, slowest 4.6 s | `v1124_browser_tests_gpu.txt` | CONFIRMED |
| Sphere re-baseline | **none needed**: every sphere assertion (labels, particle within 1 px of the ribbon, settled frame, same labels each repeat) passed unchanged on the GPU | `v1124_browser_tests_gpu.txt` | CONFIRMED |
| Override | `JARVIS_TEST_RENDERER=cpu`: SwiftShader chosen and used, sphere refresh OK | `v1124_override_cpu.txt` | CONFIRMED |
| RED recorder tests | module missing (1 error) | `v1124_red_recorder.txt` | CONFIRMED |
| GREEN recorder | 11 OK; live smoke 3 samples | commit `681f250` | CONFIRMED |
| **Full suite once**, fresh clone of `adc54f9`, Normal priority, renderer auto | **Ran 2401, OK (skipped=17), EXIT CODE 0**, 1323 s, 13:51-14:13 EST. 40 Edge runs: 36 Quadro, 4 the BoundedWait fake program; 0 FALLBACK | `v1124_full_clean.txt` (SHA-256 D1FC54C0...FAFA), `v1124_full_clean.ps1` | CONFIRMED |

## CPU recorder during the Full suite (`70_LOGS/v1124_suite_cpu.csv`, SHA-256 46457C9E...2F4A; summary `v1124_suite_cpu_summary.txt`)
| Measure | v1.1.24 Full suite | v1.1.23 D4 (2026-11-20) | Label |
|---|---|---|---|
| Samples | 124 (every 10 s) | 75 (every 30 s) | CONFIRMED |
| Missed healthz | **0 of 124** | 5 of 75 | CONFIRMED |
| Worst heartbeat age | **15.8 s** at 13:54:42 | 135 s | CONFIRMED |
| Peak total CPU | **50.9 % at 13:52:44**; top then MsMpEng.exe (Defender) 8.2 %, python.exe (the suite) 5.6 %, System 1.7 %, SearchIndexer 1.3 %, LightingService 1.2 % | n/a (not recorded) | CONFIRMED |
| CPU > 40 % | 2 samples (13:52:33, 13:52:44), both in the first two minutes; mean 13.7 % | | CONFIRMED |
| GPU | util max 43 %, VRAM max 6462 MiB of 15360 | | CONFIRMED |
| Most often in the top 5 | LightingService 122, python.exe 120 (peak 9.3 %), pythonw.exe 109, System 108, MsMpEng 95 (peak 8.2 %) | | CONFIRMED |
At the peak the top 5 add up to about 18 % of the 50.9 %. The recorder only credits processes alive at both ends of a
10 s window, so short-lived children (the suite starts many python/PowerShell/Edge processes for a few seconds) are not
named. That the rest is those short-lived children is a HYPOTHESIS. Settles it: a recorder that also sums CPU time of
processes that ended in the window (e.g. a job-object/ETW account), not built (no new load test, D124).
Note: the two `EDGE RENDERER:` lines in the log are the real one and the one printed by
`test_the_probe_runs_once_per_process`, renamed `test_the_renderer_is_selected_once_per_process` in `de321a7` (its fake probe answers the Quadro string; the real choice is restored after).

## How to run and test
- `cd 40_TESTS; python -B -m unittest test_v1124_renderer test_v1124_suite_recorder test_browser_support`
- `70_LOGS\v1124_gate_g.ps1 -Commit <sha>` (the two tests alone x3 on a fresh clone)
- `70_LOGS\v1124_full_clean.ps1 -Commit <sha>` (Full suite + recorder; refuses an existing CSV)
- `python -B 40_TESTS\suite_cpu_recorder.py summarize 70_LOGS\v1124_suite_cpu.csv`
- Force a renderer: `$env:JARVIS_TEST_RENDERER='cpu'` (or `gpu`); unset = auto.

## CONFIRMED vs UNVERIFIED
- CONFIRMED: everything in the two tables above.
- UNVERIFIED: the auto fallback on a machine with **no** hardware GPU (unit-tested with a fake probe that reads the Basic
  Render Driver; not run on such a machine). Settles it: run `test_v1124_renderer` + one sphere test in a sandbox/VM
  without a GPU and look for `fallback=yes`.
- UNVERIFIED: whether the private-access test passes on the SwiftShader fallback today (it failed 0/3 there on
  2026-11-20; D124 makes SwiftShader a fallback only, so not pursued).
- UNVERIFIED: the installer's D4 with this change (no install in this session). D4 runs the same suite, so it will use the
  GPU (auto), but the recorder does not run inside D4 (see Known issues).

## Known issues and limitations (decisions for CJ, nothing built)
1. **D4 does not run the CPU recorder.** D124 says "every full suite records CPU use". The builder's full-suite runner does,
   but the installer's D4 is a release gate (`jarvis-deploy-lib.ps1`) that the builder may not edit. Options: the
   install session runs the recorder next to `-Apply` (outside the installer, as the healthz poll was), or a later release
   adds it to D4 with an audit. CJ decides.
2. **Release docs for v1.1.24 not written** (runbook, STEP10, AUTO test-restore, P-10/P-11 `*v1124*`). This session's scope
   ended at "clean full suite + audit-ready handoff". They are needed before the install session (same shape as v1.1.23,
   re-pinned to the audited commit).
3. Screenshot helpers in 30_SCRIPTS still force SwiftShader (manual tools; suggested change later).
4. Recorder blind spot for short-lived processes (above).
5. Carried from v1.1.23 (v1.1.24 list, not built): audit LOW 1 (local model digest refresh), gpt-oss:20b planning (native
   tool calls), WATCH LIST 8 cause. The default model switch to qwen3:14b waits for an installed v1.1.24 (model manager).
6. Left for CJ, untouched (D124): `C:\Jarvis\releases\.staging-v1.1.23` (5,436 files, created 2026-11-20 08:11:03) and
   `C:\Jarvis\scratch\u4-v1.1.23-20261120-081116` (1 file). Builder clone kept for inspection:
   `70_LOGS\jx-v1124-full-0d97a3c1` (not committed).

## Files touched
40_TESTS: browser_support.py, test_browser_support.py, test_a109_sphere_browser.py, test_private_access_browser.py,
test_sphere_refresh_browser.py, test_system_monitor_browser.py, test_worker_management_browser.py, test_v1124_renderer.py
(new), test_v1124_suite_recorder.py (new), suite_cpu_recorder.py (new). 70_LOGS: v1124_* logs and scripts. RESUME.md
(D124 + entry), 10_DOCS/RELEASES.md, this handoff.

## Addendum 2026-11-20 (evening) — audit LOWs fixed (D124-A1); new code commit `de321a7`

Audit `60_AUDIT/AUDIT_20261120_v1124.md` was READY at `adc54f9` with 3 LOW. CJ (chat 2026-11-20 16:03 EST, recorded
first as D124-A1 in `5de2b69`): fix them before install. **New code candidate: `de321a7`.** No install, no tag.

| Finding | Fix | Label |
|---|---|---|
| LOW-1 "one probe" | Docstrings (`browser_support` module, `choose_renderer`, `renderer()`, `test_v1124_renderer` module) and this handoff now say: one renderer selection per process, up to two probes (D3D11, then SwiftShader). Behavior unchanged. `test_auto_without_a_hardware_gpu_falls_back_to_swiftshader` now also asserts the probe calls are exactly `[GPU_FLAGS, CPU_FLAGS]`; `test_the_probe_runs_once_per_process` renamed `test_the_renderer_is_selected_once_per_process` (same body) | CONFIRMED (131 OK) |
| LOW-2 per-run field | `EDGE RUN: ... renderer_selected=<string>`; `edge-times.jsonl` key `renderer` -> `renderer_selected`; report lines `renderer selected:` / `renderer selection:`. No per-browser re-measurement. `test_the_run_record_names_the_renderer` reads the new names and asserts the old `renderer` key / ` renderer=` are gone. `70_LOGS/v1124_gate_g.ps1` only matches `^EDGE RUN:` so it is unaffected | CONFIRMED |
| LOW-3 live DB path | `suite_cpu_recorder.py record --live-db <path>` (default `C:/Jarvis/home/data/jarvis.db`, `LIVE_DB` unchanged), opened as `file:<url path>?mode=ro`; `build_parser()` split out of `main`. Test first: `LiveDb.test_a_custom_live_db_is_read_read_only_and_the_default_is_unchanged` (custom DB in a folder with a space; a write on the connection must fail; default parse = live path). RED: `TypeError: _beat() takes 1 positional argument` (`70_LOGS/v1124_fix_red_recorder.txt`), then 12 OK | CONFIRMED |
| Default path still reads the live install | `_beat(dashboard)` on `C:\Jarvis` read 12.5 s heartbeat age; a missing path gives `error OperationalError` (`70_LOGS/v1124_fix_livedb_smoke.txt`, read-only) | CONFIRMED |

**Diff `adc54f9..de321a7`:** `git diff adc54f9 de321a7 -- 20_SRC 30_SCRIPTS` is **empty** (CONFIRMED). `40_TESTS`: 4 files,
+82/-30 — `browser_support.py` (docstrings, field rename in `run_line`/`_record_time`/`report`), `test_v1124_renderer.py`
(docstring, one added assertion, rename, field reads), `suite_cpu_recorder.py` (`--live-db`, `_beat(dashboard, live_db)`,
`build_parser`), `test_v1124_suite_recorder.py` (+1 test). Test count 2401 -> 2402 (one new test; nothing removed or
skipped). Commits after `de321a7` are docs only.

**Focused result (CONFIRMED):** `70_LOGS/v1124_fix_focused.ps1` -> `70_LOGS/v1124_fix_focused.txt`: the audit's set
(21 `test_*browser*` modules incl. `test_browser_support`, + `test_a109c_gui`, `test_project_changes`,
`test_v1124_renderer`, `test_v1124_suite_recorder`), Normal priority, renderer auto, working tree = `de321a7`'s 40_TESTS:
**Ran 131 tests, OK** (no skips), exit 0, 138 s, 16:06:46-16:09:05 EST. Renderer selected: Quadro RTX 5000 D3D11,
fallback no. 40 `EDGE RUN` lines: 36 Quadro (`renderer_selected=`), 4 BoundedWait fake program; 0 FALLBACK, 0 old
`renderer=`. healthz 200 after.

**Not run (by instruction):** the Full suite — the install's D4 runs it (expect 2402). UNVERIFIED until then: the whole
suite at `de321a7`. Still UNVERIFIED from the build: auto fallback on a machine with no GPU; D4 with this change.
