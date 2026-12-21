# v1.1.37 install runbook and approval request

**PREPARED ONLY. Nothing here has been run, and nothing here authorizes a tag or an install.**

Written 2026-12-03 by Claude Code (builder), docs-only, from the v1.1.36 form of this file (`28ceec4`, via `70_LOGS/v1137_make_docs.py`), with the release-specific prose rewritten by `70_LOGS/v1137_playbook_edit.py`. **v1.1.36 is live, healthy and workflow ACCEPTED** (installed and accepted 2026-12-03 under D153, `50_HANDOFF/HANDOFF_20261203_v1136_install.md`). **v1.1.37 = v1.1.36 + the R1 MCP client ONLY (D154): MCP servers CJ registers (stdio, or HTTP on loopback only) whose read-only tools CJ approves and grants become agent tools; send / delete / spend tools stay behind CJ's click; write and run-code tools are refused.** **Migration 50: schema 49 -> 50.** Standing approval: **D154** (CJ via chat 2026-12-03 13:55 EST, "full send it through steps 1 and 2": D144-D153's unattended terms carry; no manual signature; install as D153, so P-10 is pre-authorized only for an unhealthy install or a failed step 11). Release class is **Full** (D92): the qualified-tag path. Do not pass `-ExpeditedLocalInstall`. v1.1.38 (F2 memory) starts only after v1.1.37 is ACCEPTED (D154).

Labels: **CONFIRMED** (seen), **UNVERIFIED** (read in code or docs, not run), **HYPOTHESIS**. Every value written as `⟨FILL AT RELEASE⟩` is not known yet. It is filled from a real read at the step named next to it, never guessed.

## What is different from v1.1.36 (the live release), in plain words

1. **The database changes: schema 49 -> 50** (migration 50 adds the tables `mcp_server`, `mcp_tool` and `mcp_call` with their triggers and indexes, and rebuilds `agent_grant` so its `tool` CHECK allows `mcp`; `git diff 86b7b25 ccca774 -- 20_SRC/jarvis_engine/db.py` shows only that migration, its comment and the `GRANT_TOOLS` line, checked by the generator, CONFIRMED 2026-12-03). So a rollback to v1.1.36 after v1.1.37 started **restores the matched pre-install database** (`database: restored`; everything written after the install leaves; Jarvis comes back paused; P-10 section 0). Roll back early if at all.
2. **Product code (`git diff --name-only 28ceec4 ccca774 -- 20_SRC`):** `mcp_client.py` (new, native, no SDK: initialize -> initialized -> tools/list -> tools/call; no client capabilities; stdio = an absolute existing program, minimal environment, no window, job object, 1 MB message cap; HTTP = literal loopback only, no proxy, no redirects; a timeout on every request, cancel, crash reported), `mcp_registry.py` (new: CJ-only add / remove (a state; rows never deleted) / private-OK / timeout / check tools / approve / grant / revoke; tools pinned by digest, a changed listing blocks the tool until CJ approves it again; kind from name, title, description and annotations: send / delete / spend -> the ALWAYS_GATED action, write / run-code refused, only `read` tools grantable), `db.py` (migration 50, `GRANT_TOOLS` + `mcp`), `grants.py` (the `mcp` grant: total caps plus per server/tool hour / day caps; an MCP result taints the run like web text AND is private data), `agent_tools.py` (the `mcp` agent tool; sub-agent and delegated runs refused), `permissions.py` (the `mcp` check), `agents.py` (tool help), `registry.json` (8 sha256 re-pins, last at `1f9c53a`); GUI `runtime.py` (`/api/mcp`, CJ's clicks only), `server.py` (the route), `static/index.html` and `static/mcp.js` (new: Settings > "MCP servers"). **No new send, delete or spend path:** an MCP tool whose name, title, description or annotations read as send / delete / spend maps to the ALWAYS_GATED action (refused without CJ's click); write-outside-Jarvis and run-code tools are refused and never approvable; only `read` tools are grantable, default deny, with per server/tool hour / day caps; tool descriptions never reach a model; results are untrusted text AND private data; sub-agent and delegated runs are refused (audit `60_AUDIT/AUDIT_20261203_v1137_r1.md`, READY, 2 LOW).
3. **Tests:** new `test_v1137_mcp.py` and `test_v1137_mcp_gui.py` (test_v1137_mcp (57 test methods) + test_v1137_mcp_gui (12)) with the fake server `fake_mcp_server.py` (in-process, a stdio subprocess and a 127.0.0.1 HTTP port only); on purpose updated `test_engine_db.py` (schema 50), `test_gui_v02.py` (script list), `test_step2_gates.py` and `test_outbound_inventory.py` (the MCP client's two declared sites). D4 runs **2944** tests.
4. **The pre-install database backup is mandatory.** It is taken before the install and it is test-restored, not just present (step 8c). If it cannot be made and checked, there is no install. It is schema 49 (v1.1.36's); v1.1.37 migrates the live database to 50 at its first start.
5. **Full suite.** ONE Full suite on a fresh clone of `1f9c53a` (the re-pinned v1.1.37 code; nothing in `20_SRC`, `30_SCRIPTS` or `40_TESTS` changed after it), Normal priority, recorder on: `Ran 2944`, `OK (skipped=17)`, exit 0, Edge on the Quadro RTX 5000 (ANGLE D3D11, fallback=no); log `70_LOGS/v1137_full_clean.txt` SHA-256 `6206A7F52BE70E77646C373189A952191DDDDB0EDCEB5642F0B205AB59539902` (run 1 on `942b6c2` failed 7 source gates, fixed in `1f9c53a`: `70_LOGS/v1137_run1_full_clean.txt`).
6. **The rollback target is read from the live machine at install time.** The expected answer is v1.1.36, but this document does not decide it. The read does (step 8b).
7. **The install scripts did NOT change after v1.1.28; `30_SCRIPTS` did not change after v1.1.32's audited `8b5da3c`.** `30_SCRIPTS` at `ccca774` is the same tree as at v1.1.36 (`7126c84a62aa540af52bcf963169cc9c5c05870c`), and every install / recovery script has the same blob as at `28ceec4` (checked by the generator, CONFIRMED 2026-12-03). So the v1.1.37 preflight is the v1136 preflight with **only the `20_SRC` tree pin** changed (`20_SRC` = `1409b9ef49563fdb27a624c5d1895701417798c0`).
8. **Beside the Apply (D154):** `40_TESTS/suite_cpu_recorder.py record` runs as a separate process writing `70_LOGS/v1137_d4_cpu.csv`, and `healthz` is polled every 30 s during D4. Neither touches the installer. The install runs unattended (D154); CJ may be using the PC.
9. **Open, CJ's (D154):** MCP servers, their private-OK marks, tool approvals and `mcp` grants (none exist; only CJ adds them, on Settings > "MCP servers"), the "Auto-send to me" switch, the spam-move switch, schedules, grants, the Claude caps, the Codex cap (0), the brain modes and the agents' model settings stay as CJ set them; this install changes none of them.


## Facts and placeholders

| Item | Value | Label |
|---|---|---|
| Proposed version | `v1.1.37` (D154) | CONFIRMED 2026-12-03 |
| Last installed tag | `v1.1.36`, tag commit `28ceec4a43db732640d10f0ddfc99dc290ccc27c`, tag object `f470568ec56a7e67e199cbe7f3eaaa5c7d37b869`, live, healthy and workflow ACCEPTED (D153, `history.json` 2026-12-03). | CONFIRMED 2026-12-03 |
| `<SOURCE_SHA>` (final source) | `ccca774445a4591f46c00e92cae2d3f86ddcdbcb`: `jarvis_release.audit_facts()` on the audit = `('READY', 'ccca774445a4591f46c00e92cae2d3f86ddcdbcb')`, last line `VERDICT: READY` (checked again at the tag, `70_LOGS/v1137_tag.txt`); no change in `20_SRC`, `30_SCRIPTS` or `40_TESTS` after it (`git diff --name-only ccca774 HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` empty). | CONFIRMED 2026-12-03 |
| `<AUDIT_FILE>` | `60_AUDIT/AUDIT_20261203_v1137_r1.md` (Codex `gpt-6-sol`, effort medium, a fresh run builder-launched under D154 with `--sandbox workspace-write`; Codex committed it in its own local clone as `92e9ea7` on the audited HEAD; the builder fast-forwarded main to that commit unchanged and pushed it; blob `ee46e481d30230fb82497d77d1db9f6a9ad76058`), verdict READY (round 1), 2 LOW (an HTTP error after a dispatched tools/call is not counted against the per-tool caps; the MCP page does not show outputSchema / annotations that the approval digest pins; logged, not fixed) | CONFIRMED 2026-12-03 |
| `<TESTS_N>`, `<FULL_RESULT>` | `2944` (the release's discovered count at `ccca774`); Full result: ONE Full suite on a fresh clone of `1f9c53a` (the re-pinned v1.1.37 code; nothing in `20_SRC`, `30_SCRIPTS` or `40_TESTS` changed after it), Normal priority, recorder on: `Ran 2944`, `OK (skipped=17)`, exit 0, Edge on the Quadro RTX 5000 (ANGLE D3D11, fallback=no); log `70_LOGS/v1137_full_clean.txt` SHA-256 `6206A7F52BE70E77646C373189A952191DDDDB0EDCEB5642F0B205AB59539902` (run 1 on `942b6c2` failed 7 source gates, fixed in `1f9c53a`: `70_LOGS/v1137_run1_full_clean.txt`). | CONFIRMED |
| `<TAG_COMMIT>`, `<TAG_OBJECT>`, `<MANIFEST_SHA256>` | `78c1806123d66feb9ae584829149f7165c533625`, `8950dd034be339012e2725bd71550424dcfb28b1`, `07E530C5DAF08F9E25E04C9719689C9D509BEC6E0642C596B9AE07C08F90000C` (`70_LOGS/v1137_tag.txt`, `v1137_identity.txt`) | CONFIRMED 2026-12-03 |
| `<ROLLBACK_TARGET>` | Whatever `C:\Jarvis\current\RELEASE.json` says is installed **at install time**. Expected: `v1.1.36` / `28ceec4a43db732640d10f0ddfc99dc290ccc27c`. **Verified at step 8b; the live read wins over this table.** | UNVERIFIED |
| Schema | Installed is expected to be **49** (read at step 8b). The candidate is **50** (migration 50, item 1): after the install the live schema reads `ok 50` and the matched pre-install backup `ok 49`. | UNVERIFIED until step 8b and step 11 |
| Gmail and Calendar mutation gates | OFF. Install must not change them. | Check at step 12 |
| Service pins | Read from the staged `registry.json` at step 6. `registry.json` changed in v1.1.37 (8 sha256 values re-pinned, last at `1f9c53a`), so the values differ from v1.1.36's `4843272A...5BE1`; the read decides. | Step 6 |
| Staging folders | `C:\Jarvis\releases\.staging-v1.1.23`, `.staging-v1.1.29` and their `scratch\u4-*` folders are left untouched. The v1.1.37 Apply stages to `.staging-v1.1.37`. | Step 8b |

## Pre-install check items (carry into step 8; do not explain away)

1. **Migration 50 means a data-restoring rollback.** Rollback to `<ROLLBACK_TARGET>` after v1.1.37 has started restores the matched pre-install database (`database: restored`): rows written after the install (MCP servers, tool approvals, `mcp` grants and the MCP call journal included) leave the live system and Jarvis comes back paused (P-10 section 0). A `database: unchanged` result is unexpected: stop and report. Under D154, P-10 is pre-authorized only for an unhealthy install or a failed step 11.
2. **Which backup does a rollback use?** The matched `jarvis_<time>_pre-v1.1.37.db` (+ `.manager.zip`) that Apply makes at step D7 (it stops Jarvis first, so it is consistent): `Invoke-JarvisDbRestoreIfNeeded` compares it and, with live 50 and backup 49, restores it. The encrypted `.jvbk` from step 8c is the independent second copy, proven restorable (schema 49). Both are needed; neither replaces the other.
3. **The install scripts did not change since v1.1.28 and `30_SCRIPTS` not since v1.1.32; the `20_SRC` tree did** (item 7), so the v1.1.37 recovery-tools preflight carries one new tree pin and the same blob pins. `RECOVERY_TOOLS_PREFLIGHT_v1137.ps1`, `RELEASE_v1137_STEP10.ps1` (tag, pins, names, the target v1.1.36 and the migration line changed) and `BACKUP_TESTRESTORE_v1137_AUTO.ps1` were written 2026-12-03 under D154 (`70_LOGS/v1137_make_docs.py`). Check: `git diff --no-index` of each against its v1136 file at `28ceec4` shows only those lines.
4. **Rollback tools unchanged.** `30_SCRIPTS/rollback-jarvis.ps1`, `jarvis-deploy-lib.ps1`, `jarvis_release.py` and `manager-recovery.py` have the same blobs at `ccca774` as at `28ceec4` (checked by the generator, CONFIRMED 2026-12-03). Re-check at the tag commit.
5. **Outbound behavior new over v1.1.36:** the MCP client's two declared sites (`10_DOCS/OUTBOUND_INVENTORY.md`, the source gates): starting a CJ-registered stdio server program (absolute path, minimal environment, job object) and HTTP to a CJ-registered literal-loopback server (no proxy, no redirects). A server CJ registers runs as his own program with his rights and may itself reach the network; CJ's per-tool approval is the control. At install no server is registered and no agent holds an `mcp` grant. No new send, delete or spend path (those MCP tools stay behind CJ's click); the own-address auto-send path and the SMTP alert channel are unchanged.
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
| 7 | Tools clone with a v1.1.37 preflight | Builder |
| 8 | Dry run, target, rollback target, **mandatory backup and test restore**, recovery key | CJ authorizes; builder runs; CJ for key |
| 9 | Signed request, playbooks signed | CJ |
| 10 | Final check, then Apply | CJ |
| 11 | Post-release verification | CJ authorizes; builder runs |
| 12 | Handoff, RESUME, RELEASES | Builder |

## Step 1: freeze and the Full suite (done)

Done before this runbook (CONFIRMED, build handoff `50_HANDOFF/HANDOFF_20261203_v1137_build.md`): ONE Full suite on a fresh clone of `1f9c53a` (the re-pinned v1.1.37 code; nothing in `20_SRC`, `30_SCRIPTS` or `40_TESTS` changed after it), Normal priority, recorder on: `Ran 2944`, `OK (skipped=17)`, exit 0, Edge on the Quadro RTX 5000 (ANGLE D3D11, fallback=no); log `70_LOGS/v1137_full_clean.txt` SHA-256 `6206A7F52BE70E77646C373189A952191DDDDB0EDCEB5642F0B205AB59539902` (run 1 on `942b6c2` failed 7 source gates, fixed in `1f9c53a`: `70_LOGS/v1137_run1_full_clean.txt`).

- `<TESTS_N>` = **2944**, the release's discovered count at the audited commit; nothing in `40_TESTS` changes after it.
- D4 compares its `Ran N` with the tag's `Tests: N` exactly (`jarvis-deploy-lib.ps1:119`, CONFIRMED by code read), so a wrong count stops D4 before install.
- **Stop:** any later change in `20_SRC`, `30_SCRIPTS` or `40_TESTS`.


## Step 2: audit

Done: a fresh Codex run audited `ccca774` from the build handoff and wrote `<AUDIT_FILE>` (`60_AUDIT/AUDIT_20261203_v1137_r1.md`, READY, 2 LOW). The parser in `30_SCRIPTS/jarvis_release.py` needs:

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
git tag -a v1.1.37 $c `
  -m "JARVIS v1.1.37" `
  -m "<one-paragraph summary: D154 R1 MCP client (CJ-registered servers, read-only tools CJ grants; migration 50). Known defects accepted by CJ: list them.>" `
  -m "Clean-copy regression: <TESTS_N> run, <skipped> skipped, no failures or errors." `
  -m "Audit: <AUDIT_FILE>" `
  -m "Tests: <TESTS_N>"
git cat-file -t v1.1.37
git cat-file -p v1.1.37
python -I -B $tool qualify --repo $repo --tag v1.1.37
git push origin refs/tags/v1.1.37
```

(`$tool` and `$repo` come from step 7. Run the tag block only after the step 7 tools clone exists, or use the T: copy of `jarvis_release.py` for `qualify` as v1.1.28 did; say which in the log.) **Expected:** rev-parse prints the SHA; merge-base exit 0; diff prints nothing; cat-file exit 0 and `tag`; `qualify` prints one JSON line; push reports `[new tag]`.

- **Who:** CJ authorizes; the release owner runs it.
- **Stop:** any other result. If `qualify` refuses, do not push. Never `--force`. A wrong unpushed tag goes to CJ.
- **Send back:** the console output and `git rev-parse v1.1.37` (`<TAG_OBJECT>`).

## Step 5: remote qualification

```powershell
python -I -B $tool qualify --repo $repo --tag v1.1.37 --remote-check
$LASTEXITCODE
```

**Expected:** exit 0 and one JSON line with the tag, `<TAG_COMMIT>`, `<SOURCE_SHA>`, `<AUDIT_FILE>` and `<TESTS_N>`. **Stop:** any `REFUSED:` line. Save as `70_LOGS/v1137_qualify_remote.txt`.

## Step 6: identity

```powershell
git rev-parse v1.1.37 "v1.1.37^{commit}" "v1.1.37^{tree}"
$r = Join-Path $env:TEMP ('jx-v1137-id-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
New-Item -ItemType Directory $r | Out-Null
python -I -B $tool stage --repo $repo --tag v1.1.37 --root $r
python -I -B $tool verify --dir "$r\releases\.staging-v1.1.37"
(Get-FileHash "$r\releases\.staging-v1.1.37\MANIFEST.json" -Algorithm SHA256).Hash
Get-ChildItem $r -Recurse -Force -Attributes ReparsePoint | Select-Object FullName
```

**Expected:** `STAGED`, `VERIFIED`, the hash (`<MANIFEST_SHA256>`), empty reparse list. Read the file count and the service pins from the staged `registry.json` and record them. **Do not delete the folder until the values are saved**; delete only if the reparse list is empty, otherwise report. Save as `70_LOGS/v1137_identity.txt`.

## Step 7: tools clone and preflight

**Prerequisite:** `10_DOCS/RECOVERY_TOOLS_PREFLIGHT_v1137.ps1` and `10_DOCS/RELEASE_v1137_STEP10.ps1`, written 2026-12-03 from the v1136 files: trees `30_SCRIPTS` = `7126c84a62aa540af52bcf963169cc9c5c05870c` (unchanged), `20_SRC` = `1409b9ef49563fdb27a624c5d1895701417798c0` at `ccca774445a4591f46c00e92cae2d3f86ddcdbcb` (CONFIRMED by `git rev-parse`, printed by `v1137_make_docs.py`). Tools pin: `ccca774` until the tag, then one docs-only re-pin to the tag commit `<TAG_COMMIT>`. The preflight is run from `$repo`, never from `$clone`, in every `-Mode Check`.

Run the launch check (P-08 step 0: a Windows PowerShell window with PowerShell 7 module paths first cannot find `Get-FileHash`), then:

```powershell
$repo = 'T:\010_AITOOLS\JARVIS-ENGINE'
$pin  = '78c1806123d66feb9ae584829149f7165c533625'   # the tag commit, <TAG_COMMIT> (re-pin 14faf60)
(Get-Volume -DriveLetter T).FileSystemLabel
git -C $repo hash-object 10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1137.ps1
$out = powershell -NoProfile -ExecutionPolicy Bypass -File "$repo\10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1137.ps1" -Mode Clone -Commit $pin
$out; $LASTEXITCODE
$base = @($out)[-1]; $clone = "$base\repo"; $tool = "$clone\30_SCRIPTS\jarvis_release.py"; $post = "$clone\10_DOCS\P03_POST_CHECKS.py"
```

**Expected:** the label `AITOOLS`, the pinned blob, the folder as the last line, exit 0. **Stop:** any `PREFLIGHT STOP:` or other exit. Before steps 8 and 10, clear and scan T: with `10_DOCS/RECOVERY_CLEAR_T_CACHES.ps1` then `-Mode ScanT`; re-read its pinned blob at the final source SHA (UNVERIFIED that it is unchanged).

`INSTALLED_STATE_CHECK_1-6.py` and `P03_POST_CHECKS.py` are unchanged since `7c425c0` (CONFIRMED: blobs at `ccca774` equal `28ceec4`'s, checked by the generator, 2026-12-03); they ran at v1.1.36's step 11 with live 49, backup 48 (here: live 50, backup 49).

## Step 8: dry run, target, rollback target, backup, key

**8a. Dry run.** Clear and scan first. Dry run is the default.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.1.37 *> T:\010_AITOOLS\JARVIS-ENGINE\70_LOGS\v1137_dry_run.txt
$LASTEXITCODE
```

**Never add `-Apply` here.** **Expected:** `[OK]` preflight lines, `v1.1.37 qualifies (Tests: <TESTS_N>; <AUDIT_FILE>)`, `Found: current release <ROLLBACK_TARGET>`, an upgrade plan, `DRY RUN: nothing was changed`. **Stop:** exit 1 or 2, any `[STOP]`, `STOPPED:` or `INSTALL REFUSED:`, or a current release that is not what step 8b records.

**8b. Target and rollback target (live read, decides the rollback target).** Under D154 the builder runs the reads read-only (they read `C:\Jarvis`). Record `nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv`, `ollama ps` / `ollama list` (names and digests), and OLLAMA_NUM_PARALLEL / OLLAMA_KEEP_ALIVE (expected 1 and 24h, recorded, not changed) in `70_LOGS/v1137_step8b_gpu.txt`. Also record that `C:\Jarvis\releases\.staging-v1.1.23`, `.staging-v1.1.29` and `C:\Jarvis\releases\v1.1.37` exist or not (the first two are left untouched unless `.staging-v1.1.29` blocks the dry run, then D154's move applies; the third must be absent).

```powershell
python -I -B $tool current --root C:\Jarvis
python -I -B $tool previous --root C:\Jarvis
python -I -B $tool verify --dir C:\Jarvis\current
Get-Content C:\Jarvis\current\RELEASE.json -Raw
(Get-FileHash C:\Jarvis\current\MANIFEST.json -Algorithm SHA256).Hash
Get-Content C:\Jarvis\releases\history.json -Raw
python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py" > 70_LOGS\v1137_preinstall_state.txt 2>&1
python -I -B $post >> 70_LOGS\v1137_preinstall_state.txt 2>&1
python -I -B $tool schema --file C:\Jarvis\home\data\jarvis.db
```

**Expected:** `current` prints the tag the dry run found. `<ROLLBACK_TARGET>` is **the tag and commit in `RELEASE.json` as read here**, and goes into the request from this read, not from this document. Today's expectation is `v1.1.36` / `28ceec4a43db732640d10f0ddfc99dc290ccc27c`; if the read says anything else, **stop and tell CJ** before going on. `verify` prints `VERIFIED`; `schema` prints `ok <installed schema>` (expected `ok 49`). Record the target's manifest SHA-256. **Stop:** any mismatch between `current`, `RELEASE.json` and the dry run, or an unexplained `"current"` field (check item 7).

**8c. MANDATORY: take the backup, then prove it restores.** No install without both parts.

1. **Make a fresh encrypted backup now**, after the last change to live data you care about, with Jarvis running normally: CJ runs `C:\Jarvis\bin\jarvis.cmd backup-now` (`jarvis backup-now`, "one encrypted backup now (D30), exactly as the nightly job does"; invocation UNVERIFIED for this release). It writes `C:\JarvisBackup\jarvis-backup-<date>-<time>.jvbk`. Confirm the new file's name and time:

```powershell
Get-ChildItem C:\JarvisBackup -Filter 'jarvis-backup-*.jvbk' | Sort-Object Name | Select-Object -Last 3 Name, Length, LastWriteTime
```

2. **Test-restore that exact file into a scratch folder.** CJ runs the BACKUP_TESTRESTORE pattern (it needs the recovery key, so agents never run it):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\10_DOCS\BACKUP_TESTRESTORE_v1137_AUTO.ps1 -File C:\JarvisBackup\<the file from part 1>
```

   It checks the backup's tag before writing anything, decrypts into a new scratch folder, checks every SHA-256 in the bundle, runs `schema` on the database copy, deletes the plain copy, and checks the `.jvbk` is unchanged. It never touches live data. It ends `RESTORE TEST PASSED` (exit 0) or `FAILED` / `REFUSED` (exit 1). Under D154 the builder runs `BACKUP_TESTRESTORE_v1137_AUTO.ps1` (the v1128 AUTO script used at the v1.1.28 install, from the v1.1.22 one audited READY with v1.1.22, with tag, pin and names changed only). Its self-test `BACKUP_TESTRESTORE_v1137_AUTO_SELFTEST.ps1` runs on synthetic backups first.

3. **Expected:** `RESTORE TEST PASSED`, the restored database `ok 49` (equal to step 8b's live read: the backup is taken before the install, so before migration 50), and the same file name as in part 1. **Stop:** anything else. Do not install on an untested backup.

4. The matched `jarvis_<time>_pre-v1.1.37.db` that Apply makes at step D7 is the file a rollback compares and restores (schemas 50 vs 49 differ). It cannot exist yet; step 11 checks it. Its schema must read `ok 49` (taken before v1.1.37 starts).

**8d. Recovery key: CJ only.** Confirm the password-manager entry exists without revealing it. Run `C:\Jarvis\bin\jarvis.cmd doctor` and read `the backup key is stored` and `last good backup`. **Send back only:** entry present yes/no, key stored yes/no, last good backup date. **Stop:** either is no. (The restore test in 8c already proves the key opens the file; this checks the entry is where CJ expects.)

## Step 9: signed request and playbooks

Under D154 there is no manual signature: the request below and the two playbooks (`RECOVERY_PLAYBOOK_P10_ROLLBACK_v1137.md`, `RECOVERY_PLAYBOOK_P11_FAILED_APPLY_v1137.md`) are filled from real reads and their signature lines read "Approved under D154 (CJ via chat 2026-12-03 13:55 EST: D144-D153's terms (D117's) carried to the v1.1.37 install; no manual signature)". `SIGN_v1137.ps1` does not exist and is not needed. P-10 section 0 states what a rollback does for this release (data-restoring expected).

## Step 10: final check, then Apply

Run from CJ's own non-elevated PowerShell on the local PC, in the step 7 window. Run clear and scan, `-Mode Check -Base $base -Commit $pin`, `qualify --remote-check`, `current` (must equal `<ROLLBACK_TARGET>`), `verify` on it, the 8c backup file still present and unchanged, and `Test-Path C:\Jarvis\releases\v1.1.37` (must be False). `10_DOCS/RELEASE_v1137_STEP10.ps1` (written 2026-12-03 from the v1136 script: tag, pins, names, the target v1.1.36 and the migration line changed; every check kept) scripts them; the v1136 script pins the v1.1.36 tag and would refuse. Apply is:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.1.37 -Apply
$LASTEXITCODE
```

Do not add `-ExpeditedLocalInstall`, `-ScopedFullDeferral` or `-FrozenCommit`. **Run it once. Do not run it a second time, whatever it prints.**

**Beside the Apply (D154), two separate processes started just before 10b, stopped after it; neither is part of the installer:** (1) a `healthz` poll of the live dashboard every 30 s to `70_LOGS/v1137_d4_healthz_poll.txt` (status, time, heartbeat age); (2) `python -B 40_TESTS\suite_cpu_recorder.py record --out 70_LOGS\v1137_d4_cpu.csv --src 20_SRC --stop-file <file>` from the T: checkout (10 s rows; read-only on `C:\Jarvis\home\data\jarvis.db`, `mode=ro`). Compare against the build run (`v1137_suite_cpu.csv`: recorder 0/258 healthz missed, worst heartbeat 14.8 s, peak CPU 33.4 % (`70_LOGS/v1137_suite_cpu.csv`, `v1137_suite_cpu_summary.txt`)) and the v1.1.36 D4 (`v1136_d4_healthz_poll.txt`: 74/75 = 200; the one miss is inside the switch).

- **Read the lines, not the exit code.** Required: `DEPLOYED v1.1.37`, `INSTALLED: YES`, `STARTED: YES`, `HEALTHY: YES`. Exit codes (from v1.1.28, re-read in the changed `jarvis-install-lib.ps1`): 0 all good; 3 means `HEALTHY` was not YES; 4 means the workflow acceptance is pending or not recorded. Health waits up to 420 s.
- **Acceptance prompt:** the installer asks `enter ACCEPTED: <what you verified>`. CJ types it only after exercising the installed workflow. Blank is allowed and leaves the install healthy but incomplete (exit 4).
- **D4** runs the release's own suite; it must print the same total as `<TESTS_N>` and an `OK` line.
- **Stop:** `DEPLOY FAILED (...)`, `INSTALL REFUSED`, `recovery FAILED`, any line not YES. Keep the output, do not retry. A failed Apply uses up v1.1.37 (the release folder blocks a re-run, and tags never move).
- **Which playbook:** `DEPLOY FAILED` at D6, D7 or D8 -> P-11. Install finished but `HEALTHY: NO` or step 11 fails -> P-10. A D9 failure ran the installer's own automatic recovery; neither playbook applies; report. Anything else: stop, take no pre-approved action, report.
- **After the install, new data starts to pile up.** From the first start, every task, send card and memory row Jarvis writes exists only in the v1.1.37 database. The longer v1.1.37 runs, the more a rollback loses. If CJ is going to roll back, earlier is cheaper.

## Step 11: post-release verification

Read-only, tools clone. Save as `70_LOGS/v1137_postinstall_state.txt`.

```powershell
python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py" > 70_LOGS\v1137_postinstall_state.txt 2>&1
python -I -B $tool current --root C:\Jarvis
python -I -B $tool previous --root C:\Jarvis
python -I -B $tool verify --dir C:\Jarvis\current
python -I -B $tool verify --dir C:\Jarvis\releases\<ROLLBACK_TARGET>
$bk = @(Get-ChildItem C:\Jarvis\backups -Filter 'jarvis_*_pre-v1.1.37.db' | Where-Object { $_.Name -match '^jarvis_.+_pre-v1\.1\.37\.db$' })
$bk.Count
python -I -B $tool schema --file $bk[0].FullName
python -I -B $tool schema --file C:\Jarvis\home\data\jarvis.db
```

| Check | Required |
|---|---|
| `current` | `v1.1.37`; `RELEASE.json` tag, commit `<TAG_COMMIT>`, audited `<SOURCE_SHA>`, tests `<TESTS_N>` |
| Manifest | `VERIFIED`; hash equals `<MANIFEST_SHA256>`; service pins match step 6 |
| `previous` | `<ROLLBACK_TARGET>`; it verifies |
| Schema | live `ok 50` (migration 50); matched backup `ok 49` (the installed schema read at step 8b). |
| Matched backup | exactly one `.db`, its `.manager.zip` beside it |
| 8c backup | the `.jvbk` from step 8c is still present and its file size unchanged |
| Health | `core_start` shows `release=v1.1.37`, task running, `healthz` 200, no failed marks (CJ health-check-after-load rule) |
| Gates | Gmail and Calendar mutation gates still OFF (read from settings, not from this document) |
| `history.json` | exactly one new `switch` entry for `v1.1.37`, plus one `workflow_acceptance` entry when ACCEPTED was typed |
| Private access | enabled flag and port equal the request's recorded values |
| Sends | no email sent by the install or the first run; send cards, if any, are proposals waiting for CJ |
| Spam-filter answer (CJ rule 2026-11-17) | after the spam-filter's first live run, its answer text passes the claims gate: no `Not done:` note on any claim (every labelled/archived/proposed claim backed by the task record) |
| Tree re-verify AFTER the live checks (CJ rule 2026-11-17) | `python -I -B 30_SCRIPTS\jarvis_release.py verify --dir C:\Jarvis\current` prints `VERIFIED`, and a file-level diff of `C:\Jarvis\current\20_SRC` against `MANIFEST.json` shows no extra, missing or changed file (no `.pyc`) |

Under D154, P-10 is pre-authorized only for an unhealthy install or a failed step 11 row; an agent or plan failure in the live checks is not a rollback trigger (acceptance stays pending, a fix plan is written). No ad-hoc fix and no second install.

## Step 11b: v1.1.37 live checks (D154)

Run after step 11 passes, one at a time; check `healthz`, the dashboard and failed marks after each, and save each output
to `70_LOGS/v1137_live_<n>.txt`. No mail text, address, token, key, MCP argument or MCP result text is printed in any log, and no `mcp_server.config` value is read; nothing is sent; no MCP server is registered and no `mcp` grant is given on the live engine (the real-server proof runs the installed code on a scratch data root, D149: network off, no live data copied); $0 spend.

| # | Check | Pass |
|---|---|---|
| 1-3 | Version, `healthz`, `jarvis doctor` | v1.1.37; 200; "nothing wrong" |
| 4 | Settings unchanged by the install | route facts before = after (Claude caps / Codex cap 0, brain modes, agent models, private access); schedules + grants fingerprint before = after |
| 5 | D154: live refusal of an unregistered server | on the live engine an MCP call to a server name that is not registered is refused (`mcp_unknown_server`) before any process starts or connection opens; nothing written but what the refusal itself records (the builder's live-check script, saved in `70_LOGS/v1137/`) |
| 6 | D154: a real no-install server on a scratch copy of the INSTALLED code | `python -B 70_LOGS\v1137\v1137_realserver_check.py C:\Jarvis\current\20_SRC` (scratch data root, network blocked in the engine process, the builder acting as CJ on the scratch DB only): Jarvis's own local-context MCP lists its tools, ONE read-only call through a test grant is ok (`mcp:stdio`), an ungranted tool is refused (`mcp_not_granted`), an unregistered server is refused (`mcp_unknown_server`); no usable server -> real-server proof UNVERIFIED and options for CJ |
| 7 | D154: the MCP page on the live dashboard | the served `index.html` has Settings > "MCP servers" and `/mcp.js` is served; `GET /api/mcp` (read-only) answers 200 with no server, no `mcp` grant and no call |
| 8 | D154: grants and settings | no agent holds an `mcp` grant (`agent_grant` rows with tool `mcp`: 0); the "Auto-send to me" setting and the schedules + grants fingerprint are as before the install |
| 9 | D154: schema and tables | live `schema` `ok 50`; `mcp_server` and `mcp_tool` hold 0 rows; the `mcp_call` count is read and recorded (counts only); `agent_grant`'s `tool` CHECK lists `mcp` |
| 10 | Send cards, spam switch, failed tasks; providers; health | nothing sent; switch unchanged; no new failed task caused by the release; `healthz` 200, no failed marks, tree re-verify `VERIFIED` (no `.pyc`) |


All pass: ACCEPTED for v1.1.37 (D154 terms); the schedules are kept as they are. A real fail: no rollback unless unhealthy, no second Apply; acceptance stays pending and a fix plan is written.

## Step 12: records

Write `50_HANDOFF/HANDOFF_<YYYYMMDD>_v1137_install.md` (changes, evidence, CONFIRMED vs UNVERIFIED, known issues). Update `RESUME.md`, `10_DOCS/RELEASES.md`, commit, push, confirm the push.

---

# CJ release approval request

**Filled 2026-12-03 by the builder from real reads (D154).** Still invalid until CJ confirms the key (step 8d), signs, and step 10 re-checks fresh state. It approves one install of the exact release below, once.

| Field | Value |
|---|---|
| Release class | Full (D92), qualified-tag path |
| Audited commit (final source) | `ccca774445a4591f46c00e92cae2d3f86ddcdbcb` |
| Tag, commit, object | `v1.1.37`, `78c1806123d66feb9ae584829149f7165c533625`, `8950dd034be339012e2725bd71550424dcfb28b1` (`70_LOGS/v1137_tag.txt`; local qualify before push and `--remote-check` exit 0) |
| Audit | `60_AUDIT/AUDIT_20261203_v1137_r1.md`, verdict READY, 2 LOW (logged, not fixed) (Audited HEAD `ccca774445a4591f46c00e92cae2d3f86ddcdbcb`; fresh Codex `gpt-6-sol` effort medium, builder-launched under D154 with `--sandbox workspace-write`, round 1; Codex committed it in its local clone as `92e9ea7` on the audited HEAD; the builder fast-forwarded main to it unchanged and pushed) |
| Suite | ONE Full suite on a fresh clone of `1f9c53a` (the re-pinned v1.1.37 code; nothing in `20_SRC`, `30_SCRIPTS` or `40_TESTS` changed after it), Normal priority, recorder on: `Ran 2944`, `OK (skipped=17)`, exit 0, Edge on the Quadro RTX 5000 (ANGLE D3D11, fallback=no); log `70_LOGS/v1137_full_clean.txt` SHA-256 `6206A7F52BE70E77646C373189A952191DDDDB0EDCEB5642F0B205AB59539902` (run 1 on `942b6c2` failed 7 source gates, fixed in `1f9c53a`: `70_LOGS/v1137_run1_full_clean.txt`); `<TESTS_N>` = 2944 |
| Manifest SHA-256 / pins | `07E530C5DAF08F9E25E04C9719689C9D509BEC6E0642C596B9AE07C08F90000C`, file count `582` / `registry.json` SHA-256 `86FA70606593EB8CD960830EAD9F027C7E989C400655CEA8749E134B08B6A7AD` (re-pinned at 1f9c53a) (`70_LOGS/v1137_identity.txt`) |
| Dry run (step 8a) | exit 0; `v1.1.37 qualifies (Tests: 2944; 60_AUDIT/AUDIT_20261203_v1137_r1.md)`; `Found: current release v1.1.36`; `DRY RUN: nothing was changed` (`70_LOGS/v1137_dry_run.txt`, `v1137_step7_8a.txt`) |
| Target (fresh, step 8b) | `v1.1.36`, `28ceec4a43db732640d10f0ddfc99dc290ccc27c`, schema ok 49, current v1.1.36 VERIFIED, previous v1.1.35, current manifest CCFCA952...9B61 = the target, schema ok 49, healthz 200, 0 pyc, no v1.1.37 folder or staging (`70_LOGS/v1137_step8b_reads.txt`, `v1137_preinstall_state.txt`, `v1137_step8d_doctor.txt`); GPU Quadro RTX 5000 15360 MiB, driver 621.24, gpt-oss:20b loaded 100% GPU (ollama ps) (`v1137_step8b_gpu.txt`); spam-move switch ON for spam-filter (CJ's), schedules + grants fingerprint `a897e410...` (unchanged since v1.1.36), failed tasks 130, max task id 692 (`v1137_state_before.txt`); brain mode `claude_first`, Claude cap 100, Codex cap 0 (identical to the v1.1.36 after-install read) (`v1137_route_facts_before.txt`) |
| Rollback target (fresh, from `C:\Jarvis\current\RELEASE.json`, step 8b) | `v1.1.36` / `28ceec4a43db732640d10f0ddfc99dc290ccc27c` (live read) with `VERIFIED` and manifest SHA-256 `CCFCA952228626F23AC53EF3054A8CA0AE95B65A60E7DFFA987050C33DBA9B61` |
| Schema change | 49 -> 50 (migration 50). A rollback after v1.1.37 started restores the matched pre-install database: `database: restored`, rows written after the install lost, Jarvis paused. Accepted: Approved under D154 (CJ via chat 2026-12-03 13:55 EST: D144-D153's terms (D117's) carried to the v1.1.37 install; no manual signature) |
| Mandatory backup (step 8c) | `.jvbk` file `C:\JarvisBackup\jarvis-backup-20261203-175125.jvbk` (6779208 bytes, SHA-256 `08359EC09C83B74A8EC887B1DCD7621FAD21B69CE070910577DD1D06C1B0A0F4`), test restore `RESTORE TEST PASSED`: yes (AUTO, self-test 7/7; 600 file hashes match, ok 49; backup unchanged), restored schema `ok 49` (`70_LOGS/v1137_backup_testrestore.txt`, `v1137_backup_testrestore_selftest.txt`, `v1137_backup_now.txt`) |
| Accepted defects and WATCH LIST | Audit `AUDIT_20261203_v1137_r1.md` LOWs (not fixed, D144 / D154): an HTTP error after a dispatched tools/call is recorded as `mcp_http_error`, which the per-tool caps do not count; the MCP page does not show the outputSchema / annotations that the approval digest pins (a change still blocks the tool until CJ re-approves). Build handoff known limitations (logged, not fixed): the job object is assigned just after a stdio server starts (a grandchild spawned in that instant could escape it); `mcp_tool.approved_by` has no DB CHECK (only CJ code paths write it); an agent with many granted MCP tools has its native tool description cut at 1000 characters; a CJ-approved local fetch-type server reads URLs outside web_fetch's domain list (CJ's per-tool approval is the control); a CJ-marked private-OK server may receive private data the run holds (CJ's choice per server); a server CJ approves runs as his own program with his rights; MCP is for agent runs only (not chat tools); the 2026-07-28 MCP mode and remote / OAuth servers are not built; the MCP page was checked by source and tests only before the install. Carried: the v1.1.36 LOW (the per-run auto-send limit vs a parallel same-task send, HYPOTHESIS) and its known limitations (the auto-send journal's Message-ID is Jarvis's header, not the one Gmail assigned; the notice email quotes the incoming sender and subject; first connected account; `account_unknown` if the stored address is missing), the v1.1.35 LOWs, the v1.1.34 LOWs, earlier LOWs and the 4 legacy live rows. Open WATCH LIST items (RESUME) stay on watch. The CPU recorder and healthz poll are not part of D4. |
| Gmail and Calendar mutation gates | OFF before install, 2026-12-03: not stored settings; `_gmail_mutations_enabled` and `_calendar_mutations_enabled` are only read with a False default and never assigned in `20_SRC` at `78c1806` (`git grep` at the tag: 0 assignments); must be OFF after |
| Private access (enabled, port) | off, 8766 (live read-only 2026-12-03; not changed by this release) |
| Recovery | P-10 blob `fd829cd81375b20a28c2b25695ce6274e921e7d2` (SHA-256 `D87CA38145FA158F8816F903D579D84C2D2041C60BDFFFA706678171E7F50191`), P-11 blob `0a063dfe8aef63286b4e45991cc7e29bb19ce0c1` (SHA-256 `B90A5A4A0CBBCA7250A0167F8D4EF589267A907F794A3AA9D749CF326BA7D01D`); tools preflight blob `841d842ba2f3f3d510bff4e1080ff06456c86076`; key present: `jarvis doctor` says the backup key is stored and the 8c AUTO test-restore opened the backup with it (`70_LOGS/v1137_step8d_doctor.txt`); password-manager entry: CJ only, not checked | 
| Expiry | Single use. Void on Apply start, end of the signing day, or any change to the tag, manifest, state above, backup, or either playbook. |

Approved under D154 (CJ via chat 2026-12-03 13:55 EST: D144-D153's terms (D117's) carried to the v1.1.37 install; no manual signature).   Date and time: 2026-12-03 (filled by the builder)   Text approved: request blob dc5ddc0282fa4fde20babc30df344890068bd7bd, SHA-256 3D7CFDE6E54831453EFA507156DFAE7B487698DD80AF692195161D44DE50642D; P-10 blob fd829cd81375b20a28c2b25695ce6274e921e7d2, SHA-256 D87CA38145FA158F8816F903D579D84C2D2041C60BDFFFA706678171E7F50191; P-11 blob 0a063dfe8aef63286b4e45991cc7e29bb19ce0c1, SHA-256 B90A5A4A0CBBCA7250A0167F8D4EF589267A907F794A3AA9D749CF326BA7D01D.
