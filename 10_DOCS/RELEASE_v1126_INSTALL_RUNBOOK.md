# v1.1.26 install runbook and approval request

**PREPARED ONLY. Nothing here has been run, and nothing here authorizes a tag or an install.**

DRAFT. Written 2026-11-22 by Claude Code (builder), docs-only, from the v1.1.25 draft of this file (acf1140), for CJ to read. v1.1.25 is live and ACCEPTED (D127, 2026-11-21). v1.1.26 = Functional Jarvis Section 1 (D128): mail actually moves. Items: (1) the deferred v1.1.25 audit LOW (a Gmail API 401 joins the auth-failure streak and scheduled Gmail attempts pause until an auth check passes); (2) the spam-filter moves only high-confidence spam to Gmail Spam (add `SPAM`, remove `INBOX`) through the D118 fixed sweep, behind a switch that is OFF by default and warns of Gmail's ~30-day Spam purge (D129); (3) exact undo from a journal written before the move; (4) send-card readiness up to CJ's click; (5) the narrow grant in the central permission check. Fix round 2 (D129): journal rows keep ids/labels/state only; undo reports reverted / inexact / gone and refuses a damaged row. Standing approval: **D130** (CJ via chat 2026-11-22: D117/D123/D125/D127 terms and hard lines carried to the v1.1.26 install; the legacy-row scrub and the spam-move switch stay CJ's). Release class is **Full** (D92, `10_DOCS/EXPEDITED_LOCAL_RELEASE_POLICY.md`): the qualified-tag path. Do not pass `-ExpeditedLocalInstall`.

Labels: **CONFIRMED** (seen), **UNVERIFIED** (read in code or docs, not run), **HYPOTHESIS**. Every value written as `⟨FILL AT RELEASE⟩` is not known yet. It is filled from a real read at the step named next to it, never guessed.

## What is different from v1.1.25 (the live release), in plain words

1. **The database does not change: schema 46 to 46 (v1.1.26 adds no migration).** `git diff acf1140 ba3a051 -- 20_SRC/jarvis_engine/db.py` changes only the grant-scope constants and their comments (`move_spam` in the gmail ops list); `MIGRATIONS` is unchanged (CONFIRMED 2026-11-22). A rollback to v1.1.25 is expected to be code-only (`database: unchanged`, data kept; P-10 section 0, `jarvis-deploy-lib.ps1:325-351`, code read CONFIRMED, real install UNVERIFIED).
2. **Product code (16 files in `20_SRC`, `git diff --name-only acf1140 ba3a051 -- 20_SRC`):** `accounts.py`, `agent_tools.py`, `agent_work.py`, `agents.py`, `db.py`, `event_loop.py`, `fixed_mail.py`, `gmail_auth.py`, `gmail_oauth.py`, `gmail_triage.py`, `grants.py`, `permissions.py`, `registry.json` (service pins re-hashed, `ba3a051`), `jarvis_gui/runtime.py`, `jarvis_gui/static/agent-console.js`, `jarvis_gui/static/settings.js`. The spam-move grant is spam-filter only, add `SPAM` / remove `INBOX` only, no Trash or delete, 20-change cap and breaker, confidence at least 0.9, unsure untouched (audit r2, CONFIRMED by Codex). The switch is OFF by default (D129).
3. **Tests:** `40_TESTS/test_v1126.py` (46 tests) and `test_v1126r2.py` (14 tests); five older test files changed only their fake spam judge to the new one-message verdict format (fixture change; which ids count as spam is unchanged). `30_SCRIPTS` is unchanged. D4 runs **2495** tests.
4. **The pre-install database backup is mandatory.** It is taken before the install and it is test-restored, not just present (step 8c). If it cannot be made and checked, there is no install.
5. **Full suite.** One clean Full suite ran on a fresh clone of the audited commit `ba3a051` itself, Normal priority, recorder on: `Ran 2495`, `OK (skipped=17)`, exit 0 (`70_LOGS/v1126r2_full_clean.txt`, SHA-256 `1BF381A31306E205F3BD15D92677BEFE4BA38B625A51C01CB1B01B299E27B18F`; recorder 0/126 healthz missed, heartbeat max 16.2 s, peak CPU 50.3 %). Run 1 before it had one timing failure in `test_private_activation` (passed alone 3/3; code untouched by v1.1.26; audit r2 LOW 3). The install's D4 runs the same suite again at the tag.
6. **The rollback target is read from the live machine at install time.** The expected answer is v1.1.25, but this document does not decide it. The read does (step 8b).
7. **The install scripts did NOT change after v1.1.25.** `git diff --name-only acf1140 ba3a051 -- 30_SCRIPTS` is empty; the `30_SCRIPTS` tree is `bfc1df48b639a3750cbbe00d90ceafc65ab91256` at both (CONFIRMED 2026-11-22). Only the `20_SRC` tree changed, so the v1.1.26 preflight is the v1125 preflight with its `20_SRC` tree pin changed (`7897b546c41b4f9797e32c5b9e606a7b983ca528`); the `30_SCRIPTS` tree pin, the four recovery-tool blob pins and the allowed psutil binary are unchanged.
8. **Beside the Apply (D130):** `40_TESTS/suite_cpu_recorder.py record` runs as a separate process writing `70_LOGS/v1126_d4_cpu.csv`, and `healthz` is polled every 30 s during D4. Neither touches the installer.
9. **Open, CJ's (D130):** the scrub of the 4 legacy live rows with stored sender/subject (1 agent operation row, 2 proposal rows, 1 scan row; audit r2 LOW 2) and turning on the spam-move switch. Neither is done by this install.


## Facts and placeholders

| Item | Value | Label |
|---|---|---|
| Proposed version | `v1.1.26` (D128/D130) | CONFIRMED 2026-11-22 |
| Last installed tag | `v1.1.25`, tag commit `acf11409c7fdcd31ecb26ad6cf7244882bcd707a`, tag object `87c7e1fbcf173d4232c69e909a96f8df3c0d4c29` (`git rev-parse`, 2026-11-22), live and ACCEPTED (D127). | CONFIRMED 2026-11-22 |
| `<SOURCE_SHA>` (final source) | `ba3a051f773475bcc53e4f868999a36f333c2460`: `jarvis_release.audit_facts()` on the audit = `('READY', 'ba3a051f773475bcc53e4f868999a36f333c2460')`; no change in `20_SRC`, `30_SCRIPTS` or `40_TESTS` after it (`git diff --name-only ba3a051 HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` empty) | CONFIRMED 2026-11-22 |
| `<AUDIT_FILE>` | `60_AUDIT/AUDIT_20261122_v1126_r2.md` (Codex, commit `d9b8d09`, blob `b32b5aaa834969a9b33e0face7e705800c404943`), verdict READY, three LOW (none blocking; 1 and 2 are CJ's decisions, 3 is watch-only). It re-checks the NOT READY `AUDIT_20261121_v1126.md` (2 HIGH, fixed in round 2). | CONFIRMED 2026-11-22 |
| `<TESTS_N>`, `<FULL_RESULT>` | `2495`: the real Full run on a clean clone of `ba3a051` (the audited commit; the tag adds docs only): `Ran 2495 tests`, `OK (skipped=17)` (`70_LOGS/v1126r2_full_clean.txt`). | CONFIRMED |
| `<TAG_COMMIT>`, `<TAG_OBJECT>`, `<MANIFEST_SHA256>` | `23b42dc577ab6946f1e90e7a061e9088f2d1f72f`, `619ba8e25190bc74cf0229bdfbc7822ad3f7038a`, `200B2C7D9F7D7B88F8A2D8E32B86A8F1A6ABE8B2886494A911B5E50111C298CC` (`70_LOGS/v1126_tag.txt`, `v1126_identity.txt`) | CONFIRMED 2026-11-22 |
| `<ROLLBACK_TARGET>` | Whatever `C:\Jarvis\current\RELEASE.json` says is installed **at install time**. Expected: `v1.1.25` / `acf11409c7fdcd31ecb26ad6cf7244882bcd707a`. **Verified at step 8b; the live read wins over this table.** | UNVERIFIED |
| Schema | Installed is expected to be **46** (read at step 8b). The candidate is also **46** (item 1). | UNVERIFIED until step 8b and step 11 |
| Gmail and Calendar mutation gates | OFF. Install must not change them. | Check at step 12 |
| Service pins | Read from the staged `registry.json` at step 6. `registry.json` changed in v1.1.26 (re-pinned at `ba3a051`), so the values differ from v1.1.25's `654EED11...854D`; the read decides. | Step 6 |
| Staging folders | `C:\Jarvis\releases\.staging-v1.1.23` and `C:\Jarvis\scratch\u4-v1.1.23-20261120-081116` are left untouched (D130). The v1.1.26 Apply stages to `.staging-v1.1.26`. | Step 8b |

## Pre-install check items (carry into step 8; do not explain away)

1. **Schema 46 to 46 means a code-only rollback is expected.** Rollback to `<ROLLBACK_TARGET>` after v1.1.26 has started is expected to switch code only (`database: unchanged`): nothing written after install is lost and the pause state is unchanged (P-10 section 0). A `database: restored` result is unexpected: stop and report. Under D130, P-10 is pre-authorized only for an unhealthy install or a failed step 11.
2. **Which backup does a rollback use?** The matched `jarvis_<time>_pre-v1.1.26.db` that Apply makes at step D7 (it stops Jarvis first, so it is consistent). The encrypted `.jvbk` from step 8c is the independent second copy, proven restorable. Both are needed; neither replaces the other.
3. **The install scripts and the `30_SCRIPTS` tree did not change since v1.1.25; the `20_SRC` tree did** (item 7), so the v1.1.26 recovery-tools preflight carries a new `20_SRC` tree pin and the same other pins. `RECOVERY_TOOLS_PREFLIGHT_v1126.ps1` (the `20_SRC` tree pin and comment lines differ from the v1125 file), `RELEASE_v1126_STEP10.ps1` and `BACKUP_TESTRESTORE_v1126_AUTO.ps1` (tag, pins, target and names changed only) were written 2026-11-22 under D130 (`70_LOGS/v1126_make_docs.py`). Check: `git diff --no-index` of each against its v1125 file shows only those lines.
4. **Rollback tools unchanged.** `30_SCRIPTS/rollback-jarvis.ps1`, `jarvis-deploy-lib.ps1`, `jarvis_release.py` and `manager-recovery.py` have the same blobs at `ba3a051` as at `acf1140` (58920df7, 107ed35c, 35a5616f, 280d1bb9; CONFIRMED 2026-11-22). Re-check at the tag commit.
5. **Outbound behavior new over v1.1.25:** one new Gmail write, `move_spam` (add `SPAM`, remove `INBOX`), spam-filter only, behind a switch that is OFF by default; nothing changes in Gmail until CJ turns it on (D130: CJ's). Gmail permanently deletes Spam after about 30 days (Google's behavior, accepted by CJ under D129). Gmail Review now reads sender/subject live from Gmail metadata (reads only). No send path (send cards still wait for CJ's click), no delete, no spend, no new external endpoint (audit r2). The subscription lanes stay behind runtime caps 0; the default local model stays qwen3:14b. Record the switch state (expected OFF) and the two caps (expected 0) in the request.
6. **WATCH LIST** items (RESUME.md) stay on watch after install. List the open ones in the request under accepted defects.
7. **Inconsistency to re-check:** in v1.1.24 and v1.1.25 the `RELEASE.json` `"current"` field recorded the rollback target at plan time (explained in the signed v1.1.24 request). At step 8b, read it again and confirm the same meaning before relying on it.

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
| 7 | Tools clone with a v1.1.26 preflight | Builder |
| 8 | Dry run, target, rollback target, **mandatory backup and test restore**, recovery key | CJ authorizes; builder runs; CJ for key |
| 9 | Signed request, playbooks signed | CJ |
| 10 | Final check, then Apply | CJ |
| 11 | Post-release verification | CJ authorizes; builder runs |
| 12 | Handoff, RESUME, RELEASES | Builder |

## Step 1: freeze and the Full suite (done)

Done before this runbook (CONFIRMED, fix-round handoff `50_HANDOFF/HANDOFF_20261121_v1126r2_fix.md`): one clean Full suite on a fresh clone of `ba3a051` at NORMAL priority, run alone, recorder on: `Ran 2495`, `OK (skipped=17)`, exit 0 (`70_LOGS/v1126r2_full_clean.txt`, SHA-256 `1BF381A31306E205F3BD15D92677BEFE4BA38B625A51C01CB1B01B299E27B18F`).

- `<TESTS_N>` = **2495**, the real run's total at the audited commit; nothing in `40_TESTS` changes after it.
- D4 compares its `Ran N` with the tag's `Tests: N` exactly (`jarvis-deploy-lib.ps1:119`, CONFIRMED by code read), so a wrong count stops D4 before install.
- **Stop:** any later change in `20_SRC`, `30_SCRIPTS` or `40_TESTS`.


## Step 2: audit

Done: Codex audited `ba3a051` from the fix-round handoff and wrote `<AUDIT_FILE>` (`60_AUDIT/AUDIT_20261122_v1126_r2.md`, READY, three LOW, none blocking). The parser in `30_SCRIPTS/jarvis_release.py` needs:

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
git tag -a v1.1.26 $c `
  -m "JARVIS v1.1.26" `
  -m "<one-paragraph summary: subscription AI lanes (claude -p, codex exec; caps 0 until CJ sets them), keep_alive follows the host, older-draft refusal, spam skip-already-labelled, schedule-fits-cap, built-in search routing. Known defects accepted by CJ: list them.>" `
  -m "Clean-copy regression: <TESTS_N> run, <skipped> skipped, no failures or errors." `
  -m "Audit: <AUDIT_FILE>" `
  -m "Tests: <TESTS_N>"
git cat-file -t v1.1.26
git cat-file -p v1.1.26
python -I -B $tool qualify --repo $repo --tag v1.1.26
git push origin refs/tags/v1.1.26
```

(`$tool` and `$repo` come from step 7. Run the tag block only after the step 7 tools clone exists, or use the T: copy of `jarvis_release.py` for `qualify` as v1.1.25 did; say which in the log.) **Expected:** rev-parse prints the SHA; merge-base exit 0; diff prints nothing; cat-file exit 0 and `tag`; `qualify` prints one JSON line; push reports `[new tag]`.

- **Who:** CJ authorizes; the release owner runs it.
- **Stop:** any other result. If `qualify` refuses, do not push. Never `--force`. A wrong unpushed tag goes to CJ.
- **Send back:** the console output and `git rev-parse v1.1.26` (`<TAG_OBJECT>`).

## Step 5: remote qualification

```powershell
python -I -B $tool qualify --repo $repo --tag v1.1.26 --remote-check
$LASTEXITCODE
```

**Expected:** exit 0 and one JSON line with the tag, `<TAG_COMMIT>`, `<SOURCE_SHA>`, `<AUDIT_FILE>` and `<TESTS_N>`. **Stop:** any `REFUSED:` line. Save as `70_LOGS/v1126_qualify_remote.txt`.

## Step 6: identity

```powershell
git rev-parse v1.1.26 "v1.1.26^{commit}" "v1.1.26^{tree}"
$r = Join-Path $env:TEMP ('jx-v1126-id-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
New-Item -ItemType Directory $r | Out-Null
python -I -B $tool stage --repo $repo --tag v1.1.26 --root $r
python -I -B $tool verify --dir "$r\releases\.staging-v1.1.26"
(Get-FileHash "$r\releases\.staging-v1.1.26\MANIFEST.json" -Algorithm SHA256).Hash
Get-ChildItem $r -Recurse -Force -Attributes ReparsePoint | Select-Object FullName
```

**Expected:** `STAGED`, `VERIFIED`, the hash (`<MANIFEST_SHA256>`), empty reparse list. Read the file count and the service pins from the staged `registry.json` and record them. **Do not delete the folder until the values are saved**; delete only if the reparse list is empty, otherwise report. Save as `70_LOGS/v1126_identity.txt`.

## Step 7: tools clone and preflight

**Prerequisite:** `10_DOCS/RECOVERY_TOOLS_PREFLIGHT_v1126.ps1` and `10_DOCS/RELEASE_v1126_STEP10.ps1`, written 2026-11-22 from the v1125 files: trees `30_SCRIPTS` = `bfc1df48b639a3750cbbe00d90ceafc65ab91256` (unchanged), `20_SRC` = `7897b546c41b4f9797e32c5b9e606a7b983ca528` at `ba3a051f773475bcc53e4f868999a36f333c2460` (CONFIRMED by `git rev-parse`, 2026-11-22); only the `20_SRC` pin changes, the recovery-tool blob pins do not. Preflight blob: the value of `$preBlob` in the STEP10 script. Tools pin: `ba3a051` until the tag, then one docs-only re-pin to the tag commit `<TAG_COMMIT>` (STEP10 requires `$pin` = the tag's commit). As before, the preflight is run from `$repo`, never from `$clone`, in every `-Mode Check`.

Run the launch check (P-08 step 0: a Windows PowerShell window with PowerShell 7 module paths first cannot find `Get-FileHash`), then:

```powershell
$repo = 'T:\010_AITOOLS\JARVIS-ENGINE'
$pin  = '23b42dc577ab6946f1e90e7a061e9088f2d1f72f'   # the tag commit, <TAG_COMMIT> (re-pin ad5d415)
(Get-Volume -DriveLetter T).FileSystemLabel
git -C $repo hash-object 10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1126.ps1
$out = powershell -NoProfile -ExecutionPolicy Bypass -File "$repo\10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1126.ps1" -Mode Clone -Commit $pin
$out; $LASTEXITCODE
$base = @($out)[-1]; $clone = "$base\repo"; $tool = "$clone\30_SCRIPTS\jarvis_release.py"; $post = "$clone\10_DOCS\P03_POST_CHECKS.py"
```

**Expected:** the label `AITOOLS`, the pinned blob, the folder as the last line, exit 0. **Stop:** any `PREFLIGHT STOP:` or other exit. Before steps 8 and 10, clear and scan T: with `10_DOCS/RECOVERY_CLEAR_T_CACHES.ps1` then `-Mode ScanT`; re-read its pinned blob at the final source SHA (UNVERIFIED that it is unchanged).

`INSTALLED_STATE_CHECK_1-6.py` and `P03_POST_CHECKS.py` are unchanged since `acf1140` (CONFIRMED, blobs at `ba3a051` equal `acf1140`'s, 2026-11-22); they ran at v1.1.25's step 11 on schema 46. Read them at the tag commit before use.

## Step 8: dry run, target, rollback target, backup, key

**8a. Dry run.** Clear and scan first. Dry run is the default.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.1.26 *> T:\010_AITOOLS\JARVIS-ENGINE\70_LOGS\v1126_dry_run.txt
$LASTEXITCODE
```

**Never add `-Apply` here.** **Expected:** `[OK]` preflight lines, `v1.1.26 qualifies (Tests: <TESTS_N>; <AUDIT_FILE>)`, `Found: current release <ROLLBACK_TARGET>`, an upgrade plan, `DRY RUN: nothing was changed`. **Stop:** exit 1 or 2, any `[STOP]`, `STOPPED:` or `INSTALL REFUSED:`, or a current release that is not what step 8b records.

**8b. Target and rollback target (live read, decides the rollback target).** Under D130 the builder runs the reads read-only (they read `C:\Jarvis`). Record `nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv`, `ollama ps` / `ollama list` (names and digests), and OLLAMA_NUM_PARALLEL / OLLAMA_KEEP_ALIVE (expected 1 and 24h, recorded, not changed) in `70_LOGS/v1126_step8b_gpu.txt`. Also record that `C:\Jarvis\releases\.staging-v1.1.23` and `C:\Jarvis\releases\v1.1.26` exist or not (the first is left untouched; the second must be absent).

```powershell
python -I -B $tool current --root C:\Jarvis
python -I -B $tool previous --root C:\Jarvis
python -I -B $tool verify --dir C:\Jarvis\current
Get-Content C:\Jarvis\current\RELEASE.json -Raw
(Get-FileHash C:\Jarvis\current\MANIFEST.json -Algorithm SHA256).Hash
Get-Content C:\Jarvis\releases\history.json -Raw
python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py" > 70_LOGS\v1126_preinstall_state.txt 2>&1
python -I -B $post >> 70_LOGS\v1126_preinstall_state.txt 2>&1
python -I -B $tool schema --file C:\Jarvis\home\data\jarvis.db
```

**Expected:** `current` prints the tag the dry run found. `<ROLLBACK_TARGET>` is **the tag and commit in `RELEASE.json` as read here**, and goes into the request from this read, not from this document. Today's expectation is `v1.1.25` / `acf11409c7fdcd31ecb26ad6cf7244882bcd707a`; if the read says anything else, **stop and tell CJ** before going on. `verify` prints `VERIFIED`; `schema` prints `ok <installed schema>` (expected `ok 46`). Record the target's manifest SHA-256. **Stop:** any mismatch between `current`, `RELEASE.json` and the dry run, or an unexplained `"current"` field (check item 7).

**8c. MANDATORY: take the backup, then prove it restores.** No install without both parts.

1. **Make a fresh encrypted backup now**, after the last change to live data you care about, with Jarvis running normally: CJ runs `C:\Jarvis\bin\jarvis.cmd backup-now` (`jarvis backup-now`, "one encrypted backup now (D30), exactly as the nightly job does"; invocation UNVERIFIED for this release). It writes `C:\JarvisBackup\jarvis-backup-<date>-<time>.jvbk`. Confirm the new file's name and time:

```powershell
Get-ChildItem C:\JarvisBackup -Filter 'jarvis-backup-*.jvbk' | Sort-Object Name | Select-Object -Last 3 Name, Length, LastWriteTime
```

2. **Test-restore that exact file into a scratch folder.** CJ runs the BACKUP_TESTRESTORE pattern (it needs the recovery key, so agents never run it):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\10_DOCS\BACKUP_TESTRESTORE_v1126_AUTO.ps1 -File C:\JarvisBackup\<the file from part 1>
```

   It checks the backup's tag before writing anything, decrypts into a new scratch folder, checks every SHA-256 in the bundle, runs `schema` on the database copy, deletes the plain copy, and checks the `.jvbk` is unchanged. It never touches live data. It ends `RESTORE TEST PASSED` (exit 0) or `FAILED` / `REFUSED` (exit 1). Under D130 the builder runs `BACKUP_TESTRESTORE_v1126_AUTO.ps1` (the v1125 AUTO script used at the v1.1.25 install, from the v1.1.22 one audited READY with v1.1.22, with tag, pin and names changed only). Its self-test `BACKUP_TESTRESTORE_v1126_AUTO_SELFTEST.ps1` runs on synthetic backups first.

3. **Expected:** `RESTORE TEST PASSED`, the restored database `ok 46` (equal to step 8b's live read), and the same file name as in part 1. **Stop:** anything else. Do not install on an untested backup.

4. The matched `jarvis_<time>_pre-v1.1.26.db` that Apply makes at step D7 is the file the rollback restores. It cannot exist yet; step 11 checks it. Its schema must read `ok 46`.

**8d. Recovery key: CJ only.** Confirm the password-manager entry exists without revealing it. Run `C:\Jarvis\bin\jarvis.cmd doctor` and read `the backup key is stored` and `last good backup`. **Send back only:** entry present yes/no, key stored yes/no, last good backup date. **Stop:** either is no. (The restore test in 8c already proves the key opens the file; this checks the entry is where CJ expects.)

## Step 9: signed request and playbooks

Under D130 there is no manual signature: the request below and the two playbooks (`RECOVERY_PLAYBOOK_P10_ROLLBACK_v1126.md`, `RECOVERY_PLAYBOOK_P11_FAILED_APPLY_v1126.md`) are filled from real reads and their signature lines read "Approved under D130 (CJ standing approval via chat 2026-11-22: D117/D123/D125/D127 terms carried to the v1.1.26 install; no manual signature)". `SIGN_v1126.ps1` does not exist and is not needed. P-10 section 0 states what a rollback does for this release (code-only expected).

## Step 10: final check, then Apply

Run from CJ's own non-elevated PowerShell on the local PC, in the step 7 window. Run clear and scan, `-Mode Check -Base $base -Commit $pin`, `qualify --remote-check`, `current` (must equal `<ROLLBACK_TARGET>`), `verify` on it, the 8c backup file still present and unchanged, and `Test-Path C:\Jarvis\releases\v1.1.26` (must be False). `10_DOCS/RELEASE_v1126_STEP10.ps1` (written 2026-11-21 from the v1125 script, tag, pins, target and names changed only; every check kept) scripts them; the v1125 script pins the v1.1.25 tag and would refuse. Apply is:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.1.26 -Apply
$LASTEXITCODE
```

Do not add `-ExpeditedLocalInstall`, `-ScopedFullDeferral` or `-FrozenCommit`. **Run it once. Do not run it a second time, whatever it prints.**

**Beside the Apply (D130), two separate processes started just before 10b, stopped after it; neither is part of the installer:** (1) a `healthz` poll of the live dashboard every 30 s to `70_LOGS/v1126_d4_healthz_poll.txt` (status, time, heartbeat age); (2) `python -B 40_TESTS\suite_cpu_recorder.py record --out 70_LOGS\v1126_d4_cpu.csv --src 20_SRC --stop-file <file>` from the T: checkout (10 s rows; the D4 window is cut from the CSV by the D4 start/end times in the Apply output) (read-only on `C:\Jarvis\home\data\jarvis.db`, `mode=ro`). Compare against the build run (`v1126r2_suite_cpu.csv`: 0/126 healthz missed, beat max 16.2 s, peak CPU 50.3 %) and the v1.1.25 D4 (`v1125_d4_cpu.csv`: 0/183, 19.6 s, 33.5 %).

- **Read the lines, not the exit code.** Required: `DEPLOYED v1.1.26`, `INSTALLED: YES`, `STARTED: YES`, `HEALTHY: YES`. Exit codes (from v1.1.25, re-read in the changed `jarvis-install-lib.ps1`): 0 all good; 3 means `HEALTHY` was not YES; 4 means the workflow acceptance is pending or not recorded. Health waits up to 420 s.
- **Acceptance prompt:** the installer asks `enter ACCEPTED: <what you verified>`. CJ types it only after exercising the installed workflow. Blank is allowed and leaves the install healthy but incomplete (exit 4).
- **D4** runs the release's own suite; it must print the same total as `<TESTS_N>` and an `OK` line.
- **Stop:** `DEPLOY FAILED (...)`, `INSTALL REFUSED`, `recovery FAILED`, any line not YES. Keep the output, do not retry. A failed Apply uses up v1.1.26 (the release folder blocks a re-run, and tags never move).
- **Which playbook:** `DEPLOY FAILED` at D6, D7 or D8 -> P-11. Install finished but `HEALTHY: NO` or step 11 fails -> P-10. A D9 failure ran the installer's own automatic recovery; neither playbook applies; report. Anything else: stop, take no pre-approved action, report.
- **After the install, new data starts to pile up.** From the first start, every task, send card and memory row Jarvis writes exists only in the v1.1.26 database. The longer v1.1.26 runs, the more a rollback loses. If CJ is going to roll back, earlier is cheaper.

## Step 11: post-release verification

Read-only, tools clone. Save as `70_LOGS/v1126_postinstall_state.txt`.

```powershell
python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py" > 70_LOGS\v1126_postinstall_state.txt 2>&1
python -I -B $tool current --root C:\Jarvis
python -I -B $tool previous --root C:\Jarvis
python -I -B $tool verify --dir C:\Jarvis\current
python -I -B $tool verify --dir C:\Jarvis\releases\<ROLLBACK_TARGET>
$bk = @(Get-ChildItem C:\Jarvis\backups -Filter 'jarvis_*_pre-v1.1.26.db' | Where-Object { $_.Name -match '^jarvis_.+_pre-v1\.1\.26\.db$' })
$bk.Count
python -I -B $tool schema --file $bk[0].FullName
python -I -B $tool schema --file C:\Jarvis\home\data\jarvis.db
```

| Check | Required |
|---|---|
| `current` | `v1.1.26`; `RELEASE.json` tag, commit `<TAG_COMMIT>`, audited `<SOURCE_SHA>`, tests `<TESTS_N>` |
| Manifest | `VERIFIED`; hash equals `<MANIFEST_SHA256>`; service pins match step 6 |
| `previous` | `<ROLLBACK_TARGET>`; it verifies |
| Schema | live `ok 46`; matched backup `ok 46` (the installed schema read at step 8b). |
| Matched backup | exactly one `.db`, its `.manager.zip` beside it |
| 8c backup | the `.jvbk` from step 8c is still present and its file size unchanged |
| Health | `core_start` shows `release=v1.1.26`, task running, `healthz` 200, no failed marks (CJ health-check-after-load rule) |
| Gates | Gmail and Calendar mutation gates still OFF (read from settings, not from this document) |
| `history.json` | exactly one new `switch` entry for `v1.1.26`, plus one `workflow_acceptance` entry when ACCEPTED was typed |
| Private access | enabled flag and port equal the request's recorded values |
| Sends | no email sent by the install or the first run; send cards, if any, are proposals waiting for CJ |
| Spam-filter answer (CJ rule 2026-11-17) | after the spam-filter's first live run, its answer text passes the claims gate: no `Not done:` note on any claim (every labelled/archived/proposed claim backed by the task record) |
| Tree re-verify AFTER the live checks (CJ rule 2026-11-17) | `python -I -B 30_SCRIPTS\jarvis_release.py verify --dir C:\Jarvis\current` prints `VERIFIED`, and a file-level diff of `C:\Jarvis\current\20_SRC` against `MANIFEST.json` shows no extra, missing or changed file (no `.pyc`) |

Under D130, P-10 is pre-authorized only for an unhealthy install or a failed step 11 row; an agent or plan failure in the live checks is not a rollback trigger (acceptance stays pending, a fix plan is written). No ad-hoc fix and no second install.

## Step 11b: v1.1.26 live checks (D130)

Run after step 11 passes, one at a time; check `healthz`, the dashboard and failed marks after each, and save each output
to `70_LOGS/v1126_live_<n>.txt`. No mail text is printed in any log; no send without CJ's click; $0 spend.

| # | Check | Pass |
|---|---|---|
| 1 | `healthz` | 200 |
| 2 | `jarvis doctor` | "nothing wrong" |
| 3 | Gmail auth test (doctor line and `/api/gmail`) | authorization works; no open "Reconnect Gmail" notice |
| 4 | Spam-move switch (Agent console, its API) | OFF, with the ~30-day Gmail Spam purge warning text; not changed (CJ's, D130) |
| 5 | Gmail Review loads (`/api/gmail/history` path the page uses) | loads; load time recorded; no stored mail text shown |
| 6 | ONE no-action spam-judge preview on live mail | counts of spam / not_spam / unsure only; no Gmail change (labels and journal unchanged); no mail text in any log |
| 7 | Send card renders | the card's page/API renders for an existing or test proposal; nothing sent, no click |
| 8 | Version | `current` and the dashboard read v1.1.26 |
| 9 | Failed agent tasks 64 -> 65 (read-only) | task id, agent, error class recorded; nothing changed |
| 10 | Health at the end | `healthz` 200, no failed marks, tree re-verify `VERIFIED` (no `.pyc`) |


All pass: ACCEPTED for v1.1.26 (D130 terms); the schedules are kept as they are. A real fail: no rollback unless unhealthy, no second Apply; acceptance stays pending and a fix plan is written.

## Step 12: records

Write `50_HANDOFF/HANDOFF_<YYYYMMDD>_v1126_install.md` (changes, evidence, CONFIRMED vs UNVERIFIED, known issues). Update `RESUME.md`, `10_DOCS/RELEASES.md`, commit, push, confirm the push.

---

# CJ release approval request

**Filled 2026-11-22 by the builder from real reads (D130).** Still invalid until CJ confirms the key (step 8d), signs, and step 10 re-checks fresh state. It approves one install of the exact release below, once.

| Field | Value |
|---|---|
| Release class | Full (D92), qualified-tag path |
| Audited commit (final source) | `ba3a051f773475bcc53e4f868999a36f333c2460` |
| Tag, commit, object | `v1.1.26`, `23b42dc577ab6946f1e90e7a061e9088f2d1f72f`, `619ba8e25190bc74cf0229bdfbc7822ad3f7038a` (`70_LOGS/v1126_tag.txt`; local qualify before push and `--remote-check` exit 0, `v1126_qualify_remote.txt`) |
| Audit | `60_AUDIT/AUDIT_20261122_v1126_r2.md`, verdict READY, three LOW none blocking (Audited HEAD `ba3a051f773475bcc53e4f868999a36f333c2460`; re-check of the NOT READY `AUDIT_20261121_v1126.md`, 2 HIGH fixed) |
| Suite | Full on a clean clone of `ba3a051` at NORMAL priority: `Ran 2495 tests`, `OK (skipped=17)`, exit 0 (run 2; run 1 had one unrelated timing failure, alone 3/3); log `70_LOGS/v1126r2_full_clean.txt`, SHA-256 `1BF381A31306E205F3BD15D92677BEFE4BA38B625A51C01CB1B01B299E27B18F`; `<TESTS_N>` = 2495 |
| Manifest SHA-256 / pins | `200B2C7D9F7D7B88F8A2D8E32B86A8F1A6ABE8B2886494A911B5E50111C298CC`, file count `526` / `registry.json` SHA-256 `A3D3E2C2774B766EA17607FF9E0FF6031A76D63B2121D262FFFAFC3F6E430C2C` (changed from v1.1.25: registry re-pinned at ba3a051) (`70_LOGS/v1126_identity.txt`) |
| Dry run (step 8a) | exit 0; `v1.1.26 qualifies (Tests: 2495; 60_AUDIT/AUDIT_20261122_v1126_r2.md)`; `Found: current release v1.1.25`; `DRY RUN: nothing was changed` (`70_LOGS/v1126_dry_run.txt`) |
| Target (fresh, step 8b) | `v1.1.25`, `acf11409c7fdcd31ecb26ad6cf7244882bcd707a`, schema ok 46, integrity ok, healthz 200, failed_marks [], doctor nothing wrong (`70_LOGS/v1126_step8b_reads.txt`, `v1126_preinstall_state.txt`, `v1126_step8d_doctor.txt`); GPU Quadro RTX 5000 15360 MiB, driver 621.24, qwen3:14b 100% GPU, NUM_PARALLEL 1, KEEP_ALIVE 24h (`v1126_step8b_gpu.txt`) |
| Rollback target (fresh, from `C:\Jarvis\current\RELEASE.json`, step 8b) | `v1.1.25` / `acf11409c7fdcd31ecb26ad6cf7244882bcd707a` (live read) with `VERIFIED` and manifest SHA-256 `32EF447BF440861F305209E09FBB016B1FC4B5E23373D59F1A9E60BFE67F55EE` |
| Schema change | none (46 -> 46). A rollback is expected to be code-only: `database: unchanged`, nothing written after install is lost, pause state unchanged. Accepted: Approved under D130 (CJ standing approval via chat 2026-11-22: D117/D123/D125/D127 terms carried to the v1.1.26 install; no manual signature) |
| Mandatory backup (step 8c) | `.jvbk` file `C:\JarvisBackup\jarvis-backup-20261122-102609.jvbk` (2609160 bytes, SHA-256 `EEE0C27648DE9F6C6FB30606AA8F5A2683B5896A8902D70F6C67B60049587D2C`), test restore `RESTORE TEST PASSED`: yes (AUTO, self-test 7/7; 105 file hashes match), restored schema `ok 46` (`70_LOGS/v1126_backup_testrestore.txt`, `v1126_backup_testrestore_selftest.txt`, `v1126_backup_now.txt`) |
| Accepted defects and WATCH LIST | Audit r2 LOW 1 (`AUDIT_20261122_v1126_r2.md`): `task_step.evidence` and the run report keep read-message headers (v1.1.20 design; CJ decides separately). Audit r2 LOW 2: 4 legacy live rows hold sender/subject (1 agent operation row, 2 proposal rows, 1 scan row); the scrub is CJ's (D130), not done. Audit r2 LOW 3: one timing failure in `test_private_activation` in full run 1 (alone 3/3, run 2 clean). The spam-move switch stays OFF (CJ's, D130); real Gmail SPAM+INBOX move/undo, real 404 after purge, the judge on real mail and the send click are UNVERIFIED (fakes only). v1.1.23 audit LOW 1 (a changed local model digest can be used until the next `models_job` snapshot). gpt-oss:20b reasons inside the 1024-token budget; default stays qwen3:14b. Renderer fallback on a no-GPU machine unit-tested only. The CPU recorder is not part of D4 (runs beside it, D130). Open WATCH LIST items (RESUME) stay on watch, including item 8 (dashboard stall under test load). |
| Gmail and Calendar mutation gates | OFF before install, 2026-11-22: not stored settings; `_gmail_mutations_enabled` and `_calendar_mutations_enabled` are only read with a False default and never assigned in `20_SRC` at `23b42dc` (`git grep`); must be OFF after |
| Private access (enabled, port) | off, 8766 (`70_LOGS/v1126_preinstall_state.txt`) |
| Recovery | P-10 blob `a9940ad288a64c1fbfa0c92ccfc5c28795f127df` (SHA-256 `50B5FD73EEE355855DDE98A54EDB688132A378BC543FC528B221D5075F85587C`), P-11 blob `f7156e78aeb348b2572e53d68cea3fb134d83e40` (SHA-256 `B88A162877F0FB73BDFA540E09D6DD6805306E750D720C4AA5CEA0ED66DF156A`); tools preflight blob `f389655ef45f258a6ce499f5136c6f5c85e9833b`; key present: `jarvis doctor` says the backup key is stored and the 8c AUTO test-restore opened the backup with it (`70_LOGS/v1126_step8d_doctor.txt`); password-manager entry: CJ only, not checked | 
| Expiry | Single use. Void on Apply start, end of the signing day, or any change to the tag, manifest, state above, backup, or either playbook. |

Approved under D130 (CJ standing approval via chat 2026-11-22: D117/D123/D125/D127 terms carried to the v1.1.26 install; no manual signature).   Date and time: 2026-11-22 (filled by the builder)   Text approved: request blob 8149315fe621ff6d7b06bc551b2018ee22354f63, SHA-256 12BBFB75D57FDF60CB3E63ABBAFE5328726502C8C81A4AC3F8889969F9A79D50; P-10 blob a9940ad288a64c1fbfa0c92ccfc5c28795f127df, SHA-256 50B5FD73EEE355855DDE98A54EDB688132A378BC543FC528B221D5075F85587C; P-11 blob f7156e78aeb348b2572e53d68cea3fb134d83e40, SHA-256 B88A162877F0FB73BDFA540E09D6DD6805306E750D720C4AA5CEA0ED66DF156A.
