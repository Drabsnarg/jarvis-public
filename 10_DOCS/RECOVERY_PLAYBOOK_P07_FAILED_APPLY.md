# Recovery playbook P-07: start v1.1.6 after a failed v1.1.7 Apply

**SIGNED by CJ (Christopher Dreher), 2026-11-05.** See section 14.

| Field | Value |
|---|---|
| ID and version | P-07, draft 3 (2026-11-05). Draft 1 was named P-05. |
| Authority | Session B section 10.3, playbook entry format. Ratified rule A2 and ADR-037/062/117. CJ's request of 2026-11-05. |
| Item | Roadmap 1-1, the recovery playbook register |
| Author | Claude Code (builder), docs-only |
| Status | **SIGNED by CJ, 2026-11-05.** Codex reviewed draft 2 on 2026-11-05: NEEDS CORRECTIONS (`60_AUDIT/AUDIT_20261105_p03_p07_recheck.md`). Draft 3 applies findings N3, N4, N6, N7 and N8 with CJ's decisions of 2026-11-05 and moves the tool pin. Codex's targeted confirm of draft 3 on 2026-11-05: READY for N1 to N8 (`60_AUDIT/AUDIT_20261105_n1-n8_confirm.md`). CJ signed draft 3 on 2026-11-05. No step here has been run on a real install. |

**This playbook restarts a known version that is already current. It changes no version, and it can never ship one.**

## 1. Points for CJ before signing

1. **ID. Settled by CJ, 2026-11-05: P-07.** Draft 1 was named P-05, which collided with Session B. Session B keeps its numbering: P-05 is "disable private access listener" and P-06 is "revoke all agent grants" (`10_DOCS/ARCHITECTURE_20261103/SESSION_B_PLAN_20261103.md:805-806`). P-07 is the next free number.
2. **Scope, set by CJ, 2026-11-05.** Start the existing v1.1.6 task through the normal mechanism and verify 1-6 rows 1-11. Nothing else.
3. **Not every D6 or D8 failure is covered.** The brief describes Jarvis stopped on v1.1.6. Section 3.1 shows two D6 stops where it may still be running, and a D8 stop that can leave `current` on v1.1.7. **CJ's ruling, 2026-11-05: any uncovered case means stop, take no pre-approved action, and report.** CJ also ruled that P-03's trigger does not widen for the D8 case in v1.1.7.
4. **Expiry. Settled by CJ, 2026-11-05.** See section 12. P-07 exists only for this install attempt.

## 2. Pinned target

Nothing is switched. The target is the v1.1.6 that `current` already points at.

| Item | Value | Status |
|---|---|---|
| Tag | `v1.1.6`, annotated tag object `7e551aa6e14baeb503dc2d4332f079336d33f5bd` | CONFIRMED from the repo and GitHub |
| Commit | `4e1a2d78e8c6036f81fb8ac24373e1ca76f34cf5` | CONFIRMED |
| Audited source | `f7c96bd8a555ead28238f2b2aa0e7fe6aef01325`, tests 1,443 | CONFIRMED from repo records |
| Expected `MANIFEST.json` SHA-256 | `3dbaff735ab27056523f779504934e849464afa8e6c1f83d23428f3b4f413e0f` | CONFIRMED at the 1-6 read, 2026-11-04. Section 4 re-checks it. |
| Schema | 22 | CONFIRMED in source |

v1.1.6 had no different-model audit. CJ accepted it as a recovery target on 2026-11-04 (P-03 section 1 point 2). That acceptance covers P-03; signing P-07 extends it to here. K9 stays open.

### Pinned tools

**All of these run from a fresh clone, not from the T: checkout,** for the reasons in P-03 section 2. Pinned commit: `8daf384a406aeec843483c0bde1ce001f8a5cdc4`.

| File | Git blob |
|---|---|
| `30_SCRIPTS/jarvis_release.py` | `f6e2d62d7a2186a9a000184b2becc39b94d2b6ca` |
| `10_DOCS/P03_POST_CHECKS.py` | `0c4e593eacb84b5d5d8b4a941dff631c219e48a4` |
| `10_DOCS/INSTALLED_STATE_CHECK_1-6.py` | `0d64fbc609b8e571289ebec4c1a0a40afa0bf72f` |
| `10_DOCS/RECOVERY_TOOLS_PREFLIGHT.ps1` | `178d0465968d00e684d8bdcf8dc5e219b013c73c` |

Trees: `30_SCRIPTS` `0442d368ae7654a232845df26a90fa26c42484ee`, `20_SRC` `2a5cceb7f5f23531e931719346dd3a83f1ad87d7`. `INSTALLED_STATE_CHECK_1-6.py` is the 1-6 script from `10_DOCS/INSTALLED_STATE_CHECKS_1-6.md` with one change: `REPO` comes from the file's own location, so it uses the clone's release tool, not T:'s.

**`-I -B` is not source-only execution.** `-B` stops Python writing bytecode, not reading it. The clone control and its limits are in P-03 section 2. Two limits matter here. The 1-6 check imports `jarvis_engine` from `C:\Jarvis\current\20_SRC`, the same installed code the engine runs, and `verify` skips `__pycache__` there. The Python install itself is not pinned.

## 3. Trigger predicate

**All of these must be true:**

- `install-jarvis.ps1 -Tag v1.1.7 -Apply` printed a `DEPLOY FAILED (D6 stop)`, `DEPLOY FAILED (D7 backup)` or `DEPLOY FAILED (D8 switch)` line, then `INSTALLED: NO`.
- That line matches a row marked **Yes** in section 3.1.
- A fresh read shows `current` is v1.1.6 and the `JarvisEngine` task is not running.
- CJ has decided to start v1.1.6.

**Not triggers:** a failure at D0 to D5 (v1.1.6 was never stopped), D9 (automatic recovery ran, and it marks v1.1.7 failed), a successful install (use P-03), a crash or closed window with no `DEPLOY FAILED` line, or any data problem.

**Uncovered cases (CJ's ruling, 2026-11-05).** Any case that neither P-07 nor P-03 covers means **stop, take no pre-approved action, and report to CJ.** That includes every **No** row of section 3.1, the conditional D6 row when the task may still be running, and anything section 3.1 does not list. **CJ, 2026-11-05: the D8 widening is NOT adopted for v1.1.7.** That case stays uncovered: stop, take no pre-approved action, and report. The code fix that would make it safe is item 9 of `10_DOCS/NEXT_CANDIDATE_PLAN_v118.md`.

### 3.1 What each stop leaves behind

From reading the code. **None of this has been exercised.** Line numbers are in `30_SCRIPTS/jarvis-deploy-lib.ps1` unless named.

| Stop | Message ends | Code | Engine | `current` | Backup and other leftovers | P-07? |
|---|---|---|---|---|---|---|
| D6, `current` unreadable | `the current release could not be read: <why>` | `:148-149` | **Not touched: the stop was never reached.** Probably still running. | Unknown | None | **No.** Report. |
| D6, stop failed or timed out | `; current is <read back>` | `:151-153`, from `:316` or `:319` | **Unknown.** After the 60 s timeout the task can still be running. The message reads `DEPLOY FAILED (D6 stop): DEPLOY FAILED (D6 stop): ...`, because the inner failure is wrapped. | As printed | None | **Only if** a fresh read shows the task is not running. |
| D7, DB backup failed | `<reason>; Jarvis is stopped and current is <read back>` | `:156-160`, `jarvis_release.py:471-497` | Stopped | v1.1.6 | A refusal before the copy leaves no file. A failure during the copy can leave a partial `backups\jarvis_<time>_pre-v1.1.7.db`, which nothing cleans up. | Yes |
| D7, manager snapshot failed | `manager files could not be saved; Jarvis is stopped and current is <value from D6>` | `:163-167`, `manager-recovery.py:26-37` | Stopped | v1.1.6. **The message is not a read-back:** it reuses the value read at `:150`, so section 4 reads it fresh. | A complete `.db` backup. The companion `.manager.zip` and the `C:\Jarvis\deploy-snap-<id>\` work folder depend on where the snapshot failed (`manager-recovery.py:32-36`): either can be absent, partial or complete, and the work folder may hold a plain copy of Jarvis data. List and keep whatever exists. **Never use it as a recovery input in P-07.** | Yes |
| D8, refused before any change | `...; nothing was changed (current is v1.1.6); Jarvis is stopped and current is v1.1.6` | `:170-173`, `jarvis_release.py:380-390` | Stopped | v1.1.6 | Complete backup pair | Yes |
| D8, failed after the retarget, put back | `...; current was put back to v1.1.6; Jarvis is stopped and current is v1.1.6` | `jarvis_release.py:396-403,407-423` | Stopped | v1.1.6 | Complete backup pair. `releases\history.json.tmp` can remain (`:432-435`). | Yes |
| D8, put-back failed or did not hold | `putting current back failed ...` or `putting current back did not hold ...` | `jarvis_release.py:415-423` | Stopped | **v1.1.7 or unknown** | Complete backup pair | **No.** P-03 does not apply either, because the install did not succeed. **Uncovered:** stop, take no pre-approved action, and report. |

**True of every Yes row:**

- **The database is unchanged by the failure.** The backup only reads it (`jarvis_release.py:490-496`), and v1.1.7 never started.
- `releases\v1.1.7` exists, promoted at D5, and blocks a re-run (`jarvis-deploy-lib.ps1:129`). The `scratch\u4-v1.1.7-<time>` folder stays.
- `history.json` gained no v1.1.7 switch row, because the history write is the last step of a successful switch. `previous` should therefore still print `v1.1.5`. v1.1.7 is not marked failed, because `mark-failed` runs only in the D9 recovery (`:244`).
- Shortcuts, `jarvis.cmd`, the user PATH and the tray were not touched, because they come after deploy (`jarvis-install-lib.ps1:514-530`). The failed run still writes its log, `C:\Jarvis\logs\install_<time>.txt` (`:546-547`).
- **Nothing restarts Jarvis by itself until the next logon.** The tray has no task start. The task's restart-on-failure does not apply to a stopped task, so far as the code shows (HYPOTHESIS). Its logon trigger does apply (`jarvis-task-lib.ps1:35`), so signing out and in would start v1.1.6 outside this playbook. Section 4 row 6 then stops P-07.

## 4. Preconditions

Run the read-only commands in section 6, step 1. Every row must pass.

| # | Check | Required |
|---|---|---|
| 1 | Volume | T: is labeled exactly `AITOOLS` |
| 2 | Tools | The preflight blob matches section 2, `-Mode Clone` ends with the folder path and exit 0, and the helper blobs match section 2 |
| 3 | Failure line | The saved Apply output matches a **Yes** row of section 3.1 |
| 4 | Current release | `current` prints `v1.1.6` |
| 5 | Installed integrity | `verify --dir C:\Jarvis\current` prints `VERIFIED`, and `MANIFEST.json` matches section 2 |
| 6 | Task | `JarvisEngine` exists and its state is `Ready`. If it is absent, unknown, running or anything else, do not start anything: stop and report. |
| 7 | Database | `schema` on the live DB prints `ok 22` |
| 8 | No restore in progress | `C:\Jarvis\home\manager-restore.json` does not exist |
| 9 | Engine state | `pause` in the post-checks output is `running` or `running (no row)`, as the approval request recorded it. If it is `paused` or `killed`, stop: row 10 of section 7 could not pass, and P-07 never resumes. |
| 10 | Node restrictions | `node_restrictions` is recorded, and every entry is reported to CJ. A `failed_marks` or `own_pauses` entry on the `dashboard` node or one of its ancestors would keep health from reaching 200. Tell CJ before step 3, and stop unless CJ accepts ending at a section 8 stop. An entry on any other node does not prevent health (`core.py:178-179`, `control.py:80-84`). This row does not authorize resuming any node. |
| 11 | No stale listener | Nothing is listening on 8765, or on the private port if private access is enabled. A listener here means something survived the stop: stop and report. |
| 12 | Exclusive window | CJ confirms one maintenance window: no other release, restore, cleanup, repair or agent session on `C:\Jarvis` or the T: repo until P-07 ends, and no sign-out. If that cannot be assured, stop. |

## 5. What the start does

`Start-ScheduledTask -TaskName JarvisEngine` is the same call `Start-JarvisEngineTask` makes (`jarvis-deploy-lib.ps1:332`). The task runs `C:\Jarvis\current\20_SRC\jarvis_engine\run_jarvis.py --home C:\Jarvis\home core` with `-I -B` (`jarvis-task-lib.ps1:23-24`). The core logs `core_start` with `release=v1.1.6`, then starts its autostart services (`core.py:228-248`).

P-07 writes nothing itself. The running engine writes to its own database as usual.

## 6. Exact bounded steps

CJ runs these on the local PC, in one PowerShell window, so the variables carry through.

**Step 1a: make the tools clone.**

```powershell
$repo = 'T:\010_AITOOLS\JARVIS-ENGINE'
$pin  = '8daf384a406aeec843483c0bde1ce001f8a5cdc4'
(Get-Volume -DriveLetter T).FileSystemLabel
git -C $repo hash-object 10_DOCS\RECOVERY_TOOLS_PREFLIGHT.ps1
$out = powershell -NoProfile -ExecutionPolicy Bypass -File "$repo\10_DOCS\RECOVERY_TOOLS_PREFLIGHT.ps1" -Mode Clone -Commit $pin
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
Get-ChildItem C:\Jarvis\backups -Filter 'jarvis_*_pre-v1.1.7.db*' | Select-Object Name, Length, LastWriteTime
Get-ChildItem C:\Jarvis -Directory -Filter 'deploy-snap-*' | Select-Object Name, LastWriteTime
```

If `private_access_port` is not 8766, run the listener line again with that port added. Any failed row in section 4: **stop. Nothing has changed.**

**Step 2: final recheck and start.** Paste this as one block. It starts the task once, and only if nothing changed since step 1. It fails closed (audit N3): the task must be read as exactly one object in state `Ready`, so an absent task, a failed read, or any other state stops with no start. A failed start stops before `wait-start`. **Do not run it a second time, whatever it prints.**

```powershell
$chk = powershell -NoProfile -ExecutionPolicy Bypass -File "$clone\10_DOCS\RECOVERY_TOOLS_PREFLIGHT.ps1" -Mode Check -Base $base -Commit $pin; $chkExit = $LASTEXITCODE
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
if ($chkExit -eq 0 -and $cur -eq 'v1.1.6' -and $ver -eq 'VERIFIED' -and $man -eq '3dbaff735ab27056523f779504934e849464afa8e6c1f83d23428f3b4f413e0f' -and $tsk -eq 'Ready' -and -not $mrk) {
    $t0 = [DateTime]::UtcNow.AddSeconds(-1).ToString('yyyy-MM-ddTHH:mm:ss') + '+00:00'
    $t0
    $started = $false
    try { Start-ScheduledTask -TaskName JarvisEngine -ErrorAction Stop; $started = $true } catch { "STOP: the start failed: $($_.Exception.Message)" }
    if ($started) {
        python -I -B $tool wait-start --home C:\Jarvis\home --tag v1.1.6 --after $t0 --timeout 60
        $LASTEXITCODE
    }
} else { 'STOP: a final check failed, or the task is absent, unknown or running. Nothing was started.' }
```

Success prints `STARTED v1.1.6` and exit code 0. The recheck narrows the race between checking and starting. It does not close it: section 4 row 12 is the control for what remains.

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

Rows 1 to 11 are rows 1 to 11 of `10_DOCS/INSTALLED_STATE_CHECKS_1-6.md`. Rows 12 to 16 are added for this path.

| # | Key in output | Required after the start |
|---|---|---|
| 1 | `current_tag` | `v1.1.6` |
| 2 | `release_json` | tag `v1.1.6`, commit `4e1a2d78e8c6036f81fb8ac24373e1ca76f34cf5`, audited `f7c96bd8a555ead28238f2b2aa0e7fe6aef01325`, tests 1443 |
| 3 | `manifest_problems` | Empty list |
| 4 | `manifest_sha256` | `3dbaff735ab27056523f779504934e849464afa8e6c1f83d23428f3b4f413e0f` |
| 5 | `pins` | 7 entries, all true |
| 6 | `schema_version` | 22 |
| 7 | `integrity_check` | `ok` |
| 8 | `latest_core_start` | Contains `release=v1.1.6` |
| 9 | `task_status` | `JarvisEngine` present and running |
| 10 | `healthz` | 200. This proves the dashboard answered, nothing more (`server.py:260-261`). |
| 11 | `restore_marker_present` | False |
| 12 | `core_start_after_t0` in the post-checks | `true`. Row 8 alone cannot tell this start from the one before the Apply. |
| 13 | `core_start` `code` | `running` |
| 14 | `pause` | `running`, as in step 1 |
| 15 | `core_tick_age_s` | 10 or less. A failure means liveness is unconfirmed: stop all the same. |
| 16 | `previous` | Same as step 1, expected `v1.1.5` |

Listeners: `127.0.0.1:8765`, plus the private port only if step 1 showed private access enabled. The other RECORD rows of the 1-6 table should equal the approval request's material state. A difference is reported, and it is not repaired under P-07.

## 8. Stop conditions

Stop and change nothing further if any of these happen:

- Any section 4 precondition fails, or the preflight prints `PREFLIGHT STOP`.
- The case is uncovered (section 3).
- The step 2 block prints a line starting `STOP`, including a failed start.
- `wait-start` prints `REFUSED:` or anything other than `STARTED v1.1.6`.
- Health is not 200 by the end of step 3.
- Any row of section 7 fails.
- A credential, key or passphrase would be needed.

On a stop, keep the output, do not retry, and take no other recovery action. Report to CJ. **Start the task once only.** A second start, a restart or a stop is outside P-07.

## 9. Evidence to capture

- The whole Apply console output and `C:\Jarvis\logs\install_<time>.txt`.
- Which row of section 3.1 matched.
- Output of steps 1a to 4, with date and time, including the step 2 recheck line.
- `$t0`, and the `node_restrictions` values from step 1 and step 4.
- The listing of any partial backup, `.manager.zip`, `deploy-snap-*` folder and `history.json.tmp`.

Never capture key values, passphrases, cookies or tokens.

**Post-run report to CJ and journal entry.** The section 10.4 journal is not built yet. Until it is, write `50_HANDOFF/HANDOFF_<YYYYMMDD>_p07_run.md` with the evidence, effects reconciled, and the state left behind.

## 10. What this playbook may NOT do

- No new code, no edits, and no version other than the v1.1.6 already current.
- No skipped checks, and no weakening of any guard.
- No second Apply and no `-Repair`. No use of `rollback-jarvis.ps1`, `switch` or `mark-failed`.
- No restore of any kind, and no hand-copying of a database or manager files. No hand-editing of `history.json` or the `current` junction.
- No resume, of the engine or of any node, and no clearing of a failed mark.
- No deleting anything: not `releases\v1.1.7`, not a partial backup, not a `.manager.zip`, not `deploy-snap-*`, not `scratch\u4-*`, not `history.json.tmp`.
- No change to Serve, Tailscale, private access, credentials, models, switches, grants or scheduled-task definitions.
- No tag creation, moving or deletion.
- No use to ship any version.

## 11. Rollback of the rollback

There is nothing to reverse: P-07 changes no version and no file.

- **If the start fails or v1.1.6 is unhealthy:** stop and report. No further step is pre-approved. P-03 does not apply, because `current` is not v1.1.7.
- **Stopping Jarvis again:** not part of P-07.
- **Trying v1.1.7 again:** not part of P-07. `releases\v1.1.7` blocks a re-run and the tag cannot move, so it needs CJ's fresh decision under the release rules (D68), and may need a new version.

## 12. Expiry and review

P-07 expires at the earliest of: v1.1.7 being installed and verified; the v1.1.7 attempt being abandoned; any pinned file changing; or 2027-02-04. It exists only for this install attempt.

Set by CJ on 2026-11-05. **Readings taken, for CJ to correct:** "installed and verified" means runbook step 11 passed. "Abandoned" means CJ said so, and that is recorded in a handoff.

**Next review date:** 2027-01-04. Set by CJ on 2026-11-05. This is a review field only: it does not change the expiry.

## 13. What this brings back

Nothing new. v1.1.6 is the running release today, and v1.1.7's fixes were never live. The known issues are those of the installed v1.1.6 (P-03 section 13). The installed state afterwards should equal the state at the last 1-6 read, apart from the rows written by the restart and the section 3.1 leftovers.

## 14. Approval record

| Step | By | Date | Reference |
|---|---|---|---|
| Draft 1 written | Claude Code (builder), asked by CJ | 2026-11-05 | `50_HANDOFF/HANDOFF_20261105_p03_p05_revision.md` |
| Section 1 point 1, the ID | CJ | 2026-11-05 | P-07, `50_HANDOFF/HANDOFF_20261105_p07_rulings.md` |
| Section 12, expiry | CJ | 2026-11-05 | `50_HANDOFF/HANDOFF_20261105_p07_rulings.md` |
| CJ's rulings applied (draft 2) | Claude Code (builder), told to by CJ | 2026-11-05 | `50_HANDOFF/HANDOFF_20261105_p07_rulings.md` |
| Different-model review of draft 2 | Codex | 2026-11-05 | NEEDS CORRECTIONS: `60_AUDIT/AUDIT_20261105_p03_p07_recheck.md` |
| Findings N3, N4, N6, N7, N8 applied and pin moved (draft 3) | Claude Code (builder), with CJ's decisions of 2026-11-05 | 2026-11-05 | `50_HANDOFF/HANDOFF_20261105_n1-n8_fixes.md` |
| Targeted confirm of draft 3 | Codex (GPT-6) | 2026-11-05 | READY for N1 to N8, with the set's verdict READY WITH MINOR FIXES and nothing above LOW: `60_AUDIT/AUDIT_20261105_n1-n8_confirm.md`, commit `0274f7f`, audited HEAD `38f73df`. Real task behaviour stays UNVERIFIED. |
| Qualified signature row accepted as written | CJ | 2026-11-05 | No drill covers P-07. Its scope is start-and-verify only. |
| **CJ signature** | CJ (Christopher Dreher) | 2026-11-05 | Reviews: `60_AUDIT/AUDIT_20261105_p03_p07_recheck.md` (draft 2), `60_AUDIT/AUDIT_20261105_n1-n8_confirm.md` (draft 3). `60_AUDIT/AUDIT_20261104_p03_review.md` reviewed P-03 only, and is the chain's start. `50_HANDOFF/HANDOFF_20261104_p03_rollback_drill.md` is P-03's drill: no drill covers P-07 (section 14.1). Text signed: blob `739b79628bc57a626563da3728e9f06ba2027dcd`, SHA-256 `f4fd66d0bac99c3ca52dd7f3d0f4328816ac4c13a063d76a4476523e115f5b09`, as `50_HANDOFF/HANDOFF_20261105_signoff_prep.md` records. |

### 14.1 Evidence

**No drill covers this playbook.** No failure at D6, D7 or D8 has been induced on any copy. The step 2 block's gate logic was run on a disposable fixture with mocked task commands, never the real task (`50_HANDOFF/HANDOFF_20261105_n1-n8_fixes.md`). That proves the block's decisions, not real Task Scheduler behaviour.

**Not proven:**

- Every row of section 3.1. They come from reading the code.
- That `Start-ScheduledTask` brings v1.1.6 back cleanly after a failed Apply. The runbook marked this HYPOTHESIS on 2026-11-04, and it still is.
- Running the tools from a C: clone against `C:\Jarvis`. The preflight's clone and scan logic was tested on a scratch clone under `70_LOGS` only.
- `INSTALLED_STATE_CHECK_1-6.py` on a real install. Its only change from the script run on 2026-11-04 is the `REPO` line.

**The check that would settle it:** on a disposable root with synthetic data, force each D6, D7 and D8 failure, confirm each row of section 3.1, then start and verify. This needs its own authorization.
