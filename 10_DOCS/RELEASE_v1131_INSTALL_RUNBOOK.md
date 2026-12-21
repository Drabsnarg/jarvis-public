# v1.1.31 install runbook and approval request

**PREPARED ONLY. Nothing here has been run, and nothing here authorizes a tag or an install.**

Written 2026-11-30 by Claude Code (builder), docs-only, from the v1.1.30 form of this file (`7fe9369`, via `70_LOGS/v1131_make_docs.py`), with the release-specific prose rewritten by `70_LOGS/v1131_runbook_edit.py`. **v1.1.30 is live, healthy and workflow ACCEPTED** (installed 2026-11-30 12:59-13:29 EST under D145, `50_HANDOFF/HANDOFF_20261130_v1130_install.md`). **v1.1.31 = v1.1.30 + the Claude subscription lane as main brain** (D142 built, D144's v1.1.30 scope items 1-6, D145). **No migration: schema stays 47.** Standing approval: **D145** (CJ via chat 2026-11-30 11:16 EST: D144's unattended terms, D117's, carry to v1.1.30 and v1.1.31; no manual signature; P-10 pre-authorized only for an unhealthy install or a failed step 11). Release class is **Full** (D92): the qualified-tag path. Do not pass `-ExpeditedLocalInstall`.

Labels: **CONFIRMED** (seen), **UNVERIFIED** (read in code or docs, not run), **HYPOTHESIS**. Every value written as `⟨FILL AT RELEASE⟩` is not known yet. It is filled from a real read at the step named next to it, never guessed.

## What is different from v1.1.30 (the live release), in plain words

1. **The database does not change: schema 47 -> 47.** `git diff 7fe9369 ef428db -- 20_SRC/jarvis_engine/db.py` is empty (CONFIRMED 2026-11-30). So a rollback to v1.1.30 is expected to be **code-only**: `Invoke-JarvisDbRestoreIfNeeded` restores only when the live schema differs from the matched pre-install backup's; both read 47, so `database: unchanged` is expected, rows written after the install are KEPT and the pause state is not changed (P-10 section 0; code read CONFIRMED, real install UNVERIFIED).
2. **Product code (`git diff --name-only 7fe9369 ef428db -- 20_SRC`):** engine `wrapper.py` (mail reaches only the Claude subscription lane or local; claude_first falls back on caps; every attempt records its queue wait), `subscription_lanes.py` (the Claude lane admits mail; Codex and unknown taint refuse), `lanes.py` (`mail_ok`, mail-aware private chain), `brain.py` (mode `claude_first`, `effective_chains`), `agents.py` (agent model `claude_first`), `agent_tools.py` (spam judge local only), `cited_research.py` (model-written questions route on the D143 lanes; the Desk accepts a private question), `trace.py` (`timing`); GUI `runtime.py`, `server.py` and `static/` `settings.js`, `calls.js`, `agents.js`, `agent-console.js`; `registry.json` (8 sha256 re-pins). No migration, no send path, no delete, no spend, no release-tool or installer change; no setting changed by the builder (audit `AUDIT_20261130_v1131.md` READY at `ef428db`, 1 LOW).
3. **Tests:** new `test_v1131_claude_brain.py` (30); six older tests updated on purpose for D142 / D144 / D145 (`test_v1129c_private_research`, `test_v1129_research`, `test_v1120_s1_fix2`, `test_v1122_fixround`, `test_v1123`; each commented). D4 runs **2697** tests.
4. **The pre-install database backup is mandatory.** It is taken before the install and it is test-restored, not just present (step 8c). If it cannot be made and checked, there is no install. It is schema 47, the same schema v1.1.31 runs on.
5. **Full suite.** ONE Full suite on a fresh clone of the audited commit `ef428db`, Normal priority, recorder on: `Ran 2697`, `OK (skipped=17)`, exit 0 (`70_LOGS/v1131_full_clean.txt`, SHA-256 `97272303A7EBADB9C2F91D0CC5225977AC80BF03CBA71075984F02F824FAC799`; recorder 0/160 healthz missed, heartbeat max 16.4 s, peak CPU 47.2 %; Edge on the Quadro RTX 5000, D3D11, 0 fallback). The install's D4 runs the same suite again at the tag.
6. **The rollback target is read from the live machine at install time.** The expected answer is v1.1.30, but this document does not decide it. The read does (step 8b).
7. **The install scripts did NOT change after v1.1.28; `30_SCRIPTS` did not change after v1.1.29.** `git diff --name-only ba2c2e0 ef428db -- 30_SCRIPTS` is empty, and every install / recovery script has the same blob as at `7fe9369` (checked by the generator, CONFIRMED 2026-11-30). So the v1.1.31 preflight is the v1130 preflight with **only the `20_SRC` tree pin** changed (`20_SRC` = `1314858ffe60a05a3de88cd114539c71a19a1389`; `30_SCRIPTS` = `24b0069abf3e1c68ad7259015d794f0f0eb59c4d` unchanged).
8. **Beside the Apply (D145):** `40_TESTS/suite_cpu_recorder.py record` runs as a separate process writing `70_LOGS/v1131_d4_cpu.csv`, and `healthz` is polled every 30 s during D4. Neither touches the installer. The install runs unattended (D145); CJ may be using the PC.
9. **Open, CJ's (D145):** the spam-move switch stays as CJ set it (ON for spam-filter since 2026-11-25); schedules, grants, the Claude / Codex lane caps (0), the brain mode and the research-helper's `model local` setting are not changed by this install; the centerpiece setting is not changed; the 4 legacy live rows are not scrubbed.


## Facts and placeholders

| Item | Value | Label |
|---|---|---|
| Proposed version | `v1.1.31` (D140, D141, D143, D144, D145) | CONFIRMED 2026-11-30 |
| Last installed tag | `v1.1.30`, tag commit `7fe936983c901f01f510d3342a42a18847abdb0a`, tag object `c206f65c2850dbb90930fb0d3b973bf7a647c909`, live, healthy and workflow ACCEPTED (D145, `history.json` 2026-11-30). | CONFIRMED 2026-11-30 |
| `<SOURCE_SHA>` (final source) | `ef428db1e6a69ac1f10047c0b64eba6c2bc2d13f`: `jarvis_release.audit_facts()` on the audit = `('READY', 'ef428db1e6a69ac1f10047c0b64eba6c2bc2d13f')`, last line `VERDICT: READY` (checked again at the tag, `70_LOGS/v1131_tag.txt`); no change in `20_SRC`, `30_SCRIPTS` or `40_TESTS` after it (`git diff --name-only ef428db HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` empty). | CONFIRMED 2026-11-30 |
| `<AUDIT_FILE>` | `60_AUDIT/AUDIT_20261130_v1131.md` (Codex `gpt-6-sol`, effort medium, builder-launched under D145 with `--sandbox workspace-write`; Codex committed it in its own local clone as `18ba372` because its sandbox cannot write the main `.git` or reach GitHub; the builder fast-forwarded main to that commit and pushed it unchanged; blob `e07ab16aa752bb706ae60227bd81f2c4856bc3f3`), verdict READY, 1 LOW (logged, not fixed). | CONFIRMED 2026-11-30 |
| `<TESTS_N>`, `<FULL_RESULT>` | `2697`: the Full suite on a clean clone of `ef428db` (the audited commit; the tag adds docs only): `Ran 2697 tests`, `OK (skipped=17)` (`70_LOGS/v1131_full_clean.txt`). | CONFIRMED |
| `<TAG_COMMIT>`, `<TAG_OBJECT>`, `<MANIFEST_SHA256>` | `f2242094f71d708814c78bed24cdd9e850d66c69`, `c24191d816c3107e6a11aaef521bcf439ef6e091`, `AAE32A5A2CB2BB7DBE1B237086442ED936EC19905A786858E9C3786A8A8A9592` (`70_LOGS/v1131_tag.txt`, `v1131_identity.txt`) | CONFIRMED 2026-11-30 |
| `<ROLLBACK_TARGET>` | Whatever `C:\Jarvis\current\RELEASE.json` says is installed **at install time**. Expected: `v1.1.30` / `7fe936983c901f01f510d3342a42a18847abdb0a`. **Verified at step 8b; the live read wins over this table.** | UNVERIFIED |
| Schema | Installed is expected to be **47** (read at step 8b). The candidate is **47** too (no migration, item 1): after the install the live schema reads `ok 47` and the matched pre-install backup `ok 47`. | UNVERIFIED until step 8b and step 11 |
| Gmail and Calendar mutation gates | OFF. Install must not change them. | Check at step 12 |
| Service pins | Read from the staged `registry.json` at step 6. `registry.json` changed in v1.1.31 (8 sha256 values re-pinned at `ef428db`), so the values differ from v1.1.30's `0D3AC05F...2E74`; the read decides. | Step 6 |
| Staging folders | `C:\Jarvis\releases\.staging-v1.1.23`, `.staging-v1.1.29` and their `scratch\u4-*` folders are left untouched (none blocked the v1.1.30 install). The v1.1.31 Apply stages to `.staging-v1.1.31`. | Step 8b |

## Pre-install check items (carry into step 8; do not explain away)

1. **No migration means a code-only rollback.** Rollback to `<ROLLBACK_TARGET>` after v1.1.31 has started is expected to switch code only (`database: unchanged`): rows written after the install are KEPT and the pause state is not changed (P-10 section 0). A `database: restored` result is unexpected (the live schema differed from the backup's): stop and report. Under D145, P-10 is pre-authorized only for an unhealthy install or a failed step 11.
2. **Which backup does a rollback use?** None is expected to be restored (item 1). The matched `jarvis_<time>_pre-v1.1.31.db` (+ `.manager.zip`) that Apply makes at step D7 (it stops Jarvis first, so it is consistent) is still the file `Invoke-JarvisDbRestoreIfNeeded` compares; schema 47. The encrypted `.jvbk` from step 8c is the independent second copy, proven restorable (schema 47). Both are needed; neither replaces the other.
3. **The install scripts did not change since v1.1.28 and `30_SCRIPTS` not since v1.1.29; the `20_SRC` tree did** (item 7), so the v1.1.31 recovery-tools preflight carries one new tree pin and the same blob pins. `RECOVERY_TOOLS_PREFLIGHT_v1131.ps1`, `RELEASE_v1131_STEP10.ps1` (tag, pins, names and the target v1.1.30 changed) and `BACKUP_TESTRESTORE_v1131_AUTO.ps1` were written 2026-11-30 under D145 (`70_LOGS/v1131_make_docs.py`). Check: `git diff --no-index` of each against its v1130 file at `7fe9369` shows only those lines.
4. **Rollback tools unchanged.** `30_SCRIPTS/rollback-jarvis.ps1`, `jarvis-deploy-lib.ps1`, `jarvis_release.py` and `manager-recovery.py` have the same blobs at `ef428db` as at `7c425c0` (58920df7, 107ed35c, 35a5616f, 280d1bb9; CONFIRMED 2026-11-30). Re-check at the tag commit.
5. **Outbound behavior new over v1.1.30:** none by default. With CJ's settings (Claude cap > 0 and claude_first), chat, planner (inbox-watcher included) and research calls go to CJ's own `claude -p` subscription first, then the built-in Groq where a lane lists it (never mail), then local; mail text reaches only Claude or local. The live Claude cap is 0 and the brain modes / agent models are CJ's (not changed by this install), so live behavior stays local until CJ changes them. No new Gmail write, send path, delete or spend.
6. **WATCH LIST** items (RESUME.md) stay on watch after install. List the open ones in the request under accepted defects.
7. **Inconsistency to re-check:** in v1.1.24 to v1.1.28 the `RELEASE.json` `"current"` field recorded the rollback target at plan time (explained in the signed v1.1.24 request). At step 8b, read it again and confirm the same meaning before relying on it.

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
| 7 | Tools clone with a v1.1.31 preflight | Builder |
| 8 | Dry run, target, rollback target, **mandatory backup and test restore**, recovery key | CJ authorizes; builder runs; CJ for key |
| 9 | Signed request, playbooks signed | CJ |
| 10 | Final check, then Apply | CJ |
| 11 | Post-release verification | CJ authorizes; builder runs |
| 12 | Handoff, RESUME, RELEASES | Builder |

## Step 1: freeze and the Full suite (done)

Done before this runbook (CONFIRMED, build handoff `50_HANDOFF/HANDOFF_20261130_v1131_build.md`): ONE Full suite on a fresh clone of the audited commit `ef428db`, Normal priority, recorder on: `Ran 2697`, `OK (skipped=17)`, exit 0 (`70_LOGS/v1131_full_clean.txt`, SHA-256 `97272303A7EBADB9C2F91D0CC5225977AC80BF03CBA71075984F02F824FAC799`; recorder 0/160 healthz missed, heartbeat max 16.4 s, peak CPU 47.2 %; Edge on the Quadro RTX 5000, D3D11, 0 fallback).

- `<TESTS_N>` = **2697**, the real run's total at the audited commit; nothing in `40_TESTS` changes after it.
- D4 compares its `Ran N` with the tag's `Tests: N` exactly (`jarvis-deploy-lib.ps1:119`, CONFIRMED by code read), so a wrong count stops D4 before install.
- **Stop:** any later change in `20_SRC`, `30_SCRIPTS` or `40_TESTS`.


## Step 2: audit

Done: Codex audited `ef428db` from the build handoff and wrote `<AUDIT_FILE>` (`60_AUDIT/AUDIT_20261130_v1131.md`, READY, 1 LOW). The parser in `30_SCRIPTS/jarvis_release.py` needs:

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
git tag -a v1.1.31 $c `
  -m "JARVIS v1.1.31" `
  -m "<one-paragraph summary: subscription AI lanes (claude -p, codex exec; caps 0 until CJ sets them), keep_alive follows the host, older-draft refusal, spam skip-already-labelled, schedule-fits-cap, built-in search routing. Known defects accepted by CJ: list them.>" `
  -m "Clean-copy regression: <TESTS_N> run, <skipped> skipped, no failures or errors." `
  -m "Audit: <AUDIT_FILE>" `
  -m "Tests: <TESTS_N>"
git cat-file -t v1.1.31
git cat-file -p v1.1.31
python -I -B $tool qualify --repo $repo --tag v1.1.31
git push origin refs/tags/v1.1.31
```

(`$tool` and `$repo` come from step 7. Run the tag block only after the step 7 tools clone exists, or use the T: copy of `jarvis_release.py` for `qualify` as v1.1.28 did; say which in the log.) **Expected:** rev-parse prints the SHA; merge-base exit 0; diff prints nothing; cat-file exit 0 and `tag`; `qualify` prints one JSON line; push reports `[new tag]`.

- **Who:** CJ authorizes; the release owner runs it.
- **Stop:** any other result. If `qualify` refuses, do not push. Never `--force`. A wrong unpushed tag goes to CJ.
- **Send back:** the console output and `git rev-parse v1.1.31` (`<TAG_OBJECT>`).

## Step 5: remote qualification

```powershell
python -I -B $tool qualify --repo $repo --tag v1.1.31 --remote-check
$LASTEXITCODE
```

**Expected:** exit 0 and one JSON line with the tag, `<TAG_COMMIT>`, `<SOURCE_SHA>`, `<AUDIT_FILE>` and `<TESTS_N>`. **Stop:** any `REFUSED:` line. Save as `70_LOGS/v1131_qualify_remote.txt`.

## Step 6: identity

```powershell
git rev-parse v1.1.31 "v1.1.31^{commit}" "v1.1.31^{tree}"
$r = Join-Path $env:TEMP ('jx-v1131-id-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
New-Item -ItemType Directory $r | Out-Null
python -I -B $tool stage --repo $repo --tag v1.1.31 --root $r
python -I -B $tool verify --dir "$r\releases\.staging-v1.1.31"
(Get-FileHash "$r\releases\.staging-v1.1.31\MANIFEST.json" -Algorithm SHA256).Hash
Get-ChildItem $r -Recurse -Force -Attributes ReparsePoint | Select-Object FullName
```

**Expected:** `STAGED`, `VERIFIED`, the hash (`<MANIFEST_SHA256>`), empty reparse list. Read the file count and the service pins from the staged `registry.json` and record them. **Do not delete the folder until the values are saved**; delete only if the reparse list is empty, otherwise report. Save as `70_LOGS/v1131_identity.txt`.

## Step 7: tools clone and preflight

**Prerequisite:** `10_DOCS/RECOVERY_TOOLS_PREFLIGHT_v1131.ps1` and `10_DOCS/RELEASE_v1131_STEP10.ps1`, written 2026-11-30 from the v1130 files: trees `30_SCRIPTS` = `24b0069abf3e1c68ad7259015d794f0f0eb59c4d` (unchanged), `20_SRC` = `1314858ffe60a05a3de88cd114539c71a19a1389` at `ef428db1e6a69ac1f10047c0b64eba6c2bc2d13f` (CONFIRMED by `git rev-parse`). Tools pin: `ef428db` until the tag, then one docs-only re-pin to the tag commit `<TAG_COMMIT>`. The preflight is run from `$repo`, never from `$clone`, in every `-Mode Check`.

Run the launch check (P-08 step 0: a Windows PowerShell window with PowerShell 7 module paths first cannot find `Get-FileHash`), then:

```powershell
$repo = 'T:\010_AITOOLS\JARVIS-ENGINE'
$pin  = 'f2242094f71d708814c78bed24cdd9e850d66c69'   # the tag commit, <TAG_COMMIT> (re-pin ba025ee)
(Get-Volume -DriveLetter T).FileSystemLabel
git -C $repo hash-object 10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1131.ps1
$out = powershell -NoProfile -ExecutionPolicy Bypass -File "$repo\10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1131.ps1" -Mode Clone -Commit $pin
$out; $LASTEXITCODE
$base = @($out)[-1]; $clone = "$base\repo"; $tool = "$clone\30_SCRIPTS\jarvis_release.py"; $post = "$clone\10_DOCS\P03_POST_CHECKS.py"
```

**Expected:** the label `AITOOLS`, the pinned blob, the folder as the last line, exit 0. **Stop:** any `PREFLIGHT STOP:` or other exit. Before steps 8 and 10, clear and scan T: with `10_DOCS/RECOVERY_CLEAR_T_CACHES.ps1` then `-Mode ScanT`; re-read its pinned blob at the final source SHA (UNVERIFIED that it is unchanged).

`INSTALLED_STATE_CHECK_1-6.py` and `P03_POST_CHECKS.py` are unchanged since `7c425c0` (CONFIRMED, blobs at `ef428db` equal `7c425c0`'s, 2026-11-30); they ran at v1.1.28's step 11 on schema 47 (live) and 46 (backup). Their expectations with both at 47 are UNVERIFIED until step 11. Read them at the tag commit before use.

## Step 8: dry run, target, rollback target, backup, key

**8a. Dry run.** Clear and scan first. Dry run is the default.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.1.31 *> T:\010_AITOOLS\JARVIS-ENGINE\70_LOGS\v1131_dry_run.txt
$LASTEXITCODE
```

**Never add `-Apply` here.** **Expected:** `[OK]` preflight lines, `v1.1.31 qualifies (Tests: <TESTS_N>; <AUDIT_FILE>)`, `Found: current release <ROLLBACK_TARGET>`, an upgrade plan, `DRY RUN: nothing was changed`. **Stop:** exit 1 or 2, any `[STOP]`, `STOPPED:` or `INSTALL REFUSED:`, or a current release that is not what step 8b records.

**8b. Target and rollback target (live read, decides the rollback target).** Under D145 the builder runs the reads read-only (they read `C:\Jarvis`). Record `nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv`, `ollama ps` / `ollama list` (names and digests), and OLLAMA_NUM_PARALLEL / OLLAMA_KEEP_ALIVE (expected 1 and 24h, recorded, not changed) in `70_LOGS/v1131_step8b_gpu.txt`. Also record that `C:\Jarvis\releases\.staging-v1.1.23`, `.staging-v1.1.29` and `C:\Jarvis\releases\v1.1.31` exist or not (the first two are left untouched unless `.staging-v1.1.29` blocks the dry run, then D145's move applies; the third must be absent).

```powershell
python -I -B $tool current --root C:\Jarvis
python -I -B $tool previous --root C:\Jarvis
python -I -B $tool verify --dir C:\Jarvis\current
Get-Content C:\Jarvis\current\RELEASE.json -Raw
(Get-FileHash C:\Jarvis\current\MANIFEST.json -Algorithm SHA256).Hash
Get-Content C:\Jarvis\releases\history.json -Raw
python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py" > 70_LOGS\v1131_preinstall_state.txt 2>&1
python -I -B $post >> 70_LOGS\v1131_preinstall_state.txt 2>&1
python -I -B $tool schema --file C:\Jarvis\home\data\jarvis.db
```

**Expected:** `current` prints the tag the dry run found. `<ROLLBACK_TARGET>` is **the tag and commit in `RELEASE.json` as read here**, and goes into the request from this read, not from this document. Today's expectation is `v1.1.28` / `7fe936983c901f01f510d3342a42a18847abdb0a`; if the read says anything else, **stop and tell CJ** before going on. `verify` prints `VERIFIED`; `schema` prints `ok <installed schema>` (expected `ok 47`). Record the target's manifest SHA-256. **Stop:** any mismatch between `current`, `RELEASE.json` and the dry run, or an unexplained `"current"` field (check item 7).

**8c. MANDATORY: take the backup, then prove it restores.** No install without both parts.

1. **Make a fresh encrypted backup now**, after the last change to live data you care about, with Jarvis running normally: CJ runs `C:\Jarvis\bin\jarvis.cmd backup-now` (`jarvis backup-now`, "one encrypted backup now (D30), exactly as the nightly job does"; invocation UNVERIFIED for this release). It writes `C:\JarvisBackup\jarvis-backup-<date>-<time>.jvbk`. Confirm the new file's name and time:

```powershell
Get-ChildItem C:\JarvisBackup -Filter 'jarvis-backup-*.jvbk' | Sort-Object Name | Select-Object -Last 3 Name, Length, LastWriteTime
```

2. **Test-restore that exact file into a scratch folder.** CJ runs the BACKUP_TESTRESTORE pattern (it needs the recovery key, so agents never run it):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\10_DOCS\BACKUP_TESTRESTORE_v1131_AUTO.ps1 -File C:\JarvisBackup\<the file from part 1>
```

   It checks the backup's tag before writing anything, decrypts into a new scratch folder, checks every SHA-256 in the bundle, runs `schema` on the database copy, deletes the plain copy, and checks the `.jvbk` is unchanged. It never touches live data. It ends `RESTORE TEST PASSED` (exit 0) or `FAILED` / `REFUSED` (exit 1). Under D145 the builder runs `BACKUP_TESTRESTORE_v1131_AUTO.ps1` (the v1128 AUTO script used at the v1.1.28 install, from the v1.1.22 one audited READY with v1.1.22, with tag, pin and names changed only). Its self-test `BACKUP_TESTRESTORE_v1131_AUTO_SELFTEST.ps1` runs on synthetic backups first.

3. **Expected:** `RESTORE TEST PASSED`, the restored database `ok 47` (equal to step 8b's live read), and the same file name as in part 1. **Stop:** anything else. Do not install on an untested backup.

4. The matched `jarvis_<time>_pre-v1.1.31.db` that Apply makes at step D7 is the file a rollback compares (and would restore only if the schemas differed). It cannot exist yet; step 11 checks it. Its schema must read `ok 47` (v1.1.31 adds no migration).

**8d. Recovery key: CJ only.** Confirm the password-manager entry exists without revealing it. Run `C:\Jarvis\bin\jarvis.cmd doctor` and read `the backup key is stored` and `last good backup`. **Send back only:** entry present yes/no, key stored yes/no, last good backup date. **Stop:** either is no. (The restore test in 8c already proves the key opens the file; this checks the entry is where CJ expects.)

## Step 9: signed request and playbooks

Under D145 there is no manual signature: the request below and the two playbooks (`RECOVERY_PLAYBOOK_P10_ROLLBACK_v1131.md`, `RECOVERY_PLAYBOOK_P11_FAILED_APPLY_v1131.md`) are filled from real reads and their signature lines read "Approved under D145 (CJ via chat 2026-11-30 11:16 EST: D144's unattended terms, D117's, carried to the v1.1.31 install; no manual signature)". `SIGN_v1131.ps1` does not exist and is not needed. P-10 section 0 states what a rollback does for this release (code-only expected).

## Step 10: final check, then Apply

Run from CJ's own non-elevated PowerShell on the local PC, in the step 7 window. Run clear and scan, `-Mode Check -Base $base -Commit $pin`, `qualify --remote-check`, `current` (must equal `<ROLLBACK_TARGET>`), `verify` on it, the 8c backup file still present and unchanged, and `Test-Path C:\Jarvis\releases\v1.1.31` (must be False). `10_DOCS/RELEASE_v1131_STEP10.ps1` (written 2026-11-30 from the v1129 script, tag, pins and names changed only, target still v1.1.28; every check kept) scripts them; the v1129 script pins the v1.1.29 tag and would refuse. Apply is:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.1.31 -Apply
$LASTEXITCODE
```

Do not add `-ExpeditedLocalInstall`, `-ScopedFullDeferral` or `-FrozenCommit`. **Run it once. Do not run it a second time, whatever it prints.**

**Beside the Apply (D145), two separate processes started just before 10b, stopped after it; neither is part of the installer:** (1) a `healthz` poll of the live dashboard every 30 s to `70_LOGS/v1131_d4_healthz_poll.txt` (status, time, heartbeat age); (2) `python -B 40_TESTS\suite_cpu_recorder.py record --out 70_LOGS\v1131_d4_cpu.csv --src 20_SRC --stop-file <file>` from the T: checkout (10 s rows; the D4 window is cut from the CSV by the D4 start/end times in the Apply output) (read-only on `C:\Jarvis\home\data\jarvis.db`, `mode=ro`). Compare against the build run (`v1131_suite_cpu.csv`: 0/160 healthz missed, beat max 16.4 s, peak CPU 47.2 %) and the v1.1.30 D4 (`v1130_d4_healthz_poll.txt`: 61/61 = 200, beat max 21.0 s).

- **Read the lines, not the exit code.** Required: `DEPLOYED v1.1.31`, `INSTALLED: YES`, `STARTED: YES`, `HEALTHY: YES`. Exit codes (from v1.1.28, re-read in the changed `jarvis-install-lib.ps1`): 0 all good; 3 means `HEALTHY` was not YES; 4 means the workflow acceptance is pending or not recorded. Health waits up to 420 s.
- **Acceptance prompt:** the installer asks `enter ACCEPTED: <what you verified>`. CJ types it only after exercising the installed workflow. Blank is allowed and leaves the install healthy but incomplete (exit 4).
- **D4** runs the release's own suite; it must print the same total as `<TESTS_N>` and an `OK` line.
- **Stop:** `DEPLOY FAILED (...)`, `INSTALL REFUSED`, `recovery FAILED`, any line not YES. Keep the output, do not retry. A failed Apply uses up v1.1.31 (the release folder blocks a re-run, and tags never move).
- **Which playbook:** `DEPLOY FAILED` at D6, D7 or D8 -> P-11. Install finished but `HEALTHY: NO` or step 11 fails -> P-10. A D9 failure ran the installer's own automatic recovery; neither playbook applies; report. Anything else: stop, take no pre-approved action, report.
- **After the install, new data starts to pile up.** From the first start, every task, send card and memory row Jarvis writes exists only in the v1.1.31 database. The longer v1.1.31 runs, the more a rollback loses. If CJ is going to roll back, earlier is cheaper.

## Step 11: post-release verification

Read-only, tools clone. Save as `70_LOGS/v1131_postinstall_state.txt`.

```powershell
python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py" > 70_LOGS\v1131_postinstall_state.txt 2>&1
python -I -B $tool current --root C:\Jarvis
python -I -B $tool previous --root C:\Jarvis
python -I -B $tool verify --dir C:\Jarvis\current
python -I -B $tool verify --dir C:\Jarvis\releases\<ROLLBACK_TARGET>
$bk = @(Get-ChildItem C:\Jarvis\backups -Filter 'jarvis_*_pre-v1.1.31.db' | Where-Object { $_.Name -match '^jarvis_.+_pre-v1\.1\.31\.db$' })
$bk.Count
python -I -B $tool schema --file $bk[0].FullName
python -I -B $tool schema --file C:\Jarvis\home\data\jarvis.db
```

| Check | Required |
|---|---|
| `current` | `v1.1.31`; `RELEASE.json` tag, commit `<TAG_COMMIT>`, audited `<SOURCE_SHA>`, tests `<TESTS_N>` |
| Manifest | `VERIFIED`; hash equals `<MANIFEST_SHA256>`; service pins match step 6 |
| `previous` | `<ROLLBACK_TARGET>`; it verifies |
| Schema | live `ok 47` (no migration); matched backup `ok 47` (the installed schema read at step 8b). |
| Matched backup | exactly one `.db`, its `.manager.zip` beside it |
| 8c backup | the `.jvbk` from step 8c is still present and its file size unchanged |
| Health | `core_start` shows `release=v1.1.31`, task running, `healthz` 200, no failed marks (CJ health-check-after-load rule) |
| Gates | Gmail and Calendar mutation gates still OFF (read from settings, not from this document) |
| `history.json` | exactly one new `switch` entry for `v1.1.31`, plus one `workflow_acceptance` entry when ACCEPTED was typed |
| Private access | enabled flag and port equal the request's recorded values |
| Sends | no email sent by the install or the first run; send cards, if any, are proposals waiting for CJ |
| Spam-filter answer (CJ rule 2026-11-17) | after the spam-filter's first live run, its answer text passes the claims gate: no `Not done:` note on any claim (every labelled/archived/proposed claim backed by the task record) |
| Tree re-verify AFTER the live checks (CJ rule 2026-11-17) | `python -I -B 30_SCRIPTS\jarvis_release.py verify --dir C:\Jarvis\current` prints `VERIFIED`, and a file-level diff of `C:\Jarvis\current\20_SRC` against `MANIFEST.json` shows no extra, missing or changed file (no `.pyc`) |

Under D145, P-10 is pre-authorized only for an unhealthy install or a failed step 11 row; an agent or plan failure in the live checks is not a rollback trigger (acceptance stays pending, a fix plan is written). No ad-hoc fix and no second install.

## Step 11b: v1.1.31 live checks (D145)

Run after step 11 passes, one at a time; check `healthz`, the dashboard and failed marks after each, and save each output
to `70_LOGS/v1131_live_<n>.txt`. No mail text is printed in any log; no send without CJ's click; $0 spend.

| # | Check | Pass |
|---|---|---|
| 1-3 | Version, `healthz`, `jarvis doctor` | v1.1.31; 200; "nothing wrong" |
| 4 | Settings unchanged by the install | route facts before = after (Claude / Codex caps, brain modes, agent models, private access); record whether the Claude cap is > 0 (CJ's) |
| 5 | Effective chain per job | `/api/brain/status` `jobs` lists chat, each planner, research public / private / private+mail, spam judge (local), support check (local); mail chains hold only claude / local |
| 6 | Claude cap > 0 (CJ set it): live proof through Claude, read-only, no sends | one chat question, one planner run, one inbox-watcher run, one Deep research question; record lane, queue wait, model time and fallbacks per call (`trace.timing`); compare the Deep research with the v1.1.29 local results |
| 6' | Claude cap 0 (CJ has not set it): the fallback chain | record that the cap is 0 (CJ-only setting); show from `call_log` / `trace.timing` that live calls fell back past Claude (refused_disabled) to the next in line and answered (local), with no failure caused by the change |
| 7 | Scheduled spam-filter and inbox-watcher runs on v1.1.31 | done/ok; spam judge on local only; no gmail op null / bad_op; no mail text reached any provider but claude / local (call_log providers of the runs) |
| 8 | Send cards, spam switch, failed tasks | nothing sent; switch unchanged; no new failed task caused by the release |
| 9 | Health at the end | `healthz` 200, no failed marks, tree re-verify `VERIFIED` (no `.pyc`) |


All pass: ACCEPTED for v1.1.31 (D145 terms); the schedules are kept as they are. A real fail: no rollback unless unhealthy, no second Apply; acceptance stays pending and a fix plan is written.

## Step 12: records

Write `50_HANDOFF/HANDOFF_<YYYYMMDD>_v1131_install.md` (changes, evidence, CONFIRMED vs UNVERIFIED, known issues). Update `RESUME.md`, `10_DOCS/RELEASES.md`, commit, push, confirm the push.

---

# CJ release approval request

**Filled 2026-11-30 by the builder from real reads (D145).** Still invalid until CJ confirms the key (step 8d), signs, and step 10 re-checks fresh state. It approves one install of the exact release below, once.

| Field | Value |
|---|---|
| Release class | Full (D92), qualified-tag path |
| Audited commit (final source) | `ef428db1e6a69ac1f10047c0b64eba6c2bc2d13f` |
| Tag, commit, object | `v1.1.31`, `f2242094f71d708814c78bed24cdd9e850d66c69`, `c24191d816c3107e6a11aaef521bcf439ef6e091` (`70_LOGS/v1131_tag.txt`; local qualify before push and `--remote-check` exit 0) |
| Audit | `60_AUDIT/AUDIT_20261130_v1131.md`, verdict READY, 1 LOW (logged, not fixed) (Audited HEAD `ef428db1e6a69ac1f10047c0b64eba6c2bc2d13f`; Codex `gpt-6-sol` under D145, committed by Codex as `dedfb59` in its local clone, pushed unchanged by the builder) |
| Suite | ONE Full suite on a fresh clone of the audited commit `ef428db`, Normal priority, recorder on: `Ran 2697`, `OK (skipped=17)`, exit 0 (`70_LOGS/v1131_full_clean.txt`, SHA-256 `97272303A7EBADB9C2F91D0CC5225977AC80BF03CBA71075984F02F824FAC799`; recorder 0/160 healthz missed, heartbeat max 16.4 s, peak CPU 47.2 %; Edge on the Quadro RTX 5000, D3D11, 0 fallback); `<TESTS_N>` = 2697 |
| Manifest SHA-256 / pins | `AAE32A5A2CB2BB7DBE1B237086442ED936EC19905A786858E9C3786A8A8A9592`, file count `559` / `registry.json` SHA-256 `B207269AC1814D011873051A8B51A53D07DBDB59374C46DA4FA6BC58947B3C15` (re-pinned at ef428db) (`70_LOGS/v1131_identity.txt`) |
| Dry run (step 8a) | exit 0; `v1.1.31 qualifies (Tests: 2697; 60_AUDIT/AUDIT_20261130_v1131.md)`; `Found: current release v1.1.30`; `DRY RUN: nothing was changed` (`70_LOGS/v1131_dry_run.txt`, `v1131_step7_8a.txt`) |
| Target (fresh, step 8b) | `v1.1.30`, `7fe936983c901f01f510d3342a42a18847abdb0a`, schema ok 47, integrity ok, healthz 200, failed_marks [] (17:46 EST), doctor nothing wrong (`70_LOGS/v1131_step8b_reads.txt`, `v1131_preinstall_state.txt`, `v1131_step8d_doctor.txt`, `v1131_health_after_suite.txt`); GPU Quadro RTX 5000 15360 MiB, driver 621.24, gpt-oss:20b loaded 100% GPU, NUM_PARALLEL 1, KEEP_ALIVE 24h (`v1131_step8b_gpu.txt`); spam-move switch ON for spam-filter (CJ's), schedules + grants fingerprint `5da86aaa...` (`v1131_state_before.txt`); Claude / Codex lane caps 0, brain mode auto (chat / research local), research-helper `model local` (`v1131_route_facts_before.txt`, `v1131_state_before.txt`) |
| Rollback target (fresh, from `C:\Jarvis\current\RELEASE.json`, step 8b) | `v1.1.30` / `7fe936983c901f01f510d3342a42a18847abdb0a` (live read) with `VERIFIED` and manifest SHA-256 `C66A1A6C2AA8D93FD630EFBF05FCC0250492F116127DDD09582D239BDD56C75D` |
| Schema change | none (47 -> 47). A rollback is expected to be code-only: `database: unchanged`, rows written after the install kept. Accepted: Approved under D145 (CJ via chat 2026-11-30 11:16 EST: D144's unattended terms, D117's, carried to the v1.1.31 install; no manual signature) |
| Mandatory backup (step 8c) | `.jvbk` file `C:\JarvisBackup\jarvis-backup-20261130-175459.jvbk` (5179784 bytes, SHA-256 `748717D701FF214D649D2FD80B97EC0ADA27A239BD4A1A7A3172DB28219AB860`), test restore `RESTORE TEST PASSED`: yes (AUTO, self-test 7/7; 427 file hashes match), restored schema `ok 47` (`70_LOGS/v1131_backup_testrestore.txt`, `v1131_backup_testrestore_selftest.txt`, `v1131_backup_now.txt`) |
| Accepted defects and WATCH LIST | Audit `AUDIT_20261130_v1131.md` LOW: recent-call timing shows no wait / model time when every provider of a call fails (display only; not fixed). Carried: `AUDIT_20261130_v1130.md` LOW (an invalid-op then unreadable step reply ends `step_check_failed`, not `no_valid_op`; no tool call either way); the HYPOTHESIS UI race in `showPanel` (`70_LOGS/v1130a_overlay_cause.md`); the support-check strictness (CJ decides); private-question classification is the existing heuristic (D143); the v1.1.27 audit LOW on the spam judge's hosted-provider snippets (moot now: the judge is local only); the 4 legacy live rows (scrub is CJ's). Rollback note: v1.1.30 reads a stored `claude_first` brain mode as Off (P-10). Open WATCH LIST items (RESUME) stay on watch. The CPU recorder and healthz poll are not part of D4. |
| Gmail and Calendar mutation gates | OFF before install, 2026-11-30: not stored settings; `_gmail_mutations_enabled` and `_calendar_mutations_enabled` are only read with a False default and never assigned in `20_SRC` at `f224209` (`git grep` at the tag: 0 assignments); must be OFF after |
| Private access (enabled, port) | off, 8766 (`70_LOGS/v1131_route_facts_before.txt`, read-only `engine_state` `private_access:settings`, values other than enabled/port not printed) |
| Recovery | P-10 blob `1a4cc635a3e9a468962544319e763165f55f5eeb` (SHA-256 `8DAA6A0767BD72F7398F2E4398AF8A6B94CC6878124F63672B281551F1987095`), P-11 blob `5b253a9ac35e7b60ef49e63d18c58fccd76f9f0e` (SHA-256 `8A1A2059B7B6F99A1316B2EADC79EB23CCEF46576268C2502F52F18E100DD6EF`); tools preflight blob `054f7b457ffe8d5d7bd4cbb15c2b1024d2e2a7b5`; key present: `jarvis doctor` says the backup key is stored and the 8c AUTO test-restore opened the backup with it (`70_LOGS/v1131_step8d_doctor.txt`); password-manager entry: CJ only, not checked | 
| Expiry | Single use. Void on Apply start, end of the signing day, or any change to the tag, manifest, state above, backup, or either playbook. |

Approved under D145 (CJ via chat 2026-11-30 11:16 EST: D144's unattended terms, D117's, carried to the v1.1.31 install; no manual signature).   Date and time: 2026-11-30 (filled by the builder)   Text approved: request blob 32864af7a05cc6f9ce288c62968907265d7e1c90, SHA-256 4FD684D864E640AAC3A87DBCA0CE27FB2EFF48EAA2F5806E35579C50DDFB50C8; P-10 blob 1a4cc635a3e9a468962544319e763165f55f5eeb, SHA-256 8DAA6A0767BD72F7398F2E4398AF8A6B94CC6878124F63672B281551F1987095; P-11 blob 5b253a9ac35e7b60ef49e63d18c58fccd76f9f0e, SHA-256 8A1A2059B7B6F99A1316B2EADC79EB23CCEF46576268C2502F52F18E100DD6EF.
