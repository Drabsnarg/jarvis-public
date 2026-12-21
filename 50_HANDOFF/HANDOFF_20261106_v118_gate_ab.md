# Handoff: v1.1.8 gate diagnosis, launch form, third C2 consumer — 2026-11-06

Builder: Claude Code (Opus 5.5). Authority: CJ's decisions of 16:50 EST, all accepted. Follows `HANDOFF_20261106_v118_confirm_fixes.md`, whose C1, C2, M1 and evidence sections still stand. Its section 8 prompt is replaced by section 8 here.

**Result: THE GATE IS MET.** One complete clean full-suite run at BelowNormal, at `a938d64`: 1,510 total, 1,495 passed, 15 skipped, 0 failed, `EXIT CODE: 0`.

**The cause of the failures is still unknown.** The A/B experiment was clean in all 20 runs, so it could not separate the factors, and I changed no harness. M1 stays open as v1.1.9 item #1. It is intermittent, so it may recur in Codex's run. The clean run meets the gate and explains nothing.

The launch form as CJ wrote it still hid failures from a PowerShell prompt, so the standing form differs by one expression, section 2. The third C2 consumer is fixed.

**Final tested commit:** `a938d64884d6af3af8305a0e198c65e25c32f3b0`. Later commits are docs only. `20_SRC` and `30_SCRIPTS` have no diff from `e95b1ea`, so the service pins stand. Nothing is tagged or installed.

## 1. The A/B experiment (CJ's decision 1)

**Design.** Commit `ce7e729`. Each run was the four browser modules together (`test_a109_sphere_browser`, `test_private_access_browser`, `test_system_monitor_browser`, `test_worker_management_browser`): 11 tests, 17 Edge launches. Five repetitions per cell, 20 runs, in two disposable C: clones, with cell order rotated each repetition. CJ's normal desktop use went on, with no stress workload. Run from 16:58 to 17:41 EST.

- **Old arm:** v1.1.7's `subprocess.run` with pipes. The bound, net log, timing and report stayed the new harness's, so only the launch differed.
- **New arm:** `browser_support.py`'s Job Object runner, unchanged.
- **Both arms:** one measure-only timing probe, recording any request or DB phase of 1 s or more. Checked first with a fake 1.2 s stall, which it recorded as 1.187 s.
- **The classifier** was checked on logs with known answers: run 3 gave 3 hangs, 2 missing markers, 1 other; run 4 gave 2 hangs; run 2 gave incomplete.

### The 2x2 table

| Cell | Runs clean | Failures | Empty-DOM 180 s hangs | Missing markers | Edge launches | Edge median / max (s) | Requests 1 s or more / 5 s or more | Slowest request (s) | System load mean / max (%) |
|---|---|---|---|---|---|---|---|---|---|
| New runner, Normal | 5 of 5 | 0 | 0 | 0 | 85 | 5.59 / 11.92 | 19 / 0 | 1.50 | 53.6 / 93 |
| New runner, BelowNormal | 5 of 5 | 0 | 0 | 0 | 85 | 5.59 / 11.61 | 14 / 0 | 1.88 | 54.4 / 83 |
| Old launch, Normal | 5 of 5 | 0 | 0 | 0 | 85 | 5.61 / 12.14 | 25 / 0 | 2.02 | 58.4 / 88 |
| Old launch, BelowNormal | 5 of 5 | 0 | 0 | 0 | 85 | 5.59 / 11.67 | 30 / 0 | 1.81 | 59.4 / 91 |

Each group's unittest time was 110 to 119 s in every cell. No DB phase reached 1 s in any run. All 88 slow requests were `GET /api/workspaces`. The safety bounds were never used: nothing ended at 210 s, nothing left over, no watchdog.

### Conclusion

**CONFIRMED:** in this group, neither factor produced a failure. 20 of 20 runs were clean across 340 Edge launches. The new runner and BelowNormal, alone or together, are not sufficient. Timing is the same to within 0.02 s at the median.

**NOT established, and this limits everything above: the experiment could not separate the factors, because no cell failed.** It shows the failures need something only a full run has. It does not clear the new runner or priority inside a full run. Under decision 2 this is the "Neither" branch, so I changed no harness and propose no rule change. CJ decides.

**On "pre-existing", which the branch's wording assumes:** the evidence differs by shape.

| Shape | Pre-existing? |
|---|---|
| Early exit, scripts missing | CONFIRMED: it is in logs older than v1.1.8's harness |
| Empty-DOM 180 s hang | **Not shown.** I searched the retained `70_LOGS` and found no such hang before v1.1.8. The earlier `TimeoutExpired` failures were the crashpad pipe case, with Edge already gone. Retained logs are incomplete, so this is an absence of evidence, not proof it is new |

**A correlation against my own work, HYPOTHESIS.** Hangs occurred only in full runs that include `test_p08_gate_module_path.py`, added in this round, and every hung test runs after it in module order. Codex's two clean runs and the clean run at `fdf75ca` predate it. I can see no mechanism: it starts short child processes and leaves nothing running. The clean gate run included that module, which weakens this, but one clean run does not rule it out. Settling test: repeat full runs with that module excluded, and compare.

### New evidence: the hangs are the server stalling, not Edge

**CONFIRMED** from run 4's net logs. These were cut off where Edge was ended, so I read them line by line. Edge was not dead. It loaded the page, sent about 90 requests in the first seconds, and then waited on one fixture-server request:

| Hang | Stalled request | Took | Median request |
|---|---|---|---|
| `monitor` | `GET /api/runtime` | **65.9 s** | 0.004 s |
| `create` | `GET /api/workers/detail?node=site-finder` | **147.5 s** | 0.031 s |

The page then ran out of the 180 s bound with nothing dumped. So "empty-DOM hang" describes the symptom, and the layer that stalled is the Python fixture server, in the test process. The cause of the stall is unknown.

**Leads, all HYPOTHESIS:**

1. **Every request opens its own guarded DB connection:** a WAL switch that retries up to 30 s, `integrity_check`, and a `BEGIN IMMEDIATE` in `migrate()`, with a 30 s busy timeout. Both stalled requests use that path, and about 90 requests land at once. Against this: no DB phase reached 1 s in the A/B.
2. **The server shares a process with the test runner**, so something left running by earlier tests could starve it. That fits "only in a full run".
3. **Priority inversion.** At BelowNormal, Python stayed at BelowNormal (priority 6) while over half of Edge's process samples were at 8 or above, because Edge sets its own. The server is then the lowest-priority party. Against this: BelowNormal alone caused nothing here.
4. **`/api/workspaces` is a separate lead for CJ's one-minute sphere load.** It was the only request over 1 s on a tiny fixture tree, and on the real AITOOLS tree it reads much more. It has not been measured on the installed app.

**Next step I suggest, not done:** one full-suite run in a disposable clone with this same timing probe. It would show which layer stalls. It needs CJ's go, because it goes beyond the bounded experiment. Plan: `10_DOCS/DESIGN_v119.md` section 1.1.

## 2. Launch form (CJ's decision 3)

**The form as written still masks failures from a PowerShell prompt.** The calling shell expands `$LASTEXITCODE` inside the double quotes before the child starts, so the child runs `exit 0`. Measured with a tiny real failing unittest, run through `run-test-suite.ps1` and its `-Python` argument:

| Form | Shell | Deliberate failure returned | Pass returned |
|---|---|---|---|
| As written | cmd | 1 | 0 |
| As written | Windows PowerShell | **0, masked** | |
| As written | PowerShell 7 | **0, masked** | |
| `$` escaped with a backtick | Windows PowerShell and 7 | 1 | 0 (7) |
| **`exit (Get-Variable LASTEXITCODE -ValueOnly)`** | cmd, Windows PowerShell, PowerShell 7, Git Bash | **1 in all four** | **0 in all four** |

Python reported priority class `0x4000`, BelowNormal, in all 15 launches. Edge sets some of its own processes' priorities, so "children inherit" is true of Python and only partly of Edge, section 1.

**So the standing form uses the last row.** It is CJ's form with no `$` for a calling shell to expand. This is one deliberate change from what CJ wrote:

```text
powershell -NoProfile -ExecutionPolicy Bypass -Command "[System.Diagnostics.Process]::GetCurrentProcess().PriorityClass='BelowNormal'; & '.\30_SCRIPTS\run-test-suite.ps1' <args>; exit (Get-Variable LASTEXITCODE -ValueOnly)"
```

Run it from the repo root. It opens no new window, so there is no window to close by accident. Updated: RESUME's standing rule and the v1.1.8 runbook's step 3a, which ran plain and not at BelowNormal. The old form appeared only in RESUME and the previous handoff's prompt. Signed documents are unchanged. Evidence: `70_LOGS/v118_launch_neutral_results.txt`.

## 3. The third C2 consumer (CJ's decision 4)

`test_a_malformed_palette_link_is_ignored_safely` now settles, with its three DOM checks as the success condition, and passes the report to those three assertions. All five assertions are kept.

The guard now reads the code structure. A function that returns `run_edge(...)` counts as a launcher, so `self.edge(...)` is seen, and each launch must have a `settle` of the same variable in the same function. A new test proves it catches four misses: direct, through a wrapper, a second launch reusing one settle, and a dropped result.

| Check | Before | After |
|---|---|---|
| Guard, real test files | FAIL, naming only the palette test | OK |
| Guard self-tests | OK | OK |
| Palette test with diagnostics on | Left `palette-*.netlog.json` (run 4) | Only `edge-times.jsonl` |

## 4. The gate

Launched with the standing form, hidden, at BelowNormal, with `JARVIS_BROWSER_DIAG` on and Developer Mode ON. The returned code and the log's `EXIT CODE` line agree.

| Item | Result |
|---|---|
| Commit | `a938d64` |
| Total | 1,510 |
| Passed | 1,495 |
| Skipped | 15, the same 15 as before |
| Failed | 0 |
| `EXIT CODE` | 0 |
| Time | 922 s |
| Log | `70_LOGS/v118_gate_suite.txt`, SHA-256 `0595979e495c4f99683223cedbb6dd3ed145300d6a6d3541ffa593c1571b9923` |
| File-symlink security tests | All three ok |
| `FIXTURE LEFTOVER` lines | 0 |
| Clone cleanup | Succeeded |
| Edge | 24 launches. Real launches peaked at 11.42 s. The only timeout is `fake`, the harness self-test |
| Net logs left behind | None, so every launch in the run settled |

**Full runs side by side.** I cannot explain the difference from these:

| Run | Commit | Launch | Time | Browser failures |
|---|---|---|---|---|
| Codex 1 | `6bf7157` | `cmd /c start` | 1,216 s | 0 |
| Codex 2 | `6bf7157` | Hidden | 1,239 s | 0 |
| Run 3 | `ea7fc56` | `cmd /c start`, `/min` | 1,892 s | 5: 2 early exit, 3 hangs |
| Run 4 | `62a774d` | `cmd /c start` | 1,342 s | 2 hangs |
| **Gate** | `a938d64` | Standing form | 922 s | **0** |

All five were at BelowNormal with the new runner. So neither of those alone separates clean runs from failing ones, in full runs either.

## 5. Evidence

All in `70_LOGS`, gitignored. Each A/B run has `run.txt`, `meta.json` and `diag/` under `v118_m1_ab/<cell>_r<rep>/`.

| File | SHA-256 |
|---|---|
| `v118_gate_suite.txt`: the gate | `0595979e495c4f99683223cedbb6dd3ed145300d6a6d3541ffa593c1571b9923` |
| `v118_m1_ab/summary.json` | `3ca3b16bf5a936cf70b9a34d6bcd335e7575a6a1e5a54edd104d9d4b66a5ba70` |
| `v118_m1_ab/progress.txt` | `247ece9e61bfa1d7c0ab1ed73add79a5fb82d7024148cae1e719e967efa265dd` |
| `v118_m1_ab.ps1` | `e5c6bdb04f7726eeec94f85196d959cfa4c7c36965b51bdc33ce730d64906436` |
| `v118_m1_ab_one.ps1` | `b37f031a4b9485be99114f57463b1f3362fc21afeea59ca4ef75f3d2e15d5985` |
| `v118_m1_ab_legacy.py.txt` | `8b6ad569035acdf6e600f23c972734d27ae484cb6f2a58966b85d64de7096cd4` |
| `v118_m1_ab_probe.py.txt` | `8b4d225d0ca76f2ebd2de3ad7179469cf58252fb5652cfbf8a033708873848e8` |
| `v118_m1_ab_parse.py` | `18da58d94b61b3f1488eaf9ab95553fde422a074a315ef22fb2c1e3bf1c5ad3e` |
| `v118_launch_neutral_results.txt` | `f317e66f7a3e286179e4d7f598f8b2e68b588330522a08345368f8cdfa757328` |
| `v118_c2_guard_before.txt` | `892e6000605d7feeeadc5f432ebd15b592e5e4e12545617fc43e8ace76d7f710` |
| `v118_c2_guard_after.txt` | `6479902f99451fadccc5f02bd3c477c317f3397c616e9a1c796227e3f555c51b` |

A one-run shakedown, in `v118_m1_ab_shake`, ran before the probe was added and is not counted. It was clean.

## 6. CONFIRMED, UNVERIFIED

**CONFIRMED:** sections 1 to 3 where a result is shown, and section 4.

**UNVERIFIED, with the settling test:**

- Why the server stalled: a full-suite run with the timing probe.
- Whether the new runner or priority matters inside a full run: the same 2x2, in full runs, which is about 8 hours for five repetitions.
- Whether `test_p08_gate_module_path.py` is related: full runs without it.
- Whether the empty-DOM hang predates v1.1.8: the same runs at the v1.1.7 tag's tests.
- What makes the sphere slow on the installed app: time `/api/workspaces` there.

## 7. State left behind

Developer Mode reads ON (1), for Codex, then CJ turns it off. The A/B clones remain in `%TEMP%\jx-m1ab-*`. `.aider*` files and `da` are untouched. No `C:\Jarvis` access, no `-Apply`, no real rollback or restore, no tags. Signed P-03, P-07 and the v1.1.7 runbook have no diff from `e95b1ea`.

## 8. Codex TARGETED CONFIRM prompt

Ready to paste: the gate is met. It replaces the prompt in `HANDOFF_20261106_v118_confirm_fixes.md`.

```text
TOOL: Codex   MODEL: GPT-6   EFFORT: high   ROLE: AUDITOR   MODE: read-only targeted confirm

You confirm the fixes to C1 and C2 of your report 60_AUDIT/AUDIT_20261106_v118_confirm.md, and nothing else.
Claude built them; you did not.

CJ'S RULING ON M1 (2026-11-06 16:28 EST)
M1 is REOPENED as a confirmed finding under the standing rule. It is v1.1.9 item #1, recorded in
50_HANDOFF/HANDOFF_20261106_v118_gate_ab.md and 10_DOCS/DESIGN_v119.md section 1.1. Do NOT reopen M1 within
v1.1.8 and do not investigate its cause. If a browser test fails in your run, follow the standing rule and
report it. Your only M1 task is task 3's check that the diagnostics capture works.

START
- Read AGENTS.md and RESUME.md. Confirm the T: volume label is exactly AITOOLS and you are in
  T:\010_AITOOLS\JARVIS-ENGINE. git pull --ff-only. Record HEAD. State your file, command and network access.
- Read 50_HANDOFF/HANDOFF_20261106_v118_gate_ab.md and HANDOFF_20261106_v118_confirm_fixes.md in full.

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
the full suite once. The gate needs one complete clean full-suite run at BelowNormal. The same test failing
in two full runs is a finding. Soft CPU limit: launch the suite in the form below, and run no stress
workloads. The old cmd /c start form hid failures and must not be used. Take the result from the log's
summary and EXIT CODE line as well as the returned code.

TASKS
1. Developer Mode must be ON for this run. Check it first, and say so. From the repo root, run the full suite
   in the guarded clone:
     powershell -NoProfile -ExecutionPolicy Bypass -Command "[System.Diagnostics.Process]::GetCurrentProcess().PriorityClass='BelowNormal'; & '.\30_SCRIPTS\run-test-suite.ps1' -Log 70_LOGS\v118_confirm2_audit_suite.txt -CopyName v118-confirm2-audit; exit (Get-Variable LASTEXITCODE -ValueOnly)"
   Report total, passed, skipped, failed, the log's EXIT CODE line and its SHA-256. Expected: 1,510 total,
   1,495 passed, 15 skipped, 0 failed. Explain any skip beyond your earlier 15.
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
   - Section 3 of HANDOFF_20261106_v118_confirm_fixes.md, the list of other launched scripts: is anything missing?
3. C2. Check these only:
   - All three consumers attach the shared diagnostics: the project-edit test, the screenshot consumer and the
     palette test. Each settles on success, and no functional assertion was dropped.
   - The guard in test_browser_support.py sees a launch through a wrapper.
   - The corrected claim in 50_HANDOFF/HANDOFF_20261106_v118_fixes.md.
   - The diagnostics capture works: the five M1 capture files match their SHA-256s in section 5 of
     HANDOFF_20261106_v118_confirm_fixes.md and come from the run 3 log, a missing marker yields the report, and
     a settled success leaves no net log. Force the failure only with a fake or made-up run, as
     test_browser_support.py does.
4. The launch form: a deliberately failing tiny run returns non-zero from a PowerShell prompt and from cmd, and
   python runs at BelowNormal. run-test-suite.ps1's -Python argument takes a stand-in.
5. Confirm signed P-03, P-07 and the v1.1.7 runbook have no diff from e95b1ea, and 20_SRC and 30_SCRIPTS have
   no diff from e95b1ea, so the service pins stand.
6. Report any new issue these changes introduce.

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

CJ pastes the Codex prompt in section 8. Owner: CJ.
