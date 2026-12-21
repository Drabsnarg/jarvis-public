# Recovery playbook P-11: start the previous release after a failed v1.1.19 Apply

**PREPARED ONLY. Nothing here has been run, and nothing here authorizes a tag or an install.**

**SIGNED by CJ, 2026-11-13 09:13 -05:00 (approval record at the end). It was DRAFT until then.** Written 2026-11-12 by Claude Code (builder), docs-only. Modeled on signed `RECOVERY_PLAYBOOK_P09_FAILED_APPLY_v118.md` (failed v1.1.8 Apply). Labels: CONFIRMED, UNVERIFIED, HYPOTHESIS. No failure at D6, D7 or D8 has been induced on any copy, and nothing here has been run.

**This playbook restarts a known version that is already current. It changes no version, and it can never ship one.**

## 1. Scope and differences from P-09

Scope (CJ's rule in P-09 section 1, point 1, to be re-accepted): start the existing task through the normal mechanism and verify the 1-6 rows. Nothing else. Any uncovered case means stop and report.

| Change | Why |
|---|---|
| `current` is `v1.1.18` (read at runbook step 8b, 2026-11-12; re-read at step 10), an unqualified D93 install of `fe30a54a2d889548516da664d222f6cddcab1e96`, schema 41. The previous qualified release is v1.1.17. | The target has no tag and no audit. |
| The failed Apply is `v1.1.19`. The expected `previous` after the failure is whatever step 1b reads and the request recorded. | P-09 expected `v1.1.6` |
| Tools come from `RECOVERY_TOOLS_PREFLIGHT_v1119.ps1`, blob `d3acd65a1d78d1684c3c15b4356edd81c00167e9`, pinning `30_SCRIPTS` tree `5369025b60583f4568f61a0fea8e1915bd0ad9cf`. | Codex READY (`60_AUDIT/AUDIT_20261112_v1119_preflight.md`); Clone and Check exit 0 at `1ada998` (`70_LOGS/v1119_step7_preflight.txt`). It is not in the `1ada998` tree, so every call runs it from `$repo`, never from `$clone` |
| **No D8 branch.** A D8 failure that leaves `current` on v1.1.19 or unknown is stop-and-report. NOT FOUND: a gate for it (`10_DOCS/P08_D8_GATE.ps1` is v1.1.8-specific and not re-derived). | Keeps this playbook short |
| The database is schema 41 in every Yes row. v1.1.19 never started, so migration 42 has not run (HYPOTHESIS: D8 failed before D9, `jarvis-deploy-lib.ps1:157`, `Invoke-JarvisDeploy`). Step 1b checks it. | A live schema of 42 means the new release started: not this playbook. |

## 2. Pinned target and tools

Nothing is switched. Target: the release `current` already points at. Fill from the request: tag, commit, `MANIFEST.json` SHA-256 `A48F1332D2ED6F6271EA2E173927CEBF96D34AFC37CEDF5960BC68872D55660D`, schema 41.

Tools run from a fresh clone at `1ada998f1b0db0b969c877681ff0d4b28a1d36ac` (the v1.1.19 tag commit; its `20_SRC` and `30_SCRIPTS` trees equal the audited `ddf602f`; `30_SCRIPTS` unchanged since `fe30a54`, CONFIRMED). Blobs filled 2026-11-12 from `git rev-parse 1ada998:<path>` (CONFIRMED):

- `30_SCRIPTS/jarvis_release.py` `35a5616f67fc5fd299c8fbb62aff2512f2931700`
- `10_DOCS/P03_POST_CHECKS.py` `0c4e593eacb84b5d5d8b4a941dff631c219e48a4`
- `10_DOCS/INSTALLED_STATE_CHECK_1-6.py` `0d64fbc609b8e571289ebec4c1a0a40afa0bf72f` (expectations for the target UNVERIFIED)
- `10_DOCS/RECOVERY_TOOLS_PREFLIGHT_v1119.ps1` `d3acd65a1d78d1684c3c15b4356edd81c00167e9` (run from `$repo`, never from `$clone`)

`-I -B` is not source-only execution (P-03 section 2 limits apply, unchanged).

## 3. Trigger predicate

**All must be true:**

- `install-jarvis.ps1 -Tag v1.1.19 -Apply` printed `DEPLOY FAILED (D6 stop)`, `DEPLOY FAILED (D7 backup)` or `DEPLOY FAILED (D8 switch)`, then `INSTALLED: NO`.
- The line matches a **Yes** row of section 3.1.
- A fresh read shows `current` is `v1.1.18` and the `JarvisEngine` task is not running.
- CJ has decided to start it.

**Not triggers:** a failure at D0 to D5 (the old release was never stopped); D9 (automatic recovery ran and marks v1.1.19 failed); a successful install; an install that finished with `HEALTHY: NO`, exit 3 (`jarvis-install-lib.ps1:615`; use P-10); a crash or closed window with no `DEPLOY FAILED` line; any data problem.

**Uncovered means stop, take no pre-approved action, and report to CJ.** That includes every **No** row below.

### 3.1 What each stop leaves behind

From P-09 section 3.1. **Its line references are not re-read at this candidate.** `jarvis-deploy-lib.ps1` and `jarvis_release.py` line numbers there refer to the v1.1.8 build, so re-derive them before signing (UNVERIFIED). None of it has been exercised on a real install.

| Stop | Engine | `current` | Leftovers | P-11? |
|---|---|---|---|---|
| D6, `current` unreadable | Probably still running | Unknown | None | **No.** Report. |
| D6, stop failed or timed out | **Unknown**; after the 60 s timeout the task can still be running | As printed | None | **Only if** a fresh read shows the task is not running |
| D7, DB backup failed | Stopped | `v1.1.18` | A refused backup leaves no file; a failure mid-copy can leave a partial `backups\jarvis_<time>_pre-v1.1.19.db` | Yes |
| D7, manager snapshot failed | Stopped | `v1.1.18` (the message reuses an earlier read; section 4 reads it fresh) | A complete `.db` backup; `.manager.zip` and `C:\Jarvis\deploy-snap-<id>\` may be absent, partial or complete, and may hold a plain copy of Jarvis data. List and keep. Never use as a recovery input here. | Yes |
| D8, refused before any change | Stopped | `v1.1.18` | Complete backup pair | Yes |
| D8, failed after retarget, put back | Stopped | `v1.1.18` | Complete backup pair; `releases\history.json.tmp` can remain | Yes |
| D8, put-back failed or did not hold, `current` on v1.1.19 | Stopped | **v1.1.19** | Complete backup pair | **No.** Stop and report. |
| D8, put-back failed, anything else | Stopped | **Unknown** | Complete backup pair | **No.** Stop and report. |

**True of every Yes row (HYPOTHESIS, from reading P-09; not run):**

- The database is unchanged by the failure: the backup only reads it, and v1.1.19 never started.
- `releases\v1.1.19` exists (promoted at D5) and blocks a re-run. `scratch\u4-v1.1.19-<time>` stays.
- `history.json` has no v1.1.19 switch row, and `previous` is unchanged from before the Apply. v1.1.19 is not marked failed (that is only in D9 recovery).
- Shortcuts, `jarvis.cmd`, the user PATH and the tray were not touched. The failed run writes `C:\Jarvis\logs\install_<time>.txt`.
- Nothing restarts Jarvis by itself until the next logon, whose trigger would start the old release outside this playbook. Section 4 row 6 then stops P-11.

## 4. Preconditions

Run step 1b. Every row must pass.

| # | Check | Required |
|---|---|---|
| 1 | Volume | T: labeled exactly `AITOOLS` |
| 2 | Tools | Preflight and helper blobs match section 2; `-Mode Clone` ends with a folder path and exit 0 |
| 3 | Failure line | The saved Apply output matches a **Yes** row |
| 4 | Current | `current` prints `v1.1.18` |
| 5 | Integrity | `verify --dir C:\Jarvis\current` prints `VERIFIED` and the manifest hash equals `A48F1332D2ED6F6271EA2E173927CEBF96D34AFC37CEDF5960BC68872D55660D` |
| 6 | Task | `JarvisEngine` exists and its state is exactly `Ready`. Absent, unknown, running or anything else: do not start anything; stop and report. |
| 7 | Database | `schema` on the live DB prints `ok 41`. `ok 42` means the new release started: stop and report. |
| 8 | No restore in progress | `C:\Jarvis\home\manager-restore.json` does not exist |
| 9 | Engine state | `pause` is `running` or `running (no row)`. `paused` or `killed`: stop (P-11 never resumes). |
| 10 | Node restrictions | Recorded and reported. An entry on `dashboard` or an ancestor keeps health from 200; tell CJ before step 2. |
| 11 | No stale listener | Nothing listens on 8765 or the private port. A listener means something survived the stop: stop and report. |
| 12 | Window | CJ confirms one exclusive window: no other release, restore, cleanup, repair or agent session on `C:\Jarvis` or the T: repo, and no sign-out. |
| 13 | Gates | Gmail and Calendar mutation gates recorded (expected OFF) and unchanged by P-11 |

## 5. What the start does

`Start-ScheduledTask -TaskName JarvisEngine`, the same call the installer's start step makes (P-09 section 5 cites `jarvis-deploy-lib.ps1:363` at v1.1.8; line UNVERIFIED here). The task runs `current\20_SRC\jarvis_engine\run_jarvis.py --home C:\Jarvis\home core` (`jarvis-task-lib.ps1:23-24` at v1.1.8; UNVERIFIED here). P-11 writes nothing itself; the running engine writes to its own database as usual.

## 6. Exact steps

CJ runs these on the local PC in one PowerShell window.

**Step 0: launch check.** Same block as P-09 step 0 (`RECOVERY_PLAYBOOK_P09_FAILED_APPLY_v118.md` lines 130-132). Any error: stop, nothing changed.

**Step 1a: tools clone.**

```powershell
$repo = 'T:\010_AITOOLS\JARVIS-ENGINE'
$pin  = '1ada998f1b0db0b969c877681ff0d4b28a1d36ac'
(Get-Volume -DriveLetter T).FileSystemLabel
git -C $repo hash-object 10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1119.ps1
$out = powershell -NoProfile -ExecutionPolicy Bypass -File "$repo\10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1119.ps1" -Mode Clone -Commit $pin
$out; $LASTEXITCODE
$base = @($out)[-1]; $clone = "$base\repo"; $tool = "$clone\30_SCRIPTS\jarvis_release.py"; $post = "$clone\10_DOCS\P03_POST_CHECKS.py"
```

(modes: `RECOVERY_TOOLS_PREFLIGHT_v118.ps1:19-33`.) `PREFLIGHT STOP:` or non-zero exit: stop, nothing changed.

**Step 1b: read-only preflight.** Save the output.

```powershell
python -I -B $tool current --root C:\Jarvis
python -I -B $tool previous --root C:\Jarvis
python -I -B $tool verify --dir C:\Jarvis\current
(Get-FileHash C:\Jarvis\current\MANIFEST.json -Algorithm SHA256).Hash
(Get-ScheduledTask -TaskName JarvisEngine).State
python -I -B $tool schema --file C:\Jarvis\home\data\jarvis.db
Test-Path C:\Jarvis\home\manager-restore.json
python -I -B $post
Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue | Where-Object LocalPort -in 8765,8766 | Select-Object LocalAddress, LocalPort, OwningProcess
Get-ChildItem C:\Jarvis\backups -Filter 'jarvis_*_pre-v1.1.19.db*' | Select-Object Name, Length, LastWriteTime
Get-ChildItem C:\Jarvis -Directory -Filter 'deploy-snap-*' | Select-Object Name, LastWriteTime
```

(subcommands: `jarvis_release.py:1070-1071`.) If `private_access_port` is not 8766, repeat the listener line with that port. A failed section 4 row: **stop. Nothing has changed.**

**Step 2: final recheck and start.** One block. It starts the task once, and only if nothing changed. The task must be read as exactly one object in state `Ready`. A failed start stops before `wait-start`. **Do not run it a second time, whatever it prints.**

```powershell
$chk = powershell -NoProfile -ExecutionPolicy Bypass -File "$repo\10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1119.ps1" -Mode Check -Base $base -Commit $pin; $chkExit = $LASTEXITCODE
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
if ($chkExit -eq 0 -and $cur -eq 'v1.1.18' -and $ver -eq 'VERIFIED' -and $man -eq 'A48F1332D2ED6F6271EA2E173927CEBF96D34AFC37CEDF5960BC68872D55660D' -and $tsk -eq 'Ready' -and -not $mrk) {
    $t0 = [DateTime]::UtcNow.AddSeconds(-1).ToString('yyyy-MM-ddTHH:mm:ss') + '+00:00'
    $t0
    $started = $false
    try { Start-ScheduledTask -TaskName JarvisEngine -ErrorAction Stop; $started = $true } catch { "STOP: the start failed: $($_.Exception.Message)" }
    if ($started) {
        python -I -B $tool wait-start --home C:\Jarvis\home --tag v1.1.18 --after $t0 --timeout 60
        $LASTEXITCODE
    }
} else { 'STOP: a final check failed, or the task is absent, unknown or running. Nothing was started.' }
```

(block shape: P-09 lines 173-194; `wait-start` args `jarvis_release.py:1072-1073,1093`.) Success prints `STARTED v1.1.18` and exit 0. The recheck narrows the race; section 4 row 12 is the control for the rest.

**Step 3: wait for health, once,** up to the installer's own 420 s (`install-jarvis.ps1:41`).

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

**Step 5: report.** Section 9.

## 7. State predicates

Rows 1 to 11 are rows 1 to 11 of `10_DOCS/INSTALLED_STATE_CHECKS_1-6.md`, read with the target's values. Rows 12 to 16 are added for this path.

| # | Key | Required after the start |
|---|---|---|
| 1 | `current_tag` | `v1.1.18` |
| 2 | `release_json` | The target's tag, commit and tests, from the request. **If the target is v1.1.18, its `RELEASE.json` `"current"` field was flagged as inconsistent before the install. Compare it with the request's recorded value, and report any change.** |
| 3 | `manifest_problems` | Empty list |
| 4 | `manifest_sha256` | `A48F1332D2ED6F6271EA2E173927CEBF96D34AFC37CEDF5960BC68872D55660D` |
| 5 | `pins` | All true (count from the request; v1.1.7's 7 does not carry over) |
| 6 | `schema_version` | 41 |
| 7 | `integrity_check` | `ok` |
| 8 | `latest_core_start` | Contains `release=v1.1.18` |
| 9 | `task_status` | `JarvisEngine` present and running |
| 10 | `healthz` | 200 (proves the dashboard answered, nothing more) |
| 11 | `restore_marker_present` | False |
| 12 | `core_start_after_t0` | `true` |
| 13 | `core_start` `code` | `running` |
| 14 | `pause` | `running`, as in step 1 |
| 15 | `core_tick_age_s` | 10 or less. A failure means liveness is unconfirmed: stop all the same. |
| 16 | `previous` | Same as step 1 |

Listeners: `127.0.0.1:8765`, plus the private port only if step 1 showed it enabled. The other RECORD rows should equal the request's material state. Differences are reported, not repaired. Gmail and Calendar mutation gates must still read OFF.

## 8. Stop conditions

Stop and change nothing further if any of these happen: a section 4 row fails or the preflight prints `PREFLIGHT STOP`; the case is uncovered; the step 2 block prints `STOP`, including a failed start; `wait-start` prints `REFUSED:` or anything but `STARTED v1.1.18`; health is not 200 by the end of step 3; any section 7 row fails; a credential, key or passphrase would be needed.

On a stop, keep the output, do not retry, take no other recovery action, and report to CJ. **Start the task once only.** A second start, a restart or a stop is outside P-11.

## 9. Evidence

The whole Apply console output and `C:\Jarvis\logs\install_<time>.txt`; which row of 3.1 matched; steps 1a to 4 with date and time, including the step 2 recheck line; `$t0`; `node_restrictions` and gate values from steps 1 and 4; listings of any partial backup, `.manager.zip`, `deploy-snap-*` folder and `history.json.tmp`. Never capture keys, passphrases, cookies or tokens. Write `50_HANDOFF/HANDOFF_<YYYYMMDD>_p11_run.md`.

## 10. What P-11 may NOT do

- No new code or edits, and no version other than the one already current.
- No second Apply and no `-Repair`. No `rollback-jarvis.ps1`, `switch` or `mark-failed`.
- No restore of any kind. No hand-copied database or manager files. No hand-edited `history.json` or `current`.
- No resume of the engine or any node. No clearing of a failed mark.
- Nothing deleted: not `releases\v1.1.19`, a partial backup, a `.manager.zip`, `deploy-snap-*`, `scratch\u4-*` or `history.json.tmp`.
- No change to Serve, Tailscale, private access, credentials, models, switches, grants, Gmail or Calendar gates, or scheduled-task definitions.
- No tag created, moved or deleted. No tag on `fe30a54`.

## 11. Rollback of the rollback

Nothing to reverse: P-11 changes no version and no file. If the start fails or the target is unhealthy: stop and report; nothing further is pre-approved, and P-10 is not handed over to (`current` is not v1.1.19 here). Trying v1.1.19 again is not part of P-11: `releases\v1.1.19` blocks a re-run and the tag cannot move, so it needs CJ's fresh decision and may need a new version.

## 12. Expiry and review (proposed; CJ to set)

Expires at the earliest of: v1.1.19 installed and verified (runbook step 11 passed); the v1.1.19 install attempt abandoned by CJ and recorded in a handoff; any pinned file changing; or 91 days after CJ signs. Review 60 days after signing. UNVERIFIED: mirrors P-09 section 12 and needs CJ's words.

## 13. Approval record

| Step | By | Date | Reference |
|---|---|---|---|
| Draft 1 written | Claude Code (builder) | 2026-11-12 | this file |
| Different-model review | Codex | pending | `60_AUDIT/<file>` |
| Drill | none | pending | No drill covers this playbook. The block's gate logic has not been mock-tested for v1.1.19. P-09's mocked checks (`70_LOGS/v118_block_check.ps1`) are a model, not evidence for this file. |
| CJ signature | CJ (Christopher Dreher) | 2026-11-13 09:13 -05:00 | Text signed: blob 0efda0d34363450fcfa0feb2cc4af1d9203d95a4, SHA-256 A03E1E8340CE7C8544BD6830730F65E22D7856D5519B4F99BA7C0EFC8661BAAB. Signed without a different-model review or a drill (the rows above stay pending). Applied by CJ with `10_DOCS/SIGN_v1119.ps1`. |

**Not proven:** every row of 3.1 (from reading code only); that `Start-ScheduledTask` brings the target back cleanly after a failed Apply (HYPOTHESIS); running the tools from a C: clone against `C:\Jarvis` for this path. The check that would settle it: on a disposable root with synthetic data, force each D6, D7 and D8 failure, confirm each row of 3.1, then start and verify. This needs its own authorization.
