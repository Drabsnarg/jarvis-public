# Recovery playbook P-10: roll back v1.1.19 to the previous release

**PREPARED ONLY. Nothing here has been run, and nothing here authorizes a tag or an install.**

**SIGNED by CJ, 2026-11-13 09:13 -05:00 (approval record at the end). It was DRAFT until then.** Written 2026-11-12 by Claude Code (builder), docs-only. Modeled on signed `RECOVERY_PLAYBOOK_P08_ROLLBACK_v117.md` (v1.1.8 to v1.1.7). Labels: CONFIRMED, UNVERIFIED, HYPOTHESIS. Rollback has never run on a real install (P-08 section 1, point 6). Nothing in this file has been run.

**This playbook recovers a known version. It can never ship a new one.**

## 1. What differs from P-08

| Change | Why |
|---|---|
| Target is **`v1.1.18`, an unqualified D93 install** (read and verified at runbook step 8b, 2026-11-12; re-read at step 10) of `fe30a54a2d889548516da664d222f6cddcab1e96` with no tag and no audit. The previous qualified release is v1.1.17. | The installed state at writing was CONFIRMED only by the lead's read-only orientation. |
| **Schema is 41 -> 42** (`20_SRC/jarvis_engine/db.py`, migration 42; CONFIRMED by `git diff fe30a54 HEAD`). | Once v1.1.19 has started, the live database is schema 42 and the backup is 41. The rollback sees a different version and **restores the backup** (`jarvis-deploy-lib.ps1:325-351`). So the **data-restored path is the normal one here**, not the exception. UNVERIFIED on a real install. |
| Data-restored path ends **paused** and stays paused (P-08 section 1, decision 2, CJ ruling of 2026-11-05). | Same rule; CJ must re-accept it for P-10. |
| Tools come from the v1.1.19 preflight `10_DOCS/RECOVERY_TOOLS_PREFLIGHT_v1119.ps1`, blob `d3acd65a1d78d1684c3c15b4356edd81c00167e9`. It pins `30_SCRIPTS` tree `5369025b60583f4568f61a0fea8e1915bd0ad9cf` and allows only the tracked `20_SRC\psutil\_psutil_windows.pyd` at blob `6c73e366`. | Codex READY (`60_AUDIT/AUDIT_20261112_v1119_preflight.md`); Clone and Check exit 0 at `1ada998` (`70_LOGS/v1119_step7_preflight.txt`). It is not in the `1ada998` tree, so every call runs it from `$repo`, never from `$clone`. |
| No D8 branch. NOT FOUND: P-08's gate `10_DOCS/P08_D8_GATE.ps1` is written for v1.1.8/v1.1.7 and has not been re-derived. | A failed Apply that leaves `current` on v1.1.19 at D8 is stop-and-report. |
| The target has no different-model audit if it is v1.1.18. P-08 section 1.1 row "The target has a different-model audit" does not hold. | D93: Full suite was deferred. A clean-clone Full on `dfbb554` had 12 failures (RESUME.md). The target carries a known engine-to-GUI import defect (`jarvis_engine/chat.py` `/brief`, fixed only in v1.1.19). CJ accepts this by signing. |

## 2. Pinned tools

Run all tools from a fresh clone, not from the T: checkout (P-03 section 2 reasoning, unchanged). Pinned commit: `1ada998f1b0db0b969c877681ff0d4b28a1d36ac` (the v1.1.19 tag commit; its `20_SRC` and `30_SCRIPTS` trees equal the audited `ddf602f`; `30_SCRIPTS` has not changed since `fe30a54`, CONFIRMED by `git diff --name-only fe30a54 HEAD -- 30_SCRIPTS` printing nothing).

| File | Git blob | Label |
|---|---|---|
| `30_SCRIPTS/rollback-jarvis.ps1` | `58920df71bea93dea91aa752140432ae168e15de` | CONFIRMED equal at `fe30a54` and HEAD |
| `30_SCRIPTS/jarvis-deploy-lib.ps1` | `107ed35cb8e177136c0df094518bc043f5a300bd` | CONFIRMED at `1ada998` |
| `30_SCRIPTS/jarvis_release.py` | `35a5616f67fc5fd299c8fbb62aff2512f2931700` | CONFIRMED at `1ada998` |
| `30_SCRIPTS/manager-recovery.py` | `280d1bb9a3a0cdaabefe95eb8c64129bbb54db55` | CONFIRMED at `1ada998` |
| `10_DOCS/P03_POST_CHECKS.py`, `P03_RESTORED_STATE_REPORT.py`, `INSTALLED_STATE_CHECK_1-6.py` | `0c4e593eacb84b5d5d8b4a941dff631c219e48a4`, `8fb478690e42549010225595431ba70573e9cb32`, `0d64fbc609b8e571289ebec4c1a0a40afa0bf72f` | CONFIRMED at `1ada998`; expectations for schema 42 UNVERIFIED |
| `10_DOCS/RECOVERY_TOOLS_PREFLIGHT_v1119.ps1` (run from `$repo`) | `d3acd65a1d78d1684c3c15b4356edd81c00167e9` | CONFIRMED |

Filled 2026-11-12 from `git rev-parse 1ada998:<path>`. Pins do not control Python, Git or `__pycache__` under `C:\Jarvis\releases` (P-08 section 2).

## 3. Trigger predicate

**All must be true:**

- `C:\Jarvis\current` is `v1.1.19`.
- The install finished: the installer printed `INSTALLED: YES` and no `DEPLOY FAILED`. A `HEALTHY: NO` install exits 3 (`jarvis-install-lib.ps1:615`); that is a finished install and can lead here. A failed start during Apply goes through the installer's own recovery (`Invoke-JarvisRecovery`, `jarvis-deploy-lib.ps1:353`), not here.
- At least one failed and was recorded: post-release verification (manifest, pins, DB integrity, health); `http://127.0.0.1:8765/healthz` non-200 after one normal restart of the logon task; the engine repeatedly fails to report `core_start`.
- CJ has decided to roll back.

**Not triggers:** wanting another version; a data problem with a healthy schema; a security incident (use containment); any problem while v1.1.19 is not current; a Gmail or Calendar mutation gate found ON (report; rollback does not turn gates off).

**Uncovered means stop, take no pre-approved action, and report to CJ.** This includes any Apply failing at D6, D7 or D8 (P-11 covers part of those), and a D8 failure leaving `current` on v1.1.19.

## 4. Preconditions

Run step 1b. Every row must pass.

| # | Check | Required |
|---|---|---|
| 1 | Volume | T: labeled exactly `AITOOLS` |
| 2 | Tools | Preflight blob and helper blobs match section 2; `-Mode Clone` ends with a folder path and exit 0 |
| 3 | Current | `current` prints `v1.1.19` |
| 4 | Target | `previous` prints exactly `v1.1.18`, the tag the request recorded at install time |
| 5 | Target integrity | `verify --dir C:\Jarvis\releases\v1.1.18` prints `VERIFIED`; its `MANIFEST.json` hash equals the request's recorded value |
| 6 | Backup | Exactly one actual `jarvis_*_pre-v1.1.19.db`, its `.manager.zip` beside it, and `schema` on it prints `ok 41`. None or several: stop. Never choose by hand. |
| 7 | No restore in progress | `C:\Jarvis\home\manager-restore.json` does not exist |
| 8 | Engine state | `pause` is `running` or `running (no row)`. `paused` or `killed`: stop and ask CJ (scope restriction). |
| 9 | Leftovers | Existing `rolled-back_*`, `deploy-restore-*`, `restore-kept-*` folders listed and saved |
| 10 | DB set | Which of `jarvis.db`, `-wal`, `-shm` exist is listed and saved |
| 11 | Private access | `private_access_enabled`, `private_access_port` and listeners recorded. Never turn it on to pass a check. |
| 12 | Node restrictions | `node_restrictions` recorded and reported. A `failed_marks` or `own_pauses` entry on `dashboard` or an ancestor survives rollback and blocks health. Tell CJ before step 3. |
| 13 | Window | CJ confirms one exclusive window: no other release, restore, cleanup or agent session on `C:\Jarvis` or the T: repo. |
| 14 | No history leftover | `C:\Jarvis\releases\history.json.tmp` does not exist. Never delete it under P-10. |
| 15 | Gates | Gmail and Calendar mutation gates recorded (expected OFF). Rollback must not change them. |

## 5. What the script does

`30_SCRIPTS/rollback-jarvis.ps1 -ExpectedCurrent v1.1.19 -ExpectedTarget v1.1.18` (parameters: `rollback-jarvis.ps1:17`). It refuses before stopping anything if `current` or `previous` differ from those tags, or if `history.json.tmp` exists (`rollback-jarvis.ps1:9-11` and the P-08 section 5 list, UNVERIFIED at this candidate). Then it stops the `JarvisEngine` task, restores the matched database and manager files if the schema versions differ, moves the failed set to `C:\Jarvis\backups\rolled-back_v1.1.19_<time>` (never deletes), switches `current`, and starts the task. It writes only under `C:\Jarvis`.

## 6. Exact steps

CJ runs these on the local PC in one PowerShell window.

**Step 0: launch check.** Same block as P-08 step 0 (`RECOVERY_PLAYBOOK_P08_ROLLBACK_v117.md` lines 169-173). A Windows PowerShell window with PowerShell 7 module paths first cannot find `Get-FileHash`. Any error: stop, nothing changed.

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

(modes: `RECOVERY_TOOLS_PREFLIGHT_v118.ps1:19-33`.) Blob must match section 2. `PREFLIGHT STOP:` or a non-zero exit: stop, nothing changed.

**Step 1b: read-only preflight.** Save the output.

```powershell
python -I -B $tool current --root C:\Jarvis
python -I -B $tool previous --root C:\Jarvis
python -I -B $tool verify --dir C:\Jarvis\releases\v1.1.18
(Get-FileHash C:\Jarvis\releases\v1.1.18\MANIFEST.json -Algorithm SHA256).Hash
python -I -B $tool schema --file C:\Jarvis\home\data\jarvis.db
$bk = @(Get-ChildItem C:\Jarvis\backups -Filter 'jarvis_*_pre-v1.1.19.db' | Where-Object { $_.Name -match '^jarvis_.+_pre-v1\.1\.19\.db$' })
$bk.Count
Get-ChildItem C:\Jarvis\backups -Filter 'jarvis_*_pre-v1.1.19.db*' | Select-Object Name, Length, LastWriteTime
python -I -B $tool schema --file $bk[0].FullName
Test-Path ($bk[0].FullName + '.manager.zip')
Test-Path C:\Jarvis\home\manager-restore.json
Test-Path C:\Jarvis\releases\history.json.tmp
Get-ChildItem C:\Jarvis\home\data -Filter 'jarvis.db*' | Select-Object Name, Length, LastWriteTime
python -I -B $post
Get-ChildItem C:\Jarvis\backups -Directory -Filter 'rolled-back_*' | Select-Object Name, LastWriteTime
Get-ChildItem C:\Jarvis -Directory -Filter 'deploy-restore-*' | Select-Object Name, LastWriteTime
Get-ChildItem C:\Jarvis\home -Directory -Filter 'restore-kept-*' | Select-Object Name, LastWriteTime
Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue | Where-Object LocalPort -in 8765,8766 | Select-Object LocalAddress, LocalPort, OwningProcess
```

(subcommands: `jarvis_release.py:1070-1071`.) If `private_access_port` is not 8766, repeat the last line with that port. Expected: `v1.1.19`, `v1.1.18`, `VERIFIED`, live schema `ok 42` (UNVERIFIED string), backup `ok 41`, `$bk.Count` 1. A failed row: **stop. Nothing has changed.**

**Step 2: final recheck and roll back.** Paste as one block. It runs once, and only if nothing changed. **Do not run it a second time, whatever it prints.**

```powershell
$chk = powershell -NoProfile -ExecutionPolicy Bypass -File "$repo\10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1119.ps1" -Mode Check -Base $base -Commit $pin; $chkExit = $LASTEXITCODE
$cur = python -I -B $tool current --root C:\Jarvis
$prv = python -I -B $tool previous --root C:\Jarvis
$ver = python -I -B $tool verify --dir C:\Jarvis\releases\v1.1.18
$man = (Get-FileHash C:\Jarvis\releases\v1.1.18\MANIFEST.json -Algorithm SHA256).Hash
$now = @(Get-ChildItem C:\Jarvis\backups -Filter 'jarvis_*_pre-v1.1.19.db' | Where-Object { $_.Name -match '^jarvis_.+_pre-v1\.1\.19\.db$' })
$mrk = Test-Path C:\Jarvis\home\manager-restore.json
$hst = Test-Path C:\Jarvis\releases\history.json.tmp
"check=$chkExit current=$cur previous=$prv verify=$ver manifest=$man backups=$($now.Count) marker=$mrk historytmp=$hst"
if ($chkExit -eq 0 -and $cur -eq 'v1.1.19' -and $prv -eq 'v1.1.18' -and $ver -eq 'VERIFIED' -and $man -eq 'A48F1332D2ED6F6271EA2E173927CEBF96D34AFC37CEDF5960BC68872D55660D' -and $now.Count -eq 1 -and $now[0].Name -eq $bk[0].Name -and -not $mrk -and -not $hst) {
    $t0 = [DateTime]::UtcNow.ToString('yyyy-MM-ddTHH:mm:ss') + '+00:00'
    $t0
    powershell -NoProfile -ExecutionPolicy Bypass -File "$clone\30_SCRIPTS\rollback-jarvis.ps1" -ExpectedCurrent v1.1.19 -ExpectedTarget v1.1.18
    $LASTEXITCODE
} else { 'STOP: state changed since step 1. The rollback did not run.' }
```

(block shape: P-08 lines 225-239; `rollback-jarvis.ps1:17`.) `A48F1332D2ED6F6271EA2E173927CEBF96D34AFC37CEDF5960BC68872D55660D` is filled from the request, never from this file. Success prints one of these and exit 0 (P-08 lines 245-246; UNVERIFIED for this release):

```text
ROLLED BACK from v1.1.19 to v1.1.18 (started: True; database: restored)
ROLLED BACK from v1.1.19 to v1.1.18 (started: True; database: unchanged)
```

`database: restored` is expected here. `unchanged` is unexpected after the migration ran: check section 7.1 and report.

**Step 3: post-checks.** Section 7.1 first; it decides which path ran. Save the output.

**Step 4: restored-state report** (data-restored path). Section 7.3. P-10 then ends, paused.

**Step 5: report.** Section 9.

## 7. State predicates

| State | After, data-restored path (expected) | After, code-only path |
|---|---|---|
| `current` | `v1.1.18` | same |
| `previous` | `v1.1.19` | same |
| Manifest / pins | `verify --dir C:\Jarvis\current` passes; hash matches the request | same |
| Schema | live `ok 41` | `ok 41` or the pre-rollback value, recorded |
| `core_start` | `release=v1.1.18`, code `paused`, time after `$t0` | code `running` |
| `pause` | `paused` | `running` |
| Core tick | `core_tick_age_s` 10 or less | same |
| Task | `Running` | `Running` |
| Health | **No answer, expected** | `/healthz` 200 |
| Listeners | **Not 8765 and not the recorded private port, expected** | `127.0.0.1:8765`, plus the private port if enabled |
| Data | Every DB-set member step 1 listed is in `rolled-back_v1.1.19_*`, not live | everything written since install stays live |
| v1.1.19 release folder | present, never removed | same |

### 7.1 Which path ran?

```powershell
Get-ChildItem C:\Jarvis\backups -Directory -Filter 'rolled-back_v1.1.19_*' | Select-Object Name, LastWriteTime
Get-ChildItem C:\Jarvis -Directory -Filter 'deploy-restore-*' | Select-Object Name, LastWriteTime
Get-ChildItem C:\Jarvis\home -Directory -Filter 'restore-kept-*' | Select-Object Name, LastWriteTime
python -I -B $post --t0 $t0
```

Data-restored: exactly one new folder of each kind, and `database: restored`. Code-only: none, and `database: unchanged`. **All four rows must agree, or stop.** Also run `python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py"` and read its tag rows with the target's values (UNVERIFIED for schema 42).

### 7.2 Paused after restore, or a real failure?

Good only if every row passes: step 2 shows `database: restored`, `started: True`, exit 0; section 7.1 agrees; `pause` is `paused`; `core_start` is `release=v1.1.18`, code `paused`, after `$t0`; `core_tick_age_s` 10 or less and task `Running`; `schema` on the live DB is `ok 41` and `manager-restore.json` is absent; `current`, manifest and pins as in section 7; no listener on 8765 or the private port and `healthz` says `no answer`; `node_restrictions` saved and every entry reported. Any other result: stop (section 8). These rows prove a live paused core, not that Jarvis could resume.

### 7.3 P-10 ends here, paused

**No resume under P-10, by anyone.** Run the report (reads only), using the exact new folder names from 7.1:

```powershell
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
python -I -B "$clone\10_DOCS\P03_RESTORED_STATE_REPORT.py" --failed-dir 'C:\Jarvis\backups\<new rolled-back folder>' --kept-dir 'C:\Jarvis\home\<new restore-kept folder>' --backup-db $bk[0].FullName > "$repo\70_LOGS\p10_restored_state_$stamp.json"
$LASTEXITCODE
```

(arguments from P-08 line 393.) Required: exit 0, `comparison` is `available`, `retained_files_unchanged` is `true`. Non-zero: stop, stay paused, report. Resuming is a separate CJ decision; whoever scopes it needs P-03 section 7.3's list of what a global resume does.

### 7.4 What a restore changes

`safe_database` (`20_SRC/jarvis_engine/backup_state.py`) rewrites the restored copy so old approvals cannot replay (P-08 section 7.4; unchanged-file status for this release UNVERIFIED). Here the restore also removes everything written since install: Research Desk reports and watchlists (schema 42 tables), chat, work and approvals. They remain in the moved-aside folder only.

### 7.5 Files left behind

Never deleted by P-10. Several hold plain copies of Jarvis data: keep on this PC, never upload.

| Path | Holds |
|---|---|
| `C:\Jarvis\backups\rolled-back_v1.1.19_<time>\` | The failed DB set including rows written since install |
| `C:\Jarvis\deploy-restore-<id>\` | Plain copy of the restored DB |
| `C:\Jarvis\home\restore-kept-<id>\` | The manager files replaced |
| `C:\Jarvis\backups\jarvis_*_pre-v1.1.19.db` and `.manager.zip` | The backup, retained |
| `-shm` and `-wal` beside them | SQLite side files from read-only `schema` |
| `%TEMP%\jx-recovery-tools-<id>\` | Tools clone only |

## 8. Stop conditions

Stop and change nothing further if any of these happen:

- Any section 4 row fails, or the preflight prints `PREFLIGHT STOP`.
- `previous` is not `v1.1.18`, or the step 2 recheck prints `STOP`.
- The script prints `ROLLBACK FAILED (...)` or anything but a success line, or `started: False`.
- Section 7.1 rows disagree or show more than one new folder of a kind.
- Any section 7.2 row, any 7.4 mismatch, or the 7.3 report exits non-zero.
- A credential, key or passphrase would be needed.

Messages (P-08 section 8, UNVERIFIED at this candidate): `R0 inputs`, `R0 expected`, `R1 previous`, `R1 expected`, `R1 history` mean nothing changed. `R1 stop` means the engine state is unknown. `R3 database`, `R2 switch`, `R4 start` mean the engine is stopped or not confirmed running and state is unknown or mixed.

**If step 2 was interrupted or stopped at `R1 stop`, `R2`, `R3` or `R4`:** capture read-only and report. Never remove the marker, never retry.

```powershell
python -I -B $tool current --root C:\Jarvis
(Get-ScheduledTask -TaskName JarvisEngine).State
Test-Path C:\Jarvis\home\manager-restore.json
Get-Content C:\Jarvis\home\manager-restore.json -ErrorAction SilentlyContinue
Test-Path C:\Jarvis\releases\history.json.tmp
Get-ChildItem C:\Jarvis\home\data -Filter 'jarvis.db*' | Select-Object Name, Length, LastWriteTime
Get-ChildItem C:\Jarvis\backups -Directory -Filter 'rolled-back_v1.1.19_*' | Select-Object Name, LastWriteTime
Get-ChildItem C:\Jarvis -Directory -Filter 'deploy-restore-*' | Select-Object Name, LastWriteTime
Get-ChildItem C:\Jarvis\home -Directory -Filter 'restore-kept-*' | Select-Object Name, LastWriteTime
```

**Do not run the script a second time.** After a success, a second run refuses at `R0 expected`. After an `R3` stop, `current` often still reads v1.1.19 and the same tags would run again. Never change the tags to make a run pass.

## 9. Evidence

Outputs of steps 1a, 1b, 2, 3 and 4 with date and time; the trigger that matched and the failed check's output; the `history.json` tail before and after; `$t0` and the exit code; the path section 7.1 found; any `rolled-back_v1.1.19_*` folder name; private-access, `node_restrictions` and gate values before and after; the 7.3 report name and SHA-256. Never capture keys, passphrases, cookies or tokens. Write `50_HANDOFF/HANDOFF_<YYYYMMDD>_p10_run.md`.

## 10. What P-10 may NOT do

- No new code, no edits, no version other than `v1.1.18`.
- No tags other than `-ExpectedCurrent v1.1.19 -ExpectedTarget v1.1.18`.
- No tag created, moved or deleted. In particular no tag on `fe30a54`.
- No skipped checks, no weakened guard.
- Nothing deleted: not the v1.1.19 release, failed sets, backups, `history.json.tmp` or the files in 7.5.
- No forced restore outside the script's own condition. No hand-copied database or manager files. No hand-edited `history.json` or `current`.
- No resume, by anyone.
- No manual change to Serve, Tailscale, private access, credentials, models, switches, grants, Gmail or Calendar gates, or scheduled-task definitions. The operation's own effects (7.4) are reported, not undone.

## 11. Rollback of the rollback

None automatic. If the script stopped partway, reversal is best-effort only for caught errors; a crash runs none. Do not assume the old set is back: capture, stay stopped, report. If rollback succeeded but the target is unhealthy: stop and report; nothing further is pre-approved. Returning to v1.1.19 needs CJ's fresh decision under the release rules. After a data restore Jarvis stays paused and the moved-aside set stays where it is.

## 12. Expiry and review (proposed; CJ to set)

Expires at the earliest of: installation of any release after v1.1.19; v1.1.19 ceasing to have `v1.1.18` as its retained previous release; any pinned file changing; or 91 days after CJ signs. Review 60 days after signing. UNVERIFIED: these mirror P-08 section 12 and need CJ's words.

## 13. What the target brings back

Everything in v1.1.19 that is not in `v1.1.18` goes away, including the 11 test fixes of `f61fe71`, the `/brief` fix of `c0be7f0` and the backlog fix of `7654c20`. If the target is v1.1.18: the engine-to-GUI import defect in `/brief` returns (RESUME.md, takeover entry), and the database returns to schema 41 as of the pre-install backup. The `test_private_access_browser` intermittent defect is UNRESOLVED either way.

## 14. Approval record

| Step | By | Date | Reference |
|---|---|---|---|
| Draft 1 written | Claude Code (builder) | 2026-11-12 | this file |
| Different-model review | Codex | pending | `60_AUDIT/<file>` |
| Drill on disposable roots | none | pending | No drill covers this playbook. The schema-41-to-42 restore path is the case P-08's drill (code-only and fixture restore) did not exercise for this release. |
| CJ signature | CJ (Christopher Dreher) | 2026-11-13 09:13 -05:00 | Text signed: blob 36fb86d9d498fbc700fc2daa6c44245e09279188, SHA-256 0F21457831D0EE79155635BC33845B9D6A1EE7DE24A526749B9BEB29471EDFF4. Signed without a different-model review or a drill (the rows above stay pending). Applied by CJ with `10_DOCS/SIGN_v1119.ps1`. |
