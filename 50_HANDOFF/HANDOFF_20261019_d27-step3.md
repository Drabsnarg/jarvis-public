# Handoff: D27 + D28, R7 leftovers, and D22 Step 3 (runtime, supervision, kill switch, network view)

Date: 2026-10-19. Builder: Claude Code (Opus 5.5), machine CJ, Python 3.12.10, Windows PowerShell 5.1 and PowerShell 7.6.7.
Answers: `60_AUDIT/AUDIT_20261019_fix7-reaudit.md` (R7-1 HIGH, R7-2 LOW) and CJ's Step 3 brief.
Range: `88e0910..HEAD`.
Evidence labels: **CONFIRMED** = I ran it and saw the result. **UNVERIFIED** = code exists, not run. **HYPOTHESIS** = a possible explanation, not proven.

## 1. In plain words

- **Jarvis can now run and look after its own helpers.** It starts each helper as its own program, notices within a second if one dies, restarts it after a short wait, and gives up (and records an alert) if it keeps dying. When it stops a helper, everything that helper started stops too.
- **One pause switch stops everything, and it stays off until you turn it back on.** It survives a restart of Jarvis. Only you can resume, from the dashboard or the command line. While paused, nothing restarts, no AI calls go out, and no alerts are sent.
- **Every action is written down** in a log that cannot be edited or deleted: starts, stops, crashes, restarts, pauses, resumes, refusals and anything held for your approval.
- **Jarvis can't start anything new by itself.** It only runs helpers listed in a committed file, with their code fingerprinted. Anything unlisted or changed is held for your approval and never run.
- **Two real helpers:** a watcher that checks your AITOOLS projects every 5 minutes without changing them, and a self-check that tests every 5 minutes whether Jarvis is healthy.
- **The dashboard has a Network view.** Jarvis sits in the middle with its helpers, the AI services drawn switched off, and the AITOOLS drive with all 14 projects on dotted "watch only" lines. Click anything to see what it is, how it is doing and its numbers. Lines light up only when something really happens. Pause and Resume work from there.
- **The storage decision (D27) is recorded:** a malicious program already running as you, racing Jarvis in the instant it opens its database, is an accepted risk.
- Everything ran on throwaway folders. The real `C:\Jarvis` still does not exist; the first real run waits for Step 4.

## 2. Part A: D27, D28, R7-2, cleanup

| Item | What was done | Commit |
|---|---|---|
| D27 storage threat model | Recorded in the parity map. R7-1 marked **ACCEPTED RISK (D27)**, not fixed. STEP2_DESIGN section 3, the fix-7 handoff (two dated corrections), `db.py`'s docstring and RESUME now state exactly what is and is not covered. | `ca7b07f` |
| D28 one-time gate waiver | Recorded: Step 3 started before a READY R7 re-audit; the next Codex audit covers both. | `ca7b07f` |
| R7-2 | `test_handle_check_after_connect_closes_and_refuses` now reaches `sqlite3.connect` with one real connection (the handle reports its true place for the pre-connect check, then a move), asserts exactly one connection, the refusal and that it is closed. A same-shape control opens normally. | `8814441` |
| Cleanup retry | `engine_support.remove_fixture`: only the test's own `jx-*` folder directly in `%TEMP%`; up to 5 tries, backoff 0.1/0.2/0.4/0.8 s; junctions and symlinks removed as links, never followed; leftovers printed as `FIXTURE LEFTOVER` and kept in `LEFTOVERS`. `temp_home` uses it. 8 tests. | `44fc7e2` |

**R7-2 proof (CONFIRMED):** `70_LOGS/r7_2_after.txt` (17 tests OK, 1 symlink skip, exit 0). Mutation in a scratch copy only (`70_LOGS/r7_2_mutation.py`, output `70_LOGS/r7_2_mutation.txt`): `control` passes; `no_check` (both post-connect checks removed) FAILS with `DataRootRefused not raised`; `no_close` (check kept, close removed) FAILS with `ProgrammingError not raised`; `RESULT: PASS`, exit 0. The repo's files were never edited for it.

**Disclosed:** my first mutation run left two `jx-engine-*` folders in `%TEMP%` (the mutated variants leak an open connection on purpose, and the scratch copy still had the old silent cleanup). Both were mine, made at 11:20:06 by that run; I removed them with `remove_fixture` and the mutation probe now keeps its fixtures inside its own scratch folder.

## 3. Part B: Step 3 components

| # | Component | Main files | Commit |
|---|---|---|---|
| 1 | Service registry and the one fixed launcher | `jarvis_engine/registry.py`, `registry.json`, `launcher.py` | `bf403d0` |
| 2 | Supervisor: liveness, restart with backoff, failed after max restarts | `supervisor.py` | `ffe8204` |
| 3 | Job Object process-tree control | `jobobject.py`, `launcher.py` | `ddb546f` |
| 4 | Durable kill switch | `control.py`, `core.py` | `0737f15` |
| 5 | Append-only action log, alert records | `db.py` (migration 2), `actionlog.py` | `77c0a95` |
| 6 | Scheduler | `scheduler.py`, `db.py` (migration 3) | `a708cf7` |
| 7 | Inheritance across the tree | `tree.py`, `core.py` | `b9750e5` |
| 8 | Held approvals | `approvals.py` | `29e02c7` |
| 9 | aitools-watcher service | `jarvis_services/` (`base.py`, `mount.py`, `aitools_watcher.py`) | `4dcbe3f` |
| 10 | Self-check job and heartbeat payload | `selfcheck.py` | `56acbea` |
| 11 | CLI `status / pause / resume / doctor / core` | `cli.py`, `__main__.py`; also the `ensure_dir` race fix | `d328e53` |
| 12 | Core API for the GUI | `jarvis_gui/runtime.py`, `server.py`, `__main__.py` | `dac5f3d` |
| 13 | Network view and node tabs | `static/network.js`, `index.html`, `app.css` | `007cc2f` |
| 14 | Pause / resume controls (and the demo) | `network.js`, `40_TESTS/demo_step3.py` | `9c8fb72` |
| - | Item 7 test; item 8 soak script | `40_TESTS/test_runtime_core.py`, `soak_step3.py` | `71b1d83`, `54686b8` |

Design: `10_DOCS/STEP3_DESIGN.md` (`ecb5473`), with an "as built" section added in the handoff commit.

**Two fixes outside Step 3 found while building it (CONFIRMED):**
- `dataroot.ensure_dir` raised `FileExistsError` when two processes (the core and the CLI) created a fresh data folder at the same moment (seen in `test_runtime_cli`). It now continues and lets the existing re-check decide. A new test plants a junction in that same instant and shows it is still refused (`redirected`).
- The Board's "Supervised services: none configured yet" was no longer true; it now points at the Network view.

## 4. D24 Step 3 acceptance

| # | Item | Result | Test / evidence |
|---|---|---|---|
| 1 | Killed process: exit logged, restart with backoff (alert email is Step 4) | **PASS** | `test_runtime_supervisor.KilledProcess`: a real fixture killed from outside with `os.kill` (TerminateProcess, what `taskkill /F` does), exit row with code 15, restart only after 1 s then 2 s, failed + alert record after max restarts. `test_runtime_actionlog` shows the same in the durable log. |
| 2 | Mount detection mounted(<letter>) / not_mounted_here / ambiguous, read-only, changes only | **PASS** (physical plug UNVERIFIED) | `test_runtime_watcher.MountState` (injected answers for all three and their sub-cases; one real read-only question answered `mounted T`); change-only rows in `Summary`. |
| 3 | Plugging in the drive lights its node | **PASS with simulated volumes**; physical plug-in UNVERIFIED | `test_gui_runtime.test_plugging_the_drive_in_lights_its_node` (real watcher code, injected volume answers: unlit -> lit -> unlit). |
| 4 | D21 cases 1-3 | **PASS** | Case 1: `test_runtime_approvals` (unregistered / changed / other outbound held once, logged, never retried). Case 2: `test_runtime_policy.Widening` (class, budget, folders kept at the parent's, three policy_denial rows; run-time requests only narrow; pause flows down). Case 3: `test_runtime_killswitch` + `test_runtime_policy.PauseStopsGrants` + `test_runtime_selfcheck` (survives a core restart, no restart, model calls refused with 0 attempts, alerts not deliverable, heartbeat payload PAUSED). |
| 5 | Pause / resume work from the GUI and are logged | **PASS** | `test_gui_runtime.test_pause_and_resume_from_the_gui_are_guarded_logged_and_work` over HTTP (token, Host, Origin, JSON checks; rows as `cj_gui`; the core reacts). In Chrome against the demo: pausing and resuming the watcher and everything worked from the page; its Stats tab showed `stop paused`, `resume requested`, `start after_resume`, `watch mounted`, `run ok`. |
| 6 | Every node real and clickable with Use / Supervise / Stats; pulses only on action-log events; AITOOLS on a dotted WATCH edge | **PASS** (pulse animation not seen by eye: UNVERIFIED) | `test_gui_runtime.test_graph_is_built_only_from_real_state` (exact node set from registry, config, watcher and the project list; every node has the three tabs; edge kinds), `test_events_are_action_log_rows_with_their_edge`, `Page` (no HTML injection, own routes only, pulses only from the events handler, Board default). Chrome: graph, tabs and controls checked; no console errors. |
| 7 | Self-repair stays inside restart / rollback / proposed fix; nothing written under code or config | **PASS** for restart and no writes; rollback **NOT BUILT** (Step 4); "write a proposed fix as a task" **PARTIAL**: a failing node raises an alert record, no task text | `test_runtime_core` (code-tree snapshot identical after a busy run; runtime modules never write files; no rollback or self-update code). |
| 8 | T: snapshot over a 30-minute run unchanged | **PASS** | `40_TESTS/soak_step3.py --minutes 30` with the real core and committed registry on a disposable data root (12:24-12:54): 6 watcher runs (all ok), 6 self-checks, 14 repositories and 109,429 files compared, none changed, `RESULT: IDENTICAL`, exit 0 (`70_LOGS/step3_soak_30min.txt`). The full suites ran during the same window. |

## 5. Test results

| Run | Result | Log |
|---|---|---|
| Full suite, non-live (`python -B -m unittest discover -s 40_TESTS -t 40_TESTS`) | `Ran 473 tests`, `OK (skipped=16)`, `exit=0` | `70_LOGS/step3_nonlive.txt` (verbose copy with skip reasons: `step3_nonlive_verbose.txt`, same result) |
| Full suite, `JARVIS_GUI_LIVE=1` | `Ran 473 tests`, `OK (skipped=7)`, `exit=0` | `70_LOGS/step3_live.txt` |
| PowerShell tests, Windows PowerShell 5.1 | `RESULT: PASS (39 checks)`, `exit=0` | `70_LOGS/step3_ps51.txt` |
| PowerShell tests, PowerShell 7 | `RESULT: PASS (39 checks)`, `exit=0` | `70_LOGS/step3_ps7.txt` |
| Legacy subset, 3 runs | each `Ran 22 tests`, `OK (skipped=5)`, `exit=0`, isolation `IDENTICAL` | `70_LOGS/step3_legacy_x3.txt` |
| Live GUI test again after writing the new RESUME (its text is held to the plain-English word list) | first try FAILED on the word "commit" in a NEEDS item; reworded; then `Ran 8 tests`, `OK`, read-only proof `IDENTICAL` | `70_LOGS/gui_alpha_readonly_proof_20261019-125630.txt` |
| 30-minute soak | `RESULT: IDENTICAL` (14 repos, 109,429 files), `exit=0` | `70_LOGS/step3_soak_30min.txt` |

Skips, non-live 16: five legacy scripts or reads needing packages, hardware or network that are not installed or allowed; two file-symlink cases (Windows error 1314, no privilege); nine live-only tests. Live 7: the five legacy and the two symlink cases. Part A took the suite from 385 tests (the re-audit's count) to 394 (8 cleanup tests, 1 R7-2 control); Step 3 added 79 more, 473 in all.

## 6. Proofs

All **CONFIRMED** on this machine:
- **14-repo read-only proof:** the live suite wrote `70_LOGS/gui_alpha_readonly_proof_20261019-122741.txt`, `RESULT: IDENTICAL`. The live watcher test compared the 14 repos and this project's 154 files before and after a real watcher process: unchanged.
- **T: over 30 minutes:** the soak above, `IDENTICAL` across 14 repos and 109,429 files (everything outside `.git`, `node_modules` and this project's `70_LOGS`).
- **C: proof:** `C:\Jarvis` and `C:\JarvisDev` absent at the start of the session and after the last run (`Test-Path` False, False). No `jx-*` folder left in `%TEMP%` (count 0). The one older folder `%TEMP%\jarvis-dbtest-20261017-170514` is unchanged and was not touched.
- **No process left:** no python process running `jarvis_services`, `fx_services`, the demo, the soak or a fixture's sleeping grandchild (count 0). Every runtime test also asserts each fixture pid is dead at its end.
- **Paths written by this session's experiments:** only `jx-*` folders in `%TEMP%` (all removed; the two from the first R7-2 mutation run and the demo's one were mine and removed with `remove_fixture`), this session's scratchpad, and `70_LOGS`. The demo and soak data roots were under `%TEMP%`; the watcher wrote only there.

## 7. CONFIRMED vs UNVERIFIED

**CONFIRMED** (run and seen): everything in sections 4 and 5 marked PASS; the live watcher process against the real `T:\010_AITOOLS` (14 repos and this project's files unchanged, every write under the temp data root, only read-only git queries: `70_LOGS/step3_live.txt`); the Job Object ends a whole tree on forced stop, on a graceful stop that leaves a child, when the service exits, and when the job handle closes; killing the demo process took its watcher down with it (no process left); the network view, tabs and controls in Chrome.

**UNVERIFIED**, with the step that settles it:
- **Physical drive plug / unplug.** Settle: with the core running on an approved data root, unplug AITOOLS, wait one watcher interval, plug it back in; the action log must show `watch not_mounted_here` then `watch mounted letter=T`, and the AITOOLS node must go dark and light again.
- **A pulse seen by eye.** Settle: open the Network view during a watcher run (every 5 minutes) and watch the dotted line from the watcher to AITOOLS.
- **Phone width and reduced motion** of the Network view (CSS and code paths exist; not looked at). Settle: browser at 390 px wide and with reduced-motion emulation.
- **A child asking to break away from its job** (`CREATE_BREAKAWAY_FROM_JOB`) should be refused because the job grants no breakaway. Settle: a fixture that starts a child with that flag; the call must fail.
- **A hung but alive service** is not detected (liveness only, by design). Settle: Step 4 progress stamp.
- **The real core on `C:\Jarvis`** (`python -B -m jarvis_engine core`) and running as a scheduled task: not run, by instruction; Step 4.
- **The audit shim** sees Python-level writes and process starts; writes made inside C code (SQLite) are seen only as `sqlite3.connect` paths. Writes by git itself are covered by the 14-repo capture, not by the shim.
- Unchanged from earlier: real Credential Manager, provider facts, `claude -p` stdin, the venv script's main part, file-symlink cases.

## 8. Known issues and limitations

- R7-1 is an accepted risk (D27), not fixed.
- Restart compares the pin with the files as they are on disk. In this dev setup the core loads the registry from the working tree, so an uncommitted edit that is re-pinned would load. Step 4's qualified release folder is what makes "committed" enforceable at run time.
- Health is process liveness only (design choice); a hung service is not noticed.
- The network layout is computed at once (a few hundred force steps) and then stays still; only the pulses move. A continuously animated layout drifted under the pointer because Chrome throttles animation frames here.
- Stopping the demo by force (not Ctrl+C) leaves its `jx-demo-*` folder in `%TEMP%`; Ctrl+C removes it.
- Time stamps in the action log are UTC; the page shows them in local time.
- The watcher's interval (300 s), the self-check's (300 s) and the restart limit (5 in an hour) are builder choices (Needs CJ decision 4).
- Open issues in RESUME are unchanged otherwise (legacy data path, autocrlf, the f.3 deploy path, and others).

## 9. Needs CJ decision

1. **Dispatch Codex** for the combined audit below (D28).
2. **The watcher's git queries.** It runs the existing read-only collector, which starts `git` (read-only subcommands, no locks) for each project. These run inside the watcher's Job Object. I took that as part of "run the existing collector", not a new launcher. Say if it should be treated differently.
3. **"Approved by commit" at run time.** Fine for dev now; confirm that Step 4's release folder is where this becomes strict (section 8).
4. **Numbers:** watcher every 5 minutes, self-check every 5 minutes, a helper marked failed after 6 exits in an hour (`max_restarts` 5). Confirm or change.
5. **Network view motion:** the layout settles at once and stays still; only events animate. Confirm that meets "Obsidian-style" for you.
6. **"Write a proposed fix as a task"** (D23): today a failing helper only raises an alert record. Decide whether Step 4 should add a task text.
7. Still open from earlier rounds: root agent class, cap numbers, provider facts, scheduled-task account, venv hashes, enabling Claude (STEP2_DESIGN section 9).

## 10. How CJ can try it

On a disposable data root (nothing touches `C:\Jarvis`; the watcher only reads T:):

```powershell
Set-Location T:\010_AITOOLS\JARVIS-ENGINE
python -B 40_TESTS\demo_step3.py
```

Open `http://127.0.0.1:8799/`, press **Network**, click Jarvis, the watcher or AITOOLS, try **Pause all** / **Resume all** or Pause on the watcher. Press **Ctrl+C** in the terminal to stop everything; it removes its folder.

The command line works against the same kind of root only inside the demo's process. The real first run (`$env:JARVIS_HOME='C:\Jarvis\home'; python -B -m jarvis_engine core`) waits for Step 4 and your go.

## 11. Files touched (88e0910..HEAD)

- `10_DOCS/`: `OPENJARVIS_PARITY_MAP.md` (D27, D28), `STEP2_DESIGN.md` (section 3 scope), new `STEP3_DESIGN.md`.
- `20_SRC/jarvis_engine/`: new `registry.py`, `registry.json`, `launcher.py`, `jobobject.py`, `supervisor.py`, `control.py`, `core.py`, `actionlog.py`, `scheduler.py`, `tree.py`, `approvals.py`, `selfcheck.py`, `cli.py`, `__main__.py`; changed `db.py` (migrations 2-3, D27 docstring), `dataroot.py` (`ensure_dir` race).
- `20_SRC/jarvis_services/`: new package (`__init__.py`, `base.py`, `mount.py`, `aitools_watcher.py`).
- `20_SRC/jarvis_gui/`: new `runtime.py`, `static/network.js`; changed `server.py`, `__main__.py`, `collect.py` (one empty-state text), `README.md`, `static/index.html`, `static/app.css`.
- `40_TESTS/`: new `runtime_support.py`, `test_engine_cleanup.py`, `test_runtime_*.py` (registry, supervisor, jobobject, killswitch, actionlog, scheduler, policy, approvals, watcher, selfcheck, cli, core), `test_gui_runtime.py`, `demo_step3.py`, `soak_step3.py`; changed `engine_support.py`, `test_engine_db.py`, `test_engine_dataroot.py`, `test_step2_gates.py` (the launcher is the new spawn site), `test_gui_v02.py` (the third script).
- `50_HANDOFF/HANDOFF_20261019_fix-7.md` (two dated corrections), this handoff, `RESUME.md`.
- Not touched: `CLAUDE.md`, `AGENTS.md`, `10_DOCS/LEGACY_CLAUDE_20260525.md`, `10_DOCS/ENGINE_NOTES.md`, `10_DOCS/PHASE0_GROUND_TRUTH_20261017.md`, the legacy code.
- No 30_SCRIPTS file was run; nothing installed; no network except git and 127.0.0.1; no provider calls, keys, Credential Manager calls or `claude` starts; production.py not imported.

## AUDIT SCOPE FOR CODEX

- **Range:** `88e0910..HEAD`.
- **Part A (R7 leftovers):**
  1. R7-1 judged against D27: is the recorded scope exact, and do STEP2_DESIGN section 3, the fix-7 corrections and `db.py` claim no more than that?
  2. R7-2: `test_handle_check_after_connect_closes_and_refuses` reaches connect once and fails without the check or the close (`python -B 70_LOGS\r7_2_mutation.py <scratch folder outside the repo>`).
  3. Cleanup: `remove_fixture` touches only its own `jx-*` folder in `%TEMP%`, never follows a link, is bounded, reports leftovers.
- **Part B (Step 3, against `10_DOCS/STEP3_DESIGN.md` and D24's Step 3 list):** the launcher is the only new launch site and takes arguments only from the registry and the core; the pin covers the import closure; the Job Object holds the whole tree from the first instruction; pause is durable and only `cj_cli` / `cj_gui` resume; the action log is append-only and label-only; held items are never run or retried; inheritance only narrows; the watcher never writes outside its data-root folder; the self-check never sends a heartbeat when a check fails; the GUI routes have the terminal endpoint's guards and the page builds nodes and pulses only from real state; the `ensure_dir` race fix keeps refusing a planted junction.
- **Suggested commands:** `python -B -m unittest discover -s 40_TESTS -t 40_TESTS`, again with `JARVIS_GUI_LIVE=1`; `powershell -NoProfile -ExecutionPolicy Bypass -File 40_TESTS\test_setup_dev_venv.ps1`; `python -B 40_TESTS\soak_step3.py --minutes 30`; `python -B 40_TESTS\demo_step3.py` for the page.
