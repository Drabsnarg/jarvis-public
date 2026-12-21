# v1.1.29 install runbook and approval request

**PREPARED ONLY. Nothing here has been run, and nothing here authorizes a tag or an install.**

Written 2026-11-30 by Claude Code (builder), docs-only, from the v1.1.28 draft of this file (7c425c0, via `70_LOGS/v1129_make_docs.py`), with the release-specific prose rewritten by `70_LOGS/v1129_runbook_edit.py`. v1.1.28 is live, healthy and workflow ACCEPTED (installed 2026-11-26 under D138, ACCEPTED D139, `history.json` 12:43:11 UTC). v1.1.29 is D140 (Functional Jarvis Section 2: the research helper with real citations, Quick / Deep, Research Desk start / progress / cancel / cited report; status-tag type; a retried task alerts only when it finally fails; Manrope declaration removed), D141 (dated prompts preferring the newest and official sources; one local support check per claim; the light-theme `--on-failed` token; a retry of the same task is not a new run; a malformed reply keeps its well-formed objects), D143 (private research routed to the Claude subscription lane, Groq or local only; never searched) and D144 (the private-run fetch boundary reads the hostname unless the host came from the run's own search results). **No migration: schema stays 47.** Standing approval: **D144** (CJ via chat 2026-11-29 22:26-22:27 EST: D117 terms carried to the v1.1.29 install; no manual signature; P-10 pre-authorized only for an unhealthy install or a failed step 11). Release class is **Full** (D92, `10_DOCS/EXPEDITED_LOCAL_RELEASE_POLICY.md`): the qualified-tag path. Do not pass `-ExpeditedLocalInstall`.

Labels: **CONFIRMED** (seen), **UNVERIFIED** (read in code or docs, not run), **HYPOTHESIS**. Every value written as `⟨FILL AT RELEASE⟩` is not known yet. It is filled from a real read at the step named next to it, never guessed.

## What is different from v1.1.28 (the live release), in plain words

1. **The database does not change: schema 47 -> 47.** `git diff 7c425c0 0218c88 -- 20_SRC/jarvis_engine/db.py` is empty (CONFIRMED 2026-11-30). So a rollback to v1.1.28 is expected to be **code-only**: `Invoke-JarvisDbRestoreIfNeeded` (`jarvis-deploy-lib.ps1:325-351`, unchanged) restores only when the live schema differs from the matched pre-install backup's; both read 47, so `database: unchanged` is expected, rows written after the install are KEPT and the pause state is not changed (P-10 section 0; code read CONFIRMED, real install UNVERIFIED).
2. **Product code (19 files in `20_SRC`, `git diff --name-only 7c425c0 0218c88 -- 20_SRC`):** engine `cited_research.py` (new: the research-helper's fixed workflow, the D143 guard and route record), `agents.py` + `agent_work.py` (the guard on every run, alert on the final failure only, a retry is not a new run), `agent_tools.py` (web_fetch / fetch_public_url private-run checks), `query_privacy.py` (`private_run`, `url_words`, `private_url`), `research_desk.py` (the `private_run` search guard), `wrapper.py` + `lanes.py` + `subscription_lanes.py` (D143 `private_route`), `grants.py`, `registry.json` (8 sha256 re-pins); GUI `runtime.py` (research start / cancel / report routes) and 7 `static/` files (Research Desk, status tags, `--on-failed`, Manrope removed). No migration, no send path, no delete, no spend, no release-tool or installer change (audit `AUDIT_20261130_v1129_r3.md` READY at `0218c88`, after the earlier v1.1.29 audits of D140/D141/D143).
3. **Tests:** new `test_v1129_research.py`, `test_v1129_research_browser.py`, `test_v1129_alerts.py`, `test_v1129_ui.py`, `test_v1129_ui_browser.py`, `test_v1129b_research.py`, `test_v1129b_research_browser.py`, `test_v1129b_runs_cap.py`, `test_v1129b_ui.py`, `test_v1129b_ui_browser.py`, `test_v1129c_private_research.py` (23), `test_v1129d_private_fetch.py` (17); `test_v1128_overlays_browser.py` (banner contract, test only), `test_a109_sphere_browser`, `test_sphere_vendor`, `test_v1120_s1_fix2` updated. D4 runs **2655** tests.
4. **The pre-install database backup is mandatory.** It is taken before the install and it is test-restored, not just present (step 8c). If it cannot be made and checked, there is no install. It is schema 47, the same schema v1.1.29 runs on.
5. **Full suite.** Full run 2 on a fresh clone of the audited commit `0218c88`, Normal priority, recorder on: `Ran 2655`, `OK (skipped=17)`, exit 0 (`70_LOGS/v1129d_full_clean_run2.txt`, SHA-256 `E8625AFE76EFE22B358BC325A43B52B25C2D8308621FFCB3C60B257AD2AC26D1`; recorder 0/158 healthz missed, heartbeat max 17.2 s, peak CPU 48.6 %; 48 Edge runs on the Quadro RTX 5000, D3D11, 0 fallback). Full run 1 on the same commit had 2 browser failures in the untouched v1.1.28 UI; CJ's rule applied (each alone 3x: perf 3/3, overlay 2/3, a pre-existing `#scrim` race); evidence in `50_HANDOFF/HANDOFF_20261129_v1129_r4.md`. The install's D4 runs the same suite again at the tag.
6. **The rollback target is read from the live machine at install time.** The expected answer is v1.1.28, but this document does not decide it. The read does (step 8b).
7. **The install scripts did NOT change after v1.1.28; the `30_SCRIPTS` tree did.** `git diff --name-status 7c425c0 0218c88 -- 30_SCRIPTS` lists only one added file, `30_SCRIPTS/v1129_contrast.py` (a build-time contrast check); every existing file, including `install-jarvis.ps1` (71e56444), `jarvis-install-lib.ps1` (c18bdfe0), `jarvis-deploy-lib.ps1`, `rollback-jarvis.ps1`, `jarvis_release.py` and `manager-recovery.py`, has the same blob (CONFIRMED 2026-11-30). So the v1.1.29 preflight is the v1128 preflight with **both** tree pins changed (`30_SCRIPTS` = `24b0069abf3e1c68ad7259015d794f0f0eb59c4d`, `20_SRC` = `a739d70ec025a52fc16037a915288023d1d9af96`); the four recovery-tool blob pins and the allowed psutil binary are unchanged.
8. **Beside the Apply (D144):** `40_TESTS/suite_cpu_recorder.py record` runs as a separate process writing `70_LOGS/v1129_d4_cpu.csv`, and `healthz` is polled every 30 s during D4. Neither touches the installer. The install runs unattended overnight (D144); CJ may or may not use the PC.
9. **Open, CJ's (D144):** the spam-move switch stays as CJ set it (ON for spam-filter since 2026-11-25); schedules, grants, the Claude / Codex lane caps (0), the brain mode and the research-helper's `model local` setting are not changed by this install; the centerpiece setting is not changed; the 4 legacy live rows are not scrubbed.


## Facts and placeholders

| Item | Value | Label |
|---|---|---|
| Proposed version | `v1.1.29` (D140, D141, D143, D144) | CONFIRMED 2026-11-30 |
| Last installed tag | `v1.1.28`, tag commit `7c425c02336d6d3e5dc1b1e960293567c74fd0c1`, tag object `e8ea9a8a364189f698023d7eb5ce416f33b08f1f` (`git rev-parse`, 2026-11-30), live, healthy and workflow ACCEPTED (D139, `history.json` 2026-11-26 12:43:11 UTC). | CONFIRMED 2026-11-30 |
| `<SOURCE_SHA>` (final source) | `0218c88e19860b70149e3c312414efef9e4aca46`: `jarvis_release.audit_facts()` on the audit = `('READY', '0218c88e19860b70149e3c312414efef9e4aca46')`, last line `VERDICT: READY` (checked again at the tag, `70_LOGS/v1129_tag.txt`); no change in `20_SRC`, `30_SCRIPTS` or `40_TESTS` after it (`git diff --name-only 0218c88 HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` empty). | CONFIRMED 2026-11-30 |
| `<AUDIT_FILE>` | `60_AUDIT/AUDIT_20261130_v1129_r3.md` (Codex `gpt-6-sol`, builder-launched under D144 with `--sandbox workspace-write`; Codex committed it in its own local clone as `47c0da7` because its sandbox cannot write the main `.git` or reach GitHub with credentials; the builder fast-forwarded main to that commit and pushed it unchanged; blob `a239c6af5ad4970edfd56ff611b0ea3fd432d5c8`), verdict READY, no finding. | CONFIRMED 2026-11-30 |
| `<TESTS_N>`, `<FULL_RESULT>` | `2655`: Full run 2 on a clean clone of `0218c88` (the audited commit; the tag adds docs only): `Ran 2655 tests`, `OK (skipped=17)` (`70_LOGS/v1129d_full_clean_run2.txt`). | CONFIRMED |
| `<TAG_COMMIT>`, `<TAG_OBJECT>`, `<MANIFEST_SHA256>` | `e44f2081e34ae40ce7aa2f8209d4f63345d51cd2`, `c4614c2cdcc387bf20bcaccc4814f8e0c555f5a8`, `A65A0B706F097601EB1D511939869EEDB074D14CCACC1968B635E00B202F0762` (`70_LOGS/v1129_tag.txt`, `v1129_identity.txt`) | CONFIRMED 2026-11-30 |
| `<ROLLBACK_TARGET>` | Whatever `C:\Jarvis\current\RELEASE.json` says is installed **at install time**. Expected: `v1.1.28` / `7c425c02336d6d3e5dc1b1e960293567c74fd0c1`. **Verified at step 8b; the live read wins over this table.** | UNVERIFIED |
| Schema | Installed is expected to be **47** (read at step 8b). The candidate is **47** too (no migration, item 1): after the install the live schema reads `ok 47` and the matched pre-install backup `ok 47`. | UNVERIFIED until step 8b and step 11 |
| Gmail and Calendar mutation gates | OFF. Install must not change them. | Check at step 12 |
| Service pins | Read from the staged `registry.json` at step 6. `registry.json` changed in v1.1.29 (8 sha256 values re-pinned at `0218c88`), so the values differ from v1.1.28's `1452C4B0...BFAF`; the read decides. | Step 6 |
| Staging folders | `C:\Jarvis\releases\.staging-v1.1.23` and `C:\Jarvis\scratch\u4-v1.1.23-20261120-081116` are left untouched (D144). The v1.1.29 Apply stages to `.staging-v1.1.29`. | Step 8b |

## Pre-install check items (carry into step 8; do not explain away)

1. **No migration means a code-only rollback.** Rollback to `<ROLLBACK_TARGET>` after v1.1.29 has started is expected to switch code only (`database: unchanged`): rows written after the install are KEPT and the pause state is not changed (P-10 section 0). A `database: restored` result is unexpected (the live schema differed from the backup's): stop and report. Under D144, P-10 is pre-authorized only for an unhealthy install or a failed step 11.
2. **Which backup does a rollback use?** None is expected to be restored (item 1). The matched `jarvis_<time>_pre-v1.1.29.db` (+ `.manager.zip`) that Apply makes at step D7 (it stops Jarvis first, so it is consistent) is still the file `Invoke-JarvisDbRestoreIfNeeded` compares; schema 47. The encrypted `.jvbk` from step 8c is the independent second copy, proven restorable (schema 47). Both are needed; neither replaces the other.
3. **The install scripts did not change since v1.1.28; the `30_SCRIPTS` and `20_SRC` trees did** (item 7), so the v1.1.29 recovery-tools preflight carries two new tree pins and the same blob pins. `RECOVERY_TOOLS_PREFLIGHT_v1129.ps1` (the two tree pins and comment lines differ from the v1128 file), `RELEASE_v1129_STEP10.ps1` and `BACKUP_TESTRESTORE_v1129_AUTO.ps1` (tag, pins, target and names changed only) were written 2026-11-30 under D144 (`70_LOGS/v1129_make_docs.py`). Check: `git diff --no-index` of each against its v1128 file shows only those lines.
4. **Rollback tools unchanged.** `30_SCRIPTS/rollback-jarvis.ps1`, `jarvis-deploy-lib.ps1`, `jarvis_release.py` and `manager-recovery.py` have the same blobs at `0218c88` as at `7c425c0` (58920df7, 107ed35c, 35a5616f, 280d1bb9; CONFIRMED 2026-11-30). Re-check at the tag commit.
5. **Outbound behavior new over v1.1.28:** the research helper's fixed workflow searches the loopback SearXNG and reads public pages (`public_fetch`: https, public addresses, no redirect followed by the transport; text only; untrusted) for research tasks only; a private question is never searched and its queries and fetch URLs pass the private-run rules (D143, D144). Private research content may reach the Claude subscription lane or Groq only when CJ enables them (Claude cap 0 live; research-helper `model local` live, so it runs local). No new Gmail write, send path, delete or spend (audit). The spam-move switch is ON for spam-filter (CJ, 2026-11-25) and is not changed; the subscription lanes stay behind runtime caps 0. Record the switch state and the two caps in the request.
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
| 7 | Tools clone with a v1.1.29 preflight | Builder |
| 8 | Dry run, target, rollback target, **mandatory backup and test restore**, recovery key | CJ authorizes; builder runs; CJ for key |
| 9 | Signed request, playbooks signed | CJ |
| 10 | Final check, then Apply | CJ |
| 11 | Post-release verification | CJ authorizes; builder runs |
| 12 | Handoff, RESUME, RELEASES | Builder |

## Step 1: freeze and the Full suite (done)

Done before this runbook (CONFIRMED, r4 handoff `50_HANDOFF/HANDOFF_20261129_v1129_r4.md`): Full run 2 on a fresh clone of `0218c88` at NORMAL priority, run alone, recorder on: `Ran 2655`, `OK (skipped=17)`, exit 0 (`70_LOGS/v1129d_full_clean_run2.txt`, SHA-256 `E8625AFE76EFE22B358BC325A43B52B25C2D8308621FFCB3C60B257AD2AC26D1`). Run 1 on the same commit failed 2 browser tests of the untouched v1.1.28 UI; CJ's rule (alone 3x, then one more Full run) was followed.

- `<TESTS_N>` = **2655**, the real run's total at the audited commit; nothing in `40_TESTS` changes after it.
- D4 compares its `Ran N` with the tag's `Tests: N` exactly (`jarvis-deploy-lib.ps1:119`, CONFIRMED by code read), so a wrong count stops D4 before install.
- **Stop:** any later change in `20_SRC`, `30_SCRIPTS` or `40_TESTS`.


## Step 2: audit

Done: Codex audited `0218c88` from the r4 handoff and wrote `<AUDIT_FILE>` (`60_AUDIT/AUDIT_20261130_v1129_r3.md`, READY, no finding). The parser in `30_SCRIPTS/jarvis_release.py` needs:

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
git tag -a v1.1.29 $c `
  -m "JARVIS v1.1.29" `
  -m "<one-paragraph summary: subscription AI lanes (claude -p, codex exec; caps 0 until CJ sets them), keep_alive follows the host, older-draft refusal, spam skip-already-labelled, schedule-fits-cap, built-in search routing. Known defects accepted by CJ: list them.>" `
  -m "Clean-copy regression: <TESTS_N> run, <skipped> skipped, no failures or errors." `
  -m "Audit: <AUDIT_FILE>" `
  -m "Tests: <TESTS_N>"
git cat-file -t v1.1.29
git cat-file -p v1.1.29
python -I -B $tool qualify --repo $repo --tag v1.1.29
git push origin refs/tags/v1.1.29
```

(`$tool` and `$repo` come from step 7. Run the tag block only after the step 7 tools clone exists, or use the T: copy of `jarvis_release.py` for `qualify` as v1.1.28 did; say which in the log.) **Expected:** rev-parse prints the SHA; merge-base exit 0; diff prints nothing; cat-file exit 0 and `tag`; `qualify` prints one JSON line; push reports `[new tag]`.

- **Who:** CJ authorizes; the release owner runs it.
- **Stop:** any other result. If `qualify` refuses, do not push. Never `--force`. A wrong unpushed tag goes to CJ.
- **Send back:** the console output and `git rev-parse v1.1.29` (`<TAG_OBJECT>`).

## Step 5: remote qualification

```powershell
python -I -B $tool qualify --repo $repo --tag v1.1.29 --remote-check
$LASTEXITCODE
```

**Expected:** exit 0 and one JSON line with the tag, `<TAG_COMMIT>`, `<SOURCE_SHA>`, `<AUDIT_FILE>` and `<TESTS_N>`. **Stop:** any `REFUSED:` line. Save as `70_LOGS/v1129_qualify_remote.txt`.

## Step 6: identity

```powershell
git rev-parse v1.1.29 "v1.1.29^{commit}" "v1.1.29^{tree}"
$r = Join-Path $env:TEMP ('jx-v1129-id-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
New-Item -ItemType Directory $r | Out-Null
python -I -B $tool stage --repo $repo --tag v1.1.29 --root $r
python -I -B $tool verify --dir "$r\releases\.staging-v1.1.29"
(Get-FileHash "$r\releases\.staging-v1.1.29\MANIFEST.json" -Algorithm SHA256).Hash
Get-ChildItem $r -Recurse -Force -Attributes ReparsePoint | Select-Object FullName
```

**Expected:** `STAGED`, `VERIFIED`, the hash (`<MANIFEST_SHA256>`), empty reparse list. Read the file count and the service pins from the staged `registry.json` and record them. **Do not delete the folder until the values are saved**; delete only if the reparse list is empty, otherwise report. Save as `70_LOGS/v1129_identity.txt`.

## Step 7: tools clone and preflight

**Prerequisite:** `10_DOCS/RECOVERY_TOOLS_PREFLIGHT_v1129.ps1` and `10_DOCS/RELEASE_v1129_STEP10.ps1`, written 2026-11-30 from the v1128 files: trees `30_SCRIPTS` = `24b0069abf3e1c68ad7259015d794f0f0eb59c4d`, `20_SRC` = `a739d70ec025a52fc16037a915288023d1d9af96` at `0218c88e19860b70149e3c312414efef9e4aca46` (CONFIRMED by `git rev-parse`, 2026-11-30); both tree pins change, the recovery-tool blob pins do not. Preflight blob: the value of `$preBlob` in the STEP10 script. Tools pin: `0218c88` until the tag, then one docs-only re-pin to the tag commit `<TAG_COMMIT>` (STEP10 requires `$pin` = the tag's commit). As before, the preflight is run from `$repo`, never from `$clone`, in every `-Mode Check`.

Run the launch check (P-08 step 0: a Windows PowerShell window with PowerShell 7 module paths first cannot find `Get-FileHash`), then:

```powershell
$repo = 'T:\010_AITOOLS\JARVIS-ENGINE'
$pin  = 'e44f2081e34ae40ce7aa2f8209d4f63345d51cd2'   # the tag commit, <TAG_COMMIT> (re-pin b56e6f7)
(Get-Volume -DriveLetter T).FileSystemLabel
git -C $repo hash-object 10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1129.ps1
$out = powershell -NoProfile -ExecutionPolicy Bypass -File "$repo\10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1129.ps1" -Mode Clone -Commit $pin
$out; $LASTEXITCODE
$base = @($out)[-1]; $clone = "$base\repo"; $tool = "$clone\30_SCRIPTS\jarvis_release.py"; $post = "$clone\10_DOCS\P03_POST_CHECKS.py"
```

**Expected:** the label `AITOOLS`, the pinned blob, the folder as the last line, exit 0. **Stop:** any `PREFLIGHT STOP:` or other exit. Before steps 8 and 10, clear and scan T: with `10_DOCS/RECOVERY_CLEAR_T_CACHES.ps1` then `-Mode ScanT`; re-read its pinned blob at the final source SHA (UNVERIFIED that it is unchanged).

`INSTALLED_STATE_CHECK_1-6.py` and `P03_POST_CHECKS.py` are unchanged since `7c425c0` (CONFIRMED, blobs at `0218c88` equal `7c425c0`'s, 2026-11-30); they ran at v1.1.28's step 11 on schema 47 (live) and 46 (backup). Their expectations with both at 47 are UNVERIFIED until step 11. Read them at the tag commit before use.

## Step 8: dry run, target, rollback target, backup, key

**8a. Dry run.** Clear and scan first. Dry run is the default.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.1.29 *> T:\010_AITOOLS\JARVIS-ENGINE\70_LOGS\v1129_dry_run.txt
$LASTEXITCODE
```

**Never add `-Apply` here.** **Expected:** `[OK]` preflight lines, `v1.1.29 qualifies (Tests: <TESTS_N>; <AUDIT_FILE>)`, `Found: current release <ROLLBACK_TARGET>`, an upgrade plan, `DRY RUN: nothing was changed`. **Stop:** exit 1 or 2, any `[STOP]`, `STOPPED:` or `INSTALL REFUSED:`, or a current release that is not what step 8b records.

**8b. Target and rollback target (live read, decides the rollback target).** Under D144 the builder runs the reads read-only (they read `C:\Jarvis`). Record `nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv`, `ollama ps` / `ollama list` (names and digests), and OLLAMA_NUM_PARALLEL / OLLAMA_KEEP_ALIVE (expected 1 and 24h, recorded, not changed) in `70_LOGS/v1129_step8b_gpu.txt`. Also record that `C:\Jarvis\releases\.staging-v1.1.23` and `C:\Jarvis\releases\v1.1.29` exist or not (the first is left untouched; the second must be absent).

```powershell
python -I -B $tool current --root C:\Jarvis
python -I -B $tool previous --root C:\Jarvis
python -I -B $tool verify --dir C:\Jarvis\current
Get-Content C:\Jarvis\current\RELEASE.json -Raw
(Get-FileHash C:\Jarvis\current\MANIFEST.json -Algorithm SHA256).Hash
Get-Content C:\Jarvis\releases\history.json -Raw
python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py" > 70_LOGS\v1129_preinstall_state.txt 2>&1
python -I -B $post >> 70_LOGS\v1129_preinstall_state.txt 2>&1
python -I -B $tool schema --file C:\Jarvis\home\data\jarvis.db
```

**Expected:** `current` prints the tag the dry run found. `<ROLLBACK_TARGET>` is **the tag and commit in `RELEASE.json` as read here**, and goes into the request from this read, not from this document. Today's expectation is `v1.1.28` / `7c425c02336d6d3e5dc1b1e960293567c74fd0c1`; if the read says anything else, **stop and tell CJ** before going on. `verify` prints `VERIFIED`; `schema` prints `ok <installed schema>` (expected `ok 47`). Record the target's manifest SHA-256. **Stop:** any mismatch between `current`, `RELEASE.json` and the dry run, or an unexplained `"current"` field (check item 7).

**8c. MANDATORY: take the backup, then prove it restores.** No install without both parts.

1. **Make a fresh encrypted backup now**, after the last change to live data you care about, with Jarvis running normally: CJ runs `C:\Jarvis\bin\jarvis.cmd backup-now` (`jarvis backup-now`, "one encrypted backup now (D30), exactly as the nightly job does"; invocation UNVERIFIED for this release). It writes `C:\JarvisBackup\jarvis-backup-<date>-<time>.jvbk`. Confirm the new file's name and time:

```powershell
Get-ChildItem C:\JarvisBackup -Filter 'jarvis-backup-*.jvbk' | Sort-Object Name | Select-Object -Last 3 Name, Length, LastWriteTime
```

2. **Test-restore that exact file into a scratch folder.** CJ runs the BACKUP_TESTRESTORE pattern (it needs the recovery key, so agents never run it):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\10_DOCS\BACKUP_TESTRESTORE_v1129_AUTO.ps1 -File C:\JarvisBackup\<the file from part 1>
```

   It checks the backup's tag before writing anything, decrypts into a new scratch folder, checks every SHA-256 in the bundle, runs `schema` on the database copy, deletes the plain copy, and checks the `.jvbk` is unchanged. It never touches live data. It ends `RESTORE TEST PASSED` (exit 0) or `FAILED` / `REFUSED` (exit 1). Under D144 the builder runs `BACKUP_TESTRESTORE_v1129_AUTO.ps1` (the v1128 AUTO script used at the v1.1.28 install, from the v1.1.22 one audited READY with v1.1.22, with tag, pin and names changed only). Its self-test `BACKUP_TESTRESTORE_v1129_AUTO_SELFTEST.ps1` runs on synthetic backups first.

3. **Expected:** `RESTORE TEST PASSED`, the restored database `ok 47` (equal to step 8b's live read), and the same file name as in part 1. **Stop:** anything else. Do not install on an untested backup.

4. The matched `jarvis_<time>_pre-v1.1.29.db` that Apply makes at step D7 is the file a rollback compares (and would restore only if the schemas differed). It cannot exist yet; step 11 checks it. Its schema must read `ok 47` (v1.1.29 adds no migration).

**8d. Recovery key: CJ only.** Confirm the password-manager entry exists without revealing it. Run `C:\Jarvis\bin\jarvis.cmd doctor` and read `the backup key is stored` and `last good backup`. **Send back only:** entry present yes/no, key stored yes/no, last good backup date. **Stop:** either is no. (The restore test in 8c already proves the key opens the file; this checks the entry is where CJ expects.)

## Step 9: signed request and playbooks

Under D144 there is no manual signature: the request below and the two playbooks (`RECOVERY_PLAYBOOK_P10_ROLLBACK_v1129.md`, `RECOVERY_PLAYBOOK_P11_FAILED_APPLY_v1129.md`) are filled from real reads and their signature lines read "Approved under D144 (CJ standing approval via chat 2026-11-29 22:26-22:27 EST: D117 terms carried to the v1.1.29 install; no manual signature)". `SIGN_v1129.ps1` does not exist and is not needed. P-10 section 0 states what a rollback does for this release (code-only expected).

## Step 10: final check, then Apply

Run from CJ's own non-elevated PowerShell on the local PC, in the step 7 window. Run clear and scan, `-Mode Check -Base $base -Commit $pin`, `qualify --remote-check`, `current` (must equal `<ROLLBACK_TARGET>`), `verify` on it, the 8c backup file still present and unchanged, and `Test-Path C:\Jarvis\releases\v1.1.29` (must be False). `10_DOCS/RELEASE_v1129_STEP10.ps1` (written 2026-11-25 from the v1128 script, tag, pins, target and names changed only; every check kept) scripts them; the v1128 script pins the v1.1.28 tag and would refuse. Apply is:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.1.29 -Apply
$LASTEXITCODE
```

Do not add `-ExpeditedLocalInstall`, `-ScopedFullDeferral` or `-FrozenCommit`. **Run it once. Do not run it a second time, whatever it prints.**

**Beside the Apply (D144), two separate processes started just before 10b, stopped after it; neither is part of the installer:** (1) a `healthz` poll of the live dashboard every 30 s to `70_LOGS/v1129_d4_healthz_poll.txt` (status, time, heartbeat age); (2) `python -B 40_TESTS\suite_cpu_recorder.py record --out 70_LOGS\v1129_d4_cpu.csv --src 20_SRC --stop-file <file>` from the T: checkout (10 s rows; the D4 window is cut from the CSV by the D4 start/end times in the Apply output) (read-only on `C:\Jarvis\home\data\jarvis.db`, `mode=ro`). Compare against the build run (`v1129_suite_cpu.csv`: 0/145 healthz missed, beat max 16.8 s, peak CPU 52.4 %) and the v1.1.28 D4 (`v1128_d4_cpu.csv`: 0/188, 35.6 s, 38.4 %).

- **Read the lines, not the exit code.** Required: `DEPLOYED v1.1.29`, `INSTALLED: YES`, `STARTED: YES`, `HEALTHY: YES`. Exit codes (from v1.1.28, re-read in the changed `jarvis-install-lib.ps1`): 0 all good; 3 means `HEALTHY` was not YES; 4 means the workflow acceptance is pending or not recorded. Health waits up to 420 s.
- **Acceptance prompt:** the installer asks `enter ACCEPTED: <what you verified>`. CJ types it only after exercising the installed workflow. Blank is allowed and leaves the install healthy but incomplete (exit 4).
- **D4** runs the release's own suite; it must print the same total as `<TESTS_N>` and an `OK` line.
- **Stop:** `DEPLOY FAILED (...)`, `INSTALL REFUSED`, `recovery FAILED`, any line not YES. Keep the output, do not retry. A failed Apply uses up v1.1.29 (the release folder blocks a re-run, and tags never move).
- **Which playbook:** `DEPLOY FAILED` at D6, D7 or D8 -> P-11. Install finished but `HEALTHY: NO` or step 11 fails -> P-10. A D9 failure ran the installer's own automatic recovery; neither playbook applies; report. Anything else: stop, take no pre-approved action, report.
- **After the install, new data starts to pile up.** From the first start, every task, send card and memory row Jarvis writes exists only in the v1.1.29 database. The longer v1.1.29 runs, the more a rollback loses. If CJ is going to roll back, earlier is cheaper.

## Step 11: post-release verification

Read-only, tools clone. Save as `70_LOGS/v1129_postinstall_state.txt`.

```powershell
python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py" > 70_LOGS\v1129_postinstall_state.txt 2>&1
python -I -B $tool current --root C:\Jarvis
python -I -B $tool previous --root C:\Jarvis
python -I -B $tool verify --dir C:\Jarvis\current
python -I -B $tool verify --dir C:\Jarvis\releases\<ROLLBACK_TARGET>
$bk = @(Get-ChildItem C:\Jarvis\backups -Filter 'jarvis_*_pre-v1.1.29.db' | Where-Object { $_.Name -match '^jarvis_.+_pre-v1\.1\.29\.db$' })
$bk.Count
python -I -B $tool schema --file $bk[0].FullName
python -I -B $tool schema --file C:\Jarvis\home\data\jarvis.db
```

| Check | Required |
|---|---|
| `current` | `v1.1.29`; `RELEASE.json` tag, commit `<TAG_COMMIT>`, audited `<SOURCE_SHA>`, tests `<TESTS_N>` |
| Manifest | `VERIFIED`; hash equals `<MANIFEST_SHA256>`; service pins match step 6 |
| `previous` | `<ROLLBACK_TARGET>`; it verifies |
| Schema | live `ok 47` (no migration); matched backup `ok 47` (the installed schema read at step 8b). |
| Matched backup | exactly one `.db`, its `.manager.zip` beside it |
| 8c backup | the `.jvbk` from step 8c is still present and its file size unchanged |
| Health | `core_start` shows `release=v1.1.29`, task running, `healthz` 200, no failed marks (CJ health-check-after-load rule) |
| Gates | Gmail and Calendar mutation gates still OFF (read from settings, not from this document) |
| `history.json` | exactly one new `switch` entry for `v1.1.29`, plus one `workflow_acceptance` entry when ACCEPTED was typed |
| Private access | enabled flag and port equal the request's recorded values |
| Sends | no email sent by the install or the first run; send cards, if any, are proposals waiting for CJ |
| Spam-filter answer (CJ rule 2026-11-17) | after the spam-filter's first live run, its answer text passes the claims gate: no `Not done:` note on any claim (every labelled/archived/proposed claim backed by the task record) |
| Tree re-verify AFTER the live checks (CJ rule 2026-11-17) | `python -I -B 30_SCRIPTS\jarvis_release.py verify --dir C:\Jarvis\current` prints `VERIFIED`, and a file-level diff of `C:\Jarvis\current\20_SRC` against `MANIFEST.json` shows no extra, missing or changed file (no `.pyc`) |

Under D144, P-10 is pre-authorized only for an unhealthy install or a failed step 11 row; an agent or plan failure in the live checks is not a rollback trigger (acceptance stays pending, a fix plan is written). No ad-hoc fix and no second install.

## Step 11b: v1.1.29 live checks (D144)

Run after step 11 passes, one at a time; check `healthz`, the dashboard and failed marks after each, and save each output
to `70_LOGS/v1129_live_<n>.txt`. No mail text is printed in any log; no send without CJ's click; $0 spend.

| # | Check | Pass |
|---|---|---|
| 1 | Version | `current` and `/api/runtime` read v1.1.29 |
| 2 | `healthz` | 200 |
| 3 | `jarvis doctor` | "nothing wrong" |
| 4 | Gmail auth test (dashboard Gmail `test` action, doctor line) | "Gmail connection test passed"; authorization works |
| 5 | Public research, Quick (D144) | one research-helper task on a public question (queued with CJ's documented CLI path); it completes; cited report saved; route record absent (public); the lane that answered recorded; no mail text in any log |
| 6 | Private research routes local (D144) | one research-helper task on a synthetic private question (the auditor's `Is 123 Main Street safe for my kids?`); route `private`, reason `address`, every model call on the local model (Claude cap 0, research-helper `model local`), the question never searched, no query or fetch URL with the address; route record holds codes only (no question text) |
| 7 | Subscription lanes and settings unchanged | Claude and Codex caps still 0; brain mode and research-helper model unchanged (read-only) |
| 8 | Send card renders | the card API renders for an existing proposal (or none waiting); nothing sent, no click |
| 9 | Spam-move switch | the same state as read before the install (expected ON for spam-filter, CJ 2026-11-25), with its 30-day text; not changed (CJ's, D144) |
| 10 | Live spam filter: the next scheduled spam-filter run | completes; no `tool_error`, no `incomplete_spam_judgement`; status, unjudged count, the lane that answered (Groq or local gpt-oss), blank answers / retries, `queue_wait_ms` min / median / max; no mail text in any log |
| 11 | Live inbox-watcher: the next scheduled inbox-watcher run | completes; no `empty_thinking` / `no_answer_twice` / blank-answer failure, no `tool_error`; status, lane, blank answers / retries, `no_answer_twice` count, `queue_wait_ms` min / median / max; no mail text |
| 12 | Failed agent tasks since the install (read-only) | task id, agent, error class recorded; nothing changed |
| 13 | Health at the end | `healthz` 200, no failed marks, tree re-verify `VERIFIED` (no `.pyc`) |


All pass: ACCEPTED for v1.1.29 (D144 terms); the schedules are kept as they are. A real fail: no rollback unless unhealthy, no second Apply; acceptance stays pending and a fix plan is written.

## Step 12: records

Write `50_HANDOFF/HANDOFF_<YYYYMMDD>_v1129_install.md` (changes, evidence, CONFIRMED vs UNVERIFIED, known issues). Update `RESUME.md`, `10_DOCS/RELEASES.md`, commit, push, confirm the push.

---

# CJ release approval request

**Filled 2026-11-30 by the builder from real reads (D144).** Still invalid until CJ confirms the key (step 8d), signs, and step 10 re-checks fresh state. It approves one install of the exact release below, once.

| Field | Value |
|---|---|
| Release class | Full (D92), qualified-tag path |
| Audited commit (final source) | `0218c88e19860b70149e3c312414efef9e4aca46` |
| Tag, commit, object | `v1.1.29`, `e44f2081e34ae40ce7aa2f8209d4f63345d51cd2`, `c4614c2cdcc387bf20bcaccc4814f8e0c555f5a8` (`70_LOGS/v1129_tag.txt`; local qualify before push and `--remote-check` exit 0) |
| Audit | `60_AUDIT/AUDIT_20261130_v1129_r3.md`, verdict READY, no finding (Audited HEAD `0218c88e19860b70149e3c312414efef9e4aca46`; Codex `gpt-6-sol` under D144, committed by Codex as `47c0da7` in its local clone, pushed unchanged by the builder) |
| Suite | Full run 2 on a clean clone of `0218c88` at NORMAL priority: `Ran 2655 tests`, `OK (skipped=17)`, exit 0; log `70_LOGS/v1129d_full_clean_run2.txt`, SHA-256 `E8625AFE76EFE22B358BC325A43B52B25C2D8308621FFCB3C60B257AD2AC26D1`; `<TESTS_N>` = 2655 |
| Manifest SHA-256 / pins | `A65A0B706F097601EB1D511939869EEDB074D14CCACC1968B635E00B202F0762`, file count `557` / `registry.json` SHA-256 `9C29DF378031A08EAC3599C45AE131B390DACE18A9C432EBB47F091EC776B9B1` (changed from v1.1.28: registry re-pinned at 0218c88) (`70_LOGS/v1129_identity.txt`) |
| Dry run (step 8a) | exit 0; `v1.1.29 qualifies (Tests: 2655; 60_AUDIT/AUDIT_20261130_v1129_r3.md)`; `Found: current release v1.1.28`; `DRY RUN: nothing was changed` (`70_LOGS/v1129_dry_run.txt`) |
| Target (fresh, step 8b) | `v1.1.28`, `7c425c02336d6d3e5dc1b1e960293567c74fd0c1`, schema ok 47, integrity ok, healthz 200, failed_marks [], doctor nothing wrong (`70_LOGS/v1129_step8b_reads.txt`, `v1129_preinstall_state.txt`, `v1129_step8d_doctor.txt`); GPU Quadro RTX 5000 15360 MiB, driver 621.24, gpt-oss:20b loaded 100% GPU, NUM_PARALLEL 1, KEEP_ALIVE 24h (`v1129_step8b_gpu.txt`); spam-move switch ON for spam-filter (CJ's), schedules + grants fingerprint `5da86aaa...` (`v1129_state_before.txt`); Claude / Codex lane caps 0, brain mode auto, research-helper `model local` (`v1129_route_facts_before.txt`) |
| Rollback target (fresh, from `C:\Jarvis\current\RELEASE.json`, step 8b) | `v1.1.28` / `7c425c02336d6d3e5dc1b1e960293567c74fd0c1` (live read) with `VERIFIED` and manifest SHA-256 `F54EDD1505A4A821B47C4662917128628EBA08ABBE1AE56110681F68A3255D88` |
| Schema change | none (47 -> 47). A rollback is expected to be code-only: `database: unchanged`, rows written after the install kept. Accepted: Approved under D144 (CJ standing approval via chat 2026-11-29 22:26-22:27 EST: D117 terms carried to the v1.1.29 install; no manual signature) |
| Mandatory backup (step 8c) | `.jvbk` file `C:\JarvisBackup\jarvis-backup-20261130-001706.jvbk` (4885272 bytes, SHA-256 `9D2D411F780E57ABC4F14C4F10FF8959F3F3359064D2D9B6BAB4887C75C31513`), test restore `RESTORE TEST PASSED`: yes (AUTO, self-test 7/7; 387 file hashes match), restored schema `ok 47` (`70_LOGS/v1129_backup_testrestore.txt`, `v1129_backup_testrestore_selftest.txt`, `v1129_backup_now.txt`) |
| Accepted defects and WATCH LIST | Audit `AUDIT_20261130_v1129_r3.md`: no finding. Earlier v1.1.29 audit LOW (support-check strictness: compound claims removed; non-blocking, CJ decides). The intermittent v1.1.28 overlay-test `#scrim` race (test-visible, UI unchanged; Full run 1, 1 of 3 alone). Classification of private questions is the existing heuristic (D143). The Research Desk still refuses a question with a personal detail at start (D143 reading (e); v1.1.30 scope). Carried: the 3 live inbox-watcher `step_check_failed` failures of 2026-11-27/28 (v1.1.28 code, not investigated); the v1.1.27 audit LOW on the spam judge's hosted-provider snippets; the 4 legacy live rows (scrub is CJ's). Open WATCH LIST items (RESUME) stay on watch. The CPU recorder is not part of D4 (runs beside it). |
| Gmail and Calendar mutation gates | OFF before install, 2026-11-30: not stored settings; `_gmail_mutations_enabled` and `_calendar_mutations_enabled` are only read with a False default and never assigned in `20_SRC` at `e44f208` (`git grep`, `70_LOGS/v1129_step8d_doctor.txt`); must be OFF after |
| Private access (enabled, port) | off, 8766 (`70_LOGS/v1129_preinstall_state.txt`) |
| Recovery | P-10 blob `1a70cf821afe075bafc4b83c8fd1bcbc1f1aeef6` (SHA-256 `D2429E02EBFBB4526C399094A454F64DD8B96089B05A566F6281717CF42014C8`), P-11 blob `dbb464f8d7180567c93fa1a4fb848e944f7beb83` (SHA-256 `19E4215289ECED5E7D57D74556CC7A91F7446EF07B9C7EDC8FD28ACC77DE92D5`); tools preflight blob `2aab564fca0bfefc80be8b67ff8e1655e1a32337`; key present: `jarvis doctor` says the backup key is stored and the 8c AUTO test-restore opened the backup with it (`70_LOGS/v1129_step8d_doctor.txt`); password-manager entry: CJ only, not checked | 
| Expiry | Single use. Void on Apply start, end of the signing day, or any change to the tag, manifest, state above, backup, or either playbook. |

Approved under D144 (CJ standing approval via chat 2026-11-29 22:26-22:27 EST: D117 terms carried to the v1.1.29 install; no manual signature).   Date and time: 2026-11-30 (filled by the builder)   Text approved: request blob bda5689c674414e6b3a506e8dbbd669e2938c0f4, SHA-256 4287A6EAF33B381772D693FE7EF2F5A752B71256CBDABD8B70E8F536509356F7; P-10 blob 1a70cf821afe075bafc4b83c8fd1bcbc1f1aeef6, SHA-256 D2429E02EBFBB4526C399094A454F64DD8B96089B05A566F6281717CF42014C8; P-11 blob dbb464f8d7180567c93fa1a4fb848e944f7beb83, SHA-256 19E4215289ECED5E7D57D74556CC7A91F7446EF07B9C7EDC8FD28ACC77DE92D5.
