# v1.1.36 install runbook and approval request

**PREPARED ONLY. Nothing here has been run, and nothing here authorizes a tag or an install.**

Written 2026-12-03 by Claude Code (builder), docs-only, from the v1.1.35 form of this file (`33a6192`, via `70_LOGS/v1136_make_docs.py`), with the release-specific prose rewritten by `70_LOGS/v1136_playbook_edit.py`. **v1.1.35 is live, healthy and workflow ACCEPTED** (installed and accepted 2026-12-02 under D153, `50_HANDOFF/HANDOFF_20261202_v1135_install.md`). **v1.1.36 = v1.1.35 + auto-send step 1 ONLY (D153, the hard-line lane): Jarvis may email CJ's own Gmail address without a click; nobody else.** **Migration 49: schema 48 -> 49.** Standing approval: **D153** (CJ via chat 2026-12-03 08:02 EST: D144-D153's unattended terms carry; no manual signature; P-10 pre-authorized only for an unhealthy install or a failed step 11). Release class is **Full** (D92): the qualified-tag path. Do not pass `-ExpeditedLocalInstall`. **Gate (D153 Phase 0): CJ's own real send is in the journal** (send card `bc045c5e`, task 262, confirmed by `cj_gui` 2026-11-26 02:26 UTC; `70_LOGS/v1136/v1136_phase0_read.txt`).

Labels: **CONFIRMED** (seen), **UNVERIFIED** (read in code or docs, not run), **HYPOTHESIS**. Every value written as `⟨FILL AT RELEASE⟩` is not known yet. It is filled from a real read at the step named next to it, never guessed.

## What is different from v1.1.35 (the live release), in plain words

1. **The database changes: schema 48 -> 49** (migration 49 adds the table `auto_send` and its index; `git diff 4c91e4a 86b7b25 -- 20_SRC/jarvis_engine/db.py` shows only that migration, its comment and the `GMAIL_OPS` line, checked by the generator, CONFIRMED 2026-12-03). So a rollback to v1.1.35 after v1.1.36 started **restores the matched pre-install database** (`database: restored`; everything written after the install leaves; Jarvis comes back paused; P-10 section 0). Roll back early if at all.
2. **Product code (`git diff --name-only 33a6192 86b7b25 -- 20_SRC`):** `self_send.py` (new: CJ-only "Auto-send to me" settings, default ON, 5 per run, no daily cap; argument rules; the send order; the `auto_send` journal without body text; inbox-watcher's notice email), `permissions.py` (narrow action `self_send`: exactly the profile address, switch on; ALWAYS_GATED `send` unchanged), `gmail_workflows.py` (`self_message`, `send_to_self`: To = own only, profile re-read, recipients parsed back), `agent_tools.py` (`send_to_me` op; the mail-notice email and loop guard), `grants.py` (`Context.auto_sends`), `db.py` (migration 49, `GMAIL_OPS`), `task_record.py`, `agents.py` (tool help), `registry.json` (8 sha256 re-pins); GUI `runtime.py` (`/api/send` lists auto-sends and the setting; CJ's `auto_send_settings`), `static/settings.js` (the switch), `static/approvals.js` ("Sent to you automatically"), `static/agent-console.js` (op list). **The one new send path:** an email to the signed-in Gmail account's own address (read from the profile at send time), refused before any send call for any other / extra / cc / bcc recipient, display-name or variant form, mail- or web-tainted run, sub-agent or delegated run, switch OFF or the per-run limit; every other send still needs CJ's click (audit `60_AUDIT/AUDIT_20261203_v1136_r1.md`, READY, 1 LOW).
3. **Tests:** new `test_v1136_autosend.py` (53); on purpose updated `test_engine_db.py` and `test_v1135_route.py` (schema 49). D4 runs **2875** tests.
4. **The pre-install database backup is mandatory.** It is taken before the install and it is test-restored, not just present (step 8c). If it cannot be made and checked, there is no install. It is schema 48 (v1.1.35's); v1.1.36 migrates the live database to 49 at its first start.
5. **Full suite.** ONE Full suite on a fresh clone of `f22fe65` (the re-pinned v1.1.36 code; nothing in `20_SRC`, `30_SCRIPTS` or `40_TESTS` changed after it), Normal priority, recorder on: `Ran 2875`, `OK (skipped=17)`, exit 0, Edge on the Quadro RTX 5000 (D3D11, fallback=no) (`70_LOGS/v1136_full_clean.txt` + `.stderr`, log SHA-256 `E84BF739836F87C660C3CCF47529138F9F284D857DA3A39E8E688B5AD0BEF74B`; recorder 0/192 healthz missed, heartbeat max 15.0 s, peak CPU 49.7 %).
6. **The rollback target is read from the live machine at install time.** The expected answer is v1.1.35, but this document does not decide it. The read does (step 8b).
7. **The install scripts did NOT change after v1.1.28; `30_SCRIPTS` did not change after v1.1.32's audited `8b5da3c`.** `30_SCRIPTS` at `86b7b25` is the same tree as at v1.1.35 (`7126c84a62aa540af52bcf963169cc9c5c05870c`), and every install / recovery script has the same blob as at `33a6192` (checked by the generator, CONFIRMED 2026-12-03). So the v1.1.36 preflight is the v1135 preflight with **only the `20_SRC` tree pin** changed (`20_SRC` = `ee9869141baea87611a002b4ff13fd66f0bacbc2`).
8. **Beside the Apply (D153):** `40_TESTS/suite_cpu_recorder.py record` runs as a separate process writing `70_LOGS/v1136_d4_cpu.csv`, and `healthz` is polled every 30 s during D4. Neither touches the installer. The install runs unattended (D153); CJ may be using the PC.
9. **Open, CJ's (D153):** the "Auto-send to me" switch (default ON; CJ-only), the spam-move switch, schedules, grants (no agent holds `send_to_me`), the Claude caps, the Codex cap (0), the brain modes and the agents' model settings stay as CJ set them; this install changes none of them.


## Facts and placeholders

| Item | Value | Label |
|---|---|---|
| Proposed version | `v1.1.36` (D153) | CONFIRMED 2026-12-03 |
| Last installed tag | `v1.1.35`, tag commit `33a619218549e0d5a158e28527967676f5a4c8c5`, tag object `70e721555be4bb262be1807f025eb763b2bc00af`, live, healthy and workflow ACCEPTED (D153, `history.json` 2026-12-03). | CONFIRMED 2026-12-03 |
| `<SOURCE_SHA>` (final source) | `86b7b25ff4d597bb0f846c7c3504b93fb54e9c6b`: `jarvis_release.audit_facts()` on the audit = `('READY', '86b7b25ff4d597bb0f846c7c3504b93fb54e9c6b')`, last line `VERDICT: READY` (checked again at the tag, `70_LOGS/v1136_tag.txt`); no change in `20_SRC`, `30_SCRIPTS` or `40_TESTS` after it (`git diff --name-only 86b7b25 HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` empty). | CONFIRMED 2026-12-03 |
| `<AUDIT_FILE>` | `60_AUDIT/AUDIT_20261203_v1136_r1.md` (Codex `gpt-6-sol`, effort medium, a fresh run builder-launched under D153 with `--sandbox workspace-write`; Codex committed it in its own local clone as `ebcebde` on the audited HEAD; the builder merged that commit unchanged into main (`253ad26`, no rewrite) and pushed it; blob `73ea4cc62f8261ac7a13983c681582a21da18570`), verdict READY (round 1), 1 LOW (per-run limit not serialized against a parallel same-task send: HYPOTHESIS; logged, not fixed) | CONFIRMED 2026-12-03 |
| `<TESTS_N>`, `<FULL_RESULT>` | `2875` (the release's discovered count at `86b7b25`); Full result: ONE Full suite on a fresh clone of `f22fe65` (the re-pinned v1.1.36 code; nothing in `20_SRC`, `30_SCRIPTS` or `40_TESTS` changed after it), Normal priority, recorder on: `Ran 2875`, `OK (skipped=17)`, exit 0, Edge on the Quadro RTX 5000 (D3D11, fallback=no) (`70_LOGS/v1136_full_clean.txt` + `.stderr`, log SHA-256 `E84BF739836F87C660C3CCF47529138F9F284D857DA3A39E8E688B5AD0BEF74B`; recorder 0/192 healthz missed, heartbeat max 15.0 s, peak CPU 49.7 %). | CONFIRMED |
| `<TAG_COMMIT>`, `<TAG_OBJECT>`, `<MANIFEST_SHA256>` | `28ceec4a43db732640d10f0ddfc99dc290ccc27c`, `f470568ec56a7e67e199cbe7f3eaaa5c7d37b869`, `CCFCA952228626F23AC53EF3054A8CA0AE95B65A60E7DFFA987050C33DBA9B61` (`70_LOGS/v1136_tag.txt`, `v1136_identity.txt`) | CONFIRMED 2026-12-03 |
| `<ROLLBACK_TARGET>` | Whatever `C:\Jarvis\current\RELEASE.json` says is installed **at install time**. Expected: `v1.1.35` / `33a619218549e0d5a158e28527967676f5a4c8c5`. **Verified at step 8b; the live read wins over this table.** | UNVERIFIED |
| Schema | Installed is expected to be **48** (read at step 8b). The candidate is **49** (migration 49, item 1): after the install the live schema reads `ok 49` and the matched pre-install backup `ok 48`. | UNVERIFIED until step 8b and step 11 |
| Gmail and Calendar mutation gates | OFF. Install must not change them. | Check at step 12 |
| Service pins | Read from the staged `registry.json` at step 6. `registry.json` changed in v1.1.36 (8 sha256 values re-pinned at `f22fe65`), so the values differ from v1.1.35's `A72BD5D0...7C52`; the read decides. | Step 6 |
| Staging folders | `C:\Jarvis\releases\.staging-v1.1.23`, `.staging-v1.1.29` and their `scratch\u4-*` folders are left untouched. The v1.1.36 Apply stages to `.staging-v1.1.36`. | Step 8b |

## Pre-install check items (carry into step 8; do not explain away)

1. **Migration 49 means a data-restoring rollback.** Rollback to `<ROLLBACK_TARGET>` after v1.1.36 has started restores the matched pre-install database (`database: restored`): rows written after the install (the auto-send journal included) leave the live system and Jarvis comes back paused (P-10 section 0). A `database: unchanged` result is unexpected: stop and report. Under D153, P-10 is pre-authorized only for an unhealthy install or a failed step 11.
2. **Which backup does a rollback use?** The matched `jarvis_<time>_pre-v1.1.36.db` (+ `.manager.zip`) that Apply makes at step D7 (it stops Jarvis first, so it is consistent): `Invoke-JarvisDbRestoreIfNeeded` compares it and, with live 49 and backup 48, restores it. The encrypted `.jvbk` from step 8c is the independent second copy, proven restorable (schema 48). Both are needed; neither replaces the other.
3. **The install scripts did not change since v1.1.28 and `30_SCRIPTS` not since v1.1.32; the `20_SRC` tree did** (item 7), so the v1.1.36 recovery-tools preflight carries one new tree pin and the same blob pins. `RECOVERY_TOOLS_PREFLIGHT_v1136.ps1`, `RELEASE_v1136_STEP10.ps1` (tag, pins, names, the target v1.1.35 and the migration line changed) and `BACKUP_TESTRESTORE_v1136_AUTO.ps1` were written 2026-12-03 under D153 (`70_LOGS/v1136_make_docs.py`). Check: `git diff --no-index` of each against its v1135 file at `33a6192` shows only those lines.
4. **Rollback tools unchanged.** `30_SCRIPTS/rollback-jarvis.ps1`, `jarvis-deploy-lib.ps1`, `jarvis_release.py` and `manager-recovery.py` have the same blobs at `86b7b25` as at `33a6192` (checked by the generator, CONFIRMED 2026-12-03). Re-check at the tag commit.
5. **Outbound behavior new over v1.1.35 (the hard-line lane):** Jarvis may send email to CJ's OWN Gmail address without a click: an agent holding a `send_to_me` grant CJ gives (none does), and inbox-watcher's important-mail notice email (behind the "Auto-send to me" switch, default ON, at most 5 per run). Nothing else: no other recipient, no new delete, spend or service; the SMTP alert channel is unchanged.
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
| 7 | Tools clone with a v1.1.36 preflight | Builder |
| 8 | Dry run, target, rollback target, **mandatory backup and test restore**, recovery key | CJ authorizes; builder runs; CJ for key |
| 9 | Signed request, playbooks signed | CJ |
| 10 | Final check, then Apply | CJ |
| 11 | Post-release verification | CJ authorizes; builder runs |
| 12 | Handoff, RESUME, RELEASES | Builder |

## Step 1: freeze and the Full suite (done)

Done before this runbook (CONFIRMED, build handoff `50_HANDOFF/HANDOFF_20261203_v1136_build.md`): ONE Full suite on a fresh clone of `f22fe65` (the re-pinned v1.1.36 code; nothing in `20_SRC`, `30_SCRIPTS` or `40_TESTS` changed after it), Normal priority, recorder on: `Ran 2875`, `OK (skipped=17)`, exit 0, Edge on the Quadro RTX 5000 (D3D11, fallback=no) (`70_LOGS/v1136_full_clean.txt` + `.stderr`, log SHA-256 `E84BF739836F87C660C3CCF47529138F9F284D857DA3A39E8E688B5AD0BEF74B`; recorder 0/192 healthz missed, heartbeat max 15.0 s, peak CPU 49.7 %).

- `<TESTS_N>` = **2875**, the release's discovered count at the audited commit; nothing in `40_TESTS` changes after it.
- D4 compares its `Ran N` with the tag's `Tests: N` exactly (`jarvis-deploy-lib.ps1:119`, CONFIRMED by code read), so a wrong count stops D4 before install.
- **Stop:** any later change in `20_SRC`, `30_SCRIPTS` or `40_TESTS`.


## Step 2: audit

Done: a fresh Codex run audited `86b7b25` from the build handoff and wrote `<AUDIT_FILE>` (`60_AUDIT/AUDIT_20261203_v1136_r1.md`, READY, 1 LOW). The parser in `30_SCRIPTS/jarvis_release.py` needs:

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
git tag -a v1.1.36 $c `
  -m "JARVIS v1.1.36" `
  -m "<one-paragraph summary: D153 auto-send step 1 (own address only, migration 49). Known defects accepted by CJ: list them.>" `
  -m "Clean-copy regression: <TESTS_N> run, <skipped> skipped, no failures or errors." `
  -m "Audit: <AUDIT_FILE>" `
  -m "Tests: <TESTS_N>"
git cat-file -t v1.1.36
git cat-file -p v1.1.36
python -I -B $tool qualify --repo $repo --tag v1.1.36
git push origin refs/tags/v1.1.36
```

(`$tool` and `$repo` come from step 7. Run the tag block only after the step 7 tools clone exists, or use the T: copy of `jarvis_release.py` for `qualify` as v1.1.28 did; say which in the log.) **Expected:** rev-parse prints the SHA; merge-base exit 0; diff prints nothing; cat-file exit 0 and `tag`; `qualify` prints one JSON line; push reports `[new tag]`.

- **Who:** CJ authorizes; the release owner runs it.
- **Stop:** any other result. If `qualify` refuses, do not push. Never `--force`. A wrong unpushed tag goes to CJ.
- **Send back:** the console output and `git rev-parse v1.1.36` (`<TAG_OBJECT>`).

## Step 5: remote qualification

```powershell
python -I -B $tool qualify --repo $repo --tag v1.1.36 --remote-check
$LASTEXITCODE
```

**Expected:** exit 0 and one JSON line with the tag, `<TAG_COMMIT>`, `<SOURCE_SHA>`, `<AUDIT_FILE>` and `<TESTS_N>`. **Stop:** any `REFUSED:` line. Save as `70_LOGS/v1136_qualify_remote.txt`.

## Step 6: identity

```powershell
git rev-parse v1.1.36 "v1.1.36^{commit}" "v1.1.36^{tree}"
$r = Join-Path $env:TEMP ('jx-v1136-id-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
New-Item -ItemType Directory $r | Out-Null
python -I -B $tool stage --repo $repo --tag v1.1.36 --root $r
python -I -B $tool verify --dir "$r\releases\.staging-v1.1.36"
(Get-FileHash "$r\releases\.staging-v1.1.36\MANIFEST.json" -Algorithm SHA256).Hash
Get-ChildItem $r -Recurse -Force -Attributes ReparsePoint | Select-Object FullName
```

**Expected:** `STAGED`, `VERIFIED`, the hash (`<MANIFEST_SHA256>`), empty reparse list. Read the file count and the service pins from the staged `registry.json` and record them. **Do not delete the folder until the values are saved**; delete only if the reparse list is empty, otherwise report. Save as `70_LOGS/v1136_identity.txt`.

## Step 7: tools clone and preflight

**Prerequisite:** `10_DOCS/RECOVERY_TOOLS_PREFLIGHT_v1136.ps1` and `10_DOCS/RELEASE_v1136_STEP10.ps1`, written 2026-12-03 from the v1135 files: trees `30_SCRIPTS` = `7126c84a62aa540af52bcf963169cc9c5c05870c` (unchanged), `20_SRC` = `fcf02459b64bd3fd55af33459ad92bc9565417e3` at `86b7b25ff4d597bb0f846c7c3504b93fb54e9c6b` (CONFIRMED by `git rev-parse`). Tools pin: `86b7b25` until the tag, then one docs-only re-pin to the tag commit `<TAG_COMMIT>`. The preflight is run from `$repo`, never from `$clone`, in every `-Mode Check`.

Run the launch check (P-08 step 0: a Windows PowerShell window with PowerShell 7 module paths first cannot find `Get-FileHash`), then:

```powershell
$repo = 'T:\010_AITOOLS\JARVIS-ENGINE'
$pin  = '28ceec4a43db732640d10f0ddfc99dc290ccc27c'   # the tag commit, <TAG_COMMIT> (re-pin a54c624)
(Get-Volume -DriveLetter T).FileSystemLabel
git -C $repo hash-object 10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1136.ps1
$out = powershell -NoProfile -ExecutionPolicy Bypass -File "$repo\10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1136.ps1" -Mode Clone -Commit $pin
$out; $LASTEXITCODE
$base = @($out)[-1]; $clone = "$base\repo"; $tool = "$clone\30_SCRIPTS\jarvis_release.py"; $post = "$clone\10_DOCS\P03_POST_CHECKS.py"
```

**Expected:** the label `AITOOLS`, the pinned blob, the folder as the last line, exit 0. **Stop:** any `PREFLIGHT STOP:` or other exit. Before steps 8 and 10, clear and scan T: with `10_DOCS/RECOVERY_CLEAR_T_CACHES.ps1` then `-Mode ScanT`; re-read its pinned blob at the final source SHA (UNVERIFIED that it is unchanged).

`INSTALLED_STATE_CHECK_1-6.py` and `P03_POST_CHECKS.py` are unchanged since `7c425c0` (CONFIRMED: blobs at `86b7b25` equal `33a6192`'s, checked by the generator, 2026-12-03); they ran at v1.1.35's step 11 with live 48, backup 47 (here: live 49, backup 48).

## Step 8: dry run, target, rollback target, backup, key

**8a. Dry run.** Clear and scan first. Dry run is the default.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.1.36 *> T:\010_AITOOLS\JARVIS-ENGINE\70_LOGS\v1136_dry_run.txt
$LASTEXITCODE
```

**Never add `-Apply` here.** **Expected:** `[OK]` preflight lines, `v1.1.36 qualifies (Tests: <TESTS_N>; <AUDIT_FILE>)`, `Found: current release <ROLLBACK_TARGET>`, an upgrade plan, `DRY RUN: nothing was changed`. **Stop:** exit 1 or 2, any `[STOP]`, `STOPPED:` or `INSTALL REFUSED:`, or a current release that is not what step 8b records.

**8b. Target and rollback target (live read, decides the rollback target).** Under D153 the builder runs the reads read-only (they read `C:\Jarvis`). Record `nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv`, `ollama ps` / `ollama list` (names and digests), and OLLAMA_NUM_PARALLEL / OLLAMA_KEEP_ALIVE (expected 1 and 24h, recorded, not changed) in `70_LOGS/v1136_step8b_gpu.txt`. Also record that `C:\Jarvis\releases\.staging-v1.1.23`, `.staging-v1.1.29` and `C:\Jarvis\releases\v1.1.36` exist or not (the first two are left untouched unless `.staging-v1.1.29` blocks the dry run, then D153's move applies; the third must be absent).

```powershell
python -I -B $tool current --root C:\Jarvis
python -I -B $tool previous --root C:\Jarvis
python -I -B $tool verify --dir C:\Jarvis\current
Get-Content C:\Jarvis\current\RELEASE.json -Raw
(Get-FileHash C:\Jarvis\current\MANIFEST.json -Algorithm SHA256).Hash
Get-Content C:\Jarvis\releases\history.json -Raw
python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py" > 70_LOGS\v1136_preinstall_state.txt 2>&1
python -I -B $post >> 70_LOGS\v1136_preinstall_state.txt 2>&1
python -I -B $tool schema --file C:\Jarvis\home\data\jarvis.db
```

**Expected:** `current` prints the tag the dry run found. `<ROLLBACK_TARGET>` is **the tag and commit in `RELEASE.json` as read here**, and goes into the request from this read, not from this document. Today's expectation is `v1.1.28` / `33a619218549e0d5a158e28527967676f5a4c8c5`; if the read says anything else, **stop and tell CJ** before going on. `verify` prints `VERIFIED`; `schema` prints `ok <installed schema>` (expected `ok 48`). Record the target's manifest SHA-256. **Stop:** any mismatch between `current`, `RELEASE.json` and the dry run, or an unexplained `"current"` field (check item 7).

**8c. MANDATORY: take the backup, then prove it restores.** No install without both parts.

1. **Make a fresh encrypted backup now**, after the last change to live data you care about, with Jarvis running normally: CJ runs `C:\Jarvis\bin\jarvis.cmd backup-now` (`jarvis backup-now`, "one encrypted backup now (D30), exactly as the nightly job does"; invocation UNVERIFIED for this release). It writes `C:\JarvisBackup\jarvis-backup-<date>-<time>.jvbk`. Confirm the new file's name and time:

```powershell
Get-ChildItem C:\JarvisBackup -Filter 'jarvis-backup-*.jvbk' | Sort-Object Name | Select-Object -Last 3 Name, Length, LastWriteTime
```

2. **Test-restore that exact file into a scratch folder.** CJ runs the BACKUP_TESTRESTORE pattern (it needs the recovery key, so agents never run it):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\10_DOCS\BACKUP_TESTRESTORE_v1136_AUTO.ps1 -File C:\JarvisBackup\<the file from part 1>
```

   It checks the backup's tag before writing anything, decrypts into a new scratch folder, checks every SHA-256 in the bundle, runs `schema` on the database copy, deletes the plain copy, and checks the `.jvbk` is unchanged. It never touches live data. It ends `RESTORE TEST PASSED` (exit 0) or `FAILED` / `REFUSED` (exit 1). Under D153 the builder runs `BACKUP_TESTRESTORE_v1136_AUTO.ps1` (the v1128 AUTO script used at the v1.1.28 install, from the v1.1.22 one audited READY with v1.1.22, with tag, pin and names changed only). Its self-test `BACKUP_TESTRESTORE_v1136_AUTO_SELFTEST.ps1` runs on synthetic backups first.

3. **Expected:** `RESTORE TEST PASSED`, the restored database `ok 48` (equal to step 8b's live read: the backup is taken before the install, so before migration 49), and the same file name as in part 1. **Stop:** anything else. Do not install on an untested backup.

4. The matched `jarvis_<time>_pre-v1.1.36.db` that Apply makes at step D7 is the file a rollback compares and restores (schemas 49 vs 48 differ). It cannot exist yet; step 11 checks it. Its schema must read `ok 48` (taken before v1.1.36 starts).

**8d. Recovery key: CJ only.** Confirm the password-manager entry exists without revealing it. Run `C:\Jarvis\bin\jarvis.cmd doctor` and read `the backup key is stored` and `last good backup`. **Send back only:** entry present yes/no, key stored yes/no, last good backup date. **Stop:** either is no. (The restore test in 8c already proves the key opens the file; this checks the entry is where CJ expects.)

## Step 9: signed request and playbooks

Under D153 there is no manual signature: the request below and the two playbooks (`RECOVERY_PLAYBOOK_P10_ROLLBACK_v1136.md`, `RECOVERY_PLAYBOOK_P11_FAILED_APPLY_v1136.md`) are filled from real reads and their signature lines read "Approved under D153 (CJ via chat 2026-12-03 08:02 EST: D144-D153's terms (D117's) carried to the v1.1.36 install; no manual signature)". `SIGN_v1136.ps1` does not exist and is not needed. P-10 section 0 states what a rollback does for this release (data-restoring expected).

## Step 10: final check, then Apply

Run from CJ's own non-elevated PowerShell on the local PC, in the step 7 window. Run clear and scan, `-Mode Check -Base $base -Commit $pin`, `qualify --remote-check`, `current` (must equal `<ROLLBACK_TARGET>`), `verify` on it, the 8c backup file still present and unchanged, and `Test-Path C:\Jarvis\releases\v1.1.36` (must be False). `10_DOCS/RELEASE_v1136_STEP10.ps1` (written 2026-12-03 from the v1135 script: tag, pins, names, the target v1.1.35 and the migration line changed; every check kept) scripts them; the v1135 script pins the v1.1.35 tag and would refuse. Apply is:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.1.36 -Apply
$LASTEXITCODE
```

Do not add `-ExpeditedLocalInstall`, `-ScopedFullDeferral` or `-FrozenCommit`. **Run it once. Do not run it a second time, whatever it prints.**

**Beside the Apply (D153), two separate processes started just before 10b, stopped after it; neither is part of the installer:** (1) a `healthz` poll of the live dashboard every 30 s to `70_LOGS/v1136_d4_healthz_poll.txt` (status, time, heartbeat age); (2) `python -B 40_TESTS\suite_cpu_recorder.py record --out 70_LOGS\v1136_d4_cpu.csv --src 20_SRC --stop-file <file>` from the T: checkout (10 s rows; read-only on `C:\Jarvis\home\data\jarvis.db`, `mode=ro`). Compare against the build run (`v1136_suite_cpu.csv`: 0/192 healthz missed, beat max 15.0 s, peak CPU 49.7 %) and the v1.1.35 D4 (`v1135_d4_healthz_poll.txt`: 72/72 = 200).

- **Read the lines, not the exit code.** Required: `DEPLOYED v1.1.36`, `INSTALLED: YES`, `STARTED: YES`, `HEALTHY: YES`. Exit codes (from v1.1.28, re-read in the changed `jarvis-install-lib.ps1`): 0 all good; 3 means `HEALTHY` was not YES; 4 means the workflow acceptance is pending or not recorded. Health waits up to 420 s.
- **Acceptance prompt:** the installer asks `enter ACCEPTED: <what you verified>`. CJ types it only after exercising the installed workflow. Blank is allowed and leaves the install healthy but incomplete (exit 4).
- **D4** runs the release's own suite; it must print the same total as `<TESTS_N>` and an `OK` line.
- **Stop:** `DEPLOY FAILED (...)`, `INSTALL REFUSED`, `recovery FAILED`, any line not YES. Keep the output, do not retry. A failed Apply uses up v1.1.36 (the release folder blocks a re-run, and tags never move).
- **Which playbook:** `DEPLOY FAILED` at D6, D7 or D8 -> P-11. Install finished but `HEALTHY: NO` or step 11 fails -> P-10. A D9 failure ran the installer's own automatic recovery; neither playbook applies; report. Anything else: stop, take no pre-approved action, report.
- **After the install, new data starts to pile up.** From the first start, every task, send card and memory row Jarvis writes exists only in the v1.1.36 database. The longer v1.1.36 runs, the more a rollback loses. If CJ is going to roll back, earlier is cheaper.

## Step 11: post-release verification

Read-only, tools clone. Save as `70_LOGS/v1136_postinstall_state.txt`.

```powershell
python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py" > 70_LOGS\v1136_postinstall_state.txt 2>&1
python -I -B $tool current --root C:\Jarvis
python -I -B $tool previous --root C:\Jarvis
python -I -B $tool verify --dir C:\Jarvis\current
python -I -B $tool verify --dir C:\Jarvis\releases\<ROLLBACK_TARGET>
$bk = @(Get-ChildItem C:\Jarvis\backups -Filter 'jarvis_*_pre-v1.1.36.db' | Where-Object { $_.Name -match '^jarvis_.+_pre-v1\.1\.36\.db$' })
$bk.Count
python -I -B $tool schema --file $bk[0].FullName
python -I -B $tool schema --file C:\Jarvis\home\data\jarvis.db
```

| Check | Required |
|---|---|
| `current` | `v1.1.36`; `RELEASE.json` tag, commit `<TAG_COMMIT>`, audited `<SOURCE_SHA>`, tests `<TESTS_N>` |
| Manifest | `VERIFIED`; hash equals `<MANIFEST_SHA256>`; service pins match step 6 |
| `previous` | `<ROLLBACK_TARGET>`; it verifies |
| Schema | live `ok 49` (migration 49); matched backup `ok 48` (the installed schema read at step 8b). |
| Matched backup | exactly one `.db`, its `.manager.zip` beside it |
| 8c backup | the `.jvbk` from step 8c is still present and its file size unchanged |
| Health | `core_start` shows `release=v1.1.36`, task running, `healthz` 200, no failed marks (CJ health-check-after-load rule) |
| Gates | Gmail and Calendar mutation gates still OFF (read from settings, not from this document) |
| `history.json` | exactly one new `switch` entry for `v1.1.36`, plus one `workflow_acceptance` entry when ACCEPTED was typed |
| Private access | enabled flag and port equal the request's recorded values |
| Sends | no email sent by the install or the first run; send cards, if any, are proposals waiting for CJ |
| Spam-filter answer (CJ rule 2026-11-17) | after the spam-filter's first live run, its answer text passes the claims gate: no `Not done:` note on any claim (every labelled/archived/proposed claim backed by the task record) |
| Tree re-verify AFTER the live checks (CJ rule 2026-11-17) | `python -I -B 30_SCRIPTS\jarvis_release.py verify --dir C:\Jarvis\current` prints `VERIFIED`, and a file-level diff of `C:\Jarvis\current\20_SRC` against `MANIFEST.json` shows no extra, missing or changed file (no `.pyc`) |

Under D153, P-10 is pre-authorized only for an unhealthy install or a failed step 11 row; an agent or plan failure in the live checks is not a rollback trigger (acceptance stays pending, a fix plan is written). No ad-hoc fix and no second install.

## Step 11b: v1.1.36 live checks (D153)

Run after step 11 passes, one at a time; check `healthz`, the dashboard and failed marks after each, and save each output
to `70_LOGS/v1136_live_<n>.txt`. No mail text, address, token or body is printed in any log; the only send without CJ's click is ONE email to CJ's own address (check 6); $0 spend.

| # | Check | Pass |
|---|---|---|
| 1-3 | Version, `healthz`, `jarvis doctor` | v1.1.36; 200; "nothing wrong" |
| 4 | Settings unchanged by the install | route facts before = after (Claude caps / Codex cap 0, brain modes, agent models, private access); schedules + grants fingerprint before = after |
| 5 | D153: one live refusal of a different recipient | the installed `self_send.send` with `to` = another address is refused `recipient_not_own` before any Gmail call (GmailAccess.service opened 0 times, profile reads 0); nothing sent, no journal row; action log `auto_send_refused` (`70_LOGS/v1136/v1136_live_send.py refuse`) |
| 6 | D153: ONE real message to CJ's own address, no click | inbox-watcher's important-mail email on its next run with a new notice, or else the installed `self_send.send` (agent `live-check`, `v1136_live_send.py send`): journal row `sent` with the Gmail id and the Message-ID header recorded; action log `auto_sent`; Gmail's Sent holds one message to the own address only |
| 7 | D153: the next inbox-watcher run | done / ok on v1.1.36; its notices' email results (`sent` / `none` / `off` / `refused:<code>`) recorded; no loop (no notice about Jarvis's own auto-sent mail) |
| 8 | D153: dashboard and switch | `/api/send` lists the auto-sends (time, agent, task, subject; no body) and the setting `{"enabled": true, "per_run": 5}` (unchanged by the install); Settings > Gmail shows "Auto-send to me" |
| 9 | D153: schema and journal | live `schema` `ok 49`; `auto_send` holds only the proof rows; no body column |
| 10 | Send cards, spam switch, failed tasks; providers; health | nothing sent; switch unchanged; no new failed task caused by the release; `healthz` 200, no failed marks, tree re-verify `VERIFIED` (no `.pyc`) |


All pass: ACCEPTED for v1.1.36 (D153 terms); the schedules are kept as they are. A real fail: no rollback unless unhealthy, no second Apply; acceptance stays pending and a fix plan is written.

## Step 12: records

Write `50_HANDOFF/HANDOFF_<YYYYMMDD>_v1136_install.md` (changes, evidence, CONFIRMED vs UNVERIFIED, known issues). Update `RESUME.md`, `10_DOCS/RELEASES.md`, commit, push, confirm the push.

---

# CJ release approval request

**Filled 2026-12-03 by the builder from real reads (D153).** Still invalid until CJ confirms the key (step 8d), signs, and step 10 re-checks fresh state. It approves one install of the exact release below, once.

| Field | Value |
|---|---|
| Release class | Full (D92), qualified-tag path |
| Audited commit (final source) | `86b7b25ff4d597bb0f846c7c3504b93fb54e9c6b` |
| Tag, commit, object | `v1.1.36`, `28ceec4a43db732640d10f0ddfc99dc290ccc27c`, `f470568ec56a7e67e199cbe7f3eaaa5c7d37b869` (`70_LOGS/v1136_tag.txt`; local qualify before push and `--remote-check` exit 0) |
| Audit | `60_AUDIT/AUDIT_20261203_v1136_r1.md`, verdict READY, 1 LOW (logged, not fixed) (Audited HEAD `86b7b25ff4d597bb0f846c7c3504b93fb54e9c6b`; a fresh Codex `gpt-6-sol` run under D153 (round 1), committed by Codex as `ebcebde` on the audited HEAD in its local clone, merged unchanged into main by the builder (`253ad26`, no rewrite) and pushed) |
| Suite | ONE Full suite on a fresh clone of `f22fe65` (the re-pinned v1.1.36 code; nothing in `20_SRC`, `30_SCRIPTS` or `40_TESTS` changed after it), Normal priority, recorder on: `Ran 2875`, `OK (skipped=17)`, exit 0, Edge on the Quadro RTX 5000 (D3D11, fallback=no) (`70_LOGS/v1136_full_clean.txt` + `.stderr`, log SHA-256 `E84BF739836F87C660C3CCF47529138F9F284D857DA3A39E8E688B5AD0BEF74B`; recorder 0/192 healthz missed, heartbeat max 15.0 s, peak CPU 49.7 %); `<TESTS_N>` = 2875 |
| Manifest SHA-256 / pins | `CCFCA952228626F23AC53EF3054A8CA0AE95B65A60E7DFFA987050C33DBA9B61`, file count `576` / `registry.json` SHA-256 `4843272A2A93529E46E9BFDD131BD32B8554C398023D446A824F676B1A235BE1` (re-pinned at f22fe65) (`70_LOGS/v1136_identity.txt`) |
| Dry run (step 8a) | exit 0; `v1.1.36 qualifies (Tests: 2875; 60_AUDIT/AUDIT_20261203_v1136_r1.md)`; `Found: current release v1.1.35`; `DRY RUN: nothing was changed` (`70_LOGS/v1136_dry_run.txt`, `v1136_step7_8a.txt`) |
| Target (fresh, step 8b) | `v1.1.35`, `33a619218549e0d5a158e28527967676f5a4c8c5`, schema ok 48, integrity ok, healthz 200, doctor nothing wrong (`70_LOGS/v1136_step8b_reads.txt`, `v1136_preinstall_state.txt`, `v1136_step8d_doctor.txt`); GPU Quadro RTX 5000 15360 MiB, driver 621.24, gpt-oss:20b loaded 100% GPU, NUM_PARALLEL 1 (`v1136_step8b_gpu.txt`); spam-move switch ON for spam-filter (CJ's), schedules + grants fingerprint `a897e410...` (unchanged since before the v1.1.33 install) (`v1136_state_before.txt`); brain mode `claude_first`, Claude cap 100, Codex cap 0 (`v1136_route_facts_before.txt`); Phase 0: CJ's own real send in the journal (`v1136/v1136_phase0_recheck.txt`) |
| Rollback target (fresh, from `C:\Jarvis\current\RELEASE.json`, step 8b) | `v1.1.35` / `33a619218549e0d5a158e28527967676f5a4c8c5` (live read) with `VERIFIED` and manifest SHA-256 `8E201FF5EA65964B26D0FB37898995479748DF0E08DD77AD549B0A15ACBC7536` |
| Schema change | 48 -> 49 (migration 49). A rollback after v1.1.36 started restores the matched pre-install database: `database: restored`, rows written after the install lost, Jarvis paused. Accepted: Approved under D153 (CJ via chat 2026-12-03 08:02 EST: D144-D152's terms (D117's) carried to the v1.1.36 install; no manual signature) |
| Mandatory backup (step 8c) | `.jvbk` file `C:\JarvisBackup\jarvis-backup-20261203-123435.jvbk` (6639112 bytes, SHA-256 `AF35562EB1346BABAB8E0BE9A2E7A153A7C31A3FE35C54BEAA41F4D83BE34B94`), test restore `RESTORE TEST PASSED`: yes (AUTO, self-test 7/7; 585 file hashes match), restored schema `ok 48` (`70_LOGS/v1136_backup_testrestore.txt`, `v1136_backup_testrestore_selftest.txt`, `v1136_backup_now.txt`) |
| Accepted defects and WATCH LIST | Audit `AUDIT_20261203_v1136_r1.md` LOW (not fixed, D144 / D153): the per-run limit's count is read before the journal row is written, so two parallel sends for the SAME task at the limit could both pass (HYPOTHESIS; agent runs are sequential; both would still be own-address only). Build handoff known limitations (logged): the F1 task record keeps a planned `send_to_me` step's arguments (body included) as working state, as for draft bodies; the notice email quotes the incoming sender and subject in its body (fixed subject); the notice email uses the first connected account (one is connected); the own-address check needs the stored connected-account address (missing -> `account_unknown`, fail closed); `read_folders` / `memory_query` set no taint; no daily cap (CJ's choice). Carried: the v1.1.35 LOWs (child limit vs a request in flight; revoke vs an admitted call; Desk citations heading; record-only step ceiling; no separate research-child switch), the v1.1.34 LOWs, earlier LOWs and the 4 legacy live rows. Open WATCH LIST items (RESUME) stay on watch. The CPU recorder and healthz poll are not part of D4. |
| Gmail and Calendar mutation gates | OFF before install, 2026-12-03: not stored settings; `_gmail_mutations_enabled` and `_calendar_mutations_enabled` are only read with a False default and never assigned in `20_SRC` at `28ceec4` (`git grep` at the tag: 0 assignments); must be OFF after |
| Private access (enabled, port) | off, 8766 (live read-only 2026-12-03; not changed by this release) |
| Recovery | P-10 blob `57c0670dc7e8aa47098bed48a9b93b6cc4c9f207` (SHA-256 `5C757008B21436075D8FF57B68D8D703DDDE4B391314EA9229FE177CBF97FA97`), P-11 blob `ce93b099fd722cccd78c522a667b4d45a34ad463` (SHA-256 `832122759A229B76FFC6339153D0E0D97CFA8DEF7116A1747DCA37AE448D8043`); tools preflight blob `d8efe79fde4e2ad4321300b415c05b74e6be8b46`; key present: `jarvis doctor` says the backup key is stored and the 8c AUTO test-restore opened the backup with it (`70_LOGS/v1136_step8d_doctor.txt`); password-manager entry: CJ only, not checked | 
| Expiry | Single use. Void on Apply start, end of the signing day, or any change to the tag, manifest, state above, backup, or either playbook. |

Approved under D153 (CJ via chat 2026-12-03 08:02 EST: D144-D152's terms (D117's) carried to the v1.1.36 install; no manual signature).   Date and time: 2026-12-03 (filled by the builder)   Text approved: request blob d7c35cddd9aecf4666bced09ba45b9b61db051e5, SHA-256 A932F6B8D31C2F4E2CB36045242A60999E54C4B188FAAE89C777BCBFC063ACB2; P-10 blob 57c0670dc7e8aa47098bed48a9b93b6cc4c9f207, SHA-256 5C757008B21436075D8FF57B68D8D703DDDE4B391314EA9229FE177CBF97FA97; P-11 blob ce93b099fd722cccd78c522a667b4d45a34ad463, SHA-256 832122759A229B76FFC6339153D0E0D97CFA8DEF7116A1747DCA37AE448D8043.
