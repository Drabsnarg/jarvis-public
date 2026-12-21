# v1.1.34 install runbook and approval request

**PREPARED ONLY. Nothing here has been run, and nothing here authorizes a tag or an install.**

Written 2026-12-02 by Claude Code (builder), docs-only, from the v1.1.33 form of this file (`cc6aff0`, via `70_LOGS/v1134_make_docs.py`), with the release-specific prose rewritten by `70_LOGS/v1134_runbook_edit.py`. **v1.1.33 is live, healthy and workflow ACCEPTED** (installed 2026-12-01 15:30-16:02 EST under D150, accepted 2026-12-02 after the Deep proof, `50_HANDOFF/HANDOFF_20261202_v1133_deep_proof_accepted.md`). **v1.1.34 = v1.1.33 + the D150 fix-up items.** **No migration: schema stays 47.** Standing approval: **D150 / D151** (CJ via chat 2026-12-02 ~10:20 and 13:46 EST: D144-D148's unattended terms carry; no manual signature; P-10 pre-authorized only for an unhealthy install or a failed step 11). Release class is **Full** (D92): the qualified-tag path. Do not pass `-ExpeditedLocalInstall`.

Labels: **CONFIRMED** (seen), **UNVERIFIED** (read in code or docs, not run), **HYPOTHESIS**. Every value written as `⟨FILL AT RELEASE⟩` is not known yet. It is filled from a real read at the step named next to it, never guessed.

## What is different from v1.1.33 (the live release), in plain words

1. **The database does not change: schema 47 -> 47.** `git diff 9da10df 1fda4bf -- 20_SRC/jarvis_engine/db.py` is empty (checked by the generator, CONFIRMED 2026-12-02). So a rollback to v1.1.33 is expected to be **code-only** (`database: unchanged`; rows written after the install are KEPT; the pause state is not changed; P-10 section 0).
2. **Product code (`git diff --name-only cc6aff0 1fda4bf -- 20_SRC`):** engine `task_record.py` / `planner.py` (a gmail `has_field` check is judged `tool_ok` when Claude chose a read-only op other than the planned one or read / thread: the task-600 shape), `research_desk.py` (the built-in SearXNG asks `google cse`, `yahoo`, `brave` only, at most one search per 3 s, cancel-aware; per-engine counts and unresponsive engines in the result), `cited_research.py` (a run is sized to the use_ai grant's hourly / daily room and the agent's daily cap; the answer prompt asks for one fact per claim, quoted whole); GUI `runtime.py` + `static/system-monitor.js` (failed jobs in the last 24 h and 7 days beside the lifetime total), `static/shell.js` (a `#drawer=` link opens its side tab after the page's scripts are ready); `registry.json` (8 sha256 re-pins). No migration, no send path, no delete, no spend, no release-tool or installer change; no setting changed by the builder (audit `AUDIT_20261202_v1134_r4.md` READY at `1fda4bf`, 2 LOW).
3. **Tests:** new `test_v1134.py` (task-600 shape, built-in search engines and gap, failed-job windows), `test_v1134_claims.py` (run sizing, counting, prompts), `test_v1134_drawer_link_browser.py` (5 side tabs by direct link with delayed scripts, real Edge); `test_system_monitor.py` expected counts updated on purpose. D4 runs **2755** tests.
4. **The pre-install database backup is mandatory.** It is taken before the install and it is test-restored, not just present (step 8c). If it cannot be made and checked, there is no install. It is schema 47, the same schema v1.1.34 runs on.
5. **Full suite.** ONE Full suite on a fresh clone of `1f3ffad` (the v1.1.34 code before the D151 fix round; `20_SRC` is identical to the audited `1fda4bf`: `git diff --stat 1f3ffad 1fda4bf -- 20_SRC` is empty), Normal priority, recorder on: `Ran 2761`, `OK (skipped=17)`, exit 0 (`70_LOGS/v1134_full_clean.txt`, SHA-256 `5CE0D0F5B1304BEB711718E488D5EF1AD08C57AD898DADBAFF28AF8D5BB3BBEF`; recorder 0/181 healthz missed, heartbeat max 15.0 s, peak CPU 44.9 %; Edge on the Quadro RTX 5000, D3D11, 0 fallback). Since then the only `40_TESTS` change is the ntfy builder helper's test leaving the release (D151), so the release holds **2755** tests (discovered count at `1fda4bf`, CONFIRMED; the same method gives 2761 at `1f3ffad`). The install's D4 runs the release's suite again at the tag.
6. **The rollback target is read from the live machine at install time.** The expected answer is v1.1.33, but this document does not decide it. The read does (step 8b).
7. **The install scripts did NOT change after v1.1.28; `30_SCRIPTS` did not change after v1.1.32's audited `8b5da3c`.** `30_SCRIPTS` at `1fda4bf` is the same tree as at v1.1.33 (`7126c84a62aa540af52bcf963169cc9c5c05870c`; D151 moved the ntfy builder helper to `70_LOGS/tools`, outside the release), and every install / recovery script has the same blob as at `cc6aff0` (checked by the generator, CONFIRMED 2026-12-02). So the v1.1.34 preflight is the v1133 preflight with **only the `20_SRC` tree pin** changed (`20_SRC` = `33841eb97e5c8f25f36d4f7f86cfef5a151465c7`).
8. **Beside the Apply (D150):** `40_TESTS/suite_cpu_recorder.py record` runs as a separate process writing `70_LOGS/v1134_d4_cpu.csv`, and `healthz` is polled every 30 s during D4. Neither touches the installer. The install runs unattended (D150); CJ may be using the PC.
9. **Open, CJ's (D150):** the spam-move switch, schedules, grants (research-helper `use_ai` 30 per hour, 200 per day), the Claude caps, the Codex cap (0), the brain modes (claude_first) and the agents' model settings stay as CJ set them; this install changes none of them. With 30 AI calls per hour a Deep run is sized to 4 claims per section (CJ may raise it; CJ-only).


## Facts and placeholders

| Item | Value | Label |
|---|---|---|
| Proposed version | `v1.1.34` (D150 / D151) | CONFIRMED 2026-12-02 |
| Last installed tag | `v1.1.33`, tag commit `cc6aff0c26fb5e6c13a8506b28a9331903edf6fd`, tag object `cb1a5f708caed69a07655dd00ef71858bff762b6`, live, healthy and workflow ACCEPTED (D150, `history.json` 2026-12-02). | CONFIRMED 2026-12-02 |
| `<SOURCE_SHA>` (final source) | `1fda4bf04e2a4522ae25a219b9dad01100adb17b`: `jarvis_release.audit_facts()` on the audit = `('READY', '1fda4bf04e2a4522ae25a219b9dad01100adb17b')`, last line `VERDICT: READY` (checked again at the tag, `70_LOGS/v1134_tag.txt`); no change in `20_SRC`, `30_SCRIPTS` or `40_TESTS` after it (`git diff --name-only 1fda4bf HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` empty). | CONFIRMED 2026-12-01 |
| `<AUDIT_FILE>` | `60_AUDIT/AUDIT_20261202_v1134_r4.md` (Codex `gpt-6-sol`, effort medium, a fresh run builder-launched under D150 / D151 with `--sandbox workspace-write`; Codex committed it in its own local clone as `3d45d7b`; the builder fast-forwarded main to that commit and pushed it unchanged; blob `13110cc8da5c0bdc5b9b8277b555c7dac91fe94f`), verdict READY, 2 LOW (logged, not fixed); rounds r1-r3 were NOT READY, each on the ntfy builder helper only. | CONFIRMED 2026-12-02 |
| `<TESTS_N>`, `<FULL_RESULT>` | `2755` (the release's discovered count at `1fda4bf`); Full result: ONE Full suite on a fresh clone of `1f3ffad` (the v1.1.34 code before the D151 fix round; `20_SRC` is identical to the audited `1fda4bf`: `git diff --stat 1f3ffad 1fda4bf -- 20_SRC` is empty), Normal priority, recorder on: `Ran 2761`, `OK (skipped=17)`, exit 0 (`70_LOGS/v1134_full_clean.txt`, SHA-256 `5CE0D0F5B1304BEB711718E488D5EF1AD08C57AD898DADBAFF28AF8D5BB3BBEF`; recorder 0/181 healthz missed, heartbeat max 15.0 s, peak CPU 44.9 %; Edge on the Quadro RTX 5000, D3D11, 0 fallback). Since then the only `40_TESTS` change is the ntfy builder helper's test leaving the release (D151), so the release holds **2755** tests (discovered count at `1fda4bf`, CONFIRMED; the same method gives 2761 at `1f3ffad`). | CONFIRMED |
| `<TAG_COMMIT>`, `<TAG_OBJECT>`, `<MANIFEST_SHA256>` | `c0024c9ffe585325ded5544498ad9698e35e7b13`, `8b0550956f90cda8d5fe4a64d5ceb023b4f667fe`, `A45B340621C61F7CE1316813F07866F5B2C6F1677E90C841AE4F0648C829BFE5` (`70_LOGS/v1134_tag.txt`, `v1134_identity.txt`) | CONFIRMED 2026-12-02 |
| `<ROLLBACK_TARGET>` | Whatever `C:\Jarvis\current\RELEASE.json` says is installed **at install time**. Expected: `v1.1.33` / `cc6aff0c26fb5e6c13a8506b28a9331903edf6fd`. **Verified at step 8b; the live read wins over this table.** | UNVERIFIED |
| Schema | Installed is expected to be **47** (read at step 8b). The candidate is **47** too (no migration, item 1): after the install the live schema reads `ok 47` and the matched pre-install backup `ok 47`. | UNVERIFIED until step 8b and step 11 |
| Gmail and Calendar mutation gates | OFF. Install must not change them. | Check at step 12 |
| Service pins | Read from the staged `registry.json` at step 6. `registry.json` changed in v1.1.34 (8 sha256 values re-pinned at `1f3ffad`), so the values differ from v1.1.33's `91CC0CC4...B4CC`; the read decides. | Step 6 |
| Staging folders | `C:\Jarvis\releases\.staging-v1.1.23`, `.staging-v1.1.29` and their `scratch\u4-*` folders are left untouched. The v1.1.34 Apply stages to `.staging-v1.1.34`. | Step 8b |

## Pre-install check items (carry into step 8; do not explain away)

1. **No migration means a code-only rollback.** Rollback to `<ROLLBACK_TARGET>` after v1.1.34 has started is expected to switch code only (`database: unchanged`): rows written after the install are KEPT and the pause state is not changed (P-10 section 0). A `database: restored` result is unexpected (the live schema differed from the backup's): stop and report. Under D150, P-10 is pre-authorized only for an unhealthy install or a failed step 11.
2. **Which backup does a rollback use?** None is expected to be restored (item 1). The matched `jarvis_<time>_pre-v1.1.34.db` (+ `.manager.zip`) that Apply makes at step D7 (it stops Jarvis first, so it is consistent) is still the file `Invoke-JarvisDbRestoreIfNeeded` compares; schema 47. The encrypted `.jvbk` from step 8c is the independent second copy, proven restorable (schema 47). Both are needed; neither replaces the other.
3. **The install scripts did not change since v1.1.28 and `30_SCRIPTS` not since v1.1.32; the `20_SRC` tree did** (item 7), so the v1.1.34 recovery-tools preflight carries one new tree pin and the same blob pins. `RECOVERY_TOOLS_PREFLIGHT_v1134.ps1`, `RELEASE_v1134_STEP10.ps1` (tag, pins, names and the target v1.1.33 changed) and `BACKUP_TESTRESTORE_v1134_AUTO.ps1` were written 2026-12-02 under D150 / D151 (`70_LOGS/v1134_make_docs.py`). Check: `git diff --no-index` of each against its v1133 file at `cc6aff0` shows only those lines.
4. **Rollback tools unchanged.** `30_SCRIPTS/rollback-jarvis.ps1`, `jarvis-deploy-lib.ps1`, `jarvis_release.py` and `manager-recovery.py` have the same blobs at `1fda4bf` as at `cc6aff0` (checked by the generator, CONFIRMED 2026-12-02). Re-check at the tag commit.
5. **Outbound behavior new over v1.1.33:** the built-in SearXNG asks fewer public engines (`google cse`, `yahoo`, `brave`) and at most one search per 3 s; cited research makes at most as many Claude calls as the grant and the daily cap have room for. No new Gmail write, send path, delete or spend; no new service.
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
| 7 | Tools clone with a v1.1.34 preflight | Builder |
| 8 | Dry run, target, rollback target, **mandatory backup and test restore**, recovery key | CJ authorizes; builder runs; CJ for key |
| 9 | Signed request, playbooks signed | CJ |
| 10 | Final check, then Apply | CJ |
| 11 | Post-release verification | CJ authorizes; builder runs |
| 12 | Handoff, RESUME, RELEASES | Builder |

## Step 1: freeze and the Full suite (done)

Done before this runbook (CONFIRMED, build handoff `50_HANDOFF/HANDOFF_20261202_v1134_build.md`): ONE Full suite on a fresh clone of `1f3ffad` (the v1.1.34 code before the D151 fix round; `20_SRC` is identical to the audited `1fda4bf`: `git diff --stat 1f3ffad 1fda4bf -- 20_SRC` is empty), Normal priority, recorder on: `Ran 2761`, `OK (skipped=17)`, exit 0 (`70_LOGS/v1134_full_clean.txt`, SHA-256 `5CE0D0F5B1304BEB711718E488D5EF1AD08C57AD898DADBAFF28AF8D5BB3BBEF`; recorder 0/181 healthz missed, heartbeat max 15.0 s, peak CPU 44.9 %; Edge on the Quadro RTX 5000, D3D11, 0 fallback). Since then the only `40_TESTS` change is the ntfy builder helper's test leaving the release (D151), so the release holds **2755** tests (discovered count at `1fda4bf`, CONFIRMED; the same method gives 2761 at `1f3ffad`).

- `<TESTS_N>` = **2755**, the release's discovered count at the audited commit; nothing in `40_TESTS` changes after it.
- D4 compares its `Ran N` with the tag's `Tests: N` exactly (`jarvis-deploy-lib.ps1:119`, CONFIRMED by code read), so a wrong count stops D4 before install.
- **Stop:** any later change in `20_SRC`, `30_SCRIPTS` or `40_TESTS`.


## Step 2: audit

Done: a fresh Codex run audited `1fda4bf` from the build handoff and wrote `<AUDIT_FILE>` (`60_AUDIT/AUDIT_20261202_v1134_r4.md`, READY, 2 LOW). The parser in `30_SCRIPTS/jarvis_release.py` needs:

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
git tag -a v1.1.34 $c `
  -m "JARVIS v1.1.34" `
  -m "<one-paragraph summary: the D150 fix-up items (task-600 check, drawer links, SearXNG engines and gap, research sizing and claim prompt, failed-job windows). Known defects accepted by CJ: list them.>" `
  -m "Clean-copy regression: <TESTS_N> run, <skipped> skipped, no failures or errors." `
  -m "Audit: <AUDIT_FILE>" `
  -m "Tests: <TESTS_N>"
git cat-file -t v1.1.34
git cat-file -p v1.1.34
python -I -B $tool qualify --repo $repo --tag v1.1.34
git push origin refs/tags/v1.1.34
```

(`$tool` and `$repo` come from step 7. Run the tag block only after the step 7 tools clone exists, or use the T: copy of `jarvis_release.py` for `qualify` as v1.1.28 did; say which in the log.) **Expected:** rev-parse prints the SHA; merge-base exit 0; diff prints nothing; cat-file exit 0 and `tag`; `qualify` prints one JSON line; push reports `[new tag]`.

- **Who:** CJ authorizes; the release owner runs it.
- **Stop:** any other result. If `qualify` refuses, do not push. Never `--force`. A wrong unpushed tag goes to CJ.
- **Send back:** the console output and `git rev-parse v1.1.34` (`<TAG_OBJECT>`).

## Step 5: remote qualification

```powershell
python -I -B $tool qualify --repo $repo --tag v1.1.34 --remote-check
$LASTEXITCODE
```

**Expected:** exit 0 and one JSON line with the tag, `<TAG_COMMIT>`, `<SOURCE_SHA>`, `<AUDIT_FILE>` and `<TESTS_N>`. **Stop:** any `REFUSED:` line. Save as `70_LOGS/v1134_qualify_remote.txt`.

## Step 6: identity

```powershell
git rev-parse v1.1.34 "v1.1.34^{commit}" "v1.1.34^{tree}"
$r = Join-Path $env:TEMP ('jx-v1134-id-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
New-Item -ItemType Directory $r | Out-Null
python -I -B $tool stage --repo $repo --tag v1.1.34 --root $r
python -I -B $tool verify --dir "$r\releases\.staging-v1.1.34"
(Get-FileHash "$r\releases\.staging-v1.1.34\MANIFEST.json" -Algorithm SHA256).Hash
Get-ChildItem $r -Recurse -Force -Attributes ReparsePoint | Select-Object FullName
```

**Expected:** `STAGED`, `VERIFIED`, the hash (`<MANIFEST_SHA256>`), empty reparse list. Read the file count and the service pins from the staged `registry.json` and record them. **Do not delete the folder until the values are saved**; delete only if the reparse list is empty, otherwise report. Save as `70_LOGS/v1134_identity.txt`.

## Step 7: tools clone and preflight

**Prerequisite:** `10_DOCS/RECOVERY_TOOLS_PREFLIGHT_v1134.ps1` and `10_DOCS/RELEASE_v1134_STEP10.ps1`, written 2026-12-02 from the v1133 files: trees `30_SCRIPTS` = `7126c84a62aa540af52bcf963169cc9c5c05870c` (unchanged), `20_SRC` = `33841eb97e5c8f25f36d4f7f86cfef5a151465c7` at `1fda4bf04e2a4522ae25a219b9dad01100adb17b` (CONFIRMED by `git rev-parse`). Tools pin: `1fda4bf` until the tag, then one docs-only re-pin to the tag commit `<TAG_COMMIT>`. The preflight is run from `$repo`, never from `$clone`, in every `-Mode Check`.

Run the launch check (P-08 step 0: a Windows PowerShell window with PowerShell 7 module paths first cannot find `Get-FileHash`), then:

```powershell
$repo = 'T:\010_AITOOLS\JARVIS-ENGINE'
$pin  = 'c0024c9ffe585325ded5544498ad9698e35e7b13'   # the tag commit, <TAG_COMMIT> (re-pin c5e1c88)
(Get-Volume -DriveLetter T).FileSystemLabel
git -C $repo hash-object 10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1134.ps1
$out = powershell -NoProfile -ExecutionPolicy Bypass -File "$repo\10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1134.ps1" -Mode Clone -Commit $pin
$out; $LASTEXITCODE
$base = @($out)[-1]; $clone = "$base\repo"; $tool = "$clone\30_SCRIPTS\jarvis_release.py"; $post = "$clone\10_DOCS\P03_POST_CHECKS.py"
```

**Expected:** the label `AITOOLS`, the pinned blob, the folder as the last line, exit 0. **Stop:** any `PREFLIGHT STOP:` or other exit. Before steps 8 and 10, clear and scan T: with `10_DOCS/RECOVERY_CLEAR_T_CACHES.ps1` then `-Mode ScanT`; re-read its pinned blob at the final source SHA (UNVERIFIED that it is unchanged).

`INSTALLED_STATE_CHECK_1-6.py` and `P03_POST_CHECKS.py` are unchanged since `7c425c0` (CONFIRMED: blobs at `1fda4bf` equal `cc6aff0`'s, checked by the generator, 2026-12-02); they ran at v1.1.33's step 11 with both schemas at 47.

## Step 8: dry run, target, rollback target, backup, key

**8a. Dry run.** Clear and scan first. Dry run is the default.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.1.34 *> T:\010_AITOOLS\JARVIS-ENGINE\70_LOGS\v1134_dry_run.txt
$LASTEXITCODE
```

**Never add `-Apply` here.** **Expected:** `[OK]` preflight lines, `v1.1.34 qualifies (Tests: <TESTS_N>; <AUDIT_FILE>)`, `Found: current release <ROLLBACK_TARGET>`, an upgrade plan, `DRY RUN: nothing was changed`. **Stop:** exit 1 or 2, any `[STOP]`, `STOPPED:` or `INSTALL REFUSED:`, or a current release that is not what step 8b records.

**8b. Target and rollback target (live read, decides the rollback target).** Under D150 the builder runs the reads read-only (they read `C:\Jarvis`). Record `nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv`, `ollama ps` / `ollama list` (names and digests), and OLLAMA_NUM_PARALLEL / OLLAMA_KEEP_ALIVE (expected 1 and 24h, recorded, not changed) in `70_LOGS/v1134_step8b_gpu.txt`. Also record that `C:\Jarvis\releases\.staging-v1.1.23`, `.staging-v1.1.29` and `C:\Jarvis\releases\v1.1.34` exist or not (the first two are left untouched unless `.staging-v1.1.29` blocks the dry run, then D150's move applies; the third must be absent).

```powershell
python -I -B $tool current --root C:\Jarvis
python -I -B $tool previous --root C:\Jarvis
python -I -B $tool verify --dir C:\Jarvis\current
Get-Content C:\Jarvis\current\RELEASE.json -Raw
(Get-FileHash C:\Jarvis\current\MANIFEST.json -Algorithm SHA256).Hash
Get-Content C:\Jarvis\releases\history.json -Raw
python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py" > 70_LOGS\v1134_preinstall_state.txt 2>&1
python -I -B $post >> 70_LOGS\v1134_preinstall_state.txt 2>&1
python -I -B $tool schema --file C:\Jarvis\home\data\jarvis.db
```

**Expected:** `current` prints the tag the dry run found. `<ROLLBACK_TARGET>` is **the tag and commit in `RELEASE.json` as read here**, and goes into the request from this read, not from this document. Today's expectation is `v1.1.28` / `cc6aff0c26fb5e6c13a8506b28a9331903edf6fd`; if the read says anything else, **stop and tell CJ** before going on. `verify` prints `VERIFIED`; `schema` prints `ok <installed schema>` (expected `ok 47`). Record the target's manifest SHA-256. **Stop:** any mismatch between `current`, `RELEASE.json` and the dry run, or an unexplained `"current"` field (check item 7).

**8c. MANDATORY: take the backup, then prove it restores.** No install without both parts.

1. **Make a fresh encrypted backup now**, after the last change to live data you care about, with Jarvis running normally: CJ runs `C:\Jarvis\bin\jarvis.cmd backup-now` (`jarvis backup-now`, "one encrypted backup now (D30), exactly as the nightly job does"; invocation UNVERIFIED for this release). It writes `C:\JarvisBackup\jarvis-backup-<date>-<time>.jvbk`. Confirm the new file's name and time:

```powershell
Get-ChildItem C:\JarvisBackup -Filter 'jarvis-backup-*.jvbk' | Sort-Object Name | Select-Object -Last 3 Name, Length, LastWriteTime
```

2. **Test-restore that exact file into a scratch folder.** CJ runs the BACKUP_TESTRESTORE pattern (it needs the recovery key, so agents never run it):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\10_DOCS\BACKUP_TESTRESTORE_v1134_AUTO.ps1 -File C:\JarvisBackup\<the file from part 1>
```

   It checks the backup's tag before writing anything, decrypts into a new scratch folder, checks every SHA-256 in the bundle, runs `schema` on the database copy, deletes the plain copy, and checks the `.jvbk` is unchanged. It never touches live data. It ends `RESTORE TEST PASSED` (exit 0) or `FAILED` / `REFUSED` (exit 1). Under D150 the builder runs `BACKUP_TESTRESTORE_v1134_AUTO.ps1` (the v1128 AUTO script used at the v1.1.28 install, from the v1.1.22 one audited READY with v1.1.22, with tag, pin and names changed only). Its self-test `BACKUP_TESTRESTORE_v1134_AUTO_SELFTEST.ps1` runs on synthetic backups first.

3. **Expected:** `RESTORE TEST PASSED`, the restored database `ok 47` (equal to step 8b's live read), and the same file name as in part 1. **Stop:** anything else. Do not install on an untested backup.

4. The matched `jarvis_<time>_pre-v1.1.34.db` that Apply makes at step D7 is the file a rollback compares (and would restore only if the schemas differed). It cannot exist yet; step 11 checks it. Its schema must read `ok 47` (v1.1.34 adds no migration).

**8d. Recovery key: CJ only.** Confirm the password-manager entry exists without revealing it. Run `C:\Jarvis\bin\jarvis.cmd doctor` and read `the backup key is stored` and `last good backup`. **Send back only:** entry present yes/no, key stored yes/no, last good backup date. **Stop:** either is no. (The restore test in 8c already proves the key opens the file; this checks the entry is where CJ expects.)

## Step 9: signed request and playbooks

Under D150 there is no manual signature: the request below and the two playbooks (`RECOVERY_PLAYBOOK_P10_ROLLBACK_v1134.md`, `RECOVERY_PLAYBOOK_P11_FAILED_APPLY_v1134.md`) are filled from real reads and their signature lines read "Approved under D150 (CJ via chat 2026-12-02 ~10:20 and 13:46 EST: D144-D148's terms (D117's) carried to the v1.1.34 install; no manual signature)". `SIGN_v1134.ps1` does not exist and is not needed. P-10 section 0 states what a rollback does for this release (code-only expected).

## Step 10: final check, then Apply

Run from CJ's own non-elevated PowerShell on the local PC, in the step 7 window. Run clear and scan, `-Mode Check -Base $base -Commit $pin`, `qualify --remote-check`, `current` (must equal `<ROLLBACK_TARGET>`), `verify` on it, the 8c backup file still present and unchanged, and `Test-Path C:\Jarvis\releases\v1.1.34` (must be False). `10_DOCS/RELEASE_v1134_STEP10.ps1` (written 2026-12-02 from the v1133 script: tag, pins, names and the target v1.1.33 changed; every check kept) scripts them; the v1133 script pins the v1.1.33 tag and would refuse. Apply is:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.1.34 -Apply
$LASTEXITCODE
```

Do not add `-ExpeditedLocalInstall`, `-ScopedFullDeferral` or `-FrozenCommit`. **Run it once. Do not run it a second time, whatever it prints.**

**Beside the Apply (D150), two separate processes started just before 10b, stopped after it; neither is part of the installer:** (1) a `healthz` poll of the live dashboard every 30 s to `70_LOGS/v1134_d4_healthz_poll.txt` (status, time, heartbeat age); (2) `python -B 40_TESTS\suite_cpu_recorder.py record --out 70_LOGS\v1134_d4_cpu.csv --src 20_SRC --stop-file <file>` from the T: checkout (10 s rows; the D4 window is cut from the CSV by the D4 start/end times in the Apply output) (read-only on `C:\Jarvis\home\data\jarvis.db`, `mode=ro`). Compare against the build run (`v1134_suite_cpu.csv`: 0/181 healthz missed, beat max 15.0 s, peak CPU 44.9 %) and the v1.1.33 D4 (`v1133_d4_healthz_poll.txt`: 68/69 = 200, the one miss during the switch's dashboard restart, worst beat 14.7 s).

- **Read the lines, not the exit code.** Required: `DEPLOYED v1.1.34`, `INSTALLED: YES`, `STARTED: YES`, `HEALTHY: YES`. Exit codes (from v1.1.28, re-read in the changed `jarvis-install-lib.ps1`): 0 all good; 3 means `HEALTHY` was not YES; 4 means the workflow acceptance is pending or not recorded. Health waits up to 420 s.
- **Acceptance prompt:** the installer asks `enter ACCEPTED: <what you verified>`. CJ types it only after exercising the installed workflow. Blank is allowed and leaves the install healthy but incomplete (exit 4).
- **D4** runs the release's own suite; it must print the same total as `<TESTS_N>` and an `OK` line.
- **Stop:** `DEPLOY FAILED (...)`, `INSTALL REFUSED`, `recovery FAILED`, any line not YES. Keep the output, do not retry. A failed Apply uses up v1.1.34 (the release folder blocks a re-run, and tags never move).
- **Which playbook:** `DEPLOY FAILED` at D6, D7 or D8 -> P-11. Install finished but `HEALTHY: NO` or step 11 fails -> P-10. A D9 failure ran the installer's own automatic recovery; neither playbook applies; report. Anything else: stop, take no pre-approved action, report.
- **After the install, new data starts to pile up.** From the first start, every task, send card and memory row Jarvis writes exists only in the v1.1.34 database. The longer v1.1.34 runs, the more a rollback loses. If CJ is going to roll back, earlier is cheaper.

## Step 11: post-release verification

Read-only, tools clone. Save as `70_LOGS/v1134_postinstall_state.txt`.

```powershell
python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py" > 70_LOGS\v1134_postinstall_state.txt 2>&1
python -I -B $tool current --root C:\Jarvis
python -I -B $tool previous --root C:\Jarvis
python -I -B $tool verify --dir C:\Jarvis\current
python -I -B $tool verify --dir C:\Jarvis\releases\<ROLLBACK_TARGET>
$bk = @(Get-ChildItem C:\Jarvis\backups -Filter 'jarvis_*_pre-v1.1.34.db' | Where-Object { $_.Name -match '^jarvis_.+_pre-v1\.1\.34\.db$' })
$bk.Count
python -I -B $tool schema --file $bk[0].FullName
python -I -B $tool schema --file C:\Jarvis\home\data\jarvis.db
```

| Check | Required |
|---|---|
| `current` | `v1.1.34`; `RELEASE.json` tag, commit `<TAG_COMMIT>`, audited `<SOURCE_SHA>`, tests `<TESTS_N>` |
| Manifest | `VERIFIED`; hash equals `<MANIFEST_SHA256>`; service pins match step 6 |
| `previous` | `<ROLLBACK_TARGET>`; it verifies |
| Schema | live `ok 47` (no migration); matched backup `ok 47` (the installed schema read at step 8b). |
| Matched backup | exactly one `.db`, its `.manager.zip` beside it |
| 8c backup | the `.jvbk` from step 8c is still present and its file size unchanged |
| Health | `core_start` shows `release=v1.1.34`, task running, `healthz` 200, no failed marks (CJ health-check-after-load rule) |
| Gates | Gmail and Calendar mutation gates still OFF (read from settings, not from this document) |
| `history.json` | exactly one new `switch` entry for `v1.1.34`, plus one `workflow_acceptance` entry when ACCEPTED was typed |
| Private access | enabled flag and port equal the request's recorded values |
| Sends | no email sent by the install or the first run; send cards, if any, are proposals waiting for CJ |
| Spam-filter answer (CJ rule 2026-11-17) | after the spam-filter's first live run, its answer text passes the claims gate: no `Not done:` note on any claim (every labelled/archived/proposed claim backed by the task record) |
| Tree re-verify AFTER the live checks (CJ rule 2026-11-17) | `python -I -B 30_SCRIPTS\jarvis_release.py verify --dir C:\Jarvis\current` prints `VERIFIED`, and a file-level diff of `C:\Jarvis\current\20_SRC` against `MANIFEST.json` shows no extra, missing or changed file (no `.pyc`) |

Under D150, P-10 is pre-authorized only for an unhealthy install or a failed step 11 row; an agent or plan failure in the live checks is not a rollback trigger (acceptance stays pending, a fix plan is written). No ad-hoc fix and no second install.

## Step 11b: v1.1.34 live checks (D150)

Run after step 11 passes, one at a time; check `healthz`, the dashboard and failed marks after each, and save each output
to `70_LOGS/v1134_live_<n>.txt`. No mail text is printed in any log; no send without CJ's click; $0 spend.

| # | Check | Pass |
|---|---|---|
| 1-3 | Version, `healthz`, `jarvis doctor` | v1.1.34; 200; "nothing wrong" |
| 4 | Settings unchanged by the install | route facts before = after (Claude caps / Codex cap 0, brain modes, agent models, private access); schedules + grants fingerprint before = after |
| 5 | D150: public Quick and Deep research on Claude | one Research Desk Quick and one Deep public question through the dashboard path: plan / answer answered by `claude`, support checks local; claims kept vs task 609's 19/30; the run stays inside the use_ai grant room (CJ-only cap, not changed) |
| 6 | D150: per-engine search counts | the research run's built-in SearXNG searches report per-engine result counts (`google cse`, `yahoo`, `brave`) and unresponsive engines; no dropped engine asked |
| 7 | D150: each side tab by direct link | Automation, Backup, Gmail, Search, File Inbox opened cold by `#drawer=` link on the live dashboard (real GPU Edge): the side tab opens |
| 8 | D150: failed-job windows | the activity page shows the lifetime failed total with the last 24 h and 7 days counts; the counts match a read-only database count |
| 9 | D150: the next inbox-watcher run | the next scheduled inbox-watcher run is done/ok (no `step_check_failed`); its planner calls answered by `claude` |
| 10 | Send cards, spam switch, failed tasks; providers; health | nothing sent; switch unchanged; no new failed task caused by the release; `healthz` 200, no failed marks, tree re-verify `VERIFIED` (no `.pyc`) |


All pass: ACCEPTED for v1.1.34 (D150 terms); the schedules are kept as they are. A real fail: no rollback unless unhealthy, no second Apply; acceptance stays pending and a fix plan is written.

## Step 12: records

Write `50_HANDOFF/HANDOFF_<YYYYMMDD>_v1134_install.md` (changes, evidence, CONFIRMED vs UNVERIFIED, known issues). Update `RESUME.md`, `10_DOCS/RELEASES.md`, commit, push, confirm the push.

---

# CJ release approval request

**Filled 2026-12-02 by the builder from real reads (D150 / D151).** Still invalid until CJ confirms the key (step 8d), signs, and step 10 re-checks fresh state. It approves one install of the exact release below, once.

| Field | Value |
|---|---|
| Release class | Full (D92), qualified-tag path |
| Audited commit (final source) | `1fda4bf04e2a4522ae25a219b9dad01100adb17b` |
| Tag, commit, object | `v1.1.34`, `c0024c9ffe585325ded5544498ad9698e35e7b13`, `8b0550956f90cda8d5fe4a64d5ceb023b4f667fe` (`70_LOGS/v1134_tag.txt`; local qualify before push and `--remote-check` exit 0) |
| Audit | `60_AUDIT/AUDIT_20261202_v1134_r4.md`, verdict READY, 2 LOW (logged, not fixed) (Audited HEAD `1fda4bf04e2a4522ae25a219b9dad01100adb17b`; a fresh Codex `gpt-6-sol` run under D150 / D151 (round 4; r1-r3 NOT READY on the ntfy builder helper only), committed by Codex as `3d45d7b` in its local clone, pushed unchanged by the builder) |
| Suite | ONE Full suite on a fresh clone of `1f3ffad` (the v1.1.34 code before the D151 fix round; `20_SRC` is identical to the audited `1fda4bf`: `git diff --stat 1f3ffad 1fda4bf -- 20_SRC` is empty), Normal priority, recorder on: `Ran 2761`, `OK (skipped=17)`, exit 0 (`70_LOGS/v1134_full_clean.txt`, SHA-256 `5CE0D0F5B1304BEB711718E488D5EF1AD08C57AD898DADBAFF28AF8D5BB3BBEF`; recorder 0/181 healthz missed, heartbeat max 15.0 s, peak CPU 44.9 %; Edge on the Quadro RTX 5000, D3D11, 0 fallback). Since then the only `40_TESTS` change is the ntfy builder helper's test leaving the release (D151), so the release holds **2755** tests (discovered count at `1fda4bf`, CONFIRMED; the same method gives 2761 at `1f3ffad`); `<TESTS_N>` = 2755 |
| Manifest SHA-256 / pins | `A45B340621C61F7CE1316813F07866F5B2C6F1677E90C841AE4F0648C829BFE5`, file count `569` / `registry.json` SHA-256 `64A24ED0BDF41ABDECAC6A0B15C23EA9222CB7528B2640AA94D6607487B3C5B6` (re-pinned at 1f3ffad) (`70_LOGS/v1134_identity.txt`) |
| Dry run (step 8a) | exit 0; `v1.1.34 qualifies (Tests: 2755; 60_AUDIT/AUDIT_20261202_v1134_r4.md)`; `Found: current release v1.1.33`; `DRY RUN: nothing was changed` (`70_LOGS/v1134_dry_run.txt`, `v1134_step7_8a.txt`) |
| Target (fresh, step 8b) | `v1.1.33`, `cc6aff0c26fb5e6c13a8506b28a9331903edf6fd`, schema ok 47, integrity ok, healthz 200, doctor nothing wrong (`70_LOGS/v1134_step8b_reads.txt`, `v1134_preinstall_state.txt`, `v1134_step8d_doctor.txt`); GPU Quadro RTX 5000 15360 MiB, driver 621.24, gpt-oss:20b loaded 100% GPU, NUM_PARALLEL 1, KEEP_ALIVE 24h (`v1134_step8b_gpu.txt`); spam-move switch ON for spam-filter (CJ's), schedules + grants fingerprint `a897e410...` (unchanged since before the v1.1.33 install) (`v1134_state_before.txt`); brain mode `claude_first`, Claude cap 100, Codex cap 0, inbox-watcher model `claude_first` (`v1134_route_facts_before.txt`, `v1134_state_before.txt`) |
| Rollback target (fresh, from `C:\Jarvis\current\RELEASE.json`, step 8b) | `v1.1.33` / `cc6aff0c26fb5e6c13a8506b28a9331903edf6fd` (live read) with `VERIFIED` and manifest SHA-256 `4CEF0E734F4577EABE889AA1DDE9B99506F02E50CF3B8887FB29389653FA9759` |
| Schema change | none (47 -> 47). A rollback is expected to be code-only: `database: unchanged`, rows written after the install kept. Accepted: Approved under D150 / D151 (CJ via chat 2026-12-02 ~10:20 and 13:46 EST: D144-D148's terms (D117's) carried to the v1.1.34 install; no manual signature) |
| Mandatory backup (step 8c) | `.jvbk` file `C:\JarvisBackup\jarvis-backup-20261202-140523.jvbk` (6141208 bytes, SHA-256 `B7978967A57E0972D0F25BDFCB735C0AADB5A57B402DAE9CF04F532D138EE08A`), test restore `RESTORE TEST PASSED`: yes (AUTO, self-test 7/7; 533 file hashes match), restored schema `ok 47` (`70_LOGS/v1134_backup_testrestore.txt`, `v1134_backup_testrestore_selftest.txt`, `v1134_backup_now.txt`) |
| Accepted defects and WATCH LIST | Audit `AUDIT_20261202_v1134_r4.md` LOWs (not fixed, D151): `claims_that_fit` keeps one claim when only 1-2 AI calls are left; a future-dated failed row counts in the 24 h / 7 days windows. The v1.1.34 tag message says v1.1.34 where it means v1.1.33 in 3 places (wording only; the tag is not moved). Carried: `AUDIT_20261201_v1134_r1.md` LOWs (cancel-check deadline cases); `v1132` / `v1131` / `v1130` LOWs; the 4 legacy live rows. Open WATCH LIST items (RESUME) stay on watch. The CPU recorder and healthz poll are not part of D4. |
| Gmail and Calendar mutation gates | OFF before install, 2026-12-02: not stored settings; `_gmail_mutations_enabled` and `_calendar_mutations_enabled` are only read with a False default and never assigned in `20_SRC` at `c0024c9` (`git grep` at the tag: 0 assignments); must be OFF after |
| Private access (enabled, port) | off, 8766 (as at v1.1.33; not changed by this release) |
| Recovery | P-10 blob `64bbc435d68e95a05d66794a56bd60aa8bbfb403` (SHA-256 `B371118B8564D010A9C6F279DDBD94963F2D2CFD18D048941A54F0DD9F7DFB60`), P-11 blob `070a3e95bf329b7a5cae3009fcb24e0ad4f9a522` (SHA-256 `68442EEB97FD1410114D0B8474955826A193CB5F4D55C6AC21DCDA1A97D2159E`); tools preflight blob `01a4493798de3741210c8f43746b81e1512a48c6`; key present: `jarvis doctor` says the backup key is stored and the 8c AUTO test-restore opened the backup with it (`70_LOGS/v1134_step8d_doctor.txt`); password-manager entry: CJ only, not checked | 
| Expiry | Single use. Void on Apply start, end of the signing day, or any change to the tag, manifest, state above, backup, or either playbook. |

Approved under D150 / D151 (CJ via chat 2026-12-02 ~10:20 and 13:46 EST: D144-D148's terms (D117's) carried to the v1.1.34 install; no manual signature).   Date and time: 2026-12-02 (filled by the builder)   Text approved: request blob e2839d2f716bb542178c75455cbf75971ef4a668, SHA-256 2C8339F5958600437EF0C4796487888258C14196F03052CD6753B9E8D59D5AD7; P-10 blob 64bbc435d68e95a05d66794a56bd60aa8bbfb403, SHA-256 B371118B8564D010A9C6F279DDBD94963F2D2CFD18D048941A54F0DD9F7DFB60; P-11 blob 070a3e95bf329b7a5cae3009fcb24e0ad4f9a522, SHA-256 68442EEB97FD1410114D0B8474955826A193CB5F4D55C6AC21DCDA1A97D2159E.
