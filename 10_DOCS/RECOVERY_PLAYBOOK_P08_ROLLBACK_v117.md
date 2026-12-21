# Recovery playbook P-08: roll back v1.1.8 to v1.1.7

**SIGNED by CJ (Christopher Dreher), 2026-11-06.** See section 14.

| Field | Value |
|---|---|
| ID and version | P-08, draft 5 (2026-11-06). Draft 2 applied audit finding L2 and added the D8 branch. Draft 3 applied confirm finding C1: the gate imports the native Utility module, and step 0 checks the window. Draft 4 recorded CJ's decisions of 2026-11-06 20:02 EST and filled the pins. Draft 5 moves the tools pin to the D90 commit, which changed `40_TESTS` only. Neither changes a step, gate or condition. |
| Authority | Session B section 10.3, playbook entry format. Ratified rule A2 and ADR-037/062/117. CJ's decision 4 of 2026-11-06. |
| Item | Roadmap 1-1, the recovery playbook register |
| Author | Claude Code (builder), docs-only |
| Status | **SIGNED by CJ, 2026-11-06.** Codex reviewed draft 1 in `60_AUDIT/AUDIT_20261106_v118.md`, draft 2 in `AUDIT_20261106_v118_confirm.md` and draft 3 in `AUDIT_20261106_v118_confirm2.md`: READY WITH MINOR FIXES, nothing above LOW. Codex did not review drafts 4 and 5: CJ's sign-off rule takes no further round for a verdict with nothing above LOW. CJ signed draft 5 on 2026-11-06: blob `99b310831f7edad52ff9b49290b51dcf203d8c2b`, SHA-256 `6a0d70ea6d51e583195e4ed3347b95661d203c75116c9d12227f596ffb5d1a29`. Recording the signature changed this file's blob. No step here has been run on a real install. |
| Based on | Signed P-03 draft 7, blob `2cb138823ca58f5963354eeae081954a4d4b9279`. P-03's lessons are kept. What changed is in section 1.1. |

**This playbook recovers a known version. It can never ship a new one.**

## 1. CJ's decisions before signing

1. **Data restore stays conditional.** v1.1.7 and v1.1.8 are both schema 22, so the normal rollback changes code only. It does not replace or restore the DB or the manager files, so everything written since install is kept. This follows CJ's answer for P-03 (2026-11-04). ACCEPTED by CJ, 2026-11-06 20:02 EST: the same here, with no forced restore.
2. **Data-restored path ends paused.** ACCEPTED by CJ, 2026-11-06 20:02 EST: the same as P-03, CJ's ruling of 2026-11-05. No resume under P-08. Resuming is a separate CJ decision after the restored-state report.
3. **Precondition 8 stays a scope restriction.** ACCEPTED by CJ, 2026-11-06 20:02 EST: the same as P-03. An intentionally paused broken v1.1.8 stays outside P-08.
4. **The D8 case. ADOPTED by CJ, 2026-11-06, as a separate branch.** Section 3.1 is written to Codex's advice (`60_AUDIT/AUDIT_20261106_v118.md` section 5). It is its own branch with its own conditions, not a widened trigger, and signing P-08 signs it. An unknown `current` or an unresolved history failure stays stop-and-report.
5. **Expiry and review date.** ACCEPTED by CJ, 2026-11-06 20:02 EST, as section 12 states them.
6. **Rollback has still never run on a real install.** Fixture tests and two synthetic drills pass, and the live part of K11 stays open. Signing means CJ accepts that.

### 1.1 What changed from P-03

| Change | Why |
|---|---|
| The rollback takes `-ExpectedCurrent v1.1.8 -ExpectedTarget v1.1.7` and refuses before stopping anything on a mismatch | v1.1.8 item 9. P-03's row 4 hazard and the M3 race, where the target could change between the final recheck and the script's own read, are closed in code. |
| It refuses on a leftover `releases\history.json.tmp` | Item 9. Codex's D8 analysis. |
| The success line names the data path: `database: unchanged` or `database: restored` | Suggestion (b). P-03 had to infer it from folders alone. Section 7.1 still checks the folders. |
| A second run with the same tags refuses at `R0 expected` | A side effect of item 9. P-03 could only warn. The "do not run it twice" rule stays. |
| A separate preflight, `RECOVERY_TOOLS_PREFLIGHT_v118.ps1` | The signed preflight has v1.1.7's pins inside it and must not change. |
| The target has a different-model audit | v1.1.7 is audited READY, unlike v1.1.6. P-03's point 2 does not arise. |
| A forced fall-through is refused, not noticed afterwards | Drill scenario C |
| A separate D8 branch, section 3.1, with its gate `P08_D8_GATE.ps1` | CJ's decision 2 of 2026-11-06. P-03 never covered this state. |
| Step 0, a launch check, and a gate that imports the native Utility module itself | Confirm finding C1. Windows PowerShell with PowerShell 7's module folders first in an inherited `PSModulePath` cannot find `Get-FileHash`. |

## 2. Pinned target

| Item | Value | Status |
|---|---|---|
| Tag | `v1.1.7`, annotated tag object `0b8e0c87b78b126aa22713ac90b12ebfeda74199` | CONFIRMED from the repo |
| Commit | `562a62c15b376543211185c55317de1ec206fb97` | CONFIRMED |
| Tree | `75d73ef6457d48a3b77a4a896b8b84e7e5731246` | CONFIRMED |
| Audited source | `2b4f0a8f582b17761b3a2c3492403c5068c43117`, tests 1,448 | CONFIRMED from repo records |
| Expected `MANIFEST.json` SHA-256 | `2b519935e6e65e5c14c00438e51b16f3e8b0c5319b5f51588851a07a8421bac9` (356 files) | CONFIRMED on 2026-11-06 by step 11 of the v1.1.7 runbook, and reproduced by the P-08 drill's real stage. Section 4 re-checks it on the host. |
| Schema | 22, in both v1.1.7 and v1.1.8 | CONFIRMED in source: no migration added |

### Pinned tools

**All of these run from a fresh clone, not from the T: checkout.** P-03 section 2 "Why a clone" gives the reasoning, and it applies unchanged. Pinned commit: `91ff152318d13a5e5ef7d354b1a915a48289dc4e`, the last commit that changed `20_SRC`, `30_SCRIPTS` or `40_TESTS`.

The values below were read at that commit on 2026-11-06 and all match. **They move if any later finding changes code**, and then the preflight's own pins move with them. CONFIRMED the same day: `-Mode Clone` and `-Mode Check` at this commit both exit 0.

| File | Git blob |
|---|---|
| `30_SCRIPTS/rollback-jarvis.ps1` | `58920df71bea93dea91aa752140432ae168e15de` |
| `30_SCRIPTS/jarvis-deploy-lib.ps1` | `45cdeacd69f39e49deb1518d03979eee744675ba` |
| `30_SCRIPTS/jarvis_release.py` | `f6e2d62d7a2186a9a000184b2becc39b94d2b6ca`, unchanged since v1.1.7 |
| `30_SCRIPTS/manager-recovery.py` | `280d1bb9a3a0cdaabefe95eb8c64129bbb54db55`, unchanged since v1.1.7 |
| `10_DOCS/P03_POST_CHECKS.py` | `0c4e593eacb84b5d5d8b4a941dff631c219e48a4`, the helper P-03 pinned |
| `10_DOCS/P03_RESTORED_STATE_REPORT.py` | `8fb478690e42549010225595431ba70573e9cb32`, the helper P-03 pinned |
| `10_DOCS/RECOVERY_TOOLS_PREFLIGHT_v118.ps1` | `0343b54c67c13c1f5289644de0affb21d6331fdb`, the blob the drill used |
| `10_DOCS/P08_D8_GATE.ps1` | `e24fd339f25718bbc9f4a38b22ec93dedf7acd25`. The D8 branch only. |

Trees: `30_SCRIPTS` `fa19bd2887c77edd473d96331384080dc9336d36` and `20_SRC` `ccc0c43e19d8e9acce6e593935f21ad098989c4c`.

The helpers keep their P-03 names. Neither depends on a version: they take paths and read state. Their help text mentions v1.1.7 folders, and that text is only help.

**Limits of this control.** P-03 section 2's limits apply: it does not pin Python, the Git program, or `__pycache__` inside `C:\Jarvis\releases`.

**CONFIRMED by the drill:** the tools ran from a real C: clone made by this preflight, against a disposable root. **UNVERIFIED:** a run against `C:\Jarvis`.

## 3. Trigger predicate

**All of these must be true:**

- `C:\Jarvis\current` is v1.1.8.
- v1.1.8's install finished, meaning the installer reported `INSTALLED: YES` and did not print `DEPLOY FAILED`. From v1.1.8 the installer exits 3 on `HEALTHY: NO`. That is an install that finished, so it can lead here. A failed start during install goes through the installer's own recovery (`Invoke-JarvisRecovery`), not this playbook.
- At least one of these failed and was recorded:
  - post-release verification (manifest, seven pins, DB integrity, health);
  - `http://127.0.0.1:8765/healthz` stays non-200 after one normal restart of the logon task;
  - the engine repeatedly fails to report `core_start`.
- CJ has decided to roll back.

**Not triggers:** a wish to change version, a data problem with a healthy schema, a security incident (use containment instead), or any problem while v1.1.8 is not installed.

**Uncovered cases.** Any case P-08 does not cover means **stop, take no pre-approved action, and report to CJ.** That includes any Apply that fails at D6, D7 or D8 and leaves `current` on v1.1.7: that belongs to P-09 (`10_DOCS/RECOVERY_PLAYBOOK_P09_FAILED_APPLY_v118.md`) once CJ has signed it, and until then nothing covers it, because P-07 existed only for v1.1.7 and has expired. A D8 failure leaving `current` on v1.1.8 is section 3.1's case, and only that one. An unknown `current`, or a history failure nobody has explained, stays stop-and-report.

### 3.1 The D8 branch

**Adopted by CJ on 2026-11-06. This is a separate branch, not a wider trigger.** It covers exactly one state: a v1.1.8 Apply that stopped at D8 with `current` left on v1.1.8, because the switch's history write failed and `current` could not be put back. v1.1.8 never started, and the install did not finish, so the trigger above does not apply and neither does section 4's list. It is written to Codex's advice (`60_AUDIT/AUDIT_20261106_v118.md` section 5).

**All of these must be true.** The Gate column is a row of `10_DOCS/P08_D8_GATE.ps1`, which reads and changes nothing. Rows marked CJ cannot be checked by a script.

| # | Condition | Required | Gate row |
|---|---|---|---|
| G1 | Saved D8 evidence | The saved Apply output has exactly one `DEPLOY FAILED (D8 switch)` line, no other `DEPLOY FAILED` line, and `INSTALLED: NO`. The line says `putting current back failed` or `putting current back did not hold`, names v1.1.8 as current, and does not say `current was put back`. | `saved evidence`, `failure kind` |
| G2 | Current identity | `current` prints exactly `v1.1.8`, and `verify --dir C:\Jarvis\current` prints `VERIFIED` | `current`, `current verifies` |
| G3 | Target identity | `previous` prints exactly `v1.1.7`, `verify` on it prints `VERIFIED`, and its manifest matches section 2 | `target`, `target verifies`, `target manifest` |
| G4 | Stopped task | `JarvisEngine` is read as one object, in state `Ready` | `task` |
| G5 | No surviving listener | Nothing listens on 8765 or the private port | `listeners` |
| G6 | No history leftover | No `releases\history.json.tmp`, of any kind | `no history leftover` |
| G7 | History intact | `history.json` reads as JSON, every row has a tag, the last row is the v1.1.7 switch, no row names v1.1.8, and no `failed_start` row names v1.1.7 | `history intact` |
| G8 | History understood | The reason in the D8 line is recorded, and CJ says why the next history write will succeed. **A failure nobody can explain stays stop-and-report:** the rollback's own switch writes that same file. | CJ |
| G9 | Post-previous predicate | The same walk `previous` makes, taken from v1.1.7, ends at `v1.1.6`, and that release verifies. Anything else: stop. | `previous afterwards` |
| G10 | Complete backup pair | **Exactly one** actual `jarvis_<stamp>_pre-v1.1.8.db`, its `.manager.zip` beside it, and `schema` on it prints `ok 22` | `backup pair` |
| G11 | The pair is this attempt's | Exactly one `C:\Jarvis\scratch\u4-v1.1.8-<stamp>` folder, with the same stamp. Deploy makes both from one value (`jarvis-deploy-lib.ps1:141-142,156`). | `backup matches the attempt` |
| G12 | Live database | `schema` on the live DB prints `ok 22`. D8 never touches it, so a damaged DB here is not this state. | `live database` |
| G13 | Pause | `pause` is `running` or `running (no row)` | `pause` |
| G14 | Never started | The latest `core_start` names v1.1.7, not v1.1.8 | `never started` |
| G15 | Restore marker | `C:\Jarvis\home\manager-restore.json` does not exist | `no restore marker` |
| G16 | Node restrictions | As section 4 row 12 | CJ |
| G17 | Private access | As section 4 row 11 | Recorded |
| G18 | Exclusive window | As section 4 row 13 | CJ |
| G19 | CJ's decision | CJ has decided to roll back from this state, having read the gate's output | CJ |

**What this branch does not change.** Sections 5, 8, 9, 10 and 11 apply to it as written, with the differences in sections 6.1 and 7.6. The rollback command and its tags are the same. The data path differs: G12 means the script has nothing to restore, so `database: restored` is a stop here.

**Why this is safe to pre-approve, and what it rests on.** CONFIRMED by the drill (section 14.1): from this state the real rollback refuses on a leftover temp file and on an unknown `current`, and otherwise keeps the DB, starts real fixture v1.1.7, and leaves `previous` on v1.1.6. UNVERIFIED: all of it on a real install.

## 4. Preconditions

Run the read-only commands in section 6, step 1. Every row must pass.

| # | Check | Required |
|---|---|---|
| 1 | Volume | T: is labeled exactly `AITOOLS` |
| 2 | Tools | The preflight blob matches section 2, `-Mode Clone` ends with the folder path and exit 0, and the helper blobs match section 2 |
| 3 | Current release | `current` prints `v1.1.8` |
| 4 | Target selection | `previous` prints exactly `v1.1.7` |
| 5 | Target integrity | `verify --dir C:\Jarvis\releases\v1.1.7` passes, and `MANIFEST.json` matches section 2 |
| 6 | Backup | **Exactly one** actual `jarvis_*_pre-v1.1.8.db` exists, not counting `-wal`, `-shm` or `.manager.zip` names. Its `.manager.zip` is beside it, and `schema` on it prints `ok 22`. None, or more than one: stop. Never choose one by hand. |
| 7 | No restore in progress | `C:\Jarvis\home\manager-restore.json` does not exist |
| 8 | Engine state | `pause` in the post-checks output is `running` or `running (no row)`. If it is `paused` or `killed`, stop and ask CJ. If the output is an error because the DB is damaged or missing, record that and continue. This row is a scope restriction. |
| 9 | Earlier restore leftovers | Listed and saved, so section 7.1 can tell new folders from old ones |
| 10 | DB set | Which of `jarvis.db`, `-wal` and `-shm` exist in `C:\Jarvis\home\data` is listed and saved. A missing `jarvis.db` is allowed and recorded. |
| 11 | Private access | `private_access_enabled` and `private_access_port` are recorded, and so is any listener on that port. Never turn private access on to pass a check. |
| 12 | Node restrictions | `node_restrictions` is recorded, and every entry is reported to CJ. A `failed_marks` or `own_pauses` entry on the `dashboard` node or one of its ancestors survives a code-only rollback, so health could not reach 200. Tell CJ before step 3, and stop unless CJ accepts ending at a section 8 stop. An entry on any other node does not prevent health. This row does not authorize resuming any node. |
| 13 | Exclusive window | CJ confirms one maintenance window: no other release, restore, cleanup or agent session on `C:\Jarvis` or the T: repo until P-08 ends. If that cannot be assured, stop. |
| 14 | No history leftover | `C:\Jarvis\releases\history.json.tmp` does not exist. The rollback refuses on it anyway. It means an earlier history write failed and nobody has looked. Stop and report. Never delete it under P-08. |

**Row 4 is now enforced twice.** The script reads `current` and `previous` itself and refuses before stopping anything if either differs from the tags it was given (CONFIRMED by tests and by the drill). A release that fails its manifest can no longer send it silently to an older one.

**Row 6 still matters, and the code does not enforce it.** With no backup found, the script skips the data step without saying so, even if the DB is damaged (`Invoke-JarvisDbRestoreIfNeeded`). With several, it takes the last by name.

## 5. What the script does

`rollback-jarvis.ps1 -ExpectedCurrent v1.1.8 -ExpectedTarget v1.1.7` runs these steps in this order:

1. Checks inputs and the path guard, and that both tags look like `v1.2.3`.
2. Reads `current` and refuses unless it equals the expected tag.
3. Reads `previous` and refuses unless it equals the expected tag.
4. Refuses if `releases\history.json.tmp` exists, in any form.
5. Stops the `JarvisEngine` task. **Every refusal above happens before this, with nothing changed.**
6. If needed, restores the matched DB and manager files. The failed set is moved to `C:\Jarvis\backups\rolled-back_v1.1.8_<time>`, never deleted. A restore also changes the restored DB on purpose, and Jarvis comes back paused and stays paused (sections 7.3 and 7.4).
7. Switches `C:\Jarvis\current` to v1.1.7 in one step, using the tag it compared.
8. Starts the task and waits for `core_start` from v1.1.7.

It writes only under `C:\Jarvis`.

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
git -C $clone rev-parse HEAD:10_DOCS/P03_POST_CHECKS.py HEAD:10_DOCS/P03_RESTORED_STATE_REPORT.py
python -I -B $tool current --root C:\Jarvis
python -I -B $tool previous --root C:\Jarvis
python -I -B $tool verify --dir C:\Jarvis\releases\v1.1.7
(Get-FileHash C:\Jarvis\releases\v1.1.7\MANIFEST.json -Algorithm SHA256).Hash
python -I -B $tool schema --file C:\Jarvis\home\data\jarvis.db
$bk = @(Get-ChildItem C:\Jarvis\backups -Filter 'jarvis_*_pre-v1.1.8.db' | Where-Object { $_.Name -match '^jarvis_.+_pre-v1\.1\.8\.db$' })
$bk.Count
Get-ChildItem C:\Jarvis\backups -Filter 'jarvis_*_pre-v1.1.8.db*' | Select-Object Name, Length, LastWriteTime
Test-Path C:\Jarvis\home\manager-restore.json
Test-Path C:\Jarvis\releases\history.json.tmp
Get-ChildItem C:\Jarvis\home\data -Filter 'jarvis.db*' | Select-Object Name, Length, LastWriteTime
python -I -B $post
Get-ChildItem C:\Jarvis\backups -Directory -Filter 'rolled-back_*' | Select-Object Name, LastWriteTime
Get-ChildItem C:\Jarvis -Directory -Filter 'deploy-restore-*' | Select-Object Name, LastWriteTime
Get-ChildItem C:\Jarvis\home -Directory -Filter 'restore-kept-*' | Select-Object Name, LastWriteTime
Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue | Where-Object LocalPort -in 8765,8766 | Select-Object LocalAddress, LocalPort, OwningProcess
```

If `private_access_port` is not 8766, run the last line again with that port added. Any failed row in section 4: **stop. Nothing has changed.**

**Step 2: check the backup found in step 1.** `$bk.Count` must be 1.

```powershell
python -I -B $tool schema --file $bk[0].FullName
Test-Path ($bk[0].FullName + '.manager.zip')
```

**Step 3: final recheck and roll back.** Paste this as one block. It runs the rollback once, and only if nothing changed since step 1. **Do not run it a second time, whatever it prints.**

```powershell
$chk = powershell -NoProfile -ExecutionPolicy Bypass -File "$clone\10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v118.ps1" -Mode Check -Base $base -Commit $pin; $chkExit = $LASTEXITCODE
$cur = python -I -B $tool current --root C:\Jarvis
$prv = python -I -B $tool previous --root C:\Jarvis
$ver = python -I -B $tool verify --dir C:\Jarvis\releases\v1.1.7
$man = (Get-FileHash C:\Jarvis\releases\v1.1.7\MANIFEST.json -Algorithm SHA256).Hash
$now = @(Get-ChildItem C:\Jarvis\backups -Filter 'jarvis_*_pre-v1.1.8.db' | Where-Object { $_.Name -match '^jarvis_.+_pre-v1\.1\.8\.db$' })
$mrk = Test-Path C:\Jarvis\home\manager-restore.json
$hst = Test-Path C:\Jarvis\releases\history.json.tmp
"check=$chkExit current=$cur previous=$prv verify=$ver manifest=$man backups=$($now.Count) marker=$mrk historytmp=$hst"
if ($chkExit -eq 0 -and $cur -eq 'v1.1.8' -and $prv -eq 'v1.1.7' -and $ver -eq 'VERIFIED' -and $man -eq '2b519935e6e65e5c14c00438e51b16f3e8b0c5319b5f51588851a07a8421bac9' -and $now.Count -eq 1 -and $now[0].Name -eq $bk[0].Name -and -not $mrk -and -not $hst) {
    $t0 = [DateTime]::UtcNow.ToString('yyyy-MM-ddTHH:mm:ss') + '+00:00'
    $t0
    powershell -NoProfile -ExecutionPolicy Bypass -File "$clone\30_SCRIPTS\rollback-jarvis.ps1" -ExpectedCurrent v1.1.8 -ExpectedTarget v1.1.7
    $LASTEXITCODE
} else { 'STOP: state changed since step 1. The rollback did not run.' }
```

Success prints one of these two lines, and exit code 0:

```text
ROLLED BACK from v1.1.8 to v1.1.7 (started: True; database: unchanged)
ROLLED BACK from v1.1.8 to v1.1.7 (started: True; database: restored)
```

**The race is much smaller, not gone.** The script compares its own reads with the tags and uses those same values, so a target change before its read refuses. A change between its read and its switch stays possible, and `switch` then re-verifies the release it was given. Section 4 row 13 is the control for what remains.

**Step 4: post-checks.** Run section 7.1 first. It decides which "after" column of section 7 applies. Save the output.

**Step 5, data-restored path only: restored-state report.** Follow sections 7.2 to 7.4. P-08 then ends, paused. Skip this step on the code-only path.

**Step 6: report.** Follow section 9.

### 6.1 Steps for the D8 branch

CJ runs these on the local PC, in one PowerShell window. Do not run step 1b or step 3 above on this branch.

**Step B1: make the tools clone.** Exactly step 0, then step 1a. Then check the gate's blob, which must match section 2:

```powershell
git -C $clone rev-parse HEAD:10_DOCS/P08_D8_GATE.ps1
```

**Step B2: read-only gate.** Save the output as evidence. Set `$apply` to the file holding the saved Apply console output.

```powershell
$apply = '<saved Apply output file>'
$task = 'unknown'
try { $obj = @(Get-ScheduledTask -TaskName JarvisEngine -ErrorAction Stop); if ($obj.Count -eq 1) { $task = "$($obj[0].State)" } } catch { $task = 'unknown' }
$pp = (python -I -B $post | Out-String | ConvertFrom-Json).private_access_port
$ports = @(8765, 8766, $pp)
$lsText = 'unknown'
try { $ls = @(Get-NetTCPConnection -State Listen -ErrorAction Stop | Where-Object LocalPort -in $ports | ForEach-Object { "$($_.LocalAddress):$($_.LocalPort)" }); $lsText = 'none'; if ($ls.Count) { $lsText = $ls -join ',' } } catch { $lsText = 'unknown' }
"task=$task listeners=$lsText"
powershell -NoProfile -ExecutionPolicy Bypass -File "$clone\10_DOCS\P08_D8_GATE.ps1" -Tool $tool -Post $post -ApplyOutput $apply -TaskState $task -Listeners $lsText
$LASTEXITCODE
python -I -B $post
```

Expected: every row starts `PASS`, then `D8 GATE PASSED` and 0. **Anything else: stop. Nothing has changed.** Record `private_access_enabled`, `private_access_port` and `node_restrictions` from the last command.

**Step B3: CJ decides.** CJ reads the output and rows G8, G16, G18 and G19 of section 3.1. Nothing runs until CJ says so.

**Step B4: final gate and roll back.** Paste this as one block, after setting `$bkName` to the backup's name from step B2. It runs the rollback once, and only if the gate still passes. **Do not run it a second time, whatever it prints.**

```powershell
$bkName = '<backup file name from step B2>'
$chk = powershell -NoProfile -ExecutionPolicy Bypass -File "$clone\10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v118.ps1" -Mode Check -Base $base -Commit $pin; $chkExit = $LASTEXITCODE
$task = 'unknown'
try { $obj = @(Get-ScheduledTask -TaskName JarvisEngine -ErrorAction Stop); if ($obj.Count -eq 1) { $task = "$($obj[0].State)" } } catch { $task = 'unknown' }
$lsText = 'unknown'
try { $ls = @(Get-NetTCPConnection -State Listen -ErrorAction Stop | Where-Object LocalPort -in $ports | ForEach-Object { "$($_.LocalAddress):$($_.LocalPort)" }); $lsText = 'none'; if ($ls.Count) { $lsText = $ls -join ',' } } catch { $lsText = 'unknown' }
$gate = powershell -NoProfile -ExecutionPolicy Bypass -File "$clone\10_DOCS\P08_D8_GATE.ps1" -Tool $tool -Post $post -ApplyOutput $apply -TaskState $task -Listeners $lsText; $gateExit = $LASTEXITCODE
$now = @(Get-ChildItem C:\Jarvis\backups -Filter 'jarvis_*_pre-v1.1.8.db' | Where-Object { $_.Name -match '^jarvis_.+_pre-v1\.1\.8\.db$' })
$gate
"check=$chkExit gate=$gateExit task=$task listeners=$lsText backups=$($now.Count)"
if ($chkExit -eq 0 -and $gateExit -eq 0 -and $now.Count -eq 1 -and $now[0].Name -ceq $bkName) {
    $t0 = [DateTime]::UtcNow.ToString('yyyy-MM-ddTHH:mm:ss') + '+00:00'
    $t0
    powershell -NoProfile -ExecutionPolicy Bypass -File "$clone\30_SCRIPTS\rollback-jarvis.ps1" -ExpectedCurrent v1.1.8 -ExpectedTarget v1.1.7
    $LASTEXITCODE
} else { 'STOP: state changed since step B2. The rollback did not run.' }
```

Success prints this line and exit code 0. No other line is a success on this branch:

```text
ROLLED BACK from v1.1.8 to v1.1.7 (started: True; database: unchanged)
```

**Step B5: post-checks.** Section 7.6. Save the output.

**Step B6: report.** Follow section 9, and say the D8 branch ran.

## 7. State predicates

| State | Before | After, code-only path | After, data-restored path (paused end state) |
|---|---|---|---|
| `current` | `v1.1.8` | `v1.1.7` | `v1.1.7` |
| `previous` | `v1.1.7` | `v1.1.8` (section 8 explains why this matters) | `v1.1.8` |
| Installed manifest | | `verify --dir C:\Jarvis\current` passes, and the hash matches section 2 | Same |
| Seven service pins | | All verify | All verify |
| DB | `schema` result recorded | `ok 22` | `ok 22` |
| Latest `core_start` | `release=v1.1.8` | `release=v1.1.7`, code `running`, time after `$t0` | `release=v1.1.7`, code `paused`, time after `$t0` |
| `pause` | `running` | `running` | `paused` |
| Core tick | | `core_tick_age_s` is 10 or less | Same. The core ticks while paused. |
| Task `JarvisEngine` | | `Running` | `Running` |
| Health | Failing, per the trigger | `http://127.0.0.1:8765/healthz` returns 200. This proves the dashboard answered, nothing more. | **No answer, expected.** |
| Listeners | Recorded | `127.0.0.1:8765`. On the recorded private port: `127.0.0.1` listening if step 1 showed private access enabled, nothing if disabled. | **Neither 8765 nor the recorded private port, expected.** |
| Data | DB set listed | All rows and files written since install are still live | Every DB-set member step 1 listed is in the `rolled-back_v1.1.8_*` folder, not live |
| v1.1.8 release folder | Present | Still present, never removed | Same |
| Private access and Serve | Enabled flag and port recorded | Unchanged from step 1 | Private access is off in the DB (section 7.4). Serve is not touched. |

The installed-state script in `10_DOCS/INSTALLED_STATE_CHECKS_1-6.md` covers most of the "after" columns. Read its expected tag values as v1.1.7. Its row 10 (health) does not apply to the data-restored path. Use `$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py`, not the `70_LOGS` copy.

**On the D8 branch these columns do not apply: use section 7.6.**

### 7.1 First post-check: which path ran?

The success line now says, and it comes from the script's own `Database` value. **Check it against the folders all the same**, because a line is not proof.

```powershell
Get-ChildItem C:\Jarvis\backups -Directory -Filter 'rolled-back_v1.1.8_*' | Select-Object Name, LastWriteTime
Get-ChildItem C:\Jarvis -Directory -Filter 'deploy-restore-*' | Select-Object Name, LastWriteTime
Get-ChildItem C:\Jarvis\home -Directory -Filter 'restore-kept-*' | Select-Object Name, LastWriteTime
python -I -B $post --t0 $t0
```

| Evidence, compared with step 1 | Code-only path | Data-restored path |
|---|---|---|
| Success line | `database: unchanged` | `database: restored` |
| New `backups\rolled-back_v1.1.8_*` folder | None | Exactly one, holding each DB-set member step 1 listed. If step 1 listed no `jarvis.db`, the folder holds no `jarvis.db`, and that is correct. |
| New `C:\Jarvis\deploy-restore-*` folder | None | Exactly one |
| New `home\restore-kept-*` folder | None | Exactly one |

**All four rows must agree. If they do not, stop (section 8).** Section 4 row 6 requires the `.manager.zip`, so the older database-only restore cannot be the path here.

### 7.2 Data-restored path: paused after restore, or a real failure?

Paused-after-restore is the good result only if **every** row passes. Any other result is a real failure: stop (section 8).

**These rows prove a live paused core. They do not prove Jarvis could resume.**

```powershell
(Get-ScheduledTask -TaskName JarvisEngine).State
Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue | Where-Object LocalPort -in 8765,8766 | Select-Object LocalAddress, LocalPort, OwningProcess
try { (Invoke-WebRequest http://127.0.0.1:8765/healthz -UseBasicParsing -TimeoutSec 5).StatusCode } catch { 'no answer' }
```

| # | Check | Required | Why |
|---|---|---|---|
| 1 | Step 3 | `database: restored`, `started: True`, exit code 0 | `Started` is true once `core_start` is logged, even while paused (drill, scenario D) |
| 2 | Section 7.1 | All four rows show the data-restored path | Proves the restore ran in this run |
| 3 | `pause` | `paused` | Set by `safe_database` |
| 4 | `core_start` | `detail` is `release=v1.1.7`, `code` is `paused`, `core_start_after_t0` is `true` | Excludes a stale row |
| 5 | Core alive | `core_tick_age_s` is 10 or less, task is `Running` | Excludes a core that logged `core_start` and then died. A failure means liveness is unconfirmed, not that the restore failed. Stop all the same. |
| 6 | Database | `schema` prints `ok 22`, and `manager-restore.json` does not exist | Excludes a half-finished restore |
| 7 | Release | `current`, manifest, pins and `previous` as in section 7 | Excludes a failed switch |
| 8 | Ports | No listener on 8765 or the recorded private port, and health says `no answer` | The supervisor refuses the start while paused, including the `dashboard` autostart |
| 9 | Restrictions | `node_restrictions` is saved. Every `failed_marks`, `own_pauses`, `held_by_node`, `agents_killed`, `agents_paused`, `workers_not_active`, `agents_not_active` and `refusals_since_t0` entry goes into the section 9 report. Refusals with code `paused` are expected. | A global resume clears none of these |

**Row 8 fails closed, and is UNVERIFIED end to end:** no drill has had a real dashboard to refuse. The first real data-restored run settles it.

### 7.3 Data-restored path: P-08 ends here, paused

**No resume under P-08, by anyone.** After section 7.2 passes, run the section 7.4 checks, then this report. It reads only. Use the exact folder names from section 7.1.

```powershell
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
python -I -B "$clone\10_DOCS\P03_RESTORED_STATE_REPORT.py" --failed-dir 'C:\Jarvis\backups\<new rolled-back folder>' --kept-dir 'C:\Jarvis\home\<new restore-kept folder>' --backup-db $bk[0].FullName > "$repo\70_LOGS\p08_restored_state_$stamp.json"
$LASTEXITCODE
```

Required: exit 0, `comparison` is `available`, and `retained_files_unchanged` is `true`. **Any nonzero exit means stop, stay paused, and report (section 8).** Keep the file. The meaning of `available`, `partial` and `unavailable`, the report's sections and its limits are exactly as P-03 section 7.3 gives them. **`available` does not mean every effect is known:** row counts do not detect same-count changes.

**Then stop.** Staying paused is the end state of P-08 on this path. Report to CJ (section 9).

**Resuming is a separate CJ decision, outside P-08.** Whoever scopes it needs P-03 section 7.3's list of what a global resume would do. It is unchanged in v1.1.7 and v1.1.8 by reading.

### 7.4 Data-restored path: what a restore changes

`safe_database` (`20_SRC/jarvis_engine/backup_state.py`) rewrites the restored copy on purpose, so a restore cannot replay old approvals or resume old work. It applies to the state at the pre-v1.1.8 backup, not the state just before rollback. The nine rewrites and their post-checks are exactly P-03 section 7.4's table, and the file did not change for v1.1.8. **They are not the whole effect:** the operation replaces the entire database and the `agents` and `accounts` trees, so everything else returns to its backup value too.

A post-check of `no table` passes. Any other mismatch is a stop.

### 7.5 Data-restored path: files left behind

**P-08 never deletes any of these.** Several hold a plain, unencrypted copy of Jarvis data: keep them on this PC and never upload them.

| Path | What it holds |
|---|---|
| `C:\Jarvis\backups\rolled-back_v1.1.8_<time>\` | The failed DB set as it stood, including rows written since install |
| `C:\Jarvis\deploy-restore-<id>\` | A plain copy of the restored DB |
| `C:\Jarvis\home\restore-kept-<id>\` | The manager files that were replaced |
| `C:\Jarvis\backups\jarvis_*_pre-v1.1.8.db` and `.manager.zip` | The backup itself, retained |
| `-shm` and `-wal` files beside that backup and beside the live DB | SQLite side files that appear after a read-only `schema` read |
| `%TEMP%\jx-recovery-tools-<id>\` | The tools clone and its marker. No Jarvis data. Both paths leave it. |

### 7.6 D8 branch: state afterwards

| State | Before | After |
|---|---|---|
| `current` | `v1.1.8` | `v1.1.7` |
| `previous` | `v1.1.7` | **`v1.1.6`.** Not v1.1.8, as on the normal path: v1.1.8 has no switch row in history, so it is never a `previous`. |
| `history.json` | Last row is the v1.1.7 switch | Exactly one new row: a v1.1.7 switch. Still no row names v1.1.8. |
| Installed manifest | | `verify --dir C:\Jarvis\current` passes, and the hash matches section 2 |
| Seven service pins | | All verify |
| DB | `ok 22` | `ok 22`. Not replaced or restored: existing rows stay. The start itself adds its usual rows. |
| Latest `core_start` | `release=v1.1.7`, from before the Apply | `release=v1.1.7`, code `running`, time after `$t0` |
| `pause` | `running` | `running` |
| Core tick | | `core_tick_age_s` is 10 or less |
| Task `JarvisEngine` | `Ready` | `Running` |
| Health | No answer | `http://127.0.0.1:8765/healthz` returns 200. This proves the dashboard answered, nothing more. |
| Listeners | None | `127.0.0.1:8765`. On the recorded private port: `127.0.0.1` listening if private access is enabled, nothing if disabled. |
| Folders | Recorded | No new `rolled-back_*`, `deploy-restore-*` or `restore-kept-*` folder |
| `releases\v1.1.8` | Present | Still present, never removed, not marked failed. It blocks a re-run. |
| Backup pair and scratch folder | Present | Present, never removed |

```powershell
python -I -B $tool current --root C:\Jarvis
python -I -B $tool previous --root C:\Jarvis
python -I -B $tool verify --dir C:\Jarvis\current
(Get-FileHash C:\Jarvis\current\MANIFEST.json -Algorithm SHA256).Hash
Get-Content C:\Jarvis\releases\history.json -Raw
(Get-ScheduledTask -TaskName JarvisEngine).State
python -I -B $post --t0 $t0
python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py"
Get-ChildItem C:\Jarvis\backups -Directory -Filter 'rolled-back_*' | Select-Object Name, LastWriteTime
Get-ChildItem C:\Jarvis -Directory -Filter 'deploy-restore-*' | Select-Object Name, LastWriteTime
Get-ChildItem C:\Jarvis\home -Directory -Filter 'restore-kept-*' | Select-Object Name, LastWriteTime
```

**Any difference is a stop.** Read the 1-6 rows with v1.1.7's values, and read its `previous` row as `v1.1.6`.

## 8. Stop conditions

Stop and change nothing further if any of these happen:

- Any section 4 precondition fails, or the preflight prints `PREFLIGHT STOP`.
- D8 branch: any row of section 3.1 fails, the gate prints anything but `D8 GATE PASSED`, the step B4 block prints `STOP`, the success line says `database: restored`, or any row of section 7.6 fails.
- `previous` prints anything other than `v1.1.7`, or the step 3 recheck prints `STOP`.
- The script prints any `ROLLBACK FAILED (...)` message, or anything other than the success line.
- `started: False`. The script exits 0 in that case, so read the line.
- The rows of section 7.1 disagree, or show more than one new folder of a kind.
- Any "after" check for the path that ran fails.
- Data-restored path: any row of section 7.2 fails, any post-check in section 7.4 mismatches, or the section 7.3 report exits nonzero.
- A credential, key or passphrase would be needed.

**What the messages mean:**

| Message starts | Engine stopped? | State |
|---|---|---|
| `ROLLBACK FAILED (R0 inputs)` | No | Nothing changed |
| `ROLLBACK FAILED (R0 expected)` | No | Nothing changed. `current` is not what step 3 read: something else moved it, or this is a second run. |
| `ROLLBACK FAILED (R1 previous)` | No | Nothing changed |
| `ROLLBACK FAILED (R1 expected)` | No | Nothing changed. The target differs: for example v1.1.7 no longer passes its manifest. |
| `ROLLBACK FAILED (R1 history)` | No | Nothing changed. Row 14. |
| `ROLLBACK FAILED (R1 stop)` | **Unknown.** The stop failed or timed out. | The message says so |
| `ROLLBACK FAILED (R3 database)`, `(R2 switch)`, `(R4 start)` | **Yes, or not confirmed running** | Unknown or mixed. See below. |

**Not a stop, on the data-restored path:** `pause` is `paused`, `core_start` code is `paused`, health has no answer, and neither 8765 nor the recorded private port is listening. On the code-only path, each of them is a stop.

On a stop, keep the output, do not retry, and take no other recovery action. Report to CJ.

**If step 3 was interrupted, or stopped with `R1 stop`, `R2`, `R3` or `R4`, treat the state as unknown or mixed.** A crash leaves no message at all. Capture this, read-only, and report it. Never remove the marker, and never retry, under P-08.

```powershell
python -I -B $tool current --root C:\Jarvis
(Get-ScheduledTask -TaskName JarvisEngine).State
Test-Path C:\Jarvis\home\manager-restore.json
Get-Content C:\Jarvis\home\manager-restore.json -ErrorAction SilentlyContinue
Test-Path C:\Jarvis\releases\history.json.tmp
Get-ChildItem C:\Jarvis\home\data -Filter 'jarvis.db*' | Select-Object Name, Length, LastWriteTime
Get-ChildItem C:\Jarvis\backups -Directory -Filter 'rolled-back_v1.1.8_*' | Select-Object Name, LastWriteTime
Get-ChildItem C:\Jarvis -Directory -Filter 'deploy-restore-*' | Select-Object Name, LastWriteTime
Get-ChildItem C:\Jarvis\home -Directory -Filter 'restore-kept-*' | Select-Object Name, LastWriteTime
```

The marker file holds folder paths only. While it exists, the engine's store refuses to open the database, so Jarvis cannot start. Once the database step has begun, the marker stays even if the manager trees were put back.

**Do not run the script a second time.** After a success, a second run with the same tags refuses at `R0 expected` (drill, scenario B). After an `R3` stop, `current` commonly still reads v1.1.8, so the same tags would pass their checks and run again. **Never change the tags to make a run pass:** after a success, `previous` prints v1.1.8, so other tags would switch forward.

## 9. Evidence to capture

- Output of steps 1a, 1b, 2, 3 and 4, with date and time, including the step 3 recheck line.
- D8 branch: the saved Apply output, the output of steps B1, B2, B4 and B5, each gate line, CJ's recorded reason for row G8, and the step B4 status line.
- The trigger that matched and the failed check's output.
- `C:\Jarvis\releases\history.json` tail, before and after.
- The name of any `rolled-back_v1.1.8_*` folder, if one was made.
- `$t0` and the exit code from step 3.
- Which path section 7.1 found, with the success line and the listings it compared.
- The private-access and `node_restrictions` values from step 1 and after.
- Data-restored path: the section 7.2 output, each section 7.4 post-check, and the section 7.3 report's file name and SHA-256.
- Any interrupted-run capture from section 8.

Never capture key values, passphrases, cookies or tokens.

**Post-run report to CJ and journal entry.** The section 10.4 journal is not built yet. Until it is, write `50_HANDOFF/HANDOFF_<YYYYMMDD>_p08_run.md` with the evidence, effects reconciled, and the state left behind.

## 10. What this playbook may NOT do

- No new code, no edits, and no version other than v1.1.7.
- No tags other than `-ExpectedCurrent v1.1.8 -ExpectedTarget v1.1.7`.
- No skipped checks, and no weakening of any guard.
- No irreversible change: nothing deleted, including the v1.1.8 release, failed sets, backups and `history.json.tmp`.
- No forced DB or manager-file restore outside the script's own condition.
- No hand-copying of a database or manager files. No hand-editing of `history.json` or the `current` junction.
- No deleting the files in section 7.5.
- No resume, by anyone, under P-08.
- No additional manual changes to Serve, Tailscale, private access, credentials, models, switches, grants or scheduled-task definitions.
- That rule covers manual changes only. **The operation itself has effects, and P-08 reports them rather than undoing them** (section 7.4). The code-only path does not replace or restore the database or the manager trees, and it keeps existing rows and files. The normal stop and start, and the runtime after them, still write to the database as usual: `core_start`, status and work records. **Do not read this as byte-identical database contents after the start.** The D8 branch is the same.
- No tag creation, moving or deletion.
- No use to ship any version.

## 11. Rollback of the rollback

There is no automatic path back.

- **If the script stopped partway:** reversal is best-effort, for errors the code catches. A crash runs none of it, and a failed reversal can leave files split between live, kept and failed-set folders. Do not assume the old set is back. Capture the section 8 evidence, stay stopped and report.
- **If rollback succeeded but v1.1.7 is unhealthy:** stop and report. P-04 is not drafted, and P-03 has expired by then, so nothing further is pre-approved.
- **After the D8 branch:** the same. v1.1.8 was never installed there, so P-03's expiry may not have fired. Whether P-03 applies is CJ's fresh decision on P-03's own terms. P-08 does not hand over to it.
- **Returning to v1.1.8:** not part of P-08. It needs CJ's fresh decision under the release rules (D68).
- **After a data restore:** Jarvis stays paused, and the moved-aside set stays in `C:\Jarvis\backups\rolled-back_v1.1.8_<time>`. Reversing it is not pre-approved.

## 12. Expiry and review

P-08 expires at the earliest of: installation of any release subsequent to v1.1.8; after v1.1.8 is installed, v1.1.7 ceasing to be the retained previous release; any pinned file changing; or 91 days after CJ signs.

**Next review date:** 60 days after CJ signs. This is a review field only: it does not change the expiry.

Both accepted by CJ on 2026-11-06 at 20:02 EST. Codex noted an ambiguity in P-03's second clause, about when it becomes active. "After v1.1.8 is installed" answers that here as CJ's wording did for P-03.

**The D8 branch is the one part of P-08 that applies while v1.1.8 is not installed.** Its state exists only straight after a failed Apply, so the same expiry covers it. It is also spent once that attempt is abandoned, a reading CJ accepted on 2026-11-06 at 20:02 EST.

## 13. What v1.1.7 brings back

**Fixed in v1.1.8, returning on rollback:**

| Issue | Effect |
|---|---|
| L1, shutdown gaps | The DB can stay open and services unstopped when a shutdown step fails |
| L2, concurrent read of `recorded` | Can raise in tests. Production has no reader. |
| K2 `list_md` and hard-linked files | Listed, then refused at read. LOW hypothesis. |
| K3 GUI README wording | Out of date again in the installed copy |
| Installer exit code | `HEALTHY: NO` exits 0 again, for the release's own installer |

**Not affected by rolling back:** recovery tools run from the clone, so the expected-tag checks stay available for this playbook. The next rollback after that would need its own playbook.

**Present in both versions:** K5, K10, K11, K13, K16, K17-A and K17-B, as in P-03 section 13, with the same reading: at the last read every cloud provider was disabled and every lane was local.

## 14. Approval record

| Step | By | Date | Reference |
|---|---|---|---|
| Draft 1 written | Claude Code (builder), under CJ's decision 4 | 2026-11-06 | `50_HANDOFF/HANDOFF_20261106_v118_build.md` |
| Drill of draft 1 on disposable roots | Claude Code (builder), under CJ's decision 4 | 2026-11-06 | Section 14.1 |
| Different-model review of draft 1 | Codex | 2026-11-06 | `60_AUDIT/AUDIT_20261106_v118.md`, finding L2 and D8 advice |
| Draft 2: L2 wording, D8 branch by CJ's decision 2 | Claude Code (builder) | 2026-11-06 | `50_HANDOFF/HANDOFF_20261106_v118_fixes.md` |
| Drill of draft 2 | Claude Code (builder) | 2026-11-06 | Section 14.1 |
| Targeted confirm of draft 2 | Codex | 2026-11-06 | `60_AUDIT/AUDIT_20261106_v118_confirm.md`: NEEDS CORRECTIONS, finding C1 |
| Draft 3: gate imports the native Utility module, step 0 added | Claude Code (builder) | 2026-11-06 | `50_HANDOFF/HANDOFF_20261106_v118_confirm_fixes.md` |
| Drill of draft 3 | Claude Code (builder) | 2026-11-06 | Section 14.1 |
| Targeted confirm of draft 3 | Codex (GPT-6) | 2026-11-06 | READY WITH MINOR FIXES, nothing above LOW: `60_AUDIT/AUDIT_20261106_v118_confirm2.md`, commit `50da3ac`, audited HEAD `fa5b81b`. C1 closed. The drill was replayed independently, 121 of 121 (section 14.1). The one LOW, L1, was in a handoff, not in this playbook. Live operation stays UNVERIFIED. |
| CJ's answers to section 1 | CJ | 2026-11-06 20:02 EST | Points 1 to 3 and 5, section 12's expiry and review dates, and the reading that the D8 branch is spent once the attempt is abandoned. Point 4 was adopted earlier on 2026-11-06. Point 6 is accepted by signing. |
| Pins filled in, and CJ's answers recorded (draft 4) | Claude Code (builder), with CJ's decisions of 2026-11-06 | 2026-11-06 | Section 2 and step 1a. `50_HANDOFF/HANDOFF_20261106_v118_signoff_prep.md`. Codex did not review draft 4: CJ's sign-off rule takes no further round for a verdict with nothing above LOW. |
| Tools pin moved to the D90 commit (draft 5) | Claude Code (builder), with CJ's decision D90 | 2026-11-06 | Section 2 and step 1a. `50_HANDOFF/HANDOFF_20261106_v118_d90.md`. `20_SRC` and `30_SCRIPTS` are unchanged, so every other pin stands. |
| **CJ signature** | CJ (Christopher Dreher) | 2026-11-06 | Reviews: `60_AUDIT/AUDIT_20261106_v118.md` (draft 1), `60_AUDIT/AUDIT_20261106_v118_confirm.md` (draft 2), `60_AUDIT/AUDIT_20261106_v118_confirm2.md` (draft 3). Drills: section 14.1, on disposable roots only, builder at `eb522ee` and Codex's replay at `fa5b81b`. Text signed: the blob and SHA-256 that `50_HANDOFF/HANDOFF_20261106_v118_d90.md` records. |
| Signature recorded, DRAFT removed, CJ's decision recorded | Claude Code (builder), with CJ's decisions of 2026-11-06 21:19 EST | 2026-11-06 | CJ entered the date in the row above. Clear-and-scan authorized at v1.1.8: `10_DOCS/RELEASE_v118_INSTALL_RUNBOOK.md` records its scope. `50_HANDOFF/HANDOFF_20261106_v118_signed.md` |

### 14.1 Drill evidence

The harness and logs are gitignored and stay on this PC in `70_LOGS`.

**Draft 3 drill, the current evidence.** Run at `eb522ee`, gate blob `e24fd339f25718bbc9f4a38b22ec93dedf7acd25`, in Windows PowerShell 5.1 at BelowNormal, started through `cmd` so the module path was really inherited. Clone, selftest, run and tools Check all ran under that path.

| Item | Value |
|---|---|
| Result, PowerShell 7's module folders first | 121 of 121, exit 0, six core starts, four recorded stops, empty tripwire, tools Check 0 |
| Result, native-only module path | 121 of 121, exit 0, tools Check 0 |
| Before the fix, disclosed | At `e95b1ea`, gate blob `36481d7e581c243381e3c269a6f5cdc69e50d13c`, with PowerShell 7's folders first: scenario G failed 20 of 31 on `Get-FileHash` not being recognized, exit 1. The other scenarios passed. That run used a copy of the harness without its "clone is at the T: HEAD" line, because the clone was deliberately older. |
| What changed in scenario G | 31 checks, up from 28. New: `Get-FileHash` really is hidden from a plain child with PowerShell 7's folders first, and the gate passes on the forced D8 state under that path and under a native-only path. The module path is set inside the scenario, so these three do not depend on how the drill was launched. |
| Other scenarios | Setup 4, I 28, E 9, A 16, B 5, C 8, D 20, as draft 2 |
| `70_LOGS/p08_drill.ps1` SHA-256 | `acf8755670fdaec1769d0a79ef23c658ad55d59ff75dc06e8417e7e893f1f3b5`. It now imports the native Utility module too, because it hashes. |
| `70_LOGS/p08_drill.py` SHA-256 | `43fd5865f47664cf97f476ac8d3cca4086b6fb619be3e9ee1e023f653f099109`, unchanged |
| `70_LOGS/p08_drill_run4_console.txt` SHA-256 | `a21748e815c69288f5711c08b05bb16e247f175a17c8525464de2c29d3786707` |
| `70_LOGS/p08_drill_results.json` SHA-256 | `27fc924fb2138ec50305afbac803ffba25d0f6a111417eb75b03573f4a136a65` |
| Suite regression | `40_TESTS/test_p08_gate_module_path.py` starts the real gate from Python with each module path. Its two Python helpers are stand-ins. |
| Codex's independent replay | At `fa5b81b`, from a fresh tools clone, started from Python with PowerShell 7's module folders first: 121 of 121, exit 0, G 31, six core starts, four recorded stops, empty tripwire. Its result JSON matches the SHA-256 above. Codex adapted a scratch copy of the harness, on the terms `60_AUDIT/AUDIT_20261106_v118_confirm2.md` section 5 states. |
| Drill code against the pinned commit | `git diff eb522ee 91ff152` is empty for `20_SRC`, `30_SCRIPTS`, the gate, the preflight and `P03_POST_CHECKS.py`. Only `40_TESTS` changed between them. |

**Draft 2 drill, kept as history.** Its harness and results are now `70_LOGS/p08_drill_run3.ps1` and `70_LOGS/p08_drill_results_run3.json`, with the hashes below. It adds scenario G, the D8 branch gate, and section 7.6's checks to scenario I.

| Item | Value |
|---|---|
| Result | Every scenario **PASS**, **118 of 118 checks**, root `jx-p08-65323dd8`, 2026-11-06 13:59 to 14:00. Six real core starts, four recorded stops, no tripwire. |
| Earlier run, disclosed | The first draft 2 run failed scenario G, 4 of 28 (`p08_drill_run2_console.txt`, SHA-256 `608f3c2faa11b4b54b895ff99f754ea66eec06b7de121497e849395f0df07d67`). In PowerShell 5.1 the gate read `history.json` as one row, so it stopped on a good state. PowerShell 7 passed. The gate and the harness were fixed and the drill re-run. The other scenarios passed in that run too. |
| Code under test | Commit `b07c2ab2a5e3c4d6aca0d03b5e395e3e1a90cd11`. Its `20_SRC`, `30_SCRIPTS` and `40_TESTS` trees equal the fixes commit `fdf75ca`. |
| Tools | The real `Invoke-JarvisRollback`, `jarvis_release.py`, `manager-recovery.py`, `P03_POST_CHECKS.py` and `P08_D8_GATE.ps1`, from a real C: clone made and checked by `RECOVERY_TOOLS_PREFLIGHT_v118.ps1` (blob `0343b54c67c13c1f5289644de0affb21d6331fdb`) |
| `70_LOGS/p08_drill.ps1` SHA-256 | `9493ad50e5fcea9820d0ca18b8ce40b3286996e7bcd3b8e67590bce98ac728c1` |
| `70_LOGS/p08_drill.py` SHA-256 | `43fd5865f47664cf97f476ac8d3cca4086b6fb619be3e9ee1e023f653f099109` |
| `70_LOGS/p08_drill_run3_console.txt` SHA-256 | `4488b62d66886ba43b4a35716640dab070beda8f4c041015a66da83d6932ad3b` |
| `70_LOGS/p08_drill_results.json` SHA-256 | `b018cf588bd571ad8e9188e7eade4558a7a6db9f771336c000e5c0d73d965685` |
| Block check | `70_LOGS/v118_block_check.ps1`, SHA-256 `9687454ceb06cca623fecf66365634e3fe7175bb15960e2dbee659e4f618d249`. Steps B2 and B4 and P-09's step 2, taken from these files, run with every outside command mocked: 25 of 25 in PowerShell 5.1 and in 7. It proves what the blocks decide, nothing about a real task. |

| Scenario | Result | Checks | What it showed |
|---|---|---|---|
| Setup | PASS | 4 of 4 | As draft 1 |
| **G. D8 gate** | **PASS** | 28 of 28 | The gate passes on the real forced D8 state in both shells, all 18 rows, and predicts `previous` v1.1.6. It stops at the right row on each of 21 changed states: task running or unreadable, a listener or unreadable listeners, a put-back that held, a second deploy failure, a finished install, no saved output, a history temp file, unreadable history, a v1.1.8 history row, a damaged v1.1.6 or v1.1.7, no manager zip, two backups, another attempt's scratch folder, a restore marker, a paused engine, a v1.1.8 that started, a damaged live DB, and an unknown `current`. Every case was undone, and the gate stopped and started nothing. |
| **I. D8 state and recovery** | **PASS** | 28 of 28 | Draft 1's 19 checks, plus section 7.6: the exact success line, exactly one new v1.1.7 history row, no v1.1.8 row, no restore folders, the v1.1.8 folder and the backup pair kept, and a second run refused at `R0 expected`. |
| E, A, B, C, D | PASS | 9, 16, 5, 8, 20 | As draft 1 |

**Draft 1 drill, kept as history.** Codex checked these hashes and replayed the drill. Copies: `p08_drill_draft1.ps1`, `p08_drill_draft1.py`, `p08_drill_results_draft1.json`.

| Item | Value |
|---|---|
| Result | Every scenario **PASS** on the first run, **81 of 81 checks**, root `jx-p08-86e07a53`, 2026-11-06 09:14 to 09:15. Six real core starts, four recorded stops, no tripwire. No fake `core_start`, so no scenario is INCONCLUSIVE. |
| Code under test | Commit `1bc64f34f3aae33c80c3919880f99cbeb8e37879`. Its `20_SRC`, `30_SCRIPTS` and `40_TESTS` trees equal the build commit `ba28fef`. |
| Tools | The real `Invoke-JarvisRollback`, `jarvis_release.py` and `manager-recovery.py`, from a real C: clone made and checked by `RECOVERY_TOOLS_PREFLIGHT_v118.ps1` (blob `87c62fa052e6f53ff7861d99806602da8e1e7147`) |
| `70_LOGS/p08_drill.ps1` SHA-256 | `fab55424c756bc939c1051e1c7eea4642218d82d1eb7adbcc8fe156993c83d04` |
| `70_LOGS/p08_drill.py` SHA-256 | `4ce98ab035d7298af09b9e63e13e8539dd73d9425a481a018bdf3b21f2d50321` |
| `70_LOGS/p08_drill_run1_console.txt` SHA-256 | `07451ef72fac13f8c86f27f847c53bbe2156ef5190479da121095cc371316904` |
| `70_LOGS/p08_drill_results.json` SHA-256 | `ee00bea5253be05dcc3c0afd3b98497f8a05810d92800571df940164b1547133` |

| Scenario | Result | Checks | What it showed |
|---|---|---|---|
| Setup | PASS | 4 of 4 | v1.1.7 core made a schema-22 DB. `previous` was v1.1.6 before install and v1.1.7 after. |
| **I. D8 state** | **PASS** | 19 of 19 | The real switch, with the history write and the put-back forced to fail, left `current` on v1.1.8 with no history row. A leftover `history.json.tmp` refused with nothing changed. An unknown `current` refused. Then the real rollback recovered: `database: unchanged`, earlier rows kept, v1.1.7 started, `previous` read v1.1.6. |
| **E. Expected tags** | **PASS** | 9 of 9 | Wrong current, wrong target and no tags each refused: no stop, no start, and junction, history, DB set and backups unchanged. |
| **A. Normal rollback** | **PASS** | 16 of 16 | `ROLLED BACK from v1.1.8 to v1.1.7 (started: True; database: unchanged)`. Manifest hash equals the installed v1.1.7 value. 7 of 7 pins. Post-install rows and files kept. |
| **B. Second run** | **PASS** | 5 of 5 | `previous` printed v1.1.8, the old hazard. A second run with the same tags refused at `R0 expected`. |
| **C. Fall-through** | **PASS** | 8 of 8 | With one byte changed in v1.1.7, `previous` fell to v1.1.6, and the rollback refused at `R1 expected` before stopping anything. P-03 could only notice this afterwards. |
| **D. Data restore** | **PASS** | 20 of 20 | On a damaged DB: `database: restored`, `started: True`, restored DB `ok 22`, post-install rows gone from live, failed set kept byte-identical, Jarvis came back paused, no marker left. |

**Safety conditions.** Synthetic data only. No credential: the hook would have ended the core on any `Cred*` or DPAPI lookup, and none occurred. No port or Ollama contact: no violation in any core run, against a baseline of 71 listeners. The hook and watcher each passed their self-tests first. Cleanup: one reparse point, `current`, inside the root, removed with `cmd /c rmdir`, its target confirmed present, then the marker-checked root was deleted.

**No production fingerprint, unlike P-03's drill.** This session forbade any access to `C:\Jarvis`, reads included, so nothing compared it before and after. The evidence that the drill did not touch it is indirect: every call used a `jx-p08-*` root with `-TestRoot`, and the core's hook covers `C:\Jarvis`. The hook's path self-test used a stand-in path, so it never probed `C:\Jarvis` either. The hook covered the drill core only. The release tools ran unhooked.

**Not proven by the drill:**

- `rollback-jarvis.ps1` against the real library. It has `C:\Jarvis` fixed in it, so it ran only as a copy beside a stub library (`40_TESTS/test_rollback_expected_ps.py`). Its parameters, exit codes and success line are CONFIRMED that way. Real `Stop/Start-JarvisEngineTask` are not.
- Real file locks. Nothing held the DB during restore.
- Real services, ports or health. The core had an empty registry and ran no tick, so section 7.2 rows 5 and 8 rest on reading the code.
- Real data size and content, accounts, credentials, Serve or private access, and the real rows behind sections 7.3 and 7.4.
- A DB missing before rollback. Scenario D damaged an existing DB.
- A real v1.1.8 install. It was staged at the build commit with injected facts. `qualify` and D4 were not replayed, and no tag exists.
- The section 6 blocks themselves. They parse in both shells (21 blocks with the runbook, 0 errors), and none has been executed.
- Rollback against `C:\Jarvis`, which is the live part of K11.
- The D8 branch on a real install. The D8 state was forced by making the real switch fail, the task and listener rows were given to the gate as values, and the Apply output was built in the real failure line's format, not printed by a real Apply. Row G8, whether a history failure is understood, cannot be drilled: it is CJ's.
