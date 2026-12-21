# Handoff: v1.1.8 build, P-08 draft and drill, v1.1.9 design — 2026-11-06

Builder: Claude Code (Opus 5.5). Authority: CJ's five decisions of 2026-11-06. Auditor: Codex.

**Result: v1.1.8 is built and ready for Codex's audit.** Items 1 (L2), 2 (L1), 3 (K3), 4 (F-4/K2), 9, and suggestions (a) and (b) are done. Full suite at the final code: **1,479 total, 1,461 passed, 18 skipped, 0 failed, exit 0.** P-08 is drafted, and its drill passed every scenario, 81 of 81 checks. The v1.1.8 runbook and the v1.1.9 design are written. No schema change. Nothing was tagged, released or installed, and `C:\Jarvis` was not touched, not even read.

**Final code commit:** `ba28fef9d9cbf0bd5915698595e79475d86d487d`. Later commits are docs only. Trees at that commit and at the audited HEAD: `20_SRC` `0659a1c2ed8261a0bc85a9d74053e72ced6f34bd`, `30_SCRIPTS` `fa19bd2887c77edd473d96331384080dc9336d36`, `40_TESTS` `38c2ac40a1937a82e4cc5cb4b635525f68f14f7f`.

## 1. Per item

Each item was test-first: the "before" log shows the new test failing on the code as it stood.

| Item | Change | Files | Before | After |
|---|---|---|---|---|
| **1. L2** | `Core.recorded` is a small `RecentEvents` class: same 1,024 cap, and every read works on a copy taken under a lock. Existing readers need no change. | `core.py`, `test_core_event_retention.py` | 1 failure, 1 error. 1,727 of 2,000 reads raised. | 17 tests OK |
| **2. L1** | `shutdown` tries every step and always closes the DB. The first failure is raised, later ones ride on it as notes. A failure that ended the run stays the visible error. `_stop_many` stops every service even if one fails, and never reports a held process as stopped. | `core.py`, `supervisor.py`, `test_core_cleanup.py` | 13 new tests fail, 3 existing pass | 17 tests OK |
| **3. K3** | README sentence corrected to what the guard does | `20_SRC/jarvis_gui/README.md`, `test_gui_readme_wording.py` | 2 failures | 2 OK |
| **4. F-4** | `list_md` takes the link count from `lstat` and skips multiply linked files, and files that vanish or cannot be checked. A `DirEntry`'s stat reports `st_nlink` 0 on Windows, so the obvious fix would have hidden every file. | `project_guard.py`, README, `test_project_guard_list_md.py` | 4 failures | 122 tests OK, GUI sets included |
| **9. Expected tags** | `rollback-jarvis.ps1 -ExpectedCurrent -ExpectedTarget`, both required. Any mismatch, a malformed tag, or a leftover `history.json.tmp` refuses before the engine is stopped. | `jarvis-deploy-lib.ps1`, `rollback-jarvis.ps1`, `30_SCRIPTS/README.md`, new `test_rollback_expected.ps1` and `_ps.py`, callers in two existing tests | On v1.1.7's code, wrong tags simply rolled back | 50 checks in each shell, wrapper tests OK |
| **(b) Data path** | Success line ends `database: unchanged` or `database: restored`, through `Format-JarvisRollbackResult` | Same | 6 failures | OK |
| **(a) Exit code** | Installer exits 3 on `HEALTHY: NO`, in install and repair. The install stands. | `jarvis-install-lib.ps1`, `INSTALLER_DESIGN.md`, `30_SCRIPTS/README.md`, `test_install_scripts.ps1` | 3 failures | 99 checks in each shell |
| **Pins** | Seven service pins regenerated, twice. `registry.json` diff from v1.1.7 is exactly 7 `sha256` lines. | `registry.json` | | `every service pin is current` |

**Item 9's acceptance is real, not arranged.** A wrapper around the release tool makes only `switch` fail, so `Invoke-JarvisDeploy` hits a true D8 stop. The real rollback then recovers it: DB rows kept, target started, `previous` reads the earlier release. Wrong current, wrong target, unknown current, unrepaired temp file and the happy path are all covered, with zero-change checks on each refusal.

**The locked-DB route is proven.** The audit read that route and did not reproduce it. `test_locked_database_during_stop_is_the_reachable_route` uses a real file DB, a real `BEGIN EXCLUSIVE`, the real `Supervisor` and `Core.log`.

**`rollback-jarvis.ps1` was never run from `30_SCRIPTS`,** because `C:\Jarvis` is fixed in it. Tests run a copy in a `jx-*` folder beside a stub library.

**Commit slip, disclosed.** `92b104c` says it carries the F-4 fix, but it holds only the tests: my edit script failed and a chained commit ran anyway. `c81d7e1` is the fix and says so. I did not rewrite history. Later commits were gated on success.

Evidence logs, all in `70_LOGS` (gitignored): `v118_L2_*`, `v118_L1_*`, `v118_K3_*`, `v118_F4_*`, `v118_item9_*`, `v118_b_*`, `v118_a_*`, `v118_review_interrupt_*`, each `_before` and `_after`.

## 2. Full verification

| Run | Commit | Total | Passed | Skipped | Failed | Exit | Log, SHA-256 |
|---|---|---|---|---|---|---|---|
| Interim | `64960a0` | 1,478 | 1,459 | 18 | **1** | 1 | `v118_suite_1.txt`, `ecee66e25cb8baf010991b64f85deafeab4cbff8a8a85eb63f3fde0bf7e872d8` |
| **Final** | `1bc64f3`, code equal to `ba28fef` | **1,479** | **1,461** | **18** | **0** | **0** | `v118_suite_final.txt`, `31504cb5c1351bd44133869434f68cc640c8b130a372d653876df85cfec7466a` |

Both ran in the guarded disposable C: clone, and the clone was removed.

**The interim failure.** `test_a109_sphere_browser.SphereSelfTest.test_everything_expanded`: "the page wrote no self-test result". I was running other tests at the same time, which was my mistake.

- CONFIRMED: the class then passed 3 of 3 runs alone, and the test passed in the final suite on an idle machine. `jarvis_gui` changed only in README text. The same failure text is in an older log, `a109d_nonlive_a9c65e3_failed.txt`.
- HYPOTHESIS: headless Edge with software rendering misses its `--virtual-time-budget=9000` under load. I did not reproduce it under load on purpose. **Settling test:** run the class during a CPU-heavy job.
- So run nothing alongside the suite. I did not change the test.

**The 18 skips, the same set as v1.1.7's `v117_pretag_clean.txt` (diff empty):**

| Count | Tests | Why |
|---|---|---|
| 3 | `test_final_file_symlink`, `test_resume_symlink_refused_by_collection_and_serving`, `test_file_symlink_refused_where_supported` | File symlinks need Developer Mode, which is off. **These are security tests, and a gate is open: see section 7.** |
| 9 | Eight `test_gui_live` tests, `test_live_watcher_never_writes_to_t` | Need `JARVIS_GUI_LIVE=1` against the real AITOOLS root |
| 4 | `test_download_piper_voice`, `test_make_test_tracker`, `test_stt`, `test_tts` | Network, or packages and hardware not installed |
| 1 | `test_real_xlsx_in_temp` | `openpyxl` is not installed |
| 1 | `test_real_dry_runs_change_nothing` | A disposable copy is not on the AITOOLS drive. Step 6 of the runbook covers it. |

**Also CONFIRMED:**

- Schema: `SCHEMA_VERSION` 22, 22 migrations. `db.py` has no diff from v1.1.7.
- `default_config.json`: no diff.
- Registry: 7 `sha256` lines only.
- `git diff v1.1.7 HEAD --stat`: 30 files before this handoff. Code and tests are the intended set. The rest are docs, including v1.1.7's own record commits, which came after its tag.
- Signed blobs unchanged: P-03 `2cb13882…`, P-07 `407201bd…`. The v1.1.7 runbook's signature lines are unchanged.

## 3. Self-review

I re-read the whole diff as an adversary. What I checked: correctness; error paths; Windows path and junction handling; anything that widens access; secrets in logs; test quality.

**Do the tests really fail without the fix? Yes, 26 of 26.** I broke one guard at a time in a disposable clone and ran its tests, and all 26 mutants were killed (`70_LOGS/v118_mutation_console.txt`, SHA-256 `81494cee57dd247461bebaa09e1c8270571cff844f796b3eff387570901f1717`).

**Found and fixed, test-first:**

| Finding | Fix |
|---|---|
| `_stop_many` caught `Exception` only, so an interrupt during one stop left the others running, unlike `shutdown` | `BaseException`, with a new test. Before: failed. After: 17 OK. |
| `test_deploy_recovery.ps1` could end its `try` block on a missing command and still print `RESULT: PASS` with fewer checks. I saw it print 21 of 26. | Added a `catch` that fails the run |
| Over-long line in the wrapper's help text | Reflowed |

**Checked, nothing found:**

- Access: no path, port, grant or permission widens. `Test-JarvisHistoryTemp` only lists one name under the checked root. `list_md` can only list fewer files.
- Secrets: the new notes carry exception type and text, and no new log holds a credential.
- Junctions: the temp check lists names and follows nothing, so a dangling link counts as present.
- `-cnotmatch` and `-cne` are case-sensitive, and the tests prove it.
- `list_md` on the real T: `50_HANDOFF` lists 66 of 66 files, so nothing is hidden there.

**Known limits, not fixed, for Codex to weigh:**

1. `project_dispatch.close` still stops at its first failing job. `Core.shutdown` survives that, but later jobs in that one call are not stopped. The path is off in production (`INTEGRATION_PREVIEWS = False`), and the module is outside the item.
2. A service forced after a failed stop gets no `stop` row in the action log. The failure itself is raised.
3. A process still held is written as state `running` with no PID in the final status.
4. The rollback still exits 0 with `started: False` when the task is not installed. P-08 lists it as a stop.
5. The rollback's backup choice is unchanged: none found skips the data step silently, several takes the last by name. P-08 row 6 is the control.
6. A stop timeout inside a rollback reads `ROLLBACK FAILED (R1 stop): DEPLOY FAILED (D6 stop): ...`, because `Stop-JarvisEngineTask` is shared.
7. Between the script's read of the tags and its switch, a change is still possible. `switch` re-verifies, and the window rule covers the rest.
8. Each full suite run leaves one `jx-engine-*` folder in `%TEMP%` holding only a synthetic `jarvis.db`. This is old behaviour: 16 older ones are there. Two are from this session's runs.

## 4. P-08 and its drill

`10_DOCS/RECOVERY_PLAYBOOK_P08_ROLLBACK_v117.md`, **DRAFT.** Full results are in its section 14.1.

| Scenario | Result | Checks |
|---|---|---|
| Setup | PASS | 4 |
| I. D8 state, unknown current, temp file, recovery | PASS | 19 |
| E. Expected-tag refusals | PASS | 9 |
| A. Normal, code-only | PASS | 16 |
| B. Second run now refused | PASS | 5 |
| C. Fall-through now refused | PASS | 8 |
| D. Data restore, comes back paused | PASS | 20 |

No scenario is INCONCLUSIVE: all six core starts were real. Tripwire quiet. It passed on the first run.

**Differences from the P-03 drill.** The production fingerprint is gone, because this session forbade reading `C:\Jarvis`, so "production unchanged" is indirect evidence here. The tools ran from a real C: clone, which closes one of P-03's "not proven" items.

**New file:** `10_DOCS/RECOVERY_TOOLS_PREFLIGHT_v118.ps1`. The signed preflight has v1.1.7's pins inside it and must not change, so this is a copy with v1.1.8's pins. CONFIRMED: the signed preflight refuses a v1.1.8 clone, so the two cannot be mixed up.

## 5. Other documents

| File | State |
|---|---|
| `10_DOCS/RELEASE_v118_INSTALL_RUNBOOK.md` | DRAFT, every lesson of 2026-11-06 in, placeholders for release values. Its PowerShell blocks parse in both shells. **None has been run.** Step 10b's combined gate is new and UNVERIFIED. |
| `10_DOCS/DESIGN_v119.md` | Items 5 to 8, rollback effects, 10 questions for CJ. Docs only. |
| `10_DOCS/RELEASE_v117_INSTALL_RUNBOOK.md` | Decision 5: four of the five corrections were already in, from `022e5d2`. I added the fifth, the phone row, to the dated section. Signature lines untouched. |
| `10_DOCS/NEXT_CANDIDATE_PLAN_v118.md` | Status line added |

**Two findings in the design that the plans did not have:** the `CHECK` lists on `data_class`, `outcome` and `action_log.kind` mean new values would need table rebuilds, so the design adds none. And F-6 does need a schema change, a new table, which the plan left as "check when designing".

## 6. CONFIRMED, UNVERIFIED, readings

**CONFIRMED:** everything in sections 1 to 4 marked so, by running it this session.

**UNVERIFIED, with the test that settles each:**

| Item | Settling test |
|---|---|
| The three file-symlink security tests on this build | A suite run with Developer Mode on. Section 7. |
| Staged D4 at v1.1.8 | Runs during Apply, or a staged run in the audit |
| Rollback on a real install (K11's live part) | A CJ-authorized real rollback |
| The real wrapper with the real library and task control | The same |
| Step 10b's combined gate | Mock each failing branch on a disposable fixture |
| HYPOTHESIS: the browser test fails under load | Run the class during a CPU-heavy job |

**Readings I took, each the conservative one:**

| # | Point | Reading | Why |
|---|---|---|---|
| 1 | "Takes an expected tag" | Required at the library, blank refused. Not PowerShell `Mandatory`. | `Mandatory` would prompt in a recovery window. Blank fails closed instead. |
| 2 | "Unrepaired history temp file" | **Any** entry refuses, a plain file too | Codex said "unsafe", but the plan says refuse, and any leftover means a failed write nobody looked at. Cost: a real leftover blocks rollback until CJ rules. |
| 3 | Exit code for `HEALTHY: NO` | 3, in install and repair, including "not started" | Keeps it apart from 1 and 2 |
| 4 | Existing check pinning code 0 on amber | Changed to 3 | It pinned the behaviour CJ's decision replaces. Stricter, not weaker. |
| 5 | Existing rollback tests | Added the tags to their calls, assertions unchanged | The tags are now required |
| 6 | L1's file list | Also changed `supervisor.py` | "One service's stop raising" lives there |
| 7 | Interrupts during shutdown | Caught, all steps tried, then raised | "Tries every step" |
| 8 | "Final build commit" | Suite ran at `1bc64f3`, code trees equal to `ba28fef` | Docs had been committed after it |
| 9 | Drill and `C:\Jarvis` | No fingerprint, stand-in path in the hook self-test | "Not even reads" |
| 10 | Decision 5 | Added only what was missing | "If not already done" |
| 11 | D8 in P-08 | Not adopted, left uncovered | The plan keeps that for CJ |
| 12 | P-03's "any pinned file changing" | **Not triggered** by the HEAD change. See section 7. | The pins are git objects at a fixed commit |

## 7. CJ's decisions needed

1. **Does P-03 stay live?** P-03 expires if "any pinned file" changes. `30_SCRIPTS` changed at HEAD, but P-03 pins commit `8daf384` and clones it. CONFIRMED this session: the signed preflight, `-Mode Clone` and `-Mode Check` all work, and the clone's `rollback-jarvis.ps1` is the signed blob. I read this as not expired. **This is CJ's ruling to make:** if CJ reads it the other way, the installed v1.1.7 has no live rollback playbook.
2. **Developer Mode gate.** The three symlink security tests skip with it off, and the plan's gates require them to run. For v1.1.7 this needed Developer Mode on temporarily, which is CJ's action. Needed before the tag.
3. **Failed-Apply cover for v1.1.8.** P-07 was only for v1.1.7. Either a new playbook, or accept that a D6, D7 or D8 failure is uncovered.
4. **D8 branch in P-08.** Item 9 and the drill now give what Codex asked for. Adopt a separate branch, or keep it uncovered?
5. **P-08 section 1 points 1 to 3, and section 12's expiry and review dates.** All proposed.
6. **Reading 2:** accept that any `history.json.tmp` blocks rollback?
7. **Clear and scan:** confirm the runbook-step authorization for v1.1.8.
8. **`DESIGN_v119.md` section 10:** ten questions, not needed before the v1.1.8 audit.

## 8. State left behind

- All work pushed. No tag, no release, no install. `C:\Jarvis` not accessed.
- v1.1.7 is installed and unchanged. P-03 is live, subject to decision 1.
- D66 stands.
- **Folders.** Created and removed: `jx-v118-mutate-pc9r7le4`, `jx-p08-86e07a53`, `jx-recovery-tools-fbabfcd0fba4`, `jx-recovery-tools-028c064fe0bd`, and the suite's `jarvis-suite-copy` twice. Left in place: `jx-engine-xcwk29xl` and `jx-engine-5_azxzfe`, from the suites (section 3 limit 8). Older `jx-*` folders were not touched.
- A run rewrote the tracked `70_LOGS/system_monitor_fixture.png`, and I restored it with `git checkout`.
- `.aider*` and `da` are untouched.

## 9. Codex AUDITOR prompt, ready to paste

```text
TOOL: Codex   ROLE: AUDITOR   MODE: read-only review

You audit JARVIS-ENGINE candidate v1.1.8. Claude built it; you did not. This is the different-model
release audit under D68, D69 and A8.

START
- Read AGENTS.md and RESUME.md. Confirm the T: volume label is exactly AITOOLS and you are in
  T:\010_AITOOLS\JARVIS-ENGINE. git pull --ff-only. Record HEAD. State your file, command and network access.
- Read 50_HANDOFF/HANDOFF_20261106_v118_build.md in full, then 10_DOCS/NEXT_CANDIDATE_PLAN_v118.md and
  60_AUDIT/AUDIT_20261105_p03_p07_recheck.md task 8.

HARD LIMITS
- Read-only. Change no source, test, script, config or doc. The ONLY file you write and commit is
  60_AUDIT/AUDIT_<YYYYMMDD>_v118.md. Commit and push that one file. Never force-push.
- Never access C:\Jarvis, not even reads. Never run the installer with -Apply. Never run
  rollback-jarvis.ps1 from 30_SCRIPTS or any rollback or restore against C:\Jarvis. Never create, move or
  delete a tag. No credentials, Credential Manager, DPAPI or secrets.
- Disposable work only in jx-* folders under %TEMP% or the suite's own clone.

TASKS
1. Run the full suite in the guarded clone, with NOTHING else running on the machine:
     powershell -NoProfile -ExecutionPolicy Bypass -File 30_SCRIPTS\run-test-suite.ps1 -Log 70_LOGS\v118_codex_suite.txt -CopyName v118-codex
   Report total, passed, skipped, failed, exit code and the log's SHA-256. Explain every skip. Expected
   from the builder: 1,479 total, 18 skipped, 0 failed. The builder saw one load-sensitive browser failure
   when running other work alongside; do not take its explanation on trust.
2. Review the code diff v1.1.7..HEAD under 20_SRC, 30_SCRIPTS and 40_TESTS: correctness, error paths,
   Windows path and junction handling, anything that widens access, secrets in logs, test quality. Check
   that no existing test or guard was weakened, in particular the two changed callers in
   test_deploy_scripts.ps1 and test_deploy_recovery.ps1 and the changed assertion in
   test_install_scripts.ps1. Sample the mutation claim yourself on a disposable clone.
3. Confirm no schema change (version 22, no migration), the registry diff is sha256 values only, and the
   seven pins are current.
4. Check item 9 against your own D8 analysis (task 8): wrong current, wrong target, unknown current,
   unrepaired history temp file, and recovery from the D8 state with previous reading the earlier release.
   Say whether reading 2 in the handoff (any history.json.tmp refuses) is right.
5. Review 10_DOCS/RECOVERY_PLAYBOOK_P08_ROLLBACK_v117.md against signed P-03 and the code, and
   10_DOCS/RECOVERY_TOOLS_PREFLIGHT_v118.ps1 against the signed preflight. Check section 14.1's claims
   against the retained 70_LOGS files and their hashes. Say what the drill does not prove, and whether
   anything in P-08 overstates it.
6. Give your reading on handoff section 7 decision 1 (does P-03 stay live) as advice for CJ. Do not decide it.
7. Report each of the handoff's section 3 known limits as acceptable or not.

The v1.1.8 runbook and DESIGN_v119.md are not in scope, but report anything unsafe you notice.

REPORT
Findings ranked CRITICAL, HIGH, MEDIUM, LOW, each with location, what happens, what should happen,
evidence, and smallest fix. Label claims CONFIRMED, UNVERIFIED or HYPOTHESIS. Give the exact check that
would settle anything unverified. Name your model as far as you can attest it.

The report must start with this structure, because jarvis_release.py parses it:

## 1. Verdict

**<ONE OF: READY / READY WITH MINOR FIXES / NEEDS CORRECTIONS / NOT READY>**

Audited HEAD: <full 40-character SHA>

The qualifier accepts only the exact verdict READY in a tag. Give the verdict the evidence supports, not
the one that qualifies. Open gate to report honestly: the three file-symlink security tests skip with
Developer Mode off.

Commit and push that one file, confirm the push, and stop.
```

## 10. Next single action

CJ pastes the Codex prompt in section 9. Owner: CJ.
