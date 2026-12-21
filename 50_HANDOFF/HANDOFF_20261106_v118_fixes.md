# Handoff: v1.1.8 audit fixes, P-08 draft 2, P-09 draft — 2026-11-06

Builder: Claude Code (Opus 5.5). Authority: CJ's decisions of 2026-11-06 and CJ's ruling of 12:56 EST capping M1. Auditor: Codex. Audit answered: `60_AUDIT/AUDIT_20261106_v118.md`, commit `691d351`.

**Result: M2, L1, L2 and limit 8 are fixed. M1 is closed as CJ ruled: not reproduced, now instrumented, cause UNVERIFIED.** A separate harness hang found while chasing M1 is fixed. The D8 branch and P-09 are written. Full suite: **1,502 total, 1,487 passed, 15 skipped, 0 failed, exit 0**, on the first complete run. Drill: **118 of 118 checks**. Nothing was tagged, released or installed. `C:\Jarvis` was not touched, not even read.

**Final code commit:** `fdf75ca81c7346d6d6bbefa641196829bc13fb53`. Later commits are docs only: `git diff fdf75ca HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` is empty. Trees: `20_SRC` `ccc0c43e19d8e9acce6e593935f21ad098989c4c`, `30_SCRIPTS` `fa19bd2887c77edd473d96331384080dc9336d36` (unchanged), `40_TESTS` `61df5b8e8b822800172cb8929c41f9721e8db746`.

**One surprise for CJ.** The brief said Developer Mode is off. It is **on**: the registry reads 1, and an unprivileged file symlink was created this session. So this suite shows 15 skips, not 18, and the three symlink security tests ran and passed. I did not change the setting. The confirm prompt expects it on. CJ turns it off after Codex's run.

## 1. Per finding

| Finding | What changed | Before | After |
|---|---|---|---|
| **M1** | Closed by CJ's ruling, section 2. Shared harness `40_TESTS/browser_support.py`: on a missing marker it records Edge's return code, run time, full DOM, what the server answered, scripts it never answered, and console lines. All nine Edge call sites use it. | Tail of stdout only, and a hang raised with no report | 0 missing markers. Load 20 of 20, no load 20 of 20. |
| **M2** | `_stop_many` keeps unexpected exceptions and interrupts from the stdin-close pass, runs every stop, then raises the first. Broken pipe stays ordinary. | A later process kept running | 6 new tests pass |
| **L1** | `Supervisor._confirm_exit`: no reference dropped and no `stopped` without a confirmed exit, on both the normal and the catch path. New `StopUnconfirmed`. A held service is still seen by the next poll. | `stop_all` succeeded, state `stopped`, run None | 7 new tests pass, kill-denied plus wait-timeout included |
| **L2** | P-08 section 10 and section 1 point 1 now say the code-only path does not replace or restore the DB or manager trees and keeps existing rows, while the normal stop, start and runtime still write, so contents are not byte-identical. Section 7.6 says the same. | "nothing in the database changes" | Wording fixed |
| **Limit 8** | `test_a109_local_ai.py:497` opened a connection and never closed it. It now uses `connect()`. The test asserts the folder is gone. | `FIXTURE LEFTOVER` | No warning in the suite: 0 lines |
| **Pins** | `repin_services.py --write`. Registry diff is 7 `sha256` lines only. | | `every service pin is current` |

Before and after logs, all in `70_LOGS` (gitignored):

| Log | SHA-256 |
|---|---|
| `v118_M2L1_before.txt`: 30 tests, 12 failing | `9b66efbfc416382b442ba793ec6f992db3afb00b3558890040b1accb43e2e59f` |
| `v118_M2L1_after.txt`: 30 OK | `428819b793df211efee84ba0bb14b40a2820ea2404c9b34659520ffdd498be11` |
| `v118_limit8_before.txt`: fails, with the leftover line | `a635dca2e357123d67a09d2ccf276aa0cb1464589fba50bc183722ae3b09edeb` |
| `v118_limit8_after.txt`: OK | `5a6b6655ad4bf6d1fdaec9f66b49d853aee488d57d1ccd4d12dff7bb2421ae80` |
| `v118_M1_harness_before.txt`: 3 errors | `ca3b4c5c0a352d69a6b2b118ffe2265b52d8a032f75741e412dc14098c44dc38` |
| `v118_M1_exitwait_before.txt`: 1 failure | `7da686cdf84cd6141ee01c02afc3c0ecec5559687213ffe05a4bb896c66e9cd0` |
| `v118_M1_exitwait_after.txt`: 10 OK | `346582d122ba6d2fe90ccf25c1338598386facecc16a84e74658fd74880801de` |

## 2. M1: not reproduced in 151 runs, now instrumented

**The cause of the missing marker is UNVERIFIED.** It did not recur in any run this session. Any future occurrence is captured in full: the failure message carries everything in section 1, and with `JARVIS_BROWSER_DIAG` set it also keeps Edge's network log.

**What the three recorded failures share (CONFIRMED from the old logs).** Codex's `test_unchanged_poll...`, the builder's `test_everything_expanded`, and an older `test_one_big_group_expanded`. The DOM is fully parsed, the app panels are filled, and `/sphere.js` never reached the server, so the page never built the sphere. In the two logs that show the timing, the run ended in 1 to 2 seconds, against about 4 for a passing `refresh` run. Codex's probe marker was absent, not empty, so that probe never ran at all. That points at script loading, not at the page being slow.

**Repetition data.** Each run is one whole test in its own process, from a clean clone, one at a time. `expanded` launches Edge twice per run. Load is 24 CPU spinners plus a disk-churn process on 20 logical CPUs, all inside the disposable clone folder, each exiting by itself. Busy % is whole-machine, from `GetSystemTimes`.

| Batch | Code | `refresh` | `expanded` | Busy %, median | Missing markers | Other failures | JSON SHA-256 |
|---|---|---|---|---|---|---|---|
| Baseline, no load | `134a8b9` | 20 of 20 | 20 of 20 | 64, 75 | 0 | 0 | `f8340fcc…` |
| Load | `134a8b9` | 18 of 20 | 18 of 20 | 100, 100 | 0 | 4, all `TimeoutExpired` | `cec21034…` |
| Accept stall 500 ms, every 5th, queue 5 | `134a8b9` | 6 of 6 | | not measured | 0 | 0 | `5ee9507d…` |
| Accept stall 1,500 ms, every 2nd, queue 5 | `134a8b9` | 5 of 5 | | not measured | 0 | 0 | `b24a201a…` |
| After fix, no load | `6650e88` | 10 of 10 | 10 of 10 | 61, 72 | 0 | 0 | `64f99e11…` |
| After fix, load, first attempt | `6650e88` | 9 of 10 | 3 of 10 | 100, 100 | 0 | 8, my own bug, below | `80ee5012…` |
| **After fix, load, corrected** | `fdf75ca` | **10 of 10** | **10 of 10** | 100, 100 | 0 | 0 | `b1bb4038…` |

Total: 151 test runs, 0 missing markers. After-fix counts are 10 per condition, as CJ allowed at 12:54.

**HYPOTHESIS tested and not supported:** an accept-loop stall overflowing the listen queue of 5. Stalls of up to 1.5 s lost no script in 11 runs. So `request_queue_size` was **not** changed, and no product code changed for M1. Whatever loses `/sphere.js` remains unknown.

**Limit on the load data.** In the first load batch, CPU fell from 100% to about 25 to 40% from run 17 on, with all 25 load processes alive. They were getting about 4 cores' worth, 12.1 CPU-seconds in 3 s. HYPOTHESIS: Windows confined them. The pipe hangs clustered in that stretch. The corrected batch stayed at 100%, so it did not revisit that exact condition. The unit test covers the mechanism itself.

### What was found and fixed instead: the pipe hang

The four `TimeoutExpired` failures were not Edge hanging. **CONFIRMED:** Edge's network logs were complete and well-formed, so Edge had shut down cleanly. Its `crashpad-handler` child outlived it and held the output pipes, so `subprocess.run` blocked. On a live instance, the test ended the moment that one idle handler was stopped: 253.2 s, matching the stop at 12:36:52. It was the test's own process, in a disposable `jx-engine-*` profile.

The wait is now deterministic and bounded. Output goes to files, Edge runs in its own Job Object, and the wait ends on the first of: Edge exits; the dump is complete plus a grace; or the deadline. A timeout gets the same report as a missing marker. Nothing retries, and every assertion is kept.

**The bound, sized from measured runs:**

| Measured, per Edge launch | Max | 180 s margin |
|---|---|---|
| No load, 30 launches | 11.12 s | 16.2x |
| Load, 46 launches over two batches | 36.56 s | 4.9x |
| Harsh stall probe | 62.8 s | 2.9x |

`EDGE_TIMEOUT_S` is 180. The old per-test limits were 60 to 180 s. `EXIT_GRACE_S` is 15, then `EXIT_WAIT_S` is 60 for a slow exit, so the worst case is 240 s for one launch. None of the 46 measured load launches, or 30 no-load ones, timed out.

**My own bug, disclosed.** The first after-fix load batch passed only 12 of 20. All 8 failures were the `proc.wait(10)` I had added, and none was a missing marker. Under load Edge finished, closed its network log at about 15 s, then took over 20 s to leave even after its job was ended. A test-first fix records that (return code None if nobody saw the exit) instead of raising. That batch is kept as evidence.

## 3. Full verification

| Run | Commit | Total | Passed | Skipped | Failed | Exit | Log, SHA-256 |
|---|---|---|---|---|---|---|---|
| **Final** | `fdf75ca` | **1,502** | **1,487** | **15** | **0** | **0** | `70_LOGS/v118_fixes_suite.txt`, `91e36563a65c71368c1ccf63e3f82cefcacef0ad9d8ff16037be556ab7e134ff` |

Guarded disposable C: clone, 13:41:51, 870.816 s, clone removed. It ran alone under the standing rule. Clean on the first complete run, so no re-run rule applied.

The count is 1,479 plus 23 new tests: 13 in `test_core_cleanup.py`, 10 in `test_browser_support.py`.

**The 15 skips, the same set as Codex's run:**

| Count | Tests | Why |
|---|---|---|
| 9 | Eight `test_gui_live` tests, `test_live_watcher_never_writes_to_t` | Need `JARVIS_GUI_LIVE=1` against the real AITOOLS root |
| 4 | `test_download_piper_voice`, `test_make_test_tracker`, `test_stt`, `test_tts` | Network, or packages and hardware not installed |
| 1 | `test_real_xlsx_in_temp` | `openpyxl` is not installed |
| 1 | `test_real_dry_runs_change_nothing` | A disposable copy is not on the AITOOLS drive |

With Developer Mode off, three more skip, making 18: `test_final_file_symlink`, `test_resume_symlink_refused_by_collection_and_serving` and `test_file_symlink_refused_where_supported`. All three show `ok` in this run, at log lines 1290, 1583 and 2778.

**Also CONFIRMED:** `db.py` and `default_config.json` have no diff from v1.1.7, and there are 22 migrations. Registry: `sha256` lines only. `FIXTURE LEFTOVER` lines in the log: 0.

## 4. Docs and the drill

| File | State |
|---|---|
| `10_DOCS/RECOVERY_PLAYBOOK_P08_ROLLBACK_v117.md` | Draft 2: L2 wording, D8 branch in sections 3.1, 6.1 and 7.6, pins moved. **DRAFT.** |
| `10_DOCS/P08_D8_GATE.ps1` | New, read-only, blob `36481d7e581c243381e3c269a6f5cdc69e50d13c`. It turns the branch's checkable conditions into 18 rows, so the drill runs the same file the playbook does. |
| `10_DOCS/RECOVERY_PLAYBOOK_P09_FAILED_APPLY_v118.md` | New. **DRAFT.** Adapted from signed P-07. Scope: start the existing task and verify rows 1-11. |
| `10_DOCS/RECOVERY_TOOLS_PREFLIGHT_v118.ps1` | `20_SRC` pin moved. Blob `0343b54c67c13c1f5289644de0affb21d6331fdb`. |
| `10_DOCS/RELEASE_v118_INSTALL_RUNBOOK.md` | P-08, P-09 and the standing test-run rule added. Still a draft, and none of its blocks has run. |

**Signed P-03, P-07 and the signed v1.1.7 runbook are not modified.** Blobs at HEAD: P-03 `2cb138823ca58f5963354eeae081954a4d4b9279`, P-07 `407201bd2a16de2698a32c2bd423254f73eec70c`.

**The D8 branch maps to Codex's advice, condition by condition:** saved D8 evidence (G1), verified current and target (G2, G3), stopped task and no surviving listener (G4, G5), intact and understood history with no temp leftover (G6, G7, G8), the post-previous predicate (G9), the complete attempt-matched pair (G10, G11), DB, pause and marker (G12 to G15), exclusive window (G18), CJ's decision (G19). Unknown current or unresolved history failure stays stop-and-report. The pair is tied to the attempt by the stamp, because deploy makes the backup name and the `scratch\u4-*` folder from one value.

**Drill, synthetic, same safety conditions:**

| Scenario | Result | Checks |
|---|---|---|
| Setup | PASS | 4 |
| **G. D8 gate, new** | PASS | 28: passes on the real forced state in both shells, stops at the right row on 21 changed states |
| I. D8 state and recovery | PASS | 28, 19 of them from draft 1 |
| E. Expected tags | PASS | 9 |
| A. Normal, code-only | PASS | 16 |
| B. Second run | PASS | 5 |
| C. Fall-through | PASS | 8 |
| D. Data restore | PASS | 20 |

118 of 118, six real core starts, four recorded stops, no tripwire. Hashes are in P-08 section 14.1.

**The first draft 2 run failed, and that mattered.** Scenario G failed 4 of 28. In PowerShell 5.1, `@(... | ConvertFrom-Json)` holds the whole array as one row, so the gate read a good history as bad and stopped. PowerShell 7 passed. It failed closed, but it would have blocked a real recovery in the shell CJ uses. Fixed, with the drill's own case, and re-run. `p08_drill_run2_console.txt` is kept. Draft 1's harness and results are kept as `p08_drill_draft1.*`, because their hashes are the ones Codex checked.

**Block check:** `70_LOGS/v118_block_check.ps1`, 25 of 25 in both shells, runs the exact P-09 step 2 and P-08 B2 and B4 blocks with every command mocked. It proves their decisions only.

## 5. Self-review

I re-read the diff `v1.1.7..HEAD`, and the audit-fix diff `691d351..HEAD` line by line, as an adversary.

**Do the tests fail without the fix? 16 of 16 mutants killed** (`70_LOGS/v118_fixes_mutants.py`, console SHA-256 `1126e06ae921d4808be320de59b18d63deb3f3e24848f5d39bbf05e0fa017139`): 4 for M2, 4 for L1, 7 for the harness, 1 for limit 8. The three controls passed first.

**Was anything weakened? No.** Seven `assertIsNotNone` lines were replaced by the same assertion with a richer message, and no test or skip was removed. Nine `timeout=` arguments moved into the one shared bound, so some tests can now wait longer: 60, 90 or 120 s became 180 s. That is a change in a limit, not in what is asserted.

**Access:** no production path, port, grant or permission changed. The production diff is `supervisor.py` and seven pins.

**Secrets:** the new report writes the DOM to the test log. It holds a fixture server's one-run token and fixture data only, and the logs are gitignored.

**Found and fixed during this work:** the harness's own `proc.wait(10)`; the gate's 5.1 array bug; D1 to D19 row names colliding with deploy stages, now G1 to G19; a miscount of 18 stop cases in P-08's evidence, now 21, caught against the log.

**Known limits, not fixed:**

1. M1's cause is unknown, so it can recur. It will then be a captured failure, and the standing rule says what to do.
2. Only `refresh` and `expanded` record requests and console output. **Corrected 2026-11-06 (audit C2):** the next sentence, as first written here, was too broad. At `fdf75ca` the project-edit test and the screenshot consumer attached no shared report. Both do now, see `HANDOFF_20261106_v118_confirm_fixes.md`. With that fix, the other Edge tests report return code, DOM and stderr tail.
3. Audit limits 1 to 7 stand as Codex assessed them.
4. In a core tick, `StopUnconfirmed` ends the core's run, through the existing failure path. See reading 3.
5. L1's real Job Object case stays UNVERIFIED, as Codex noted. `test_a_job_that_cannot_end_it_keeps_the_job_and_the_reference` uses a mock job. Do not read it as proving every unstoppable-process case.

## 6. CONFIRMED, UNVERIFIED, readings

**CONFIRMED:** everything above marked so, by running it this session.

| UNVERIFIED | Settling test |
|---|---|
| M1's cause | A captured recurrence |
| HYPOTHESIS: Windows confined the load processes | Sample each spinner's CPU and affinity across a long run |
| The D8 branch and P-09 on a real install | Authorized real recovery. For P-09: force D6, D7 and D8 on a disposable root, which needs its own authorization. |
| Staged D4 at this candidate | A staged run in the audit |
| P-09 section 3.1's rows, apart from the forced D8 row | The same forced-failure drill |
| Step 10b's combined gate | Mock each failing branch on a disposable fixture |
| `StopUnconfirmed` on a real Job Object | A bounded child and job failure test with independent PID liveness |

**Readings I took, each the conservative one:**

| # | Point | Reading | Why |
|---|---|---|---|
| 1 | "Deterministic wait for the marker" | Wait for the finished dump, not the marker text | `--dump-dom` writes once, at the end. A page with no marker must also end the wait, so it fails at once with its report. |
| 2 | Scope of the harness fix | All nine call sites, not two | Same pipe, same hang, and a gate run can hit any of them. Assertions unchanged. |
| 3 | "Explicit stop failure" | Raise `StopUnconfirmed` from `stop` and `stop_all` | Stop failures already raise, and in a tick that ends the core's run and retries in `shutdown`. Staying up would re-try a 15 s stop every tick beside a process it cannot confirm gone. |
| 4 | The failed stop's state | Stays `running`, held | An existing test pins this, and it is the truth |
| 5 | M1's product code | No change | The experiment did not support the queue theory, and changing it anyway would be guessing |
| 6 | "History understood" | CJ's row G8, not a script's | A script can read the file, not explain the failure |
| 7 | `database: restored` on the D8 branch | A stop | G12 means nothing should need restoring |
| 8 | Post-previous not v1.1.6 | Stop | Codex: "normally v1.1.6". Anything else is not the state reviewed. |
| 9 | After a failed start under P-09, or after the D8 branch | No hand-over to P-03 | Whether P-03 applies is CJ's fresh decision |
| 10 | P-09's table | Split the put-back row by `current` | v1.1.8 goes to P-08's branch, anything else stops |
| 11 | Developer Mode | Left as found, on | CJ's setting |

## 7. CJ's decisions needed

None blocks the confirm.

1. **Accept M1 closed with its cause unknown** after Codex's confirm, as your ruling expects. A recurrence is a captured failure under the standing rule.
2. **Developer Mode:** turn it off after Codex's run. It reads on now.
3. **P-08 section 1 points 1 to 3 and 5, section 12's dates**, and the proposed reading that the D8 branch is spent once the attempt is abandoned.
4. **P-09 section 1 and section 12's dates:** expiry 91 days after signing, review 60 days after signing.
5. **Reading 3:** an unconfirmed stop in a tick ends the core's run. Accept, or ask for it to be handled in the tick.
6. **Clear and scan:** confirm the runbook-step authorization for v1.1.8. Open from the build handoff.
7. **`DESIGN_v119.md` section 10:** still open, not needed yet.

## 8. State left behind

- All work pushed. No tag, no release, no install. `C:\Jarvis` not accessed. D66 stands. v1.1.7 is installed and unchanged, and P-03 stays live by CJ's ruling.
- Standing test-run rule recorded in `RESUME.md` and the runbook.
- **Folders.** Created and removed: `jx-m1-*` five times, `jx-p08-*` twice, `jx-recovery-tools-*` twice, `jx-v118f-*`, the suite's `jarvis-suite-copy`. My limit-8 "before" run left `jx-engine-v1t70u25`, holding one synthetic DB. I removed it with the project's guarded `remove_fixture`, after a `Remove-Item` of mine was blocked by a path guard and deleted nothing. Older `jx-*` folders, and Codex's `jx-v118-codex-*`, were not touched.
- A run rewrote the tracked `70_LOGS/system_monitor_fixture.png`, and I restored it with `git checkout`, as before.
- `.aider*` and `da` are untouched.

## 9. Codex TARGETED CONFIRM prompt, ready to paste

```text
TOOL: Codex   MODEL: GPT-6   EFFORT: high   ROLE: AUDITOR   MODE: read-only targeted confirm

You confirm the fixes to your v1.1.8 audit, 60_AUDIT/AUDIT_20261106_v118.md. Claude built them; you did not.

START
- Read AGENTS.md and RESUME.md. Confirm the T: volume label is exactly AITOOLS and you are in
  T:\010_AITOOLS\JARVIS-ENGINE. git pull --ff-only. Record HEAD. State your file, command and network access.
- Read 50_HANDOFF/HANDOFF_20261106_v118_fixes.md in full.

HARD LIMITS
- Read-only. Change no source, test, script, config or doc. The ONLY file you write and commit is
  60_AUDIT/AUDIT_<YYYYMMDD>_v118_confirm.md. Commit and push that one file. Never force-push.
- Never access C:\Jarvis, not even reads. Never run the installer with -Apply. Never run
  rollback-jarvis.ps1 from 30_SCRIPTS or any rollback or restore against C:\Jarvis. Never create, move or
  delete a tag. No credentials, Credential Manager, DPAPI or secrets.
- Disposable work only in jx-* folders under %TEMP% or the suite's own clone.

STANDING TEST-RUN RULE (CJ, 2026-11-06)
Normal desktop use during test runs is allowed. Do not run another agent session on this repo, another
suite or build, or other heavy jobs at the same time. On any failure, re-run that test alone 3 times, then
the full suite once. The gate needs one complete clean full-suite run. The same test failing in two full
runs is a finding.

TASKS
1. Developer Mode must be ON for this run. It read on when the builder finished. Check it first, and say so.
   Run the full suite in the guarded clone:
     powershell -NoProfile -ExecutionPolicy Bypass -File 30_SCRIPTS\run-test-suite.ps1 -Log 70_LOGS\v118_confirm_suite.txt -CopyName v118-confirm
   Report total, passed, skipped, failed, exit code and the log's SHA-256. Explain every skip. Expected: 1,502
   total, 1,487 passed, 15 skipped, 0 failed. The three file-symlink security tests must show ok.
2. Check these only:
   - M1: CJ capped this investigation and ruled it closed as "not reproduced, now instrumented", cause
     UNVERIFIED. Do not reopen the cause. Confirm the diagnostics exist and work, the wait is bounded and
     deterministic, the bound's stated margin agrees with the retained data, and no functional assertion was
     dropped. Check all nine Edge call sites.
   - M2: an interrupt at stdin.close() no longer skips later stops, broken pipe stays ordinary, the first
     failure is raised.
   - L1: no reference dropped and no "stopped" without a confirmed exit, kill-denied plus wait-timeout covered.
     Say whether handoff reading 3 is acceptable.
   - L2: the P-08 wording.
   - Limit 8: no jx-engine-* leftover and no FIXTURE LEFTOVER line.
   - The D8 branch in P-08 sections 3.1, 6.1 and 7.6, and 10_DOCS/P08_D8_GATE.ps1, against your section 5 advice.
     Replay the drill if you can, on the same safety terms as your last replay.
   - P-09 against signed P-07 and the code: scope, section 3.1's rows and line references, predicates, stops.
   - Pins: seven service pins current, registry diff sha256 only, the v1.1.8 preflight's pins and P-08's table
     agree with the repository, and signed P-03, P-07 and the v1.1.7 runbook are unchanged.
3. Report any new issue these changes introduce.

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

## 10. Next single action

CJ pastes the Codex prompt in section 9. Owner: CJ.
