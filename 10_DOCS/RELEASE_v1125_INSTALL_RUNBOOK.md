# v1.1.25 install runbook and approval request

**PREPARED ONLY. Nothing here has been run, and nothing here authorizes a tag or an install.**

DRAFT. Written 2026-11-21 by Claude Code (builder), docs-only, from the v1.1.24 draft of this file (2c2b4e0), for CJ to read. v1.1.24 is live and ACCEPTED (D125, 2026-11-21). v1.1.25 = v1.1.24 + the three D126 items: (1) the Gmail authorization failure alert, (2) the gpt-oss planner adapter, (3) the model-manager Test load following the host keep-alive. Standing approval: **D127** (CJ via chat 2026-11-21 13:11 EST: D117/D123/D125 terms and hard lines carried to the v1.1.25 install; the audit LOW is deferred to the next build; the default model stays qwen3:14b). Release class is **Full** (D92, `10_DOCS/EXPEDITED_LOCAL_RELEASE_POLICY.md`): the qualified-tag path. Do not pass `-ExpeditedLocalInstall`.

Labels: **CONFIRMED** (seen), **UNVERIFIED** (read in code or docs, not run), **HYPOTHESIS**. Every value written as `⟨FILL AT RELEASE⟩` is not known yet. It is filled from a real read at the step named next to it, never guessed.

## What is different from v1.1.24 (the live release), in plain words

1. **The database does not change: schema 46 to 46 (v1.1.25 adds no migration).** `git diff 2c2b4e0 6fb4226 -- 20_SRC/jarvis_engine/db.py` is empty (CONFIRMED 2026-11-21). A rollback to v1.1.24 is expected to be code-only (`database: unchanged`, data kept; P-10 section 0, `jarvis-deploy-lib.ps1:325-351`, code read CONFIRMED, real install UNVERIFIED).
2. **Product code (12 files in `20_SRC`, `git diff --name-only 2c2b4e0 6fb4226 -- 20_SRC`):** `cli.py`, `gmail_auth.py`, `gmail_oauth.py`, `gmail_workflows.py`, `local_models.py`, `ollama.py`, `openai_compat.py`, `planner.py`, `registry.json` (service pins re-hashed, `6fb4226`), `task_record.py`, `wrapper.py`, `jarvis_gui/runtime.py`. Item 1: a Gmail call that fails authorization (`OAuthAuthFailed`: token 400/401/error body, no token, API 401) gives one dashboard notice + one tray toast per failure streak naming "Reconnect Gmail in Settings", a "Gmail works again" notice on the next success, a refused refresh token is never re-sent, and doctor + `/api/gmail` show the auth status. Item 2: `native_plan=True` on the planner's planning call only converts gpt-oss native tool calls into the PLAN line; `parse_plan` is unchanged (source hash pinned by a test). Item 3: model-manager Test/switch loads use the brain keep-alive choice (`host` sends no override, so the host's 24 h applies).
3. **Tests:** `40_TESTS/test_v1125.py` (33 tests) and its captured-reply fixture `v1125_gptoss_replies.json`; no test removed or loosened (audit). `30_SCRIPTS` adds only the builder tool `v1125_planner_bench.py`. D4 runs **2435** tests.
4. **The pre-install database backup is mandatory.** It is taken before the install and it is test-restored, not just present (step 8c). If it cannot be made and checked, there is no install.
5. **Full suite.** One clean Full suite ran on a fresh clone of the audited commit `6fb4226` itself, Normal priority, recorder on: `Ran 2435`, `OK (skipped=17)`, exit 0 (`70_LOGS/v1125_full_clean.txt`, SHA-256 `7CECFD0C3D3406E409FCEB70E1A581AF69A843AC9D7A5E677BC64749B1AF4DA8`; recorder 0/120 healthz missed, heartbeat max 15.8 s, peak CPU 48.6 %). The install's D4 runs the same suite again at the tag.
6. **The rollback target is read from the live machine at install time.** The expected answer is v1.1.24, but this document does not decide it. The read does (step 8b).
7. **The install scripts did NOT change after v1.1.24.** `git diff --name-only 2c2b4e0 6fb4226 -- 30_SCRIPTS` lists only `v1125_planner_bench.py`; `install-jarvis.ps1`, `jarvis-install-lib.ps1`, `jarvis-deploy-lib.ps1`, `rollback-jarvis.ps1`, `jarvis_release.py` and `manager-recovery.py` have the same blobs (CONFIRMED 2026-11-21). The `20_SRC` and `30_SCRIPTS` trees did change, so the v1.1.25 preflight is the v1124 preflight with its two tree pins changed (`30_SCRIPTS` `bfc1df48b639a3750cbbe00d90ceafc65ab91256`, `20_SRC` `a9131079251241009953e2b7973bf8f961a43811`); the four recovery-tool blob pins and the allowed psutil binary are unchanged.
8. **Beside the Apply (D127):** `40_TESTS/suite_cpu_recorder.py record` runs as a separate process writing `70_LOGS/v1125_d4_cpu.csv`, and `healthz` is polled every 30 s during D4. Neither touches the installer.
9. **Accepted, deferred (D127):** the audit LOW (a Gmail API 401 does not suppress the next scheduled attempt; a token-endpoint refusal is blocked) goes to the next build.


## Facts and placeholders

| Item | Value | Label |
|---|---|---|
| Proposed version | `v1.1.25` (D126/D127) | CONFIRMED 2026-11-21 |
| Last installed tag | `v1.1.24`, tag commit `2c2b4e07b4209c6652c3179630d5c2c241fe7238`, tag object `54d649038fdf533853ec2fd21d38e665699a0f01` (`git rev-parse`, 2026-11-21), live and ACCEPTED (D125). | CONFIRMED 2026-11-21 |
| `<SOURCE_SHA>` (final source) | `6fb422675e77948dedfebc830b8d4a84ea1f1467`: `jarvis_release.audit_facts()` on the audit = `('READY', '6fb422675e77948dedfebc830b8d4a84ea1f1467')`; no change in `20_SRC`, `30_SCRIPTS` or `40_TESTS` after it (`git diff --name-only 6fb4226 HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` empty) | CONFIRMED 2026-11-21 |
| `<AUDIT_FILE>` | `60_AUDIT/AUDIT_20261121_v1125.md` (Codex, commit `2be95f1`, blob `e20402a4a7f8586d52474e55c37c1f316de58994`), verdict READY, one LOW (deferred under D127). | CONFIRMED 2026-11-21 |
| `<TESTS_N>`, `<FULL_RESULT>` | `2435`: the real Full run on a clean clone of `6fb4226` (the audited commit; the tag adds docs only): `Ran 2435 tests`, `OK (skipped=17)` (`70_LOGS/v1125_full_clean.txt`). | CONFIRMED |
| `<TAG_COMMIT>`, `<TAG_OBJECT>`, `<MANIFEST_SHA256>` | `acf11409c7fdcd31ecb26ad6cf7244882bcd707a`, `87c7e1fbcf173d4232c69e909a96f8df3c0d4c29`, `32EF447BF440861F305209E09FBB016B1FC4B5E23373D59F1A9E60BFE67F55EE` (`70_LOGS/v1125_tag.txt`, `v1125_identity.txt`) | CONFIRMED 2026-11-21 |
| `<ROLLBACK_TARGET>` | Whatever `C:\Jarvis\current\RELEASE.json` says is installed **at install time**. Expected: `v1.1.24` / `2c2b4e07b4209c6652c3179630d5c2c241fe7238`. **Verified at step 8b; the live read wins over this table.** | UNVERIFIED |
| Schema | Installed is expected to be **46** (read at step 8b). The candidate is also **46** (item 1). | UNVERIFIED until step 8b and step 11 |
| Gmail and Calendar mutation gates | OFF. Install must not change them. | Check at step 12 |
| Service pins | Read from the staged `registry.json` at step 6. `registry.json` changed in v1.1.25 (re-pinned at `6fb4226`), so the values differ from v1.1.24's `777F8B2A...7655`; the read decides. | Step 6 |
| Staging folders | `C:\Jarvis\releases\.staging-v1.1.23` and `C:\Jarvis\scratch\u4-v1.1.23-20261120-081116` are left untouched (D127). The v1.1.25 Apply stages to `.staging-v1.1.25`. | Step 8b |

## Pre-install check items (carry into step 8; do not explain away)

1. **Schema 46 to 46 means a code-only rollback is expected.** Rollback to `<ROLLBACK_TARGET>` after v1.1.25 has started is expected to switch code only (`database: unchanged`): nothing written after install is lost and the pause state is unchanged (P-10 section 0). A `database: restored` result is unexpected: stop and report. Under D127, P-10 is pre-authorized only for an unhealthy install or a failed step 11.
2. **Which backup does a rollback use?** The matched `jarvis_<time>_pre-v1.1.25.db` that Apply makes at step D7 (it stops Jarvis first, so it is consistent). The encrypted `.jvbk` from step 8c is the independent second copy, proven restorable. Both are needed; neither replaces the other.
3. **The install scripts did not change since v1.1.24, but the `20_SRC`/`30_SCRIPTS` trees did** (item 7), so the v1.1.25 recovery-tools preflight carries new tree pins and the same blob pins. `RECOVERY_TOOLS_PREFLIGHT_v1125.ps1` (two tree pins and comment lines differ from the v1124 file), `RELEASE_v1125_STEP10.ps1` and `BACKUP_TESTRESTORE_v1125_AUTO.ps1` (tag, pins, target and names changed only) were written 2026-11-21 under D127 (`70_LOGS/v1125_make_docs.py`). Check: `git diff --no-index` of each against its v1124 file shows only those lines.
4. **Rollback tools unchanged.** `30_SCRIPTS/rollback-jarvis.ps1`, `jarvis-deploy-lib.ps1`, `jarvis_release.py` and `manager-recovery.py` have the same blobs at `6fb4226` as at `2c2b4e0` (58920df7, 107ed35c, 35a5616f, 280d1bb9; CONFIRMED 2026-11-21). Re-check at the tag commit.
5. **Outbound behavior new over v1.1.24:** none. The audit found no added external endpoint (the bench script uses local Ollama only), no send, delete or spend path, and production settings writes limited to Gmail auth state/notifications and the existing model-switch writes. The Gmail alert uses notification storage and the existing toast queue, never mail. The subscription lanes (v1.1.23) stay behind runtime caps 0 and the central permission check; the default local model stays qwen3:14b (D127). Record the two caps (expected 0) and the model list with digests in the request.
6. **WATCH LIST** items (RESUME.md) stay on watch after install. List the open ones in the request under accepted defects.
7. **Inconsistency to re-check:** in v1.1.24 the `RELEASE.json` `"current"` field recorded the rollback target at plan time (explained in the signed v1.1.24 request). At step 8b, read it again and confirm the same meaning before relying on it.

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
| 7 | Tools clone with a v1.1.25 preflight | Builder |
| 8 | Dry run, target, rollback target, **mandatory backup and test restore**, recovery key | CJ authorizes; builder runs; CJ for key |
| 9 | Signed request, playbooks signed | CJ |
| 10 | Final check, then Apply | CJ |
| 11 | Post-release verification | CJ authorizes; builder runs |
| 12 | Handoff, RESUME, RELEASES | Builder |

## Step 1: freeze and the Full suite (done)

Done before this runbook (CONFIRMED, build handoff `50_HANDOFF/HANDOFF_20261121_v1125_build.md`): one clean Full suite on a fresh clone of `6fb4226` at NORMAL priority, run alone, recorder on: `Ran 2435`, `OK (skipped=17)`, exit 0 (`70_LOGS/v1125_full_clean.txt`, SHA-256 `7CECFD0C3D3406E409FCEB70E1A581AF69A843AC9D7A5E677BC64749B1AF4DA8`).

- `<TESTS_N>` = **2435**, the real run's total at the audited commit; nothing in `40_TESTS` changes after it.
- D4 compares its `Ran N` with the tag's `Tests: N` exactly (`jarvis-deploy-lib.ps1:119`, CONFIRMED by code read), so a wrong count stops D4 before install.
- **Stop:** any later change in `20_SRC`, `30_SCRIPTS` or `40_TESTS`.


## Step 2: audit

Done: Codex audited `6fb4226` from the build handoff and wrote `<AUDIT_FILE>` (`60_AUDIT/AUDIT_20261121_v1125.md`, READY, one LOW deferred under D127). The parser in `30_SCRIPTS/jarvis_release.py` needs:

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
git tag -a v1.1.25 $c `
  -m "JARVIS v1.1.25" `
  -m "<one-paragraph summary: subscription AI lanes (claude -p, codex exec; caps 0 until CJ sets them), keep_alive follows the host, older-draft refusal, spam skip-already-labelled, schedule-fits-cap, built-in search routing. Known defects accepted by CJ: list them.>" `
  -m "Clean-copy regression: <TESTS_N> run, <skipped> skipped, no failures or errors." `
  -m "Audit: <AUDIT_FILE>" `
  -m "Tests: <TESTS_N>"
git cat-file -t v1.1.25
git cat-file -p v1.1.25
python -I -B $tool qualify --repo $repo --tag v1.1.25
git push origin refs/tags/v1.1.25
```

(`$tool` and `$repo` come from step 7. Run the tag block only after the step 7 tools clone exists, or use the T: copy of `jarvis_release.py` for `qualify` as v1.1.24 did; say which in the log.) **Expected:** rev-parse prints the SHA; merge-base exit 0; diff prints nothing; cat-file exit 0 and `tag`; `qualify` prints one JSON line; push reports `[new tag]`.

- **Who:** CJ authorizes; the release owner runs it.
- **Stop:** any other result. If `qualify` refuses, do not push. Never `--force`. A wrong unpushed tag goes to CJ.
- **Send back:** the console output and `git rev-parse v1.1.25` (`<TAG_OBJECT>`).

## Step 5: remote qualification

```powershell
python -I -B $tool qualify --repo $repo --tag v1.1.25 --remote-check
$LASTEXITCODE
```

**Expected:** exit 0 and one JSON line with the tag, `<TAG_COMMIT>`, `<SOURCE_SHA>`, `<AUDIT_FILE>` and `<TESTS_N>`. **Stop:** any `REFUSED:` line. Save as `70_LOGS/v1125_qualify_remote.txt`.

## Step 6: identity

```powershell
git rev-parse v1.1.25 "v1.1.25^{commit}" "v1.1.25^{tree}"
$r = Join-Path $env:TEMP ('jx-v1125-id-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
New-Item -ItemType Directory $r | Out-Null
python -I -B $tool stage --repo $repo --tag v1.1.25 --root $r
python -I -B $tool verify --dir "$r\releases\.staging-v1.1.25"
(Get-FileHash "$r\releases\.staging-v1.1.25\MANIFEST.json" -Algorithm SHA256).Hash
Get-ChildItem $r -Recurse -Force -Attributes ReparsePoint | Select-Object FullName
```

**Expected:** `STAGED`, `VERIFIED`, the hash (`<MANIFEST_SHA256>`), empty reparse list. Read the file count and the service pins from the staged `registry.json` and record them. **Do not delete the folder until the values are saved**; delete only if the reparse list is empty, otherwise report. Save as `70_LOGS/v1125_identity.txt`.

## Step 7: tools clone and preflight

**Prerequisite:** `10_DOCS/RECOVERY_TOOLS_PREFLIGHT_v1125.ps1` and `10_DOCS/RELEASE_v1125_STEP10.ps1`, written 2026-11-21 from the v1124 files: trees `30_SCRIPTS` = `bfc1df48b639a3750cbbe00d90ceafc65ab91256`, `20_SRC` = `a9131079251241009953e2b7973bf8f961a43811` at `6fb422675e77948dedfebc830b8d4a84ea1f1467` (CONFIRMED by `git rev-parse`, 2026-11-21); these two pins change, the recovery-tool blob pins do not. Preflight blob: the value of `$preBlob` in the STEP10 script. Tools pin: `6fb4226` until the tag, then one docs-only re-pin to the tag commit `<TAG_COMMIT>` (STEP10 requires `$pin` = the tag's commit). As before, the preflight is run from `$repo`, never from `$clone`, in every `-Mode Check`.

Run the launch check (P-08 step 0: a Windows PowerShell window with PowerShell 7 module paths first cannot find `Get-FileHash`), then:

```powershell
$repo = 'T:\010_AITOOLS\JARVIS-ENGINE'
$pin  = 'acf11409c7fdcd31ecb26ad6cf7244882bcd707a'   # the tag commit, <TAG_COMMIT> (re-pin c564c5b)
(Get-Volume -DriveLetter T).FileSystemLabel
git -C $repo hash-object 10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1125.ps1
$out = powershell -NoProfile -ExecutionPolicy Bypass -File "$repo\10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1125.ps1" -Mode Clone -Commit $pin
$out; $LASTEXITCODE
$base = @($out)[-1]; $clone = "$base\repo"; $tool = "$clone\30_SCRIPTS\jarvis_release.py"; $post = "$clone\10_DOCS\P03_POST_CHECKS.py"
```

**Expected:** the label `AITOOLS`, the pinned blob, the folder as the last line, exit 0. **Stop:** any `PREFLIGHT STOP:` or other exit. Before steps 8 and 10, clear and scan T: with `10_DOCS/RECOVERY_CLEAR_T_CACHES.ps1` then `-Mode ScanT`; re-read its pinned blob at the final source SHA (UNVERIFIED that it is unchanged).

`INSTALLED_STATE_CHECK_1-6.py` and `P03_POST_CHECKS.py` are unchanged since `2c2b4e0` (CONFIRMED, blobs at `6fb4226` equal `2c2b4e0`'s, 2026-11-21); they ran at v1.1.24's step 11 on schema 46. Read them at the tag commit before use.

## Step 8: dry run, target, rollback target, backup, key

**8a. Dry run.** Clear and scan first. Dry run is the default.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.1.25 *> T:\010_AITOOLS\JARVIS-ENGINE\70_LOGS\v1125_dry_run.txt
$LASTEXITCODE
```

**Never add `-Apply` here.** **Expected:** `[OK]` preflight lines, `v1.1.25 qualifies (Tests: <TESTS_N>; <AUDIT_FILE>)`, `Found: current release <ROLLBACK_TARGET>`, an upgrade plan, `DRY RUN: nothing was changed`. **Stop:** exit 1 or 2, any `[STOP]`, `STOPPED:` or `INSTALL REFUSED:`, or a current release that is not what step 8b records.

**8b. Target and rollback target (live read, decides the rollback target).** Under D127 the builder runs the reads read-only (they read `C:\Jarvis`). Record `nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv`, `ollama ps` / `ollama list` (names and digests), and OLLAMA_NUM_PARALLEL / OLLAMA_KEEP_ALIVE (expected 1 and 24h, recorded, not changed) in `70_LOGS/v1125_step8b_gpu.txt`. Also record that `C:\Jarvis\releases\.staging-v1.1.23` and `C:\Jarvis\releases\v1.1.25` exist or not (the first is left untouched; the second must be absent).

```powershell
python -I -B $tool current --root C:\Jarvis
python -I -B $tool previous --root C:\Jarvis
python -I -B $tool verify --dir C:\Jarvis\current
Get-Content C:\Jarvis\current\RELEASE.json -Raw
(Get-FileHash C:\Jarvis\current\MANIFEST.json -Algorithm SHA256).Hash
Get-Content C:\Jarvis\releases\history.json -Raw
python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py" > 70_LOGS\v1125_preinstall_state.txt 2>&1
python -I -B $post >> 70_LOGS\v1125_preinstall_state.txt 2>&1
python -I -B $tool schema --file C:\Jarvis\home\data\jarvis.db
```

**Expected:** `current` prints the tag the dry run found. `<ROLLBACK_TARGET>` is **the tag and commit in `RELEASE.json` as read here**, and goes into the request from this read, not from this document. Today's expectation is `v1.1.24` / `2c2b4e07b4209c6652c3179630d5c2c241fe7238`; if the read says anything else, **stop and tell CJ** before going on. `verify` prints `VERIFIED`; `schema` prints `ok <installed schema>` (expected `ok 46`). Record the target's manifest SHA-256. **Stop:** any mismatch between `current`, `RELEASE.json` and the dry run, or an unexplained `"current"` field (check item 7).

**8c. MANDATORY: take the backup, then prove it restores.** No install without both parts.

1. **Make a fresh encrypted backup now**, after the last change to live data you care about, with Jarvis running normally: CJ runs `C:\Jarvis\bin\jarvis.cmd backup-now` (`jarvis backup-now`, "one encrypted backup now (D30), exactly as the nightly job does"; invocation UNVERIFIED for this release). It writes `C:\JarvisBackup\jarvis-backup-<date>-<time>.jvbk`. Confirm the new file's name and time:

```powershell
Get-ChildItem C:\JarvisBackup -Filter 'jarvis-backup-*.jvbk' | Sort-Object Name | Select-Object -Last 3 Name, Length, LastWriteTime
```

2. **Test-restore that exact file into a scratch folder.** CJ runs the BACKUP_TESTRESTORE pattern (it needs the recovery key, so agents never run it):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\10_DOCS\BACKUP_TESTRESTORE_v1125_AUTO.ps1 -File C:\JarvisBackup\<the file from part 1>
```

   It checks the backup's tag before writing anything, decrypts into a new scratch folder, checks every SHA-256 in the bundle, runs `schema` on the database copy, deletes the plain copy, and checks the `.jvbk` is unchanged. It never touches live data. It ends `RESTORE TEST PASSED` (exit 0) or `FAILED` / `REFUSED` (exit 1). Under D127 the builder runs `BACKUP_TESTRESTORE_v1125_AUTO.ps1` (the v1124 AUTO script used at the v1.1.24 install, from the v1.1.22 one audited READY with v1.1.22, with tag, pin and names changed only). Its self-test `BACKUP_TESTRESTORE_v1125_AUTO_SELFTEST.ps1` runs on synthetic backups first.

3. **Expected:** `RESTORE TEST PASSED`, the restored database `ok 46` (equal to step 8b's live read), and the same file name as in part 1. **Stop:** anything else. Do not install on an untested backup.

4. The matched `jarvis_<time>_pre-v1.1.25.db` that Apply makes at step D7 is the file the rollback restores. It cannot exist yet; step 11 checks it. Its schema must read `ok 46`.

**8d. Recovery key: CJ only.** Confirm the password-manager entry exists without revealing it. Run `C:\Jarvis\bin\jarvis.cmd doctor` and read `the backup key is stored` and `last good backup`. **Send back only:** entry present yes/no, key stored yes/no, last good backup date. **Stop:** either is no. (The restore test in 8c already proves the key opens the file; this checks the entry is where CJ expects.)

## Step 9: signed request and playbooks

Under D127 there is no manual signature: the request below and the two playbooks (`RECOVERY_PLAYBOOK_P10_ROLLBACK_v1125.md`, `RECOVERY_PLAYBOOK_P11_FAILED_APPLY_v1125.md`) are filled from real reads and their signature lines read "Approved under D127 (CJ standing approval via chat 2026-11-21 13:11 EST: D117/D123/D125 terms carried to the v1.1.25 install; no manual signature)". `SIGN_v1125.ps1` does not exist and is not needed. P-10 section 0 states what a rollback does for this release (code-only expected).

## Step 10: final check, then Apply

Run from CJ's own non-elevated PowerShell on the local PC, in the step 7 window. Run clear and scan, `-Mode Check -Base $base -Commit $pin`, `qualify --remote-check`, `current` (must equal `<ROLLBACK_TARGET>`), `verify` on it, the 8c backup file still present and unchanged, and `Test-Path C:\Jarvis\releases\v1.1.25` (must be False). `10_DOCS/RELEASE_v1125_STEP10.ps1` (written 2026-11-21 from the v1124 script, tag, pins, target and names changed only; every check kept) scripts them; the v1124 script pins the v1.1.24 tag and would refuse. Apply is:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.1.25 -Apply
$LASTEXITCODE
```

Do not add `-ExpeditedLocalInstall`, `-ScopedFullDeferral` or `-FrozenCommit`. **Run it once. Do not run it a second time, whatever it prints.**

**Beside the Apply (D127), two separate processes started just before 10b, stopped after it; neither is part of the installer:** (1) a `healthz` poll of the live dashboard every 30 s to `70_LOGS/v1125_d4_healthz_poll.txt` (status, time, heartbeat age); (2) `python -B 40_TESTS\suite_cpu_recorder.py record --out 70_LOGS\v1125_d4_cpu.csv --src 20_SRC --stop-file <file>` from the T: checkout (10 s rows; the D4 window is cut from the CSV by the D4 start/end times in the Apply output) (read-only on `C:\Jarvis\home\data\jarvis.db`, `mode=ro`). Compare against the build run (`v1125_suite_cpu.csv`: 0/120 healthz missed, beat max 15.8 s, peak CPU 48.6 %) and the v1.1.24 D4 (`v1124_d4_cpu.csv`: 0/121, 15.8 s, 54.1 %).

- **Read the lines, not the exit code.** Required: `DEPLOYED v1.1.25`, `INSTALLED: YES`, `STARTED: YES`, `HEALTHY: YES`. Exit codes (from v1.1.24, re-read in the changed `jarvis-install-lib.ps1`): 0 all good; 3 means `HEALTHY` was not YES; 4 means the workflow acceptance is pending or not recorded. Health waits up to 420 s.
- **Acceptance prompt:** the installer asks `enter ACCEPTED: <what you verified>`. CJ types it only after exercising the installed workflow. Blank is allowed and leaves the install healthy but incomplete (exit 4).
- **D4** runs the release's own suite; it must print the same total as `<TESTS_N>` and an `OK` line.
- **Stop:** `DEPLOY FAILED (...)`, `INSTALL REFUSED`, `recovery FAILED`, any line not YES. Keep the output, do not retry. A failed Apply uses up v1.1.25 (the release folder blocks a re-run, and tags never move).
- **Which playbook:** `DEPLOY FAILED` at D6, D7 or D8 -> P-11. Install finished but `HEALTHY: NO` or step 11 fails -> P-10. A D9 failure ran the installer's own automatic recovery; neither playbook applies; report. Anything else: stop, take no pre-approved action, report.
- **After the install, new data starts to pile up.** From the first start, every task, send card and memory row Jarvis writes exists only in the v1.1.25 database. The longer v1.1.25 runs, the more a rollback loses. If CJ is going to roll back, earlier is cheaper.

## Step 11: post-release verification

Read-only, tools clone. Save as `70_LOGS/v1125_postinstall_state.txt`.

```powershell
python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py" > 70_LOGS\v1125_postinstall_state.txt 2>&1
python -I -B $tool current --root C:\Jarvis
python -I -B $tool previous --root C:\Jarvis
python -I -B $tool verify --dir C:\Jarvis\current
python -I -B $tool verify --dir C:\Jarvis\releases\<ROLLBACK_TARGET>
$bk = @(Get-ChildItem C:\Jarvis\backups -Filter 'jarvis_*_pre-v1.1.25.db' | Where-Object { $_.Name -match '^jarvis_.+_pre-v1\.1\.25\.db$' })
$bk.Count
python -I -B $tool schema --file $bk[0].FullName
python -I -B $tool schema --file C:\Jarvis\home\data\jarvis.db
```

| Check | Required |
|---|---|
| `current` | `v1.1.25`; `RELEASE.json` tag, commit `<TAG_COMMIT>`, audited `<SOURCE_SHA>`, tests `<TESTS_N>` |
| Manifest | `VERIFIED`; hash equals `<MANIFEST_SHA256>`; service pins match step 6 |
| `previous` | `<ROLLBACK_TARGET>`; it verifies |
| Schema | live `ok 46`; matched backup `ok 46` (the installed schema read at step 8b). |
| Matched backup | exactly one `.db`, its `.manager.zip` beside it |
| 8c backup | the `.jvbk` from step 8c is still present and its file size unchanged |
| Health | `core_start` shows `release=v1.1.25`, task running, `healthz` 200, no failed marks (CJ health-check-after-load rule) |
| Gates | Gmail and Calendar mutation gates still OFF (read from settings, not from this document) |
| `history.json` | exactly one new `switch` entry for `v1.1.25`, plus one `workflow_acceptance` entry when ACCEPTED was typed |
| Private access | enabled flag and port equal the request's recorded values |
| Sends | no email sent by the install or the first run; send cards, if any, are proposals waiting for CJ |
| Spam-filter answer (CJ rule 2026-11-17) | after the spam-filter's first live run, its answer text passes the claims gate: no `Not done:` note on any claim (every labelled/archived/proposed claim backed by the task record) |
| Tree re-verify AFTER the live checks (CJ rule 2026-11-17) | `python -I -B 30_SCRIPTS\jarvis_release.py verify --dir C:\Jarvis\current` prints `VERIFIED`, and a file-level diff of `C:\Jarvis\current\20_SRC` against `MANIFEST.json` shows no extra, missing or changed file (no `.pyc`) |

Under D127, P-10 is pre-authorized only for an unhealthy install or a failed step 11 row; an agent or plan failure in the live checks is not a rollback trigger (acceptance stays pending, a fix plan is written). No ad-hoc fix and no second install.

## Step 11b: v1.1.25 live checks (D127)

Run after step 11 passes, one at a time; check `healthz`, the dashboard and failed marks after each, and save each output
to `70_LOGS/v1125_live_<n>.txt`. No mail text is printed in any log; no send without CJ's click; $0 spend.

| # | Check | Pass |
|---|---|---|
| 1 | GPU and Ollama: `nvidia-smi`, `ollama ps`, NUM_PARALLEL and KEEP_ALIVE; `jarvis brain show` | recorded; NUM_PARALLEL and KEEP_ALIVE equal step 8b's (not changed); local model still qwen3:14b (D127: default unchanged) |
| 2 | Chat on qwen3:14b: one Jarvis chat question, then Ollama `/api/ps` | answered by qwen3:14b; expiry follows the host KEEP_ALIVE (about 24 h) |
| 3 | Chat-priority lane: one chat question while an agent run is queued | chat is served first (queue wait shows chat jumping the queue); the queued run starts after |
| 4 | Spam sweep on schedule | the next scheduled run is label-only (archive OFF), journal written, the report is built from the journal; no archive |
| 5 | inbox-watcher | its scheduled run posts notices; no `cap` refusal |
| 6 | Gmail auth status (item 1), live, no simulated failure | `jarvis doctor` and the Gmail card in Settings (and `/api/gmail`) show authorization OK; no auth-failure notice open |
| 7 | Model manager Test load (item 3): `jarvis brain model-test qwen3:14b` (CJ path), then Ollama `/api/ps` | the model's expiry is the host setting (about 24 h), not 30 min |
| 8 | Research Desk / built-in search: probe `v1123_search_probe.py default` (tools clone) | 4/4 engines on topic |
| 9 | Model switch refuses non-CJ callers | a switch from a non-CJ actor (agent/plan/tool/chat) is refused and logged; selection unchanged |
| 10 | Subscription lanes: cap `claude-cap 1`, ONE real `claude -p` call through Jarvis, cap back to 0; same for `codex-cap 1` / `codex exec` | both calls ok; caps read 0 after; no API-key path; `ANTHROPIC_API_KEY` absent from every relevant environment (User, Machine, process of Jarvis); billing UNVERIFIED unless provable locally |
| 11 | Health after each load, and at the end | `healthz` 200, no failed marks, tree re-verify `VERIFIED` (no `.pyc`) |


All pass: ACCEPTED for v1.1.25 (D127 terms); the schedules are kept as they are. A real fail: no rollback unless unhealthy, no second Apply; acceptance stays pending and a fix plan is written.

## Step 12: records

Write `50_HANDOFF/HANDOFF_<YYYYMMDD>_v1125_install.md` (changes, evidence, CONFIRMED vs UNVERIFIED, known issues). Update `RESUME.md`, `10_DOCS/RELEASES.md`, commit, push, confirm the push.

---

# CJ release approval request

**Filled 2026-11-21 by the builder from real reads (D127).** Still invalid until CJ confirms the key (step 8d), signs, and step 10 re-checks fresh state. It approves one install of the exact release below, once.

| Field | Value |
|---|---|
| Release class | Full (D92), qualified-tag path |
| Audited commit (final source) | `6fb422675e77948dedfebc830b8d4a84ea1f1467` |
| Tag, commit, object | `v1.1.25`, `acf11409c7fdcd31ecb26ad6cf7244882bcd707a`, `87c7e1fbcf173d4232c69e909a96f8df3c0d4c29` (`70_LOGS/v1125_tag.txt`; local qualify before push and `--remote-check` exit 0, `v1125_qualify_remote.txt`) |
| Audit | `60_AUDIT/AUDIT_20261121_v1125.md`, verdict READY, one LOW deferred under D127 (Audited HEAD `6fb422675e77948dedfebc830b8d4a84ea1f1467`) |
| Suite | Full on a clean clone of `6fb4226` at NORMAL priority: `Ran 2435 tests`, `OK (skipped=17)`, exit 0; log `70_LOGS/v1125_full_clean.txt`, SHA-256 `7CECFD0C3D3406E409FCEB70E1A581AF69A843AC9D7A5E677BC64749B1AF4DA8`; `<TESTS_N>` = 2435 |
| Manifest SHA-256 / pins | `32EF447BF440861F305209E09FBB016B1FC4B5E23373D59F1A9E60BFE67F55EE`, file count `524` / `registry.json` SHA-256 `654EED118A6556BDD8642C45E942147B633A93C2D2431E2994DADEA50BC0854D` (changed from v1.1.24: registry re-pinned at 6fb4226) (`70_LOGS/v1125_identity.txt`) |
| Dry run (step 8a) | exit 0; `v1.1.25 qualifies (Tests: 2435; 60_AUDIT/AUDIT_20261121_v1125.md)`; `Found: current release v1.1.24`; `DRY RUN: nothing was changed` (`70_LOGS/v1125_dry_run.txt`) |
| Target (fresh, step 8b) | `v1.1.24`, `2c2b4e07b4209c6652c3179630d5c2c241fe7238`, schema ok 46, integrity ok, healthz 200, failed_marks [], doctor nothing wrong (`70_LOGS/v1125_step8b_reads.txt`, `v1125_preinstall_state.txt`, `v1125_step8d_doctor.txt`); GPU Quadro RTX 5000 15360 MiB, driver 621.24, qwen3:14b 100% GPU, NUM_PARALLEL 1, KEEP_ALIVE 24h (`v1125_step8b_gpu.txt`) |
| Rollback target (fresh, from `C:\Jarvis\current\RELEASE.json`, step 8b) | `v1.1.24` / `2c2b4e07b4209c6652c3179630d5c2c241fe7238` (live read) with `VERIFIED` and manifest SHA-256 `F1964B6651DE60B9D0CCCF30717CEF2CBEF82740D86E736308F000B97CE720BE` |
| Schema change | none (46 -> 46). A rollback is expected to be code-only: `database: unchanged`, nothing written after install is lost, pause state unchanged. Accepted: Approved under D127 (CJ standing approval via chat 2026-11-21 13:11 EST: D117/D123/D125 terms carried to the v1.1.25 install; no manual signature) |
| Mandatory backup (step 8c) | `.jvbk` file `C:\JarvisBackup\jarvis-backup-20261121-132104.jvbk` (2362616 bytes, SHA-256 `6EC5A5D567F75034339E828E6F9690397BA1D034A0350B75B22BB5076E52400E`), test restore `RESTORE TEST PASSED`: yes (AUTO, self-test 7/7; 80 file hashes match), restored schema `ok 46` (`70_LOGS/v1125_backup_testrestore.txt`, `v1125_backup_testrestore_selftest.txt`, `v1125_backup_now.txt`) |
| Accepted defects and WATCH LIST | Audit LOW (`AUDIT_20261121_v1125.md`): a Gmail API 401 does not suppress the next scheduled attempt (deferred to the next build, D127). v1.1.23 audit LOW 1 (`AUDIT_20261118_v1123.md`: a changed local model digest can be used until the next `models_job` snapshot). gpt-oss:20b reasons inside the 1024-token budget (empty_thinking) and Ollama 500 error parsing tool call (not Jarvis-side); 6/10 first-try plans with the adapter; default stays qwen3:14b. Item 1 tested against fake Google 400/401 only. Renderer fallback on a no-GPU machine unit-tested only. Screenshot helpers in 30_SCRIPTS still SwiftShader. The CPU recorder is not part of D4 (runs beside it, D127). Open WATCH LIST items (RESUME) stay on watch, including item 8 (dashboard stall under test load). |
| Gmail and Calendar mutation gates | OFF before install, 2026-11-21: not stored settings; `_gmail_mutations_enabled` and `_calendar_mutations_enabled` are only read with a False default and never assigned in `20_SRC` at `acf1140` (`git grep`); must be OFF after |
| Private access (enabled, port) | off, 8766 (`70_LOGS/v1125_preinstall_state.txt`) |
| Recovery | P-10 blob `75dddfdafc2e040a4721403daf2828c201de3dfc` (SHA-256 `1F8FEF253D1F3A193837E22761F8755FD56336307FA38437534311BDB77131D7`), P-11 blob `8d7de6db1c0bf61ce7d1dbae01224309ceb1018a` (SHA-256 `CBFEC2DB34D39D065858546F802FAC0FA17FB07713F6D8C9B33EA23F2D387A59`); tools preflight blob `1659aa33ff5c1e9d7892ebcd2f6335d762df1f96`; key present: `jarvis doctor` says the backup key is stored and the 8c AUTO test-restore opened the backup with it (`70_LOGS/v1125_step8d_doctor.txt`); password-manager entry: CJ only, not checked | 
| Expiry | Single use. Void on Apply start, end of the signing day, or any change to the tag, manifest, state above, backup, or either playbook. |

Approved under D127 (CJ standing approval via chat 2026-11-21 13:11 EST: D117/D123/D125 terms carried to the v1.1.25 install; no manual signature).   Date and time: 2026-11-21 (filled by the builder)   Text approved: request blob 463192a911d3bb565ab8b7240c0db4272c29ec1b, SHA-256 8FEA2A3B80C3546E07BAA4C25249E036423C87F3F64D5F91DE0A0FE3C776DBB3; P-10 blob 75dddfdafc2e040a4721403daf2828c201de3dfc, SHA-256 1F8FEF253D1F3A193837E22761F8755FD56336307FA38437534311BDB77131D7; P-11 blob 8d7de6db1c0bf61ce7d1dbae01224309ceb1018a, SHA-256 CBFEC2DB34D39D065858546F802FAC0FA17FB07713F6D8C9B33EA23F2D387A59.
