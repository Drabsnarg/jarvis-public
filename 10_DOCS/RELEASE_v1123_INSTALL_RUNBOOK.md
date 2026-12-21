# v1.1.23 install runbook and approval request

**PREPARED ONLY. Nothing here has been run, and nothing here authorizes a tag or an install.**

DRAFT. Written 2026-11-18 by Claude Code (builder), docs-only, for CJ to read. Modeled on `RELEASE_v1122_INSTALL_RUNBOOK.md` (v1.1.22, installed 2026-11-18 under D117/D119; workflow ACCEPTED). Standing approval: D121 (D117 terms and hard lines carried to v1.1.23). Release class is **Full** (D92, `10_DOCS/EXPEDITED_LOCAL_RELEASE_POLICY.md`): the qualified-tag path. Do not pass `-ExpeditedLocalInstall`.

Labels: **CONFIRMED** (seen), **UNVERIFIED** (read in code or docs, not run), **HYPOTHESIS**. Every value written as `⟨FILL AT RELEASE⟩` is not known yet. It is filled from a real read at the step named next to it, never guessed.

## What is different from v1.1.22, in plain words

1. **The database does not change: schema 46 to 46 (v1.1.23 adds no migration).** A rollback to v1.1.22 is expected to be code-only (`database: unchanged`, data kept; P-10 section 0, `jarvis-deploy-lib.ps1:325-351`, code read CONFIRMED, real install UNVERIFIED).
2. **The pre-install database backup is mandatory.** It is taken before the install and it is test-restored, not just present (step 8c). If it cannot be made and checked, there is no install.
3. **One clean Full suite**, on a clean clone of the final source commit, at NORMAL priority (D92, D109), before install (as for v1.1.22).
4. **The rollback target is read from the live machine at install time.** The expected answer today is v1.1.22, but this document does not decide it. The read does (step 8b).
5. **The install scripts did NOT change after v1.1.22.** `git diff --name-only e3ca75b 6dd3392 -- 30_SCRIPTS` lists only builder tools: `v1123_lane_smoke.py` (one real call per subscription lane), `v1123_search_probe.py` (the built-in SearXNG probe), `v1123_model_bench.py` and the model parameter added to `v1121_planner_capture.py` / `v1122_spam_precision.py` (item 3f); `install-jarvis.ps1`, `jarvis-install-lib.ps1`, `jarvis-deploy-lib.ps1`, `rollback-jarvis.ps1`, `jarvis_release.py` and `manager-recovery.py` are unchanged (CONFIRMED 2026-11-18). The 30_SCRIPTS tree still changed, so the v1.1.23 preflight pins the new tree.

## Facts and placeholders

| Item | Value | Label |
|---|---|---|
| Proposed version | `v1.1.23`. CJ to confirm. | UNVERIFIED |
| Last tag | `v1.1.22`, tag commit `e3ca75b72955b3b8d0250ce5500651b88b6f088d`, tag object `a1ecdd1f7568cfb2372481c5303e423b1105c4df` (`70_LOGS/v1122_tag.txt`). Re-read with `git rev-parse` at step 4. | UNVERIFIED |
| `<SOURCE_SHA>` (final source) | `1aac7f51722660e312a98134fde219fc364253dc` (audited READY by Codex under D121; code equals `6dd3392edfd61f77491f405c682bf46d4274521a`; `git diff 1aac7f5 HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` empty at the closing commit) | CONFIRMED 2026-11-20 |
| `<AUDIT_FILE>` | `60_AUDIT/AUDIT_20261118_v1123.md` (commit c084917). `jarvis_release.audit_facts()` = `('READY', '1aac7f51722660e312a98134fde219fc364253dc')`. One LOW non-blocking finding (digest snapshot interval). | CONFIRMED 2026-11-20 |
| `<TESTS_N>`, `<FULL_RESULT>` | `2375`, `OK (skipped=17)`, exit 0: clean clone of 6dd3392 at Normal priority (`70_LOGS/v1123_full_clean.txt`, SHA-256 `6C522EE58D329E3902BC6558E08B969D47ABB188BA999F9A3D43E478C672C117`, committed 1aac7f5). | CONFIRMED 2026-11-20 |
| `<TAG_COMMIT>`, `<TAG_OBJECT>`, `<MANIFEST_SHA256>` | `e893129179805f3535961f1383549fd8cf790388`, `e71c96e2d50b45b75e075ddd222fb867708015bb`, `5EE7042DB64B773C256FBCCF62339CA3A256C2AEC0BBAF79E850EFF4440840DF` (`70_LOGS/v1123_tag.txt`, `v1123_identity.txt`) | CONFIRMED 2026-11-20 |
| `<ROLLBACK_TARGET>` | Whatever `C:\Jarvis\current\RELEASE.json` says is installed **at install time**. Expected today: `v1.1.22` / `e3ca75b72955b3b8d0250ce5500651b88b6f088d`. **Verified at step 8b; the live read wins over this table.** | UNVERIFIED |
| Schema | Installed is expected to be **46** (read at step 8b). The candidate is also **46**: `git diff e3ca75b 6dd3392 -- 20_SRC/jarvis_engine/db.py` is empty (CONFIRMED 2026-11-18). | UNVERIFIED until step 8b and step 11 |
| Gmail and Calendar mutation gates | OFF. Install must not change them. | Check at step 12 |
| Service pins | Read from the staged `registry.json` at step 6. `registry.json` was re-pinned several times during the v1.1.23 build; the v1.1.22 pins are void. | Step 6 |

## Pre-install check items (carry into step 8; do not explain away)

1. **Schema 46 to 46 means a code-only rollback is expected.** Rollback to `<ROLLBACK_TARGET>` after v1.1.23 has started is expected to switch code only (`database: unchanged`): nothing written after install is lost and the pause state is unchanged (P-10 section 0). A `database: restored` result is unexpected: stop and report. Under D121, P-10 is pre-authorized only for an unhealthy install or a failed step 11.
2. **Which backup does a rollback use?** The matched `jarvis_<time>_pre-v1.1.23.db` that Apply makes at step D7 (it stops Jarvis first, so it is consistent). The encrypted `.jvbk` from step 8c is the independent second copy, proven restorable. Both are needed; neither replaces the other.
3. **The install scripts did not change since v1.1.22, but the 30_SCRIPTS tree did** (see above), so the v1.1.23 recovery-tools preflight pins the new tree. The preflight and the step-10 script were written 2026-11-18 (`RECOVERY_TOOLS_PREFLIGHT_v1123.ps1`, `RELEASE_v1123_STEP10.ps1`) and are audited with this release; steps 7 to 10 wait for that READY audit.
4. **Rollback tools unchanged.** `30_SCRIPTS/rollback-jarvis.ps1`, `jarvis-deploy-lib.ps1`, `jarvis_release.py` and `manager-recovery.py` have the same blobs at `6dd3392` as at `e3ca75b` (58920df7, 107ed35c, 35a5616f, 280d1bb9; CONFIRMED 2026-11-18). Re-check at the tag commit.
5. **New outbound behavior in this release (D121):** two subscription AI lanes, `claude -p` (CJ's Claude subscription) and `codex exec` (CJ's ChatGPT sign-in), started only by the wrapper through one job-object runner (`subscription_lanes.run_cli`), behind the central permission check (`model_lane`). Each serves nothing until CJ sets its runtime daily cap (default 0; `jarvis brain claude-cap N` / `codex-cap N`, or the dashboard's AI brain settings). Never for mail-tainted content (unknown counts as tainted), query privacy by origin (D100r1), every CLI tool off, empty temporary folder, the subscription sign-in checked before each call (an API key is refused), hard timeout and cancel end the whole process tree, and after a lane fails the chain never falls to an API-key provider. The built-in SearXNG is asked with `engines=` (bing left out). Jarvis's chat no longer sends a 30 min keep-alive (the host's OLLAMA_KEEP_ALIVE applies). **Local model manager (D122):** CJ alone adds a model by name (Ollama downloads it from its own registry through the loopback API), removes it (files deleted only on his explicit click), re-approves a changed digest and switches the model for chat and the agents' local lane; a missing or changed model falls back to qwen3:8b. Record the network policy, the two caps (expected 0) and the model list with digests in the request.
6. **WATCH LIST** items (RESUME.md) stay on watch after install. List the open ones in the request under accepted defects.
7. **Inconsistency to re-check:** in v1.1.22 the `RELEASE.json` `"current"` field recorded the rollback target at plan time (explained in the signed v1.1.22 request). At step 8b, read it again and confirm the same meaning before relying on it.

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
- **Every Python run against `C:\Jarvis` uses `-B`** (CJ, 2026-11-17, standing: a builder `python -I` import of the installed code wrote 20 `.pyc` files into `C:\Jarvis\current`; `-I` does not imply `-B`). Scripts that import installed code also set `sys.dont_write_bytecode`.

## Order

| Step | What | Who |
|---|---|---|
| 1 | Freeze the final source SHA; the one clean Full suite | Builder |
| 2 | Independent audit says exactly READY | Fresh Claude Code session |
| 3 | Docs-only closing commit | Builder |
| 4 | Docs-only proof, then the annotated tag | CJ authorizes; builder runs |
| 5 | `qualify --remote-check` | Builder |
| 6 | Identity: stage to a disposable folder, manifest hash, pins | Builder |
| 7 | Tools clone with a v1.1.23 preflight | Builder |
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
powershell -NoProfile -ExecutionPolicy Bypass -File .\30_SCRIPTS\run-test-suite.ps1 -Log 70_LOGS\v1123_r2_full_clean.txt -CopyName v1123r2-full
$LASTEXITCODE
```

(`run-test-suite.ps1` takes `-Log -Live -CopyName -Python`; it makes a disposable C: clone. No priority change is applied, so it runs at NORMAL. Builder shells lack the `ProgramFiles` variables; set them before a suite run or Edge tests error: see memory note "Suite env ProgramFiles". UNVERIFIED for this commit.)

- **Expected:** exit 0, 0 failed, 0 errors. Record `<FULL_RESULT>`, `<TESTS_N>` and the skip set.
- **Stop:** any failure. Do not edit tests to pass. A browser failure goes to the standing rule above.
- **Why only one run:** the closing commit is docs-only, so a second suite adds nothing; step 4 proves that with a diff. The installer's own D4 run during Apply is a separate gate and must print the same total as `<TESTS_N>` (where it is compared is UNVERIFIED; read `jarvis-install-lib.ps1` at step 8).
- **Send back:** the final summary line and the log's SHA-256.

## Step 2: audit

Codex audits the range from the v1.1.22 tag commit `e3ca75b` to `<SOURCE_SHA>` and the full-suite log (prompt: `C:\Users\cdreh\_investigations\V1120_S4\CODEX_AUDIT_PROMPT_v1123.md`), and writes `<AUDIT_FILE>`. The parser in `30_SCRIPTS/jarvis_release.py` needs:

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
git tag -a v1.1.23 $c `
  -m "JARVIS v1.1.23" `
  -m "<one-paragraph summary: subscription AI lanes (claude -p, codex exec; caps 0 until CJ sets them), keep_alive follows the host, older-draft refusal, spam skip-already-labelled, schedule-fits-cap, built-in search routing. Known defects accepted by CJ: list them.>" `
  -m "Clean-copy regression: <TESTS_N> run, <skipped> skipped, no failures or errors." `
  -m "Audit: <AUDIT_FILE>" `
  -m "Tests: <TESTS_N>"
git cat-file -t v1.1.23
git cat-file -p v1.1.23
python -I -B $tool qualify --repo $repo --tag v1.1.23
git push origin refs/tags/v1.1.23
```

(`$tool` and `$repo` come from step 7. Run the tag block only after the step 7 tools clone exists, or use the T: copy of `jarvis_release.py` for `qualify` as v1.1.22 did; say which in the log.) **Expected:** rev-parse prints the SHA; merge-base exit 0; diff prints nothing; cat-file exit 0 and `tag`; `qualify` prints one JSON line; push reports `[new tag]`.

- **Who:** CJ authorizes; the release owner runs it.
- **Stop:** any other result. If `qualify` refuses, do not push. Never `--force`. A wrong unpushed tag goes to CJ.
- **Send back:** the console output and `git rev-parse v1.1.23` (`<TAG_OBJECT>`).

## Step 5: remote qualification

```powershell
python -I -B $tool qualify --repo $repo --tag v1.1.23 --remote-check
$LASTEXITCODE
```

**Expected:** exit 0 and one JSON line with the tag, `<TAG_COMMIT>`, `<SOURCE_SHA>`, `<AUDIT_FILE>` and `<TESTS_N>`. **Stop:** any `REFUSED:` line. Save as `70_LOGS/v1123_qualify_remote.txt`.

## Step 6: identity

```powershell
git rev-parse v1.1.23 "v1.1.23^{commit}" "v1.1.23^{tree}"
$r = Join-Path $env:TEMP ('jx-v1123-id-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
New-Item -ItemType Directory $r | Out-Null
python -I -B $tool stage --repo $repo --tag v1.1.23 --root $r
python -I -B $tool verify --dir "$r\releases\.staging-v1.1.23"
(Get-FileHash "$r\releases\.staging-v1.1.23\MANIFEST.json" -Algorithm SHA256).Hash
Get-ChildItem $r -Recurse -Force -Attributes ReparsePoint | Select-Object FullName
```

**Expected:** `STAGED`, `VERIFIED`, the hash (`<MANIFEST_SHA256>`), empty reparse list. Read the file count and the service pins from the staged `registry.json` and record them. **Do not delete the folder until the values are saved**; delete only if the reparse list is empty, otherwise report. Save as `70_LOGS/v1123_identity.txt`.

## Step 7: tools clone and preflight

**Prerequisite:** `10_DOCS/RECOVERY_TOOLS_PREFLIGHT_v1123.ps1` and `10_DOCS/RELEASE_v1123_STEP10.ps1`, written 2026-11-18 from the v1.1.22 files with pins only: trees `30_SCRIPTS` = `92046d7cd3fa04bd289e03c5c01e210a4bc9f392`, `20_SRC` = `748fb14bf89f18bbd03c74dab1f2c58864e3d4bf` at `6dd3392edfd61f77491f405c682bf46d4274521a` (CONFIRMED by `git rev-parse`). Preflight blob: the value of `$preBlob` in the STEP10 script. Tools pin (the tag commit): `e893129179805f3535961f1383549fd8cf790388` (docs-only re-pin after READY, da6bb49). As in v1.1.22, the preflight is run from `$repo`, never from `$clone`, in every `-Mode Check`.

Run the launch check (P-08 step 0: a Windows PowerShell window with PowerShell 7 module paths first cannot find `Get-FileHash`), then:

```powershell
$repo = 'T:\010_AITOOLS\JARVIS-ENGINE'
$pin  = 'e893129179805f3535961f1383549fd8cf790388'   # the tag commit, <TAG_COMMIT>
(Get-Volume -DriveLetter T).FileSystemLabel
git -C $repo hash-object 10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1123.ps1
$out = powershell -NoProfile -ExecutionPolicy Bypass -File "$repo\10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1123.ps1" -Mode Clone -Commit $pin
$out; $LASTEXITCODE
$base = @($out)[-1]; $clone = "$base\repo"; $tool = "$clone\30_SCRIPTS\jarvis_release.py"; $post = "$clone\10_DOCS\P03_POST_CHECKS.py"
```

**Expected:** the label `AITOOLS`, the pinned blob, the folder as the last line, exit 0. **Stop:** any `PREFLIGHT STOP:` or other exit. Before steps 8 and 10, clear and scan T: with `10_DOCS/RECOVERY_CLEAR_T_CACHES.ps1` then `-Mode ScanT`; re-read its pinned blob at the final source SHA (UNVERIFIED that it is unchanged).

`INSTALLED_STATE_CHECK_1-6.py` and `P03_POST_CHECKS.py` are unchanged since `e3ca75b` (CONFIRMED, `git diff --name-only e3ca75b 6dd3392`, 2026-11-18); they ran at v1.1.22's step 11 on schema 46. Read them at the tag commit before use.

## Step 8: dry run, target, rollback target, backup, key

**8a. Dry run.** Clear and scan first. Dry run is the default.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.1.23 *> T:\010_AITOOLS\JARVIS-ENGINE\70_LOGS\v1123_dry_run.txt
$LASTEXITCODE
```

**Never add `-Apply` here.** **Expected:** `[OK]` preflight lines, `v1.1.23 qualifies (Tests: <TESTS_N>; <AUDIT_FILE>)`, `Found: current release <ROLLBACK_TARGET>`, an upgrade plan, `DRY RUN: nothing was changed`. **Stop:** exit 1 or 2, any `[STOP]`, `STOPPED:` or `INSTALL REFUSED:`, or a current release that is not what step 8b records.

**8b. Target and rollback target (live read, decides the rollback target).** CJ authorizes the reads; the agent runs them read-only (they read `C:\Jarvis`). **v1.1.23 (D121-A1): the install happens after CJ's graphics card swap (RTX 3060 12 GB -> Quadro RTX 5000 16 GB).** Record `nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv` and `ollama ps` / `ollama list` (names and digests) in `70_LOGS/v1123_step8b_gpu.txt`. The model bench in `70_LOGS/model_bench_20261118/RESULTS.md` was measured on the 3060; its context and fit numbers are void on the new card until step 11b row 8 re-measures them.

```powershell
python -I -B $tool current --root C:\Jarvis
python -I -B $tool previous --root C:\Jarvis
python -I -B $tool verify --dir C:\Jarvis\current
Get-Content C:\Jarvis\current\RELEASE.json -Raw
(Get-FileHash C:\Jarvis\current\MANIFEST.json -Algorithm SHA256).Hash
Get-Content C:\Jarvis\releases\history.json -Raw
python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py" > 70_LOGS\v1123_preinstall_state.txt 2>&1
python -I -B $post >> 70_LOGS\v1123_preinstall_state.txt 2>&1
python -I -B $tool schema --file C:\Jarvis\home\data\jarvis.db
```

**Expected:** `current` prints the tag the dry run found. `<ROLLBACK_TARGET>` is **the tag and commit in `RELEASE.json` as read here**, and goes into the request from this read, not from this document. Today's expectation is `v1.1.22` / `e3ca75b72955b3b8d0250ce5500651b88b6f088d`; if the read says anything else, **stop and tell CJ** before going on. `verify` prints `VERIFIED`; `schema` prints `ok <installed schema>` (expected `ok 46`). Record the target's manifest SHA-256. **Stop:** any mismatch between `current`, `RELEASE.json` and the dry run, or an unexplained `"current"` field (check item 7).

**8c. MANDATORY: take the backup, then prove it restores.** No install without both parts.

1. **Make a fresh encrypted backup now**, after the last change to live data you care about, with Jarvis running normally: CJ runs `C:\Jarvis\bin\jarvis.cmd backup-now` (`jarvis backup-now`, "one encrypted backup now (D30), exactly as the nightly job does"; invocation UNVERIFIED for this release). It writes `C:\JarvisBackup\jarvis-backup-<date>-<time>.jvbk`. Confirm the new file's name and time:

```powershell
Get-ChildItem C:\JarvisBackup -Filter 'jarvis-backup-*.jvbk' | Sort-Object Name | Select-Object -Last 3 Name, Length, LastWriteTime
```

2. **Test-restore that exact file into a scratch folder.** CJ runs the BACKUP_TESTRESTORE pattern (it needs the recovery key, so agents never run it):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\10_DOCS\BACKUP_TESTRESTORE_v1123_AUTO.ps1 -File C:\JarvisBackup\<the file from part 1>
```

   It checks the backup's tag before writing anything, decrypts into a new scratch folder, checks every SHA-256 in the bundle, runs `schema` on the database copy, deletes the plain copy, and checks the `.jvbk` is unchanged. It never touches live data. It ends `RESTORE TEST PASSED` (exit 0) or `FAILED` / `REFUSED` (exit 1). Under D121 the builder runs `BACKUP_TESTRESTORE_v1123_AUTO.ps1` (the v1.1.22 AUTO script, audited READY with v1.1.22, with tag, pin and names changed only; audited again with this release). Its self-test `BACKUP_TESTRESTORE_v1123_AUTO_SELFTEST.ps1` runs on synthetic backups first.

3. **Expected:** `RESTORE TEST PASSED`, the restored database `ok 46` (equal to step 8b's live read), and the same file name as in part 1. **Stop:** anything else. Do not install on an untested backup.

4. The matched `jarvis_<time>_pre-v1.1.23.db` that Apply makes at step D7 is the file the rollback restores. It cannot exist yet; step 11 checks it. Its schema must read `ok 46`.

**8d. Recovery key: CJ only.** Confirm the password-manager entry exists without revealing it. Run `C:\Jarvis\bin\jarvis.cmd doctor` and read `the backup key is stored` and `last good backup`. **Send back only:** entry present yes/no, key stored yes/no, last good backup date. **Stop:** either is no. (The restore test in 8c already proves the key opens the file; this checks the entry is where CJ expects.)

## Step 9: signed request and playbooks

Under D121 there is no manual signature: the request below and the two playbooks (`RECOVERY_PLAYBOOK_P10_ROLLBACK_v1123.md`, `RECOVERY_PLAYBOOK_P11_FAILED_APPLY_v1123.md`) are filled from real reads and their signature lines read "Approved under D123 (CJ standing approval via chat 2026-11-20 07:55 EST: D121/D117 terms carried to the v1.1.23 install; no manual signature)". `SIGN_v1123.ps1` does not exist and is not needed. P-10 section 0 states what a rollback does for this release (code-only expected).

## Step 10: final check, then Apply

Run from CJ's own non-elevated PowerShell on the local PC, in the step 7 window. Run clear and scan, `-Mode Check -Base $base -Commit $pin`, `qualify --remote-check`, `current` (must equal `<ROLLBACK_TARGET>`), `verify` on it, the 8c backup file still present and unchanged, and `Test-Path C:\Jarvis\releases\v1.1.23` (must be False). In v1.1.22 these were scripted in `10_DOCS/RELEASE_v1122_STEP10.ps1`; that script pins the v1.1.22 preflight and tag and will refuse. `10_DOCS/RELEASE_v1123_STEP10.ps1` (written 2026-11-18, audited with this release) scripts them. Apply is:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.1.23 -Apply
$LASTEXITCODE
```

Do not add `-ExpeditedLocalInstall`, `-ScopedFullDeferral` or `-FrozenCommit`. **Run it once. Do not run it a second time, whatever it prints.**

- **Read the lines, not the exit code.** Required: `DEPLOYED v1.1.23`, `INSTALLED: YES`, `STARTED: YES`, `HEALTHY: YES`. Exit codes (from v1.1.22, re-read in the changed `jarvis-install-lib.ps1`): 0 all good; 3 means `HEALTHY` was not YES; 4 means the workflow acceptance is pending or not recorded. Health waits up to 420 s.
- **Acceptance prompt:** the installer asks `enter ACCEPTED: <what you verified>`. CJ types it only after exercising the installed workflow. Blank is allowed and leaves the install healthy but incomplete (exit 4).
- **D4** runs the release's own suite; it must print the same total as `<TESTS_N>` and an `OK` line.
- **Stop:** `DEPLOY FAILED (...)`, `INSTALL REFUSED`, `recovery FAILED`, any line not YES. Keep the output, do not retry. A failed Apply uses up v1.1.23 (the release folder blocks a re-run, and tags never move).
- **Which playbook:** `DEPLOY FAILED` at D6, D7 or D8 -> P-11. Install finished but `HEALTHY: NO` or step 11 fails -> P-10. A D9 failure ran the installer's own automatic recovery; neither playbook applies; report. Anything else: stop, take no pre-approved action, report.
- **After the install, new data starts to pile up.** From the first start, every task, send card and memory row Jarvis writes exists only in the v1.1.23 database. The longer v1.1.23 runs, the more a rollback loses. If CJ is going to roll back, earlier is cheaper.

## Step 11: post-release verification

Read-only, tools clone. Save as `70_LOGS/v1123_postinstall_state.txt`.

```powershell
python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py" > 70_LOGS\v1123_postinstall_state.txt 2>&1
python -I -B $tool current --root C:\Jarvis
python -I -B $tool previous --root C:\Jarvis
python -I -B $tool verify --dir C:\Jarvis\current
python -I -B $tool verify --dir C:\Jarvis\releases\<ROLLBACK_TARGET>
$bk = @(Get-ChildItem C:\Jarvis\backups -Filter 'jarvis_*_pre-v1.1.23.db' | Where-Object { $_.Name -match '^jarvis_.+_pre-v1\.1\.23\.db$' })
$bk.Count
python -I -B $tool schema --file $bk[0].FullName
python -I -B $tool schema --file C:\Jarvis\home\data\jarvis.db
```

| Check | Required |
|---|---|
| `current` | `v1.1.23`; `RELEASE.json` tag, commit `<TAG_COMMIT>`, audited `<SOURCE_SHA>`, tests `<TESTS_N>` |
| Manifest | `VERIFIED`; hash equals `<MANIFEST_SHA256>`; service pins match step 6 |
| `previous` | `<ROLLBACK_TARGET>`; it verifies |
| Schema | live `ok 46`; matched backup `ok 46` (the installed schema read at step 8b). |
| Matched backup | exactly one `.db`, its `.manager.zip` beside it |
| 8c backup | the `.jvbk` from step 8c is still present and its file size unchanged |
| Health | `core_start` shows `release=v1.1.23`, task running, `healthz` 200, no failed marks (CJ health-check-after-load rule) |
| Gates | Gmail and Calendar mutation gates still OFF (read from settings, not from this document) |
| `history.json` | exactly one new `switch` entry for `v1.1.23`, plus one `workflow_acceptance` entry when ACCEPTED was typed |
| Private access | enabled flag and port equal the request's recorded values |
| Sends | no email sent by the install or the first run; send cards, if any, are proposals waiting for CJ |
| Spam-filter answer (CJ rule 2026-11-17) | after the spam-filter's first live run, its answer text passes the claims gate: no `Not done:` note on any claim (every labelled/archived/proposed claim backed by the task record) |
| Tree re-verify AFTER the live checks (CJ rule 2026-11-17) | `python -I -B 30_SCRIPTS\jarvis_release.py verify --dir C:\Jarvis\current` prints `VERIFIED`, and a file-level diff of `C:\Jarvis\current\20_SRC` against `MANIFEST.json` shows no extra, missing or changed file (no `.pyc`) |

Under D121, P-10 is pre-authorized only for an unhealthy install or a failed step 11 row; an agent or plan failure in the live checks is not a rollback trigger (acceptance stays pending, a fix plan is written). No ad-hoc fix and no second install.

## Step 11b: v1.1.23 live checks (D121)

Run after step 11 passes, one at a time; check `healthz`, the dashboard and failed marks after each, and save each output
to `70_LOGS/v1123_live_<n>.txt`.

| # | Check | Pass |
|---|---|---|
| 1 | Subscription lanes, one real call each from the tag-commit tools clone (its `20_SRC` equals the installed, VERIFIED code): `python -B $clone\30_SCRIPTS\v1123_lane_smoke.py <full path to claude.exe> <full path to the native codex.exe>` | both `result: ok`; the CLI's own status shows `authMethod claude.ai` (with `subscriptionType`) and `Logged in using ChatGPT`; no API-key variable present; `marker file created: False`; the answers say no command ran and no file was read |
| 2 | The lanes stay off as shipped: `jarvis brain show` | Claude's and Codex's daily limits both 0 (CJ sets them; the builder never does) |
| 3 | keep_alive: one chat question, then Ollama `/api/ps` | the model's expiry follows the host setting (about 24 h ahead), not 30 min |
| 4 | Search: `python -B $clone\30_SCRIPTS\v1123_search_probe.py default` against the live built-in SearXNG, then one research-helper task on a technical question | the routed request is used (`engines=` in the research log); research-helper fetches an on-topic page and cites it |
| 5 | Spam-filter: the next hourly report | no message already labelled `JARVIS/Spam` is judged again; breaker not tripped |
| 6 | inbox-watcher: its tasks over the day | no `cap` refusal from its hourly schedule |
| 7 | Health after the checks | `healthz` 200, no failed marks, tree re-verify `VERIFIED` (no `.pyc`) |
| 8 | Local models on the NEW card (D122): `jarvis brain models`, then `jarvis brain model-fit <name>` and `jarvis brain model-test <name>` for each listed model (or the dashboard's "Re-check fit" and "Test"; CJ's actions, actor cj_cli/cj_gui), and `nvidia-smi` again | every seed model listed with state `ok` (digest equal to step 8b's `ollama list`); each has a measured context; the selected model answers and writes a valid PLAN line; record fit (100% GPU or the overflow %) per model. The switch itself stays CJ's choice |

All pass: ACCEPTED for v1.1.23 (D121 terms). A fail: no rollback unless unhealthy; a fix plan is written.

## Step 12: records

Write `50_HANDOFF/HANDOFF_<YYYYMMDD>_v1123_install.md` (changes, evidence, CONFIRMED vs UNVERIFIED, known issues). Update `RESUME.md`, `10_DOCS/RELEASES.md`, commit, push, confirm the push.

---

# CJ release approval request

**Filled 2026-11-20 by the builder from real reads (D123).** Still invalid until CJ confirms the key (step 8d), signs, and step 10 re-checks fresh state. It approves one install of the exact release below, once.

| Field | Value |
|---|---|
| Release class | Full (D92), qualified-tag path |
| Audited commit (final source) | `1aac7f51722660e312a98134fde219fc364253dc` (code equals `6dd3392edfd61f77491f405c682bf46d4274521a`) |
| Tag, commit, object | `v1.1.23`, `e893129179805f3535961f1383549fd8cf790388`, `e71c96e2d50b45b75e075ddd222fb867708015bb` (`70_LOGS/v1123_tag.txt`; local qualify and `--remote-check` exit 0, `v1123_qualify_remote.txt`) |
| Audit | `60_AUDIT/AUDIT_20261118_v1123.md`, verdict READY (Audited HEAD `1aac7f51722660e312a98134fde219fc364253dc`) |
| Suite | One clean Full on the final source at NORMAL priority: `Ran 2375 tests`, result `OK (skipped=17)`, exit 0; log `70_LOGS/v1123_full_clean.txt`, SHA-256 `6C522EE58D329E3902BC6558E08B969D47ABB188BA999F9A3D43E478C672C117` |
| Manifest SHA-256 / pins | `5EE7042DB64B773C256FBCCF62339CA3A256C2AEC0BBAF79E850EFF4440840DF`, file count `518` / `registry.json` SHA-256 `777F8B2A4D9C7E739810028270DEF0E33E31ECF6F77695F0FE1C2428D85B7655` (`70_LOGS/v1123_identity.txt`) |
| Dry run (step 8a) | exit 0; `v1.1.23 qualifies (Tests: 2375; 60_AUDIT/AUDIT_20261118_v1123.md)`; `Found: current release v1.1.22`; `DRY RUN: nothing was changed` (`70_LOGS/v1123_dry_run.txt`) |
| Target (fresh, step 8b) | `v1.1.22`, `e3ca75b72955b3b8d0250ce5500651b88b6f088d`, schema ok 46, integrity ok, healthz 200, failed marks none (`70_LOGS/v1123_step8b_reads.txt`, `v1123_preinstall_state.txt`); GPU Quadro RTX 5000 15360 MiB, driver 621.24 (`v1123_step8b_gpu.txt`) |
| Rollback target (fresh, from `C:\Jarvis\current\RELEASE.json`, step 8b) | `v1.1.22` / `e3ca75b72955b3b8d0250ce5500651b88b6f088d` (live read) with `VERIFIED` and manifest SHA-256 `5B8C637E35C1C9A5E4C0B5B6D0B563B2A75F58E995FD853BD7065C2EFE8C4E2D` |
| Schema change | none (46 -> 46). A rollback is expected to be code-only: `database: unchanged`, nothing written after install is lost, pause state unchanged. Accepted: Approved under D123 (CJ standing approval via chat 2026-11-20 07:55 EST: D121/D117 terms carried to the v1.1.23 install; no manual signature) |
| Mandatory backup (step 8c) | `.jvbk` file `C:\JarvisBackup\jarvis-backup-20261120-080806.jvbk` (2169304 bytes, SHA-256 `E56624AEB033B23F6DC8C2286441D6E62E7FFE1FA9992378ABD5E9772E6795FD`), test restore `RESTORE TEST PASSED`: yes (AUTO, self-test 7/7; 50 file hashes match), restored schema `ok 46` (`70_LOGS/v1123_backup_testrestore.txt`, `v1123_backup_testrestore_selftest.txt`, `v1123_backup_now.txt`) |
| Accepted defects and WATCH LIST | Audit LOW 1 (`AUDIT_20261118_v1123.md`: a changed local model digest can be used until the next `models_job` snapshot) -> v1.1.24. gpt-oss:20b fails the PLAN check (native tool call) -> v1.1.24. 2f cpython-310 cache writer unknown. Open WATCH LIST items (RESUME) stay on watch, including item 8 (dashboard hang under test load). |
| Gmail and Calendar mutation gates | OFF before install, 2026-11-20: not stored settings; `_gmail_mutations_enabled` and `_calendar_mutations_enabled` are only read with a False default and never assigned in `20_SRC` at `e893129` (`git grep`); must be OFF after |
| Private access (enabled, port) | off, 8766 (`70_LOGS/v1123_preinstall_state.txt`) |
| Recovery | P-10 blob `8ad18ce7e73a2ff4abcf0b9ea86c4d9965a7161f` (SHA-256 `B5A3A2C9E209225D6BB6D1FB4452E84D1A24168888BCD64148024B7DD8BA0987`), P-11 blob `dce4035c314b73c8935e4a2301ae21c2b926203c` (SHA-256 `41A36AC823693F3F674AAF55560FC0564B7B5AA70F316784A9744677F53CD2D6`); tools preflight blob `59bf8b19d65e9119a1e0ead438977884734195f2`; key present: `jarvis doctor` says the backup key is stored and the 8c AUTO test-restore opened the backup with it (`70_LOGS/v1123_step8d_doctor.txt`); password-manager entry: CJ only, not checked | 
| Expiry | Single use. Void on Apply start, end of the signing day, or any change to the tag, manifest, state above, backup, or either playbook. |

Approved under D123 (CJ standing approval via chat 2026-11-20 07:55 EST: D121/D117 terms carried to the v1.1.23 install; no manual signature).   Date and time: 2026-11-20 (filled by the builder)   Text approved: request blob bcfa35988d644c25d541078f563dc6e584773f5f, SHA-256 8C721EE0FF4F26D43ADFAC1EE78318C56F327BDD136145387917B42B3FA22D75; P-10 blob 8ad18ce7e73a2ff4abcf0b9ea86c4d9965a7161f, SHA-256 B5A3A2C9E209225D6BB6D1FB4452E84D1A24168888BCD64148024B7DD8BA0987; P-11 blob dce4035c314b73c8935e4a2301ae21c2b926203c, SHA-256 41A36AC823693F3F674AAF55560FC0564B7B5AA70F316784A9744677F53CD2D6.
