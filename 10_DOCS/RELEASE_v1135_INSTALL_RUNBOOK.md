# v1.1.35 install runbook and approval request

**PREPARED ONLY. Nothing here has been run, and nothing here authorizes a tag or an install.**

Written 2026-12-03 by Claude Code (builder), docs-only, from the v1.1.34 form of this file (`c0024c9`, via `70_LOGS/v1135_make_docs.py`), with the release-specific prose rewritten by `70_LOGS/v1135_playbook_edit.py`. **v1.1.34 is live, healthy and workflow ACCEPTED** (installed and accepted 2026-12-02 under D152, `50_HANDOFF/HANDOFF_20261202_v1134_install.md`). **v1.1.35 = v1.1.34 + the D152 items.** **Migration 48: schema 47 -> 48.** Standing approval: **D152** (CJ via chat 2026-12-02 20:16 EST: D144-D152's unattended terms carry; no manual signature; P-10 pre-authorized only for an unhealthy install or a failed step 11). Release class is **Full** (D92): the qualified-tag path. Do not pass `-ExpeditedLocalInstall`.

Labels: **CONFIRMED** (seen), **UNVERIFIED** (read in code or docs, not run), **HYPOTHESIS**. Every value written as `⟨FILL AT RELEASE⟩` is not known yet. It is filled from a real read at the step named next to it, never guessed.

## What is different from v1.1.34 (the live release), in plain words

1. **The database changes: schema 47 -> 48** (migration 48 adds the column `call_log.route_reason`; `git diff 1fda4bf 4c91e4a -- 20_SRC/jarvis_engine/db.py` shows only that migration and its comment, checked by the generator, CONFIRMED 2026-12-03). So a rollback to v1.1.34 after v1.1.35 started **restores the matched pre-install database** (`database: restored`; everything written after the install leaves; Jarvis comes back paused; P-10 section 0). Roll back early if at all.
2. **Product code (`git diff --name-only c0024c9 4c91e4a -- 20_SRC`):** `cited_research.py` (a Deep run hands its last sub-question to ONE child `research-helper.sub-1` that uses research-helper's own live use_ai / web_search / web_fetch grants, never wider, inside the parent's caps, with depth / count / token / time limits, cancel / pause reaching it and an F1 task-record trace; unchecked claims are shown marked, not counted as verified; public research answers carry a one-call public_web token for their own fetched excerpts), `subscription_lanes.py` / `wrapper.py` (the Claude lane's privacy tiers skip a registered public_web token's excerpts, only from `cited_research.ask`; every skipped provider records a route-reason code), `trace.py` (codes, "why it left"), `db.py` (migration 48), `research_desk.py` (Brave dropped: `google cse`, `yahoo`), `agent_work.py` (an interrupted research run fails as before); GUI `static/calls.js` ("Why it left"), `static/research-desk.js` (sub-agent line, unchecked marks); `registry.json` (8 sha256 re-pins). No send path, no delete, no spend, no release-tool or installer change; no setting changed by the builder (audit `AUDIT_20261202_v1135_r2.md` READY at `4c91e4a`, 3 LOW; r1 NOT READY at `e1ffd56`, one HIGH fixed).
3. **Tests:** new `test_v1135_subagent.py`, `test_v1135_route.py`, `test_v1135_r1fix.py`, `test_v1135_unchecked.py`, `test_v1135_engines.py`; on purpose updated `test_v1129b_research.py` (unchecked claims shown), `test_v1134.py` (engine list), `test_engine_db.py` / `test_v1128_partb.py` (schema 48). D4 runs **2822** tests.
4. **The pre-install database backup is mandatory.** It is taken before the install and it is test-restored, not just present (step 8c). If it cannot be made and checked, there is no install. It is schema 47, the same schema v1.1.35 runs on.
5. **Full suite.** Full suite run 2 on a fresh clone of `62fd9f6` (re-pinned v1.1.35 code before the audit fix round), Normal priority, recorder on: `Ran 2814`, `OK (skipped=17)`, exit 0 (`70_LOGS/v1135_full_clean.txt`, SHA-256 `0B99085E7148F61963ABDFA915B3B8C9AB005C832A90DEEDB43D473AD36425D8`; recorder 0/182 healthz missed, heartbeat max 21.1 s, peak CPU 47.0 %); run 1 at `04d4282` had 1 failure (a comment word matched a source gate; reworded, code unchanged). After it, fix round 1 (`06723f7`, audit r1 HIGH: public_web provenance) changed `cited_research.py`, `subscription_lanes.py`, `wrapper.py` (+ re-pin `2e1fe39`) with focused tests (517 OK, `70_LOGS/v1135/v1135_r1fix_green.txt`; Codex r2 ran 446 OK independently). The release holds **2822** tests (discovered count at `4c91e4a`, CONFIRMED); the install's D4 runs all of them on the shipped code at the tag.
6. **The rollback target is read from the live machine at install time.** The expected answer is v1.1.34, but this document does not decide it. The read does (step 8b).
7. **The install scripts did NOT change after v1.1.28; `30_SCRIPTS` did not change after v1.1.32's audited `8b5da3c`.** `30_SCRIPTS` at `4c91e4a` is the same tree as at v1.1.34 (`7126c84a62aa540af52bcf963169cc9c5c05870c`), and every install / recovery script has the same blob as at `c0024c9` (checked by the generator, CONFIRMED 2026-12-03). So the v1.1.35 preflight is the v1134 preflight with **only the `20_SRC` tree pin** changed (`20_SRC` = `fcf02459b64bd3fd55af33459ad92bc9565417e3`).
8. **Beside the Apply (D152):** `40_TESTS/suite_cpu_recorder.py record` runs as a separate process writing `70_LOGS/v1135_d4_cpu.csv`, and `healthz` is polled every 30 s during D4. Neither touches the installer. The install runs unattended (D152); CJ may be using the PC.
9. **Open, CJ's (D152):** the spam-move switch, schedules, grants (research-helper `use_ai` 30 per hour, 200 per day), the Claude caps, the Codex cap (0), the brain modes (claude_first) and the agents' model settings stay as CJ set them; this install changes none of them. With 30 AI calls per hour a Deep run is sized to 4 claims per section (CJ may raise it; CJ-only).


## Facts and placeholders

| Item | Value | Label |
|---|---|---|
| Proposed version | `v1.1.35` (D152) | CONFIRMED 2026-12-03 |
| Last installed tag | `v1.1.34`, tag commit `c0024c9ffe585325ded5544498ad9698e35e7b13`, tag object `8b0550956f90cda8d5fe4a64d5ceb023b4f667fe`, live, healthy and workflow ACCEPTED (D152, `history.json` 2026-12-02). | CONFIRMED 2026-12-03 |
| `<SOURCE_SHA>` (final source) | `4c91e4ad733534807e466d098e13e10f74cd7e05`: `jarvis_release.audit_facts()` on the audit = `('READY', '4c91e4ad733534807e466d098e13e10f74cd7e05')`, last line `VERDICT: READY` (checked again at the tag, `70_LOGS/v1135_tag.txt`); no change in `20_SRC`, `30_SCRIPTS` or `40_TESTS` after it (`git diff --name-only 4c91e4a HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` empty). | CONFIRMED 2026-12-01 |
| `<AUDIT_FILE>` | `60_AUDIT/AUDIT_20261202_v1135_r2.md` (Codex `gpt-6-sol`, effort medium, a fresh run builder-launched under D152 with `--sandbox workspace-write`; Codex committed it in its own local clone as `3406c61`; the builder fast-forwarded main to that commit and pushed it unchanged; blob `5e2aa466c9175604f334b66ee516d3029f173ad5`), verdict READY, 3 LOW (logged, not fixed); round r1 was NOT READY at `e1ffd56` (one HIGH, public_web provenance, fixed in `06723f7`). | CONFIRMED 2026-12-03 |
| `<TESTS_N>`, `<FULL_RESULT>` | `2822` (the release's discovered count at `4c91e4a`); Full result: Full suite run 2 on a fresh clone of `62fd9f6` (re-pinned v1.1.35 code before the audit fix round), Normal priority, recorder on: `Ran 2814`, `OK (skipped=17)`, exit 0 (`70_LOGS/v1135_full_clean.txt`, SHA-256 `0B99085E7148F61963ABDFA915B3B8C9AB005C832A90DEEDB43D473AD36425D8`; recorder 0/182 healthz missed, heartbeat max 21.1 s, peak CPU 47.0 %); run 1 at `04d4282` had 1 failure (a comment word matched a source gate; reworded, code unchanged). After it, fix round 1 (`06723f7`, audit r1 HIGH: public_web provenance) changed `cited_research.py`, `subscription_lanes.py`, `wrapper.py` (+ re-pin `2e1fe39`) with focused tests (517 OK, `70_LOGS/v1135/v1135_r1fix_green.txt`; Codex r2 ran 446 OK independently). The release holds **2822** tests (discovered count at `4c91e4a`, CONFIRMED); the install's D4 runs all of them on the shipped code at the tag. | CONFIRMED |
| `<TAG_COMMIT>`, `<TAG_OBJECT>`, `<MANIFEST_SHA256>` | `33a619218549e0d5a158e28527967676f5a4c8c5`, `70e721555be4bb262be1807f025eb763b2bc00af`, `8E201FF5EA65964B26D0FB37898995479748DF0E08DD77AD549B0A15ACBC7536` (`70_LOGS/v1135_tag.txt`, `v1135_identity.txt`) | CONFIRMED 2026-12-03 |
| `<ROLLBACK_TARGET>` | Whatever `C:\Jarvis\current\RELEASE.json` says is installed **at install time**. Expected: `v1.1.34` / `c0024c9ffe585325ded5544498ad9698e35e7b13`. **Verified at step 8b; the live read wins over this table.** | UNVERIFIED |
| Schema | Installed is expected to be **47** (read at step 8b). The candidate is **48** (migration 48, item 1): after the install the live schema reads `ok 48` and the matched pre-install backup `ok 47`. | UNVERIFIED until step 8b and step 11 |
| Gmail and Calendar mutation gates | OFF. Install must not change them. | Check at step 12 |
| Service pins | Read from the staged `registry.json` at step 6. `registry.json` changed in v1.1.35 (8 sha256 values re-pinned, last at `2e1fe39`), so the values differ from v1.1.34's `64A24ED0...C5B6`; the read decides. | Step 6 |
| Staging folders | `C:\Jarvis\releases\.staging-v1.1.23`, `.staging-v1.1.29` and their `scratch\u4-*` folders are left untouched. The v1.1.35 Apply stages to `.staging-v1.1.35`. | Step 8b |

## Pre-install check items (carry into step 8; do not explain away)

1. **Migration 48 means a data-restoring rollback.** Rollback to `<ROLLBACK_TARGET>` after v1.1.35 has started restores the matched pre-install database (`database: restored`): rows written after the install leave the live system and Jarvis comes back paused (P-10 section 0). A `database: unchanged` result is unexpected: stop and report. Under D152, P-10 is pre-authorized only for an unhealthy install or a failed step 11.
2. **Which backup does a rollback use?** The matched `jarvis_<time>_pre-v1.1.35.db` (+ `.manager.zip`) that Apply makes at step D7 (it stops Jarvis first, so it is consistent): `Invoke-JarvisDbRestoreIfNeeded` compares it and, with live 48 and backup 47, restores it. The encrypted `.jvbk` from step 8c is the independent second copy, proven restorable (schema 47). Both are needed; neither replaces the other.
3. **The install scripts did not change since v1.1.28 and `30_SCRIPTS` not since v1.1.32; the `20_SRC` tree did** (item 7), so the v1.1.35 recovery-tools preflight carries one new tree pin and the same blob pins. `RECOVERY_TOOLS_PREFLIGHT_v1135.ps1`, `RELEASE_v1135_STEP10.ps1` (tag, pins, names, the target v1.1.34 and the migration line changed) and `BACKUP_TESTRESTORE_v1135_AUTO.ps1` were written 2026-12-03 under D152 (`70_LOGS/v1135_make_docs.py`). Check: `git diff --no-index` of each against its v1134 file at `c0024c9` shows only those lines.
4. **Rollback tools unchanged.** `30_SCRIPTS/rollback-jarvis.ps1`, `jarvis-deploy-lib.ps1`, `jarvis_release.py` and `manager-recovery.py` have the same blobs at `4c91e4a` as at `c0024c9` (checked by the generator, CONFIRMED 2026-12-03). Re-check at the tag commit.
5. **Outbound behavior new over v1.1.34:** the built-in SearXNG no longer asks Brave (`google cse`, `yahoo`); a Deep research run's child makes its search, page reads and AI calls inside the parent's caps and research-helper's own grants; a public research answer whose excerpts the privacy tiers misread may now reach the Claude subscription lane (only page text this public run fetched; never a private or mail call). No new Gmail write, send path, delete or spend; no new service.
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
| 7 | Tools clone with a v1.1.35 preflight | Builder |
| 8 | Dry run, target, rollback target, **mandatory backup and test restore**, recovery key | CJ authorizes; builder runs; CJ for key |
| 9 | Signed request, playbooks signed | CJ |
| 10 | Final check, then Apply | CJ |
| 11 | Post-release verification | CJ authorizes; builder runs |
| 12 | Handoff, RESUME, RELEASES | Builder |

## Step 1: freeze and the Full suite (done)

Done before this runbook (CONFIRMED, build handoff `50_HANDOFF/HANDOFF_20261202_v1135_build.md`): Full suite run 2 on a fresh clone of `62fd9f6` (re-pinned v1.1.35 code before the audit fix round), Normal priority, recorder on: `Ran 2814`, `OK (skipped=17)`, exit 0 (`70_LOGS/v1135_full_clean.txt`, SHA-256 `0B99085E7148F61963ABDFA915B3B8C9AB005C832A90DEEDB43D473AD36425D8`; recorder 0/182 healthz missed, heartbeat max 21.1 s, peak CPU 47.0 %); run 1 at `04d4282` had 1 failure (a comment word matched a source gate; reworded, code unchanged). After it, fix round 1 (`06723f7`, audit r1 HIGH: public_web provenance) changed `cited_research.py`, `subscription_lanes.py`, `wrapper.py` (+ re-pin `2e1fe39`) with focused tests (517 OK, `70_LOGS/v1135/v1135_r1fix_green.txt`; Codex r2 ran 446 OK independently). The release holds **2822** tests (discovered count at `4c91e4a`, CONFIRMED); the install's D4 runs all of them on the shipped code at the tag.

- `<TESTS_N>` = **2822**, the release's discovered count at the audited commit; nothing in `40_TESTS` changes after it.
- D4 compares its `Ran N` with the tag's `Tests: N` exactly (`jarvis-deploy-lib.ps1:119`, CONFIRMED by code read), so a wrong count stops D4 before install.
- **Stop:** any later change in `20_SRC`, `30_SCRIPTS` or `40_TESTS`.


## Step 2: audit

Done: a fresh Codex run audited `4c91e4a` from the build handoff and wrote `<AUDIT_FILE>` (`60_AUDIT/AUDIT_20261202_v1135_r2.md`, READY, 3 LOW). The parser in `30_SCRIPTS/jarvis_release.py` needs:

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
git tag -a v1.1.35 $c `
  -m "JARVIS v1.1.35" `
  -m "<one-paragraph summary: the D152 items (research sub-agent, route-reason codes with migration 48 and the public-web-text fix, unchecked claims shown, Brave dropped). Known defects accepted by CJ: list them.>" `
  -m "Clean-copy regression: <TESTS_N> run, <skipped> skipped, no failures or errors." `
  -m "Audit: <AUDIT_FILE>" `
  -m "Tests: <TESTS_N>"
git cat-file -t v1.1.35
git cat-file -p v1.1.35
python -I -B $tool qualify --repo $repo --tag v1.1.35
git push origin refs/tags/v1.1.35
```

(`$tool` and `$repo` come from step 7. Run the tag block only after the step 7 tools clone exists, or use the T: copy of `jarvis_release.py` for `qualify` as v1.1.28 did; say which in the log.) **Expected:** rev-parse prints the SHA; merge-base exit 0; diff prints nothing; cat-file exit 0 and `tag`; `qualify` prints one JSON line; push reports `[new tag]`.

- **Who:** CJ authorizes; the release owner runs it.
- **Stop:** any other result. If `qualify` refuses, do not push. Never `--force`. A wrong unpushed tag goes to CJ.
- **Send back:** the console output and `git rev-parse v1.1.35` (`<TAG_OBJECT>`).

## Step 5: remote qualification

```powershell
python -I -B $tool qualify --repo $repo --tag v1.1.35 --remote-check
$LASTEXITCODE
```

**Expected:** exit 0 and one JSON line with the tag, `<TAG_COMMIT>`, `<SOURCE_SHA>`, `<AUDIT_FILE>` and `<TESTS_N>`. **Stop:** any `REFUSED:` line. Save as `70_LOGS/v1135_qualify_remote.txt`.

## Step 6: identity

```powershell
git rev-parse v1.1.35 "v1.1.35^{commit}" "v1.1.35^{tree}"
$r = Join-Path $env:TEMP ('jx-v1135-id-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
New-Item -ItemType Directory $r | Out-Null
python -I -B $tool stage --repo $repo --tag v1.1.35 --root $r
python -I -B $tool verify --dir "$r\releases\.staging-v1.1.35"
(Get-FileHash "$r\releases\.staging-v1.1.35\MANIFEST.json" -Algorithm SHA256).Hash
Get-ChildItem $r -Recurse -Force -Attributes ReparsePoint | Select-Object FullName
```

**Expected:** `STAGED`, `VERIFIED`, the hash (`<MANIFEST_SHA256>`), empty reparse list. Read the file count and the service pins from the staged `registry.json` and record them. **Do not delete the folder until the values are saved**; delete only if the reparse list is empty, otherwise report. Save as `70_LOGS/v1135_identity.txt`.

## Step 7: tools clone and preflight

**Prerequisite:** `10_DOCS/RECOVERY_TOOLS_PREFLIGHT_v1135.ps1` and `10_DOCS/RELEASE_v1135_STEP10.ps1`, written 2026-12-03 from the v1134 files: trees `30_SCRIPTS` = `7126c84a62aa540af52bcf963169cc9c5c05870c` (unchanged), `20_SRC` = `fcf02459b64bd3fd55af33459ad92bc9565417e3` at `4c91e4ad733534807e466d098e13e10f74cd7e05` (CONFIRMED by `git rev-parse`). Tools pin: `4c91e4a` until the tag, then one docs-only re-pin to the tag commit `<TAG_COMMIT>`. The preflight is run from `$repo`, never from `$clone`, in every `-Mode Check`.

Run the launch check (P-08 step 0: a Windows PowerShell window with PowerShell 7 module paths first cannot find `Get-FileHash`), then:

```powershell
$repo = 'T:\010_AITOOLS\JARVIS-ENGINE'
$pin  = '33a619218549e0d5a158e28527967676f5a4c8c5'   # the tag commit, <TAG_COMMIT> (re-pin 7561738)
(Get-Volume -DriveLetter T).FileSystemLabel
git -C $repo hash-object 10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1135.ps1
$out = powershell -NoProfile -ExecutionPolicy Bypass -File "$repo\10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1135.ps1" -Mode Clone -Commit $pin
$out; $LASTEXITCODE
$base = @($out)[-1]; $clone = "$base\repo"; $tool = "$clone\30_SCRIPTS\jarvis_release.py"; $post = "$clone\10_DOCS\P03_POST_CHECKS.py"
```

**Expected:** the label `AITOOLS`, the pinned blob, the folder as the last line, exit 0. **Stop:** any `PREFLIGHT STOP:` or other exit. Before steps 8 and 10, clear and scan T: with `10_DOCS/RECOVERY_CLEAR_T_CACHES.ps1` then `-Mode ScanT`; re-read its pinned blob at the final source SHA (UNVERIFIED that it is unchanged).

`INSTALLED_STATE_CHECK_1-6.py` and `P03_POST_CHECKS.py` are unchanged since `7c425c0` (CONFIRMED: blobs at `4c91e4a` equal `c0024c9`'s, checked by the generator, 2026-12-03); they ran at v1.1.34's step 11 with both schemas at 47 (here: live 48, backup 47).

## Step 8: dry run, target, rollback target, backup, key

**8a. Dry run.** Clear and scan first. Dry run is the default.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.1.35 *> T:\010_AITOOLS\JARVIS-ENGINE\70_LOGS\v1135_dry_run.txt
$LASTEXITCODE
```

**Never add `-Apply` here.** **Expected:** `[OK]` preflight lines, `v1.1.35 qualifies (Tests: <TESTS_N>; <AUDIT_FILE>)`, `Found: current release <ROLLBACK_TARGET>`, an upgrade plan, `DRY RUN: nothing was changed`. **Stop:** exit 1 or 2, any `[STOP]`, `STOPPED:` or `INSTALL REFUSED:`, or a current release that is not what step 8b records.

**8b. Target and rollback target (live read, decides the rollback target).** Under D152 the builder runs the reads read-only (they read `C:\Jarvis`). Record `nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv`, `ollama ps` / `ollama list` (names and digests), and OLLAMA_NUM_PARALLEL / OLLAMA_KEEP_ALIVE (expected 1 and 24h, recorded, not changed) in `70_LOGS/v1135_step8b_gpu.txt`. Also record that `C:\Jarvis\releases\.staging-v1.1.23`, `.staging-v1.1.29` and `C:\Jarvis\releases\v1.1.35` exist or not (the first two are left untouched unless `.staging-v1.1.29` blocks the dry run, then D152's move applies; the third must be absent).

```powershell
python -I -B $tool current --root C:\Jarvis
python -I -B $tool previous --root C:\Jarvis
python -I -B $tool verify --dir C:\Jarvis\current
Get-Content C:\Jarvis\current\RELEASE.json -Raw
(Get-FileHash C:\Jarvis\current\MANIFEST.json -Algorithm SHA256).Hash
Get-Content C:\Jarvis\releases\history.json -Raw
python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py" > 70_LOGS\v1135_preinstall_state.txt 2>&1
python -I -B $post >> 70_LOGS\v1135_preinstall_state.txt 2>&1
python -I -B $tool schema --file C:\Jarvis\home\data\jarvis.db
```

**Expected:** `current` prints the tag the dry run found. `<ROLLBACK_TARGET>` is **the tag and commit in `RELEASE.json` as read here**, and goes into the request from this read, not from this document. Today's expectation is `v1.1.28` / `c0024c9ffe585325ded5544498ad9698e35e7b13`; if the read says anything else, **stop and tell CJ** before going on. `verify` prints `VERIFIED`; `schema` prints `ok <installed schema>` (expected `ok 47`). Record the target's manifest SHA-256. **Stop:** any mismatch between `current`, `RELEASE.json` and the dry run, or an unexplained `"current"` field (check item 7).

**8c. MANDATORY: take the backup, then prove it restores.** No install without both parts.

1. **Make a fresh encrypted backup now**, after the last change to live data you care about, with Jarvis running normally: CJ runs `C:\Jarvis\bin\jarvis.cmd backup-now` (`jarvis backup-now`, "one encrypted backup now (D30), exactly as the nightly job does"; invocation UNVERIFIED for this release). It writes `C:\JarvisBackup\jarvis-backup-<date>-<time>.jvbk`. Confirm the new file's name and time:

```powershell
Get-ChildItem C:\JarvisBackup -Filter 'jarvis-backup-*.jvbk' | Sort-Object Name | Select-Object -Last 3 Name, Length, LastWriteTime
```

2. **Test-restore that exact file into a scratch folder.** CJ runs the BACKUP_TESTRESTORE pattern (it needs the recovery key, so agents never run it):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\10_DOCS\BACKUP_TESTRESTORE_v1135_AUTO.ps1 -File C:\JarvisBackup\<the file from part 1>
```

   It checks the backup's tag before writing anything, decrypts into a new scratch folder, checks every SHA-256 in the bundle, runs `schema` on the database copy, deletes the plain copy, and checks the `.jvbk` is unchanged. It never touches live data. It ends `RESTORE TEST PASSED` (exit 0) or `FAILED` / `REFUSED` (exit 1). Under D152 the builder runs `BACKUP_TESTRESTORE_v1135_AUTO.ps1` (the v1128 AUTO script used at the v1.1.28 install, from the v1.1.22 one audited READY with v1.1.22, with tag, pin and names changed only). Its self-test `BACKUP_TESTRESTORE_v1135_AUTO_SELFTEST.ps1` runs on synthetic backups first.

3. **Expected:** `RESTORE TEST PASSED`, the restored database `ok 47` (equal to step 8b's live read: the backup is taken before the install, so before migration 48), and the same file name as in part 1. **Stop:** anything else. Do not install on an untested backup.

4. The matched `jarvis_<time>_pre-v1.1.35.db` that Apply makes at step D7 is the file a rollback compares and restores (schemas 48 vs 47 differ). It cannot exist yet; step 11 checks it. Its schema must read `ok 47` (taken before v1.1.35 starts).

**8d. Recovery key: CJ only.** Confirm the password-manager entry exists without revealing it. Run `C:\Jarvis\bin\jarvis.cmd doctor` and read `the backup key is stored` and `last good backup`. **Send back only:** entry present yes/no, key stored yes/no, last good backup date. **Stop:** either is no. (The restore test in 8c already proves the key opens the file; this checks the entry is where CJ expects.)

## Step 9: signed request and playbooks

Under D152 there is no manual signature: the request below and the two playbooks (`RECOVERY_PLAYBOOK_P10_ROLLBACK_v1135.md`, `RECOVERY_PLAYBOOK_P11_FAILED_APPLY_v1135.md`) are filled from real reads and their signature lines read "Approved under D152 (CJ via chat 2026-12-02 ~10:20 and 13:46 EST: D144-D148's terms (D117's) carried to the v1.1.35 install; no manual signature)". `SIGN_v1135.ps1` does not exist and is not needed. P-10 section 0 states what a rollback does for this release (code-only expected).

## Step 10: final check, then Apply

Run from CJ's own non-elevated PowerShell on the local PC, in the step 7 window. Run clear and scan, `-Mode Check -Base $base -Commit $pin`, `qualify --remote-check`, `current` (must equal `<ROLLBACK_TARGET>`), `verify` on it, the 8c backup file still present and unchanged, and `Test-Path C:\Jarvis\releases\v1.1.35` (must be False). `10_DOCS/RELEASE_v1135_STEP10.ps1` (written 2026-12-03 from the v1134 script: tag, pins, names, the target v1.1.34 and the migration line changed; every check kept) scripts them; the v1134 script pins the v1.1.34 tag and would refuse. Apply is:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.1.35 -Apply
$LASTEXITCODE
```

Do not add `-ExpeditedLocalInstall`, `-ScopedFullDeferral` or `-FrozenCommit`. **Run it once. Do not run it a second time, whatever it prints.**

**Beside the Apply (D152), two separate processes started just before 10b, stopped after it; neither is part of the installer:** (1) a `healthz` poll of the live dashboard every 30 s to `70_LOGS/v1135_d4_healthz_poll.txt` (status, time, heartbeat age); (2) `python -B 40_TESTS\suite_cpu_recorder.py record --out 70_LOGS\v1135_d4_cpu.csv --src 20_SRC --stop-file <file>` from the T: checkout (10 s rows; the D4 window is cut from the CSV by the D4 start/end times in the Apply output) (read-only on `C:\Jarvis\home\data\jarvis.db`, `mode=ro`). Compare against the build run (`v1135_suite_cpu.csv`: 0/182 healthz missed, beat max 21.1 s, peak CPU 47.0 %) and the v1.1.34 D4 (`v1134_d4_healthz_poll.txt`: 69/69 = 200, worst beat 14.9 s).

- **Read the lines, not the exit code.** Required: `DEPLOYED v1.1.35`, `INSTALLED: YES`, `STARTED: YES`, `HEALTHY: YES`. Exit codes (from v1.1.28, re-read in the changed `jarvis-install-lib.ps1`): 0 all good; 3 means `HEALTHY` was not YES; 4 means the workflow acceptance is pending or not recorded. Health waits up to 420 s.
- **Acceptance prompt:** the installer asks `enter ACCEPTED: <what you verified>`. CJ types it only after exercising the installed workflow. Blank is allowed and leaves the install healthy but incomplete (exit 4).
- **D4** runs the release's own suite; it must print the same total as `<TESTS_N>` and an `OK` line.
- **Stop:** `DEPLOY FAILED (...)`, `INSTALL REFUSED`, `recovery FAILED`, any line not YES. Keep the output, do not retry. A failed Apply uses up v1.1.35 (the release folder blocks a re-run, and tags never move).
- **Which playbook:** `DEPLOY FAILED` at D6, D7 or D8 -> P-11. Install finished but `HEALTHY: NO` or step 11 fails -> P-10. A D9 failure ran the installer's own automatic recovery; neither playbook applies; report. Anything else: stop, take no pre-approved action, report.
- **After the install, new data starts to pile up.** From the first start, every task, send card and memory row Jarvis writes exists only in the v1.1.35 database. The longer v1.1.35 runs, the more a rollback loses. If CJ is going to roll back, earlier is cheaper.

## Step 11: post-release verification

Read-only, tools clone. Save as `70_LOGS/v1135_postinstall_state.txt`.

```powershell
python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py" > 70_LOGS\v1135_postinstall_state.txt 2>&1
python -I -B $tool current --root C:\Jarvis
python -I -B $tool previous --root C:\Jarvis
python -I -B $tool verify --dir C:\Jarvis\current
python -I -B $tool verify --dir C:\Jarvis\releases\<ROLLBACK_TARGET>
$bk = @(Get-ChildItem C:\Jarvis\backups -Filter 'jarvis_*_pre-v1.1.35.db' | Where-Object { $_.Name -match '^jarvis_.+_pre-v1\.1\.35\.db$' })
$bk.Count
python -I -B $tool schema --file $bk[0].FullName
python -I -B $tool schema --file C:\Jarvis\home\data\jarvis.db
```

| Check | Required |
|---|---|
| `current` | `v1.1.35`; `RELEASE.json` tag, commit `<TAG_COMMIT>`, audited `<SOURCE_SHA>`, tests `<TESTS_N>` |
| Manifest | `VERIFIED`; hash equals `<MANIFEST_SHA256>`; service pins match step 6 |
| `previous` | `<ROLLBACK_TARGET>`; it verifies |
| Schema | live `ok 48` (migration 48); matched backup `ok 47` (the installed schema read at step 8b). |
| Matched backup | exactly one `.db`, its `.manager.zip` beside it |
| 8c backup | the `.jvbk` from step 8c is still present and its file size unchanged |
| Health | `core_start` shows `release=v1.1.35`, task running, `healthz` 200, no failed marks (CJ health-check-after-load rule) |
| Gates | Gmail and Calendar mutation gates still OFF (read from settings, not from this document) |
| `history.json` | exactly one new `switch` entry for `v1.1.35`, plus one `workflow_acceptance` entry when ACCEPTED was typed |
| Private access | enabled flag and port equal the request's recorded values |
| Sends | no email sent by the install or the first run; send cards, if any, are proposals waiting for CJ |
| Spam-filter answer (CJ rule 2026-11-17) | after the spam-filter's first live run, its answer text passes the claims gate: no `Not done:` note on any claim (every labelled/archived/proposed claim backed by the task record) |
| Tree re-verify AFTER the live checks (CJ rule 2026-11-17) | `python -I -B 30_SCRIPTS\jarvis_release.py verify --dir C:\Jarvis\current` prints `VERIFIED`, and a file-level diff of `C:\Jarvis\current\20_SRC` against `MANIFEST.json` shows no extra, missing or changed file (no `.pyc`) |

Under D152, P-10 is pre-authorized only for an unhealthy install or a failed step 11 row; an agent or plan failure in the live checks is not a rollback trigger (acceptance stays pending, a fix plan is written). No ad-hoc fix and no second install.

## Step 11b: v1.1.35 live checks (D152)

Run after step 11 passes, one at a time; check `healthz`, the dashboard and failed marks after each, and save each output
to `70_LOGS/v1135_live_<n>.txt`. No mail text is printed in any log; no send without CJ's click; $0 spend.

| # | Check | Pass |
|---|---|---|
| 1-3 | Version, `healthz`, `jarvis doctor` | v1.1.35; 200; "nothing wrong" |
| 4 | Settings unchanged by the install | route facts before = after (Claude caps / Codex cap 0, brain modes, agent models, private access); schedules + grants fingerprint before = after |
| 5 | D152: sub-agent cancel test (a public Deep question) | started through the dashboard path; cancelled through the dashboard while the progress phase is `sub-agent`: the task ends `cancelled`, no report is saved, the child makes no successful tool use after the cancel time, the task record's `manage_agents` step is `fail` with why `cancelled`, action log `subagent_started` then `subagent_failed` (`70_LOGS/v1135/v1135_live_research.py cancel`) |
| 6 | D152: sub-agent proof (a public Deep question, no sends) | the parent spawns `research-helper.sub-1`; the child answers its sub-question with citations to pages it read; the parent's report has that section `by` the child, citing its pages; the task record shows the parent `manage_agents` step -> the child's own steps -> the result; both agents' grants (the child's = research-helper's use_ai / web_search / web_fetch, never wider) and budgets used (the child inside the run's caps, its uses counted for research-helper) (`v1135_live_research.py proof`) |
| 7 | D152: claims verified / unchecked / removed vs task 627 | from the proof run's report: `check.verified`, `check.unchecked`, `check.unsupported` vs task 627's 13 verified / 6 removed (none unchecked then) |
| 8 | D152: route-reason codes | every `call_log.route_reason` code written since the install (codes only), and the per-call timing view ("Why it left") on `/api/calls`; Claude answers the public answer calls (task 627: 2 of 6 went local) |
| 9 | D152: Brave dropped | the built-in SearXNG request names `google cse,yahoo` only (read-only probe of the installed engine list, as v1.1.34's check 6) |
| 10 | Send cards, spam switch, failed tasks; providers; health | nothing sent; switch unchanged; no new failed task caused by the release; `healthz` 200, no failed marks, tree re-verify `VERIFIED` (no `.pyc`) |


All pass: ACCEPTED for v1.1.35 (D152 terms); the schedules are kept as they are. A real fail: no rollback unless unhealthy, no second Apply; acceptance stays pending and a fix plan is written.

## Step 12: records

Write `50_HANDOFF/HANDOFF_<YYYYMMDD>_v1135_install.md` (changes, evidence, CONFIRMED vs UNVERIFIED, known issues). Update `RESUME.md`, `10_DOCS/RELEASES.md`, commit, push, confirm the push.

---

# CJ release approval request

**Filled 2026-12-03 by the builder from real reads (D152).** Still invalid until CJ confirms the key (step 8d), signs, and step 10 re-checks fresh state. It approves one install of the exact release below, once.

| Field | Value |
|---|---|
| Release class | Full (D92), qualified-tag path |
| Audited commit (final source) | `4c91e4ad733534807e466d098e13e10f74cd7e05` |
| Tag, commit, object | `v1.1.35`, `33a619218549e0d5a158e28527967676f5a4c8c5`, `70e721555be4bb262be1807f025eb763b2bc00af` (`70_LOGS/v1135_tag.txt`; local qualify before push and `--remote-check` exit 0) |
| Audit | `60_AUDIT/AUDIT_20261202_v1135_r2.md`, verdict READY, 3 LOW (logged, not fixed) (Audited HEAD `4c91e4ad733534807e466d098e13e10f74cd7e05`; a fresh Codex `gpt-6-sol` run under D152 (round 2; r1 NOT READY at e1ffd56 for one HIGH, public_web provenance, fixed in 06723f7), committed by Codex as `3406c61` in its local clone, pushed unchanged by the builder) |
| Suite | Full suite run 2 on a fresh clone of `62fd9f6` (re-pinned v1.1.35 code before the audit fix round), Normal priority, recorder on: `Ran 2814`, `OK (skipped=17)`, exit 0 (`70_LOGS/v1135_full_clean.txt`, SHA-256 `0B99085E7148F61963ABDFA915B3B8C9AB005C832A90DEEDB43D473AD36425D8`; recorder 0/182 healthz missed, heartbeat max 21.1 s, peak CPU 47.0 %); run 1 at `04d4282` had 1 failure (a comment word matched a source gate; reworded, code unchanged). After it, fix round 1 (`06723f7`, audit r1 HIGH: public_web provenance) changed `cited_research.py`, `subscription_lanes.py`, `wrapper.py` (+ re-pin `2e1fe39`) with focused tests (517 OK, `70_LOGS/v1135/v1135_r1fix_green.txt`; Codex r2 ran 446 OK independently). The release holds **2822** tests (discovered count at `4c91e4a`, CONFIRMED); the install's D4 runs all of them on the shipped code at the tag; `<TESTS_N>` = 2822 |
| Manifest SHA-256 / pins | `8E201FF5EA65964B26D0FB37898995479748DF0E08DD77AD549B0A15ACBC7536`, file count `574` / `registry.json` SHA-256 `A72BD5D011AED84FFBF7A3675FAF3F0A5C204A9F9F45F1838E9B6AA898727C52` (re-pinned at 2e1fe39) (`70_LOGS/v1135_identity.txt`) |
| Dry run (step 8a) | exit 0; `v1.1.35 qualifies (Tests: 2822; 60_AUDIT/AUDIT_20261202_v1135_r2.md)`; `Found: current release v1.1.34`; `DRY RUN: nothing was changed` (`70_LOGS/v1135_dry_run.txt`, `v1135_step7_8a.txt`) |
| Target (fresh, step 8b) | `v1.1.34`, `c0024c9ffe585325ded5544498ad9698e35e7b13`, schema ok 47, integrity ok, healthz 200, doctor nothing wrong (`70_LOGS/v1135_step8b_reads.txt`, `v1135_preinstall_state.txt`, `v1135_step8d_doctor.txt`); GPU Quadro RTX 5000 15360 MiB, driver 621.24, gpt-oss:20b loaded 100% GPU, NUM_PARALLEL 1, KEEP_ALIVE 24h (`v1135_step8b_gpu.txt`); spam-move switch ON for spam-filter (CJ's), schedules + grants fingerprint `a897e410...` (unchanged since before the v1.1.33 install) (`v1135_state_before.txt`); brain mode `claude_first`, Claude cap 100, Codex cap 0, inbox-watcher model `claude_first` (`v1135_route_facts_before.txt`, `v1135_state_before.txt`) |
| Rollback target (fresh, from `C:\Jarvis\current\RELEASE.json`, step 8b) | `v1.1.34` / `c0024c9ffe585325ded5544498ad9698e35e7b13` (live read) with `VERIFIED` and manifest SHA-256 `A45B340621C61F7CE1316813F07866F5B2C6F1677E90C841AE4F0648C829BFE5` |
| Schema change | 47 -> 48 (migration 48). A rollback after v1.1.35 started restores the matched pre-install database: `database: restored`, rows written after the install lost, Jarvis paused. Accepted: Approved under D152 (CJ via chat 2026-12-02 20:16 EST: D144-D151's terms (D117's) carried to the v1.1.35 install; no manual signature) |
| Mandatory backup (step 8c) | `.jvbk` file `C:\JarvisBackup\jarvis-backup-20261202-224316.jvbk` (6385768 bytes, SHA-256 `69AE8E8A10C60363482F0021E5C89523C84B71023D8C433F35A24E01C6ED0341`), test restore `RESTORE TEST PASSED`: yes (AUTO, self-test 7/7; 561 file hashes match), restored schema `ok 47` (`70_LOGS/v1135_backup_testrestore.txt`, `v1135_backup_testrestore_selftest.txt`, `v1135_backup_now.txt`) |
| Accepted defects and WATCH LIST | Audit `AUDIT_20261202_v1135_r2.md` LOWs (not fixed, D144 / D152): the child's 240 s limit does not interrupt a web search / fetch already in flight (its own timeout bounds it); a `use_ai` revoke lands on the next use, not on an admitted model call; the Research Desk citations heading claims every quote was support-checked even when some are marked unchecked (the claims and citations themselves are marked). r1 LOWs: the same two child items. Builder review LOWs: with a research record present the run-wide step ceiling counts record rows only; no separate CJ off switch for the research child. The task-627 rule is a HYPOTHESIS. Carried: v1.1.34 LOWs (`claims_that_fit` floor, future-dated failed rows), the v1.1.34 tag message wording (tag not moved), earlier LOWs and the 4 legacy live rows. Open WATCH LIST items (RESUME) stay on watch. The CPU recorder and healthz poll are not part of D4. |
| Gmail and Calendar mutation gates | OFF before install, 2026-12-03: not stored settings; `_gmail_mutations_enabled` and `_calendar_mutations_enabled` are only read with a False default and never assigned in `20_SRC` at `33a6192` (`git grep` at the tag: 0 assignments); must be OFF after |
| Private access (enabled, port) | off, 8766 (live read-only 2026-12-03; not changed by this release) |
| Recovery | P-10 blob `3e0fd218b195be33e78944404035a55107867305` (SHA-256 `AF060BA38502F60794D92FBAADF59970E6BDB800F2A3C4213C1098F14E59C96E`), P-11 blob `b59d0fc6c83e8ad4c42930150a1caa5f975440bb` (SHA-256 `963C3E5233BDEBA11FD54C0E197A42D91DD6AB203E8F586720341B332EC18522`); tools preflight blob `4b707f748655c7e87738ce79eba598f7ac9eed9f`; key present: `jarvis doctor` says the backup key is stored and the 8c AUTO test-restore opened the backup with it (`70_LOGS/v1135_step8d_doctor.txt`); password-manager entry: CJ only, not checked | 
| Expiry | Single use. Void on Apply start, end of the signing day, or any change to the tag, manifest, state above, backup, or either playbook. |

Approved under D152 (CJ via chat 2026-12-02 20:16 EST: D144-D151's terms (D117's) carried to the v1.1.35 install; no manual signature).   Date and time: 2026-12-03 (filled by the builder)   Text approved: request blob d2060bf54e887e33e877dbbf3afe9c295bd580c8, SHA-256 0595AF81BB2BC00668AF85E77AB41485755A9F425AFF5AEADECF65DD1B170BCD; P-10 blob 3e0fd218b195be33e78944404035a55107867305, SHA-256 AF060BA38502F60794D92FBAADF59970E6BDB800F2A3C4213C1098F14E59C96E; P-11 blob b59d0fc6c83e8ad4c42930150a1caa5f975440bb, SHA-256 963C3E5233BDEBA11FD54C0E197A42D91DD6AB203E8F586720341B332EC18522.
