# v1.1.20 install runbook and approval request

**FILLED 2026-11-16 by the builder under D115.** Steps 1-8 ran; every value in the request at the end comes from the log named in its row. The text below is the plan as written.

DRAFT. Written 2026-11-15 by Claude Code (builder), docs-only, for CJ to read. Modeled on `RELEASE_v1119_INSTALL_RUNBOOK.md` (v1.1.19, signed and installed). Release class is **Full** (D92, `10_DOCS/EXPEDITED_LOCAL_RELEASE_POLICY.md`): the qualified-tag path. Do not pass `-ExpeditedLocalInstall`.

Labels: **CONFIRMED** (seen), **UNVERIFIED** (read in code or docs, not run), **HYPOTHESIS**. Every value written as `⟨FILL AT RELEASE⟩` is not known yet. It is filled from a real read at the step named next to it, never guessed.

## What is different from v1.1.19, in plain words

1. **The database changes four times, 42 to 46.** Rolling back after v1.1.20 has started means restoring the database from the backup. Anything Jarvis wrote after the install (tasks, send cards, memory) is lost on rollback. CJ must accept this before signing (see P-10).
2. **The pre-install database backup is mandatory.** It is taken before the install and it is test-restored, not just present (step 8c). If it cannot be made and checked, there is no install.
3. **One clean Full suite**, on a clean clone of the final source commit, at NORMAL priority (D92, D109), before install. v1.1.19 used BelowNormal. Not this time.
4. **The rollback target is read from the live machine at install time.** The expected answer today is v1.1.19, but this document does not decide it. The read does (step 8b).
5. **The install scripts changed after v1.1.19.** `30_SCRIPTS/install-jarvis.ps1` and `jarvis-install-lib.ps1` differ from the v1.1.19 tag commit (CONFIRMED by a read-only `git diff --name-only 1ada998 HEAD -- 30_SCRIPTS`, 2026-11-15). So the v1.1.19 recovery-tools preflight and step-10 script will refuse, and the line numbers quoted in the v1.1.19 runbook no longer apply.

## Facts and placeholders

| Item | Value | Label |
|---|---|---|
| Proposed version | `v1.1.20`. CJ to confirm. | UNVERIFIED |
| Last tag | `v1.1.19`, tag commit `1ada998f1b0db0b969c877681ff0d4b28a1d36ac`, tag object `4c95682cfd54d967db2e0d736bd73a77f784349d` (from the signed v1.1.19 request). Re-read with `git rev-parse` at step 4. | UNVERIFIED |
| `<SOURCE_SHA>` (final source) | The commit Codex audits READY, with no later change in `20_SRC`, `30_SCRIPTS` or `40_TESTS`. `65565516a91a12d55a15b5c21415af1cfc918da6` (audit names `4ff1391707041320622d41a541ee3669fd066dc7`, docs-only after the source) | CONFIRMED |
| `<AUDIT_FILE>` | `60_AUDIT/AUDIT_20261116_v1120_final_r7.md`. Verdict `READY` (parser read, 2026-11-16). | CONFIRMED |
| `<TESTS_N>`, `<FULL_RESULT>` | The one clean Full suite on `<SOURCE_SHA>` (step 1). `Ran 2210`, `OK (skipped=18)`, exit 0 on 6556551 (`70_LOGS/v1120_r7_full3.txt`). Before that, the last full run seen, `Ran 2086`, `OK (skipped=18)`, was on `697a000`, an earlier commit; it does not count for the final source. | placeholder |
| `<TAG_COMMIT>`, `<TAG_OBJECT>`, `<MANIFEST_SHA256>` | `103d5e8401ace4ec674ec1536e67b516162eda95`, `b860d2e8570462e6ba4080d8a26c79d2203c2848`, `D6B0100C10E7D840DA64923382FA4E996206E4F5A35BD22FD2FF88BA0CB605D9` | CONFIRMED |
| `<ROLLBACK_TARGET>` | Whatever `C:\Jarvis\current\RELEASE.json` says is installed **at install time**. Expected today: `v1.1.19` / `1ada998f1b0db0b969c877681ff0d4b28a1d36ac`. **Verified at step 8b; the live read wins over this table.** | UNVERIFIED |
| Schema | Installed is expected to be **42** (read at step 8b). The candidate is **46**: 43 task record, 44 send cards, 45 F2 skeleton, 46 memory proposal state renamed to `written` (`50_HANDOFF/HANDOFF_20261115_v1120_s3.md`; `20_SRC/jarvis_engine/db.py` `MIGRATIONS`). | UNVERIFIED until step 8b and step 11 |
| Gmail and Calendar mutation gates | OFF. Install must not change them. | Check at step 12 |
| Service pins | Read from the staged `registry.json` at step 6. `registry.json` was re-pinned several times during the v1.1.20 build; the v1.1.19 pins are void. | Step 6 |

## Pre-install check items (carry into step 8; do not explain away)

1. **Schema 42 to 46 means the data-restored rollback path.** Rollback to `<ROLLBACK_TARGET>` after v1.1.20 has started replaces the database with the pre-install backup, moves everything written since install aside, and Jarvis comes back **paused**. Rows in the task, send-card and memory tables written after install are lost from the live database. CJ must accept this before signing. This is WATCH LIST item 1 in RESUME.md.
2. **Which backup does a rollback use?** The matched `jarvis_<time>_pre-v1.1.20.db` that Apply makes at step D7 (it stops Jarvis first, so it is consistent). The encrypted `.jvbk` from step 8c is the independent second copy, proven restorable. Both are needed; neither replaces the other.
3. **Install scripts changed since v1.1.19** (see above). A new reviewed recovery-tools preflight and step-10 script for v1.1.20 are prerequisites (step 7). Until they exist and are audited, steps 7 to 10 cannot start. NOT FOUND at writing.
4. **Rollback tools unchanged.** `30_SCRIPTS/rollback-jarvis.ps1`, `jarvis-deploy-lib.ps1`, `jarvis_release.py` and `manager-recovery.py` are absent from the diff against `1ada998` (CONFIRMED, read-only `git diff --name-only`, 2026-11-15). Re-run it at the final source SHA.
5. **New outbound behavior and agent power in this release:** sub-agents, drafts, send proposals (CJ clicks to send; nothing sends by itself), Groq as the agents-lane model, and the Research Desk. Record the network policy and grants in the request. UNVERIFIED.
6. **WATCH LIST** items (RESUME.md) stay on watch after install. List the open ones in the request under accepted defects.
7. **Inconsistency to re-check:** in v1.1.19 the `RELEASE.json` `"current"` field recorded the rollback target at plan time (explained in the signed v1.1.19 request). At step 8b, read it again and confirm the same meaning before relying on it.

## Rules for every step

- In order. Any failed, missing or unverified gate blocks the release.
- Every commit after `<SOURCE_SHA>` stays inside `10_DOCS/`, `50_HANDOFF/`, `60_AUDIT/`, `70_LOGS/` or `RESUME.md`. Anything else voids the audit. After each commit: `git diff <SOURCE_SHA> HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` is empty.
- Suite runs alone (CJ standing rule), at NORMAL priority. A browser failure is not proof of load: check Developer Mode first, re-run the test alone 3 times, then one full run. The same test failing in two full runs is a finding.
- After any agent load test: check `healthz`, the dashboard and failed marks, and report them in the handoff.
- Agents never read credentials, never run Apply, never run `jarvis resume`. Reads of `C:\Jarvis` need CJ's authorization each time.
- Save every output to a new file in `70_LOGS` and record its SHA-256.
- Steps 8 to 12 are one exclusive maintenance window: no other release, restore, cleanup or agent session on `C:\Jarvis` or the T: repo.
- No `--force`. No moved tag.
- **No backup that has not been test-restored counts.** A file that exists is not a backup that works.

## Order

| Step | What | Who |
|---|---|---|
| 1 | Freeze the final source SHA; the one clean Full suite | Builder |
| 2 | Codex audit says exactly READY | Codex |
| 3 | Docs-only closing commit | Builder |
| 4 | Docs-only proof, then the annotated tag | CJ authorizes; builder runs |
| 5 | `qualify --remote-check` | Builder |
| 6 | Identity: stage to a disposable folder, manifest hash, pins | Builder |
| 7 | Tools clone with a v1.1.20 preflight | Builder |
| 8 | Dry run, target, rollback target, **mandatory backup and test restore**, recovery key | CJ authorizes; builder runs; CJ for key |
| 9 | Signed request, playbooks signed | CJ |
| 10 | Final check, then Apply | CJ |
| 11 | Post-release verification | CJ authorizes; builder runs |
| 12 | Handoff, RESUME, RELEASES | Builder |

## Step 1: freeze and the one Full suite

Release gate under D92: **one** clean Full suite, on a clean clone of `<SOURCE_SHA>`, at NORMAL priority, run alone, before install. Start it only after the audit READY names the same commit (step 2), or run it first and discard it if the audited commit moves.

```powershell
git rev-parse HEAD
git status --porcelain
powershell -NoProfile -ExecutionPolicy Bypass -File .\30_SCRIPTS\run-test-suite.ps1 -Log 70_LOGS\v1120_full_clean.txt -CopyName v1120-full
$LASTEXITCODE
```

(`run-test-suite.ps1` takes `-Log -Live -CopyName -Python`; it makes a disposable C: clone. No priority change is applied, so it runs at NORMAL. Builder shells lack the `ProgramFiles` variables; set them before a suite run or Edge tests error: see memory note "Suite env ProgramFiles". UNVERIFIED for this commit.)

- **Expected:** exit 0, 0 failed, 0 errors. Record `<FULL_RESULT>`, `<TESTS_N>` and the skip set.
- **Stop:** any failure. Do not edit tests to pass. A browser failure goes to the standing rule above.
- **Why only one run:** the closing commit is docs-only, so a second suite adds nothing; step 4 proves that with a diff. The installer's own D4 run during Apply is a separate gate and must print the same total as `<TESTS_N>` (where it is compared is UNVERIFIED; read `jarvis-install-lib.ps1` at step 8).
- **Send back:** the final summary line and the log's SHA-256.

## Step 2: audit

Codex reviews the range from the v1.1.19 source to `<SOURCE_SHA>` and the full-suite log, and writes `<AUDIT_FILE>`. The parser in `30_SCRIPTS/jarvis_release.py` needs:

- a heading `Verdict` (optionally numbered), then the first bold words under it equal to `READY`. `READY WITH MINOR FIXES` does not qualify;
- a line `Audited HEAD: <40-hex sha>` or `Range reviewed: <a>..<40-hex sha>`.

**Stop:** any other verdict. A code fix voids the candidate: the suite (step 1) and the audit are redone on the new SHA.

## Step 3: closing commit

Commit the audit file, handoff and RESUME. Docs paths only. `git diff <SOURCE_SHA> HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` empty. The result is `<TAG_COMMIT>`.

## Step 4: docs-only proof, then the tag

**4a. Proof.** No second suite (see step 1). Run:

```powershell
git diff --name-only <SOURCE_SHA> <TAG_COMMIT> -- 20_SRC 30_SCRIPTS 40_TESTS
```

**Expected:** prints nothing. **Stop:** any file listed; go back to step 1.

**4b. Tag.** The qualifier needs: tag looks like `v1.2.3`; annotated; message line `Audit: 60_AUDIT/<file>.md`; message line `Tests: <N>`; the audit file inside the tagged commit; verdict `READY`; audited SHA named and an ancestor of the tag commit; nothing outside doc paths changed since. (From `jarvis_release.py`; line numbers not repeated, re-read before use.)

```powershell
$c = '<TAG_COMMIT>'
git rev-parse --verify "$c^{commit}"
git merge-base --is-ancestor <SOURCE_SHA> $c; $LASTEXITCODE
git diff --name-only <SOURCE_SHA> $c -- 20_SRC 30_SCRIPTS 40_TESTS
git cat-file -e "${c}:<AUDIT_FILE>"; $LASTEXITCODE
git tag -a v1.1.20 $c `
  -m "JARVIS v1.1.20" `
  -m "<one-paragraph summary: planner and task record, sub-agents, drafts and send proposals, one permission layer, Groq agents lane. Known defects accepted by CJ: list them.>" `
  -m "Clean-copy regression: <TESTS_N> run, <skipped> skipped, no failures or errors." `
  -m "Audit: <AUDIT_FILE>" `
  -m "Tests: <TESTS_N>"
git cat-file -t v1.1.20
git cat-file -p v1.1.20
python -I -B $tool qualify --repo $repo --tag v1.1.20
git push origin refs/tags/v1.1.20
```

(`$tool` and `$repo` come from step 7. Run the tag block only after the step 7 tools clone exists, or use the T: copy of `jarvis_release.py` for `qualify` as v1.1.19 did; say which in the log.) **Expected:** rev-parse prints the SHA; merge-base exit 0; diff prints nothing; cat-file exit 0 and `tag`; `qualify` prints one JSON line; push reports `[new tag]`.

- **Who:** CJ authorizes; the release owner runs it.
- **Stop:** any other result. If `qualify` refuses, do not push. Never `--force`. A wrong unpushed tag goes to CJ.
- **Send back:** the console output and `git rev-parse v1.1.20` (`<TAG_OBJECT>`).

## Step 5: remote qualification

```powershell
python -I -B $tool qualify --repo $repo --tag v1.1.20 --remote-check
$LASTEXITCODE
```

**Expected:** exit 0 and one JSON line with the tag, `<TAG_COMMIT>`, `<SOURCE_SHA>`, `<AUDIT_FILE>` and `<TESTS_N>`. **Stop:** any `REFUSED:` line. Save as `70_LOGS/v1120_qualify_remote.txt`.

## Step 6: identity

```powershell
git rev-parse v1.1.20 "v1.1.20^{commit}" "v1.1.20^{tree}"
$r = Join-Path $env:TEMP ('jx-v1120-id-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
New-Item -ItemType Directory $r | Out-Null
python -I -B $tool stage --repo $repo --tag v1.1.20 --root $r
python -I -B $tool verify --dir "$r\releases\.staging-v1.1.20"
(Get-FileHash "$r\releases\.staging-v1.1.20\MANIFEST.json" -Algorithm SHA256).Hash
Get-ChildItem $r -Recurse -Force -Attributes ReparsePoint | Select-Object FullName
```

**Expected:** `STAGED`, `VERIFIED`, the hash (`<MANIFEST_SHA256>`), empty reparse list. Read the file count and the service pins from the staged `registry.json` and record them. **Do not delete the folder until the values are saved**; delete only if the reparse list is empty, otherwise report. Save as `70_LOGS/v1120_identity.txt`.

## Step 7: tools clone and preflight

**Prerequisite, NOT MET at writing:** a reviewed `10_DOCS/RECOVERY_TOOLS_PREFLIGHT_v1120.ps1` (and a step-10 script) for v1.1.20. The v1.1.19 preflight pins the `30_SCRIPTS` tree `5369025b60583f4568f61a0fea8e1915bd0ad9cf`; that tree is now `057b4835d91d959c63155755e422299509b621a3` at HEAD `00c24e3` (CONFIRMED by `git rev-parse HEAD:30_SCRIPTS`, 2026-11-15) and will differ again at the final SHA. Reusing the v1.1.19 file would stop. Its blob, once written and audited: `5a4a8ed1058357905907e004b5ec7c6516803dff` (r7 audit READY). Tools pin (the tag commit): `103d5e8401ace4ec674ec1536e67b516162eda95`. As in v1.1.19, the preflight is run from `$repo`, never from `$clone`, in every `-Mode Check`.

Run the launch check (P-08 step 0: a Windows PowerShell window with PowerShell 7 module paths first cannot find `Get-FileHash`), then:

```powershell
$repo = 'T:\010_AITOOLS\JARVIS-ENGINE'
$pin  = '103d5e8401ace4ec674ec1536e67b516162eda95'   # the tag commit, <TAG_COMMIT>
(Get-Volume -DriveLetter T).FileSystemLabel
git -C $repo hash-object 10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1120.ps1
$out = powershell -NoProfile -ExecutionPolicy Bypass -File "$repo\10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1120.ps1" -Mode Clone -Commit $pin
$out; $LASTEXITCODE
$base = @($out)[-1]; $clone = "$base\repo"; $tool = "$clone\30_SCRIPTS\jarvis_release.py"; $post = "$clone\10_DOCS\P03_POST_CHECKS.py"
```

**Expected:** the label `AITOOLS`, the pinned blob, the folder as the last line, exit 0. **Stop:** any `PREFLIGHT STOP:` or other exit. Before steps 8 and 10, clear and scan T: with `10_DOCS/RECOVERY_CLEAR_T_CACHES.ps1` then `-Mode ScanT`; re-read its pinned blob at the final source SHA (UNVERIFIED that it is unchanged).

`INSTALLED_STATE_CHECK_1-6.py` and `P03_POST_CHECKS.py` are unchanged since `1ada998` (CONFIRMED, read-only diff, 2026-11-15), but whether their row expectations fit schema 46 is UNVERIFIED. Read them at the tag commit before use.

## Step 8: dry run, target, rollback target, backup, key

**8a. Dry run.** Clear and scan first. Dry run is the default.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.1.20 *> T:\010_AITOOLS\JARVIS-ENGINE\70_LOGS\v1120_dry_run.txt
$LASTEXITCODE
```

**Never add `-Apply` here.** **Expected:** `[OK]` preflight lines, `v1.1.20 qualifies (Tests: <TESTS_N>; <AUDIT_FILE>)`, `Found: current release <ROLLBACK_TARGET>`, an upgrade plan, `DRY RUN: nothing was changed`. **Stop:** exit 1 or 2, any `[STOP]`, `STOPPED:` or `INSTALL REFUSED:`, or a current release that is not what step 8b records.

**8b. Target and rollback target (live read, decides the rollback target).** CJ authorizes the reads; the agent runs them read-only (they read `C:\Jarvis`).

```powershell
python -I -B $tool current --root C:\Jarvis
python -I -B $tool previous --root C:\Jarvis
python -I -B $tool verify --dir C:\Jarvis\current
Get-Content C:\Jarvis\current\RELEASE.json -Raw
(Get-FileHash C:\Jarvis\current\MANIFEST.json -Algorithm SHA256).Hash
Get-Content C:\Jarvis\releases\history.json -Raw
python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py" > 70_LOGS\v1120_preinstall_state.txt 2>&1
python -I -B $post >> 70_LOGS\v1120_preinstall_state.txt 2>&1
python -I -B $tool schema --file C:\Jarvis\home\data\jarvis.db
```

**Expected:** `current` prints the tag the dry run found. `<ROLLBACK_TARGET>` is **the tag and commit in `RELEASE.json` as read here**, and goes into the request from this read, not from this document. Today's expectation is `v1.1.19` / `1ada998f1b0db0b969c877681ff0d4b28a1d36ac`; if the read says anything else, **stop and tell CJ** before going on. `verify` prints `VERIFIED`; `schema` prints `ok <installed schema>` (expected `ok 42`). Record the target's manifest SHA-256. **Stop:** any mismatch between `current`, `RELEASE.json` and the dry run, or an unexplained `"current"` field (check item 7).

**8c. MANDATORY: take the backup, then prove it restores.** No install without both parts.

1. **Make a fresh encrypted backup now**, after the last change to live data you care about, with Jarvis running normally: CJ runs `C:\Jarvis\bin\jarvis.cmd backup-now` (`jarvis backup-now`, "one encrypted backup now (D30), exactly as the nightly job does"; invocation UNVERIFIED for this release). It writes `C:\JarvisBackup\jarvis-backup-<date>-<time>.jvbk`. Confirm the new file's name and time:

```powershell
Get-ChildItem C:\JarvisBackup -Filter 'jarvis-backup-*.jvbk' | Sort-Object Name | Select-Object -Last 3 Name, Length, LastWriteTime
```

2. **Test-restore that exact file into a scratch folder.** CJ runs the BACKUP_TESTRESTORE pattern (it needs the recovery key, so agents never run it):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\10_DOCS\BACKUP_TESTRESTORE_v1119.ps1 -File C:\JarvisBackup\<the file from part 1>
```

   It checks the backup's tag before writing anything, decrypts into a new scratch folder, checks every SHA-256 in the bundle, runs `schema` on the database copy, deletes the plain copy, and checks the `.jvbk` is unchanged. It never touches live data. It ends `RESTORE TEST PASSED` (exit 0) or `FAILED` / `REFUSED` (exit 1). **The v1.1.19 script is the pattern.** It pins `1ada998` and refuses if `backup_crypto.ps1` or `jarvis_release.py` differ from it; both are unchanged at HEAD (CONFIRMED, read-only diff), so it should run as is. If those files change before release, a reviewed `BACKUP_TESTRESTORE_v1120.ps1` is a prerequisite. UNVERIFIED for this release.

3. **Expected:** `RESTORE TEST PASSED`, the restored database `ok 42` (equal to step 8b's live read), and the same file name as in part 1. **Stop:** anything else. Do not install on an untested backup.

4. The matched `jarvis_<time>_pre-v1.1.20.db` that Apply makes at step D7 is the file the rollback restores. It cannot exist yet; step 11 checks it. Its schema must read `ok 42`.

**8d. Recovery key: CJ only.** Confirm the password-manager entry exists without revealing it. Run `C:\Jarvis\bin\jarvis.cmd doctor` and read `the backup key is stored` and `last good backup`. **Send back only:** entry present yes/no, key stored yes/no, last good backup date. **Stop:** either is no. (The restore test in 8c already proves the key opens the file; this checks the entry is where CJ expects.)

## Step 9: signed request and playbooks

CJ reads the completed request below and the two playbooks: `RECOVERY_PLAYBOOK_P10_ROLLBACK_v1120.md` and `RECOVERY_PLAYBOOK_P11_FAILED_APPLY_v1120.md`. CJ signs all three with `10_DOCS/SIGN_v1120.ps1`. Both playbooks stay DRAFT until CJ signs. Autonomous preparation is not approval. CJ should read P-10 section 1 in particular: it states plainly what a rollback loses.

## Step 10: final check, then Apply

Run from CJ's own non-elevated PowerShell on the local PC, in the step 7 window. Run clear and scan, `-Mode Check -Base $base -Commit $pin`, `qualify --remote-check`, `current` (must equal `<ROLLBACK_TARGET>`), `verify` on it, the 8c backup file still present and unchanged, and `Test-Path C:\Jarvis\releases\v1.1.20` (must be False). In v1.1.19 these were scripted in `10_DOCS/RELEASE_v1119_STEP10.ps1`; that script pins the v1.1.19 preflight and tag and will refuse. A reviewed `RELEASE_v1120_STEP10.ps1` is a prerequisite (NOT FOUND at writing). Apply is:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.1.20 -Apply
$LASTEXITCODE
```

Do not add `-ExpeditedLocalInstall`, `-ScopedFullDeferral` or `-FrozenCommit`. **Run it once. Do not run it a second time, whatever it prints.**

- **Read the lines, not the exit code.** Required: `DEPLOYED v1.1.20`, `INSTALLED: YES`, `STARTED: YES`, `HEALTHY: YES`. Exit codes (from v1.1.19, re-read in the changed `jarvis-install-lib.ps1`): 0 all good; 3 means `HEALTHY` was not YES; 4 means the workflow acceptance is pending or not recorded. Health waits up to 420 s.
- **Acceptance prompt:** the installer asks `enter ACCEPTED: <what you verified>`. CJ types it only after exercising the installed workflow. Blank is allowed and leaves the install healthy but incomplete (exit 4).
- **D4** runs the release's own suite; it must print the same total as `<TESTS_N>` and an `OK` line.
- **Stop:** `DEPLOY FAILED (...)`, `INSTALL REFUSED`, `recovery FAILED`, any line not YES. Keep the output, do not retry. A failed Apply uses up v1.1.20 (the release folder blocks a re-run, and tags never move).
- **Which playbook:** `DEPLOY FAILED` at D6, D7 or D8 -> P-11. Install finished but `HEALTHY: NO` or step 11 fails -> P-10. A D9 failure ran the installer's own automatic recovery; neither playbook applies; report. Anything else: stop, take no pre-approved action, report.
- **After the install, new data starts to pile up.** From the first start, every task, send card and memory row Jarvis writes exists only in the v1.1.20 database. The longer v1.1.20 runs, the more a rollback loses. If CJ is going to roll back, earlier is cheaper.

## Step 11: post-release verification

Read-only, tools clone. Save as `70_LOGS/v1120_postinstall_state.txt`.

```powershell
python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py" > 70_LOGS\v1120_postinstall_state.txt 2>&1
python -I -B $tool current --root C:\Jarvis
python -I -B $tool previous --root C:\Jarvis
python -I -B $tool verify --dir C:\Jarvis\current
python -I -B $tool verify --dir C:\Jarvis\releases\<ROLLBACK_TARGET>
$bk = @(Get-ChildItem C:\Jarvis\backups -Filter 'jarvis_*_pre-v1.1.20.db' | Where-Object { $_.Name -match '^jarvis_.+_pre-v1\.1\.20\.db$' })
$bk.Count
python -I -B $tool schema --file $bk[0].FullName
python -I -B $tool schema --file C:\Jarvis\home\data\jarvis.db
```

| Check | Required |
|---|---|
| `current` | `v1.1.20`; `RELEASE.json` tag, commit `<TAG_COMMIT>`, audited `<SOURCE_SHA>`, tests `<TESTS_N>` |
| Manifest | `VERIFIED`; hash equals `<MANIFEST_SHA256>`; service pins match step 6 |
| `previous` | `<ROLLBACK_TARGET>`; it verifies |
| Schema | live `ok 46`; matched backup `ok 42` (the installed schema read at step 8b). The expected strings are UNVERIFIED. |
| Matched backup | exactly one `.db`, its `.manager.zip` beside it |
| 8c backup | the `.jvbk` from step 8c is still present and its file size unchanged |
| Health | `core_start` shows `release=v1.1.20`, task running, `healthz` 200, no failed marks (CJ health-check-after-load rule) |
| Gates | Gmail and Calendar mutation gates still OFF (read from settings, not from this document) |
| `history.json` | exactly one new `switch` entry for `v1.1.20`, plus one `workflow_acceptance` entry when ACCEPTED was typed |
| Private access | enabled flag and port equal the request's recorded values |
| Sends | no email sent by the install or the first run; send cards, if any, are proposals waiting for CJ |

Any failure goes to P-10 only. No ad-hoc fix and no second install.

## Step 12: records

Write `50_HANDOFF/HANDOFF_<YYYYMMDD>_v1120_install.md` (changes, evidence, CONFIRMED vs UNVERIFIED, known issues). Update `RESUME.md`, `10_DOCS/RELEASES.md`, commit, push, confirm the push.

---

# CJ release approval request

**Filled 2026-11-16 from real reads.** CJ's signature and key confirmation are replaced by D115 (below); step 10 still re-checks fresh state. It approves one install of the exact release below, once.

| Field | Value |
|---|---|
| Release class | Full (D92), qualified-tag path |
| Audited commit (final source) | `65565516a91a12d55a15b5c21415af1cfc918da6` (audit HEAD `4ff1391707041320622d41a541ee3669fd066dc7`; code diff between them empty) |
| Tag, commit, object | `v1.1.20`, `103d5e8401ace4ec674ec1536e67b516162eda95`, `b860d2e8570462e6ba4080d8a26c79d2203c2848` (`70_LOGS/v1120_tag.txt`; qualify passed before push; `--remote-check` exit 0, `70_LOGS/v1120_qualify_remote.txt`) |
| Audit | `60_AUDIT/AUDIT_20261116_v1120_final_r7.md`, verdict READY |
| Suite | One clean Full on the final source at NORMAL priority: `Ran 2210 tests`, result `OK (skipped=18)`, exit 0, on 6556551; log `70_LOGS/v1120_r7_full3.txt`, SHA-256 `679972EB10253A0FBA459131FF4EE0715D944FD0790267B58A63AB1470B946F6` |
| Manifest SHA-256 / pins | `D6B0100C10E7D840DA64923382FA4E996206E4F5A35BD22FD2FF88BA0CB605D9`, file count `501` / `registry.json` SHA-256 `FC3913E8FEC9F92A6FBA220C56142027163599E689B4F629ACBB6F0DC9FD030A` (staged from the tag, `70_LOGS/v1120_identity.txt`) |
| Dry run (step 8a) | exit 0; `v1.1.20 qualifies (Tests: 2210; 60_AUDIT/AUDIT_20261116_v1120_final_r7.md)`; `Found: current release v1.1.19`; `DRY RUN: nothing was changed.`; `70_LOGS/v1120_dry_run.txt` (SHA-256 `CDDC37B97E12B8EDA6A78550FC7FB25CB3DAF0FB6206427ABC1CDBEFD100DDC9`) (exit code, qualifies line, found current release, DRY RUN line) |
| Target (fresh, step 8b) | `v1.1.19`, `1ada998f1b0db0b969c877681ff0d4b28a1d36ac`, schema `ok 42`, integrity ok, healthz 200, failed marks none, task Running; `70_LOGS/v1120_step8b_reads.txt` (SHA-256 `3CE0D06C02A8DA8AB704495146225F22AA045C079317A0317F1C4528C0E3C33C`), `70_LOGS/v1120_preinstall_state.txt` (SHA-256 `2BC73500AF47634F8D96EB0E68CC764BE45062E7EFF24AC7B79BFC55207746E5`) (tag, commit, schema, integrity, healthz, failed marks) |
| Rollback target (fresh, from `C:\Jarvis\current\RELEASE.json`, step 8b) | `v1.1.19` / `1ada998f1b0db0b969c877681ff0d4b28a1d36ac` (expected v1.1.19 / `1ada998f1b0db0b969c877681ff0d4b28a1d36ac`; the live read decides) with `VERIFIED` and manifest SHA-256 `C2682A3652AE6D7517E067C3313B1F023BAD72E7C5E1D49BCD49EF71B1A7B4D8` |
| Schema change | 42 -> 46. A rollback after v1.1.20 has started restores the pre-install database. **Everything written after install (tasks, send cards, memory) is lost from the live database on rollback**, kept only in the moved-aside folder. Jarvis ends paused. Accepted: `yes`, under D115 (CJ accepts that a rollback loses data written after install) |
| Mandatory backup (step 8c) | `.jvbk` file `C:\JarvisBackup\jarvis-backup-20261116-160708.jvbk` (1794808 bytes, sha256 `f45acf4c45b5f5d2fb8de022d71d1d8f4bd7539da8a862942f25cc6976309f40`), test restore `RESTORE TEST PASSED`: `yes` (`10_DOCS/BACKUP_TESTRESTORE_v1120_AUTO.ps1`, key from `keystore.BackupKey`, never shown; synthetic self-test 7 of 7), restored schema `ok 42` (`70_LOGS/v1120_backup_testrestore.txt` (SHA-256 `B5524BD6822BE758F821C57F025765F7A9012D68264ED36E89D12E7D878DAA46`); self-test `70_LOGS/v1120_testrestore_selftest.txt` (SHA-256 `F376F4C5D3C37A5587E971E139DBC269BD27DD4E2C3A0E2ADF80A8BC87F7D385`)) |
| Accepted defects and WATCH LIST | Open WATCH LIST items 1-5 (RESUME.md: schemas 43-46 and data-restore rollback; event-loop tasks as schedule tasks; child text as untrusted web text; excerpt sizes; the other builder defaults); builder-review NOTED #4-#6 (public-tag predicate latent, depth-2 child count, character-not-token bound); the r7 audit's stated limits (no live provider, Gmail, GUI, installer, backup restore or rollback run by the audit; the claims gate is a word-pattern gate not proven for every sentence); `test_private_access_browser` intermittent (UNRESOLVED since v1.1.19). Accepted under D115. |
| Gmail and Calendar mutation gates | OFF before install, 2026-11-16: they are not stored settings; `_gmail_mutations_enabled` and `_calendar_mutations_enabled` are read with a `False` default and never assigned anywhere in `20_SRC` at the tag commit (code read); must be OFF after |
| Private access (enabled, port) | `false`, `8766` (P03_POST_CHECKS at step 8b) |
| Recovery | P-10 blob `be1eb8f042fdeaf10126a2d86fe81a35bb1a16d1`, P-11 blob `d0bcf8640fbfdfa5aeebc00feb0c5515ac7f5a75`; tools preflight blob `5a4a8ed1058357905907e004b5ec7c6516803dff`; key present: the key is stored (`jarvis doctor`, step 8d, `70_LOGS/v1120_step8d_doctor.txt` (SHA-256 `D96FEB88F7BF9DAC35B0B164295BF3AA6D4B8873B663896C82FA90AA29D180DC`)) and opens the step 8c backup; CJ's password-manager check is replaced by D115 | 
| Expiry | Single use. Void on Apply start, end of the signing day, or any change to the tag, manifest, state above, backup, or either playbook. |

Approved under D115 (CJ standing approval, 2026-11-16 09:19 EST; no manual signature).   Date and time: 2026-11-16 (filled by the builder)   Text approved: request blob e0f3e13aa1136158ce2c23753639e8a5fd2883a8, SHA-256 3C7B28A4AF29E91CA4BC02F986A370819280350491075A2ADEA3C781927C96F7; P-10 blob be1eb8f042fdeaf10126a2d86fe81a35bb1a16d1, SHA-256 554F50D23F698FBC2A2EC221874F0EBD4B56443C6288FF57FB21B5D345D5581A; P-11 blob d0bcf8640fbfdfa5aeebc00feb0c5515ac7f5a75, SHA-256 0B30A69FE45F5FBCAEA2E53599C2A49097B74C94A9FB873F991F4DEBAEF8E132. `10_DOCS/SIGN_v1120.ps1` was not run.
