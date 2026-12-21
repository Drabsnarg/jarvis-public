# HANDOFF 2026-12-01 — v1.1.32 BUILD (D146): dashboard speed fix; audited HEAD 8b5da3c

Builder: Claude Code (Opus 5.5), unattended under **D146** (D144 / D145 terms carry). For the auditor (fresh Codex run).
Labels: CONFIRMED (run and seen), UNVERIFIED, HYPOTHESIS. Scope: **speed fixes only, nothing visual**.

## Why (Phase A, CONFIRMED; `70_LOGS/v1132_speed_before.md`)
CJ: the inbox-watcher agent page took ~20 s. Measured on live v1.1.31 in real Edge (GPU): cold agent pages first view
22-30 s, every page fully loaded 16-55 s or not within 60 s. Cause: every dashboard GET opens the guarded store, and
every open ran `PRAGMA integrity_check` (~0.63 s on CJ's 30 MB DB, read-write; the checks do not overlap: 32 at once
= 12.6 s median) plus `migrate()`'s `BEGIN IMMEDIATE` (a read waited behind any engine write: 3,058 ms during a 3 s
write). A page open fires 40-90 GETs. Profile: `70_LOGS/v1132_scratch/server_profile/REPORT.md` (on a read-only copy).
Also: `/api/workspaces` ran git across every project on each call (2.5-11.6 s, page load + every 30 s); the Situation
view read Gmail live on every open (2.3-4.3 s). No GET calls a model or a lane (network + process starts blocked).

## What changed (each test-first; RED logs in 70_LOGS)
| # | Commit | Change | Files |
|---|---|---|---|
| C1 | c4ebea4 | Store open: `integrity_check` at the first open of the file per process, again when the file changes on disk (st_dev, st_ino, size, mtime_ns) and at least every 30 min (`INTEGRITY_MAX_AGE_S`); a failed check refuses and is never remembered. `migrate()`: lock-free `MAX(version)` read first, `BEGIN IMMEDIATE` only when a migration is due (version re-read under the lock). WAL switch skipped when already WAL. Every guard check (data root, pinned file, sidecars) still runs on every open. | `20_SRC/jarvis_engine/db.py` |
| C2 | e923afc | `/api/workspaces` served from a snapshot: newest at once; older than 25 s answered at once + ONE background rebuild; first call builds once for all concurrent callers; `?fresh=1` (the Board's Refresh button only) builds now. Situation's Gmail brief reused 120 s, then answered as it was while one background refresh runs (items keep `fetched_at`). | `jarvis_gui/server.py`, `runtime.py`, `static/app.js` |
| C3 | 99673ec | Agent page history paged, newest first: tasks = newest 20 + every queued/running one (`tasks_more`); `?tasks_before=<id>` = next older page of finished tasks only; activity newest 60 (`activity_more`, `?activity_before=<id>`); the route takes only `name` + at most one whole-number paging id (else 404). A task whose result file is in `results` carries `result_in_results` instead of a second copy of the text (37.6 KB of 137.5 KB live). Console: "Show older tasks" / "Show older activity" (existing small button style). | `runtime.py`, `server.py`, `jarvis_engine/agents.py` (`activity(before=)`), `static/agent-console.js` |
| C4 | cd6db13 | `#node=agent:<name>&overlay=1` opens the agent console as soon as the scripts are in (it waited for the first sphere graph + 300 ms); other nodes unchanged; a malformed link opens nothing. Page-speed test in real Edge. | `static/controls.js`, tests |
| - | 4eceafa | chat "working on it" test | tests |
| - | 1638270 | re-pin: the 8 service sha256 values only; engineering guide line; suite launcher | `registry.json`, `10_DOCS/ENGINEERING_GUIDE.md` |
| C5 | 42c6234 | After Full run 1: the same file (st_dev, st_ino) changed only in size / time since its full check (a WAL checkpoint after a write) gets the STRUCTURE check (integrity_check with `ignore_check_constraints`, 89 ms vs 582 ms on the seed; still finds damaged pages), constraints re-enabled and verified before use; the full check stays for the first open, a replaced file and the 30-min maximum, and a checkpoint never postpones it. | `db.py` |
| - | 8b5da3c | re-pin (8 sha256 values) | `registry.json` |

Older test changed on purpose: `test_v1120_s3.ResultFromTasksTab.test_a_done_task_carries_its_result_text_for_the_tasks_tab`
(annotated D146: the text is reached through `results`, not repeated in the task row).

## Tests
New: `test_v1132_db_open` (9), `test_v1132_views` (5), `test_v1132_agent_detail` (6), `test_v1132_page_speed_browser` (1:
every page cold and warm, 3 runs, median first view <= 1 s, loaded <= 2 s, no model call while pages open; data
`v1132_seed.py` at the size of CJ's live data), `test_v1132_chat_speed` (1: send + first poll <= 0.5 s).
- RED: on a clean clone of `0afd1ad` (v1.1.31 code + D146 record) the 21 tests of the first four modules: 14 failures
  + 5 errors (`70_LOGS/v1132_red_all_on_0afd1ad.txt`; page test limited to home / agent:inbox-watcher / drawer:agents:
  cold home loaded 6.5-6.8 s, cold inbox-watcher first view 6.4-6.7 s); chat test 1,293 ms (`v1132_red_chat_speed.txt`).
  Per-step RED logs: `v1132_red_db_open.txt`, `v1132_red_views.txt`, `v1132_red_agent_detail.txt`.
- GREEN (before the suite): all five modules OK; page test: cold side tabs loaded 0.73-1.2 s, cold agent pages first view
  0.33-0.53 s / loaded 1.16-1.75 s, warm pages <= 0.6 s; chat send + poll 50 ms; 32 concurrent opens 149 ms median
  (was 5.4 s). Related modules: 253 GUI / private-access / situation tests and 409 agent-console tests: only failures were
  the stale registry pin (19/19 after a re-pin) and the intentionally changed test above.
- Full suite run 1, clean clone of `1638270`: Ran 2719, **1 failure** (`test_v1132_chat_speed` 1242 ms), skipped 17
  (`70_LOGS/v1132_full_clean.txt`, SHA-256 `6C5B82EF...DD09`). Alone 3x: 2 of 3 failed (636 / 60 / 625 ms) -> a real
  product timing (a checkpoint after a write re-ran the full check), fixed test-first as C5 (`42c6234`).
- **Full suite run 2, clean clone of `8b5da3c`: Ran 2722, OK (skipped=17), EXIT CODE 0**, 2161 s
  (`70_LOGS/v1132_full_clean_run2.txt`, SHA-256 `5559A11F...12CA`); every Edge run on the Quadro (D3D11), 0 fallback;
  page test OK, chat test 265 ms, 32 opens 138 ms median. Recorder (`v1132_suite_cpu_run2.csv` SHA-256 `F3B3F406...187F`,
  summary `v1132_suite_cpu_run2_summary.txt`): 187 samples, peak CPU 46.0 %, worst heartbeat 17.8 s, 0 of 187 healthz
  missed. Live health after: healthz 200 x3, open alerts 0, failed tasks 129 (128 + the Phase B check's task 554).

## Preview on CJ's real data (repo code on a scratch copy, network blocked; not the install)
`70_LOGS/v1132_scratch/scratch_after_preview.json` (2 runs): cold side tabs 0.73-1.05 s loaded, cold agent pages
0.74-0.80 s, warm <= 0.48 s; cold home 0.95 s once the Board snapshot exists (5.1 s for the very first load after a
dashboard start: the first snapshot builds; HYPOTHESIS that this is acceptable once per start). Two runs (one Backup,
one Board) never passed the harness's "content shown" check within 30 s with no request pending (probes found no stuck
"Loading"): treated as a harness artifact (HYPOTHESIS), watched in Phase F.

## CONFIRMED vs UNVERIFIED
- CONFIRMED: the causes and the fixes above on the copy and in tests; no model call on page open.
- UNVERIFIED: the installed engine (Phase E/F); the 5.1 s first Board snapshot after a restart on live; Gmail/Calendar/
  Search side tabs on live (they call Google; blocked in the preview).

## Known issues and limitations (not fixed: out of D146's speed scope; ranked in the scorecard)
- **Claude lane BROKEN on live** (every real Claude call since CJ set the cap: `bad_response`; local answers). Root cause
  CONFIRMED by a scratch repro (`70_LOGS/v1132_scratch/scorecard_before/lane_repro/lane_cancel_repro.txt`):
  `subscription_lanes.run_cli` calls the caller's cancel check on the outbound worker thread; chat / agents check it
  with a SQLite connection bound to the caller's thread -> `ProgrammingError` -> recorded as bad_response. Fix plan in
  `70_LOGS/v1132_scorecard_before.md`.
- No new DB index: the remaining slow aggregates (`/api/runtime` ~145 ms alone) meet the target; an index would need a
  schema migration and make the rollback a DB restore.
- The integrity-check change is a builder reading of D146 ("fix the measured causes"): the check is kept (first open
  per process, file change, 30 min), not removed. Open assumption for CJ.
- Deviation during Phase A (profiling helper, scratch copy): about 11 scratch `situation()` calls read Gmail
  (`messages?maxResults=5&q=is:unread` + token refresh) with CJ's stored sign-in before network was blocked in every
  thread; read-only, nothing sent or changed; a refreshed access token may have been stored (UNVERIFIED).

## How to run
From `40_TESTS`: `python -B -m unittest test_v1132_db_open test_v1132_views test_v1132_agent_detail test_v1132_chat_speed`
and, with the ProgramFiles variables set, `python -B -m unittest test_v1132_page_speed_browser` (real Edge, GPU).
Live timing harness: `python -B 30_SCRIPTS/v1132_page_timing.py --runs 3 --out <json>`; table `30_SCRIPTS/v1132_speed_table.py`.
