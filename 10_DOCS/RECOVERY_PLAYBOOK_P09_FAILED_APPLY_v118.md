# Recovery playbook P-09: start v1.1.7 after a failed v1.1.8 Apply

**SIGNED by CJ (Christopher Dreher), 2026-11-06.** See section 14.

| Field | Value |
|---|---|
| ID and version | P-09, draft 4 (2026-11-06). Draft 2 added step 0, the launch check from confirm finding C1. Draft 3 recorded CJ's decisions of 2026-11-06 20:02 EST and filled the pins. Draft 4 restores section 12's readings at CJ's direction of 20:26 EST and moves the tools pin to the D90 commit. Neither changes a step or condition. |
| Authority | Session B section 10.3, playbook entry format. Ratified rule A2 and ADR-037/062/117. CJ's decision 3 of 2026-11-06. |
| Item | Roadmap 1-1, the recovery playbook register |
| Author | Claude Code (builder), docs-only |
| Status | **SIGNED by CJ, 2026-11-06.** Codex reviewed draft 1 against signed P-07 and the code in `60_AUDIT/AUDIT_20261106_v118_confirm.md`, and checked draft 2's step 0 in `AUDIT_20261106_v118_confirm2.md`: READY WITH MINOR FIXES, nothing above LOW. Codex did not review drafts 3 and 4: CJ's sign-off rule takes no further round for a verdict with nothing above LOW. CJ signed draft 4 on 2026-11-06: blob `776d294ad5f1a45e3ff0bbe9ed581a5f83ad7f42`, SHA-256 `44d90414fa550f96a42e58fcc2c6b62916ac61cca00d50640eae7a735638eafe`. Recording the signature changed this file's blob. **No drill covers this playbook** (section 14.1), and no step here has been run on a real install. |
| Based on | Signed P-07 draft 3, blob `407201bd2a16de2698a32c2bd423254f73eec70c`, unchanged by this draft. Section 1.1 lists what changed. |

**This playbook restarts a known version that is already current. It changes no version, and it can never ship one.**

## 1. Points for CJ before signing

**All four points ACCEPTED by CJ, 2026-11-06 20:02 EST.**

1. **Scope, set by CJ, 2026-11-06.** Start the existing v1.1.7 task through the normal mechanism and verify 1-6 rows 1-11. Nothing else. Any uncovered case means stop and report.
2. **Not every D6 or D8 failure is covered.** Section 3.1 shows the D6 stops where Jarvis may still be running, and the D8 stops that leave `current` on v1.1.8 or unknown. The first of those is P-08's D8 branch, when CJ has signed P-08. An unknown `current` stays stop-and-report.
3. **Expiry and review date.** Set by CJ. Section 12 holds CJ's exact wording.
4. **Nothing here has run on a real install.** No failure at D6, D7 or D8 has been induced on any copy (section 14.1). Signing means CJ accepts that, as CJ did for P-07.

### 1.1 What changed from P-07

| Change | Why |
|---|---|
| Every release value moves one step: `current` is v1.1.7, the failed Apply is v1.1.8, and the `previous` predicate is `v1.1.6` | v1.1.7 is the installed release |
| Tools come from `RECOVERY_TOOLS_PREFLIGHT_v118.ps1` and the commit P-08 pins | The signed preflight holds v1.1.7's pins and must not change |
| The target has a different-model audit | v1.1.7 is audited READY, unlike v1.1.6, so P-07's acceptance paragraph does not arise |
| D8 with `current` on v1.1.8 points to P-08's D8 branch, not "uncovered" | CJ's decision 2 of 2026-11-06. P-09 itself still does not cover it. |
| The stale line references of P-07 are re-read at the candidate | `jarvis-deploy-lib.ps1` changed in v1.1.8 |
| Section 3.1's note on the installer's exit code | v1.1.8's installer exits 3 on `HEALTHY: NO`, which is not a failed Apply |
| Section 11 says P-03 is not pre-approved after a failed start | With `current` on v1.1.7, P-07's reason ("`current` is not v1.1.7") no longer holds |

## 2. Pinned target

Nothing is switched. The target is the v1.1.7 that `current` already points at.

| Item | Value | Status |
|---|---|---|
| Tag | `v1.1.7`, annotated tag object `0b8e0c87b78b126aa22713ac90b12ebfeda74199` | CONFIRMED from the repo |
| Commit | `562a62c15b376543211185c55317de1ec206fb97` | CONFIRMED |
| Audited source | `2b4f0a8f582b17761b3a2c3492403c5068c43117`, tests 1,448 | CONFIRMED from repo records |
| Expected `MANIFEST.json` SHA-256 | `2b519935e6e65e5c14c00438e51b16f3e8b0c5319b5f51588851a07a8421bac9` | CONFIRMED on 2026-11-06 by step 11 of the v1.1.7 runbook. Section 4 re-checks it. |
| Schema | 22 | CONFIRMED in source |

### Pinned tools

**All of these run from a fresh clone, not from the T: checkout,** for the reasons in P-03 section 2. Pinned commit: `91ff152318d13a5e5ef7d354b1a915a48289dc4e`, the same commit P-08 pins. The values below were read at that commit on 2026-11-06 and all match.

| File | Git blob |
|---|---|
| `30_SCRIPTS/jarvis_release.py` | `f6e2d62d7a2186a9a000184b2becc39b94d2b6ca`, unchanged since v1.1.7 |
| `10_DOCS/P03_POST_CHECKS.py` | `0c4e593eacb84b5d5d8b4a941dff631c219e48a4` |
| `10_DOCS/INSTALLED_STATE_CHECK_1-6.py` | `0d64fbc609b8e571289ebec4c1a0a40afa0bf72f` |
| `10_DOCS/RECOVERY_TOOLS_PREFLIGHT_v118.ps1` | `0343b54c67c13c1f5289644de0affb21d6331fdb` |

**`-I -B` is not source-only execution.** The clone control and its limits are in P-03 section 2. Two limits matter here. The 1-6 check imports `jarvis_engine` from `C:\Jarvis\current\20_SRC`, the same installed code the engine runs, and `verify` skips `__pycache__` there. The Python install itself is not pinned.

## 3. Trigger predicate

**All of these must be true:**

- `install-jarvis.ps1 -Tag v1.1.8 -Apply` printed a `DEPLOY FAILED (D6 stop)`, `DEPLOY FAILED (D7 backup)` or `DEPLOY FAILED (D8 switch)` line, then `INSTALLED: NO`.
- That line matches a row marked **Yes** in section 3.1.
- A fresh read shows `current` is v1.1.7 and the `JarvisEngine` task is not running.
- CJ has decided to start v1.1.7.

**Not triggers:** a failure at D0 to D5 (v1.1.7 was never stopped), D9 (automatic recovery ran, and it marks v1.1.8 failed), a successful install, an install that finished with `HEALTHY: NO` (exit 3: use P-08), a crash or closed window with no `DEPLOY FAILED` line, or any data problem.

**Uncovered cases.** Any case P-09 does not cover means **stop, take no pre-approved action, and report to CJ.** That includes every **No** row of section 3.1, the conditional D6 row when the task may still be running, and anything section 3.1 does not list.

### 3.1 What each stop leaves behind

From reading the code at the candidate. **None of this has been exercised on a real install.** Line numbers are in `30_SCRIPTS/jarvis-deploy-lib.ps1` unless named.

| Stop | Message ends | Code | Engine | `current` | Backup and other leftovers | P-09? |
|---|---|---|---|---|---|---|
| D6, `current` unreadable | `the current release could not be read: <why>` | `:148-149` | **Not touched: the stop was never reached.** Probably still running. | Unknown | None | **No.** Report. |
| D6, stop failed or timed out | `; current is <read back>` | `:151-153`, from `:347` or `:350` | **Unknown.** After the 60 s timeout the task can still be running. The message reads `DEPLOY FAILED (D6 stop): DEPLOY FAILED (D6 stop): ...`, because the inner failure is wrapped. | As printed | None | **Only if** a fresh read shows the task is not running. |
| D7, DB backup failed | `<reason>; Jarvis is stopped and current is <read back>` | `:156-160`, `jarvis_release.py:471-497` | Stopped | v1.1.7 | A refusal before the copy leaves no file. A failure during the copy can leave a partial `backups\jarvis_<time>_pre-v1.1.8.db`, which nothing cleans up. | Yes |
| D7, manager snapshot failed | `manager files could not be saved; Jarvis is stopped and current is <value from D6>` | `:163-167`, `manager-recovery.py:26-37` | Stopped | v1.1.7. **The message is not a read-back:** it reuses the value read at `:150`, so section 4 reads it fresh. | A complete `.db` backup. The companion `.manager.zip` and the `C:\Jarvis\deploy-snap-<id>\` work folder depend on where the snapshot failed: either can be absent, partial or complete, and the work folder may hold a plain copy of Jarvis data. List and keep whatever exists. **Never use it as a recovery input in P-09.** | Yes |
| D8, refused before any change | `...; nothing was changed (current is v1.1.7); Jarvis is stopped and current is v1.1.7` | `:170-173`, `jarvis_release.py:380-390` | Stopped | v1.1.7 | Complete backup pair | Yes |
| D8, failed after the retarget, put back | `...; current was put back to v1.1.7; Jarvis is stopped and current is v1.1.7` | `jarvis_release.py:396-403,407-423` | Stopped | v1.1.7 | Complete backup pair. `releases\history.json.tmp` can remain (`:432-435`). | Yes |
| D8, put-back failed or did not hold, `current` on v1.1.8 | `putting current back failed ...` or `putting current back did not hold ...`, naming v1.1.8 | `jarvis_release.py:415-423` | Stopped | **v1.1.8** | Complete backup pair | **No.** P-08 section 3.1 is the branch for this, if CJ signed it. Otherwise stop and report. |
| D8, put-back failed or did not hold, anything else | The same lines, naming anything but v1.1.8 | `jarvis_release.py:415-423` | Stopped | **Unknown** | Complete backup pair | **No.** Uncovered: stop, take no pre-approved action, and report. |

**True of every Yes row:**

- **The database is unchanged by the failure.** The backup only reads it (`jarvis_release.py:490-496`), and v1.1.8 never started.
- `releases\v1.1.8` exists, promoted at D5, and blocks a re-run (`jarvis-deploy-lib.ps1:129`). The `scratch\u4-v1.1.8-<time>` folder stays.
- `history.json` gained no v1.1.8 switch row, because the history write is the last step of a successful switch. `previous` should therefore still print `v1.1.6`. v1.1.8 is not marked failed, because `mark-failed` runs only in the D9 recovery (`:244`).
- Shortcuts, `jarvis.cmd`, the user PATH and the tray were not touched, because they come after deploy (`jarvis-install-lib.ps1:516-529`). The failed run still writes its log, `C:\Jarvis\logs\install_<time>.txt` (`:548`).
- **Nothing restarts Jarvis by itself until the next logon.** The tray has no task start. The task's restart-on-failure does not apply to a stopped task, so far as the code shows (HYPOTHESIS). Its logon trigger does apply (`jarvis-task-lib.ps1:35`), so signing out and in would start v1.1.7 outside this playbook. Section 4 row 6 then stops P-09.

## 4. Preconditions

Run the read-only commands in section 6, step 1. Every row must pass.

| # | Check | Required |
|---|---|---|
| 1 | Volume | T: is labeled exactly `AITOOLS` |
| 2 | Tools | The preflight blob matches section 2, `-Mode Clone` ends with the folder path and exit 0, and the helper blobs match section 2 |
| 3 | Failure line | The saved Apply output matches a **Yes** row of section 3.1 |
| 4 | Current release | `current` prints `v1.1.7` |
| 5 | Installed integrity | `verify --dir C:\Jarvis\current` prints `VERIFIED`, and `MANIFEST.json` matches section 2 |
| 6 | Task | `JarvisEngine` exists and its state is `Ready`. If it is absent, unknown, running or anything else, do not start anything: stop and report. |
| 7 | Database | `schema` on the live DB prints `ok 22` |
| 8 | No restore in progress | `C:\Jarvis\home\manager-restore.json` does not exist |
| 9 | Engine state | `pause` in the post-checks output is `running` or `running (no row)`, as the approval request recorded it. If it is `paused` or `killed`, stop: row 14 of section 7 could not pass, and P-09 never resumes. |
| 10 | Node restrictions | `node_restrictions` is recorded, and every entry is reported to CJ. A `failed_marks` or `own_pauses` entry on the `dashboard` node or one of its ancestors would keep health from reaching 200. Tell CJ before step 2, and stop unless CJ accepts ending at a section 8 stop. An entry on any other node does not prevent health (`control.py:80-84`). This row does not authorize resuming any node. |
| 11 | No stale listener | Nothing is listening on 8765, or on the private port if private access is enabled. A listener here means something survived the stop: stop and report. |
| 12 | Exclusive window | CJ confirms one maintenance window: no other release, restore, cleanup, repair or agent session on `C:\Jarvis` or the T: repo until P-09 ends, and no sign-out. If that cannot be assured, stop. |

## 5. What the start does

`Start-ScheduledTask -TaskName JarvisEngine` is the same call `Start-JarvisEngineTask` makes (`jarvis-deploy-lib.ps1:363`). The task runs `C:\Jarvis\current\20_SRC\jarvis_engine\run_jarvis.py --home C:\Jarvis\home core` with `-I -B` (`jarvis-task-lib.ps1:23-24`). The core logs `core_start` with `release=v1.1.7`, then starts its autostart services.

P-09 writes nothing itself. The running engine writes to its own database as usual.

## 6. Exact bounded steps

CJ runs these on the local PC, in one PowerShell window, so the variables carry through.

**Step 0: launch check.** Run this first, in the same window.

```powershell
$PSVersionTable.PSVersion.ToString()
if (-not (Get-Command Get-FileHash -ErrorAction SilentlyContinue)) { Import-Module "$env:WINDIR\System32\WindowsPowerShell\v1.0\Modules\Microsoft.PowerShell.Utility\Microsoft.PowerShell.Utility.psd1" -ErrorAction Stop }
(Get-Command Get-FileHash -ErrorAction Stop).CommandType
```

Expected: a version line, then `Function` in Windows PowerShell 5.1 or `Cmdlet` in PowerShell 7. **An error: stop. Nothing has changed.** Why it exists: a Windows PowerShell window that inherits PowerShell 7's module folders first cannot find `Get-FileHash` by itself, and later steps in this window use it. This repairs that window only.

**Step 1a: make the tools clone.**

```powershell
$repo = 'T:\010_AITOOLS\JARVIS-ENGINE'
$pin  = '91ff152318d13a5e5ef7d354b1a915a48289dc4e'
(Get-Volume -DriveLetter T).FileSystemLabel
git -C $repo hash-object 10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v118.ps1
$out = powershell -NoProfile -ExecutionPolicy Bypass -File "$repo\10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v118.ps1" -Mode Clone -Commit $pin
$out; $LASTEXITCODE
$base = @($out)[-1]; $clone = "$base\repo"; $tool = "$clone\30_SCRIPTS\jarvis_release.py"; $post = "$clone\10_DOCS\P03_POST_CHECKS.py"
```

The blob must match section 2. A last line starting `PREFLIGHT STOP:`, or an exit code other than 0: **stop. Nothing has changed.**

**Step 1b: read-only preflight.** Save the output as evidence.

```powershell
git -C $clone rev-parse HEAD:10_DOCS/P03_POST_CHECKS.py HEAD:10_DOCS/INSTALLED_STATE_CHECK_1-6.py
python -I -B $tool current --root C:\Jarvis
python -I -B $tool previous --root C:\Jarvis
python -I -B $tool verify --dir C:\Jarvis\current
(Get-FileHash C:\Jarvis\current\MANIFEST.json -Algorithm SHA256).Hash
(Get-ScheduledTask -TaskName JarvisEngine).State
python -I -B $tool schema --file C:\Jarvis\home\data\jarvis.db
Test-Path C:\Jarvis\home\manager-restore.json
python -I -B $post
Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue | Where-Object LocalPort -in 8765,8766 | Select-Object LocalAddress, LocalPort, OwningProcess
Get-ChildItem C:\Jarvis\backups -Filter 'jarvis_*_pre-v1.1.8.db*' | Select-Object Name, Length, LastWriteTime
Get-ChildItem C:\Jarvis -Directory -Filter 'deploy-snap-*' | Select-Object Name, LastWriteTime
```

If `private_access_port` is not 8766, run the listener line again with that port added. Any failed row in section 4: **stop. Nothing has changed.**

**Step 2: final recheck and start.** Paste this as one block. It starts the task once, and only if nothing changed since step 1. It fails closed: the task must be read as exactly one object in state `Ready`, so an absent task, a failed read, or any other state stops with no start. A failed start stops before `wait-start`. **Do not run it a second time, whatever it prints.**

```powershell
$chk = powershell -NoProfile -ExecutionPolicy Bypass -File "$clone\10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v118.ps1" -Mode Check -Base $base -Commit $pin; $chkExit = $LASTEXITCODE
$cur = python -I -B $tool current --root C:\Jarvis
$ver = python -I -B $tool verify --dir C:\Jarvis\current
$man = (Get-FileHash C:\Jarvis\current\MANIFEST.json -Algorithm SHA256).Hash
$mrk = Test-Path C:\Jarvis\home\manager-restore.json
$tsk = 'unknown'
try {
    $obj = @(Get-ScheduledTask -TaskName JarvisEngine -ErrorAction Stop)
    if ($obj.Count -eq 1) { $tsk = "$($obj[0].State)" }
} catch { $tsk = 'unknown' }
"check=$chkExit current=$cur verify=$ver manifest=$man task=$tsk marker=$mrk"
if ($chkExit -eq 0 -and $cur -eq 'v1.1.7' -and $ver -eq 'VERIFIED' -and $man -eq '2b519935e6e65e5c14c00438e51b16f3e8b0c5319b5f51588851a07a8421bac9' -and $tsk -eq 'Ready' -and -not $mrk) {
    $t0 = [DateTime]::UtcNow.AddSeconds(-1).ToString('yyyy-MM-ddTHH:mm:ss') + '+00:00'
    $t0
    $started = $false
    try { Start-ScheduledTask -TaskName JarvisEngine -ErrorAction Stop; $started = $true } catch { "STOP: the start failed: $($_.Exception.Message)" }
    if ($started) {
        python -I -B $tool wait-start --home C:\Jarvis\home --tag v1.1.7 --after $t0 --timeout 60
        $LASTEXITCODE
    }
} else { 'STOP: a final check failed, or the task is absent, unknown or running. Nothing was started.' }
```

Success prints `STARTED v1.1.7` and exit code 0. The recheck narrows the race between checking and starting. It does not close it: section 4 row 12 is the control for what remains.

**Step 3: wait for health, once,** up to the installer's own limit of 420 seconds (`install-jarvis.ps1:31`).

```powershell
$end = (Get-Date).AddSeconds(420); $h = 'no answer'
while ((Get-Date) -lt $end) {
    try { $h = (Invoke-WebRequest http://127.0.0.1:8765/healthz -UseBasicParsing -TimeoutSec 5).StatusCode } catch { $h = 'no answer' }
    if ($h -eq 200) { break }
    Start-Sleep -Seconds 10
}
$h
```

**Step 4: verify 1-6 rows 1-11.** Save the output.

```powershell
python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py"
python -I -B $post --t0 $t0
```

**Step 5: report.** Follow section 9.

## 7. State predicates

Rows 1 to 11 are rows 1 to 11 of `10_DOCS/INSTALLED_STATE_CHECKS_1-6.md`, read with v1.1.7's values. Rows 12 to 16 are added for this path.

| # | Key in output | Required after the start |
|---|---|---|
| 1 | `current_tag` | `v1.1.7` |
| 2 | `release_json` | tag `v1.1.7`, commit `562a62c15b376543211185c55317de1ec206fb97`, audited `2b4f0a8f582b17761b3a2c3492403c5068c43117`, tests 1448 |
| 3 | `manifest_problems` | Empty list |
| 4 | `manifest_sha256` | `2b519935e6e65e5c14c00438e51b16f3e8b0c5319b5f51588851a07a8421bac9` |
| 5 | `pins` | 7 entries, all true |
| 6 | `schema_version` | 22 |
| 7 | `integrity_check` | `ok` |
| 8 | `latest_core_start` | Contains `release=v1.1.7` |
| 9 | `task_status` | `JarvisEngine` present and running |
| 10 | `healthz` | 200. This proves the dashboard answered, nothing more (`server.py:260-261`). |
| 11 | `restore_marker_present` | False |
| 12 | `core_start_after_t0` in the post-checks | `true`. Row 8 alone cannot tell this start from the one before the Apply. |
| 13 | `core_start` `code` | `running` |
| 14 | `pause` | `running`, as in step 1 |
| 15 | `core_tick_age_s` | 10 or less. A failure means liveness is unconfirmed: stop all the same. |
| 16 | `previous` | Same as step 1, expected `v1.1.6` |

Listeners: `127.0.0.1:8765`, plus the private port only if step 1 showed private access enabled. The other RECORD rows of the 1-6 table should equal the approval request's material state. A difference is reported, and it is not repaired under P-09.

## 8. Stop conditions

Stop and change nothing further if any of these happen:

- Any section 4 precondition fails, or the preflight prints `PREFLIGHT STOP`.
- The case is uncovered (section 3).
- The step 2 block prints a line starting `STOP`, including a failed start.
- `wait-start` prints `REFUSED:` or anything other than `STARTED v1.1.7`.
- Health is not 200 by the end of step 3.
- Any row of section 7 fails.
- A credential, key or passphrase would be needed.

On a stop, keep the output, do not retry, and take no other recovery action. Report to CJ. **Start the task once only.** A second start, a restart or a stop is outside P-09.

## 9. Evidence to capture

- The whole Apply console output and `C:\Jarvis\logs\install_<time>.txt`.
- Which row of section 3.1 matched.
- Output of steps 1a to 4, with date and time, including the step 2 recheck line.
- `$t0`, and the `node_restrictions` values from step 1 and step 4.
- The listing of any partial backup, `.manager.zip`, `deploy-snap-*` folder and `history.json.tmp`.

Never capture key values, passphrases, cookies or tokens.

**Post-run report to CJ and journal entry.** The section 10.4 journal is not built yet. Until it is, write `50_HANDOFF/HANDOFF_<YYYYMMDD>_p09_run.md` with the evidence, effects reconciled, and the state left behind.

## 10. What this playbook may NOT do

- No new code, no edits, and no version other than the v1.1.7 already current.
- No skipped checks, and no weakening of any guard.
- No second Apply and no `-Repair`. No use of `rollback-jarvis.ps1`, `switch` or `mark-failed`.
- No restore of any kind, and no hand-copying of a database or manager files. No hand-editing of `history.json` or the `current` junction.
- No resume, of the engine or of any node, and no clearing of a failed mark.
- No deleting anything: not `releases\v1.1.8`, not a partial backup, not a `.manager.zip`, not `deploy-snap-*`, not `scratch\u4-*`, not `history.json.tmp`.
- No change to Serve, Tailscale, private access, credentials, models, switches, grants or scheduled-task definitions.
- No tag creation, moving or deletion.
- No use to ship any version.

## 11. Rollback of the rollback

There is nothing to reverse: P-09 changes no version and no file.

- **If the start fails or v1.1.7 is unhealthy:** stop and report. No further step is pre-approved. `current` is v1.1.7 here, so P-03 may look as if it applies, but P-09 does not hand over to it: whether P-03 is used is CJ's fresh decision on P-03's own terms.
- **Stopping Jarvis again:** not part of P-09.
- **Trying v1.1.8 again:** not part of P-09. `releases\v1.1.8` blocks a re-run and the tag cannot move, so it needs CJ's fresh decision under the release rules (D68), and may need a new version.

## 12. Expiry and review

P-09 expires at the earliest of: v1.1.8 installed and verified; the v1.1.8 install attempt abandoned by CJ; any pinned file changing; or 91 days after CJ signs. It exists only for this install attempt. Next review: 60 days after CJ signs.

**Readings, as P-07's:** "installed and verified" means runbook step 11 passed. "Abandoned" means CJ said so, and that is recorded in a handoff.

## 13. What this brings back

Nothing new. v1.1.7 is the running release today, and v1.1.8's fixes were never live. The known issues are those of the installed v1.1.7 (P-08 section 13). The installed state afterwards should equal the state at the last 1-6 read, apart from the rows written by the restart and the section 3.1 leftovers.

## 14. Approval record

| Step | By | Date | Reference |
|---|---|---|---|
| Draft 1 written | Claude Code (builder), under CJ's decision 3 | 2026-11-06 | `50_HANDOFF/HANDOFF_20261106_v118_fixes.md` |
| Step 2 block's gate tested with mocked task commands | Claude Code (builder) | 2026-11-06 | Section 14.1 |
| Different-model review of draft 1 | Codex (GPT-6) | 2026-11-06 | `60_AUDIT/AUDIT_20261106_v118_confirm.md`, commit `e95b1ea`, audited HEAD `6bf7157`, section "P-09 compared with signed P-07 and code": section 3.1's rows and line references agree with the candidate, and the 25 mocked block checks passed in both shells. That audit's verdict, NEEDS CORRECTIONS, came from C1 and C2. Neither is a defect in P-09's own steps, and C1 led to step 0. |
| Draft 2: step 0 added | Claude Code (builder) | 2026-11-06 | `50_HANDOFF/HANDOFF_20261106_v118_confirm_fixes.md` |
| Targeted confirm of draft 2 | Codex (GPT-6) | 2026-11-06 | READY WITH MINOR FIXES, nothing above LOW: `60_AUDIT/AUDIT_20261106_v118_confirm2.md`, commit `50da3ac`, audited HEAD `fa5b81b`. It checked step 0 only, and did not re-review the rest of P-09. |
| CJ's answers to section 1 | CJ | 2026-11-06 20:02 EST | All of section 1, and section 12's exact wording. |
| Pins filled in, and CJ's answers recorded (draft 3) | Claude Code (builder), with CJ's decisions of 2026-11-06 | 2026-11-06 | Section 2, step 1a and section 12. `50_HANDOFF/HANDOFF_20261106_v118_signoff_prep.md`. Codex did not review draft 3: CJ's sign-off rule takes no further round for a verdict with nothing above LOW. |
| Narrow review accepted | CJ | 2026-11-06 20:26 EST | CJ accepts that Codex reviewed draft 1 and step 0 only, and that no drill covers P-09. |
| Section 12's readings restored, and tools pin moved to the D90 commit (draft 4) | Claude Code (builder), with CJ's decisions of 2026-11-06 20:26 EST | 2026-11-06 | Section 2, step 1a and section 12. `50_HANDOFF/HANDOFF_20261106_v118_d90.md` |
| **CJ signature** | CJ (Christopher Dreher) | 2026-11-06 | Reviews: `60_AUDIT/AUDIT_20261106_v118_confirm.md` (draft 1), `60_AUDIT/AUDIT_20261106_v118_confirm2.md` (draft 2, step 0 only). `60_AUDIT/AUDIT_20261106_v118.md` predates P-09 and does not review it. Drills: **none covers P-09.** P-08's drill forced only the D8 state, and section 14.1 gives the mocked block checks. Text signed: the blob and SHA-256 that `50_HANDOFF/HANDOFF_20261106_v118_d90.md` records. |
| Signature recorded, DRAFT removed, CJ's decision recorded | Claude Code (builder), with CJ's decisions of 2026-11-06 21:19 EST | 2026-11-06 | CJ entered the date in the row above. Clear-and-scan authorized at v1.1.8: `10_DOCS/RELEASE_v118_INSTALL_RUNBOOK.md` records its scope. `50_HANDOFF/HANDOFF_20261106_v118_signed.md` |

### 14.1 Evidence

**No drill covers this playbook.** No failure at D6, D7 or D8 has been induced for P-09 on any copy. The step 2 block's gate logic was run with mocked task and tool commands, never the real task: `70_LOGS/v118_block_check.ps1`, SHA-256 `9687454ceb06cca623fecf66365634e3fe7175bb15960e2dbee659e4f618d249`, 25 of 25 checks across P-09 and P-08's blocks in PowerShell 5.1 and in 7. For P-09: one start when every check holds, and no start on any of nine failed checks, or a `wait-start` after a failed start. Every PowerShell block in the file parses in both shells. That proves the block's decisions, not real Task Scheduler behaviour.

**Not proven:**

- Every row of section 3.1, apart from the D8 row P-08's drill forces. They come from reading the code.
- That `Start-ScheduledTask` brings v1.1.7 back cleanly after a failed Apply. HYPOTHESIS. The real task has been started only by the v1.1.7 install itself.
- Running the tools from a C: clone against `C:\Jarvis` for this path.

**The check that would settle it:** on a disposable root with synthetic data, force each D6, D7 and D8 failure, confirm each row of section 3.1, then start and verify. This needs its own authorization.
