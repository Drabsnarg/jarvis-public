# v1.1.27 install runbook and approval request

**PREPARED ONLY. Nothing here has been run, and nothing here authorizes a tag or an install.**

DRAFT. Written 2026-11-25 by Claude Code (builder), docs-only, from the v1.1.26 draft of this file (23b42dc), for CJ to read. v1.1.26 is live and healthy (installed 2026-11-22 under D130) but its workflow acceptance is PENDING: live check 6 (the spam-filter preview) failed. v1.1.27 fixes that failure and the one behind it (D131, D132): (1) a message whose unsubscribe value is over-long or not a string is treated as having none instead of refusing the whole classify; (2) a message the spam judge cannot answer becomes "unsure" (never flagged, labelled, moved or counted by the breaker) and the run goes on, with an "N message(s) could not be judged" line; (3) the judge asks gpt-oss models for low reasoning with a 1024-token budget and retries once on an empty answer. Standing approval: **D134** (CJ via chat 2026-11-25: D117/D123/D125/D127/D130 terms and hard lines carried to the v1.1.27 install; the spam-move switch, the legacy-row scrub and provider routing (D133) stay CJ's). Release class is **Full** (D92, `10_DOCS/EXPEDITED_LOCAL_RELEASE_POLICY.md`): the qualified-tag path. Do not pass `-ExpeditedLocalInstall`.

Labels: **CONFIRMED** (seen), **UNVERIFIED** (read in code or docs, not run), **HYPOTHESIS**. Every value written as `⟨FILL AT RELEASE⟩` is not known yet. It is filled from a real read at the step named next to it, never guessed.

## What is different from v1.1.26 (the live release), in plain words

1. **The database does not change: schema 46 to 46 (v1.1.27 adds no migration).** `git diff 23b42dc 384cdd4 -- 20_SRC/jarvis_engine/db.py` is empty (CONFIRMED 2026-11-25). A rollback to v1.1.26 is expected to be code-only (`database: unchanged`, data kept; P-10 section 0, `jarvis-deploy-lib.ps1:325-351`, code read CONFIRMED, real install UNVERIFIED).
2. **Product code (8 files in `20_SRC`, `git diff --name-only 23b42dc 384cdd4 -- 20_SRC`):** `agent_tools.py` (judge fail-safe, judge request, one retry on an empty answer), `fixed_mail.py` (unjudged line in the report), `gmail_triage.py` (unsubscribe value treated as absent), `grants.py` (`Context.mail_unjudged`), `ollama.py` (reasoning level sent to gpt-oss only), `openai_compat.py` (`AttemptRequest.reasoning`), `wrapper.py` (`call(..., reasoning=)`), `registry.json` (8 service sha256 pins re-hashed). No permission, grant, GUI, schema, release tool or installer change (audit `AUDIT_20261125_v1127.md`, CONFIRMED by Codex).
3. **Tests:** `40_TESTS/test_v1127.py` (27 tests) is new; `test_v1122_d118_resume.py` changed its fixture only (the first attempt now stops with `gmail_grant_changed`; its restart checks are unchanged). `30_SCRIPTS` is unchanged. D4 runs **2522** tests.
4. **The pre-install database backup is mandatory.** It is taken before the install and it is test-restored, not just present (step 8c). If it cannot be made and checked, there is no install.
5. **Full suite.** One clean Full suite ran on a fresh clone of the audited commit `384cdd4` itself, Normal priority, recorder on: `Ran 2522`, `OK (skipped=17)`, exit 0 (`70_LOGS/v1127b2_full_clean.txt`, SHA-256 `8E152F469D86591A3D05AA369671BB6CA4C7795B651D716CC33242B1F135F7ED`; recorder 0/130 healthz missed, heartbeat max 17.7 s, peak CPU 52.0 %). Run b1 before it (`76dd665`) had one failure, the d118 restart test built on the old "no answer fails the run" behavior; its fixture was updated at `384cdd4` (test only). The install's D4 runs the same suite again at the tag.
6. **The rollback target is read from the live machine at install time.** The expected answer is v1.1.26, but this document does not decide it. The read does (step 8b).
7. **The install scripts did NOT change after v1.1.26.** `git diff --name-only ba3a051 384cdd4 -- 30_SCRIPTS` is empty; the `30_SCRIPTS` tree is `bfc1df48b639a3750cbbe00d90ceafc65ab91256` at both (CONFIRMED 2026-11-25). Only the `20_SRC` tree changed, so the v1.1.27 preflight is the v1126 preflight with its `20_SRC` tree pin changed (`1fdbc1ea7ab605d296ba42d107a38f90de5d25da`); the `30_SCRIPTS` tree pin, the four recovery-tool blob pins and the allowed psutil binary are unchanged.
8. **Beside the Apply (D134):** `40_TESTS/suite_cpu_recorder.py record` runs as a separate process writing `70_LOGS/v1127_d4_cpu.csv`, and `healthz` is polled every 30 s during D4. Neither touches the installer.
9. **Open, CJ's (D134):** the spam-move switch stays OFF, the 4 legacy live rows are not scrubbed, and provider routing is not changed (D133 is a proposal). None of these is done by this install.


## Facts and placeholders

| Item | Value | Label |
|---|---|---|
| Proposed version | `v1.1.27` (D131/D132/D134) | CONFIRMED 2026-11-25 |
| Last installed tag | `v1.1.26`, tag commit `23b42dc577ab6946f1e90e7a061e9088f2d1f72f`, tag object `619ba8e25190bc74cf0229bdfbc7822ad3f7038a` (`git rev-parse`, 2026-11-25), live and healthy; workflow acceptance PENDING (live check 6, the spam-filter preview, failed; RESUME 2026-11-22). | CONFIRMED 2026-11-25 |
| `<SOURCE_SHA>` (final source) | `384cdd45bf9a8f2137b5447ae908ec9bcd0cc27c`: `jarvis_release.audit_facts()` on the audit = `('READY', '384cdd45bf9a8f2137b5447ae908ec9bcd0cc27c')` (checked again at the tag, `70_LOGS/v1127_tag.txt`); no change in `20_SRC`, `30_SCRIPTS` or `40_TESTS` after it (`git diff --name-only 384cdd4 HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` empty) | CONFIRMED 2026-11-25 |
| `<AUDIT_FILE>` | `60_AUDIT/AUDIT_20261125_v1127.md` (Codex, commit `bfca6ec`, blob `5e2006ccee20ec13843dfcddf23e1a72851abca1`), verdict READY, one LOW (the pre-existing hosted spam-judge disclosure to Groq; no change in this round; CJ decides provider policy, D133). | CONFIRMED 2026-11-25 |
| `<TESTS_N>`, `<FULL_RESULT>` | `2522`: the real Full run b2 on a clean clone of `384cdd4` (the audited commit; the tag adds docs only): `Ran 2522 tests`, `OK (skipped=17)` (`70_LOGS/v1127b2_full_clean.txt`). | CONFIRMED |
| `<TAG_COMMIT>`, `<TAG_OBJECT>`, `<MANIFEST_SHA256>` | `20124de670a0bc7e5dcf1cf9ffe94e549a7c9124`, `8b5e87d11e25f21ea9f056d7eae156d531008321`, `48F57ECCDE1DA5BE05B83726DCE6654D20B86CB3B226268F4FCD96F1F9146511` (`70_LOGS/v1127_tag.txt`, `v1127_identity.txt`) | CONFIRMED 2026-11-25 |
| `<ROLLBACK_TARGET>` | Whatever `C:\Jarvis\current\RELEASE.json` says is installed **at install time**. Expected: `v1.1.26` / `23b42dc577ab6946f1e90e7a061e9088f2d1f72f`. **Verified at step 8b; the live read wins over this table.** | UNVERIFIED |
| Schema | Installed is expected to be **46** (read at step 8b). The candidate is also **46** (item 1). | UNVERIFIED until step 8b and step 11 |
| Gmail and Calendar mutation gates | OFF. Install must not change them. | Check at step 12 |
| Service pins | Read from the staged `registry.json` at step 6. `registry.json` changed in v1.1.27 (8 sha256 values re-pinned at `76dd665`), so the values differ from v1.1.26's `A3D3E2C2...0C2C`; the read decides. | Step 6 |
| Staging folders | `C:\Jarvis\releases\.staging-v1.1.23` and `C:\Jarvis\scratch\u4-v1.1.23-20261120-081116` are left untouched (D134). The v1.1.27 Apply stages to `.staging-v1.1.27`. | Step 8b |

## Pre-install check items (carry into step 8; do not explain away)

1. **Schema 46 to 46 means a code-only rollback is expected.** Rollback to `<ROLLBACK_TARGET>` after v1.1.27 has started is expected to switch code only (`database: unchanged`): nothing written after install is lost and the pause state is unchanged (P-10 section 0). A `database: restored` result is unexpected: stop and report. Under D134, P-10 is pre-authorized only for an unhealthy install or a failed step 11.
2. **Which backup does a rollback use?** The matched `jarvis_<time>_pre-v1.1.27.db` that Apply makes at step D7 (it stops Jarvis first, so it is consistent). The encrypted `.jvbk` from step 8c is the independent second copy, proven restorable. Both are needed; neither replaces the other.
3. **The install scripts and the `30_SCRIPTS` tree did not change since v1.1.26; the `20_SRC` tree did** (item 7), so the v1.1.27 recovery-tools preflight carries a new `20_SRC` tree pin and the same other pins. `RECOVERY_TOOLS_PREFLIGHT_v1127.ps1` (the `20_SRC` tree pin and comment lines differ from the v1126 file), `RELEASE_v1127_STEP10.ps1` and `BACKUP_TESTRESTORE_v1127_AUTO.ps1` (tag, pins, target and names changed only) were written 2026-11-25 under D134 (`70_LOGS/v1127_make_docs.py`). Check: `git diff --no-index` of each against its v1126 file shows only those lines.
4. **Rollback tools unchanged.** `30_SCRIPTS/rollback-jarvis.ps1`, `jarvis-deploy-lib.ps1`, `jarvis_release.py` and `manager-recovery.py` have the same blobs at `384cdd4` as at `23b42dc` (58920df7, 107ed35c, 35a5616f, 280d1bb9; CONFIRMED 2026-11-25). Re-check at the tag commit.
5. **Outbound behavior new over v1.1.26:** none. No new Gmail write, send path, delete, spend or external endpoint. The judge still sends the same fields to Groq when Groq is not capped (audit LOW, pre-existing, not widened); a message it cannot judge is now left unchanged instead of failing the run. The spam-move switch stays OFF; the subscription lanes stay behind runtime caps 0. Record the switch state (expected OFF) and the two caps (expected 0) in the request.
6. **WATCH LIST** items (RESUME.md) stay on watch after install. List the open ones in the request under accepted defects.
7. **Inconsistency to re-check:** in v1.1.24 to v1.1.26 the `RELEASE.json` `"current"` field recorded the rollback target at plan time (explained in the signed v1.1.24 request). At step 8b, read it again and confirm the same meaning before relying on it.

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
| 7 | Tools clone with a v1.1.27 preflight | Builder |
| 8 | Dry run, target, rollback target, **mandatory backup and test restore**, recovery key | CJ authorizes; builder runs; CJ for key |
| 9 | Signed request, playbooks signed | CJ |
| 10 | Final check, then Apply | CJ |
| 11 | Post-release verification | CJ authorizes; builder runs |
| 12 | Handoff, RESUME, RELEASES | Builder |

## Step 1: freeze and the Full suite (done)

Done before this runbook (CONFIRMED, build handoff `50_HANDOFF/HANDOFF_20261124_v1127_build.md`): one clean Full suite (run b2) on a fresh clone of `384cdd4` at NORMAL priority, run alone, recorder on: `Ran 2522`, `OK (skipped=17)`, exit 0 (`70_LOGS/v1127b2_full_clean.txt`, SHA-256 `8E152F469D86591A3D05AA369671BB6CA4C7795B651D716CC33242B1F135F7ED`).

- `<TESTS_N>` = **2522**, the real run's total at the audited commit; nothing in `40_TESTS` changes after it.
- D4 compares its `Ran N` with the tag's `Tests: N` exactly (`jarvis-deploy-lib.ps1:119`, CONFIRMED by code read), so a wrong count stops D4 before install.
- **Stop:** any later change in `20_SRC`, `30_SCRIPTS` or `40_TESTS`.


## Step 2: audit

Done: Codex audited `384cdd4` from the build handoff and wrote `<AUDIT_FILE>` (`60_AUDIT/AUDIT_20261125_v1127.md`, READY, one LOW, not blocking). The parser in `30_SCRIPTS/jarvis_release.py` needs:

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
git tag -a v1.1.27 $c `
  -m "JARVIS v1.1.27" `
  -m "<one-paragraph summary: subscription AI lanes (claude -p, codex exec; caps 0 until CJ sets them), keep_alive follows the host, older-draft refusal, spam skip-already-labelled, schedule-fits-cap, built-in search routing. Known defects accepted by CJ: list them.>" `
  -m "Clean-copy regression: <TESTS_N> run, <skipped> skipped, no failures or errors." `
  -m "Audit: <AUDIT_FILE>" `
  -m "Tests: <TESTS_N>"
git cat-file -t v1.1.27
git cat-file -p v1.1.27
python -I -B $tool qualify --repo $repo --tag v1.1.27
git push origin refs/tags/v1.1.27
```

(`$tool` and `$repo` come from step 7. Run the tag block only after the step 7 tools clone exists, or use the T: copy of `jarvis_release.py` for `qualify` as v1.1.26 did; say which in the log.) **Expected:** rev-parse prints the SHA; merge-base exit 0; diff prints nothing; cat-file exit 0 and `tag`; `qualify` prints one JSON line; push reports `[new tag]`.

- **Who:** CJ authorizes; the release owner runs it.
- **Stop:** any other result. If `qualify` refuses, do not push. Never `--force`. A wrong unpushed tag goes to CJ.
- **Send back:** the console output and `git rev-parse v1.1.27` (`<TAG_OBJECT>`).

## Step 5: remote qualification

```powershell
python -I -B $tool qualify --repo $repo --tag v1.1.27 --remote-check
$LASTEXITCODE
```

**Expected:** exit 0 and one JSON line with the tag, `<TAG_COMMIT>`, `<SOURCE_SHA>`, `<AUDIT_FILE>` and `<TESTS_N>`. **Stop:** any `REFUSED:` line. Save as `70_LOGS/v1127_qualify_remote.txt`.

## Step 6: identity

```powershell
git rev-parse v1.1.27 "v1.1.27^{commit}" "v1.1.27^{tree}"
$r = Join-Path $env:TEMP ('jx-v1127-id-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
New-Item -ItemType Directory $r | Out-Null
python -I -B $tool stage --repo $repo --tag v1.1.27 --root $r
python -I -B $tool verify --dir "$r\releases\.staging-v1.1.27"
(Get-FileHash "$r\releases\.staging-v1.1.27\MANIFEST.json" -Algorithm SHA256).Hash
Get-ChildItem $r -Recurse -Force -Attributes ReparsePoint | Select-Object FullName
```

**Expected:** `STAGED`, `VERIFIED`, the hash (`<MANIFEST_SHA256>`), empty reparse list. Read the file count and the service pins from the staged `registry.json` and record them. **Do not delete the folder until the values are saved**; delete only if the reparse list is empty, otherwise report. Save as `70_LOGS/v1127_identity.txt`.

## Step 7: tools clone and preflight

**Prerequisite:** `10_DOCS/RECOVERY_TOOLS_PREFLIGHT_v1127.ps1` and `10_DOCS/RELEASE_v1127_STEP10.ps1`, written 2026-11-25 from the v1126 files: trees `30_SCRIPTS` = `bfc1df48b639a3750cbbe00d90ceafc65ab91256` (unchanged), `20_SRC` = `1fdbc1ea7ab605d296ba42d107a38f90de5d25da` at `384cdd45bf9a8f2137b5447ae908ec9bcd0cc27c` (CONFIRMED by `git rev-parse`, 2026-11-25); only the `20_SRC` pin changes, the recovery-tool blob pins do not. Preflight blob: the value of `$preBlob` in the STEP10 script. Tools pin: `384cdd4` until the tag, then one docs-only re-pin to the tag commit `<TAG_COMMIT>` (STEP10 requires `$pin` = the tag's commit). As before, the preflight is run from `$repo`, never from `$clone`, in every `-Mode Check`.

Run the launch check (P-08 step 0: a Windows PowerShell window with PowerShell 7 module paths first cannot find `Get-FileHash`), then:

```powershell
$repo = 'T:\010_AITOOLS\JARVIS-ENGINE'
$pin  = '20124de670a0bc7e5dcf1cf9ffe94e549a7c9124'   # the tag commit, <TAG_COMMIT> (re-pin 3e24456)
(Get-Volume -DriveLetter T).FileSystemLabel
git -C $repo hash-object 10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1127.ps1
$out = powershell -NoProfile -ExecutionPolicy Bypass -File "$repo\10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1127.ps1" -Mode Clone -Commit $pin
$out; $LASTEXITCODE
$base = @($out)[-1]; $clone = "$base\repo"; $tool = "$clone\30_SCRIPTS\jarvis_release.py"; $post = "$clone\10_DOCS\P03_POST_CHECKS.py"
```

**Expected:** the label `AITOOLS`, the pinned blob, the folder as the last line, exit 0. **Stop:** any `PREFLIGHT STOP:` or other exit. Before steps 8 and 10, clear and scan T: with `10_DOCS/RECOVERY_CLEAR_T_CACHES.ps1` then `-Mode ScanT`; re-read its pinned blob at the final source SHA (UNVERIFIED that it is unchanged).

`INSTALLED_STATE_CHECK_1-6.py` and `P03_POST_CHECKS.py` are unchanged since `23b42dc` (CONFIRMED, blobs at `384cdd4` equal `23b42dc`'s, 2026-11-25); they ran at v1.1.26's step 11 on schema 46. Read them at the tag commit before use.

## Step 8: dry run, target, rollback target, backup, key

**8a. Dry run.** Clear and scan first. Dry run is the default.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.1.27 *> T:\010_AITOOLS\JARVIS-ENGINE\70_LOGS\v1127_dry_run.txt
$LASTEXITCODE
```

**Never add `-Apply` here.** **Expected:** `[OK]` preflight lines, `v1.1.27 qualifies (Tests: <TESTS_N>; <AUDIT_FILE>)`, `Found: current release <ROLLBACK_TARGET>`, an upgrade plan, `DRY RUN: nothing was changed`. **Stop:** exit 1 or 2, any `[STOP]`, `STOPPED:` or `INSTALL REFUSED:`, or a current release that is not what step 8b records.

**8b. Target and rollback target (live read, decides the rollback target).** Under D134 the builder runs the reads read-only (they read `C:\Jarvis`). Record `nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv`, `ollama ps` / `ollama list` (names and digests), and OLLAMA_NUM_PARALLEL / OLLAMA_KEEP_ALIVE (expected 1 and 24h, recorded, not changed) in `70_LOGS/v1127_step8b_gpu.txt`. Also record that `C:\Jarvis\releases\.staging-v1.1.23` and `C:\Jarvis\releases\v1.1.27` exist or not (the first is left untouched; the second must be absent).

```powershell
python -I -B $tool current --root C:\Jarvis
python -I -B $tool previous --root C:\Jarvis
python -I -B $tool verify --dir C:\Jarvis\current
Get-Content C:\Jarvis\current\RELEASE.json -Raw
(Get-FileHash C:\Jarvis\current\MANIFEST.json -Algorithm SHA256).Hash
Get-Content C:\Jarvis\releases\history.json -Raw
python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py" > 70_LOGS\v1127_preinstall_state.txt 2>&1
python -I -B $post >> 70_LOGS\v1127_preinstall_state.txt 2>&1
python -I -B $tool schema --file C:\Jarvis\home\data\jarvis.db
```

**Expected:** `current` prints the tag the dry run found. `<ROLLBACK_TARGET>` is **the tag and commit in `RELEASE.json` as read here**, and goes into the request from this read, not from this document. Today's expectation is `v1.1.26` / `23b42dc577ab6946f1e90e7a061e9088f2d1f72f`; if the read says anything else, **stop and tell CJ** before going on. `verify` prints `VERIFIED`; `schema` prints `ok <installed schema>` (expected `ok 46`). Record the target's manifest SHA-256. **Stop:** any mismatch between `current`, `RELEASE.json` and the dry run, or an unexplained `"current"` field (check item 7).

**8c. MANDATORY: take the backup, then prove it restores.** No install without both parts.

1. **Make a fresh encrypted backup now**, after the last change to live data you care about, with Jarvis running normally: CJ runs `C:\Jarvis\bin\jarvis.cmd backup-now` (`jarvis backup-now`, "one encrypted backup now (D30), exactly as the nightly job does"; invocation UNVERIFIED for this release). It writes `C:\JarvisBackup\jarvis-backup-<date>-<time>.jvbk`. Confirm the new file's name and time:

```powershell
Get-ChildItem C:\JarvisBackup -Filter 'jarvis-backup-*.jvbk' | Sort-Object Name | Select-Object -Last 3 Name, Length, LastWriteTime
```

2. **Test-restore that exact file into a scratch folder.** CJ runs the BACKUP_TESTRESTORE pattern (it needs the recovery key, so agents never run it):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\10_DOCS\BACKUP_TESTRESTORE_v1127_AUTO.ps1 -File C:\JarvisBackup\<the file from part 1>
```

   It checks the backup's tag before writing anything, decrypts into a new scratch folder, checks every SHA-256 in the bundle, runs `schema` on the database copy, deletes the plain copy, and checks the `.jvbk` is unchanged. It never touches live data. It ends `RESTORE TEST PASSED` (exit 0) or `FAILED` / `REFUSED` (exit 1). Under D134 the builder runs `BACKUP_TESTRESTORE_v1127_AUTO.ps1` (the v1126 AUTO script used at the v1.1.26 install, from the v1.1.22 one audited READY with v1.1.22, with tag, pin and names changed only). Its self-test `BACKUP_TESTRESTORE_v1127_AUTO_SELFTEST.ps1` runs on synthetic backups first.

3. **Expected:** `RESTORE TEST PASSED`, the restored database `ok 46` (equal to step 8b's live read), and the same file name as in part 1. **Stop:** anything else. Do not install on an untested backup.

4. The matched `jarvis_<time>_pre-v1.1.27.db` that Apply makes at step D7 is the file the rollback restores. It cannot exist yet; step 11 checks it. Its schema must read `ok 46`.

**8d. Recovery key: CJ only.** Confirm the password-manager entry exists without revealing it. Run `C:\Jarvis\bin\jarvis.cmd doctor` and read `the backup key is stored` and `last good backup`. **Send back only:** entry present yes/no, key stored yes/no, last good backup date. **Stop:** either is no. (The restore test in 8c already proves the key opens the file; this checks the entry is where CJ expects.)

## Step 9: signed request and playbooks

Under D134 there is no manual signature: the request below and the two playbooks (`RECOVERY_PLAYBOOK_P10_ROLLBACK_v1127.md`, `RECOVERY_PLAYBOOK_P11_FAILED_APPLY_v1127.md`) are filled from real reads and their signature lines read "Approved under D134 (CJ standing approval via chat 2026-11-25: D117/D123/D125/D127/D130 terms carried to the v1.1.27 install; no manual signature)". `SIGN_v1127.ps1` does not exist and is not needed. P-10 section 0 states what a rollback does for this release (code-only expected).

## Step 10: final check, then Apply

Run from CJ's own non-elevated PowerShell on the local PC, in the step 7 window. Run clear and scan, `-Mode Check -Base $base -Commit $pin`, `qualify --remote-check`, `current` (must equal `<ROLLBACK_TARGET>`), `verify` on it, the 8c backup file still present and unchanged, and `Test-Path C:\Jarvis\releases\v1.1.27` (must be False). `10_DOCS/RELEASE_v1127_STEP10.ps1` (written 2026-11-25 from the v1126 script, tag, pins, target and names changed only; every check kept) scripts them; the v1126 script pins the v1.1.26 tag and would refuse. Apply is:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.1.27 -Apply
$LASTEXITCODE
```

Do not add `-ExpeditedLocalInstall`, `-ScopedFullDeferral` or `-FrozenCommit`. **Run it once. Do not run it a second time, whatever it prints.**

**Beside the Apply (D134), two separate processes started just before 10b, stopped after it; neither is part of the installer:** (1) a `healthz` poll of the live dashboard every 30 s to `70_LOGS/v1127_d4_healthz_poll.txt` (status, time, heartbeat age); (2) `python -B 40_TESTS\suite_cpu_recorder.py record --out 70_LOGS\v1127_d4_cpu.csv --src 20_SRC --stop-file <file>` from the T: checkout (10 s rows; the D4 window is cut from the CSV by the D4 start/end times in the Apply output) (read-only on `C:\Jarvis\home\data\jarvis.db`, `mode=ro`). Compare against the build run (`v1127b2_suite_cpu.csv`: 0/130 healthz missed, beat max 17.7 s, peak CPU 52.0 %) and the v1.1.26 D4 (`v1126_d4_cpu.csv`: 0/121, 16.0 s, 51.5 %).

- **Read the lines, not the exit code.** Required: `DEPLOYED v1.1.27`, `INSTALLED: YES`, `STARTED: YES`, `HEALTHY: YES`. Exit codes (from v1.1.26, re-read in the changed `jarvis-install-lib.ps1`): 0 all good; 3 means `HEALTHY` was not YES; 4 means the workflow acceptance is pending or not recorded. Health waits up to 420 s.
- **Acceptance prompt:** the installer asks `enter ACCEPTED: <what you verified>`. CJ types it only after exercising the installed workflow. Blank is allowed and leaves the install healthy but incomplete (exit 4).
- **D4** runs the release's own suite; it must print the same total as `<TESTS_N>` and an `OK` line.
- **Stop:** `DEPLOY FAILED (...)`, `INSTALL REFUSED`, `recovery FAILED`, any line not YES. Keep the output, do not retry. A failed Apply uses up v1.1.27 (the release folder blocks a re-run, and tags never move).
- **Which playbook:** `DEPLOY FAILED` at D6, D7 or D8 -> P-11. Install finished but `HEALTHY: NO` or step 11 fails -> P-10. A D9 failure ran the installer's own automatic recovery; neither playbook applies; report. Anything else: stop, take no pre-approved action, report.
- **After the install, new data starts to pile up.** From the first start, every task, send card and memory row Jarvis writes exists only in the v1.1.27 database. The longer v1.1.27 runs, the more a rollback loses. If CJ is going to roll back, earlier is cheaper.

## Step 11: post-release verification

Read-only, tools clone. Save as `70_LOGS/v1127_postinstall_state.txt`.

```powershell
python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py" > 70_LOGS\v1127_postinstall_state.txt 2>&1
python -I -B $tool current --root C:\Jarvis
python -I -B $tool previous --root C:\Jarvis
python -I -B $tool verify --dir C:\Jarvis\current
python -I -B $tool verify --dir C:\Jarvis\releases\<ROLLBACK_TARGET>
$bk = @(Get-ChildItem C:\Jarvis\backups -Filter 'jarvis_*_pre-v1.1.27.db' | Where-Object { $_.Name -match '^jarvis_.+_pre-v1\.1\.27\.db$' })
$bk.Count
python -I -B $tool schema --file $bk[0].FullName
python -I -B $tool schema --file C:\Jarvis\home\data\jarvis.db
```

| Check | Required |
|---|---|
| `current` | `v1.1.27`; `RELEASE.json` tag, commit `<TAG_COMMIT>`, audited `<SOURCE_SHA>`, tests `<TESTS_N>` |
| Manifest | `VERIFIED`; hash equals `<MANIFEST_SHA256>`; service pins match step 6 |
| `previous` | `<ROLLBACK_TARGET>`; it verifies |
| Schema | live `ok 46`; matched backup `ok 46` (the installed schema read at step 8b). |
| Matched backup | exactly one `.db`, its `.manager.zip` beside it |
| 8c backup | the `.jvbk` from step 8c is still present and its file size unchanged |
| Health | `core_start` shows `release=v1.1.27`, task running, `healthz` 200, no failed marks (CJ health-check-after-load rule) |
| Gates | Gmail and Calendar mutation gates still OFF (read from settings, not from this document) |
| `history.json` | exactly one new `switch` entry for `v1.1.27`, plus one `workflow_acceptance` entry when ACCEPTED was typed |
| Private access | enabled flag and port equal the request's recorded values |
| Sends | no email sent by the install or the first run; send cards, if any, are proposals waiting for CJ |
| Spam-filter answer (CJ rule 2026-11-17) | after the spam-filter's first live run, its answer text passes the claims gate: no `Not done:` note on any claim (every labelled/archived/proposed claim backed by the task record) |
| Tree re-verify AFTER the live checks (CJ rule 2026-11-17) | `python -I -B 30_SCRIPTS\jarvis_release.py verify --dir C:\Jarvis\current` prints `VERIFIED`, and a file-level diff of `C:\Jarvis\current\20_SRC` against `MANIFEST.json` shows no extra, missing or changed file (no `.pyc`) |

Under D134, P-10 is pre-authorized only for an unhealthy install or a failed step 11 row; an agent or plan failure in the live checks is not a rollback trigger (acceptance stays pending, a fix plan is written). No ad-hoc fix and no second install.

## Step 11b: v1.1.27 live checks (D134)

Run after step 11 passes, one at a time; check `healthz`, the dashboard and failed marks after each, and save each output
to `70_LOGS/v1127_live_<n>.txt`. No mail text is printed in any log; no send without CJ's click; $0 spend.

| # | Check | Pass |
|---|---|---|
| 1 | Version | `current` and `/api/runtime` read v1.1.27 |
| 2 | `healthz` | 200 |
| 3 | `jarvis doctor` | "nothing wrong" |
| 4 | Gmail auth test (dashboard Gmail `test` action, doctor line) | "Gmail connection test passed"; authorization works |
| 5 | Spam-move switch (Agent console, its API) | OFF, with the ~30-day Gmail Spam purge warning text; not changed (CJ's, D134) |
| 6 | Send card renders | the card API renders for an existing proposal; nothing sent, no click |
| 7 | Live spam filter: the next scheduled spam-filter run (or ONE normal run with the switch OFF) | the run completes; no `tool_error`, no `incomplete_spam_judgement`; counts spam / not_spam / unsure / unjudged, the lane that answered (Groq or local gpt-oss), any blank-then-retry; no mail text in any log |
| 8 | One more scheduled spam-filter run, if 7 is clean | same as 7 |
| 9 | Failed agent tasks since the v1.1.27 build (read-only) | task id, agent, error class recorded; nothing changed |
| 10 | Health at the end | `healthz` 200, no failed marks, tree re-verify `VERIFIED` (no `.pyc`) |


All pass: ACCEPTED for v1.1.27 (D134 terms); the schedules are kept as they are. A real fail: no rollback unless unhealthy, no second Apply; acceptance stays pending and a fix plan is written.

## Step 12: records

Write `50_HANDOFF/HANDOFF_<YYYYMMDD>_v1127_install.md` (changes, evidence, CONFIRMED vs UNVERIFIED, known issues). Update `RESUME.md`, `10_DOCS/RELEASES.md`, commit, push, confirm the push.

---

# CJ release approval request

**Filled 2026-11-25 by the builder from real reads (D134).** Still invalid until CJ confirms the key (step 8d), signs, and step 10 re-checks fresh state. It approves one install of the exact release below, once.

| Field | Value |
|---|---|
| Release class | Full (D92), qualified-tag path |
| Audited commit (final source) | `384cdd45bf9a8f2137b5447ae908ec9bcd0cc27c` |
| Tag, commit, object | `v1.1.27`, `20124de670a0bc7e5dcf1cf9ffe94e549a7c9124`, `8b5e87d11e25f21ea9f056d7eae156d531008321` (`70_LOGS/v1127_tag.txt`; local qualify before push and `--remote-check` exit 0, `v1127_qualify_remote.txt`) |
| Audit | `60_AUDIT/AUDIT_20261125_v1127.md`, verdict READY, one LOW not blocking (Audited HEAD `384cdd45bf9a8f2137b5447ae908ec9bcd0cc27c`; the pre-existing hosted judge disclosure, CJ decides provider policy) |
| Suite | Full on a clean clone of `384cdd4` at NORMAL priority: `Ran 2522 tests`, `OK (skipped=17)`, exit 0 (run b2; run b1 at `76dd665` had one failure, the d118 fixture, fixed at `384cdd4`); log `70_LOGS/v1127b2_full_clean.txt`, SHA-256 `8E152F469D86591A3D05AA369671BB6CA4C7795B651D716CC33242B1F135F7ED`; `<TESTS_N>` = 2522 |
| Manifest SHA-256 / pins | `48F57ECCDE1DA5BE05B83726DCE6654D20B86CB3B226268F4FCD96F1F9146511`, file count `527` / `registry.json` SHA-256 `72E2D5F44C8D7A21B0238BDB1B383DC58877DFD49F7F10613D1E03E5E55B1738` (changed from v1.1.26: registry re-pinned at 76dd665) (`70_LOGS/v1127_identity.txt`) |
| Dry run (step 8a) | exit 0; `v1.1.27 qualifies (Tests: 2522; 60_AUDIT/AUDIT_20261125_v1127.md)`; `Found: current release v1.1.26`; `DRY RUN: nothing was changed` (`70_LOGS/v1127_dry_run.txt`) |
| Target (fresh, step 8b) | `v1.1.26`, `23b42dc577ab6946f1e90e7a061e9088f2d1f72f`, schema ok 46, integrity ok, healthz 200, failed_marks [], doctor nothing wrong (`70_LOGS/v1127_step8b_reads.txt`, `v1127_preinstall_state.txt`, `v1127_step8d_doctor.txt`); GPU Quadro RTX 5000 15360 MiB, driver 621.24, gpt-oss:20b loaded 100% GPU, NUM_PARALLEL 1, KEEP_ALIVE 24h (`v1127_step8b_gpu.txt`) |
| Rollback target (fresh, from `C:\Jarvis\current\RELEASE.json`, step 8b) | `v1.1.26` / `23b42dc577ab6946f1e90e7a061e9088f2d1f72f` (live read) with `VERIFIED` and manifest SHA-256 `200B2C7D9F7D7B88F8A2D8E32B86A8F1A6ABE8B2886494A911B5E50111C298CC` |
| Schema change | none (46 -> 46). A rollback is expected to be code-only: `database: unchanged`, nothing written after install is lost, pause state unchanged. Accepted: Approved under D134 (CJ standing approval via chat 2026-11-25: D117/D123/D125/D127/D130 terms carried to the v1.1.27 install; no manual signature) |
| Mandatory backup (step 8c) | `.jvbk` file `C:\JarvisBackup\jarvis-backup-20261125-131149.jvbk` (3194520 bytes, SHA-256 `6FE3F0914A8DBE6CF6B1A6BB5695D729BF2E61F85A81A20D828D54994D69B8C7`), test restore `RESTORE TEST PASSED`: yes (AUTO, self-test 7/7; 170 file hashes match), restored schema `ok 46` (`70_LOGS/v1127_backup_testrestore.txt`, `v1127_backup_testrestore_selftest.txt`, `v1127_backup_now.txt`) |
| Accepted defects and WATCH LIST | Audit LOW 1 (`AUDIT_20261125_v1127.md`): when Groq is not capped the spam judge sends message id, sender, subject, a 200-character snippet and category labels to the hosted provider (pre-existing D106 policy, not widened in v1.1.27; CJ decides provider policy, D133 proposal). Carried from v1.1.26 (audit r2): `task_step.evidence` and the run report keep read-message headers (v1.1.20 design); 4 legacy live rows hold sender/subject (scrub is CJ's, not done). The spam-move switch stays OFF (CJ's, D134); real Gmail SPAM+INBOX move/undo, real 404 after purge and the send click are UNVERIFIED. The planner's gpt-oss calls keep default reasoning (inbox-watcher `empty_thinking`, alert 18; CJ decides). The judge fixes are UNVERIFIED on live mail until step 11b. One missed live healthz in the round-a suite (cause UNVERIFIED). v1.1.23 audit LOW 1. The CPU recorder is not part of D4 (runs beside it). Open WATCH LIST items (RESUME) stay on watch. |
| Gmail and Calendar mutation gates | OFF before install, 2026-11-25: not stored settings; `_gmail_mutations_enabled` and `_calendar_mutations_enabled` are only read with a False default and never assigned in `20_SRC` at `20124de` (`git grep`, `70_LOGS/v1127_step8d_doctor.txt`); must be OFF after |
| Private access (enabled, port) | off, 8766 (`70_LOGS/v1127_preinstall_state.txt`) |
| Recovery | P-10 blob `b594a9f37914b9cf15e20ece9c3802b33619e967` (SHA-256 `74F8917DBEF47243EBCCDD3D356E3D92E6C624427CB1B69FA4030001120847DA`), P-11 blob `3d25328dee7ab8fb86281013f0683d4d7784d610` (SHA-256 `78F529B104665604F689DE6384FD64579DEE058BEDCE7E1CC740205E1CC793E4`); tools preflight blob `620d667b0e342227ac3d12787a075d874039c000`; key present: `jarvis doctor` says the backup key is stored and the 8c AUTO test-restore opened the backup with it (`70_LOGS/v1127_step8d_doctor.txt`); password-manager entry: CJ only, not checked | 
| Expiry | Single use. Void on Apply start, end of the signing day, or any change to the tag, manifest, state above, backup, or either playbook. |

Approved under D134 (CJ standing approval via chat 2026-11-25: D117/D123/D125/D127/D130 terms carried to the v1.1.27 install; no manual signature).   Date and time: 2026-11-25 (filled by the builder)   Text approved: request blob c57f19df87ac8d0e160f598c6c065b7ecf5af616, SHA-256 033BC041DC233E1FCCC4B4672D2AAC1840D32BD1B8C967A5640A6CA73345A566; P-10 blob b594a9f37914b9cf15e20ece9c3802b33619e967, SHA-256 74F8917DBEF47243EBCCDD3D356E3D92E6C624427CB1B69FA4030001120847DA; P-11 blob 3d25328dee7ab8fb86281013f0683d4d7784d610, SHA-256 78F529B104665604F689DE6384FD64579DEE058BEDCE7E1CC740205E1CC793E4.
