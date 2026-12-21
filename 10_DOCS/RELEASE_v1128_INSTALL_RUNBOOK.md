# v1.1.28 install runbook and approval request

**PREPARED ONLY. Nothing here has been run, and nothing here authorizes a tag or an install.**

DRAFT. Written 2026-11-26 by Claude Code (builder), docs-only, from the v1.1.27 draft of this file (20124de), for CJ to read. v1.1.27 is live, healthy and workflow ACCEPTED (installed 2026-11-25 under D134, ACCEPTED D135). v1.1.28 (D137) is (A) a UI pass with CJ's Drabsnarg brand (overlay close-out rules, confirm cards for the spam-move switch and Gmail undo, brand tokens, local fonts, marks, readability, the Settings -> Appearance Centerpiece switch) and (B) the blank-answer fix for the agent planner and so the inbox-watcher (gpt-oss low reasoning, one retry on a blank answer, then `no_answer_twice` with no tool run) plus a per-call local queue-wait record (`call_log.queue_wait_ms`, **migration 47**). Standing approval: **D138** (CJ via chat 2026-11-26: D117/D123/D125/D127/D130/D134 terms and hard lines carried to the v1.1.28 install; the spam-move switch, schedules, grants, routing and the centerpiece setting stay CJ's). Release class is **Full** (D92, `10_DOCS/EXPEDITED_LOCAL_RELEASE_POLICY.md`): the qualified-tag path. Do not pass `-ExpeditedLocalInstall`.

Labels: **CONFIRMED** (seen), **UNVERIFIED** (read in code or docs, not run), **HYPOTHESIS**. Every value written as `⟨FILL AT RELEASE⟩` is not known yet. It is filled from a real read at the step named next to it, never guessed.

## What is different from v1.1.27 (the live release), in plain words

1. **The database changes: schema 46 to 47 (migration 47 adds one nullable column, `call_log.queue_wait_ms`).** `git diff 20124de 7a2aa9a -- 20_SRC/jarvis_engine/db.py` shows only that migration and its comment (CONFIRMED 2026-11-26). The v1.1.27 engine refuses a newer database (`db.py:628-629` at `20124de`), so **a rollback to v1.1.27 restores the database** from the matched pre-install backup: everything written after the install leaves the live system and Jarvis comes back paused (P-10 section 0; `jarvis-deploy-lib.ps1:325-351`, code read CONFIRMED, real install UNVERIFIED, no 47 -> 46 drill).
2. **Product code (46 files in `20_SRC`, `git diff --name-only 20124de 7a2aa9a -- 20_SRC`):** engine `planner.py` (low reasoning for gpt-oss on every planner call, one retry on a blank answer with stop / budget / grant checked again, `no_answer_twice`), `db.py` (migration 47), `caps.py` + `wrapper.py` (queue wait written on a local attempt row), `trace.py` (`queue_wait` summary), `registry.json` (8 service sha256 pins re-hashed); GUI `server.py` (static routes for brand files, fonts, `brand.css`, `favicon.svg`, `jarvis.ico` only) and the `static/` UI files, fonts and marks (D137 Part A, UI only). No permission, grant, agent action, send path, release tool or installer change (audit `AUDIT_20261126_v1128.md`, CONFIRMED by Codex).
3. **Tests:** new `test_v1128_partb.py` (18), `test_v1128_overlays_browser.py`, `test_v1128_centerpiece_browser.py`, `test_v1128_centerpiece_perf.py` (+ `v1128_agent_fixture.json`); `test_engine_db` schema pin 46 -> 47; `test_a109_app_window`, `test_gui_ui_round`, `test_gui_v02`, `test_sphere_vendor` updated for the UI pass. D4 runs **2547** tests.
4. **The pre-install database backup is mandatory.** It is taken before the install and it is test-restored, not just present (step 8c). If it cannot be made and checked, there is no install. It is schema 46: the backup a P-10 rollback would put back (with the matched D7 copy).
5. **Full suite.** One clean Full suite ran on a fresh clone of the audited commit `7a2aa9a` itself, Normal priority, recorder on: `Ran 2547`, `OK (skipped=17)`, exit 0 (`70_LOGS/v1128_full_clean.txt`, SHA-256 `5CD6680BEC1E52FFA5790A68703F898EE7D1DA05EDFF71210A7704363C4F082A`; recorder 0/145 healthz missed, heartbeat max 16.8 s, peak CPU 52.4 %; Edge on the Quadro RTX 5000, D3D11, 0 fallback). The install's D4 runs the same suite again at the tag.
6. **The rollback target is read from the live machine at install time.** The expected answer is v1.1.27, but this document does not decide it. The read does (step 8b).
7. **The install scripts did NOT change after v1.1.27; the `30_SCRIPTS` tree did.** `git diff --name-status 20124de 7a2aa9a -- 30_SCRIPTS` lists only seven added `v1128_*` build/eval scripts (compare, contrast, layout probe, brand icon, planner eval, UI shots and its spec); every existing file, including `install-jarvis.ps1`, `jarvis-install-lib.ps1`, `jarvis-deploy-lib.ps1`, `rollback-jarvis.ps1`, `jarvis_release.py` and `manager-recovery.py`, has the same blob (CONFIRMED 2026-11-26). So the v1.1.28 preflight is the v1127 preflight with **both** tree pins changed (`30_SCRIPTS` = `56d1e95a86c4aa2eb636bed9f69553a7183dcbe4`, `20_SRC` = `e5b0f04a9e56ad3a9fa51b27d12b6aff39f3b2ed`); the four recovery-tool blob pins and the allowed psutil binary are unchanged (as in v1.1.25, the last release whose two trees changed).
8. **Beside the Apply (D138):** `40_TESTS/suite_cpu_recorder.py record` runs as a separate process writing `70_LOGS/v1128_d4_cpu.csv`, and `healthz` is polled every 30 s during D4. Neither touches the installer. CJ uses the PC during the install (D138), so the D4 run is not a quiet-PC run.
9. **Open, CJ's (D138):** the spam-move switch stays as CJ set it (ON for spam-filter since 2026-11-25), schedules, grants and provider routing are not changed (D133 is a proposal), the centerpiece setting is not changed, the 4 legacy live rows are not scrubbed. None of these is done by this install.


## Facts and placeholders

| Item | Value | Label |
|---|---|---|
| Proposed version | `v1.1.28` (D137/D138) | CONFIRMED 2026-11-26 |
| Last installed tag | `v1.1.27`, tag commit `20124de670a0bc7e5dcf1cf9ffe94e549a7c9124`, tag object `8b5e87d11e25f21ea9f056d7eae156d531008321` (`git rev-parse`, 2026-11-26), live, healthy and workflow ACCEPTED (D135, `history.json` 2026-11-25 20:33:32 UTC). | CONFIRMED 2026-11-26 |
| `<SOURCE_SHA>` (final source) | `7a2aa9aa850845fe289d395d55f30764aeb86c27`: `jarvis_release.audit_facts()` on the audit = `('READY', '7a2aa9aa850845fe289d395d55f30764aeb86c27')` (checked again at the tag, `70_LOGS/v1128_tag.txt`); no change in `20_SRC`, `30_SCRIPTS` or `40_TESTS` after it (`git diff --name-only 7a2aa9a HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` empty). Note: the audit's header line carries a stray 41st hex character (`...86c27c`); the parser reads the first 40, which are the real commit. | CONFIRMED 2026-11-26 |
| `<AUDIT_FILE>` | `60_AUDIT/AUDIT_20261126_v1128.md` (Codex, commit `d85df01`, blob `ef11707fcdf614c9a0dbbb9fe792212def13c8b0`), verdict READY, one LOW (the legacy Manrope font is still declared in `fonts.css` and requested locally; a local, licensed asset, no external request or functional impact; cleanup later). | CONFIRMED 2026-11-26 |
| `<TESTS_N>`, `<FULL_RESULT>` | `2547`: the real Full run on a clean clone of `7a2aa9a` (the audited commit; the tag adds docs only): `Ran 2547 tests`, `OK (skipped=17)` (`70_LOGS/v1128_full_clean.txt`). | CONFIRMED |
| `<TAG_COMMIT>`, `<TAG_OBJECT>`, `<MANIFEST_SHA256>` | `7c425c02336d6d3e5dc1b1e960293567c74fd0c1`, `e8ea9a8a364189f698023d7eb5ce416f33b08f1f`, `F54EDD1505A4A821B47C4662917128628EBA08ABBE1AE56110681F68A3255D88` (`70_LOGS/v1128_tag.txt`, `v1128_identity.txt`) | CONFIRMED 2026-11-26 |
| `<ROLLBACK_TARGET>` | Whatever `C:\Jarvis\current\RELEASE.json` says is installed **at install time**. Expected: `v1.1.27` / `20124de670a0bc7e5dcf1cf9ffe94e549a7c9124`. **Verified at step 8b; the live read wins over this table.** | UNVERIFIED |
| Schema | Installed is expected to be **46** (read at step 8b). The candidate is **47** (item 1): after the install the live schema reads `ok 47` and the matched pre-install backup `ok 46`. | UNVERIFIED until step 8b and step 11 |
| Gmail and Calendar mutation gates | OFF. Install must not change them. | Check at step 12 |
| Service pins | Read from the staged `registry.json` at step 6. `registry.json` changed in v1.1.28 (8 sha256 values re-pinned at `7a2aa9a`), so the values differ from v1.1.27's `72E2D5F4...1738`; the read decides. | Step 6 |
| Staging folders | `C:\Jarvis\releases\.staging-v1.1.23` and `C:\Jarvis\scratch\u4-v1.1.23-20261120-081116` are left untouched (D138). The v1.1.28 Apply stages to `.staging-v1.1.28`. | Step 8b |

## Pre-install check items (carry into step 8; do not explain away)

1. **Schema 46 to 47 means a rollback restores the database.** Rollback to `<ROLLBACK_TARGET>` after v1.1.28 has started puts back the matched pre-install backup (`database: restored`): everything written after the install leaves the live system (kept, moved aside) and Jarvis comes back paused (P-10 section 0). A `database: unchanged` result is unexpected: stop and report. Under D138, P-10 is pre-authorized only for an unhealthy install or a failed step 11.
2. **Which backup does a rollback use?** The matched `jarvis_<time>_pre-v1.1.28.db` (+ `.manager.zip`) that Apply makes at step D7 (it stops Jarvis first, so it is consistent); schema 46. The encrypted `.jvbk` from step 8c is the independent second copy, proven restorable (schema 46). Both are needed; neither replaces the other.
3. **The install scripts did not change since v1.1.27; the `30_SCRIPTS` and `20_SRC` trees did** (item 7), so the v1.1.28 recovery-tools preflight carries two new tree pins and the same blob pins. `RECOVERY_TOOLS_PREFLIGHT_v1128.ps1` (the two tree pins and comment lines differ from the v1127 file), `RELEASE_v1128_STEP10.ps1` and `BACKUP_TESTRESTORE_v1128_AUTO.ps1` (tag, pins, target and names changed only) were written 2026-11-26 under D138 (`70_LOGS/v1128_make_docs.py`). Check: `git diff --no-index` of each against its v1127 file shows only those lines.
4. **Rollback tools unchanged.** `30_SCRIPTS/rollback-jarvis.ps1`, `jarvis-deploy-lib.ps1`, `jarvis_release.py` and `manager-recovery.py` have the same blobs at `7a2aa9a` as at `20124de` (58920df7, 107ed35c, 35a5616f, 280d1bb9; CONFIRMED 2026-11-26). Re-check at the tag commit.
5. **Outbound behavior new over v1.1.27:** none. No new Gmail write, send path, delete, spend or external endpoint (audit). The fonts are vendored and the page's CSP limits fonts, scripts and connections to self (no Google Fonts or other external asset at run time; checked live at step 11b). The planner's one retry on a blank answer is one more local call, under the same stop / budget / `use_ai` grant checks. The spam-move switch is ON for spam-filter (CJ, 2026-11-25) and is not changed; the subscription lanes stay behind runtime caps 0. Record the switch state and the two caps in the request.
6. **WATCH LIST** items (RESUME.md) stay on watch after install. List the open ones in the request under accepted defects.
7. **Inconsistency to re-check:** in v1.1.24 to v1.1.27 the `RELEASE.json` `"current"` field recorded the rollback target at plan time (explained in the signed v1.1.24 request). At step 8b, read it again and confirm the same meaning before relying on it.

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
| 7 | Tools clone with a v1.1.28 preflight | Builder |
| 8 | Dry run, target, rollback target, **mandatory backup and test restore**, recovery key | CJ authorizes; builder runs; CJ for key |
| 9 | Signed request, playbooks signed | CJ |
| 10 | Final check, then Apply | CJ |
| 11 | Post-release verification | CJ authorizes; builder runs |
| 12 | Handoff, RESUME, RELEASES | Builder |

## Step 1: freeze and the Full suite (done)

Done before this runbook (CONFIRMED, build handoff `50_HANDOFF/HANDOFF_20261126_v1128_build.md`): one clean Full suite on a fresh clone of `7a2aa9a` at NORMAL priority, run alone, recorder on: `Ran 2547`, `OK (skipped=17)`, exit 0 (`70_LOGS/v1128_full_clean.txt`, SHA-256 `5CD6680BEC1E52FFA5790A68703F898EE7D1DA05EDFF71210A7704363C4F082A`).

- `<TESTS_N>` = **2547**, the real run's total at the audited commit; nothing in `40_TESTS` changes after it.
- D4 compares its `Ran N` with the tag's `Tests: N` exactly (`jarvis-deploy-lib.ps1:119`, CONFIRMED by code read), so a wrong count stops D4 before install.
- **Stop:** any later change in `20_SRC`, `30_SCRIPTS` or `40_TESTS`.


## Step 2: audit

Done: Codex audited `7a2aa9a` from the build handoff and wrote `<AUDIT_FILE>` (`60_AUDIT/AUDIT_20261126_v1128.md`, READY, one LOW, not blocking). The parser in `30_SCRIPTS/jarvis_release.py` needs:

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
git tag -a v1.1.28 $c `
  -m "JARVIS v1.1.28" `
  -m "<one-paragraph summary: subscription AI lanes (claude -p, codex exec; caps 0 until CJ sets them), keep_alive follows the host, older-draft refusal, spam skip-already-labelled, schedule-fits-cap, built-in search routing. Known defects accepted by CJ: list them.>" `
  -m "Clean-copy regression: <TESTS_N> run, <skipped> skipped, no failures or errors." `
  -m "Audit: <AUDIT_FILE>" `
  -m "Tests: <TESTS_N>"
git cat-file -t v1.1.28
git cat-file -p v1.1.28
python -I -B $tool qualify --repo $repo --tag v1.1.28
git push origin refs/tags/v1.1.28
```

(`$tool` and `$repo` come from step 7. Run the tag block only after the step 7 tools clone exists, or use the T: copy of `jarvis_release.py` for `qualify` as v1.1.27 did; say which in the log.) **Expected:** rev-parse prints the SHA; merge-base exit 0; diff prints nothing; cat-file exit 0 and `tag`; `qualify` prints one JSON line; push reports `[new tag]`.

- **Who:** CJ authorizes; the release owner runs it.
- **Stop:** any other result. If `qualify` refuses, do not push. Never `--force`. A wrong unpushed tag goes to CJ.
- **Send back:** the console output and `git rev-parse v1.1.28` (`<TAG_OBJECT>`).

## Step 5: remote qualification

```powershell
python -I -B $tool qualify --repo $repo --tag v1.1.28 --remote-check
$LASTEXITCODE
```

**Expected:** exit 0 and one JSON line with the tag, `<TAG_COMMIT>`, `<SOURCE_SHA>`, `<AUDIT_FILE>` and `<TESTS_N>`. **Stop:** any `REFUSED:` line. Save as `70_LOGS/v1128_qualify_remote.txt`.

## Step 6: identity

```powershell
git rev-parse v1.1.28 "v1.1.28^{commit}" "v1.1.28^{tree}"
$r = Join-Path $env:TEMP ('jx-v1128-id-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
New-Item -ItemType Directory $r | Out-Null
python -I -B $tool stage --repo $repo --tag v1.1.28 --root $r
python -I -B $tool verify --dir "$r\releases\.staging-v1.1.28"
(Get-FileHash "$r\releases\.staging-v1.1.28\MANIFEST.json" -Algorithm SHA256).Hash
Get-ChildItem $r -Recurse -Force -Attributes ReparsePoint | Select-Object FullName
```

**Expected:** `STAGED`, `VERIFIED`, the hash (`<MANIFEST_SHA256>`), empty reparse list. Read the file count and the service pins from the staged `registry.json` and record them. **Do not delete the folder until the values are saved**; delete only if the reparse list is empty, otherwise report. Save as `70_LOGS/v1128_identity.txt`.

## Step 7: tools clone and preflight

**Prerequisite:** `10_DOCS/RECOVERY_TOOLS_PREFLIGHT_v1128.ps1` and `10_DOCS/RELEASE_v1128_STEP10.ps1`, written 2026-11-26 from the v1127 files: trees `30_SCRIPTS` = `56d1e95a86c4aa2eb636bed9f69553a7183dcbe4`, `20_SRC` = `e5b0f04a9e56ad3a9fa51b27d12b6aff39f3b2ed` at `7a2aa9aa850845fe289d395d55f30764aeb86c27` (CONFIRMED by `git rev-parse`, 2026-11-26); both tree pins change, the recovery-tool blob pins do not. Preflight blob: the value of `$preBlob` in the STEP10 script. Tools pin: `7a2aa9a` until the tag, then one docs-only re-pin to the tag commit `<TAG_COMMIT>` (STEP10 requires `$pin` = the tag's commit). As before, the preflight is run from `$repo`, never from `$clone`, in every `-Mode Check`.

Run the launch check (P-08 step 0: a Windows PowerShell window with PowerShell 7 module paths first cannot find `Get-FileHash`), then:

```powershell
$repo = 'T:\010_AITOOLS\JARVIS-ENGINE'
$pin  = '7c425c02336d6d3e5dc1b1e960293567c74fd0c1'   # the tag commit, <TAG_COMMIT> (re-pin 897f86d)
(Get-Volume -DriveLetter T).FileSystemLabel
git -C $repo hash-object 10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1128.ps1
$out = powershell -NoProfile -ExecutionPolicy Bypass -File "$repo\10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1128.ps1" -Mode Clone -Commit $pin
$out; $LASTEXITCODE
$base = @($out)[-1]; $clone = "$base\repo"; $tool = "$clone\30_SCRIPTS\jarvis_release.py"; $post = "$clone\10_DOCS\P03_POST_CHECKS.py"
```

**Expected:** the label `AITOOLS`, the pinned blob, the folder as the last line, exit 0. **Stop:** any `PREFLIGHT STOP:` or other exit. Before steps 8 and 10, clear and scan T: with `10_DOCS/RECOVERY_CLEAR_T_CACHES.ps1` then `-Mode ScanT`; re-read its pinned blob at the final source SHA (UNVERIFIED that it is unchanged).

`INSTALLED_STATE_CHECK_1-6.py` and `P03_POST_CHECKS.py` are unchanged since `20124de` (CONFIRMED, blobs at `7a2aa9a` equal `20124de`'s, 2026-11-26); they ran at v1.1.27's step 11 on schema 46. Their expectations on schema 47 are UNVERIFIED until step 11. Read them at the tag commit before use.

## Step 8: dry run, target, rollback target, backup, key

**8a. Dry run.** Clear and scan first. Dry run is the default.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.1.28 *> T:\010_AITOOLS\JARVIS-ENGINE\70_LOGS\v1128_dry_run.txt
$LASTEXITCODE
```

**Never add `-Apply` here.** **Expected:** `[OK]` preflight lines, `v1.1.28 qualifies (Tests: <TESTS_N>; <AUDIT_FILE>)`, `Found: current release <ROLLBACK_TARGET>`, an upgrade plan, `DRY RUN: nothing was changed`. **Stop:** exit 1 or 2, any `[STOP]`, `STOPPED:` or `INSTALL REFUSED:`, or a current release that is not what step 8b records.

**8b. Target and rollback target (live read, decides the rollback target).** Under D138 the builder runs the reads read-only (they read `C:\Jarvis`). Record `nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv`, `ollama ps` / `ollama list` (names and digests), and OLLAMA_NUM_PARALLEL / OLLAMA_KEEP_ALIVE (expected 1 and 24h, recorded, not changed) in `70_LOGS/v1128_step8b_gpu.txt`. Also record that `C:\Jarvis\releases\.staging-v1.1.23` and `C:\Jarvis\releases\v1.1.28` exist or not (the first is left untouched; the second must be absent).

```powershell
python -I -B $tool current --root C:\Jarvis
python -I -B $tool previous --root C:\Jarvis
python -I -B $tool verify --dir C:\Jarvis\current
Get-Content C:\Jarvis\current\RELEASE.json -Raw
(Get-FileHash C:\Jarvis\current\MANIFEST.json -Algorithm SHA256).Hash
Get-Content C:\Jarvis\releases\history.json -Raw
python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py" > 70_LOGS\v1128_preinstall_state.txt 2>&1
python -I -B $post >> 70_LOGS\v1128_preinstall_state.txt 2>&1
python -I -B $tool schema --file C:\Jarvis\home\data\jarvis.db
```

**Expected:** `current` prints the tag the dry run found. `<ROLLBACK_TARGET>` is **the tag and commit in `RELEASE.json` as read here**, and goes into the request from this read, not from this document. Today's expectation is `v1.1.27` / `20124de670a0bc7e5dcf1cf9ffe94e549a7c9124`; if the read says anything else, **stop and tell CJ** before going on. `verify` prints `VERIFIED`; `schema` prints `ok <installed schema>` (expected `ok 46`). Record the target's manifest SHA-256. **Stop:** any mismatch between `current`, `RELEASE.json` and the dry run, or an unexplained `"current"` field (check item 7).

**8c. MANDATORY: take the backup, then prove it restores.** No install without both parts.

1. **Make a fresh encrypted backup now**, after the last change to live data you care about, with Jarvis running normally: CJ runs `C:\Jarvis\bin\jarvis.cmd backup-now` (`jarvis backup-now`, "one encrypted backup now (D30), exactly as the nightly job does"; invocation UNVERIFIED for this release). It writes `C:\JarvisBackup\jarvis-backup-<date>-<time>.jvbk`. Confirm the new file's name and time:

```powershell
Get-ChildItem C:\JarvisBackup -Filter 'jarvis-backup-*.jvbk' | Sort-Object Name | Select-Object -Last 3 Name, Length, LastWriteTime
```

2. **Test-restore that exact file into a scratch folder.** CJ runs the BACKUP_TESTRESTORE pattern (it needs the recovery key, so agents never run it):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\10_DOCS\BACKUP_TESTRESTORE_v1128_AUTO.ps1 -File C:\JarvisBackup\<the file from part 1>
```

   It checks the backup's tag before writing anything, decrypts into a new scratch folder, checks every SHA-256 in the bundle, runs `schema` on the database copy, deletes the plain copy, and checks the `.jvbk` is unchanged. It never touches live data. It ends `RESTORE TEST PASSED` (exit 0) or `FAILED` / `REFUSED` (exit 1). Under D138 the builder runs `BACKUP_TESTRESTORE_v1128_AUTO.ps1` (the v1127 AUTO script used at the v1.1.27 install, from the v1.1.22 one audited READY with v1.1.22, with tag, pin and names changed only). Its self-test `BACKUP_TESTRESTORE_v1128_AUTO_SELFTEST.ps1` runs on synthetic backups first.

3. **Expected:** `RESTORE TEST PASSED`, the restored database `ok 46` (equal to step 8b's live read), and the same file name as in part 1. **Stop:** anything else. Do not install on an untested backup.

4. The matched `jarvis_<time>_pre-v1.1.28.db` that Apply makes at step D7 is the file the rollback restores. It cannot exist yet; step 11 checks it. Its schema must read `ok 46` (taken before v1.1.28 starts and runs migration 47).

**8d. Recovery key: CJ only.** Confirm the password-manager entry exists without revealing it. Run `C:\Jarvis\bin\jarvis.cmd doctor` and read `the backup key is stored` and `last good backup`. **Send back only:** entry present yes/no, key stored yes/no, last good backup date. **Stop:** either is no. (The restore test in 8c already proves the key opens the file; this checks the entry is where CJ expects.)

## Step 9: signed request and playbooks

Under D138 there is no manual signature: the request below and the two playbooks (`RECOVERY_PLAYBOOK_P10_ROLLBACK_v1128.md`, `RECOVERY_PLAYBOOK_P11_FAILED_APPLY_v1128.md`) are filled from real reads and their signature lines read "Approved under D138 (CJ standing approval via chat 2026-11-26: D117/D123/D125/D127/D130/D134 terms carried to the v1.1.28 install; no manual signature)". `SIGN_v1128.ps1` does not exist and is not needed. P-10 section 0 states what a rollback does for this release (code-only expected).

## Step 10: final check, then Apply

Run from CJ's own non-elevated PowerShell on the local PC, in the step 7 window. Run clear and scan, `-Mode Check -Base $base -Commit $pin`, `qualify --remote-check`, `current` (must equal `<ROLLBACK_TARGET>`), `verify` on it, the 8c backup file still present and unchanged, and `Test-Path C:\Jarvis\releases\v1.1.28` (must be False). `10_DOCS/RELEASE_v1128_STEP10.ps1` (written 2026-11-25 from the v1127 script, tag, pins, target and names changed only; every check kept) scripts them; the v1127 script pins the v1.1.27 tag and would refuse. Apply is:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.1.28 -Apply
$LASTEXITCODE
```

Do not add `-ExpeditedLocalInstall`, `-ScopedFullDeferral` or `-FrozenCommit`. **Run it once. Do not run it a second time, whatever it prints.**

**Beside the Apply (D138), two separate processes started just before 10b, stopped after it; neither is part of the installer:** (1) a `healthz` poll of the live dashboard every 30 s to `70_LOGS/v1128_d4_healthz_poll.txt` (status, time, heartbeat age); (2) `python -B 40_TESTS\suite_cpu_recorder.py record --out 70_LOGS\v1128_d4_cpu.csv --src 20_SRC --stop-file <file>` from the T: checkout (10 s rows; the D4 window is cut from the CSV by the D4 start/end times in the Apply output) (read-only on `C:\Jarvis\home\data\jarvis.db`, `mode=ro`). Compare against the build run (`v1128_suite_cpu.csv`: 0/145 healthz missed, beat max 16.8 s, peak CPU 52.4 %) and the v1.1.27 D4 (`v1127_d4_cpu.csv`: 0/188, 35.6 s, 38.4 %).

- **Read the lines, not the exit code.** Required: `DEPLOYED v1.1.28`, `INSTALLED: YES`, `STARTED: YES`, `HEALTHY: YES`. Exit codes (from v1.1.27, re-read in the changed `jarvis-install-lib.ps1`): 0 all good; 3 means `HEALTHY` was not YES; 4 means the workflow acceptance is pending or not recorded. Health waits up to 420 s.
- **Acceptance prompt:** the installer asks `enter ACCEPTED: <what you verified>`. CJ types it only after exercising the installed workflow. Blank is allowed and leaves the install healthy but incomplete (exit 4).
- **D4** runs the release's own suite; it must print the same total as `<TESTS_N>` and an `OK` line.
- **Stop:** `DEPLOY FAILED (...)`, `INSTALL REFUSED`, `recovery FAILED`, any line not YES. Keep the output, do not retry. A failed Apply uses up v1.1.28 (the release folder blocks a re-run, and tags never move).
- **Which playbook:** `DEPLOY FAILED` at D6, D7 or D8 -> P-11. Install finished but `HEALTHY: NO` or step 11 fails -> P-10. A D9 failure ran the installer's own automatic recovery; neither playbook applies; report. Anything else: stop, take no pre-approved action, report.
- **After the install, new data starts to pile up.** From the first start, every task, send card and memory row Jarvis writes exists only in the v1.1.28 database. The longer v1.1.28 runs, the more a rollback loses. If CJ is going to roll back, earlier is cheaper.

## Step 11: post-release verification

Read-only, tools clone. Save as `70_LOGS/v1128_postinstall_state.txt`.

```powershell
python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py" > 70_LOGS\v1128_postinstall_state.txt 2>&1
python -I -B $tool current --root C:\Jarvis
python -I -B $tool previous --root C:\Jarvis
python -I -B $tool verify --dir C:\Jarvis\current
python -I -B $tool verify --dir C:\Jarvis\releases\<ROLLBACK_TARGET>
$bk = @(Get-ChildItem C:\Jarvis\backups -Filter 'jarvis_*_pre-v1.1.28.db' | Where-Object { $_.Name -match '^jarvis_.+_pre-v1\.1\.28\.db$' })
$bk.Count
python -I -B $tool schema --file $bk[0].FullName
python -I -B $tool schema --file C:\Jarvis\home\data\jarvis.db
```

| Check | Required |
|---|---|
| `current` | `v1.1.28`; `RELEASE.json` tag, commit `<TAG_COMMIT>`, audited `<SOURCE_SHA>`, tests `<TESTS_N>` |
| Manifest | `VERIFIED`; hash equals `<MANIFEST_SHA256>`; service pins match step 6 |
| `previous` | `<ROLLBACK_TARGET>`; it verifies |
| Schema | live `ok 47` (migration 47 ran at the first start); matched backup `ok 46` (the installed schema read at step 8b). |
| Matched backup | exactly one `.db`, its `.manager.zip` beside it |
| 8c backup | the `.jvbk` from step 8c is still present and its file size unchanged |
| Health | `core_start` shows `release=v1.1.28`, task running, `healthz` 200, no failed marks (CJ health-check-after-load rule) |
| Gates | Gmail and Calendar mutation gates still OFF (read from settings, not from this document) |
| `history.json` | exactly one new `switch` entry for `v1.1.28`, plus one `workflow_acceptance` entry when ACCEPTED was typed |
| Private access | enabled flag and port equal the request's recorded values |
| Sends | no email sent by the install or the first run; send cards, if any, are proposals waiting for CJ |
| Spam-filter answer (CJ rule 2026-11-17) | after the spam-filter's first live run, its answer text passes the claims gate: no `Not done:` note on any claim (every labelled/archived/proposed claim backed by the task record) |
| Tree re-verify AFTER the live checks (CJ rule 2026-11-17) | `python -I -B 30_SCRIPTS\jarvis_release.py verify --dir C:\Jarvis\current` prints `VERIFIED`, and a file-level diff of `C:\Jarvis\current\20_SRC` against `MANIFEST.json` shows no extra, missing or changed file (no `.pyc`) |

Under D138, P-10 is pre-authorized only for an unhealthy install or a failed step 11 row; an agent or plan failure in the live checks is not a rollback trigger (acceptance stays pending, a fix plan is written). No ad-hoc fix and no second install.

## Step 11b: v1.1.28 live checks (D138)

Run after step 11 passes, one at a time; check `healthz`, the dashboard and failed marks after each, and save each output
to `70_LOGS/v1128_live_<n>.txt`. No mail text is printed in any log; no send without CJ's click; $0 spend.

| # | Check | Pass |
|---|---|---|
| 1 | Version | `current` and `/api/runtime` read v1.1.28 |
| 2 | `healthz` | 200 |
| 3 | `jarvis doctor` | "nothing wrong" |
| 4 | Gmail auth test (dashboard Gmail `test` action, doctor line) | "Gmail connection test passed"; authorization works |
| 5 | Brand theme and fonts, no external requests | a headless Edge on a throwaway profile loads the live dashboard: the brand CSS and the vendored fonts load from 127.0.0.1 (200), the page's computed fonts are Inter / IBM Plex Mono / Big Shoulders, and **0 requests leave 127.0.0.1** (every request logged; any non-GET or non-local request is blocked by the check itself, so it cannot change anything) |
| 6 | Favicon and tray icon | `/favicon.ico`, `/favicon.svg`, `/icon.svg`, `/jarvis.ico` served with the SHA-256 of the v1.1.28 files; the installed `jarvis.ico` is the new one and the tray process was restarted by the Apply (start time after it). The icon on screen is CJ's look |
| 7 | Settings -> Appearance | the Centerpiece choice shows `Sphere` and `Drabsnarg D (3D)` (same headless check; its own throwaway profile). CJ's own value lives in his app window's local storage: not read, not changed (D138) |
| 8 | Send card renders | the card API renders for an existing proposal (or none waiting); nothing sent, no click |
| 9 | Spam-move switch | the same state as read before the install (expected ON for spam-filter, CJ 2026-11-25), with its 30-day text; not changed (CJ's, D138) |
| 10 | Live spam filter: the next scheduled spam-filter run | completes; no `tool_error`, no `incomplete_spam_judgement`; status, unjudged count, the lane that answered (Groq or local gpt-oss), blank answers / retries, `queue_wait_ms` min / median / max; no mail text in any log |
| 11 | Live inbox-watcher: the next scheduled inbox-watcher run | completes; no `empty_thinking` / `no_answer_twice` / blank-answer failure, no `tool_error`; status, lane, blank answers / retries, `no_answer_twice` count, `queue_wait_ms` min / median / max; no mail text |
| 12 | Failed agent tasks since the install (read-only) | task id, agent, error class recorded; nothing changed |
| 13 | Health at the end | `healthz` 200, no failed marks, tree re-verify `VERIFIED` (no `.pyc`) |


All pass: ACCEPTED for v1.1.28 (D138 terms); the schedules are kept as they are. A real fail: no rollback unless unhealthy, no second Apply; acceptance stays pending and a fix plan is written.

## Step 12: records

Write `50_HANDOFF/HANDOFF_<YYYYMMDD>_v1128_install.md` (changes, evidence, CONFIRMED vs UNVERIFIED, known issues). Update `RESUME.md`, `10_DOCS/RELEASES.md`, commit, push, confirm the push.

---

# CJ release approval request

**Filled 2026-11-26 by the builder from real reads (D138).** Still invalid until CJ confirms the key (step 8d), signs, and step 10 re-checks fresh state. It approves one install of the exact release below, once.

| Field | Value |
|---|---|
| Release class | Full (D92), qualified-tag path |
| Audited commit (final source) | `7a2aa9aa850845fe289d395d55f30764aeb86c27` |
| Tag, commit, object | `v1.1.28`, `7c425c02336d6d3e5dc1b1e960293567c74fd0c1`, `e8ea9a8a364189f698023d7eb5ce416f33b08f1f` (`70_LOGS/v1128_tag.txt`; local qualify before push and `--remote-check` exit 0, `v1128_qualify_remote.txt`) |
| Audit | `60_AUDIT/AUDIT_20261126_v1128.md`, verdict READY, one LOW not blocking (Audited HEAD `7a2aa9aa850845fe289d395d55f30764aeb86c27`; the legacy Manrope font still declared in `fonts.css` and requested locally, no external request) |
| Suite | Full on a clean clone of `7a2aa9a` at NORMAL priority: `Ran 2547 tests`, `OK (skipped=17)`, exit 0; log `70_LOGS/v1128_full_clean.txt`, SHA-256 `5CD6680BEC1E52FFA5790A68703F898EE7D1DA05EDFF71210A7704363C4F082A`; `<TESTS_N>` = 2547 |
| Manifest SHA-256 / pins | `F54EDD1505A4A821B47C4662917128628EBA08ABBE1AE56110681F68A3255D88`, file count `544` / `registry.json` SHA-256 `1452C4B08C04813CFFD4182A30A257EB134BDC405198BA4F9B4A917AF439BFAF` (changed from v1.1.27: registry re-pinned at 7a2aa9a) (`70_LOGS/v1128_identity.txt`) |
| Dry run (step 8a) | exit 0; `v1.1.28 qualifies (Tests: 2547; 60_AUDIT/AUDIT_20261126_v1128.md)`; `Found: current release v1.1.27`; `DRY RUN: nothing was changed` (`70_LOGS/v1128_dry_run.txt`) |
| Target (fresh, step 8b) | `v1.1.27`, `20124de670a0bc7e5dcf1cf9ffe94e549a7c9124`, schema ok 46, integrity ok, healthz 200, failed_marks [], doctor nothing wrong (`70_LOGS/v1128_step8b_reads.txt`, `v1128_preinstall_state.txt`, `v1128_step8d_doctor.txt`); GPU Quadro RTX 5000 15360 MiB, driver 621.24, gpt-oss:20b loaded 100% GPU, NUM_PARALLEL 1, KEEP_ALIVE 24h (`v1128_step8b_gpu.txt`); spam-move switch ON for spam-filter (CJ's), schedules + grants fingerprint `5da86aaa...` (`v1128_state_before.txt`) |
| Rollback target (fresh, from `C:\Jarvis\current\RELEASE.json`, step 8b) | `v1.1.27` / `20124de670a0bc7e5dcf1cf9ffe94e549a7c9124` (live read) with `VERIFIED` and manifest SHA-256 `48F57ECCDE1DA5BE05B83726DCE6654D20B86CB3B226268F4FCD96F1F9146511` |
| Schema change | 46 -> 47 (migration 47, one nullable column). A rollback restores the matched pre-install backup: `database: restored`, everything written after the install leaves the live system (kept, moved aside), Jarvis comes back paused. Accepted: Approved under D138 (CJ standing approval via chat 2026-11-26: D117/D123/D125/D127/D130/D134 terms carried to the v1.1.28 install; no manual signature) |
| Mandatory backup (step 8c) | `.jvbk` file `C:\JarvisBackup\jarvis-backup-20261126-065105.jvbk` (3399080 bytes, SHA-256 `49C2C3C2433D65DEA6D5905D74ED23090DC63144AFB733DD933F39BA71597C87`), test restore `RESTORE TEST PASSED`: yes (AUTO, self-test 7/7; 193 file hashes match), restored schema `ok 46` (`70_LOGS/v1128_backup_testrestore.txt`, `v1128_backup_testrestore_selftest.txt`, `v1128_backup_now.txt`) |
| Accepted defects and WATCH LIST | Audit LOW 1 (`AUDIT_20261126_v1128.md`): the legacy Manrope font is still declared in `fonts.css` and requested locally (a local, licensed asset; no external request or functional impact; cleanup later). Not given a confirm (outside D137): Don't send, Approve / Reject a sample, Accept / Decline a proposal card, Pause every agent (audit: none moves, labels, trashes or sends mail, or widens a grant). Carried: the v1.1.27 audit LOW (when Groq is not capped the spam judge sends message id, sender, subject, a 200-character snippet and category labels to the hosted provider; pre-existing D106 policy, not widened; CJ decides, D133 proposal); `task_step.evidence` and the run report keep read-message headers (v1.1.20 design); 4 legacy live rows hold sender/subject (scrub is CJ's, not done). The spam-move switch is ON (CJ's, 2026-11-25). UNVERIFIED until step 11b: the planner change on live mail; the UI in CJ's own app window and tray. UNVERIFIED: the D's GPU cost on a quiet PC; a 47 -> 46 rollback (never drilled; audit). v1.1.23 audit LOW 1. The CPU recorder is not part of D4 (runs beside it). CJ uses the PC during D4 (D138). Open WATCH LIST items (RESUME) stay on watch. |
| Gmail and Calendar mutation gates | OFF before install, 2026-11-26: not stored settings; `_gmail_mutations_enabled` and `_calendar_mutations_enabled` are only read with a False default and never assigned in `20_SRC` at `7c425c0` (`git grep`, `70_LOGS/v1128_step8d_doctor.txt`); must be OFF after |
| Private access (enabled, port) | off, 8766 (`70_LOGS/v1128_preinstall_state.txt`) |
| Recovery | P-10 blob `f403d2a04721152b3fc9a36d09297792915f693f` (SHA-256 `2F8EDAF989865DDFF3FB81E1C9DAFFE4A5638659DE56BA4F1335A5392EB85412`), P-11 blob `354a5a05da1b8e9bf39576687477732e6c647a20` (SHA-256 `C8172D964BC25B352556F0720FEB4ED895F757D5A5A274CB9AA9367CF85DF16B`); tools preflight blob `1a22073bad774051c2448d8aba7090b514aa2703`; key present: `jarvis doctor` says the backup key is stored and the 8c AUTO test-restore opened the backup with it (`70_LOGS/v1128_step8d_doctor.txt`); password-manager entry: CJ only, not checked | 
| Expiry | Single use. Void on Apply start, end of the signing day, or any change to the tag, manifest, state above, backup, or either playbook. |

Approved under D138 (CJ standing approval via chat 2026-11-26: D117/D123/D125/D127/D130/D134 terms carried to the v1.1.28 install; no manual signature).   Date and time: 2026-11-26 (filled by the builder)   Text approved: request blob fc27ff6282e47f17ab85587ed1739d3fe4cd6858, SHA-256 AD153CA0318B4B0EE0FB0C3B17B38CD34CB3D98B0CFD0CD13F93888C1E3286FF; P-10 blob f403d2a04721152b3fc9a36d09297792915f693f, SHA-256 2F8EDAF989865DDFF3FB81E1C9DAFFE4A5638659DE56BA4F1335A5392EB85412; P-11 blob 354a5a05da1b8e9bf39576687477732e6c647a20, SHA-256 C8172D964BC25B352556F0720FEB4ED895F757D5A5A274CB9AA9367CF85DF16B.
