# v1.1.39 install runbook and approval request

**PREPARED ONLY. Nothing here has been run, and nothing here authorizes a tag or an install.**

Written 2026-12-11 by Claude Code (builder), docs-only, from the v1.1.38 draft of this file (`cf60752`) by `70_LOGS/v1139_make_docs.py`. **v1.1.37 is live, healthy and workflow ACCEPTED** (`50_HANDOFF/HANDOFF_20261207_v1137_install.md`). v1.1.38 was audited READY but its Apply was refused twice at D4; it is skipped, and its tag stays where it is. **v1.1.39 = v1.1.37 + F2 memory (v1.1.38, audited READY, never installed) + the D159 daily-driver set:** delegate-and-report from chat (D156), the morning brief, mail rules, rescue cards and the mail rule runner, `/research` with checked citations, push-to-talk voice. **Migrations 51 and 52: schema 50 -> 52.** Approval: CJ approved installing v1.1.39 on a READY audit in the project chat (RESUME D162, D163; D155's unattended terms carry; no manual signature). P-10 is pre-authorized only for an unhealthy install or a failed step 11. Release class is **Full** (D92): the qualified-tag path. Do not pass `-ExpeditedLocalInstall`.

Labels: **CONFIRMED** (seen), **UNVERIFIED** (read in code or docs, not run), **HYPOTHESIS**. Every value written as `⟨FILL AT RELEASE⟩` is not known yet. It is filled from a real read at the step named next to it, never guessed.

## What is different from v1.1.37 (the live release), in plain words

1. **The database changes: schema 50 -> 52** (migration 51: the F2 memory tables and `agent_grant` rebuilt with `memory_propose`; migration 52: `chat_task`, the link between a chat and a task CJ started from it; the generator checks that db.py is v1.1.38's plus migration 52 only). So a rollback to v1.1.37 after v1.1.39 started **restores the matched pre-install database** (`database: restored`; everything written after the install leaves; Jarvis comes back paused; P-10 section 0). Roll back early if at all.
2. **Product code (`git diff --name-only 78c1806 afb7c0b -- 20_SRC`, 43 files):** `agent_tools.py`, `agents.py`, `chat.py`, `chat_report.py`, `chat_web.py`, `cited_research.py`, `core.py`, `db.py`, `gmail_triage.py`, `grants.py`, `idea_execution.py`, `lanes.py`, `mail_rescue.py`, `mail_rule_runner.py`, `mail_rules.py`, `memory_facts.py`, `morning_brief.py`, `ollama.py`, `page_dates.py`, `permissions.py`, `planner.py`, `production.py`, `public_fetch.py`, `query_privacy.py`, `registry.json`, `research_desk.py`, `searxng_local.py`, `subscription_lanes.py`, `task_record.py`, `trace.py`, `voice.py`, `voice_worker.py`, `wrapper.py`, `jarvis_gui/runtime.py`, `jarvis_gui/server.py`, `jarvis_gui/static/agent-console.js`, `jarvis_gui/static/chat.js`, `jarvis_gui/static/index.html`, `jarvis_gui/static/memory-facts.js`, `jarvis_gui/static/research-desk.js`, `jarvis_gui/static/settings.js`, `jarvis_gui/static/useful-now.js`, `jarvis_gui/static/voice.js`. What each part does: `50_HANDOFF/HANDOFF_20261209_v1139_build.md` and the handoffs it names. **The new path that changes mail** is the mail rule runner (label, archive, mark read; each undoable): it ships OFF and only CJ turns it on, at the PC. The morning brief ships OFF. Voice needs its own Python environment (`HANDOFF_20261209_d159_voice.md`); without it the Voice page says so and nothing else changes. No new send, permanent delete or spend path. Audit `60_AUDIT/AUDIT_20261211_v1139_r11.md`: READY, no HIGH or MEDIUM, 4 LOW.
3. **Tests:** D4 runs **3453** tests.
4. **The pre-install database backup is mandatory.** It is taken before the install and it is test-restored, not just present (step 8c). If it cannot be made and checked, there is no install. It is schema 50 (v1.1.37's); v1.1.39 migrates the live database to 52 at its first start.
5. **Full suite.** ONE Full suite on a clean clone of the audited `afb7c0b`, Normal priority, on the fast CPU cores (affinity 0xFFFF), recorder on: `Ran 3453`, `OK (skipped=18)`, exit 0, live healthz missed 0 of 219; log `70_LOGS/v1139_full_r12.txt` SHA-256 `6F54B83D37884EC06C53DDFA9DC14C34A8F143F194C11DCEC131D37F811315E1` (the same code failed 21 wall-clock limits in `v1139_full_r11.txt`, run on the slow cores).
6. **The rollback target is read from the live machine at install time.** The expected answer is v1.1.37, but this document does not decide it. The read does (step 8b).
7. **The install scripts did NOT change after v1.1.28; `30_SCRIPTS` did not change after v1.1.32's audited `8b5da3c`.** `30_SCRIPTS` at `afb7c0b` is the same tree as at v1.1.37 (`7126c84a62aa540af52bcf963169cc9c5c05870c`), and every install / recovery script has the same blob as at `78c1806` (checked by the generator, CONFIRMED 2026-12-11). So the v1.1.39 preflight is the v1137 preflight with **only the `20_SRC` tree pin** changed (`20_SRC` = `b262c25d1e17e783ca3880018d0a97ffb3c4cadd`).
8. **Beside the Apply (D155):** `40_TESTS/suite_cpu_recorder.py record` runs as a separate process writing `70_LOGS/v1139_d4_cpu.csv`, and `healthz` is polled every 30 s during D4. Neither touches the installer. **The builder starts the Apply from a process whose CPU affinity is the fast cores (0xFFFF), priority NORMAL** (handoff, "Test speed: cause found"): Windows otherwise runs the builder's processes on the slow cores, and the page-speed tests fail. No test, limit, gate or installer line is changed.
9. **Open, CJ's:** memory facts and their cards, every grant, the mail-rule switch and each mail rule, the morning brief, the voice environment, MCP servers, the "Auto-send to me" and spam-move switches, schedules, Claude caps and brain modes stay as CJ set them, or off; this install changes none of them.


## Facts and placeholders

| Item | Value | Label |
|---|---|---|
| Proposed version | `v1.1.39` (D159 / D162) | CONFIRMED 2026-12-11 |
| Last installed tag | `v1.1.37`, tag commit `78c1806123d66feb9ae584829149f7165c533625`, tag object `8950dd034be339012e2725bd71550424dcfb28b1`, live, healthy and workflow ACCEPTED (D155, Apply attempt 2, `history.json` 2026-12-07). | CONFIRMED 2026-12-11 |
| `<SOURCE_SHA>` (final source) | `afb7c0b05d92ab5d3cf008f2b1527b4e84f95864`: `jarvis_release.audit_facts()` on the audit = `('READY', 'afb7c0b05d92ab5d3cf008f2b1527b4e84f95864')` (checked again at the tag); no change in `20_SRC`, `30_SCRIPTS` or `40_TESTS` after it. | CONFIRMED 2026-12-11 |
| `<AUDIT_FILE>` | `60_AUDIT/AUDIT_20261211_v1139_r11.md` (a fresh Claude that took no part in the build, D162; committed as `e7f0ffc` on the audited HEAD and merged unchanged), verdict READY (round 11), 4 LOW | CONFIRMED 2026-12-11 |
| `<TESTS_N>`, `<FULL_RESULT>` | `3453`; ONE Full suite on a clean clone of the audited `afb7c0b`, Normal priority, on the fast CPU cores (affinity 0xFFFF), recorder on: `Ran 3453`, `OK (skipped=18)`, exit 0, live healthz missed 0 of 219; log `70_LOGS/v1139_full_r12.txt` SHA-256 `6F54B83D37884EC06C53DDFA9DC14C34A8F143F194C11DCEC131D37F811315E1` (the same code failed 21 wall-clock limits in `v1139_full_r11.txt`, run on the slow cores). | CONFIRMED |
| `<TAG_COMMIT>`, `<TAG_OBJECT>`, `<MANIFEST_SHA256>` | `e5c9885a147bb7f2800879c94e3e809bbd691d32`, `8455de0ffa6c98916e916956a914222b3726c9b1`, `7E5C127054AEE456BA5CB0485250AED3EB5AE8B4FB9C58CB5C96986C134F17A3` (`70_LOGS/v1139_tag.txt`, `v1139_identity.txt`) | CONFIRMED 2026-12-11 |
| `<ROLLBACK_TARGET>` | Whatever `C:\Jarvis\current\RELEASE.json` says is installed **at install time**. Expected: `v1.1.37` / `78c1806123d66feb9ae584829149f7165c533625`. **Verified at step 8b; the live read wins over this table.** | UNVERIFIED |
| Schema | Installed is expected to be **50** (read at step 8b). The candidate is **52** (migrations 51 and 52, item 1): after the install the live schema reads `ok 52` and the matched pre-install backup `ok 50`. | UNVERIFIED until step 8b and step 11 |
| Gmail and Calendar mutation gates | OFF. Install must not change them. | Check at step 12 |
| Service pins | Read from the staged `registry.json` at step 6. `registry.json` was re-pinned in v1.1.39, so the values differ from v1.1.37's `86FA7060...A7AD`; the read decides. | Step 6 |
| Staging folders | `C:\Jarvis\releases\.staging-v1.1.23`, `.staging-v1.1.29` and their `scratch\u4-*` folders are left untouched. The v1.1.39 Apply stages to `.staging-v1.1.39`. | Step 8b |

## Pre-install check items (carry into step 8; do not explain away)

1. **Migrations 51 and 52 mean a data-restoring rollback.** Rollback to `<ROLLBACK_TARGET>` after v1.1.39 has started restores the matched pre-install database (`database: restored`): rows written after the install (every memory fact and memory-use record, every chat task link, mail rule, morning-brief setting and the mail-rule switch included) leave the live system and Jarvis comes back paused (P-10 section 0). A `database: unchanged` result is unexpected: stop and report. Under D155, P-10 is pre-authorized only for an unhealthy install or a failed step 11.
2. **Which backup does a rollback use?** The matched `jarvis_<time>_pre-v1.1.39.db` (+ `.manager.zip`) that Apply makes at step D7 (it stops Jarvis first, so it is consistent): `Invoke-JarvisDbRestoreIfNeeded` compares it and, with live 52 and backup 50, restores it. The encrypted `.jvbk` from step 8c is the independent second copy, proven restorable (schema 50). Both are needed; neither replaces the other.
3. **The install scripts did not change since v1.1.28 and `30_SCRIPTS` not since v1.1.32; the `20_SRC` tree did**, so the v1.1.39 preflight carries one new tree pin and the same blob pins. Check: `git diff --no-index` of each v1139 script against its v1138 file at `cf60752` shows only names, pins and comments.
4. **Rollback tools unchanged.** `30_SCRIPTS/rollback-jarvis.ps1`, `jarvis-deploy-lib.ps1`, `jarvis_release.py` and `manager-recovery.py` have the same blobs at `afb7c0b` as at `78c1806` (checked by the generator, CONFIRMED 2026-12-11). Re-check at the tag commit.
5. **Outbound behavior new over v1.1.37:** `/research` and page reading use the existing search and fetch sites; every one runs the accidental-secret check (D161, D163). The rule runner changes labels through the existing Gmail client, only while CJ's switch is on. Memory text goes only to the Claude subscription lane or a local model. Voice is local only. No new send, delete or spend path (`10_DOCS/OUTBOUND_INVENTORY.md`).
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
| 7 | Tools clone with a v1.1.39 preflight | Builder |
| 8 | Dry run, target, rollback target, **mandatory backup and test restore**, recovery key | CJ authorizes; builder runs; CJ for key |
| 9 | Signed request, playbooks signed | CJ |
| 10 | Final check, then Apply | CJ |
| 11 | Post-release verification | CJ authorizes; builder runs |
| 12 | Handoff, RESUME, RELEASES | Builder |

## Step 1: freeze and the Full suite (done)

Done before this runbook (CONFIRMED, `50_HANDOFF/HANDOFF_20261209_v1139_build.md`): ONE Full suite on a clean clone of the audited `afb7c0b`, Normal priority, on the fast CPU cores (affinity 0xFFFF), recorder on: `Ran 3453`, `OK (skipped=18)`, exit 0, live healthz missed 0 of 219; log `70_LOGS/v1139_full_r12.txt` SHA-256 `6F54B83D37884EC06C53DDFA9DC14C34A8F143F194C11DCEC131D37F811315E1` (the same code failed 21 wall-clock limits in `v1139_full_r11.txt`, run on the slow cores).

- `<TESTS_N>` = **3453**, the release's discovered count at the audited commit; nothing in `40_TESTS` changes after it.
- D4 compares its `Ran N` with the tag's `Tests: N` exactly (`jarvis-deploy-lib.ps1:119`, CONFIRMED by code read), so a wrong count stops D4 before install.
- **Stop:** any later change in `20_SRC`, `30_SCRIPTS` or `40_TESTS`.


## Step 2: audit

Done: a fresh Claude audited `afb7c0b` and wrote `<AUDIT_FILE>` (`60_AUDIT/AUDIT_20261211_v1139_r11.md`, READY, 4 LOW; D162). The parser in `30_SCRIPTS/jarvis_release.py` needs:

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
git tag -a v1.1.39 $c `
  -m "JARVIS v1.1.39" `
  -m "<one-paragraph summary of v1.1.39: F2 memory and the daily-driver set; migrations 51 and 52>" `
  -m "Clean-copy regression: <TESTS_N> run, <skipped> skipped, no failures or errors." `
  -m "Audit: <AUDIT_FILE>" `
  -m "Tests: <TESTS_N>"
git cat-file -t v1.1.39
git cat-file -p v1.1.39
python -I -B $tool qualify --repo $repo --tag v1.1.39
git push origin refs/tags/v1.1.39
```

(`$tool` and `$repo` come from step 7. Run the tag block only after the step 7 tools clone exists, or use the T: copy of `jarvis_release.py` for `qualify` as v1.1.28 did; say which in the log.) **Expected:** rev-parse prints the SHA; merge-base exit 0; diff prints nothing; cat-file exit 0 and `tag`; `qualify` prints one JSON line; push reports `[new tag]`.

- **Who:** CJ authorizes; the release owner runs it.
- **Stop:** any other result. If `qualify` refuses, do not push. Never `--force`. A wrong unpushed tag goes to CJ.
- **Send back:** the console output and `git rev-parse v1.1.39` (`<TAG_OBJECT>`).

## Step 5: remote qualification

```powershell
python -I -B $tool qualify --repo $repo --tag v1.1.39 --remote-check
$LASTEXITCODE
```

**Expected:** exit 0 and one JSON line with the tag, `<TAG_COMMIT>`, `<SOURCE_SHA>`, `<AUDIT_FILE>` and `<TESTS_N>`. **Stop:** any `REFUSED:` line. Save as `70_LOGS/v1139_qualify_remote.txt`.

## Step 6: identity

```powershell
git rev-parse v1.1.39 "v1.1.39^{commit}" "v1.1.39^{tree}"
$r = Join-Path $env:TEMP ('jx-v1139-id-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
New-Item -ItemType Directory $r | Out-Null
python -I -B $tool stage --repo $repo --tag v1.1.39 --root $r
python -I -B $tool verify --dir "$r\releases\.staging-v1.1.39"
(Get-FileHash "$r\releases\.staging-v1.1.39\MANIFEST.json" -Algorithm SHA256).Hash
Get-ChildItem $r -Recurse -Force -Attributes ReparsePoint | Select-Object FullName
```

**Expected:** `STAGED`, `VERIFIED`, the hash (`<MANIFEST_SHA256>`), empty reparse list. Read the file count and the service pins from the staged `registry.json` and record them. **Do not delete the folder until the values are saved**; delete only if the reparse list is empty, otherwise report. Save as `70_LOGS/v1139_identity.txt`.

## Step 7: tools clone and preflight

**Prerequisite:** `10_DOCS/RECOVERY_TOOLS_PREFLIGHT_v1139.ps1` and `10_DOCS/RELEASE_v1139_STEP10.ps1`, written 2026-12-11 from the v1137 files: trees `30_SCRIPTS` = `7126c84a62aa540af52bcf963169cc9c5c05870c` (unchanged), `20_SRC` = `b262c25d1e17e783ca3880018d0a97ffb3c4cadd` at `afb7c0b05d92ab5d3cf008f2b1527b4e84f95864` (CONFIRMED by `git rev-parse`, printed by `v1139_make_docs.py`). Tools pin: `afb7c0b` until the tag, then one docs-only re-pin to the tag commit `<TAG_COMMIT>`. The preflight is run from `$repo`, never from `$clone`, in every `-Mode Check`.

Run the launch check (P-08 step 0: a Windows PowerShell window with PowerShell 7 module paths first cannot find `Get-FileHash`), then:

```powershell
$repo = 'T:\010_AITOOLS\JARVIS-ENGINE'
$pin  = 'e5c9885a147bb7f2800879c94e3e809bbd691d32'   # the tag commit, <TAG_COMMIT> (re-pin e60e5b7)
(Get-Volume -DriveLetter T).FileSystemLabel
git -C $repo hash-object 10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1139.ps1
$out = powershell -NoProfile -ExecutionPolicy Bypass -File "$repo\10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1139.ps1" -Mode Clone -Commit $pin
$out; $LASTEXITCODE
$base = @($out)[-1]; $clone = "$base\repo"; $tool = "$clone\30_SCRIPTS\jarvis_release.py"; $post = "$clone\10_DOCS\P03_POST_CHECKS.py"
```

**Expected:** the label `AITOOLS`, the pinned blob, the folder as the last line, exit 0. **Stop:** any `PREFLIGHT STOP:` or other exit. Before steps 8 and 10, clear and scan T: with `10_DOCS/RECOVERY_CLEAR_T_CACHES.ps1` then `-Mode ScanT`; re-read its pinned blob at the final source SHA (UNVERIFIED that it is unchanged).

`INSTALLED_STATE_CHECK_1-6.py` and `P03_POST_CHECKS.py` are unchanged since `7c425c0` (CONFIRMED: blobs at `afb7c0b` equal `78c1806`'s, checked by the generator, 2026-12-11); they ran at v1.1.37's step 11 with live 50, backup 49 (here: live 52, backup 50).

## Step 8: dry run, target, rollback target, backup, key

**8a. Dry run.** Clear and scan first. Dry run is the default.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.1.39 *> T:\010_AITOOLS\JARVIS-ENGINE\70_LOGS\v1139_dry_run.txt
$LASTEXITCODE
```

**Never add `-Apply` here.** **Expected:** `[OK]` preflight lines, `v1.1.39 qualifies (Tests: <TESTS_N>; <AUDIT_FILE>)`, `Found: current release <ROLLBACK_TARGET>`, an upgrade plan, `DRY RUN: nothing was changed`. **Stop:** exit 1 or 2, any `[STOP]`, `STOPPED:` or `INSTALL REFUSED:`, or a current release that is not what step 8b records.

**8b. Target and rollback target (live read, decides the rollback target).** Under D155 the builder runs the reads read-only (they read `C:\Jarvis`). Record `nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv`, `ollama ps` / `ollama list` (names and digests), and OLLAMA_NUM_PARALLEL / OLLAMA_KEEP_ALIVE (expected 1 and 24h, recorded, not changed) in `70_LOGS/v1139_step8b_gpu.txt`. Also record that `C:\Jarvis\releases\.staging-v1.1.23`, `.staging-v1.1.29` and `C:\Jarvis\releases\v1.1.39` exist or not (the first two are left untouched unless `.staging-v1.1.29` blocks the dry run, then D155's move applies; the third must be absent).

```powershell
python -I -B $tool current --root C:\Jarvis
python -I -B $tool previous --root C:\Jarvis
python -I -B $tool verify --dir C:\Jarvis\current
Get-Content C:\Jarvis\current\RELEASE.json -Raw
(Get-FileHash C:\Jarvis\current\MANIFEST.json -Algorithm SHA256).Hash
Get-Content C:\Jarvis\releases\history.json -Raw
python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py" > 70_LOGS\v1139_preinstall_state.txt 2>&1
python -I -B $post >> 70_LOGS\v1139_preinstall_state.txt 2>&1
python -I -B $tool schema --file C:\Jarvis\home\data\jarvis.db
```

**Expected:** `current` prints the tag the dry run found. `<ROLLBACK_TARGET>` is **the tag and commit in `RELEASE.json` as read here**, and goes into the request from this read, not from this document. Today's expectation is `v1.1.37` / `78c1806123d66feb9ae584829149f7165c533625`; if the read says anything else, **stop and tell CJ** before going on. `verify` prints `VERIFIED`; `schema` prints `ok <installed schema>` (expected `ok 50`). Record the target's manifest SHA-256. **Stop:** any mismatch between `current`, `RELEASE.json` and the dry run, or an unexplained `"current"` field (check item 7).

**8c. MANDATORY: take the backup, then prove it restores.** No install without both parts.

1. **Make a fresh encrypted backup now**, after the last change to live data you care about, with Jarvis running normally: CJ runs `C:\Jarvis\bin\jarvis.cmd backup-now` (`jarvis backup-now`, "one encrypted backup now (D30), exactly as the nightly job does"; invocation UNVERIFIED for this release). It writes `C:\JarvisBackup\jarvis-backup-<date>-<time>.jvbk`. Confirm the new file's name and time:

```powershell
Get-ChildItem C:\JarvisBackup -Filter 'jarvis-backup-*.jvbk' | Sort-Object Name | Select-Object -Last 3 Name, Length, LastWriteTime
```

2. **Test-restore that exact file into a scratch folder.** CJ runs the BACKUP_TESTRESTORE pattern (it needs the recovery key, so agents never run it):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\10_DOCS\BACKUP_TESTRESTORE_v1139_AUTO.ps1 -File C:\JarvisBackup\<the file from part 1>
```

   It checks the backup's tag before writing anything, decrypts into a new scratch folder, checks every SHA-256 in the bundle, runs `schema` on the database copy, deletes the plain copy, and checks the `.jvbk` is unchanged. It never touches live data. It ends `RESTORE TEST PASSED` (exit 0) or `FAILED` / `REFUSED` (exit 1). Under D155 the builder runs `BACKUP_TESTRESTORE_v1139_AUTO.ps1` (the v1128 AUTO script used at the v1.1.28 install, from the v1.1.22 one audited READY with v1.1.22, with tag, pin and names changed only). Its self-test `BACKUP_TESTRESTORE_v1139_AUTO_SELFTEST.ps1` runs on synthetic backups first.

3. **Expected:** `RESTORE TEST PASSED`, the restored database `ok 50` (equal to step 8b's live read: the backup is taken before the install, so before migrations 51 and 52), and the same file name as in part 1. **Stop:** anything else. Do not install on an untested backup.

4. The matched `jarvis_<time>_pre-v1.1.39.db` that Apply makes at step D7 is the file a rollback compares and restores (schemas 52 vs 50 differ). It cannot exist yet; step 11 checks it. Its schema must read `ok 50` (taken before v1.1.39 starts).

**8d. Recovery key: CJ only.** Confirm the password-manager entry exists without revealing it. Run `C:\Jarvis\bin\jarvis.cmd doctor` and read `the backup key is stored` and `last good backup`. **Send back only:** entry present yes/no, key stored yes/no, last good backup date. **Stop:** either is no. (The restore test in 8c already proves the key opens the file; this checks the entry is where CJ expects.)

## Step 9: signed request and playbooks

There is no manual signature: the request below and the two playbooks (`RECOVERY_PLAYBOOK_P10_ROLLBACK_v1139.md`, `RECOVERY_PLAYBOOK_P11_FAILED_APPLY_v1139.md`) are filled from real reads and their signature lines read "CJ approved installing v1.1.39 on a READY audit in the project chat (RESUME D162, D163; D155's unattended terms carry; no manual signature)". `SIGN_v1139.ps1` does not exist and is not needed. P-10 section 0 states what a rollback does for this release (data-restoring expected).

## Step 10: final check, then Apply

Run from CJ's own non-elevated PowerShell on the local PC, in the step 7 window. Run clear and scan, `-Mode Check -Base $base -Commit $pin`, `qualify --remote-check`, `current` (must equal `<ROLLBACK_TARGET>`), `verify` on it, the 8c backup file still present and unchanged, and `Test-Path C:\Jarvis\releases\v1.1.39` (must be False). `10_DOCS/RELEASE_v1139_STEP10.ps1` (written 2026-12-11 from the v1137 script: tag, pins, names, the target v1.1.37 and the migration line changed; every check kept) scripts them; the v1137 script pins the v1.1.37 tag and would refuse. Apply is:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.1.39 -Apply
$LASTEXITCODE
```

Do not add `-ExpeditedLocalInstall`, `-ScopedFullDeferral` or `-FrozenCommit`. **Run it once. Do not run it a second time, whatever it prints.**

**Beside the Apply (D155), two separate processes started just before 10b, stopped after it; neither is part of the installer:** (1) a `healthz` poll of the live dashboard every 30 s to `70_LOGS/v1139_d4_healthz_poll.txt` (status, time, heartbeat age); (2) `python -B 40_TESTS\suite_cpu_recorder.py record --out 70_LOGS\v1139_d4_cpu.csv --src 20_SRC --stop-file <file>` from the T: checkout (10 s rows; read-only on `C:\Jarvis\home\data\jarvis.db`, `mode=ro`). A D155 retry (attempt n > 1, only after an A/B shows a speed failure was environmental) writes `v1139_a<n>_` files instead. Compare against the build run (`v1139_full_r12_summary.txt`) and the v1.1.37 D4 (`v1137_a2_d4_healthz_poll.txt`: 72/72 = 200).

- **Read the lines, not the exit code.** Required: `DEPLOYED v1.1.39`, `INSTALLED: YES`, `STARTED: YES`, `HEALTHY: YES`. Exit codes (from v1.1.28, re-read in the changed `jarvis-install-lib.ps1`): 0 all good; 3 means `HEALTHY` was not YES; 4 means the workflow acceptance is pending or not recorded. Health waits up to 420 s.
- **Acceptance prompt:** the installer asks `enter ACCEPTED: <what you verified>`. CJ types it only after exercising the installed workflow. Blank is allowed and leaves the install healthy but incomplete (exit 4).
- **D4** runs the release's own suite; it must print the same total as `<TESTS_N>` and an `OK` line.
- **Stop:** `DEPLOY FAILED (...)`, `INSTALL REFUSED`, `recovery FAILED`, any line not YES. Keep the output, do not retry. A failed Apply uses up v1.1.39 (the release folder blocks a re-run, and tags never move).
- **Which playbook:** `DEPLOY FAILED` at D6, D7 or D8 -> P-11. Install finished but `HEALTHY: NO` or step 11 fails -> P-10. A D9 failure ran the installer's own automatic recovery; neither playbook applies; report. Anything else: stop, take no pre-approved action, report.
- **After the install, new data starts to pile up.** From the first start, every task, send card and memory row Jarvis writes exists only in the v1.1.39 database. The longer v1.1.39 runs, the more a rollback loses. If CJ is going to roll back, earlier is cheaper.

## Step 11: post-release verification

Read-only, tools clone. Save as `70_LOGS/v1139_postinstall_state.txt`.

```powershell
python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py" > 70_LOGS\v1139_postinstall_state.txt 2>&1
python -I -B $tool current --root C:\Jarvis
python -I -B $tool previous --root C:\Jarvis
python -I -B $tool verify --dir C:\Jarvis\current
python -I -B $tool verify --dir C:\Jarvis\releases\<ROLLBACK_TARGET>
$bk = @(Get-ChildItem C:\Jarvis\backups -Filter 'jarvis_*_pre-v1.1.39.db' | Where-Object { $_.Name -match '^jarvis_.+_pre-v1\.1\.39\.db$' })
$bk.Count
python -I -B $tool schema --file $bk[0].FullName
python -I -B $tool schema --file C:\Jarvis\home\data\jarvis.db
```

| Check | Required |
|---|---|
| `current` | `v1.1.39`; `RELEASE.json` tag, commit `<TAG_COMMIT>`, audited `<SOURCE_SHA>`, tests `<TESTS_N>` |
| Manifest | `VERIFIED`; hash equals `<MANIFEST_SHA256>`; service pins match step 6 |
| `previous` | `<ROLLBACK_TARGET>`; it verifies |
| Schema | live `ok 52` (migrations 51 and 52); matched backup `ok 50` (the installed schema read at step 8b). |
| Matched backup | exactly one `.db`, its `.manager.zip` beside it |
| 8c backup | the `.jvbk` from step 8c is still present and its file size unchanged |
| Health | `core_start` shows `release=v1.1.39`, task running, `healthz` 200, no failed marks (CJ health-check-after-load rule) |
| Gates | Gmail and Calendar mutation gates still OFF (read from settings, not from this document) |
| `history.json` | exactly one new `switch` entry for `v1.1.39`, plus one `workflow_acceptance` entry when ACCEPTED was typed |
| Private access | enabled flag and port equal the request's recorded values |
| Sends | no email sent by the install or the first run; send cards, if any, are proposals waiting for CJ |
| Spam-filter answer (CJ rule 2026-11-17) | after the spam-filter's first live run, its answer text passes the claims gate: no `Not done:` note on any claim (every labelled/archived/proposed claim backed by the task record) |
| Tree re-verify AFTER the live checks (CJ rule 2026-11-17) | `python -I -B 30_SCRIPTS\jarvis_release.py verify --dir C:\Jarvis\current` prints `VERIFIED`, and a file-level diff of `C:\Jarvis\current\20_SRC` against `MANIFEST.json` shows no extra, missing or changed file (no `.pyc`) |

Under D155, P-10 is pre-authorized only for an unhealthy install or a failed step 11 row; an agent or plan failure in the live checks is not a rollback trigger (acceptance stays pending, a fix plan is written). No ad-hoc fix and no second install.

## Step 11b: v1.1.39 live checks

Run after step 11 passes, one at a time; check `healthz` and failed marks after each; save each output to `70_LOGS/v1139_live_<n>.txt`.
No mail text, address, token, key or memory text in any log (counts and ids only). Nothing is sent. CJ-only switches are left alone:
a check that needs one waits for CJ's click.

| # | Check | Pass |
|---|---|---|
| 1-3 | Version, `healthz`, `jarvis doctor` | v1.1.39; 200; "nothing wrong" |
| 4 | Settings unchanged by the install | route facts and the schedules + grants fingerprint before = after |
| 5 | Schema and tables | live `ok 52`; the memory tables and `chat_task` exist with 0 rows; no `memory_propose` grant |
| 6 | Switches | the mail rule runner and the morning brief are OFF; the "Auto-send to me" and spam-move switches are as before |
| 7 | Dashboard pages | the new settings (Memory facts, mail rules, morning brief) and the voice button are served |
| 8 | Memory on a scratch copy of the INSTALLED code | `70_LOGS\v1138\v1138_memory_check.py C:\Jarvis\current\20_SRC` passes |
| 9 | One Research Desk question, live | an answer with sources, or a plain refusal; nothing private in it |
| 10 | Mail moves; voice | CJ turns the switch on and confirms one rule, and one message is moved and can be undone; CJ holds the voice button. Until CJ does: UNVERIFIED, and it does not block ACCEPTED |
| 11 | Failed tasks; health; tree re-verify | no new failed task caused by the release; `healthz` 200; `VERIFIED`, no `.pyc` |

All pass: ACCEPTED for v1.1.39 (D155 terms); the schedules are kept as they are. A real fail: no rollback unless unhealthy, no second Apply; acceptance stays pending and a fix plan is written.

## Step 12: records

Write `50_HANDOFF/HANDOFF_<YYYYMMDD>_v1139_install.md` (changes, evidence, CONFIRMED vs UNVERIFIED, known issues). Update `RESUME.md`, `10_DOCS/RELEASES.md`, commit, push, confirm the push.

---

# CJ release approval request

**Filled 2026-12-11 by the builder from real reads (D155 / D162).** Still invalid until CJ confirms the key (step 8d), signs, and step 10 re-checks fresh state. It approves one install of the exact release below, once.

| Field | Value |
|---|---|
| Release class | Full (D92), qualified-tag path |
| Audited commit (final source) | `afb7c0b05d92ab5d3cf008f2b1527b4e84f95864` |
| Tag, commit, object | `v1.1.39`, `e5c9885a147bb7f2800879c94e3e809bbd691d32`, `8455de0ffa6c98916e916956a914222b3726c9b1` (`70_LOGS/v1139_tag.txt`; local qualify before push and `--remote-check` exit 0) |
| Audit | `60_AUDIT/AUDIT_20261211_v1139_r11.md`, verdict READY, 4 LOW (logged, not fixed) (Audited HEAD `afb7c0b05d92ab5d3cf008f2b1527b4e84f95864`; a fresh Claude that took no part in the build (D162), round 11 (rounds 1-10 NOT READY, each fixed); committed as `e7f0ffc` on the audited HEAD and merged unchanged) |
| Suite | ONE Full suite on a clean clone of the audited `afb7c0b`, Normal priority, on the fast CPU cores (affinity 0xFFFF), recorder on: `Ran 3453`, `OK (skipped=18)`, exit 0, live healthz missed 0 of 219; log `70_LOGS/v1139_full_r12.txt` SHA-256 `6F54B83D37884EC06C53DDFA9DC14C34A8F143F194C11DCEC131D37F811315E1` (the same code failed 21 wall-clock limits in `v1139_full_r11.txt`, run on the slow cores).; `<TESTS_N>` = 3453 |
| Manifest SHA-256 / pins | `7E5C127054AEE456BA5CB0485250AED3EB5AE8B4FB9C58CB5C96986C134F17A3`, file count `621` / `registry.json` SHA-256 `5DB3B80CED2C690E9F04B572182F0622819ED256FBC79AB0539462BA6D93153F` (re-pinned at 02b6cab) (`70_LOGS/v1139_identity.txt`) |
| Dry run (step 8a) | exit 0; `v1.1.39 qualifies (Tests: 3453; 60_AUDIT/AUDIT_20261211_v1139_r11.md)`; `Found: current release v1.1.37`; `DRY RUN: nothing was changed` (`70_LOGS/v1139_dry_run.txt`, `v1139_prep.txt`) |
| Target (fresh, step 8b) | `v1.1.37`, `78c1806123d66feb9ae584829149f7165c533625`, schema ok 50, current v1.1.37 VERIFIED, previous v1.1.36, releases\v1.1.37 VERIFIED, current manifest 07E530C5...000C = the target, schema ok 50, healthz 200, 0 pyc, no v1.1.39 folder or staging; doctor nothing wrong, the backup key is stored (`70_LOGS/v1139_prep.txt`, `v1139_preinstall_state.txt`, `v1139_prep.txt`, 8d); GPU Quadro RTX 5000 15360 MiB (13675 used), driver 516.40, gpt-oss:20b loaded 100% GPU (ollama ps), OLLAMA_NUM_PARALLEL 1, OLLAMA_KEEP_ALIVE 24h (`v1139_prep.txt`, 8b GPU); spam-move switch ON for spam-filter (CJ's), schedules + grants fingerprint `a897e410...`, failed tasks 132, max task id 1043 (`v1139_state_before.txt`); brain mode `claude_first`, Claude cap 100, Codex cap 0 (identical to the v1.1.37 before-install read) (`v1139_route_facts_before.txt`) |
| Rollback target (fresh, from `C:\Jarvis\current\RELEASE.json`, step 8b) | `v1.1.37` / `78c1806123d66feb9ae584829149f7165c533625` (live read) with `VERIFIED` and manifest SHA-256 `07E530C5DAF08F9E25E04C9719689C9D509BEC6E0642C596B9AE07C08F90000C` |
| Schema change | 50 -> 52 (migrations 51 and 52). A rollback after v1.1.39 started restores the matched pre-install database: `database: restored`, rows written after the install lost (memory facts, chat tasks and mail rules included), Jarvis paused. Accepted: Approved by CJ in the project chat 2026-12-11 (RESUME D162: a fresh Claude audits; D163; install v1.1.39 on READY), under D155's standing terms; no manual signature |
| Mandatory backup (step 8c) | `.jvbk` file `C:\JarvisBackup\jarvis-backup-20261211-090923.jvbk` (9986616 bytes, SHA-256 `030BB5B16DD9672C5185CA554247E46DC00F183C7FD830AED33DB8D1811E036F`), test restore `RESTORE TEST PASSED`: yes (AUTO, self-test 7/7; 949 file hashes match, ok 50; backup unchanged), restored schema `ok 50` (`70_LOGS/v1139_backup_testrestore.txt`, `v1139_backup_testrestore_selftest.txt`, `v1139_backup.txt`) |
| Accepted defects and WATCH LIST | Audit `AUDIT_20261211_v1139_r11.md` LOWs: (1) `/morning on` works from the remote chat, a local-only notification; (2) the rescue list can be misled by a sender's display name, and CJ still clicks; (3) the installed app is not on the fast CPU cores, so some pages may take slightly over 1 second on this PC; (4) carried: one in-flight mail change may finish after a stop, sender rules trust the From address, the voice worker is not an OS sandbox, the Undo page settles a running batch, and the password filter is best effort (D163). Nothing new has run against real Gmail, search or a microphone before this install. v1.1.38's and v1.1.37's LOWs and limitations carry. Open WATCH LIST items (RESUME) stay on watch. The CPU recorder and healthz poll are not part of D4. The Apply starts on the fast CPU cores (affinity only; no test, gate or installer change). |
| Gmail and Calendar mutation gates | OFF before install, 2026-12-11: not stored settings; `_gmail_mutations_enabled` and `_calendar_mutations_enabled` are only read with a False default and never assigned in `20_SRC` at `e5c9885` (`git grep` at the tag by this script: 0 assignments); must be OFF after |
| Private access (enabled, port) | see `v1139_preinstall_state.txt` (live read-only 2026-12-11; not changed by this release) |
| Recovery | P-10 blob `685da955cc02b023ec87ba578674068d5ac1549a` (SHA-256 `5C964422E4C07DB678E4E753C90BDD41FF4C177E33C10FDB3C5DB6E533FAFD4E`), P-11 blob `c2f5b2bacd8f18365aac17a233c1b08cc124427b` (SHA-256 `E48C39AEE3252D019F0B05D21C9F83913750A9597C28212939F38DA12F7B1234`); tools preflight blob `ec8cb5b325d5e5ddc7f7a6b98744c1bd6d79e095`; key present: `jarvis doctor` says the backup key is stored and the 8c AUTO test-restore opened the backup with it (`70_LOGS/v1139_prep.txt`, 8d); password-manager entry: CJ only, not checked | 
| Expiry | Single use. Void on Apply start, end of the signing day, or any change to the tag, manifest, state above, backup, or either playbook. |

Approved by CJ in the project chat 2026-12-11 (RESUME D162: a fresh Claude audits; D163; install v1.1.39 on READY), under D155's standing terms; no manual signature.   Date and time: 2026-12-11 (filled by the builder)   Text approved: request blob e7df9cfb6e281680260b85be0c273c96b98202e8, SHA-256 AF55193297C3028411C5B410536143F324F4E54EE3E8D69640FC0C3ED74BE9C0; P-10 blob 685da955cc02b023ec87ba578674068d5ac1549a, SHA-256 5C964422E4C07DB678E4E753C90BDD41FF4C177E33C10FDB3C5DB6E533FAFD4E; P-11 blob c2f5b2bacd8f18365aac17a233c1b08cc124427b, SHA-256 E48C39AEE3252D019F0B05D21C9F83913750A9597C28212939F38DA12F7B1234.
