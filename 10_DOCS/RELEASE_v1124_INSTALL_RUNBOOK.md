# v1.1.24 install runbook and approval request

**PREPARED ONLY. Nothing here has been run, and nothing here authorizes a tag or an install.**

DRAFT. Written 2026-11-20 by Claude Code (builder), docs-only, from the v1.1.23 draft runbook (1aac7f5), for CJ to read. v1.1.23 was tagged but never installed (its one Apply stopped at D4, 2026-11-20); v1.1.24 carries every v1.1.23 change plus the browser-test renderer fix (D124). Standing approval: **D125** (CJ via chat 2026-11-20 23:12 EST: D117/D123 terms and hard lines carried to the v1.1.24 install). Release class is **Full** (D92, `10_DOCS/EXPEDITED_LOCAL_RELEASE_POLICY.md`): the qualified-tag path. Do not pass `-ExpeditedLocalInstall`.

Labels: **CONFIRMED** (seen), **UNVERIFIED** (read in code or docs, not run), **HYPOTHESIS**. Every value written as `⟨FILL AT RELEASE⟩` is not known yet. It is filled from a real read at the step named next to it, never guessed.

## What is different from v1.1.22 (the live release), in plain words

1. **The database does not change: schema 46 to 46 (v1.1.24 adds no migration).** `git diff e3ca75b de321a7 -- 20_SRC/jarvis_engine/db.py` is empty (CONFIRMED 2026-11-20). A rollback to v1.1.22 is expected to be code-only (`database: unchanged`, data kept; P-10 section 0, `jarvis-deploy-lib.ps1:325-351`, code read CONFIRMED, real install UNVERIFIED).
2. **The product code is v1.1.23's.** `git diff e893129 de321a7 -- 20_SRC 30_SCRIPTS` is empty (CONFIRMED 2026-11-20; also in both v1.1.24 audits). Over v1.1.22 that brings the subscription AI lanes (caps 0), the local model manager and switch (D122), keep_alive following the host, and the v1.1.23 fixes 2b-2g (see check item 5).
3. **Only the tests changed over v1.1.23** (`40_TESTS`, 10 files): browser tests draw on the real GPU (one renderer selection per process, up to two probes: D3D11, then SwiftShader only when no hardware GPU is visible; `JARVIS_TEST_RENDERER` auto|gpu|cpu), and the per-process CPU recorder `40_TESTS/suite_cpu_recorder.py` (D124, `--live-db` from D124-A1). D4 runs **2402** tests.
4. **The pre-install database backup is mandatory.** It is taken before the install and it is test-restored, not just present (step 8c). If it cannot be made and checked, there is no install.
5. **Full suite.** One clean Full suite ran on `adc54f9` (2401 OK, skipped 17, recorder on; `70_LOGS/v1124_full_clean.txt`, SHA-256 D1FC54C0...FAFA, build handoff). The audit LOW fixes at `de321a7` added one recorder test (2402) and were run as the audit's focused set only (131 OK, twice: builder and Codex r2), by CJ's instruction (D124-A1: "no full suite (install D4 runs it)"). **The install's own D4 is the full run at `de321a7`.**
6. **The rollback target is read from the live machine at install time.** The expected answer is v1.1.22 (v1.1.23 never switched in), but this document does not decide it. The read does (step 8b).
7. **The install scripts did NOT change after v1.1.22.** `git diff --name-only e3ca75b de321a7 -- 30_SCRIPTS` lists only builder tools (`v1123_lane_smoke.py`, `v1123_search_probe.py`, `v1123_model_bench.py`, a model parameter in `v1121_planner_capture.py` / `v1122_spam_precision.py`); `install-jarvis.ps1`, `jarvis-install-lib.ps1`, `jarvis-deploy-lib.ps1`, `rollback-jarvis.ps1`, `jarvis_release.py` and `manager-recovery.py` are unchanged (CONFIRMED 2026-11-20). The trees equal v1.1.23's, so the v1.1.24 preflight is a comment-only copy of the v1123 preflight with the same pins.
8. **Beside the Apply (D125):** `40_TESTS/suite_cpu_recorder.py record` runs as a separate process writing `70_LOGS/v1124_d4_cpu.csv`, and `healthz` is polled every 30 s during D4. Neither touches the installer.

## Facts and placeholders

| Item | Value | Label |
|---|---|---|
| Proposed version | `v1.1.24` (D124/D125) | CONFIRMED 2026-11-20 |
| Last installed tag | `v1.1.22`, tag commit `e3ca75b72955b3b8d0250ce5500651b88b6f088d`, tag object `a1ecdd1f7568cfb2372481c5303e423b1105c4df` (`git rev-parse`, 2026-11-20). `v1.1.23` exists (object `e71c96e`, commit `e893129`), never installed, never moved. | CONFIRMED 2026-11-20 |
| `<SOURCE_SHA>` (final source) | `de321a72827a77016943fd4ed55762bf19ec29f9`: `jarvis_release.audit_facts()` on the r2 audit = `('READY', 'de321a72827a77016943fd4ed55762bf19ec29f9')`; no change in `20_SRC`, `30_SCRIPTS` or `40_TESTS` after it (`git diff --stat de321a7 HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` empty) | CONFIRMED 2026-11-20 |
| `<AUDIT_FILE>` | `60_AUDIT/AUDIT_20261120_v1124_r2.md` (Codex, commit `5c8e03c`, blob `0a6ea857`), verdict READY, no findings. The first audit `AUDIT_20261120_v1124.md` (READY at `adc54f9`, 3 LOW) is the one r2 re-checked. | CONFIRMED 2026-11-20 |
| `<TESTS_N>`, `<FULL_RESULT>` | `2402`: unittest discovery count on a clean clone of `de321a7` with D4's `-s`/`-t` (`70_LOGS/v1124_test_count.txt`; the same count on `adc54f9` gives 2401, its real full run's total). Last full result: `adc54f9` `Ran 2401`, `OK (skipped=17)`. D4 at `de321a7` = the full result for this commit. | CONFIRMED (count); full at de321a7 UNVERIFIED until D4 |
| `<TAG_COMMIT>`, `<TAG_OBJECT>`, `<MANIFEST_SHA256>` | `2c2b4e07b4209c6652c3179630d5c2c241fe7238`, `54d649038fdf533853ec2fd21d38e665699a0f01`, `F1964B6651DE60B9D0CCCF30717CEF2CBEF82740D86E736308F000B97CE720BE` (`70_LOGS/v1124_tag.txt`, `v1124_identity.txt`) | CONFIRMED 2026-11-20 |
| `<ROLLBACK_TARGET>` | Whatever `C:\Jarvis\current\RELEASE.json` says is installed **at install time**. Expected: `v1.1.22` / `e3ca75b72955b3b8d0250ce5500651b88b6f088d`. **Verified at step 8b; the live read wins over this table.** | UNVERIFIED |
| Schema | Installed is expected to be **46** (read at step 8b). The candidate is also **46** (item 1). | UNVERIFIED until step 8b and step 11 |
| Gmail and Calendar mutation gates | OFF. Install must not change them. | Check at step 12 |
| Service pins | Read from the staged `registry.json` at step 6 (`20_SRC` equals v1.1.23's, so expected equal to v1.1.23's step-6 values `777F8B2A...7655`, 518 files; the read decides). | Step 6 |
| Staging folders | `C:\Jarvis\releases\.staging-v1.1.23` and `C:\Jarvis\scratch\u4-v1.1.23-20261120-081116` are left untouched (D125). The v1.1.24 Apply stages to `.staging-v1.1.24`. | Step 8b |

## Pre-install check items (carry into step 8; do not explain away)

1. **Schema 46 to 46 means a code-only rollback is expected.** Rollback to `<ROLLBACK_TARGET>` after v1.1.24 has started is expected to switch code only (`database: unchanged`): nothing written after install is lost and the pause state is unchanged (P-10 section 0). A `database: restored` result is unexpected: stop and report. Under D125, P-10 is pre-authorized only for an unhealthy install or a failed step 11.
2. **Which backup does a rollback use?** The matched `jarvis_<time>_pre-v1.1.24.db` that Apply makes at step D7 (it stops Jarvis first, so it is consistent). The encrypted `.jvbk` from step 8c is the independent second copy, proven restorable. Both are needed; neither replaces the other.
3. **The install scripts did not change since v1.1.22, and the trees equal v1.1.23's** (item 7), so the v1.1.24 recovery-tools preflight carries the v1123 pins. `RECOVERY_TOOLS_PREFLIGHT_v1124.ps1` (comment lines only differ from the v1123 file audited with v1.1.23), `RELEASE_v1124_STEP10.ps1` and `BACKUP_TESTRESTORE_v1124_AUTO.ps1` (tag, pins and names changed only) were written 2026-11-20 under D125. Check: `git diff --no-index` of each against its v1123 file shows only those lines.
4. **Rollback tools unchanged.** `30_SCRIPTS/rollback-jarvis.ps1`, `jarvis-deploy-lib.ps1`, `jarvis_release.py` and `manager-recovery.py` have the same blobs at `de321a7` as at `e3ca75b` (58920df7, 107ed35c, 35a5616f, 280d1bb9; CONFIRMED 2026-11-20). Re-check at the tag commit.
5. **Outbound behavior new over v1.1.22 (from v1.1.23, D121):** two subscription AI lanes, `claude -p` (CJ's Claude subscription) and `codex exec` (CJ's ChatGPT sign-in), started only by the wrapper through one job-object runner (`subscription_lanes.run_cli`), behind the central permission check (`model_lane`). Each serves nothing until its runtime daily cap is above 0 (default 0; `jarvis brain claude-cap N` / `codex-cap N`). Never for mail-tainted content (unknown counts as tainted), query privacy by origin (D100r1), every CLI tool off, empty temporary folder, the subscription sign-in checked before each call (an API key is refused), hard timeout and cancel end the whole process tree, and after a lane fails the chain never falls to an API-key provider. The built-in SearXNG is asked with `engines=` (bing left out). Jarvis's chat no longer sends a 30 min keep-alive (the host's OLLAMA_KEEP_ALIVE applies). **Local model manager (D122):** CJ alone adds a model by name, removes it, re-approves a changed digest and switches the model for chat and the agents' local lane; a missing or changed model falls back to qwen3:8b. **D125:** the default becomes qwen3:14b at install through the manager's documented path. Record the two caps (expected 0) and the model list with digests in the request.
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
| 7 | Tools clone with a v1.1.24 preflight | Builder |
| 8 | Dry run, target, rollback target, **mandatory backup and test restore**, recovery key | CJ authorizes; builder runs; CJ for key |
| 9 | Signed request, playbooks signed | CJ |
| 10 | Final check, then Apply | CJ |
| 11 | Post-release verification | CJ authorizes; builder runs |
| 12 | Handoff, RESUME, RELEASES | Builder |

## Step 1: freeze and the Full suite (done; D4 is the full run at the final source)

Done before this runbook (CONFIRMED, build handoff `50_HANDOFF/HANDOFF_20261120_v1124_build.md`): one clean Full suite on a fresh clone of `adc54f9` at NORMAL priority, run alone, recorder on: `Ran 2401`, `OK (skipped=17)`, exit 0 (`70_LOGS/v1124_full_clean.txt`, SHA-256 `D1FC54C0E9B5DD0E9EADFFF40D2A9E948D1DEFB1C6422A32C3F805E9EE70FAFA`). The audit LOW fixes (`adc54f9..de321a7`) changed four `40_TESTS` files and added one test; CJ ruled no full suite for them (D124-A1); the focused set ran 131 OK (builder, and Codex r2 in a clean worktree).

- `<TESTS_N>` = **2402**, from unittest discovery on a clean clone of `de321a7` with D4's own `-s`/`-t` (`70_LOGS/v1124_count_tests.ps1`, `v1124_test_count.txt`; the same method on `adc54f9` gives 2401 = its real run). No test is run to count.
- D4 compares its `Ran N` with the tag's `Tests: N` exactly (`jarvis-deploy-lib.ps1:119`, CONFIRMED by code read), so a wrong count stops D4 before install.
- **Stop:** any later change in `20_SRC`, `30_SCRIPTS` or `40_TESTS`.

## Step 2: audit

Codex audits the range from the v1.1.22 tag commit `e3ca75b` to `<SOURCE_SHA>` and the full-suite log (prompt: `C:\Users\cdreh\_investigations\V1120_S4\CODEX_AUDIT_PROMPT_v1124.md`), and writes `<AUDIT_FILE>`. The parser in `30_SCRIPTS/jarvis_release.py` needs:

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
git tag -a v1.1.24 $c `
  -m "JARVIS v1.1.24" `
  -m "<one-paragraph summary: subscription AI lanes (claude -p, codex exec; caps 0 until CJ sets them), keep_alive follows the host, older-draft refusal, spam skip-already-labelled, schedule-fits-cap, built-in search routing. Known defects accepted by CJ: list them.>" `
  -m "Clean-copy regression: <TESTS_N> run, <skipped> skipped, no failures or errors." `
  -m "Audit: <AUDIT_FILE>" `
  -m "Tests: <TESTS_N>"
git cat-file -t v1.1.24
git cat-file -p v1.1.24
python -I -B $tool qualify --repo $repo --tag v1.1.24
git push origin refs/tags/v1.1.24
```

(`$tool` and `$repo` come from step 7. Run the tag block only after the step 7 tools clone exists, or use the T: copy of `jarvis_release.py` for `qualify` as v1.1.22 did; say which in the log.) **Expected:** rev-parse prints the SHA; merge-base exit 0; diff prints nothing; cat-file exit 0 and `tag`; `qualify` prints one JSON line; push reports `[new tag]`.

- **Who:** CJ authorizes; the release owner runs it.
- **Stop:** any other result. If `qualify` refuses, do not push. Never `--force`. A wrong unpushed tag goes to CJ.
- **Send back:** the console output and `git rev-parse v1.1.24` (`<TAG_OBJECT>`).

## Step 5: remote qualification

```powershell
python -I -B $tool qualify --repo $repo --tag v1.1.24 --remote-check
$LASTEXITCODE
```

**Expected:** exit 0 and one JSON line with the tag, `<TAG_COMMIT>`, `<SOURCE_SHA>`, `<AUDIT_FILE>` and `<TESTS_N>`. **Stop:** any `REFUSED:` line. Save as `70_LOGS/v1124_qualify_remote.txt`.

## Step 6: identity

```powershell
git rev-parse v1.1.24 "v1.1.24^{commit}" "v1.1.24^{tree}"
$r = Join-Path $env:TEMP ('jx-v1124-id-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
New-Item -ItemType Directory $r | Out-Null
python -I -B $tool stage --repo $repo --tag v1.1.24 --root $r
python -I -B $tool verify --dir "$r\releases\.staging-v1.1.23"
(Get-FileHash "$r\releases\.staging-v1.1.23\MANIFEST.json" -Algorithm SHA256).Hash
Get-ChildItem $r -Recurse -Force -Attributes ReparsePoint | Select-Object FullName
```

**Expected:** `STAGED`, `VERIFIED`, the hash (`<MANIFEST_SHA256>`), empty reparse list. Read the file count and the service pins from the staged `registry.json` and record them. **Do not delete the folder until the values are saved**; delete only if the reparse list is empty, otherwise report. Save as `70_LOGS/v1124_identity.txt`.

## Step 7: tools clone and preflight

**Prerequisite:** `10_DOCS/RECOVERY_TOOLS_PREFLIGHT_v1124.ps1` and `10_DOCS/RELEASE_v1124_STEP10.ps1`, written 2026-11-20 from the v1123 files: trees `30_SCRIPTS` = `92046d7cd3fa04bd289e03c5c01e210a4bc9f392`, `20_SRC` = `748fb14bf89f18bbd03c74dab1f2c58864e3d4bf` at `de321a72827a77016943fd4ed55762bf19ec29f9`, the same as at v1.1.23's `e893129` (CONFIRMED by `git rev-parse`, 2026-11-20), so the pins are unchanged and only comment lines differ in the preflight. Preflight blob: the value of `$preBlob` in the STEP10 script. Tools pin: `de321a7` until the tag, then one docs-only re-pin to the tag commit `<TAG_COMMIT>` (STEP10 requires `$pin` = the tag's commit). As before, the preflight is run from `$repo`, never from `$clone`, in every `-Mode Check`.

Run the launch check (P-08 step 0: a Windows PowerShell window with PowerShell 7 module paths first cannot find `Get-FileHash`), then:

```powershell
$repo = 'T:\010_AITOOLS\JARVIS-ENGINE'
$pin  = '2c2b4e07b4209c6652c3179630d5c2c241fe7238'   # the tag commit, <TAG_COMMIT> (re-pin 79c0d2d)
(Get-Volume -DriveLetter T).FileSystemLabel
git -C $repo hash-object 10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1124.ps1
$out = powershell -NoProfile -ExecutionPolicy Bypass -File "$repo\10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1124.ps1" -Mode Clone -Commit $pin
$out; $LASTEXITCODE
$base = @($out)[-1]; $clone = "$base\repo"; $tool = "$clone\30_SCRIPTS\jarvis_release.py"; $post = "$clone\10_DOCS\P03_POST_CHECKS.py"
```

**Expected:** the label `AITOOLS`, the pinned blob, the folder as the last line, exit 0. **Stop:** any `PREFLIGHT STOP:` or other exit. Before steps 8 and 10, clear and scan T: with `10_DOCS/RECOVERY_CLEAR_T_CACHES.ps1` then `-Mode ScanT`; re-read its pinned blob at the final source SHA (UNVERIFIED that it is unchanged).

`INSTALLED_STATE_CHECK_1-6.py` and `P03_POST_CHECKS.py` are unchanged since `e3ca75b` (CONFIRMED, blobs at `de321a7` equal `e3ca75b`'s, 2026-11-20); they ran at v1.1.22's step 11 on schema 46. Read them at the tag commit before use.

## Step 8: dry run, target, rollback target, backup, key

**8a. Dry run.** Clear and scan first. Dry run is the default.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.1.24 *> T:\010_AITOOLS\JARVIS-ENGINE\70_LOGS\v1124_dry_run.txt
$LASTEXITCODE
```

**Never add `-Apply` here.** **Expected:** `[OK]` preflight lines, `v1.1.24 qualifies (Tests: <TESTS_N>; <AUDIT_FILE>)`, `Found: current release <ROLLBACK_TARGET>`, an upgrade plan, `DRY RUN: nothing was changed`. **Stop:** exit 1 or 2, any `[STOP]`, `STOPPED:` or `INSTALL REFUSED:`, or a current release that is not what step 8b records.

**8b. Target and rollback target (live read, decides the rollback target).** Under D125 the builder runs the reads read-only (they read `C:\Jarvis`). Record `nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv`, `ollama ps` / `ollama list` (names and digests), and OLLAMA_NUM_PARALLEL / OLLAMA_KEEP_ALIVE (expected 1 and 24h, recorded, not changed) in `70_LOGS/v1124_step8b_gpu.txt`. Also record that `C:\Jarvis\releases\.staging-v1.1.23` and `C:\Jarvis\releases\v1.1.24` exist or not (the first is left untouched; the second must be absent).

```powershell
python -I -B $tool current --root C:\Jarvis
python -I -B $tool previous --root C:\Jarvis
python -I -B $tool verify --dir C:\Jarvis\current
Get-Content C:\Jarvis\current\RELEASE.json -Raw
(Get-FileHash C:\Jarvis\current\MANIFEST.json -Algorithm SHA256).Hash
Get-Content C:\Jarvis\releases\history.json -Raw
python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py" > 70_LOGS\v1124_preinstall_state.txt 2>&1
python -I -B $post >> 70_LOGS\v1124_preinstall_state.txt 2>&1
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
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\10_DOCS\BACKUP_TESTRESTORE_v1124_AUTO.ps1 -File C:\JarvisBackup\<the file from part 1>
```

   It checks the backup's tag before writing anything, decrypts into a new scratch folder, checks every SHA-256 in the bundle, runs `schema` on the database copy, deletes the plain copy, and checks the `.jvbk` is unchanged. It never touches live data. It ends `RESTORE TEST PASSED` (exit 0) or `FAILED` / `REFUSED` (exit 1). Under D125 the builder runs `BACKUP_TESTRESTORE_v1124_AUTO.ps1` (the v1123 AUTO script, itself the v1.1.22 one audited READY with v1.1.22, with tag, pin and names changed only). Its self-test `BACKUP_TESTRESTORE_v1124_AUTO_SELFTEST.ps1` runs on synthetic backups first.

3. **Expected:** `RESTORE TEST PASSED`, the restored database `ok 46` (equal to step 8b's live read), and the same file name as in part 1. **Stop:** anything else. Do not install on an untested backup.

4. The matched `jarvis_<time>_pre-v1.1.24.db` that Apply makes at step D7 is the file the rollback restores. It cannot exist yet; step 11 checks it. Its schema must read `ok 46`.

**8d. Recovery key: CJ only.** Confirm the password-manager entry exists without revealing it. Run `C:\Jarvis\bin\jarvis.cmd doctor` and read `the backup key is stored` and `last good backup`. **Send back only:** entry present yes/no, key stored yes/no, last good backup date. **Stop:** either is no. (The restore test in 8c already proves the key opens the file; this checks the entry is where CJ expects.)

## Step 9: signed request and playbooks

Under D125 there is no manual signature: the request below and the two playbooks (`RECOVERY_PLAYBOOK_P10_ROLLBACK_v1124.md`, `RECOVERY_PLAYBOOK_P11_FAILED_APPLY_v1124.md`) are filled from real reads and their signature lines read "Approved under D125 (CJ standing approval via chat 2026-11-20 23:12 EST: D117/D123 terms carried to the v1.1.24 install; no manual signature)". `SIGN_v1124.ps1` does not exist and is not needed. P-10 section 0 states what a rollback does for this release (code-only expected).

## Step 10: final check, then Apply

Run from CJ's own non-elevated PowerShell on the local PC, in the step 7 window. Run clear and scan, `-Mode Check -Base $base -Commit $pin`, `qualify --remote-check`, `current` (must equal `<ROLLBACK_TARGET>`), `verify` on it, the 8c backup file still present and unchanged, and `Test-Path C:\Jarvis\releases\v1.1.24` (must be False). `10_DOCS/RELEASE_v1124_STEP10.ps1` (written 2026-11-20 from the v1123 script, tag, pins and names changed only; every check kept) scripts them; the v1123 script pins the v1.1.23 tag and would refuse. Apply is:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.1.24 -Apply
$LASTEXITCODE
```

Do not add `-ExpeditedLocalInstall`, `-ScopedFullDeferral` or `-FrozenCommit`. **Run it once. Do not run it a second time, whatever it prints.**

**Beside the Apply (D125), two separate processes started just before 10b, stopped after it; neither is part of the installer:** (1) a `healthz` poll of the live dashboard every 30 s to `70_LOGS/v1124_d4_healthz_poll.txt` (status, time, heartbeat age); (2) `python -B 40_TESTS\suite_cpu_recorder.py record --out 70_LOGS\v1124_d4_cpu.csv --src 20_SRC --stop-file <file>` from the T: checkout (10 s rows; the D4 window is cut from the CSV by the D4 start/end times in the Apply output) (read-only on `C:\Jarvis\home\data\jarvis.db`, `mode=ro`). Compare against the build run (`v1124_suite_cpu.csv`: 0/124 healthz missed, beat max 15.8 s, peak CPU 50.9 %).

- **Read the lines, not the exit code.** Required: `DEPLOYED v1.1.24`, `INSTALLED: YES`, `STARTED: YES`, `HEALTHY: YES`. Exit codes (from v1.1.22, re-read in the changed `jarvis-install-lib.ps1`): 0 all good; 3 means `HEALTHY` was not YES; 4 means the workflow acceptance is pending or not recorded. Health waits up to 420 s.
- **Acceptance prompt:** the installer asks `enter ACCEPTED: <what you verified>`. CJ types it only after exercising the installed workflow. Blank is allowed and leaves the install healthy but incomplete (exit 4).
- **D4** runs the release's own suite; it must print the same total as `<TESTS_N>` and an `OK` line.
- **Stop:** `DEPLOY FAILED (...)`, `INSTALL REFUSED`, `recovery FAILED`, any line not YES. Keep the output, do not retry. A failed Apply uses up v1.1.24 (the release folder blocks a re-run, and tags never move).
- **Which playbook:** `DEPLOY FAILED` at D6, D7 or D8 -> P-11. Install finished but `HEALTHY: NO` or step 11 fails -> P-10. A D9 failure ran the installer's own automatic recovery; neither playbook applies; report. Anything else: stop, take no pre-approved action, report.
- **After the install, new data starts to pile up.** From the first start, every task, send card and memory row Jarvis writes exists only in the v1.1.24 database. The longer v1.1.24 runs, the more a rollback loses. If CJ is going to roll back, earlier is cheaper.

## Step 11: post-release verification

Read-only, tools clone. Save as `70_LOGS/v1124_postinstall_state.txt`.

```powershell
python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py" > 70_LOGS\v1124_postinstall_state.txt 2>&1
python -I -B $tool current --root C:\Jarvis
python -I -B $tool previous --root C:\Jarvis
python -I -B $tool verify --dir C:\Jarvis\current
python -I -B $tool verify --dir C:\Jarvis\releases\<ROLLBACK_TARGET>
$bk = @(Get-ChildItem C:\Jarvis\backups -Filter 'jarvis_*_pre-v1.1.24.db' | Where-Object { $_.Name -match '^jarvis_.+_pre-v1\.1\.24\.db$' })
$bk.Count
python -I -B $tool schema --file $bk[0].FullName
python -I -B $tool schema --file C:\Jarvis\home\data\jarvis.db
```

| Check | Required |
|---|---|
| `current` | `v1.1.24`; `RELEASE.json` tag, commit `<TAG_COMMIT>`, audited `<SOURCE_SHA>`, tests `<TESTS_N>` |
| Manifest | `VERIFIED`; hash equals `<MANIFEST_SHA256>`; service pins match step 6 |
| `previous` | `<ROLLBACK_TARGET>`; it verifies |
| Schema | live `ok 46`; matched backup `ok 46` (the installed schema read at step 8b). |
| Matched backup | exactly one `.db`, its `.manager.zip` beside it |
| 8c backup | the `.jvbk` from step 8c is still present and its file size unchanged |
| Health | `core_start` shows `release=v1.1.24`, task running, `healthz` 200, no failed marks (CJ health-check-after-load rule) |
| Gates | Gmail and Calendar mutation gates still OFF (read from settings, not from this document) |
| `history.json` | exactly one new `switch` entry for `v1.1.24`, plus one `workflow_acceptance` entry when ACCEPTED was typed |
| Private access | enabled flag and port equal the request's recorded values |
| Sends | no email sent by the install or the first run; send cards, if any, are proposals waiting for CJ |
| Spam-filter answer (CJ rule 2026-11-17) | after the spam-filter's first live run, its answer text passes the claims gate: no `Not done:` note on any claim (every labelled/archived/proposed claim backed by the task record) |
| Tree re-verify AFTER the live checks (CJ rule 2026-11-17) | `python -I -B 30_SCRIPTS\jarvis_release.py verify --dir C:\Jarvis\current` prints `VERIFIED`, and a file-level diff of `C:\Jarvis\current\20_SRC` against `MANIFEST.json` shows no extra, missing or changed file (no `.pyc`) |

Under D125, P-10 is pre-authorized only for an unhealthy install or a failed step 11 row; an agent or plan failure in the live checks is not a rollback trigger (acceptance stays pending, a fix plan is written). No ad-hoc fix and no second install.

## Step 11b: v1.1.24 live checks (D125)

Run after step 11 passes, one at a time; check `healthz`, the dashboard and failed marks after each, and save each output
to `70_LOGS/v1124_live_<n>.txt`. No mail text is printed in any log; no send without CJ's click; $0 spend.

| # | Check | Pass |
|---|---|---|
| 1 | GPU and Ollama: `nvidia-smi`, `ollama ps`, NUM_PARALLEL and KEEP_ALIVE | recorded; NUM_PARALLEL and KEEP_ALIVE equal step 8b's (not changed) |
| 2 | Model manager (D122, CJ-only path, actor `cj_cli`): `jarvis brain models`; "re-check fit" for qwen3:14b, gpt-oss:20b, qwen3:8b; then switch the default to qwen3:14b through the manager's documented path (D125) | each model state `ok` with a measured context; the switch reports load + answer + unload with logged digests; qwen3:14b 100% GPU (`ollama ps`) and one valid PLAN line |
| 3 | Chat on qwen3:14b: one Jarvis chat question, then Ollama `/api/ps` | answered by qwen3:14b; expiry follows the host KEEP_ALIVE (about 24 h), not a 30 min override |
| 4 | Chat-priority lane: one chat question while an agent run is queued | chat is served first (queue wait shows chat jumping the queue); the queued run starts after |
| 5 | Spam sweep on schedule | next scheduled run is label-only (archive OFF), journal written, the report is built from the journal; no archive |
| 6 | inbox-watcher | its scheduled run posts notices; no `cap` refusal |
| 7 | Research Desk / built-in search: probe `v1123_search_probe.py default` (tools clone) and one research question | 4/4 engines on topic; routed request (`engines=`) used |
| 8 | Model switch refuses non-CJ callers | a switch from a non-CJ actor (agent/plan/tool/chat) is refused and logged |
| 9 | Subscription lanes: cap `claude-cap 1`, ONE real `claude -p` call through Jarvis, cap back to 0; same for `codex-cap 1` / `codex exec` | both calls ok; caps read 0 after; no API-key path; `ANTHROPIC_API_KEY` absent from every relevant environment (User, Machine, process of Jarvis); billing UNVERIFIED unless provable locally |
| 10 | Health after each check, and at the end | `healthz` 200, no failed marks, tree re-verify `VERIFIED` (no `.pyc`) |

All pass: ACCEPTED for v1.1.24 (D125 terms); the v1.1.22 schedules are kept as they are. A real fail: no rollback unless unhealthy, no second Apply; acceptance stays pending and a fix plan is written.

## Step 12: records

Write `50_HANDOFF/HANDOFF_<YYYYMMDD>_v1124_install.md` (changes, evidence, CONFIRMED vs UNVERIFIED, known issues). Update `RESUME.md`, `10_DOCS/RELEASES.md`, commit, push, confirm the push.

---

# CJ release approval request

**Filled 2026-11-20 by the builder from real reads (D125).** Still invalid until CJ confirms the key (step 8d), signs, and step 10 re-checks fresh state. It approves one install of the exact release below, once.

| Field | Value |
|---|---|
| Release class | Full (D92), qualified-tag path |
| Audited commit (final source) | `de321a72827a77016943fd4ed55762bf19ec29f9` (product code equals v1.1.23's `e893129`) |
| Tag, commit, object | `v1.1.24`, `2c2b4e07b4209c6652c3179630d5c2c241fe7238`, `54d649038fdf533853ec2fd21d38e665699a0f01` (`70_LOGS/v1124_tag.txt`; local qualify before push and `--remote-check` exit 0, `v1124_qualify_remote.txt`) |
| Audit | `60_AUDIT/AUDIT_20261120_v1124_r2.md`, verdict READY, no findings (Audited HEAD `de321a72827a77016943fd4ed55762bf19ec29f9`) |
| Suite | Full on `adc54f9` at NORMAL priority: `Ran 2401 tests`, `OK (skipped=17)`, exit 0; log `70_LOGS/v1124_full_clean.txt`, SHA-256 `D1FC54C0E9B5DD0E9EADFFF40D2A9E948D1DEFB1C6422A32C3F805E9EE70FAFA`. `de321a7` (+1 test, D124-A1): focused 131 OK; `<TESTS_N>` = 2402 by discovery count (`70_LOGS/v1124_test_count.txt`); D4 is the full run at `de321a7` |
| Manifest SHA-256 / pins | `F1964B6651DE60B9D0CCCF30717CEF2CBEF82740D86E736308F000B97CE720BE`, file count `521` / `registry.json` SHA-256 `777F8B2A4D9C7E739810028270DEF0E33E31ECF6F77695F0FE1C2428D85B7655` (same as v1.1.23) (`70_LOGS/v1124_identity.txt`) |
| Dry run (step 8a) | exit 0; `v1.1.24 qualifies (Tests: 2402; 60_AUDIT/AUDIT_20261120_v1124_r2.md)`; `Found: current release v1.1.22`; `DRY RUN: nothing was changed` (`70_LOGS/v1124_dry_run.txt`) |
| Target (fresh, step 8b) | `v1.1.22`, `e3ca75b72955b3b8d0250ce5500651b88b6f088d`, schema ok 46, integrity ok, healthz 200, doctor nothing wrong (`70_LOGS/v1124_step8b_reads.txt`, `v1124_preinstall_state.txt`, `v1124_step8d_doctor.txt`); GPU Quadro RTX 5000 15360 MiB, driver 621.24, NUM_PARALLEL 1, KEEP_ALIVE 24h (`v1124_step8b_gpu.txt`) |
| Rollback target (fresh, from `C:\Jarvis\current\RELEASE.json`, step 8b) | `v1.1.22` / `e3ca75b72955b3b8d0250ce5500651b88b6f088d` (live read) with `VERIFIED` and manifest SHA-256 `5B8C637E35C1C9A5E4C0B5B6D0B563B2A75F58E995FD853BD7065C2EFE8C4E2D` |
| Schema change | none (46 -> 46). A rollback is expected to be code-only: `database: unchanged`, nothing written after install is lost, pause state unchanged. Accepted: Approved under D125 (CJ standing approval via chat 2026-11-20 23:12 EST: D117/D123 terms carried to the v1.1.24 install; no manual signature) |
| Mandatory backup (step 8c) | `.jvbk` file `C:\JarvisBackup\jarvis-backup-20261120-232341.jvbk` (2249480 bytes, SHA-256 `2F0F24BD45D157BD3C1DDFD99AB38E357EEBCC4F855AF78FFE5C10B4B28723B8`), test restore `RESTORE TEST PASSED`: yes (AUTO, self-test 7/7; 65 file hashes match), restored schema `ok 46` (`70_LOGS/v1124_backup_testrestore.txt`, `v1124_backup_testrestore_selftest.txt`, `v1124_backup_now.txt`) |
| Accepted defects and WATCH LIST | v1.1.23 audit LOW 1 (`AUDIT_20261118_v1123.md`: a changed local model digest can be used until the next `models_job` snapshot). gpt-oss:20b fails the PLAN check (native tool call). 2f cpython-310 cache writer unknown. Renderer fallback on a no-GPU machine unit-tested only (both v1.1.24 audits). Screenshot helpers in 30_SCRIPTS still SwiftShader. The CPU recorder is not part of D4 (runs beside it, D125). Open WATCH LIST items (RESUME) stay on watch, including item 8 (dashboard stall under test load). |
| Gmail and Calendar mutation gates | OFF before install, 2026-11-20: not stored settings; `_gmail_mutations_enabled` and `_calendar_mutations_enabled` are only read with a False default and never assigned in `20_SRC` at `2c2b4e0` (`git grep`); must be OFF after |
| Private access (enabled, port) | off, 8766 (`70_LOGS/v1124_preinstall_state.txt`) |
| Recovery | P-10 blob `3732bb82dddd1a895fa34d07b10e4522c7e6f5d8` (SHA-256 `FDA0DFC9BB0D7548B2BC115D92BFA57410617BBD03E4EDF88BCBC12C8004D4FC`), P-11 blob `b6970efabaa71da9374d85ae42d2adb5b46e6617` (SHA-256 `EA8DA6B5B0FE05BA9A82411616903EB2A8A42ADE1ED89EDF22F31A6E8EB0ECDD`); tools preflight blob `0f21dbe79189a4cca6dfb0bba214e05837558882`; key present: `jarvis doctor` says the backup key is stored and the 8c AUTO test-restore opened the backup with it (`70_LOGS/v1124_step8d_doctor.txt`); password-manager entry: CJ only, not checked | 
| Expiry | Single use. Void on Apply start, end of the signing day, or any change to the tag, manifest, state above, backup, or either playbook. |

Approved under D125 (CJ standing approval via chat 2026-11-20 23:12 EST: D117/D123 terms carried to the v1.1.24 install; no manual signature).   Date and time: 2026-11-20 (filled by the builder)   Text approved: request blob a94d7a83969d66a77641cfd9498efde04557bcf8, SHA-256 A3718AE68374321320797F97D8FAC6DF3327FEDE8A0D5E744AAEA611B27B44B1; P-10 blob 3732bb82dddd1a895fa34d07b10e4522c7e6f5d8, SHA-256 FDA0DFC9BB0D7548B2BC115D92BFA57410617BBD03E4EDF88BCBC12C8004D4FC; P-11 blob b6970efabaa71da9374d85ae42d2adb5b46e6617, SHA-256 EA8DA6B5B0FE05BA9A82411616903EB2A8A42ADE1ED89EDF22F31A6E8EB0ECDD.
