# Recovery playbook P-10: roll back v1.1.28 to the previous release

**PREPARED ONLY. Nothing here has been run, and nothing here authorizes a tag or an install.**

**Filled at release 2026-11-26 (`70_LOGS/v1128_fill_step9.py`).** Written 2026-11-26 by Claude Code (builder), docs-only, from the v1.1.27 draft of this file (20124de; itself from the v1.1.26 draft at 23b42dc, the v1.1.25 draft at acf1140, the v1.1.24 draft at 2c2b4e0, the v1.1.23 draft 1aac7f5 and the v1.1.22 playbook at e3ca75b) (pins, version and rollback target changed; rollback target now v1.1.27; **schema 46 -> 47: the data-restored path is now the expected one**). Labels: CONFIRMED, UNVERIFIED, HYPOTHESIS. Rollback has never run on a real install. Every placeholder was filled from a real read, never guessed. Approval: D138 (no manual signature).

**This playbook recovers a known version. It can never ship a new one.**

## 0. READ THIS FIRST: what a rollback costs

**v1.1.28 DIFFERENCE (read first). Rolling back v1.1.28 to v1.1.27 RESTORES THE DATABASE from the matched pre-install backup: everything Jarvis wrote after the install leaves the live system, and Jarvis comes back paused.** v1.1.28 adds migration 47 (`ALTER TABLE call_log ADD COLUMN queue_wait_ms INTEGER`; schema 46 -> 47; `git diff 20124de <tag> -- 20_SRC/jarvis_engine/db.py` shows only that migration and its comment). The v1.1.27 engine refuses a newer database (`db.py:628-629` at `20124de`: "the database is newer (47) than this engine (46)"), so the restore is required, not optional. `Invoke-JarvisDbRestoreIfNeeded` (`30_SCRIPTS/jarvis-deploy-lib.ps1:325-351`, unchanged since 20124de) compares `schema` on the live database with the matched pre-install backup; with live `ok 47` and backup `ok 46` it restores (with the `.manager.zip` beside the backup: `manager-recovery.py deployment-restore`, which puts back the database AND the backup's home file tree and keeps the failed set) and the result line reads `database: restored` (code read: CONFIRMED; on a real install: UNVERIFIED; no drill has run a 47 -> 46 rollback, audit `AUDIT_20261126_v1128.md` "What I could not check"). The restore path's `backup_state.safe_database` (`backup_state.py:160`) sets `paused`. This is the same shape as the v1.1.20 rollback (schema 42 -> 46), the last release whose rollback restored data; the text below already describes that path. A `database: unchanged` result here would mean the live schema still equalled the backup's (migration 47 never ran, or the wrong backup matched): stop and report.

**What is lost from the live database, plainly (the expected path for v1.1.28):**

- Every **task record and task step** written after the install (the planner's plans, evidence and results), every agent run and run report row, and every AI call record (`call_log`, including the new `queue_wait_ms`).
- Every **send card and send proposal** written after the install, including any waiting for CJ's click.
- Every **memory row and memory proposal** written after the install, and the new event-loop rules and cursors.
- Everything else Jarvis wrote after the install: chat, work, approvals, Research Desk reports, agent runs, action log.
- **Gmail itself is not rolled back.** Changes the agents made in Gmail after the install stay there (JARVIS/Spam labels; with the spam-move switch ON, as CJ set it on 2026-11-25, moves to Gmail Spam every 30 min). Whether their undo records survive depends on which journal files the restored home tree replaces (UNVERIFIED for this release). Before rolling back, note the Gmail Review history so CJ can undo by hand in Gmail if he wants.

Nothing is destroyed: the whole post-install database is moved aside into `C:\Jarvis\backups\rolled-back_v1.1.28_<time>\` and kept. But it is **not in the live system**, and the older release cannot read it. Getting individual rows back out is a separate, manual job that this playbook does not do.

**What is not lost:** everything that existed at the moment the install took its backup (step D7 of the install). Gmail itself is untouched; Jarvis never deletes mail. Nothing is sent by a rollback.

**Jarvis comes back paused** and stays paused until CJ decides otherwise (section 7.3).

**Because of this, roll back early.** The longer v1.1.28 runs, the more is lost. Under D138 the rollback is pre-authorized only for an unhealthy install or a failed step 11, never for an agent or plan failure; CJ's D138 prompt names it "P-10 rollback per procedure (restoring the schema-46 backup)".

## 1. What differs from v1.1.27's P-10

| Change | Why |
|---|---|
| Target is **`v1.1.27`** (commit `20124de670a0bc7e5dcf1cf9ffe94e549a7c9124`, read live at step 8b, 2026-11-26, `70_LOGS/v1128_step8b_reads.txt`: VERIFIED, manifest `48F57ECCDE1DA5BE05B83726DCE6654D20B86CB3B226268F4FCD96F1F9146511`, schema ok 46): whatever `C:\Jarvis\current\RELEASE.json` said at install time (runbook step 8b, read live and re-read at step 10). Expected today: `v1.1.27`, commit `20124de670a0bc7e5dcf1cf9ffe94e549a7c9124`, a qualified release. | The target is never taken from this document. Section 4 row 4 checks it again. |
| **Schema is 46 -> 47** (expected; the installed schema is read at step 8b, the new one at step 11). v1.1.27 was 46 -> 46 (code-only). Here the target (46) cannot run on 47. | Restore: `database: restored` (`jarvis-deploy-lib.ps1:325-351`, unchanged since `20124de`; CONFIRMED by code read). On a real install: UNVERIFIED. |
| The data-restored path ends **paused** (P-08 section 1, decision 2) and stays paused. | D138 covers P-10 for v1.1.28. |
| Tools come from the v1.1.28 preflight `10_DOCS/RECOVERY_TOOLS_PREFLIGHT_v1128.ps1`, blob `1a22073bad774051c2448d8aba7090b514aa2703` (the `$preBlob` value in `RELEASE_v1128_STEP10.ps1`). It pins the `30_SCRIPTS` and `20_SRC` trees of the v1.1.28 code commit `7a2aa9a` (`56d1e95a...` new: seven new `v1128_*` build scripts, no existing file changed; `e5b0f04a...` new, v1.1.28 code); the install, deploy, rollback and release scripts themselves are unchanged since `20124de` (same blobs, CONFIRMED 2026-11-26). | Run from `$repo`, never from `$clone`. |
| The rollback scripts themselves are unchanged since v1.1.27: `rollback-jarvis.ps1`, `jarvis-deploy-lib.ps1`, `jarvis_release.py`, `manager-recovery.py` do not appear in `git diff --name-only 20124de HEAD -- 30_SCRIPTS`. | CONFIRMED read-only 2026-11-26: `git diff --name-status 20124de 7a2aa9a -- 30_SCRIPTS` lists only seven added `30_SCRIPTS/v1128_*` files (compare, contrast, layout probe, brand icon, planner eval, UI shots + spec); the v1.1.28 product changes are in `20_SRC` (D137 Part A UI, Part B planner + migration 47) |
| No D8 branch (as in v1.1.27). A failed Apply that leaves `current` on v1.1.28 at D8 is stop-and-report. | P-08's `P08_D8_GATE.ps1` is v1.1.8-specific and not re-derived. |

## 2. Pinned tools

Run all tools from a fresh clone, not from the T: checkout. Pinned commit: `7c425c02336d6d3e5dc1b1e960293567c74fd0c1` (the v1.1.28 tag commit).

| File | Git blob | Label |
|---|---|---|
| `30_SCRIPTS/rollback-jarvis.ps1` | `58920df71bea93dea91aa752140432ae168e15de` (at 7c425c0, `git rev-parse`; unchanged from v1.1.27) | fill from `git rev-parse <pin>:<path>` |
| `30_SCRIPTS/jarvis-deploy-lib.ps1` | `107ed35cb8e177136c0df094518bc043f5a300bd` (at 7c425c0, `git rev-parse`; unchanged from v1.1.27) | same |
| `30_SCRIPTS/jarvis_release.py` | `35a5616f67fc5fd299c8fbb62aff2512f2931700` (at 7c425c0, `git rev-parse`; unchanged from v1.1.27) | same |
| `30_SCRIPTS/manager-recovery.py` | `280d1bb9a3a0cdaabefe95eb8c64129bbb54db55` (at 7c425c0, `git rev-parse`; unchanged from v1.1.27) | same |
| `10_DOCS/P03_POST_CHECKS.py`, `P03_RESTORED_STATE_REPORT.py`, `INSTALLED_STATE_CHECK_1-6.py` | `0c4e593eacb84b5d5d8b4a941dff631c219e48a4`, `8fb478690e42549010225595431ba70573e9cb32`, `0d64fbc609b8e571289ebec4c1a0a40afa0bf72f` (at 7c425c0, `git rev-parse`; unchanged from v1.1.27) | expectations for schema 47 (live) and 46 (backup, target) UNVERIFIED |
| `10_DOCS/RECOVERY_TOOLS_PREFLIGHT_v1128.ps1` (run from `$repo`) | `1a22073bad774051c2448d8aba7090b514aa2703` | written 2026-11-26 from the v1127 preflight: the two tree pins and comment lines changed (`70_LOGS/v1128_make_docs.py`) |

The v1.1.27 values in brackets are for comparison only. A blob that differs from them is not wrong; a blob that differs from the line above it is a stop. Pins do not control Python, Git or `__pycache__` under `C:\Jarvis\releases` (P-08 section 2).

## 3. Trigger predicate

**All must be true:**

- `C:\Jarvis\current` is `v1.1.28`.
- The install finished: the installer printed `INSTALLED: YES` and no `DEPLOY FAILED`. A `HEALTHY: NO` install exits 3; that is a finished install and can lead here. A failed start during Apply goes through the installer's own recovery (`Invoke-JarvisRecovery`), not here.
- At least one failed and was recorded: post-release verification (manifest, pins, DB integrity, health); `http://127.0.0.1:8765/healthz` non-200 after one normal restart of the logon task; the engine repeatedly fails to report `core_start`.
- CJ has decided to roll back **knowing section 0**.

**Not triggers:** wanting another version; a data problem with a healthy schema; a security incident (use containment); any problem while v1.1.28 is not current; a Gmail or Calendar mutation gate found ON (report; rollback does not turn gates off); a wrong task, plan or draft by an agent (pause or delete it; that is not a reason to lose all data since install).

**Uncovered means stop, take no pre-approved action, and report to CJ.** This includes any Apply failing at D6, D7 or D8 (P-11 covers part of those), and a D8 failure leaving `current` on v1.1.28.

## 4. Preconditions

Run step 1b. Every row must pass.

| # | Check | Required |
|---|---|---|
| 1 | Volume | T: labeled exactly `AITOOLS` |
| 2 | Tools | Preflight blob and helper blobs match section 2; `-Mode Clone` ends with a folder path and exit 0 |
| 3 | Current | `current` prints `v1.1.28` |
| 4 | Target | `previous` prints exactly the tag the request recorded at install time (`$target`, filled below), and `RELEASE.json` of that release agrees |
| 5 | Target integrity | `verify --dir C:\Jarvis\releases\<target>` prints `VERIFIED`; its `MANIFEST.json` hash equals the request's recorded value |
| 6 | Backup | Exactly one actual `jarvis_*_pre-v1.1.28.db`, its `.manager.zip` beside it, and `schema` on it prints the schema recorded in the request (expected `ok 46`). None or several: stop. Never choose by hand. |
| 7 | No restore in progress | `C:\Jarvis\home\manager-restore.json` does not exist |
| 8 | Engine state | `pause` is `running` or `running (no row)`. `paused` or `killed`: stop and ask CJ (scope restriction). |
| 9 | Leftovers | Existing `rolled-back_*`, `deploy-restore-*`, `restore-kept-*` folders listed and saved |
| 10 | DB set | Which of `jarvis.db`, `-wal`, `-shm` exist is listed and saved |
| 11 | Private access | `private_access_enabled`, `private_access_port` and listeners recorded. Never turn it on to pass a check. |
| 12 | Node restrictions | `node_restrictions` recorded and reported. A `failed_marks` or `own_pauses` entry on `dashboard` or an ancestor survives rollback and blocks health. Tell CJ before step 3. |
| 13 | Window | CJ confirms one exclusive window: no other release, restore, cleanup or agent session on `C:\Jarvis` or the T: repo. |
| 14 | No history leftover | `C:\Jarvis\releases\history.json.tmp` does not exist. Never delete it under P-10. |
| 15 | Gates | Gmail and Calendar mutation gates recorded (expected OFF). Rollback must not change them. |
| 16 | **Loss recorded** | The counts of rows that will be lost are read and saved (step 1b, last block), and CJ has seen them. A zero is still recorded. CJ confirms in writing that losing them is accepted. |

## 5. What the script does

`30_SCRIPTS/rollback-jarvis.ps1 -ExpectedCurrent v1.1.28 -ExpectedTarget <target>`. It refuses before stopping anything if `current` or `previous` differ from those tags, or if `history.json.tmp` exists. Then it stops the `JarvisEngine` task, restores the matched database and manager files ONLY if the schema versions differ (for v1.1.28 they differ, live 47 and backup 46, so it is expected to restore), moves the failed set to `C:\Jarvis\backups\rolled-back_v1.1.28_<time>` (never deletes), switches `current`, and starts the task. It writes only under `C:\Jarvis`. (From the v1.1.27 playbook and P-08 section 5; the script is unchanged since then, but none of this has run on a real install. UNVERIFIED.)

## 6. Exact steps

CJ runs these on the local PC in one PowerShell window. The two values below are filled from the signed request, never from memory:

- `$target` = `v1.1.27` (the rollback target tag, step 8b live read 2026-11-26)
- `$targetMan` = `48F57ECCDE1DA5BE05B83726DCE6654D20B86CB3B226268F4FCD96F1F9146511` (its `MANIFEST.json` SHA-256 from the request, step 8b)

**Step 0: launch check.** Same block as P-08 step 0 (`RECOVERY_PLAYBOOK_P08_ROLLBACK_v117.md` lines 169-173). A Windows PowerShell window with PowerShell 7 module paths first cannot find `Get-FileHash`. Any error: stop, nothing changed.

**Step 1a: tools clone.**

```powershell
$repo = 'T:\010_AITOOLS\JARVIS-ENGINE'
$pin  = '7c425c02336d6d3e5dc1b1e960293567c74fd0c1'
$target = 'v1.1.27'
$targetMan = '48F57ECCDE1DA5BE05B83726DCE6654D20B86CB3B226268F4FCD96F1F9146511'
(Get-Volume -DriveLetter T).FileSystemLabel
git -C $repo hash-object 10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1128.ps1
$out = powershell -NoProfile -ExecutionPolicy Bypass -File "$repo\10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1128.ps1" -Mode Clone -Commit $pin
$out; $LASTEXITCODE
$base = @($out)[-1]; $clone = "$base\repo"; $tool = "$clone\30_SCRIPTS\jarvis_release.py"; $post = "$clone\10_DOCS\P03_POST_CHECKS.py"
```

Blob must match section 2. `PREFLIGHT STOP:` or a non-zero exit: stop, nothing changed.

**Step 1b: read-only preflight.** Save the output.

```powershell
python -I -B $tool current --root C:\Jarvis
python -I -B $tool previous --root C:\Jarvis
python -I -B $tool verify --dir "C:\Jarvis\releases\$target"
(Get-FileHash "C:\Jarvis\releases\$target\MANIFEST.json" -Algorithm SHA256).Hash
Get-Content "C:\Jarvis\releases\$target\RELEASE.json" -Raw
python -I -B $tool schema --file C:\Jarvis\home\data\jarvis.db
$bk = @(Get-ChildItem C:\Jarvis\backups -Filter 'jarvis_*_pre-v1.1.28.db' | Where-Object { $_.Name -match '^jarvis_.+_pre-v1\.1\.28\.db$' })
$bk.Count
Get-ChildItem C:\Jarvis\backups -Filter 'jarvis_*_pre-v1.1.28.db*' | Select-Object Name, Length, LastWriteTime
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

If `private_access_port` is not 8766, repeat the last line with that port. Expected: `v1.1.28`, `$target`, `VERIFIED`, live schema `ok 47` (UNVERIFIED string), backup `ok 46` (or the schema the request recorded), `$bk.Count` 1. A failed row: **stop. Nothing has changed.**

**Last block of step 1b: what WILL be lost (read-only, row 16; for v1.1.28 the restore is the expected path).** Counts of the rows that exist only in the live database. The table names come from `20_SRC/jarvis_engine/db.py` migrations 43 to 47 at the tag commit (the names below are from a read at HEAD and are UNVERIFIED for the tag; re-read them). It opens the database read-only:

```powershell
$py = @'
import sqlite3, sys
c = sqlite3.connect("file:" + sys.argv[1].replace("\\", "/") + "?mode=ro", uri=True)
for t in ("task_record", "task_step", "send_proposal", "personal_memory", "personal_memory_proposal", "event_rule", "event_task", "agent_task", "call_log"):
    try:
        print(t, c.execute("SELECT COUNT(*) FROM " + t).fetchone()[0])
    except Exception as e:
        print(t, "unreadable:", e)
'@
$py | python -I -B - C:\Jarvis\home\data\jarvis.db
```

Save the output with the date and time. Show it to CJ. (This reads a live database that the engine has open; it is a read-only open. A failure here is reported, not worked around. UNVERIFIED.)

**Step 2: final recheck and roll back.** Paste as one block. It runs once, and only if nothing changed. **Do not run it a second time, whatever it prints.**

```powershell
$chk = powershell -NoProfile -ExecutionPolicy Bypass -File "$repo\10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1128.ps1" -Mode Check -Base $base -Commit $pin; $chkExit = $LASTEXITCODE
$cur = python -I -B $tool current --root C:\Jarvis
$prv = python -I -B $tool previous --root C:\Jarvis
$ver = python -I -B $tool verify --dir "C:\Jarvis\releases\$target"
$man = (Get-FileHash "C:\Jarvis\releases\$target\MANIFEST.json" -Algorithm SHA256).Hash
$now = @(Get-ChildItem C:\Jarvis\backups -Filter 'jarvis_*_pre-v1.1.28.db' | Where-Object { $_.Name -match '^jarvis_.+_pre-v1\.1\.28\.db$' })
$mrk = Test-Path C:\Jarvis\home\manager-restore.json
$hst = Test-Path C:\Jarvis\releases\history.json.tmp
"check=$chkExit current=$cur previous=$prv verify=$ver manifest=$man backups=$($now.Count) marker=$mrk historytmp=$hst"
if ($chkExit -eq 0 -and $cur -eq 'v1.1.28' -and $prv -eq $target -and $ver -eq 'VERIFIED' -and $man -eq $targetMan -and $now.Count -eq 1 -and $now[0].Name -eq $bk[0].Name -and -not $mrk -and -not $hst) {
    $t0 = [DateTime]::UtcNow.ToString('yyyy-MM-ddTHH:mm:ss') + '+00:00'
    $t0
    powershell -NoProfile -ExecutionPolicy Bypass -File "$clone\30_SCRIPTS\rollback-jarvis.ps1" -ExpectedCurrent v1.1.28 -ExpectedTarget $target
    $LASTEXITCODE
} else { 'STOP: state changed since step 1. The rollback did not run.' }
```

(block shape: v1.1.27 P-10, itself from P-08.) `$targetMan` is filled from the request, never from this file. Success prints one of these and exit 0 (UNVERIFIED for this release):

```text
ROLLED BACK from v1.1.28 to <target> (started: True; database: restored)
ROLLED BACK from v1.1.28 to <target> (started: True; database: unchanged)
```

For v1.1.28, `database: restored` is the **expected** result (live 47, backup 46). `database: unchanged` would mean the live schema equalled the backup's: **stop, stay as the script left it, report** (section 7.1).

**Step 3: post-checks.** Section 7.1 first; it decides which path ran. Save the output.

**Step 4: restored-state report.** Section 7.3. P-10 then ends, paused.

**Step 5: report.** Section 9.

## 7. State predicates

| State | After the rollback (the only expected path) |
|---|---|
| `current` | `$target` |
| `previous` | `v1.1.28` |
| Manifest / pins | `verify --dir C:\Jarvis\current` passes; hash matches the request |
| Schema | live `ok 46` (the restored pre-install backup; it was `ok 47` before the rollback) |
| `core_start` | `release=<target>`, code `paused`, time after `$t0` |
| `pause` | `paused` |
| Core tick | `core_tick_age_s` 10 or less |
| Task | `Running` |
| Health | **No answer, expected** |
| Listeners | **Not 8765 and not the recorded private port, expected** |
| Data | Every DB-set member step 1 listed is in `rolled-back_v1.1.28_*`, not live. Task, send-card and memory rows written after install are there only. |
| v1.1.28 release folder | present, never removed |

### 7.1 Did the restore run?

```powershell
Get-ChildItem C:\Jarvis\backups -Directory -Filter 'rolled-back_v1.1.28_*' | Select-Object Name, LastWriteTime
Get-ChildItem C:\Jarvis -Directory -Filter 'deploy-restore-*' | Select-Object Name, LastWriteTime
Get-ChildItem C:\Jarvis\home -Directory -Filter 'restore-kept-*' | Select-Object Name, LastWriteTime
python -I -B $post --t0 $t0
```

Expected for v1.1.28: the data-restored result (exactly one new `rolled-back_v1.1.28_*`, one new `deploy-restore-*` and one new `restore-kept-*` folder; `database: restored`). **All four rows must agree, or stop.** No new restore folders with `database: unchanged` is a stop-and-report result here. Also run `python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py"` and read its tag rows with the target's values (UNVERIFIED for these schemas).

### 7.2 Paused after restore, or a real failure?

Good only if every row passes: step 2 shows `database: restored`, `started: True`, exit 0; section 7.1 agrees; `pause` is `paused`; `core_start` is `release=<target>`, code `paused`, after `$t0`; `core_tick_age_s` 10 or less and task `Running`; `schema` on the live DB is `ok 46` and `manager-restore.json` is absent; `current`, manifest and pins as in section 7; no listener on 8765 or the private port and `healthz` says `no answer`; `node_restrictions` saved and every entry reported. Any other result: stop (section 8). These rows prove a live paused core, not that Jarvis could resume.

### 7.3 P-10 ends here, paused

**No resume under P-10, by anyone.** Run the report (reads only), using the exact new folder names from 7.1:

```powershell
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
python -I -B "$clone\10_DOCS\P03_RESTORED_STATE_REPORT.py" --failed-dir 'C:\Jarvis\backups\<new rolled-back folder>' --kept-dir 'C:\Jarvis\home\<new restore-kept folder>' --backup-db $bk[0].FullName > "$repo\70_LOGS\p10_restored_state_$stamp.json"
$LASTEXITCODE
```

(arguments from P-08 line 393.) Required: exit 0, `comparison` is `available`, `retained_files_unchanged` is `true`. Non-zero: stop, stay paused, report. Resuming is a separate CJ decision; whoever scopes it needs P-03 section 7.3's list of what a global resume does.

### 7.4 What a restore changes

`safe_database` (`20_SRC/jarvis_engine/backup_state.py`) rewrites the restored copy so old approvals cannot replay (P-08 section 7.4; unchanged-file status for this release UNVERIFIED). Here the restore also removes everything written since install (section 0). It remains in the moved-aside folder only. **Send cards:** any card that was waiting for CJ's click is gone from the live system; nothing was sent, and nothing will be. Resending needs a new request in the older release.

### 7.5 Files left behind

Never deleted by P-10. Several hold plain copies of Jarvis data: keep on this PC, never upload.

| Path | Holds |
|---|---|
| `C:\Jarvis\backups\rolled-back_v1.1.28_<time>\` | The failed DB set including every row written since install |
| `C:\Jarvis\deploy-restore-<id>\` | Plain copy of the restored DB |
| `C:\Jarvis\home\restore-kept-<id>\` | The manager files replaced |
| `C:\Jarvis\backups\jarvis_*_pre-v1.1.28.db` and `.manager.zip` | The backup, retained |
| `C:\JarvisBackup\jarvis-backup-*.jvbk` (the file from runbook step 8c) | The independent encrypted backup, retained |
| `-shm` and `-wal` beside them | SQLite side files from read-only `schema` |
| `%TEMP%\jx-recovery-tools-<id>\` | Tools clone only |

## 8. Stop conditions

Stop and change nothing further if any of these happen:

- Any section 4 row fails, or the preflight prints `PREFLIGHT STOP`.
- `previous` is not `$target`, or the step 2 recheck prints `STOP`.
- The script prints `ROLLBACK FAILED (...)` or anything but a success line, or `started: False`, or `database: unchanged` (unexpected for v1.1.28).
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
Get-ChildItem C:\Jarvis\backups -Directory -Filter 'rolled-back_v1.1.28_*' | Select-Object Name, LastWriteTime
Get-ChildItem C:\Jarvis -Directory -Filter 'deploy-restore-*' | Select-Object Name, LastWriteTime
Get-ChildItem C:\Jarvis\home -Directory -Filter 'restore-kept-*' | Select-Object Name, LastWriteTime
```

**Do not run the script a second time.** After a success, a second run refuses at `R0 expected`. After an `R3` stop, `current` often still reads v1.1.28 and the same tags would run again. Never change the tags to make a run pass. **If the restore failed and the database is unknown, the independent `.jvbk` from runbook step 8c is the last resort; using it is a separate CJ decision with the recovery key, and is not part of P-10.**

## 9. Evidence

Outputs of steps 1a, 1b (including the loss counts), 2, 3 and 4 with date and time; the trigger that matched and the failed check's output; the `history.json` tail before and after; `$t0` and the exit code; the path section 7.1 found; any `rolled-back_v1.1.28_*` folder name; private-access, `node_restrictions` and gate values before and after; the 7.3 report name and SHA-256. Never capture keys, passphrases, cookies or tokens. Write `50_HANDOFF/HANDOFF_<YYYYMMDD>_p10_run.md`.

## 10. What P-10 may NOT do

- No new code, no edits, no version other than `$target`.
- No tags other than `-ExpectedCurrent v1.1.28 -ExpectedTarget $target`.
- No tag created, moved or deleted.
- No skipped checks, no weakened guard.
- Nothing deleted: not the v1.1.28 release, failed sets, backups (including the `.jvbk`), `history.json.tmp` or the files in 7.5.
- No forced restore outside the script's own condition. No hand-copied database or manager files. No hand-edited `history.json` or `current`. **No copying rows from the moved-aside database into the live one**, by hand or by script.
- No resume, by anyone.
- No manual change to Serve, Tailscale, private access, credentials, models, switches, grants, Gmail or Calendar gates, or scheduled-task definitions. The operation's own effects (7.4) are reported, not undone.

## 11. Rollback of the rollback

None automatic. If the script stopped partway, reversal is best-effort only for caught errors; a crash runs none. Do not assume the old set is back: capture, stay stopped, report. If rollback succeeded but the target is unhealthy: stop and report; nothing further is pre-approved. Returning to v1.1.28 needs CJ's fresh decision under the release rules, and the rows written after install stay in the moved-aside folder; (re-installing v1.1.28 runs migration 47 again on the restored schema-46 database). After a data restore Jarvis stays paused and the moved-aside set stays where it is.

## 12. Expiry and review (proposed; CJ to set)

Expires at the earliest of: installation of any release after v1.1.28; v1.1.28 ceasing to have the recorded target as its retained previous release; any pinned file changing; or 91 days after CJ signs. Review 60 days after signing. UNVERIFIED: these mirror v1.1.27 P-10 section 12 and need CJ's words.

## 13. What the target brings back

Everything in v1.1.28 that is not in the target goes away: (A) the UI pass (one overlay layer stack with a visible X and Esc, the confirm cards for the spam-move switch and the three Gmail undos, self-refreshing send cards, the Drabsnarg brand tokens, local Inter / IBM Plex Mono / Big Shoulders fonts, the new marks, favicons and `jarvis.ico`, the Centerpiece switch) and (B) the planner's low reasoning for gpt-oss with one retry on a blank answer and `no_answer_twice` (the inbox-watcher `empty_thinking` failures return), and the per-call `queue_wait_ms` record. The database returns to the pre-install backup (schema 46), so everything written after the install leaves the live system (section 0). Everything v1.1.27 had stays (the judge fail-safe and low reasoning, the unsubscribe-value fix, exact undo, ids-only journal rows, the API-401 pause, send-card readiness). The spam-move switch state comes from the restored data (CJ set it ON on 2026-11-25, before the backup), UNVERIFIED until read after a rollback. The Centerpiece choice lives in the browser's local storage, not in the database (the target has no such setting). The list of what v1.1.28 fixes is in `50_HANDOFF/HANDOFF_20261126_v1128_build.md` and `10_DOCS/RELEASES.md` (the v1.1.28 build handoff and release notes). The `test_private_access_browser` intermittent defect is UNRESOLVED either way (as of v1.1.27; re-check).

## 14. Approval record

| Step | By | Date | Reference |
|---|---|---|---|
| Draft 1 written | Claude Code (builder) | 2026-11-26 | this file (from the v1.1.27 draft at 20124de, `70_LOGS/v1128_make_docs.py`, then release-specific prose edited by hand and reviewed) |
| Different-model review | Codex | pending | `60_AUDIT/<file>` |
| Drill on disposable roots | none | pending | No drill covers this playbook. The data-restored 47 -> 46 path has not been exercised on a real install (audit `AUDIT_20261126_v1128.md`, UNVERIFIED). |
| CJ signature | Approved under D138 (CJ standing approval via chat 2026-11-26: D117/D123/D125/D127/D130/D134 terms carried to the v1.1.28 install; no manual signature) | 2026-11-26 | Text approved: blob 2d5daf5e581f2063984af2a27c9b30b9ccce775a, SHA-256 F6D10CF75F973EF7D7DFC06D2276847DE824C6B446109C1BD06353DB498D9D78 (this file before this row changed). |
