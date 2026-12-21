# Recovery playbook P-03: roll back v1.1.7 to v1.1.6

**SIGNED by CJ (Christopher Dreher), 2026-11-05.** See section 14.

| Field | Value |
|---|---|
| ID and version | P-03, draft 7 (2026-11-05) |
| Authority | Session B section 10.3, candidate P-03. Ratified rule A2 and ADR-037/062/117. |
| Item | Roadmap 1-1, the recovery playbook register. This is its first entry. |
| Author | Claude Code (builder), docs-only |
| Status | **SIGNED by CJ, 2026-11-05.** Codex reviewed draft 3 on 2026-11-04: NEEDS CORRECTIONS (`60_AUDIT/AUDIT_20261104_p03_review.md`). Draft 4 applies those findings and CJ's decisions of 2026-11-05. Draft 5 changed only the failed-Apply playbook's name, now P-07, and added the uncovered-case rule to section 3. Codex re-checked draft 5 on 2026-11-05: NEEDS CORRECTIONS (`60_AUDIT/AUDIT_20261105_p03_p07_recheck.md`). Draft 6 applies findings N1 to N8 with CJ's decisions of 2026-11-05 and moves the tool pin. Codex's targeted confirm of draft 6 on 2026-11-05: READY WITH MINOR FIXES, nothing above LOW (`60_AUDIT/AUDIT_20261105_n1-n8_confirm.md`). Draft 7 changes only the section 12 expiry, to the wording CJ accepted on 2026-11-05. Under CJ's sign-off rule it takes no further Codex round. CJ signed draft 7 on 2026-11-05. |

**This playbook recovers a known version. It can never ship a new one.**

## 1. CJ's decisions before signing

CJ's answers of 2026-11-04 are recorded under each point. The first three are places where the existing code differs from what this playbook was asked to do. No code may change for v1.1.7, so the draft follows the code and says so.

1. **Data restore is conditional, not automatic.** The brief asks for a matched DB and data restore. The existing rollback restores data only if the live DB's integrity-and-schema result differs from the pre-deploy copy, or the DB is missing (`30_SCRIPTS/jarvis-deploy-lib.ps1:214-219`). v1.1.7 keeps schema 22. So in the normal case **rollback changes code only**, and the DB and manager files stay as they are, including everything written since install. That keeps CJ's data, and it is the recommended behaviour. A forced restore would discard live data and has no step in the script, so this draft leaves it out. If CJ wants a forced restore, it needs its own playbook.
   **CJ, 2026-11-04: YES.** Code-only rollback is acceptable when the schema has not changed (v1.1.6 and v1.1.7 are both schema 22). No forced restore in P-03.
2. **v1.1.6 had no different-model audit.** It qualified under the rules of its time, and its reviews were same-model (K9, roadmap 1-4 still open). Section 10.3 allows only an "already-qualified known-good" target. Signing this playbook means CJ accepts v1.1.6 on that basis.
   **CJ, 2026-11-04: YES.** v1.1.6 is explicitly accepted as the RECOVERY target without a different-model audit. Recovery is not a release. K9 stays open; this acceptance does not close it or claim v1.1.6 was audited.
3. **Rollback has never been run for real.** Fixture tests pass, but no live or isolated-copy drill has been done (K11, roadmap 1-2). Recommendation: complete 1-2 before signing, or sign knowing this.
   **CJ, 2026-11-04: drill BEFORE signing, on a disposable copy only.** Feasibility was then assessed by reading the code. **Run on 2026-11-04 with CJ's authorization: scenarios A to D passed on disposable synthetic data (`50_HANDOFF/HANDOFF_20261104_p03_rollback_drill.md`). The live part of K11 stays open.** If no safe drill were possible without code changes, CJ would sign undrilled for v1.1.7 and the drill would be the first task after install.
4. **Expiry.** **CJ, 2026-11-04: as proposed.** See section 12.
5. **Roadmap 1-2.** **CJ, 2026-11-05: CJ credits the synthetic isolated-copy drill as roadmap 1-2's drill evidence. K11's live part stays open.** The credit covers what the drill did, on synthetic data (section 14.1). The encrypted-backup restore (future P-04) and the real wrapper, task control, file locks and services were not drilled. D80(b) still also needs 1-3, 1-4 and CJ's explicit lift, so D66 stands.
6. **Data-restored path. CJ, 2026-11-05 (audit H1): P-03 ENDS PAUSED. No resume under P-03.** A restore brings back the backup's grants, settings and schedules, not only the nine rewrites in section 7.4. P-03 therefore stops at a read-only restored-state report (section 7.3). Resuming is a separate CJ decision made after reading that report.
7. **Precondition 8. CJ, 2026-11-05 (audit Q18): keep it as a scope restriction.** An intentionally paused broken v1.1.7 stays outside P-03. A paused-code-only branch is future work.
8. **Expiry. CJ, 2026-11-05 (audit M1):** the wording in section 12 replaces the wording of 2026-11-04.
9. **D8 trigger question. CJ, 2026-11-05: NOT adopted for v1.1.7.** A D8 failure that leaves `current` on v1.1.7 or unknown stays uncovered (section 3). The code fix is planned for the next candidate.

## 2. Pinned target

| Item | Value | Status |
|---|---|---|
| Tag | `v1.1.6`, annotated tag object `7e551aa6e14baeb503dc2d4332f079336d33f5bd` | CONFIRMED from the repo and GitHub |
| Commit | `4e1a2d78e8c6036f81fb8ac24373e1ca76f34cf5` | CONFIRMED |
| Tree | `b2fbf2aaf0e2d38390193b2962bfb0228e942f9c` | CONFIRMED |
| Audited source | `f7c96bd8a555ead28238f2b2aa0e7fe6aef01325`, tests 1,443 | CONFIRMED from repo records |
| Expected `MANIFEST.json` SHA-256 | `3dbaff735ab27056523f779504934e849464afa8e6c1f83d23428f3b4f413e0f` (354 files) | CONFIRMED. Computed from git, then matched the installed file at the 1-6 read. See below. |
| Installed `MANIFEST.json` hash, read through `C:\Jarvis\current` | `3dbaff735ab27056523f779504934e849464afa8e6c1f83d23428f3b4f413e0f` | CONFIRMED by the 1-6 read, 2026-11-04. `current` pointed at v1.1.6, and `verify` reported no manifest problems. |
| Schema | 22, in both v1.1.6 and v1.1.7 | CONFIRMED in source |

**How the manifest hash was computed.** The file map, tag and commit were rebuilt from git objects the same way `jarvis_release.stage()` writes them, with Windows line endings. The same method reproduced two known manifests exactly: 2b4f0a8 (`978db67d…`) and 0262384 (retained `70_LOGS/maintenance_staged_MANIFEST.json`). The 1-6 read then found the same value on the installed file. This confirms the state on 2026-11-04 only: section 4 re-checks it before any run.

### Pinned tools

**All of these run from a fresh clone, not from the T: checkout.** Pinned commit: `8daf384a406aeec843483c0bde1ce001f8a5cdc4`. It holds the helpers below, and its `30_SCRIPTS` and `20_SRC` trees equal the v1.1.7 candidate's.

| File | Git blob |
|---|---|
| `30_SCRIPTS/rollback-jarvis.ps1` | `63629901f8d06360e0223af059104fc03b6a9279` |
| `30_SCRIPTS/jarvis-deploy-lib.ps1` | `33de9b8440fab3d5dde6c10833aedfa2a5383fe0` |
| `30_SCRIPTS/jarvis_release.py` | `f6e2d62d7a2186a9a000184b2becc39b94d2b6ca` |
| `30_SCRIPTS/manager-recovery.py` | `280d1bb9a3a0cdaabefe95eb8c64129bbb54db55` |
| `10_DOCS/P03_POST_CHECKS.py` | `0c4e593eacb84b5d5d8b4a941dff631c219e48a4` |
| `10_DOCS/P03_RESTORED_STATE_REPORT.py` | `8fb478690e42549010225595431ba70573e9cb32` |
| `10_DOCS/RECOVERY_TOOLS_PREFLIGHT.ps1` | `178d0465968d00e684d8bdcf8dc5e219b013c73c` |

These tools also import from `20_SRC`, so whole trees are pinned too: `30_SCRIPTS` tree `0442d368ae7654a232845df26a90fa26c42484ee` and `20_SRC` tree `2a5cceb7f5f23531e931719346dd3a83f1ad87d7`. The four `30_SCRIPTS` files are identical at v1.1.6 and at the v1.1.7 candidate (CONFIRMED). The helpers live in `10_DOCS` because `30_SCRIPTS` must not change while the candidate is open. They were tested on throwaway synthetic data only, never on `C:\Jarvis`.

### Why a clone (audit H2)

A matching git tree pins committed objects. It does not pin what Python imports, which comes from the working folder. **`-I -B` is not source-only execution:** `-B` stops Python writing bytecode, not reading it, and `-I` does not stop it loading an existing cache beside the source. Ignored files do not show in plain `git status`. On 2026-11-05 the T: checkout held 104 `.pyc` files in 5 `__pycache__` folders under `20_SRC` and `30_SCRIPTS` (CONFIRMED by the real scan). Nothing suggests any is wrong. They are simply outside every pin.

So `RECOVERY_TOOLS_PREFLIGHT.ps1 -Mode Clone`:

1. Makes a new folder `jx-recovery-tools-<id>` in `%TEMP%`, which must be a plain folder on C: with no junction or link on the path, and not under `C:\Jarvis`.
2. Writes a marker naming the commit, and clones the T: repo into `<folder>\repo` at the pinned commit, with no line-ending conversion. Hooks are off for both the clone and the checkout: `core.hooksPath` points at an empty `no-hooks` folder inside the marker-checked folder, so a globally configured hook does not fire (audit N4).
3. Stops unless the clone holds exactly the tracked files, unchanged, with no link, no cache, no `.pyc`, `.pyo`, `.pyd` or `.pth`, no stray `.py`, and the pins above.

`-Mode Check` repeats step 3, the marker check and the empty `no-hooks` check, and changes nothing.

**Do these tools work from outside T:? Yes, by reading:**

| Tool | Finding | Evidence |
|---|---|---|
| `rollback-jarvis.ps1` | Finds its library and the release tool from its own folder. The root is fixed at `C:\Jarvis`. | `rollback-jarvis.ps1:18-21` |
| `jarvis-deploy-lib.ps1` | `Invoke-JarvisRollback` takes no repo and makes no drive-label check. The label check is in `Invoke-JarvisDeploy` only (`:126-127`). `manager-recovery.py` is found from `$PSScriptRoot`. | `:221`, `:271-309` |
| `jarvis_release.py` | Adds `20_SRC` from its own location. The guard checks destinations under the root, not where the tool lives. | `:65-71`, `:78-85` |
| `manager-recovery.py` | Adds `20_SRC` and `30_SCRIPTS` from its own location. | `:13-16` |

**CONFIRMED** on a scratch clone under `70_LOGS`: `manager-recovery.py` imports, `jarvis_release.py schema` runs, `jarvis_engine` resolves inside the clone, and the clone is still exact afterwards, so `-I -B` left no cache there. **UNVERIFIED:** a run from a real C: clone, or against `C:\Jarvis`. Section 6 step 1 is the first real exercise. If the clone step fails, stop.

**Limits of this control.** It covers the recovery tools. It does not pin the Python install, whose own `site-packages` are outside the clone, and `-I` still processes `.pth` files there. It does not cover `__pycache__` inside `C:\Jarvis\releases`, which `verify` skips (`jarvis_release.py:201`) and which the engine itself may read. **Git is a trusted input.** The control does not pin the Git program, and it does not stop a checkout filter or any other executable setting in Git's system or global config. A filter runs only where `.gitattributes` names it. This repo's names none, so the Git LFS filters configured on this host do not engage (CONFIRMED by reading both on 2026-11-05). A filter that did run could change bytes without `git status` showing it. A change after the final recheck in step 3 is the remaining race (audit M3).

## 3. Trigger predicate

**All of these must be true:**

- `C:\Jarvis\current` is v1.1.7.
- v1.1.7's install finished, meaning the installer reported success. A failed start during install goes through the installer's own recovery (`Invoke-JarvisRecovery`), not this playbook. An Apply that fails at D6, D7 or D8 is covered by `10_DOCS/RECOVERY_PLAYBOOK_P07_FAILED_APPLY.md`.
- At least one of these failed and was recorded:
  - post-release verification (manifest, seven pins, DB integrity, health);
  - `http://127.0.0.1:8765/healthz` stays non-200 after one normal restart of the logon task;
  - the engine repeatedly fails to report `core_start`.
- CJ has decided to roll back.

**Not triggers:** a wish to change version, a data problem with a healthy schema, a security incident (use containment instead), or any problem while v1.1.7 is not installed.

**Uncovered cases (CJ's ruling, 2026-11-05).** Any case that neither P-03 nor P-07 covers means **stop, take no pre-approved action, and report to CJ.** A D8 failure that leaves `current` on v1.1.7 or unknown is one: the install did not report success, so the second condition above fails (P-07 section 3.1). **CJ, 2026-11-05: the D8 widening is NOT adopted for v1.1.7.** That case stays uncovered: stop, take no pre-approved action, and report. The code fix that would make it safe is item 9 of `10_DOCS/NEXT_CANDIDATE_PLAN_v118.md`.

## 4. Preconditions

Run the read-only commands in section 6, step 1. Every row must pass.

| # | Check | Required |
|---|---|---|
| 1 | Volume | T: is labeled exactly `AITOOLS` |
| 2 | Tools | The preflight blob matches section 2, `-Mode Clone` ends with the folder path and exit 0, and the helper blobs match section 2 |
| 3 | Current release | `current` prints `v1.1.7` |
| 4 | Target selection | `previous` prints exactly `v1.1.6` |
| 5 | Target integrity | `verify --dir C:\Jarvis\releases\v1.1.6` passes, and `MANIFEST.json` matches section 2 |
| 6 | Backup | **Exactly one** actual `jarvis_*_pre-v1.1.7.db` exists, not counting `-wal`, `-shm` or `.manager.zip` names. Its `.manager.zip` is beside it, and `schema` on it prints `ok 22`. None, or more than one: stop. Never choose one by hand. |
| 7 | No restore in progress | `C:\Jarvis\home\manager-restore.json` does not exist |
| 8 | Engine state | `pause` in the post-checks output is `running` or `running (no row)`. If it is `paused` or `killed`, stop and ask CJ: the code-only path would then come back paused too, and health could not pass. If the output is an error because the DB is damaged or missing, record that and continue. This row is a scope restriction: a paused broken v1.1.7 is outside P-03 (section 1 point 7). |
| 9 | Earlier restore leftovers | Listed and saved, so section 7.1 can tell new folders from old ones |
| 10 | DB set | Which of `jarvis.db`, `-wal` and `-shm` exist in `C:\Jarvis\home\data` is listed and saved. Section 7.1 checks those members were preserved. A missing `jarvis.db` is allowed and recorded. |
| 11 | Private access | `private_access_enabled` and `private_access_port` are recorded, and so is any listener on that port. These set the section 7 listener rows. Never turn private access on to pass a check. |
| 12 | Node restrictions | `node_restrictions` is recorded, and every entry is reported to CJ. A `failed_marks` or `own_pauses` entry on the `dashboard` node or one of its ancestors survives a code-only rollback, so health could not reach 200. Tell CJ before step 3, and stop unless CJ accepts ending at a section 8 stop. An entry on any other node does not prevent health (`core.py:178-179`, `control.py:80-84`). This row does not authorize resuming any node. |
| 13 | Exclusive window | CJ confirms one maintenance window: no other release, restore, cleanup or agent session on `C:\Jarvis` or the T: repo until P-03 ends. If that cannot be assured, stop. |

**Row 4 matters most.** The script has no target parameter. It re-reads `current` and picks the newest earlier release that still passes its manifest (`jarvis_release.py:458-467`, `jarvis-deploy-lib.ps1:280-286`). If v1.1.6 failed that check, it would silently go to v1.1.5, and section 7 would notice only afterwards. This is why row 13 and the final recheck in step 3 exist. A future expected-target check in the code would need its own authorized candidate.

**Row 6 matters too.** With no backup found, the script skips the data step without saying so, even if the DB is damaged (`jarvis-deploy-lib.ps1:211`). With several, it takes the last by name (`:291-292`).

## 5. What the script does

`rollback-jarvis.ps1` runs these steps in this order:

1. Checks inputs and the path guard.
2. Reads current and previous.
3. Stops the `JarvisEngine` task.
4. If needed, restores the matched DB and manager files. The failed set is moved to `C:\Jarvis\backups\rolled-back_v1.1.7_<time>`, never deleted. A restore also changes the restored DB on purpose, and Jarvis comes back paused and stays paused (sections 7.3 and 7.4).
5. Switches `C:\Jarvis\current` to v1.1.6 in one step.
6. Starts the task and waits for `core_start` from v1.1.6.

It writes only under `C:\Jarvis`.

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
git -C $clone rev-parse HEAD:10_DOCS/P03_POST_CHECKS.py HEAD:10_DOCS/P03_RESTORED_STATE_REPORT.py
python -I -B $tool current --root C:\Jarvis
python -I -B $tool previous --root C:\Jarvis
python -I -B $tool verify --dir C:\Jarvis\releases\v1.1.6
(Get-FileHash C:\Jarvis\releases\v1.1.6\MANIFEST.json -Algorithm SHA256).Hash
python -I -B $tool schema --file C:\Jarvis\home\data\jarvis.db
$bk = @(Get-ChildItem C:\Jarvis\backups -Filter 'jarvis_*_pre-v1.1.7.db' | Where-Object { $_.Name -match '^jarvis_.+_pre-v1\.1\.7\.db$' })
$bk.Count
Get-ChildItem C:\Jarvis\backups -Filter 'jarvis_*_pre-v1.1.7.db*' | Select-Object Name, Length, LastWriteTime
Test-Path C:\Jarvis\home\manager-restore.json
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
$chk = powershell -NoProfile -ExecutionPolicy Bypass -File "$clone\10_DOCS\RECOVERY_TOOLS_PREFLIGHT.ps1" -Mode Check -Base $base -Commit $pin; $chkExit = $LASTEXITCODE
$cur = python -I -B $tool current --root C:\Jarvis
$prv = python -I -B $tool previous --root C:\Jarvis
$ver = python -I -B $tool verify --dir C:\Jarvis\releases\v1.1.6
$man = (Get-FileHash C:\Jarvis\releases\v1.1.6\MANIFEST.json -Algorithm SHA256).Hash
$now = @(Get-ChildItem C:\Jarvis\backups -Filter 'jarvis_*_pre-v1.1.7.db' | Where-Object { $_.Name -match '^jarvis_.+_pre-v1\.1\.7\.db$' })
$mrk = Test-Path C:\Jarvis\home\manager-restore.json
"check=$chkExit current=$cur previous=$prv verify=$ver manifest=$man backups=$($now.Count) marker=$mrk"
if ($chkExit -eq 0 -and $cur -eq 'v1.1.7' -and $prv -eq 'v1.1.6' -and $ver -eq 'VERIFIED' -and $man -eq '3dbaff735ab27056523f779504934e849464afa8e6c1f83d23428f3b4f413e0f' -and $now.Count -eq 1 -and $now[0].Name -eq $bk[0].Name -and -not $mrk) {
    $t0 = [DateTime]::UtcNow.ToString('yyyy-MM-ddTHH:mm:ss') + '+00:00'
    $t0
    powershell -NoProfile -ExecutionPolicy Bypass -File "$clone\30_SCRIPTS\rollback-jarvis.ps1"
    $LASTEXITCODE
} else { 'STOP: state changed since step 1. The rollback did not run.' }
```

Success prints `ROLLED BACK from v1.1.7 to v1.1.6 (started: True)` and exit code 0.

**That line is the same on both paths.** It never says whether data was restored (`rollback-jarvis.ps1:23`). Section 7.1 decides that from the evidence, never from this line.

**The recheck narrows the race; it does not close it.** The script reads `current` and `previous` again itself. A change between this recheck and that read is still possible. Section 4 row 13 is the control for it, and it is why P-03 stops if exclusivity cannot be assured.

**Step 4: post-checks.** Run section 7.1 first. It decides which "after" column of section 7 applies. Save the output.

**Step 5, data-restored path only: restored-state report.** Follow sections 7.2 to 7.4. P-03 then ends, paused. Skip this step on the code-only path.

**Step 6: report.** Follow section 9.

## 7. State predicates

| State | Before | After, code-only path | After, data-restored path, before resume |
|---|---|---|---|
| `current` | `v1.1.7` | `v1.1.6` | `v1.1.6` |
| `previous` | `v1.1.6` | `v1.1.7` (section 8 explains why this is a hazard) | `v1.1.7` |
| Installed manifest | | `verify --dir C:\Jarvis\current` passes, and the hash matches section 2 | Same |
| Seven service pins | | All verify | All verify |
| DB | `schema` result recorded | `ok 22` | `ok 22` |
| Latest `core_start` | `release=v1.1.7` | `release=v1.1.6`, code `running`, time after `$t0` | `release=v1.1.6`, code `paused`, time after `$t0` |
| `pause` | `running` | `running` | `paused` |
| Core tick | | `core_tick_age_s` is 10 or less | Same. The core ticks while paused. |
| Task `JarvisEngine` | | `Running` | `Running` |
| Health | Failing, per the trigger | `http://127.0.0.1:8765/healthz` returns 200. This proves the dashboard answered, nothing more (`server.py:260-261`). | **No answer, expected.** |
| Listeners | Recorded | `127.0.0.1:8765`. On the recorded private port: `127.0.0.1` listening if step 1 showed private access enabled, nothing if disabled. | **Neither 8765 nor the recorded private port, expected.** |
| Data | DB set listed | All rows and files written since install are still live | Every DB-set member step 1 listed is in the `rolled-back_v1.1.7_*` folder, not live |
| v1.1.7 release folder | Present | Still present, never removed | Same |
| Private access and Serve | Enabled flag and port recorded | Unchanged from step 1; this playbook does not touch them | Private access is off in the DB (section 7.4). Serve is not touched. |

The installed-state script in `10_DOCS/INSTALLED_STATE_CHECKS_1-6.md` covers most of the "after" columns. Its expected tag values must be read as v1.1.6, and `previous` will then print `v1.1.7`. Its row 10 (health) does not apply to the data-restored path. To run it, use `$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py`, not the `70_LOGS` copy, which imports from T:.

### 7.1 First post-check: which path ran?

Run these and compare with the step 1 listings. The script's `Database` value (`''` or `'restored'`) exists only inside `Invoke-JarvisRollback` (`jarvis-deploy-lib.ps1:308`). `rollback-jarvis.ps1` does not print it, so a real run can only read what that value leaves on disk. The drill read the value directly and it matched this evidence on both paths (CONFIRMED, scenarios A and D).

```powershell
Get-ChildItem C:\Jarvis\backups -Directory -Filter 'rolled-back_v1.1.7_*' | Select-Object Name, LastWriteTime
Get-ChildItem C:\Jarvis -Directory -Filter 'deploy-restore-*' | Select-Object Name, LastWriteTime
Get-ChildItem C:\Jarvis\home -Directory -Filter 'restore-kept-*' | Select-Object Name, LastWriteTime
python -I -B $post --t0 $t0
```

| Evidence, compared with step 1 | Code-only path (`Database=''`) | Data-restored path (`Database='restored'`) |
|---|---|---|
| New `backups\rolled-back_v1.1.7_*` folder | None | Exactly one, holding each DB-set member step 1 listed. If step 1 listed no `jarvis.db`, the folder holds no `jarvis.db`, and that is correct (`jarvis_release.py:607-612`). |
| New `C:\Jarvis\deploy-restore-*` folder | None | Exactly one |
| New `home\restore-kept-*` folder | None | Exactly one |

**All three rows must agree. If they do not, stop (section 8).** Section 4 row 6 requires the `.manager.zip`, so the older database-only restore (`jarvis-deploy-lib.ps1:228`), which would leave only the first folder and no pause, cannot be the path here.

### 7.2 Data-restored path: paused after restore, or a real failure?

Paused-after-restore is the good result only if **every** row passes. Any other result is a real failure: stop (section 8).

**These rows prove a live paused core. They do not prove Jarvis could resume.** A restored `failed:dashboard` passes all of them, and so do some worker failures (audit M2).

```powershell
(Get-ScheduledTask -TaskName JarvisEngine).State
Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue | Where-Object LocalPort -in 8765,8766 | Select-Object LocalAddress, LocalPort, OwningProcess
try { (Invoke-WebRequest http://127.0.0.1:8765/healthz -UseBasicParsing -TimeoutSec 5).StatusCode } catch { 'no answer' }
```

| # | Check | Required | Why |
|---|---|---|---|
| 1 | Step 3 | Success line with `started: True`, exit code 0 | `Started` is true once `core_start` is logged, even while paused (drill, scenario D) |
| 2 | Section 7.1 | All three rows show the data-restored path | Proves the restore ran in this run, not an earlier one |
| 3 | `pause` | `paused` | Set by `backup_state.py:122` |
| 4 | `core_start` | `detail` is `release=v1.1.6`, `code` is `paused`, `core_start_after_t0` is `true` | `core.py:228`. Excludes a stale row. |
| 5 | Core alive | `core_tick_age_s` is 10 or less, task is `Running` | `core.py:279`, `control.py:175`. Excludes a core that logged `core_start` and then died. A failure means liveness is unconfirmed, not that the restore failed. Stop all the same. |
| 6 | Database | `schema` prints `ok 22`, and `manager-restore.json` does not exist | Excludes a half-finished restore |
| 7 | Release | `current`, manifest, pins and `previous` as in section 7 | Excludes a failed switch |
| 8 | Ports | No listener on 8765 or the recorded private port, and health says `no answer` | `supervisor.py:73` refuses the start, including the `dashboard` autostart (`core.py:241-248`) |
| 9 | Restrictions | `node_restrictions` is saved. Every `failed_marks`, `own_pauses`, `held_by_node`, `agents_killed`, `agents_paused`, `workers_not_active`, `agents_not_active` and `refusals_since_t0` entry goes into the section 9 report. Refusals with code `paused` are expected. | A global resume clears none of these (`control.py:129-132`, `core.py:355-363`), so CJ needs them for any later decision |

**Row 8 fails closed.** If 8765 answers or listens while Jarvis is paused, something is wrong: either a stale process survived the stop, or the reading of the code is wrong. Stop and report. This row is UNVERIFIED end to end: the drill's registry was empty, so no real dashboard was refused. The first real data-restored run settles it.

### 7.3 Data-restored path: P-03 ends here, paused

**No resume under P-03, by anyone.** After section 7.2 passes, run the section 7.4 checks, then this report. It reads only: it opens the live DB with `mode=ro`, and copies the failed set and backup to a private temp folder that it deletes at the end. Use the exact folder names from section 7.1.

```powershell
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
python -I -B "$clone\10_DOCS\P03_RESTORED_STATE_REPORT.py" --failed-dir 'C:\Jarvis\backups\<new rolled-back folder>' --kept-dir 'C:\Jarvis\home\<new restore-kept folder>' --backup-db $bk[0].FullName > "$repo\70_LOGS\p03_restored_state_$stamp.json"
$LASTEXITCODE
```

Required: exit 0, `comparison` is `available`, and `retained_files_unchanged` is `true`. **Any nonzero exit means stop, stay paused, and report (section 8).** The report still prints what it could read, so keep the file.

| `comparison` | Meaning | Exit |
|---|---|---|
| `available` | Every section was read, and the failed set and the backup both opened | 0, if every retained file is unchanged |
| `partial` | A section could not be read, a schedule file could not be read, or the backup is absent or unreadable. `comparison_gaps` lists each one. | 1 |
| `unavailable` | The live DB or the failed DB is absent, unreadable or damaged, so effects after the backup cannot be established | 1 |

**`available` does not mean every effect is known.** Row counts do not detect same-count changes or substitutions: a row changed or replaced with the total unchanged does not appear. Pending counts are by state, so they do not identify individual requests. The report prints these limits in `comparison_limits`. It stays advisory for CJ's separate resume decision.

| Report section | What it compares | Why it matters |
|---|---|---|
| `grants_and_revocations` | Live grants; revoked since backup yet live now; given since backup and gone now | `grants.py:152-160` accepts any row with no `revoked_ts`, and `safe_database` does not touch grants |
| `settings` | Local switch, brain, connectors, lifecycle, team, profile, agent versions, requests, digest, and every other changed key | Restored values replace newer choices. Provider and lane flags are shipped config, not DB rows. |
| `lifecycle_team_profile_tables` | Agent lifecycle, links, management policy | Same |
| `agent_schedules` | Active version, schedule shape, last scheduled task per agent; last run per job | `agent_work.py:35-63` and `scheduler.py:97-117` decide what is due from restored history |
| `pending_requests` | Approvals, tasks, team work, dispatch jobs, held items | What is outstanding after sanitizing |
| `alert_digest_delivery` | Alerts sent since backup that read as unsent now, delivery counts, digest state | `alerts.py:451-460` decides sends from restored delivery state, so an alert may repeat |
| `other_post_backup_effects` | Actions and AI calls after the backup, by fixed words and counts, and every table whose row count differs | Anything else that happened after the backup |

The report prints names, states, counts, timestamps and a short list of plain switches. It never prints other setting values, payloads, task text, grant scopes, tokens or hashes. Keep it on this PC.

**Then stop.** Staying paused is the end state of P-03 on this path. Report to CJ (section 9).

**Resuming is a separate CJ decision, outside P-03.** P-03 pre-approves no resume and gives no command for one. Whoever scopes that decision needs to know what a global resume would do, from reading the code:

- The engine switch goes to running at once (`control.py:129-132`).
- Nodes that only the global pause kept down start at the next tick (`core.py:355-363`). A node with a failed mark, its own pause, or a held state stays down. `failed:dashboard` would keep the dashboard down.
- Restored live grants become usable, including any revoked after the backup.
- Scheduled agent work and jobs that are due run, judged against restored history, so work done after the backup can run again.
- Alert sending resumes from restored delivery records, so an alert sent after the backup can go out again.
- Private access stays off, and accounts stay disconnected.

**Before any such resume,** read this report and run the section 7.4 checks again immediately beforehand, so they describe the state at that moment. Health 200 afterwards would prove only that the dashboard answered.

### 7.4 Data-restored path: what a restore changes

`safe_database` (`20_SRC/jarvis_engine/backup_state.py:104-133`) rewrites the restored copy on purpose, so a restore cannot replay old approvals or resume old work. It applies to the state at the pre-v1.1.7 backup, not the state just before rollback.

**These nine rewrites are not the whole effect of a restore.** The operation replaces the entire database and the `agents` and `accounts` trees (`backup_state.py:159-166`). Everything else returns to its backup value: grants and revocations, `local:switch`, `brain:*`, profiles, lifecycle and team settings, agent schedules, request flags, delivery history, budgets and counters. Rows written since install move aside. Section 7.3's report shows which of these differ. Config files in the backup are checked but not restored (`backup_state.py:85,92-100`).

**Only the pause is CONFIRMED by the drill. Every other row is UNVERIFIED in the drill, because the synthetic DB held no such rows.** They are CONFIRMED by reading the code. `test_manager_release.py:92-101` also asserts the pause and approval rows on fixtures.

| Effect | Code | Post-check, in the `P03_POST_CHECKS.py` output | CJ action |
|---|---|---|---|
| Engine paused | `:122` | `pause` is `paused` | Stays paused. Section 7.3. |
| Project waivers deleted | `:123` | `project_waivers` is 0 | Grant again only if still wanted |
| Private access turned off | `:124-127` | `private_access_enabled` is `false`, or `no settings row` | The phone cannot connect. Turning it back on is CJ's separate choice in local Settings, and is outside P-03. |
| Pending and approved managed approvals expire | `:128` | `approvals_by_state` has no `pending` or `approved` | Old approvals never replay. Approve new requests afresh. |
| Queued and running agent tasks cancelled | `:129` | `agent_tasks_by_state` has no `queued` or `running` | Create newly reviewed tasks if still wanted |
| Queued and claimed team work failed | `:130` | `team_work_by_state` has no `queued` or `claimed` | Create a newly reviewed order if still wanted |
| Queued, launching and running dispatch jobs become `unknown` | `:131` | `dispatch_jobs_by_state` has no `queued`, `launching` or `running` | Check by hand whether each job really ran. Never re-run one blindly. |
| Connected accounts need reconnecting, tokens unlinked | `:132` | `accounts_by_status` shows only `reconnect_required`, and `accounts_with_token_ref` is 0 | Reconnect each account CJ still wants. P-03 never touches credentials. |
| Unfinished Google sign-ins invalidated | `:133` | `google_connections_unused` is 0 | Start the sign-in again if needed |

A post-check of `no table` passes. Any other mismatch is a stop: the restored DB is not what the code should have produced.

### 7.5 Data-restored path: files left behind

**P-03 never deletes any of these.** Removing them is a separate CJ decision, outside this playbook. Several hold a plain, unencrypted copy of Jarvis data: keep them on this PC and never upload them.

| Path | What it holds | Source |
|---|---|---|
| `C:\Jarvis\backups\rolled-back_v1.1.7_<time>\` | The failed DB set as it stood, including rows written since install. No `jarvis.db` if none existed. | `jarvis_release.py:594-612`; drill |
| `C:\Jarvis\deploy-restore-<id>\` | A plain copy of the restored DB | `manager-recovery.py:45`; drill |
| `C:\Jarvis\home\restore-kept-<id>\` | The manager files that were replaced | `backup_state.py:153`; drill |
| `C:\Jarvis\backups\jarvis_*_pre-v1.1.7.db` and `.manager.zip` | The backup itself, retained | Drill |
| `-shm` and `-wal` files beside that backup and beside the live DB | SQLite side files that appear after a read-only `schema` read | Drill. They can show up in the step 1 listing, so step 2 uses `$bk[0]`, the one actual `.db`. |
| `%TEMP%\jx-recovery-tools-<id>\` | The tools clone and its marker. No Jarvis data. Both paths leave it. | `RECOVERY_TOOLS_PREFLIGHT.ps1` |

## 8. Stop conditions

Stop and change nothing further if any of these happen:

- Any section 4 precondition fails, or the preflight prints `PREFLIGHT STOP`.
- `previous` prints anything other than `v1.1.6`, or the step 3 recheck prints `STOP`.
- The script prints an `R0`, `R1`, `R2`, `R3` or `R4` stop message, or anything other than the success line.
- `Started` is `False`.
- The three rows of section 7.1 disagree, or show more than one new folder of a kind.
- Any "after" check for the path that ran fails.
- Data-restored path: any row of section 7.2 fails, any post-check in section 7.4 mismatches, or the section 7.3 report exits nonzero.
- A credential, key or passphrase would be needed.

**Not a stop, on the data-restored path:** `pause` is `paused`, `core_start` code is `paused`, health has no answer, and neither 8765 nor the recorded private port is listening. Those are the expected result of section 7.2, and of P-03's end state. On the code-only path, each of them is a stop.

On a stop, keep the output, do not retry, and take no other recovery action. Report to CJ.

**If step 3 was interrupted, or stopped with `R2`, `R3` or `R4`, treat the state as unknown or mixed.** The script's message may not list what is left. A crash leaves no message at all. Capture this, read-only, and report it. Never remove the marker, and never retry, under P-03.

```powershell
python -I -B $tool current --root C:\Jarvis
(Get-ScheduledTask -TaskName JarvisEngine).State
Test-Path C:\Jarvis\home\manager-restore.json
Get-Content C:\Jarvis\home\manager-restore.json -ErrorAction SilentlyContinue
Get-ChildItem C:\Jarvis\home\data -Filter 'jarvis.db*' | Select-Object Name, Length, LastWriteTime
Get-ChildItem C:\Jarvis\backups -Directory -Filter 'rolled-back_v1.1.7_*' | Select-Object Name, LastWriteTime
Get-ChildItem C:\Jarvis -Directory -Filter 'deploy-restore-*' | Select-Object Name, LastWriteTime
Get-ChildItem C:\Jarvis\home -Directory -Filter 'restore-kept-*' | Select-Object Name, LastWriteTime
```

The marker file holds folder paths only. While it exists, the engine's store refuses to open the database (`db.py:485-489`), so Jarvis cannot start. Once the database step has begun, the marker stays even if the manager trees were put back (`backup_state.py:165-174`).

**Do not run the script a second time.** Base this on what was attempted, not on what `current` shows: after an `R3` stop, `current` commonly still reads v1.1.7 and section 4 row 3 would pass. After a success, `previous` does not treat v1.1.7 as failed (only the installer's recovery marks that), so a second run would switch **forward** to v1.1.7.

## 9. Evidence to capture

- Output of steps 1a, 1b, 2, 3 and 4, with date and time, including the step 3 recheck line.
- The trigger that matched and the failed check's output.
- `C:\Jarvis\releases\history.json` tail, before and after.
- The name of any `rolled-back_v1.1.7_*` folder, if one was made.
- `$t0` and the exit code from step 3.
- Which path section 7.1 found, with the listings it compared.
- The private-access and `node_restrictions` values from step 1 and after.
- Data-restored path: the section 7.2 output, each section 7.4 post-check, and the section 7.3 report's file name and SHA-256.
- Any interrupted-run capture from section 8.

Never capture key values, passphrases, cookies or tokens.

**Post-run report to CJ and journal entry.** The section 10.4 journal is not built yet. Until it is, write `50_HANDOFF/HANDOFF_<YYYYMMDD>_p03_run.md` with the evidence, effects reconciled, and the state left behind.

## 10. What this playbook may NOT do

- No new code, no edits, and no version other than v1.1.6.
- No skipped checks, and no weakening of any guard.
- No irreversible change: nothing deleted, including the v1.1.7 release, failed sets and backups.
- No forced DB or manager-file restore outside the script's own condition.
- No hand-copying of a database or manager files. No hand-editing of `history.json` or the `current` junction.
- No deleting the files in section 7.5.
- No resume, by anyone, under P-03. Resume after a data restore is a separate CJ decision (section 7.3).
- No additional manual changes to Serve, Tailscale, private access, credentials, models, switches, grants or scheduled-task definitions.
- That rule covers manual changes only. **The operation itself has effects, and P-03 reports them rather than undoing them.** A data restore replaces the whole database and the manager trees, so models, switches, grants and schedules can return to older values, and it applies the section 7.4 rewrites, including private access off and account links cleared. On the code-only path nothing in the database changes.
- No tag creation, moving or deletion.
- No use to ship any version.

## 11. Rollback of the rollback

There is no automatic path back.

- **If the script stopped partway:** reversal is best-effort, for errors the code catches. A failed DB copy tries to put the previous set back, and a failed manager swap tries to reverse its moves (`jarvis_release.py:641-654`, `backup_state.py:167-174`). A crash runs neither, and a failed reversal can leave files split between live, kept and failed-set folders. Do not assume the old set is back. Capture the section 8 evidence, stay stopped and report.
- **If rollback succeeded but v1.1.6 is unhealthy:** stop and report. P-04 (restore from encrypted backup) is not yet drafted, so nothing further is pre-approved.
- **Returning to v1.1.7:** this is not part of P-03. It needs CJ's fresh decision under the release rules (D68).
- **After a data restore:** Jarvis stays paused, and the moved-aside set stays in `C:\Jarvis\backups\rolled-back_v1.1.7_<time>`. Reversing it is not pre-approved.

## 12. Expiry and review

**Set by CJ, 2026-11-05 (exact wording):** P-03 expires at the earliest of: installation of any release subsequent to v1.1.7; after v1.1.7 is installed, v1.1.6 ceasing to be the retained previous release; any pinned file changing; or 2027-02-04.

**Next review date:** 2027-01-04. Set by CJ on 2026-11-05. This is a review field only: it does not change the expiry.

## 13. What v1.1.6 brings back

Rolling back restores these known issues. L1 is recorded as accepted by CJ for v1.1.7. The v1.1.7 fixes below were never separately accepted as v1.1.6 defects, so signing this playbook accepts running with them for a recovery period.

**Fixed in v1.1.7, returning on rollback:**

| Issue | Effect |
|---|---|
| Unbounded in-memory `recorded` list | Memory grows the longer the core runs. Restart clears it. Durable SQLite records are not affected. |
| Partial startup masks its error and leaves the DB open | A failed start can show the wrong error |
| Shutdown bookkeeping failure leaves the DB open | Released when the process ends |

**Present in both versions:**

| Item | Status |
|---|---|
| L1, remaining shutdown gaps | Accepted by CJ 2026-11-04 for v1.1.7 |
| K2 `list_md` and hard-linked files | Open, LOW hypothesis |
| K3 GUI README wording | Open, held |
| K5 disabled dispatch labels `done` from exit code | Open, disabled path |
| K10 real model, DPAPI, Google, voice, GPU and notifications | Unverified acceptance |
| K11 live restore and rollback drill | Unverified |
| K13 no OS-enforced execution sandbox | Gap |
| K16 no per-file path in read events | Confirmed gap |
| K17-A and K17-B cloud-lane exposure | Open in the code. At the 1-6 read, every cloud provider was disabled and every lane was in `local` mode, so `wrapper.py:193` skips them. Re-read if settings change. |
| Limits recorded in `60_AUDIT/AUDIT_20261102_remote_gui_installed.md` | Still apply |

L2 is specific to v1.1.7 and goes away on rollback.

## 14. Approval record

| Step | By | Date | Reference |
|---|---|---|---|
| 1-6 read complete and section 2 filled in | Claude Code (builder), authorized by CJ | 2026-11-04 | `50_HANDOFF/HANDOFF_20261104_installed_state_1-6.md` |
| Section 1 points 1, 2 and 4 decided, K9 noted | CJ | 2026-11-04 | Section 1 and section 12 |
| Section 1 point 3: disposable drill before signing | Claude Code (builder), authorized by CJ | 2026-11-04 | A to D passed: `50_HANDOFF/HANDOFF_20261104_p03_rollback_drill.md`. |
| Four drill changes applied (draft 3) | Claude Code (builder), told to by CJ | 2026-11-04 | Sections 6, 7, 7.1 to 7.5, 8, 9, 10 |
| Different-model review of draft 3 | Codex | 2026-11-04 | NEEDS CORRECTIONS: `60_AUDIT/AUDIT_20261104_p03_review.md` |
| Findings H1, H2, M1 to M6 and Q8, Q18, Q19 applied (draft 4) | Claude Code (builder), with CJ's decisions of 2026-11-05 | 2026-11-05 | `50_HANDOFF/HANDOFF_20261105_p03_p05_revision.md` |
| P-07 rename and uncovered-case rule applied (draft 5) | Claude Code (builder), told to by CJ | 2026-11-05 | `50_HANDOFF/HANDOFF_20261105_p07_rulings.md` |
| Different-model re-check of draft 5 | Codex | 2026-11-05 | NEEDS CORRECTIONS: `60_AUDIT/AUDIT_20261105_p03_p07_recheck.md` |
| Findings N1 to N8 applied and pin moved (draft 6) | Claude Code (builder), with CJ's decisions of 2026-11-05 | 2026-11-05 | `50_HANDOFF/HANDOFF_20261105_n1-n8_fixes.md` |
| Targeted confirm of draft 6 | Codex (GPT-6) | 2026-11-05 | READY WITH MINOR FIXES, nothing above LOW: `60_AUDIT/AUDIT_20261105_n1-n8_confirm.md`, commit `0274f7f`, audited HEAD `38f73df`. Live operation stays UNVERIFIED. |
| Expiry wording accepted (draft 7) and runbook finding C1 fixed | Claude Code (builder), with CJ's decisions of 2026-11-05 | 2026-11-05 | `50_HANDOFF/HANDOFF_20261105_signoff_prep.md`. Codex did not review draft 7: CJ's sign-off rule takes no further round for a verdict with nothing above LOW. |
| **CJ signature** | CJ (Christopher Dreher) | 2026-11-05 | Reviews: `60_AUDIT/AUDIT_20261104_p03_review.md` (draft 3), `60_AUDIT/AUDIT_20261105_p03_p07_recheck.md` (draft 5), `60_AUDIT/AUDIT_20261105_n1-n8_confirm.md` (draft 6). Drill: `50_HANDOFF/HANDOFF_20261104_p03_rollback_drill.md`. Text signed: blob `e92429b57770394832a44ce3c0ca332b4b332e11`, SHA-256 `217dd9471355608c89b316ca173b8c000f3dedf1794198a8e65ebe6e14d723d5`, as `50_HANDOFF/HANDOFF_20261105_signoff_prep.md` records. |

### 14.1 Drill evidence

Full record: `50_HANDOFF/HANDOFF_20261104_p03_rollback_drill.md`. The harness and logs are gitignored and stay on this PC in `70_LOGS`.

| Item | Value |
|---|---|
| Result | Scenarios A, B, C and D all PASS on the final run, **45 of 45 checks**, root `jx-p03-e01f15ff`. It took three runs: the first two stopped on faults in the harness, not in the rollback code. |
| `70_LOGS/p03_drill.ps1` SHA-256 | `f2089d5d2e1a3968eb2b41e7b015c811462b895d4e95377a60c1476a2e483f81` |
| `70_LOGS/p03_drill.py` SHA-256 | `ebddbb3db0c8a66ba8bb6f8b2e92dc796249453fc71a0024d7edc1699647cd53` |
| Production fingerprint | `d47a8d95d887229a971e72ab5d925d75215c4349445dd4a6f14056b145ddf64f`, identical before the drill, after it and after cleanup |

**Not proven by the drill:**

- `rollback-jarvis.ps1` itself, and real `Stop/Start-JarvisEngineTask`.
- Real file locks. Nothing held the DB during restore.
- Real services, ports or health. The core had an empty registry and only started and shut down; no tick ran.
- That the dashboard is refused while paused (section 7.2), and what a later resume would do (section 7.3). Both come from reading the code.
- That the core keeps ticking while paused (section 7.2 row 5). The drill ran no tick, so this comes from reading the code.
- Real data size and content, accounts, credentials, Serve or private access, and the real rows behind sections 7.3 and 7.4.
- A DB that was missing before rollback (section 7.1). The drill damaged an existing DB instead.
- Running the tools from a C: clone (section 2). The drill ran them from T:.
- A real v1.1.7 install. It was staged at `2b4f0a8` with injected facts. `qualify` and D4 were not replayed, and no tag exists.
- The migration trigger for a restore. Scenario D used a damaged DB, which fits v1.1.7 because both releases are schema 22.
- The encrypted-backup restore, which is future P-04.
