# v1.1.38 install runbook and approval request

**PREPARED ONLY. Nothing here has been run, and nothing here authorizes a tag or an install.**

Written 2026-12-08 by Claude Code (builder), docs-only, from the v1.1.37 form of this file (`78c1806`, via `70_LOGS/v1138_make_docs.py`), with the release-specific prose rewritten by `70_LOGS/v1138_playbook_edit.py`. **v1.1.37 is live, healthy and workflow ACCEPTED** (installed 2026-12-07 under D155, Apply attempt 2, and accepted the same day, `50_HANDOFF/HANDOFF_20261207_v1137_install.md`). **v1.1.38 = v1.1.37 + F2 memory ONLY (D154 / D155 item 2): dated facts about CJ that become memory only by CJ's click on a card (from chat `/remember` or an agent's `memory_propose`); approved facts are used in chat and planned runs only on the Claude subscription lane or a local model; nothing is ever deleted (a "delete" closes a fact); meaning search ships OFF (no embedding model is installed).** **Migration 51: schema 50 -> 51.** Standing approval: **D155** (CJ via chat 2026-12-06 14:26 EST, "do everything we have planned in one shot": the items in order, each its own release gated on the previous ACCEPTED; D144-D154's unattended terms carry; no manual signature; P-10 is pre-authorized only for an unhealthy install or a failed step 11; D4 speed rule: A/B, record GPU / CPU / models, retry the Apply up to 3 times, then STOP). Release class is **Full** (D92): the qualified-tag path. Do not pass `-ExpeditedLocalInstall`. The next D155 item starts only after v1.1.38 is ACCEPTED.

Labels: **CONFIRMED** (seen), **UNVERIFIED** (read in code or docs, not run), **HYPOTHESIS**. Every value written as `⟨FILL AT RELEASE⟩` is not known yet. It is filled from a real read at the step named next to it, never guessed.

## What is different from v1.1.37 (the live release), in plain words

1. **The database changes: schema 50 -> 51** (migration 51 adds the tables `memory_fact` (CHECKs and five triggers: no delete, a fact starts as a proposal or as CJ's own, what was proposed never changes, legal status moves only, the text moves only when a card is accepted), `memory_fact_terms`, `memory_fact_vec` and `memory_fact_use` (append-only) with their indexes, and rebuilds `agent_grant` so its `tool` CHECK allows `memory_propose`; `git diff ccca774 6f4b487 -- 20_SRC/jarvis_engine/db.py` shows only that migration, its comment and the `GRANT_TOOLS` line, checked exactly by the generator, CONFIRMED 2026-12-08). So a rollback to v1.1.37 after v1.1.38 started **restores the matched pre-install database** (`database: restored`; everything written after the install leaves, every memory fact and memory-use record included; Jarvis comes back paused; P-10 section 0). Roll back early if at all.
2. **Product code (`git diff --name-only 78c1806 6f4b487 -- 20_SRC`, the list checked by the generator):** `memory_facts.py` (new: propose with a secret scan and a taint refusal; the cleanup decision in plain code, add / update / delete / no-op, where "delete" CLOSES the target fact and never removes a row; CJ-only approve / approve-with-edit / reject / close / edit / add with the card digest pinned, a changed card refused; keyword search with the meaning-search hook OFF; retrieval of current approved facts only; use records; `leaks()` over every current or closed fact; `outbound_refusal`, the ONE outbound gate for a memory-marked run), `db.py` (migration 51, `GRANT_TOOLS` + `memory_propose`), `lanes.py` (`memory_ok`: the Claude subscription lane and local only), `wrapper.py` (`private_memory`: every other provider dropped, route reason `memory_not_allowed`), `subscription_lanes.py` (memory to the Claude lane only, never Codex), `trace.py` (the new route reason), `chat.py` and `chat_web.py` (`/remember` cards from CJ's own message; current facts in chat with "Memory used" ids; in a memory-marked conversation every tool request passes `memory_gate`, and every search, fetch address and redirect hop is checked), `planner.py` (retrieval when the agent holds a live `memory_query` grant), `agent_tools.py` (the `memory_propose` tool; `memory_query` returns current facts and marks the run private; both fetch tools check the address and every redirect hop of a marked run; `manage_agents delegate` refused in a marked run), `grants.py` (`memory_propose` caps 5 an hour, 20 a day; 3 a run; `grants.use` calls the central outbound gate for every tool call of a memory-marked run: no auto-send to CJ, no agent create, no text argument repeating a fact), `agents.py` (tool help; a resumed run that used memory stays private), `permissions.py` (the `/api/memory/facts` path), `task_record.py` (`memory_used` ids), `research_desk.py` (memory never goes into a search query; CJ's own typing exempt), `ollama.py` (`embed` / `capabilities` on loopback, not wired), `production.py` (`local_embedder`, refused while the local switch is off; nothing wires it), `registry.json` (8 sha256 re-pins, last at `4a77da2`); GUI `runtime.py` (`/api/memory/facts`, CJ's actions as `cj_gui`), `server.py` (the route), `static/index.html`, `static/chat.js` and `static/memory-facts.js` (new: Settings > "Memory facts"). **No new send, delete or spend path:** a fact becomes memory only by CJ's click on its card (the database refuses an approved row that did not come from a CJ actor); memory text leaves the PC only on the built-in Claude subscription lane (`private_memory`: Codex, Groq, Cerebras, OpenRouter and API-key providers are dropped, route reason `memory_not_allowed`), else a local model, else the answer runs without facts and says "Memory not used"; a run that holds memory is sensitive (no web search, fetch only within the grant's addresses, private-OK MCP only) and EVERY tool call it (or a run it started) makes passes ONE central outbound gate (`grants.use` -> `memory_facts.outbound_refusal`, fix rounds 4-5): a text argument, fetch address or redirect hop that repeats a current or closed fact is refused (`memory_in_text` / `memory_in_url`), it never auto-sends to CJ (`memory_run_no_auto_send`) and never creates or delegates to an agent (`memory_run_cannot_create_agent`); chat applies the same gate to its tool requests and checks every search, fetch address and redirect hop (`memory_in_query`); `memory_propose` is refused after mail / web / MCP text and in child or delegated runs; the install gives no `memory_propose` grant and changes no `memory_query` grant (audit `60_AUDIT/AUDIT_20261208_v1138_r6.md`, READY (round 6), 1 LOW).
3. **Tests:** new test_v1138_memory (72 test methods), test_v1138_memory_privacy (30), test_v1138_memory_gui (20), test_v1138_memory_fixes (13), test_v1138_r1fix (6), test_v1138_r2fix (15), test_v1138_r3fix (9), test_v1138_r4fix (18), test_v1138_r5fix (6); on purpose updated `test_engine_db.py` (schema 51) and `test_gui_v02.py` (script list). D4 runs **3133** tests.
4. **The pre-install database backup is mandatory.** It is taken before the install and it is test-restored, not just present (step 8c). If it cannot be made and checked, there is no install. It is schema 50 (v1.1.37's); v1.1.38 migrates the live database to 51 at its first start.
5. **Full suite.** ONE Full suite on a clean clone of `7334107` (the code of the audited HEAD: `git diff 4a77da2 6f4b487 -- 20_SRC 30_SCRIPTS 40_TESTS` and `git diff 7334107 4a77da2 -- ...` are empty; nothing in `20_SRC`, `30_SCRIPTS` or `40_TESTS` changed after the re-pin `4a77da2`), Normal priority, recorder on: `Ran 3133`, `OK (skipped=17)`, exit 0, Edge on the Quadro RTX 5000 (ANGLE D3D11, fallback=no); log `70_LOGS/v1138_full_clean_r6.txt` SHA-256 `15EA6A3A408E91CCBDDB002681DBC519128EA102BE516567512460655730DCB5` (earlier Full runs on earlier fix rounds: `v1138_full_clean*.txt`; the r4 / r5 runs failed only on unrelated GUI / timing tests that are intermittent on this PC, D160).
6. **The rollback target is read from the live machine at install time.** The expected answer is v1.1.37, but this document does not decide it. The read does (step 8b).
7. **The install scripts did NOT change after v1.1.28; `30_SCRIPTS` did not change after v1.1.32's audited `8b5da3c`.** `30_SCRIPTS` at `6f4b487` is the same tree as at v1.1.37 (`7126c84a62aa540af52bcf963169cc9c5c05870c`), and every install / recovery script has the same blob as at `78c1806` (checked by the generator, CONFIRMED 2026-12-08). So the v1.1.38 preflight is the v1137 preflight with **only the `20_SRC` tree pin** changed (`20_SRC` = `0533d8cddbafd474d05a3ecfde7f6c612dbf446b`).
8. **Beside the Apply (D155):** `40_TESTS/suite_cpu_recorder.py record` runs as a separate process writing `70_LOGS/v1138_d4_cpu.csv`, and `healthz` is polled every 30 s during D4. Neither touches the installer. The install runs unattended (D155); CJ may be using the PC.
9. **Open, CJ's (D155):** memory facts and their cards (none exist at install; only CJ approves a card, on Settings > "Memory facts"), `memory_propose` and `memory_query` grants (the install gives none and changes none), an embedding model for meaning search (none installed; the build suggests `nomic-embed-text`, tag UNVERIFIED), the cleanup wording (D154 "add / update / no-op" vs D155 "add / update / delete": the card shows all four and a delete closes a fact), MCP servers, tool approvals and `mcp` grants, the "Auto-send to me" switch, the spam-move switch, schedules, grants, the Claude caps, the Codex cap (0), the brain modes and the agents' model settings stay as CJ set them; this install changes none of them.


## Facts and placeholders

| Item | Value | Label |
|---|---|---|
| Proposed version | `v1.1.38` (D155) | CONFIRMED 2026-12-08 |
| Last installed tag | `v1.1.37`, tag commit `78c1806123d66feb9ae584829149f7165c533625`, tag object `8950dd034be339012e2725bd71550424dcfb28b1`, live, healthy and workflow ACCEPTED (D155, Apply attempt 2, `history.json` 2026-12-07). | CONFIRMED 2026-12-08 |
| `<SOURCE_SHA>` (final source) | `6f4b487b581a8f996fd5e18c8cd2f272c667f268`: `jarvis_release.audit_facts()` on the audit = `('READY', '6f4b487b581a8f996fd5e18c8cd2f272c667f268')`, last line `VERDICT: READY` (checked again at the tag, `70_LOGS/v1138_tag.txt`); no change in `20_SRC`, `30_SCRIPTS` or `40_TESTS` after it (`git diff --name-only 6f4b487 HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` empty). | CONFIRMED 2026-12-08 |
| `<AUDIT_FILE>` | `60_AUDIT/AUDIT_20261208_v1138_r6.md` (Codex `gpt-6-sol`, effort medium, a fresh run builder-launched under D155 / D160 with `--sandbox workspace-write`; committed as `82b45ff` on the audited HEAD `6f4b487` and merged to main unchanged, pushed; blob `5d8beae337c3fc8e515c025235f803c9bcfb027a`), verdict READY (round 6; rounds 1-5 NOT READY, each fixed: fix rounds 1-5, the last two under D160 with ONE central outbound gate for memory-marked runs), 1 LOW (History search limits before filtering: a matching closed fact can be hidden by 50 better-ranked current matches; logged, not fixed) | CONFIRMED 2026-12-08 |
| `<TESTS_N>`, `<FULL_RESULT>` | `3133` (the release's discovered count at `6f4b487`); Full result: ONE Full suite on a clean clone of `7334107` (the code of the audited HEAD: `git diff 4a77da2 6f4b487 -- 20_SRC 30_SCRIPTS 40_TESTS` and `git diff 7334107 4a77da2 -- ...` are empty; nothing in `20_SRC`, `30_SCRIPTS` or `40_TESTS` changed after the re-pin `4a77da2`), Normal priority, recorder on: `Ran 3133`, `OK (skipped=17)`, exit 0, Edge on the Quadro RTX 5000 (ANGLE D3D11, fallback=no); log `70_LOGS/v1138_full_clean_r6.txt` SHA-256 `15EA6A3A408E91CCBDDB002681DBC519128EA102BE516567512460655730DCB5` (earlier Full runs on earlier fix rounds: `v1138_full_clean*.txt`; the r4 / r5 runs failed only on unrelated GUI / timing tests that are intermittent on this PC, D160). | CONFIRMED |
| `<TAG_COMMIT>`, `<TAG_OBJECT>`, `<MANIFEST_SHA256>` | `cf60752f15bc416cb29007e9ad4ec1482960b112`, `c7af8f56764613dce6484e29355d3d0a71501c68`, `8B9AFA3EDDB3414DDCCFEADE8A6C80FFEE67D76BD992C5C49D2EB3E659E0944C` (`70_LOGS/v1138_tag.txt`, `v1138_identity.txt`) | CONFIRMED 2026-12-08 |
| `<ROLLBACK_TARGET>` | Whatever `C:\Jarvis\current\RELEASE.json` says is installed **at install time**. Expected: `v1.1.37` / `78c1806123d66feb9ae584829149f7165c533625`. **Verified at step 8b; the live read wins over this table.** | UNVERIFIED |
| Schema | Installed is expected to be **50** (read at step 8b). The candidate is **51** (migration 51, item 1): after the install the live schema reads `ok 51` and the matched pre-install backup `ok 50`. | UNVERIFIED until step 8b and step 11 |
| Gmail and Calendar mutation gates | OFF. Install must not change them. | Check at step 12 |
| Service pins | Read from the staged `registry.json` at step 6. `registry.json` changed in v1.1.38 (8 sha256 values re-pinned, last at `4a77da2`), so the values differ from v1.1.37's `86FA7060...A7AD`; the read decides. | Step 6 |
| Staging folders | `C:\Jarvis\releases\.staging-v1.1.23`, `.staging-v1.1.29` and their `scratch\u4-*` folders are left untouched. The v1.1.38 Apply stages to `.staging-v1.1.38`. | Step 8b |

## Pre-install check items (carry into step 8; do not explain away)

1. **Migration 51 means a data-restoring rollback.** Rollback to `<ROLLBACK_TARGET>` after v1.1.38 has started restores the matched pre-install database (`database: restored`): rows written after the install (every memory fact proposed, approved, edited, rejected or closed, every memory-use record and any `memory_propose` grant included) leave the live system and Jarvis comes back paused (P-10 section 0). A `database: unchanged` result is unexpected: stop and report. Under D155, P-10 is pre-authorized only for an unhealthy install or a failed step 11.
2. **Which backup does a rollback use?** The matched `jarvis_<time>_pre-v1.1.38.db` (+ `.manager.zip`) that Apply makes at step D7 (it stops Jarvis first, so it is consistent): `Invoke-JarvisDbRestoreIfNeeded` compares it and, with live 51 and backup 50, restores it. The encrypted `.jvbk` from step 8c is the independent second copy, proven restorable (schema 50). Both are needed; neither replaces the other.
3. **The install scripts did not change since v1.1.28 and `30_SCRIPTS` not since v1.1.32; the `20_SRC` tree did** (item 7), so the v1.1.38 recovery-tools preflight carries one new tree pin and the same blob pins. `RECOVERY_TOOLS_PREFLIGHT_v1138.ps1`, `RELEASE_v1138_STEP10.ps1` (tag, pins, names, the target v1.1.37 and the migration line changed) and `BACKUP_TESTRESTORE_v1138_AUTO.ps1` were written 2026-12-08 under D155 (`70_LOGS/v1138_make_docs.py`). Check: `git diff --no-index` of each against its v1137 file at `78c1806` shows only those lines.
4. **Rollback tools unchanged.** `30_SCRIPTS/rollback-jarvis.ps1`, `jarvis-deploy-lib.ps1`, `jarvis_release.py` and `manager-recovery.py` have the same blobs at `6f4b487` as at `78c1806` (checked by the generator, CONFIRMED 2026-12-08). Re-check at the tag commit.
5. **Outbound behavior new over v1.1.37:** no new outbound file and no new site (`10_DOCS/OUTBOUND_INVENTORY.md`, the 2026-12-07 row, and the source gates): `ollama.py` (already listed, loopback `127.0.0.1` only) gains `embed` (`/api/embed`) and `capabilities` (`/api/show`), and `production.local_embedder` refuses while CJ's local switch is off; nothing calls them unless CJ chooses an embedding-capable model (meaning search ships OFF). Memory text leaves the PC only on the built-in Claude subscription lane (else a local model, else no facts); every tool call of a memory-marked run or chat passes the central outbound gate (a text, address or redirect hop repeating a current or closed fact is refused; no auto-send to CJ and no agent create in a marked run). No new send, delete or spend path; the MCP client's two sites, the own-address auto-send path and the SMTP alert channel are unchanged.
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
| 7 | Tools clone with a v1.1.38 preflight | Builder |
| 8 | Dry run, target, rollback target, **mandatory backup and test restore**, recovery key | CJ authorizes; builder runs; CJ for key |
| 9 | Signed request, playbooks signed | CJ |
| 10 | Final check, then Apply | CJ |
| 11 | Post-release verification | CJ authorizes; builder runs |
| 12 | Handoff, RESUME, RELEASES | Builder |

## Step 1: freeze and the Full suite (done)

Done before this runbook (CONFIRMED, build handoff `50_HANDOFF/HANDOFF_20261207_v1138_build.md` and the D155 run handoff `50_HANDOFF/HANDOFF_20261207_d155_run.md` (audit fix rounds 1 to 5)): ONE Full suite on a clean clone of `7334107` (the code of the audited HEAD: `git diff 4a77da2 6f4b487 -- 20_SRC 30_SCRIPTS 40_TESTS` and `git diff 7334107 4a77da2 -- ...` are empty; nothing in `20_SRC`, `30_SCRIPTS` or `40_TESTS` changed after the re-pin `4a77da2`), Normal priority, recorder on: `Ran 3133`, `OK (skipped=17)`, exit 0, Edge on the Quadro RTX 5000 (ANGLE D3D11, fallback=no); log `70_LOGS/v1138_full_clean_r6.txt` SHA-256 `15EA6A3A408E91CCBDDB002681DBC519128EA102BE516567512460655730DCB5` (earlier Full runs on earlier fix rounds: `v1138_full_clean*.txt`; the r4 / r5 runs failed only on unrelated GUI / timing tests that are intermittent on this PC, D160).

- `<TESTS_N>` = **3133**, the release's discovered count at the audited commit; nothing in `40_TESTS` changes after it.
- D4 compares its `Ran N` with the tag's `Tests: N` exactly (`jarvis-deploy-lib.ps1:119`, CONFIRMED by code read), so a wrong count stops D4 before install.
- **Stop:** any later change in `20_SRC`, `30_SCRIPTS` or `40_TESTS`.


## Step 2: audit

Done: a fresh Codex run audited `6f4b487` from the build and fix handoffs and wrote `<AUDIT_FILE>` (`60_AUDIT/AUDIT_20261208_v1138_r6.md`, READY (round 6), 1 LOW). The parser in `30_SCRIPTS/jarvis_release.py` needs:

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
git tag -a v1.1.38 $c `
  -m "JARVIS v1.1.38" `
  -m "<one-paragraph summary: D155 F2 memory (dated facts that only CJ's click approves; used on the Claude subscription lane or locally only; migration 51). Known defects accepted by CJ: list them.>" `
  -m "Clean-copy regression: <TESTS_N> run, <skipped> skipped, no failures or errors." `
  -m "Audit: <AUDIT_FILE>" `
  -m "Tests: <TESTS_N>"
git cat-file -t v1.1.38
git cat-file -p v1.1.38
python -I -B $tool qualify --repo $repo --tag v1.1.38
git push origin refs/tags/v1.1.38
```

(`$tool` and `$repo` come from step 7. Run the tag block only after the step 7 tools clone exists, or use the T: copy of `jarvis_release.py` for `qualify` as v1.1.28 did; say which in the log.) **Expected:** rev-parse prints the SHA; merge-base exit 0; diff prints nothing; cat-file exit 0 and `tag`; `qualify` prints one JSON line; push reports `[new tag]`.

- **Who:** CJ authorizes; the release owner runs it.
- **Stop:** any other result. If `qualify` refuses, do not push. Never `--force`. A wrong unpushed tag goes to CJ.
- **Send back:** the console output and `git rev-parse v1.1.38` (`<TAG_OBJECT>`).

## Step 5: remote qualification

```powershell
python -I -B $tool qualify --repo $repo --tag v1.1.38 --remote-check
$LASTEXITCODE
```

**Expected:** exit 0 and one JSON line with the tag, `<TAG_COMMIT>`, `<SOURCE_SHA>`, `<AUDIT_FILE>` and `<TESTS_N>`. **Stop:** any `REFUSED:` line. Save as `70_LOGS/v1138_qualify_remote.txt`.

## Step 6: identity

```powershell
git rev-parse v1.1.38 "v1.1.38^{commit}" "v1.1.38^{tree}"
$r = Join-Path $env:TEMP ('jx-v1138-id-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
New-Item -ItemType Directory $r | Out-Null
python -I -B $tool stage --repo $repo --tag v1.1.38 --root $r
python -I -B $tool verify --dir "$r\releases\.staging-v1.1.38"
(Get-FileHash "$r\releases\.staging-v1.1.38\MANIFEST.json" -Algorithm SHA256).Hash
Get-ChildItem $r -Recurse -Force -Attributes ReparsePoint | Select-Object FullName
```

**Expected:** `STAGED`, `VERIFIED`, the hash (`<MANIFEST_SHA256>`), empty reparse list. Read the file count and the service pins from the staged `registry.json` and record them. **Do not delete the folder until the values are saved**; delete only if the reparse list is empty, otherwise report. Save as `70_LOGS/v1138_identity.txt`.

## Step 7: tools clone and preflight

**Prerequisite:** `10_DOCS/RECOVERY_TOOLS_PREFLIGHT_v1138.ps1` and `10_DOCS/RELEASE_v1138_STEP10.ps1`, written 2026-12-08 from the v1137 files: trees `30_SCRIPTS` = `7126c84a62aa540af52bcf963169cc9c5c05870c` (unchanged), `20_SRC` = `0533d8cddbafd474d05a3ecfde7f6c612dbf446b` at `6f4b487b581a8f996fd5e18c8cd2f272c667f268` (CONFIRMED by `git rev-parse`, printed by `v1138_make_docs.py`). Tools pin: `6f4b487` until the tag, then one docs-only re-pin to the tag commit `<TAG_COMMIT>`. The preflight is run from `$repo`, never from `$clone`, in every `-Mode Check`.

Run the launch check (P-08 step 0: a Windows PowerShell window with PowerShell 7 module paths first cannot find `Get-FileHash`), then:

```powershell
$repo = 'T:\010_AITOOLS\JARVIS-ENGINE'
$pin  = 'cf60752f15bc416cb29007e9ad4ec1482960b112'   # the tag commit, <TAG_COMMIT> (re-pin 54465c0)
(Get-Volume -DriveLetter T).FileSystemLabel
git -C $repo hash-object 10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1138.ps1
$out = powershell -NoProfile -ExecutionPolicy Bypass -File "$repo\10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1138.ps1" -Mode Clone -Commit $pin
$out; $LASTEXITCODE
$base = @($out)[-1]; $clone = "$base\repo"; $tool = "$clone\30_SCRIPTS\jarvis_release.py"; $post = "$clone\10_DOCS\P03_POST_CHECKS.py"
```

**Expected:** the label `AITOOLS`, the pinned blob, the folder as the last line, exit 0. **Stop:** any `PREFLIGHT STOP:` or other exit. Before steps 8 and 10, clear and scan T: with `10_DOCS/RECOVERY_CLEAR_T_CACHES.ps1` then `-Mode ScanT`; re-read its pinned blob at the final source SHA (UNVERIFIED that it is unchanged).

`INSTALLED_STATE_CHECK_1-6.py` and `P03_POST_CHECKS.py` are unchanged since `7c425c0` (CONFIRMED: blobs at `6f4b487` equal `78c1806`'s, checked by the generator, 2026-12-08); they ran at v1.1.37's step 11 with live 50, backup 49 (here: live 51, backup 50).

## Step 8: dry run, target, rollback target, backup, key

**8a. Dry run.** Clear and scan first. Dry run is the default.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.1.38 *> T:\010_AITOOLS\JARVIS-ENGINE\70_LOGS\v1138_dry_run.txt
$LASTEXITCODE
```

**Never add `-Apply` here.** **Expected:** `[OK]` preflight lines, `v1.1.38 qualifies (Tests: <TESTS_N>; <AUDIT_FILE>)`, `Found: current release <ROLLBACK_TARGET>`, an upgrade plan, `DRY RUN: nothing was changed`. **Stop:** exit 1 or 2, any `[STOP]`, `STOPPED:` or `INSTALL REFUSED:`, or a current release that is not what step 8b records.

**8b. Target and rollback target (live read, decides the rollback target).** Under D155 the builder runs the reads read-only (they read `C:\Jarvis`). Record `nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv`, `ollama ps` / `ollama list` (names and digests), and OLLAMA_NUM_PARALLEL / OLLAMA_KEEP_ALIVE (expected 1 and 24h, recorded, not changed) in `70_LOGS/v1138_step8b_gpu.txt`. Also record that `C:\Jarvis\releases\.staging-v1.1.23`, `.staging-v1.1.29` and `C:\Jarvis\releases\v1.1.38` exist or not (the first two are left untouched unless `.staging-v1.1.29` blocks the dry run, then D155's move applies; the third must be absent).

```powershell
python -I -B $tool current --root C:\Jarvis
python -I -B $tool previous --root C:\Jarvis
python -I -B $tool verify --dir C:\Jarvis\current
Get-Content C:\Jarvis\current\RELEASE.json -Raw
(Get-FileHash C:\Jarvis\current\MANIFEST.json -Algorithm SHA256).Hash
Get-Content C:\Jarvis\releases\history.json -Raw
python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py" > 70_LOGS\v1138_preinstall_state.txt 2>&1
python -I -B $post >> 70_LOGS\v1138_preinstall_state.txt 2>&1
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
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\10_DOCS\BACKUP_TESTRESTORE_v1138_AUTO.ps1 -File C:\JarvisBackup\<the file from part 1>
```

   It checks the backup's tag before writing anything, decrypts into a new scratch folder, checks every SHA-256 in the bundle, runs `schema` on the database copy, deletes the plain copy, and checks the `.jvbk` is unchanged. It never touches live data. It ends `RESTORE TEST PASSED` (exit 0) or `FAILED` / `REFUSED` (exit 1). Under D155 the builder runs `BACKUP_TESTRESTORE_v1138_AUTO.ps1` (the v1128 AUTO script used at the v1.1.28 install, from the v1.1.22 one audited READY with v1.1.22, with tag, pin and names changed only). Its self-test `BACKUP_TESTRESTORE_v1138_AUTO_SELFTEST.ps1` runs on synthetic backups first.

3. **Expected:** `RESTORE TEST PASSED`, the restored database `ok 50` (equal to step 8b's live read: the backup is taken before the install, so before migration 51), and the same file name as in part 1. **Stop:** anything else. Do not install on an untested backup.

4. The matched `jarvis_<time>_pre-v1.1.38.db` that Apply makes at step D7 is the file a rollback compares and restores (schemas 51 vs 50 differ). It cannot exist yet; step 11 checks it. Its schema must read `ok 50` (taken before v1.1.38 starts).

**8d. Recovery key: CJ only.** Confirm the password-manager entry exists without revealing it. Run `C:\Jarvis\bin\jarvis.cmd doctor` and read `the backup key is stored` and `last good backup`. **Send back only:** entry present yes/no, key stored yes/no, last good backup date. **Stop:** either is no. (The restore test in 8c already proves the key opens the file; this checks the entry is where CJ expects.)

## Step 9: signed request and playbooks

Under D155 there is no manual signature: the request below and the two playbooks (`RECOVERY_PLAYBOOK_P10_ROLLBACK_v1138.md`, `RECOVERY_PLAYBOOK_P11_FAILED_APPLY_v1138.md`) are filled from real reads and their signature lines read "Approved under D155 (CJ via chat 2026-12-06 14:26 EST: D144-D154's terms (D117's) carried to the v1.1.38 install; no manual signature)". `SIGN_v1138.ps1` does not exist and is not needed. P-10 section 0 states what a rollback does for this release (data-restoring expected).

## Step 10: final check, then Apply

Run from CJ's own non-elevated PowerShell on the local PC, in the step 7 window. Run clear and scan, `-Mode Check -Base $base -Commit $pin`, `qualify --remote-check`, `current` (must equal `<ROLLBACK_TARGET>`), `verify` on it, the 8c backup file still present and unchanged, and `Test-Path C:\Jarvis\releases\v1.1.38` (must be False). `10_DOCS/RELEASE_v1138_STEP10.ps1` (written 2026-12-08 from the v1137 script: tag, pins, names, the target v1.1.37 and the migration line changed; every check kept) scripts them; the v1137 script pins the v1.1.37 tag and would refuse. Apply is:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.1.38 -Apply
$LASTEXITCODE
```

Do not add `-ExpeditedLocalInstall`, `-ScopedFullDeferral` or `-FrozenCommit`. **Run it once. Do not run it a second time, whatever it prints.**

**Beside the Apply (D155), two separate processes started just before 10b, stopped after it; neither is part of the installer:** (1) a `healthz` poll of the live dashboard every 30 s to `70_LOGS/v1138_d4_healthz_poll.txt` (status, time, heartbeat age); (2) `python -B 40_TESTS\suite_cpu_recorder.py record --out 70_LOGS\v1138_d4_cpu.csv --src 20_SRC --stop-file <file>` from the T: checkout (10 s rows; read-only on `C:\Jarvis\home\data\jarvis.db`, `mode=ro`). A D155 retry (attempt n > 1, only after an A/B shows a speed failure was environmental) writes `v1138_a<n>_` files instead. Compare against the build run (`v1138_suite_cpu.csv`: recorder 0/222 healthz missed, worst heartbeat 15.1 s, peak CPU 40.9 % (`70_LOGS/v1138_full_clean_r6.csv`, `v1138_full_clean_r6_summary.txt`)) and the v1.1.37 D4 (`v1137_a2_d4_healthz_poll.txt`: 72/72 = 200).

- **Read the lines, not the exit code.** Required: `DEPLOYED v1.1.38`, `INSTALLED: YES`, `STARTED: YES`, `HEALTHY: YES`. Exit codes (from v1.1.28, re-read in the changed `jarvis-install-lib.ps1`): 0 all good; 3 means `HEALTHY` was not YES; 4 means the workflow acceptance is pending or not recorded. Health waits up to 420 s.
- **Acceptance prompt:** the installer asks `enter ACCEPTED: <what you verified>`. CJ types it only after exercising the installed workflow. Blank is allowed and leaves the install healthy but incomplete (exit 4).
- **D4** runs the release's own suite; it must print the same total as `<TESTS_N>` and an `OK` line.
- **Stop:** `DEPLOY FAILED (...)`, `INSTALL REFUSED`, `recovery FAILED`, any line not YES. Keep the output, do not retry. A failed Apply uses up v1.1.38 (the release folder blocks a re-run, and tags never move).
- **Which playbook:** `DEPLOY FAILED` at D6, D7 or D8 -> P-11. Install finished but `HEALTHY: NO` or step 11 fails -> P-10. A D9 failure ran the installer's own automatic recovery; neither playbook applies; report. Anything else: stop, take no pre-approved action, report.
- **After the install, new data starts to pile up.** From the first start, every task, send card and memory row Jarvis writes exists only in the v1.1.38 database. The longer v1.1.38 runs, the more a rollback loses. If CJ is going to roll back, earlier is cheaper.

## Step 11: post-release verification

Read-only, tools clone. Save as `70_LOGS/v1138_postinstall_state.txt`.

```powershell
python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py" > 70_LOGS\v1138_postinstall_state.txt 2>&1
python -I -B $tool current --root C:\Jarvis
python -I -B $tool previous --root C:\Jarvis
python -I -B $tool verify --dir C:\Jarvis\current
python -I -B $tool verify --dir C:\Jarvis\releases\<ROLLBACK_TARGET>
$bk = @(Get-ChildItem C:\Jarvis\backups -Filter 'jarvis_*_pre-v1.1.38.db' | Where-Object { $_.Name -match '^jarvis_.+_pre-v1\.1\.38\.db$' })
$bk.Count
python -I -B $tool schema --file $bk[0].FullName
python -I -B $tool schema --file C:\Jarvis\home\data\jarvis.db
```

| Check | Required |
|---|---|
| `current` | `v1.1.38`; `RELEASE.json` tag, commit `<TAG_COMMIT>`, audited `<SOURCE_SHA>`, tests `<TESTS_N>` |
| Manifest | `VERIFIED`; hash equals `<MANIFEST_SHA256>`; service pins match step 6 |
| `previous` | `<ROLLBACK_TARGET>`; it verifies |
| Schema | live `ok 51` (migration 51); matched backup `ok 50` (the installed schema read at step 8b). |
| Matched backup | exactly one `.db`, its `.manager.zip` beside it |
| 8c backup | the `.jvbk` from step 8c is still present and its file size unchanged |
| Health | `core_start` shows `release=v1.1.38`, task running, `healthz` 200, no failed marks (CJ health-check-after-load rule) |
| Gates | Gmail and Calendar mutation gates still OFF (read from settings, not from this document) |
| `history.json` | exactly one new `switch` entry for `v1.1.38`, plus one `workflow_acceptance` entry when ACCEPTED was typed |
| Private access | enabled flag and port equal the request's recorded values |
| Sends | no email sent by the install or the first run; send cards, if any, are proposals waiting for CJ |
| Spam-filter answer (CJ rule 2026-11-17) | after the spam-filter's first live run, its answer text passes the claims gate: no `Not done:` note on any claim (every labelled/archived/proposed claim backed by the task record) |
| Tree re-verify AFTER the live checks (CJ rule 2026-11-17) | `python -I -B 30_SCRIPTS\jarvis_release.py verify --dir C:\Jarvis\current` prints `VERIFIED`, and a file-level diff of `C:\Jarvis\current\20_SRC` against `MANIFEST.json` shows no extra, missing or changed file (no `.pyc`) |

Under D155, P-10 is pre-authorized only for an unhealthy install or a failed step 11 row; an agent or plan failure in the live checks is not a rollback trigger (acceptance stays pending, a fix plan is written). No ad-hoc fix and no second install.

## Step 11b: v1.1.38 live checks (D155)

Run after step 11 passes, one at a time; check `healthz`, the dashboard and failed marks after each, and save each output
to `70_LOGS/v1138_live_<n>.txt`. No mail text, address, token, key, memory fact text or card text is printed in any log (counts and ids only), and no secret column is read; nothing is sent; no fact is proposed or approved and no `memory_propose` grant is given on the live engine (the memory proof runs the installed code on a scratch data root, D149: network off, no live data copied); $0 spend.

| # | Check | Pass |
|---|---|---|
| 1-3 | Version, `healthz`, `jarvis doctor` | v1.1.38; 200; "nothing wrong" |
| 4 | Settings unchanged by the install | route facts before = after (Claude caps / Codex cap 0, brain modes, agent models, private access); schedules + grants fingerprint before = after |
| 5 | D155: memory on a scratch copy of the INSTALLED code | `python -B 70_LOGS\v1138\v1138_memory_check.py C:\Jarvis\current\20_SRC` (written before the install; scratch data root, network blocked in the engine process, fake providers, the builder acting as CJ on the scratch DB only): a `/remember` card is proposed and used nowhere until approved; CJ's approve makes it current and a chat answer on a local fake records its id ("Memory used"); a non-local, non-subscription provider is dropped (`memory_not_allowed`); a delete closes the fact (`valid_to` set, the row stays); a chat search repeating it is refused (`memory_in_query`) |
| 6 | D155: the Memory page on the live dashboard | the served `index.html` has Settings > "Memory facts" and `/memory-facts.js` is served; `GET /api/memory/facts` (read-only) answers 200 with no fact and no card |
| 7 | D155: grants | no agent holds a `memory_propose` grant (`agent_grant` rows with tool `memory_propose`: 0); `memory_query` grants and the schedules + grants fingerprint are as before the install |
| 8 | D155: settings | no embedding model set (meaning search OFF); the "Auto-send to me" setting, the spam-move switch and the MCP server / tool / `mcp` grant counts are as before the install |
| 9 | D155: schema and tables | live `schema` `ok 51`; `memory_fact`, `memory_fact_terms`, `memory_fact_vec` and `memory_fact_use` exist and hold 0 rows (counts only); the `memory_fact` triggers are present (names from `sqlite_master`); `agent_grant`'s `tool` CHECK lists `memory_propose` |
| 10 | Send cards, spam switch, failed tasks; providers; health | nothing sent; switch unchanged; no new failed task caused by the release; `healthz` 200, no failed marks, tree re-verify `VERIFIED` (no `.pyc`) |


All pass: ACCEPTED for v1.1.38 (D155 terms); the schedules are kept as they are. A real fail: no rollback unless unhealthy, no second Apply; acceptance stays pending and a fix plan is written.

## Step 12: records

Write `50_HANDOFF/HANDOFF_<YYYYMMDD>_v1138_install.md` (changes, evidence, CONFIRMED vs UNVERIFIED, known issues). Update `RESUME.md`, `10_DOCS/RELEASES.md`, commit, push, confirm the push.

---

# CJ release approval request

**Filled 2026-12-08 by the builder from real reads (D155).** Still invalid until CJ confirms the key (step 8d), signs, and step 10 re-checks fresh state. It approves one install of the exact release below, once.

| Field | Value |
|---|---|
| Release class | Full (D92), qualified-tag path |
| Audited commit (final source) | `6f4b487b581a8f996fd5e18c8cd2f272c667f268` |
| Tag, commit, object | `v1.1.38`, `cf60752f15bc416cb29007e9ad4ec1482960b112`, `c7af8f56764613dce6484e29355d3d0a71501c68` (`70_LOGS/v1138_tag.txt`; local qualify before push and `--remote-check` exit 0) |
| Audit | `60_AUDIT/AUDIT_20261208_v1138_r6.md`, verdict READY, 1 LOW (logged, not fixed) (Audited HEAD `6f4b487b581a8f996fd5e18c8cd2f272c667f268`; fresh Codex `gpt-6-sol` effort medium, builder-launched under D155 / D160 with `--sandbox workspace-write`, round 6 (rounds 1-5 NOT READY, each fixed by fix rounds 1-5); committed as `82b45ff` on the audited HEAD, merged to main unchanged and pushed; code commit `4a77da2` (`git diff 4a77da2 6f4b487 -- 20_SRC 30_SCRIPTS 40_TESTS` empty)) |
| Suite | ONE Full suite on a clean clone of `7334107` (the code of the audited HEAD: `git diff 4a77da2 6f4b487 -- 20_SRC 30_SCRIPTS 40_TESTS` and `git diff 7334107 4a77da2 -- ...` are empty; nothing in `20_SRC`, `30_SCRIPTS` or `40_TESTS` changed after the re-pin `4a77da2`), Normal priority, recorder on: `Ran 3133`, `OK (skipped=17)`, exit 0, Edge on the Quadro RTX 5000 (ANGLE D3D11, fallback=no); log `70_LOGS/v1138_full_clean_r6.txt` SHA-256 `15EA6A3A408E91CCBDDB002681DBC519128EA102BE516567512460655730DCB5` (earlier Full runs on earlier fix rounds: `v1138_full_clean*.txt`; the r4 / r5 runs failed only on unrelated GUI / timing tests that are intermittent on this PC, D160); `<TESTS_N>` = 3133 |
| Manifest SHA-256 / pins | `8B9AFA3EDDB3414DDCCFEADE8A6C80FFEE67D76BD992C5C49D2EB3E659E0944C`, file count `593` / `registry.json` SHA-256 `503190787C2C5F789C548F61CDCD0409FA9FFA679447C0E2B5BB3916DDA5BC60` (re-pinned at 4a77da2) (`70_LOGS/v1138_identity.txt`) |
| Dry run (step 8a) | exit 0; `v1.1.38 qualifies (Tests: 3133; 60_AUDIT/AUDIT_20261208_v1138_r6.md)`; `Found: current release v1.1.37`; `DRY RUN: nothing was changed` (`70_LOGS/v1138_dry_run.txt`, `v1138_prep.txt`) |
| Target (fresh, step 8b) | `v1.1.37`, `78c1806123d66feb9ae584829149f7165c533625`, schema ok 50, current v1.1.37 VERIFIED, previous v1.1.36, releases\v1.1.37 VERIFIED, current manifest 07E530C5...000C = the target, schema ok 50, healthz 200, 0 pyc, no v1.1.38 folder or staging; doctor nothing wrong, the backup key is stored (`70_LOGS/v1138_prep.txt`, `v1138_preinstall_state.txt`, `v1138_prep.txt`, 8d); GPU Quadro RTX 5000 15360 MiB (13506 used), driver 516.40, gpt-oss:20b loaded 100% GPU (ollama ps), OLLAMA_NUM_PARALLEL 1, OLLAMA_KEEP_ALIVE 24h (`v1138_prep.txt`, 8b GPU); spam-move switch ON for spam-filter (CJ's), schedules + grants fingerprint `a897e410...` (unchanged since v1.1.36), failed tasks 132, max task id 926 (`v1138_state_before.txt`); brain mode `claude_first`, Claude cap 100, Codex cap 0 (identical to the v1.1.37 before-install read) (`v1138_route_facts_before.txt`) |
| Rollback target (fresh, from `C:\Jarvis\current\RELEASE.json`, step 8b) | `v1.1.37` / `78c1806123d66feb9ae584829149f7165c533625` (live read) with `VERIFIED` and manifest SHA-256 `07E530C5DAF08F9E25E04C9719689C9D509BEC6E0642C596B9AE07C08F90000C` |
| Schema change | 50 -> 51 (migration 51). A rollback after v1.1.38 started restores the matched pre-install database: `database: restored`, rows written after the install lost (memory facts and use records included), Jarvis paused. Accepted: Approved under D155 (CJ via chat 2026-12-06 14:26 EST: D144-D154's terms (D117's) carried to the v1.1.38 install; no manual signature) |
| Mandatory backup (step 8c) | `.jvbk` file `C:\JarvisBackup\jarvis-backup-20261208-222000.jvbk` (8918328 bytes, SHA-256 `5A07472CCF33AFC0D9080ED11B7B95EC577ACB90E7FEC97F40397F6A42A4208A`), test restore `RESTORE TEST PASSED`: yes (AUTO, self-test 7/7; 832 file hashes match, ok 50; backup unchanged), restored schema `ok 50` (`70_LOGS/v1138_backup_testrestore.txt`, `v1138_backup_testrestore_selftest.txt`, `v1138_backup.txt`) |
| Accepted defects and WATCH LIST | Audit `AUDIT_20261208_v1138_r6.md` LOW (not fixed, D155 / D160): History search limits before filtering: a matching closed fact can be absent from History search when 50 better-ranked current facts match (`jarvis_gui/runtime.py` History search, `memory_facts.search`). Audit r6 stated limits (match the stated rules): `_guard_key` folds plural endings only; ONE word of a multi-word fact is allowed through the outbound gate; a draft made before a run was marked can reach `propose_send` by id (the send itself needs CJ's click on a full-text card); CJ-typed searches and CJ's own `/fetch` are exempt. Build limitations (`50_HANDOFF/HANDOFF_20261207_v1138_build.md`, logged, not fixed): meaning search end to end and `LocalApi.embed` / `capabilities` against a real Ollama are untested (no embedding model installed); live Claude / Ollama behaviour with facts is tested with fakes only and the Memory page was not clicked in a real browser; memory-bearing chat answers never use Groq (slower, or Memory not used when no private AI is available); `leaks()` fails closed (a harmless search can be blocked) and facts under two content words never trigger it; a memory-marked run loses the public-web provenance exemption (fail closed); D154 add / update / no-op vs D155 add / update / delete wording (all four shown; delete closes); no agent holds `memory_propose` and no `memory_query` grant changes by default. Fix rounds 4-5 known limits (`50_HANDOFF/HANDOFF_20261207_d155_run.md`): `mail_notices` notices are code-written; `write_output` stays local. Unrelated GUI / browser tests are intermittent on this PC since 2026-12-08 15:44 (D160: install anyway; a D4 trip refuses safely and the Apply is retried once). Carried: the v1.1.37 LOWs (an HTTP error after a dispatched MCP tools/call is not counted against the per-tool caps; the MCP page does not show outputSchema / annotations the approval digest pins) and the v1.1.37 build limitations, the v1.1.36 LOW and limitations, earlier LOWs and the 4 legacy live rows. Open WATCH LIST items (RESUME) stay on watch. The CPU recorder and healthz poll are not part of D4. |
| Gmail and Calendar mutation gates | OFF before install, 2026-12-08: not stored settings; `_gmail_mutations_enabled` and `_calendar_mutations_enabled` are only read with a False default and never assigned in `20_SRC` at `cf60752` (`git grep` at the tag by this script: 0 assignments); must be OFF after |
| Private access (enabled, port) | off, 8766 (live read-only 2026-12-08, `v1138_preinstall_state.txt`; not changed by this release) |
| Recovery | P-10 blob `65e020793659577c25395e536ce0315a32db8773` (SHA-256 `6DB173AC46DDD359C74BD3F9D99DB8C4F91FFBD83AACA19F84416909CB3F408A`), P-11 blob `db53aa097d8cadf91d66b9c0b78071b75b9e95f0` (SHA-256 `07D76E6369DFFAACC34DD46847F0DF1C075B74583CFE08D5ACAB84C0AD94141A`); tools preflight blob `b06416f8804e2f4eaf84813a5447fa3131b34719`; key present: `jarvis doctor` says the backup key is stored and the 8c AUTO test-restore opened the backup with it (`70_LOGS/v1138_prep.txt`, 8d); password-manager entry: CJ only, not checked | 
| Expiry | Single use. Void on Apply start, end of the signing day, or any change to the tag, manifest, state above, backup, or either playbook. |

Approved under D155 (CJ via chat 2026-12-06 14:26 EST: D144-D154's terms (D117's) carried to the v1.1.38 install; no manual signature).   Date and time: 2026-12-08 (filled by the builder)   Text approved: request blob d2e548851c8c02a289b410f242dcd09560955718, SHA-256 F4488576EE95282C0C3A13BC1BD9675F39118F92EC061ADEA56AD89AB4CEF484; P-10 blob 65e020793659577c25395e536ce0315a32db8773, SHA-256 6DB173AC46DDD359C74BD3F9D99DB8C4F91FFBD83AACA19F84416909CB3F408A; P-11 blob db53aa097d8cadf91d66b9c0b78071b75b9e95f0, SHA-256 07D76E6369DFFAACC34DD46847F0DF1C075B74583CFE08D5ACAB84C0AD94141A.
