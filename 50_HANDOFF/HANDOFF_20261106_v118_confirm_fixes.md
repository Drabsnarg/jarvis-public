# Handoff: v1.1.8 confirm fixes C1 and C2, P-08 draft 3, P-09 draft 2 — 2026-11-06

Builder: Claude Code (Opus 5.5). Auditor: Codex. Audit answered: `60_AUDIT/AUDIT_20261106_v118_confirm.md` at `e95b1ea`, verdict NEEDS CORRECTIONS.

**Superseded, 2026-11-06 18:01 EST:** the gate was met later at `a938d64`, the third consumer below is fixed, and section 8's prompt is replaced. See `HANDOFF_20261106_v118_gate_ab.md`. The rest of this handoff stands as written at the time.

**Result: THE FULL-SUITE GATE IS UNMET, and CJ decides what happens next.** The final full run at `62a774d` was not clean: 1,508 total, 1,491 passed, 15 skipped, 2 failed, `EXIT CODE: 1`. Both failures are M1 hangs. Per CJ's 16:28 ruling I stopped there, with no further reruns. **Do not paste section 8's prompt until CJ rules.**

C1 (MEDIUM) is fixed. C2 (LOW) is fixed for the two consumers Codex named, but a third unsettled consumer was found, section 2. M1 recurred, was captured, and CJ reopened it as v1.1.9 item #1, section 4.1. Nothing is tagged or installed, and `20_SRC` and `30_SCRIPTS` did not change, so no service pin was regenerated.**

**Final tested commit:** `62a774d2ae3fc5bacf5144c3b14822bd03ed9b43`. Gate blob `e24fd339f25718bbc9f4a38b22ec93dedf7acd25`. The drills ran at `eb522ee`, with the same gate blob and the same harness. Later commits are docs only.

## 1. C1: the D8 gate and the inherited module path

**What changed.** In Windows PowerShell 5.1, `10_DOCS/P08_D8_GATE.ps1` now imports the native Utility module by full path from `%WINDIR%\System32\WindowsPowerShell\v1.0\Modules`, as the first thing inside its `try`. If the import fails, the gate prints `STOP gate: it could not finish` and exits 1. The hash check is unchanged. PowerShell 7 skips the import.

**Why it was missed.** CONFIRMED: a `powershell` child started directly from pwsh found `Get-FileHash` under the same mixed path that failed through `cmd`. So the failure only shows when the path really arrives by inheritance. HYPOTHESIS: pwsh resets the path for that child. Every run below was started through `cmd` or directly from Python for that reason.

**The mechanism, corrected during this work.** CONFIRMED: under the mixed path, `Import-Module Microsoft.PowerShell.Utility` by name succeeds, and the first listed module is PowerShell 7's 7.0.0.0 manifest. My first comment said 5.1 "cannot load" it, which was wrong. I fixed the comment and the test docstring, which moved the gate blob from `6409691c...` to `e24fd339...`, then re-ran both drills and restarted the suite.

### Before and after

| Check | Before (`e95b1ea`, gate `36481d7e`) | After (`eb522ee`, gate `e24fd339`) |
|---|---|---|
| Valid gate, PowerShell 7 folders first (`test_p08_gate_module_path`) | FAIL: `STOP gate: it could not finish: The term 'Get-FileHash' is not recognized` | OK, all 18 rows |
| Valid gate, native-only path | OK | OK, all 18 rows |
| Wrong manifest hash, PowerShell 7 folders first | FAIL: the gate stopped, but at the missing command, not at the hash row | OK: stops at `target manifest` |
| No native module (`WINDIR` pointed away) | OK, but for the wrong reason: hashing was already broken | OK: `STOP gate`, exit 1 |
| Environment control: `Get-FileHash` really hidden from a plain child | OK | OK, so the passes above mean something |
| Full drill, PowerShell 7 folders first | **G failed 20 of 31**, exit 1. The other scenarios passed | **121 of 121**, exit 0 |
| Full drill, native-only path | Not run | **121 of 121**, exit 0 |

The two drill rows ran at the final gate. The unit rows' "after" log ran at the first fix, blob `6409691c`, which differs only in a comment; the suite in section 4 re-ran them at the final gate. Both after-drills: Setup 4, G 31, I 28, E 9, A 16, B 5, C 8, D 20. Six core starts, four recorded stops, empty tripwire, selftest 0, tools Check 0. Each was at BelowNormal in Windows PowerShell 5.1, on a fresh `jx-p08-*` root with a checked clone. Clone, selftest, run and Check all ran under the path shown.

Scenario G grew from 28 to 31 checks. The three new ones set the module path inside the scenario, so they do not depend on how the drill was launched. The before-drill used a copy of the harness without its "clone is at the T: HEAD" line, because the clone was deliberately older. That copy was deleted afterwards.

**Launch prerequisite.** New step 0 in P-08 section 6, and the same check in P-09 and the v1.1.8 runbook. It prints the version, repairs that window if needed and prints `Function` or `Cmdlet`, or errors. CONFIRMED by running it in 5.1 under both paths, in 7, and with no native module (error, exit 1). P-08 is now draft 3 and P-09 draft 2. The block check passes 25 of 25 in 5.1 and in 7, with its own file unchanged.

## 2. C2: browser diagnostics

`test_project_changes.py:184` now passes `browser_support.settle(proc, match is not None, 'project-test')`. The screenshot consumer in `test_system_monitor_browser.py` settles once, with its exit and file checks as the success condition, and passes the report to both existing assertions. Every functional assertion is kept.

| Check | Before | After |
|---|---|---|
| New guard `EveryConsumerSettles` | FAIL: `{'test_project_changes.py': (1, 0), 'test_system_monitor_browser.py': (2, 1)}` | OK |
| `JARVIS_BROWSER_DIAG` folder after the two test modules, 48 tests OK | `preview-*.netlog.json` and `project-*.netlog.json` left unsettled | Only `edge-times.jsonl` |

**A third consumer, found afterwards, not fixed.** `test_a_malformed_palette_link_is_ignored_safely` (`test_a109_sphere_browser.py:189`) calls `self.edge` and never settles, so its net log was left behind in run 4 (`palette-47748.netlog.json`). Codex's list missed it too. My `EveryConsumerSettles` guard counts text, so it cannot see a launch through a wrapper: **"every Edge launch is settled" is not true.** It is LOW, and I did not change it because CJ's ruling said to stop.

The failure path itself was not induced in these two consumers. `settle` and `report` are covered by `test_browser_support.py`.

The overbroad claim in `HANDOFF_20261106_v118_fixes.md` section 5, known limit 2, is corrected in place with a dated note.

## 3. Other scripts launched with `powershell -NoProfile`

`40_TESTS/ps51_module_path_probe.ps1` parses each script and resolves every command name under the mixed path, judging a cmdlet by its assembly. It runs none of them.

| Script | Result under the mixed path |
|---|---|
| `10_DOCS/P08_D8_GATE.ps1` | `Get-FileHash` MISSING: **fixed** |
| `70_LOGS/p08_drill.ps1` (gitignored harness) | `Get-FileHash` MISSING: **fixed the same way**. Its old form is kept as `p08_drill_run3.ps1` |
| `RECOVERY_TOOLS_PREFLIGHT_v118.ps1`, `RECOVERY_CLEAR_T_CACHES.ps1`, `rollback-jarvis.ps1`, `install-jarvis.ps1`, `jarvis-deploy-lib.ps1`, `jarvis-backup-lib.ps1`, `jarvis-install-lib.ps1`, `jarvis-task-lib.ps1`, `run-test-suite.ps1`, `jarvis-suite-lib.ps1`, `backup_crypto.ps1` | All names resolve to native code. No change |
| `70_LOGS/v117_tripwire.ps1`, parent of `v118_tripwire.ps1` | All names resolve to native code. `v118_tripwire.ps1` does not exist yet: the runbook prepares it at window open, so it needs the same check then |
| Pasted blocks in P-08, P-09 and the v1.1.8 runbook, run in the operator's window | `Get-FileHash` is the only real gap, used in 3, 2 and 3 lines. **Covered by step 0**, not by editing each line |
| `20_SRC/jarvis_tray/jarvis-tray.ps1`, launched by the Startup shortcut (`30_SCRIPTS/jarvis-install-lib.ps1:41`), and `20_SRC/jarvis_tray/jarvis-tray-lib.ps1`, which it dot-sources at line 17 | **Added 2026-11-06, audit L1.** All names resolve to native code. No change |
| `30_SCRIPTS/bootstrap-jarvis.ps1`, the bootstrap entry point (its own relaunch at line 215), also embedded in `30_SCRIPTS/Install-Jarvis.cmd` and launched from lines 8, 10 and 229 | **Added 2026-11-06, audit L1.** All names resolve to native code. No change |
| `20_SRC/jarvis_engine/project_dispatch_bridge.ps1`, launched by `20_SRC/jarvis_engine/project_process.py:94` | **Added 2026-11-06, audit L1.** All names resolve to native code. No change |

**The four added files, 2026-11-06, audit L1 of `60_AUDIT/AUDIT_20261106_v118_confirm2.md`.** Parser only: none of these programs was launched. The probe ran in Windows PowerShell 5.1, started through `cmd` so the module path really reached it. `PROBLEMS: 0`, exit 0, under PowerShell 7's folders first and under a native-only path. Control, same launch: the gate file showed `MISSING Get-FileHash`, so the mixed path did reach the child. Log: `70_LOGS/v118_ready_l1_probe.txt`, SHA-256 `d9271001d19a5cc060f97f58ce8b92c9bdea8b2bbaadc5e38e9eb3f058516d48`. Codex's own parser probe gave the same result. With these rows, this section lists every `-NoProfile` launch path the audit found. It does not claim to be a complete inventory of the repository.

Limits of the probe: it shows a name resolves, not that it works. **Name resolution does not prove real execution**, so the runtime behaviour of the four added files under a mixed path stays UNVERIFIED. It cannot see `& $variable` calls. The preflight's `Get-Volume` did really run under the mixed path, in both drill clones. The real scheduled-task and listener cmdlets did not.

**For CJ, not fixed: signed P-03 and P-07 and the v1.1.7 runbook have the same `Get-FileHash` lines in their pasted blocks.** They stay unchanged, as ruled. CONFIRMED: this PC's persistent `PSModulePath` is native only (Machine value native, User value empty), so a window started normally should not inherit the mixed path. UNVERIFIED: a real Start-menu window was not opened. The risk is a Windows PowerShell window started from inside a PowerShell 7 session through another program.

## 4. Full verification

Developer Mode read ON before and after every run.

| # | Commit | Launch | Outcome |
|---|---|---|---|
| 1 | `48b24e1` | Brief's form | **Stopped by me** after about a minute, to correct the gate comment. No failures. Not counted |
| 2 | `ea7fc56` | Brief's form | **Interrupted, not counted.** `^C` at about 11 minutes, no summary, 0 failures so far. CJ reports closing the window by accident |
| 3 | `ea7fc56` | Brief's form plus `/min` | **Completed, not clean:** 1,508 total, 6 failed, 15 skipped, exit 1, 1,892 s |
| 4 | `62a774d` | Brief's form, with `JARVIS_BROWSER_DIAG` set | **Completed, not clean:** 1,508 total, 1,491 passed, 15 skipped, **2 failed**, `EXIT CODE: 1`, 1,342 s. Clone cleanup succeeded, no `FIXTURE LEFTOVER`, the three file-symlink tests ok |

**Run 4's two failures are `test_every_node_double_click_and_shared_monitor` and `test_sphere_overlay_creation_requires_review_and_worker_route_is_shared`.** Both also failed in run 3, so under the standing rule this is a finding. Both passed alone 3 of 3 between those runs. Run 4 was not followed by more isolated reruns, because CJ's ruling says to stop and report.

**Do not trust the launcher's exit code.** `cmd /c start ... /wait` printed exit 0 on runs 2, 3 and 4, including the two whose logs say `EXIT CODE: 1`. Only the log's summary and `EXIT CODE` line count.

**Run 3's six failures.** One was mine: `test_no_setupclass_skips` caught my new test skipping in `setUpClass`. Fixed in `62a774d`, and 7 tests pass. The other five are M1, below. Under the failure rule all five passed alone 3 of 3, plus once under `/min`, so `/min` is not implicated. The test interrupted in run 2 passed alone 3 of 3.

**CJ's report on `^C`.** CJ reports closing a PowerShell window by accident twice. Run 2 is one. I stopped run 1 myself, so I read the other as the `^C` in Codex's first launch, whose cause Codex left UNVERIFIED. That reading is mine, and CJ has not confirmed it.

**Leftovers.** `jx-engine-*` folders in TEMP read 21 in Codex's count, 22 after run 1 and 23 after run 2. HYPOTHESIS: each stopped run left one. Neither was removed. Runs 1 and 2's clones were removed with the guarded `Remove-JarvisSuiteBase`.

### 4.1 M1: reopened by CJ, 2026-11-06 16:28 EST

**The ruling.** M1 is a confirmed finding under the standing rule: `test_everything_expanded` failed in two full runs, five browser tests failed in one, and the diagnostics captured `/shell.js` never reaching the server. It does not block v1.1.8 if the current full run is clean. If that run is not clean, the gate is unmet and CJ decides. It is v1.1.9 item #1, with CJ's observation that the sphere often takes about a minute to load, and whether BelowNormal priority under normal desktop load contributes (HYPOTHESIS). Plan: `10_DOCS/DESIGN_v119.md` section 1.1. This supersedes the 12:56 closure.

| Test (run 3) | Edge | Server's view | Console |
|---|---|---|---|
| `test_everything_expanded` | Exit 0, 2.75 s, DOM 51,095 | `/shell.js` never answered, 42 answered | `sphere.js:132`: `Cannot read properties of undefined (reading 'get')` |
| `test_hover_and_keyboard_reveal_labels` | Exit 0, 1.94 s, DOM 31,868 | Ten scripts never answered, `/controls.js` to `/sphere.js`, 32 answered | No page error |
| Private browser | Exit 1, timed out, 182.4 s, DOM 0 | Not recorded | None |
| System monitor | Exit 1, timed out, 181.3 s, DOM 0 | Not recorded | None |
| Worker management | Exit 1, timed out, 180.5 s, DOM 0 | Not recorded | None |
| **Run 4:** System monitor | Exit 1, timed out, 180.2 s, DOM 0 | Not recorded | None |
| **Run 4:** Worker management | Exit 1, timed out, 181.9 s, DOM 0 | Not recorded | None |

**A correction to the ruling's premise, for CJ.** CONFIRMED: `git diff v1.1.7 HEAD -- 20_SRC/jarvis_gui` touches only `README.md`, so no GUI code changed. But v1.1.8 did change these test files and `browser_support.py`, which now starts Edge suspended in a Job Object. The early-exit signature is in older logs, so it is pre-existing. **The three hangs are not shown to be pre-existing**, and they could come from the new runner. They account for about 9 of run 3's extra 11 minutes. M1 has not been observed on the installed v1.1.7.

Run 3 predates `JARVIS_BROWSER_DIAG` being set, so it has no net log. The reports above came from each test's failure message. Run 4 had it set, so both of its hangs have a report and a net log. Edge was ended at the bound, so `monitor-47748.netlog.json` is not complete JSON, and it needs a tolerant reader. I did not analyze it. The other `timed_out` entry in `edge-times.jsonl` is `fake`, a harness self-test that times out on purpose.

**What this means for the gate.** CJ's condition was a clean current run, and it was not. The hang is what now stands in the way: the early-exit shape did not appear in run 4, and the same two tests hung in both runs. HYPOTHESIS: the hang depends on what ran before them, since both pass alone. It is the shape not shown to be pre-existing.

## 5. Evidence

All in `70_LOGS`, gitignored. They hold fixture data and a fixture server's one-run token only.

**M1 captures, split by line range from run 3's log:**

| File | SHA-256 |
|---|---|
| `v118_m1_capture_1_everything_expanded.txt` | `8917301a75cbdbb08038fbb0101d99f1c4ce8fe5996b6903839896698a11c755` |
| `v118_m1_capture_2_hover_keyboard.txt` | `a5a3cfb67fb39bcb362c3fcec7ddb3b652f1039faf1e1cb76efc3fee53edd8dd` |
| `v118_m1_capture_3_private_browser.txt` | `690628bc5f5ec14861b43a3906244e0ef75ab952208630085548814da389ba72` |
| `v118_m1_capture_4_system_monitor.txt` | `ba71e94a162fc8a2e9dcf8083e9b3c367186814e660135b5f9b45785463a08d9` |
| `v118_m1_capture_5_worker_management.txt` | `38dfb411e86c70802390c3ed799565355da68fd5e2cf9cfcfdb3eb56f52e869c` |

**Suite logs and reruns:**

| File | SHA-256 |
|---|---|
| `v118_confirm2_suite_final.txt`: run 4, not clean | `1d3c46931ce7abf81d990399dc9292a5ef0195cbd2ef8acee54b4d7f8abb5cf0` |
| `v118_confirm2_suite.txt`: run 3, not clean | `cadbe4eb3852b4a73c6403bd54669bfba5842e8871c1e80f7afd30ee09e77c98` |
| `v118_confirm2_suite_interrupted.txt`: run 2 | `9e45b15062cd292bc3737312ffadd1927f89abd3b6be7cf1a7104474034dbc5c` |
| `v118_confirm2_suite_stopped.txt`: run 1 | `f40febc3df540e63da7d1b6b28c3e6f13e6380936c12ccb9fc87040750b5fcc8` |
| `v118_confirm2_browser_alone_1.txt` | `ee38fef881271b45cc88bd16033a92cd493e5616b0faa04ace076a26833b63b5` |
| `v118_confirm2_browser_alone_2.txt` | `9b5ac6d74d4f50aabf2b8ecf2d78b15d48e14702eb45ac56bcdd13f96cc16cac` |
| `v118_confirm2_browser_alone_3.txt` | `61f2e824be7b7682b8896c8cda24727c32f0c614a03cc1911b6d381bc49a4da8` |
| `v118_confirm2_browser_min.txt` | `19b9e31bb68fff9f908284975da32f3af2aa79f6b838b715baddcb414b52cdb9` |
| `v118_confirm2_dribble_1.txt` | `b8681c375d4ab912c02549e4981e5e7c1591102782483da97ae74841055edac7` |
| `v118_confirm2_dribble_2.txt` | `b0330b0d3fc26af79adb5e4049c8a43077049ee7d6772b902a5b6cd90735638d` |
| `v118_confirm2_dribble_3.txt` | `1732923361f5bd343a2e445bb99b1cb363abe22a5f0acf871badc676cbd78847` |
| `v118_confirm2_count_fix.txt` | `862109cb0510972dcd58bcd8ddfd483455c2c1b1aa5ca6be126a047429636959` |

**Run 4's diagnostics, in `70_LOGS/v118_confirm2_suite_diag`:**

| File | SHA-256 |
|---|---|
| `monitor-47748.txt` | `05bd189ea046fa67ec92a30b675de29cae4b124a4276610e7c4b0865df4ecd23` |
| `monitor-47748.netlog.json` | `19637de5bf652c044703f72c19bcdd2dd72d2d01cf0a5862b8476bb6983ee22d` |
| `create-47748.txt` | `a46a714b392924362d4653d6ed3ae767fe62fa925ebbfd8a1367ecc50dc446eb` |
| `create-47748.netlog.json` | `3b493b694871013e474a990b6d347960867084a0287f32ad52bbd0a5e9716b51` |
| `palette-47748.netlog.json`: a passing test, unsettled | `26d4f4008cad6028bbd08cfe0e6b04016ed27e613c9faab2d603522a6b3b9c03` |
| `edge-times.jsonl` | `6c8cbfe84b11d1c2df2f51a430887560be633b929435622b387d9951624f2bc8` |

**C1 and C2 before and after:**

| File | SHA-256 |
|---|---|
| `v118_confirm2_before_c1c2.txt` | `321923d894c93aa5e3e96c19ec4a09a2149a414dbf1e0e3fac26890859a755da` |
| `v118_confirm2_after_c1c2.txt` | `765c050bc236bfd620ff17f7c7febc774d6f9ff4eeab71934e2ece8b3a0df72d` |
| `v118_confirm2_before_browser.txt` | `ce5a63620c6ac67dd17cb247906a4c63455b53e5f07ff5d0d1a914c2125e71da` |
| `v118_confirm2_after_browser.txt` | `0d1f047520746541979875cc2ecea86319c4765ecf810efbbc27f1b82622958e` |
| `v118_confirm2_drill_before_console.txt`: G failed 20 of 31 | `9276816c062e927cf15bd33056784fbb204bc90b4a00313b1a38ce969498579c` |
| `v118_confirm2_drill_after_native_console.txt`: 121 of 121 | `28bcb232141cf9cc2862cfdf79148a82ace266f6ab728c48fa7e3cbdfb7b9a57` |
| `p08_drill_run4_console.txt`: 121 of 121, mixed path | `a21748e815c69288f5711c08b05bb16e247f175a17c8525464de2c29d3786707` |
| `p08_drill_results.json` | `27fc924fb2138ec50305afbac803ffba25d0f6a111417eb75b03573f4a136a65` |
| `p08_drill.ps1` | `acf8755670fdaec1769d0a79ef23c658ad55d59ff75dc06e8417e7e893f1f3b5` |
| `p08_drill_run3.ps1`: old harness | `9493ad50e5fcea9820d0ca18b8ce40b3286996e7bcd3b8e67590bce98ac728c1` |
| `p08_drill_results_run3.json`: old results | `b018cf588bd571ad8e9188e7eade4558a7a6db9f771336c000e5c0d73d965685` |
| `v118_confirm2_probe_mixed.txt` | `d892b8299ff61e418e47a9146610fd2c2714d171d52db71d1d95740d5f6b0e87` |
| `v118_confirm2_probe_native.txt` | `3bda365f9c11736eaa297d7fa0f2a3d5c7772d698ad8f9b8a5781d711690ef99` |

## 6. CONFIRMED, UNVERIFIED

**CONFIRMED:** everything in sections 1 and 2 with a result beside it, and section 4.

**UNVERIFIED, with the settling test:**

- Step 0 in a real Start-menu window: open one and paste it.
- Why pwsh's child differs: read pwsh's process-start code, or compare a child's environment.
- The gate on a real install: only a real D8 failure under an authorized recovery would show it.
- C2's failure path in these two consumers: force a missing marker and read the report.

- Whether the three 180-second hangs predate v1.1.8's runner: `10_DOCS/DESIGN_v119.md` section 1.1, step 2.

Audit items still open from Codex's section 6 stand as written: M1's cause (now reopened), a real Job Object failure, D8 and P-09 on the host, the P-09 failure matrix, staged D4, and signing.

## 7. State left behind

Developer Mode reads ON (1) and stays on for Codex, then CJ turns it off. Synthetic `jx-p08-*` roots and `jx-recovery-tools-*` clones from these drills remain in TEMP. `.aider*` files and `da` are untouched. No `C:\Jarvis` access, no `-Apply`, no real rollback or restore, no tags. Signed P-03, P-07 and the v1.1.7 runbook have no diff from `e95b1ea`.

## 8. Codex TARGETED CONFIRM prompt: REPLACED, do not paste

Use section 8 of `HANDOFF_20261106_v118_gate_ab.md`. This one uses the old launch form, which hides failures.

The prompt is ready as you asked, but it assumes a clean builder run, which does not exist. If CJ sends it anyway, its expected totals may not hold, and task 3 should add the palette consumer from section 2.

```text
TOOL: Codex   MODEL: GPT-6   EFFORT: high   ROLE: AUDITOR   MODE: read-only targeted confirm

You confirm the fixes to C1 and C2 of your report 60_AUDIT/AUDIT_20261106_v118_confirm.md, and nothing else.
Claude built them; you did not.

CJ'S RULING ON M1 (2026-11-06 16:28 EST)
M1 is REOPENED as a confirmed finding under the standing rule. It is v1.1.9 item #1, recorded in handoff
section 4.1 and 10_DOCS/DESIGN_v119.md section 1.1. It does not block v1.1.8 if a full run is clean. Do NOT
reopen M1 within v1.1.8 and do not investigate its cause. If a browser test fails in your run, follow the
standing rule and report it. Your only M1 task is task 3's check that the diagnostics capture works.

START
- Read AGENTS.md and RESUME.md. Confirm the T: volume label is exactly AITOOLS and you are in
  T:\010_AITOOLS\JARVIS-ENGINE. git pull --ff-only. Record HEAD. State your file, command and network access.
- Read 50_HANDOFF/HANDOFF_20261106_v118_confirm_fixes.md in full.

HARD LIMITS
- Read-only. Change no source, test, script, config or doc. The ONLY file you write and commit is
  60_AUDIT/AUDIT_<YYYYMMDD>_v118_confirm2.md. Commit and push that one file. Never force-push.
- Never access C:\Jarvis, not even reads. Never run the installer with -Apply. Never run
  rollback-jarvis.ps1 from 30_SCRIPTS or any rollback or restore against C:\Jarvis. Never create, move or
  delete a tag. No credentials, Credential Manager, DPAPI or secrets.
- Disposable work only in jx-* folders under %TEMP% or the suite's own clone.

STANDING TEST-RUN RULE (CJ, 2026-11-06)
Normal desktop use during test runs is allowed. Do not run another agent session on this repo, another
suite or build, or other heavy jobs at the same time. On any failure, re-run that test alone 3 times, then
the full suite once. The gate needs one complete clean full-suite run. The same test failing in two full
runs is a finding. Soft CPU limit: launch the suite at BelowNormal, in the form below, and run no stress
workloads. That launch can print exit 0 for a failed or interrupted run, so take the result from the log's
summary and EXIT CODE line only.

TASKS
1. Developer Mode must be ON for this run. Check it first, and say so. Run the full suite in the guarded clone:
     cmd /c start "" /belownormal /wait powershell -NoProfile -ExecutionPolicy Bypass -File 30_SCRIPTS\run-test-suite.ps1 -Log 70_LOGS\v118_confirm2_audit_suite.txt -CopyName v118-confirm2-audit
   Report total, passed, skipped, failed, the log's EXIT CODE line and its SHA-256. Expected: 1,508 total,
   1,493 passed, 15 skipped, 0 failed. Explain any skip beyond your earlier 15.
2. C1. Check these only:
   - Replay your own failing case: the documented gate launch, with PowerShell 7's module folders first in a
     PSModulePath that really reaches the child. A child started directly from pwsh may not show the failure,
     so start it through cmd or another non-pwsh parent, and prove Get-FileHash is hidden from a plain child.
   - The same with a native-only PSModulePath.
   - The hash check and its fail-closed behavior are kept: a wrong manifest stops at 'target manifest', and a
     failed native import stops the gate with exit 1.
   - Replay the full P-08 drill on disposable roots, on the same safety terms as your last replay. Expected:
     121 of 121, G 31. The harness is gitignored in 70_LOGS.
   - P-08 step 0, P-09 step 0, the v1.1.8 runbook's launch check, and P-08's gate blob pin against the repo.
   - Handoff section 3's list of other launched scripts: is anything missing?
3. C2. Check these only:
   - The two consumers attach the shared diagnostics, the screenshot consumer settles on success, and no
     functional assertion was dropped.
   - The corrected claim in 50_HANDOFF/HANDOFF_20261106_v118_fixes.md.
   - The diagnostics capture works: the five M1 capture files match their SHA-256s in handoff section 5 and
     come from the run 3 log, and a missing marker yields the report and a settled success leaves no net log.
     Force the failure only with a fake or made-up run, as test_browser_support.py does.
4. Confirm signed P-03, P-07 and the v1.1.7 runbook have no diff from e95b1ea, and 20_SRC and 30_SCRIPTS have
   no diff from e95b1ea, so the service pins stand.
5. Report any new issue these changes introduce.

The rest of the candidate is outside this confirm.

REPORT
Findings ranked CRITICAL, HIGH, MEDIUM, LOW, each with location, what happens, what should happen, evidence
and smallest fix. Label claims CONFIRMED, UNVERIFIED or HYPOTHESIS. Give the exact check that would settle
anything unverified. Name your model as far as you can attest it.

The report must start with this structure, because jarvis_release.py parses it:

## 1. Verdict

**<ONE OF: READY / READY WITH MINOR FIXES / NEEDS CORRECTIONS / NOT READY>**

Audited HEAD: <full 40-character SHA>

The qualifier accepts only the exact verdict READY in a tag. Give the verdict the evidence supports, not the
one that qualifies.

Commit and push that one file and confirm the push. Then tell CJ to turn Developer Mode off, and stop.
```

## 9. Next single action

Superseded: see section 9 of `HANDOFF_20261106_v118_gate_ab.md`.
