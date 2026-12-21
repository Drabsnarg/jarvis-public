# Next-candidate plan: v1.1.8 (planning only)

**Status, 2026-11-06: CJ authorized items 1, 2, 3, 4 and 9 plus two suggestions as v1.1.8, and they are built, awaiting Codex's audit (`50_HANDOFF/HANDOFF_20261106_v118_build.md`). Items 5 to 8 are v1.1.9 and stay unbuilt (`10_DOCS/DESIGN_v119.md`). D66 stays.**

Written 2026-11-04 by Claude Code (builder), docs-only, unattended. This is a plan, not a build order. It changes no code and authorizes no fix, tag or install. No code was changed or run to write it. Code anchors were checked at the current HEAD by reading.

"v1.1.8" is a working name for the first candidate after v1.1.7. It assumes v1.1.7 is installed, or that CJ has ruled it abandoned (roadmap 1-3).

**Sources:** Session B section 8 Phase F, Session C sections 7 and 8, addendum 1 RC-02 and ruling 1, addendum 2 sections 1 and 2, CJ's sign-off on RB-16, `RESUME.md`, and the v1.1.7 audits. Later documents override earlier ones (`10_DOCS/ARCHITECTURE_20261103/INDEX.md`).

## Readings taken

| Point | Reading | Why |
|---|---|---|
| "F-1/F-2 (bidirectional taint and per-file read logging)" | Plan **F-1, F-2 and F-3** | In the plans, F-1 is bidirectional provenance, F-2 is the `aitools_content` taint, and per-file read logging is **F-3 (K16)**, not F-2 (Session B line 567). Planning all three covers every reading. |
| "Any other D66-permitted fixes the plan names" | **F-4 (K2)** and the K3 part of F-5 | D80(a) names F-1 to F-4 as fixes under D66. The rest of F-5 is not candidate work: K4 is done, and K21 is outside this project. |
| One candidate or several | One plan, with a **cut line** | The brief asks for "the first candidate". See the cut line below. |
| Test IDs for L1, L2, K3 and F-4 | The plans give none, so names here are proposals | Only F-1, F-6 and the RB series have plan IDs |

## What must be true before any build

1. **CJ's explicit go**, naming which items. D66 stays in force. D80(a) makes F-1 to F-4 fixes under D66, and addendum 1 ruling 1 says F-6 does not wait for a D66 exception. Neither authorizes a build.
2. **v1.1.7 resolved.** K3 is held until after v1.1.7 by CJ's ruling. Any change under `20_SRC`, `30_SCRIPTS` or `40_TESTS` before that voids the v1.1.7 candidate (`jarvis_release.py:166-169`).

**Before item 8 (F-6) only:**

3. An authorized read of the items the plans left to the 1-6 read: the Ollama executable path and version, whether a tray or autostart instance already runs, `GET /api/version`, and that the file carries CJ's reported subject (addendum 2 section 2). The 2026-11-04 read did not cover these. If `ollama.exe` turned out not to be signed, D86 could never reach ready.
4. **CJ confirms the bound digest.** Session C section 8.1 step 5 says the interim digest is the value CJ confirms from the 1-6 read: `500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41`. That is what Ollama reports. The model files were not verified against it.

## Order, by risk and dependency

| # | Item | Risk | Schema change | Depends on | Size |
|---|---|---|---|---|---|
| 1 | L2, safe read of `recorded` | Very low | No | None | Small |
| 2 | L1, failure-safe shutdown | Low | No | Same function area as 1 | Small |
| 3 | K3, GUI README wording | Very low | No | v1.1.7 resolved | One line |
| 4 | F-4 (K2), `list_md` skips hard links | Low | No | None | Small |
| | **Cut line.** See below. | | | | |
| 5 | F-3 (K16), per-file read log | Medium | **Yes** | None | Medium |
| 6 | F-1 (K17-B), bidirectional provenance | Medium to high | **Yes** | Sets up P, which item 7 uses | Large |
| 7 | F-2 (K17-A, D77), `aitools_content` taint | Medium | No, beyond item 6 | Item 6 | Small to medium |
| 8 | F-6 (D86), resident brain | **High** | Check when designing | Items 3 and 4 of the list above; new native code | Largest |
| 9 | Rollback checks its expected tags | Low to medium | No | None | Small |

**Why this order.** The smallest, safest fixes go first, so they cannot be held up by the big ones. F-1 comes before F-2 because F-2 only adds to the provenance set that F-1 creates. F-6 goes last because it is the only item that adds new capability: new native Windows calls, a new launcher form and a new start-up path.

**The cut line, a recommendation for CJ.** Items 1 to 4 change no schema, so rollback from them stays code-only, like v1.1.7. Items 5 and 6 add schema, and that changes recovery (see "Recovery" below). The builder recommends deciding at the cut line whether to ship items 1 to 4 as v1.1.8 and items 5 to 8 as the next candidate. Each extra candidate pays for its own full gates, which is the cost of splitting. Item 9 was added on 2026-11-05 and changes no schema, so it can sit on either side of the line. CJ decides.

## Work items

Every item also needs its gates (next section). Every item touching `20_SRC` regenerates the seven service pins with `30_SCRIPTS/repin_services.py`, changing `registry.json`'s `sha256` values only.

### 1. L2: concurrent read of `recorded` can raise

- **Scope:** reading `Core.recorded` while another thread appends raises `RuntimeError`, because it is a `deque` (`core.py:73`). Production has no reader; tests do, such as `test_heartbeat.py:40`. Give readers a snapshot taken under a lock. `list(c.recorded)` alone does not solve it.
- **Files:** `20_SRC/jarvis_engine/core.py`; test readers under `40_TESTS`.
- **Tests (proposed):** a stress test that reads during a worker pass, based on `70_LOGS/audit_v117_probe.py`. It must fail before the fix.
- **Acceptance:** 2,000 reads during constant appends give 0 errors. The 1,024 cap still holds. Durable SQLite rows are unchanged.

### 2. L1: shutdown can leave the DB open and services running

- **Scope:** if `sup.stop_all` or `project_dispatcher.close` raises, the DB stays open and remaining services are not stopped. If startup and bookkeeping both fail, the startup error survives only as chained context (`core.py:383-401`). Make one failure-safe path that tries every step and always closes the DB.
- **Files:** `core.py`; `40_TESTS/test_core_cleanup.py`.
- **Tests (proposed):** the three injected failures from the first v1.1.7 audit: `stop_all` raises, `project_dispatcher.close` raises, and start and bookkeeping both fail. Also one service's stop raising while the others still stop.
- **Acceptance:** each new test fails on v1.1.7's `core.py` and passes after the fix. DB closed in every case. The original startup error is visible, not just chained.
- **Reachable route to prove:** `supervisor.py:186` logs through `Core.log`, so a locked DB can raise there. The audit read this and did not reproduce it.

### 3. K3: GUI README hard-link wording

- **Scope:** `20_SRC/jarvis_gui/README.md:150` says the guard cannot tell a hard link from a normal file. Later code refuses multiply linked Board documents, so the sentence is out of date. Correct the wording only.
- **Files:** that one file. It sits under `20_SRC`, so it is a code change for the qualifier.
- **Tests:** none needed. Read the changed text back (Session B line 569). Before writing, check the sentence against `project_guard.py` so the correction claims only what the code does.
- **Acceptance:** read-back. `jarvis_gui` is a pinned package, so run `repin_services.py` without `--write` to see whether the pins move, and re-pin if they do.

### 4. F-4 (K2): `list_md` should skip hard-linked files

- **Scope:** `list_md` accepts regular files without checking the link count (`project_guard.py:184-189`). Skip entries where `nlink` is not 1. LOW hypothesis.
- **Files:** `20_SRC/jarvis_engine/project_guard.py`; a test file.
- **Tests:** the K2 fixture test (Session B Part I section 1b).
- **Acceptance:** a hard-linked `.md` is not listed. A normal file still is.

### 5. F-3 (K16): per-file read log

- **Scope:** add a `ReadEvent` row in the same transaction as `agent_tool_use`, with canonical path, file ID, SHA-256, size and outcome. Refusals are logged too. No content is logged.
- **Files:** `grants.py:234-238`, `db.py` (expand-only migration, new schema version), `agent_tools.py`, new tests.
- **Tests (plan's acceptance):** every read and every refusal in fixture tests gives exactly one `ReadEvent`, with path and hash matching an outside measurement, and no content.
- **Acceptance:** that test, plus a migration test from schema 22, plus a check that A7's per-file logging claim can now be made. Hashing on each read needs a size limit agreed at design.

### 6. F-1 (K17-B): bidirectional delegation provenance

- **Scope:** Session C section 7, replacing Session B's F-1 row. Carry a provenance set P `{classes, taints, source_projects, version}` everywhere a run's context goes. It only ever grows within a lineage, and never collapses to `sensitive`. Six changes:
  1. `delegate` stores the parent's P in `agent_delegation`.
  2. `_run_task` and `agents.run` seed the child with it.
  3. Each finished run saves its P in a `task_provenance` row.
  4. `job_result` tags the parent with the union.
  5. Checkpoints save P.
  6. Legacy rows load as `unknown_provenance`.
- **Files:** `agent_management.py:157-200`, `agent_work.py:93-100`, `agents.py:701-711,742,764`, `agent_tools.py:309-313`, `job_checkpoint.py:9-22`, `db.py` (expand-only).
- **Tests:** **F1-T1** to **F1-T6**. **F1-T7** waits for Phase 5-D.
- **Acceptance:** zero provider attempts on the fake free-cloud and fake Claude paths in F1-T1 and F1-T2, across a checkpoint and restart (F1-T3), with flipped classes (F1-T4) and legacy rows (F1-T5). F1-T6 is the regression for the blocked child read.

### 7. F-2 (K17-A, D77): `aitools_content` taint

- **Scope:** `read_folders` on the AITOOLS volume adds `aitools_content` and the project ID to P. `lanes.allowed` honours Session C section 7's rule: allowed kinds are `{local}` only, because no project holds D77 authority yet.
- **Files:** `agent_tools.py:112-115`, `lanes.py:20,68-82`, `wrapper.py:154,166`.
- **Tests:** Session C's F-2 acceptance. Claude enabled on a fake runner, and an agent that read AITOOLS content: zero Claude attempts, refusal `refused_class`. A non-AITOOLS sensitive read still allows Claude.
- **Acceptance:** that test. **F-1 and F-2 together are hard gates** before any free-cloud enablement and before any Claude enablement for any agent (Session C line 357). Neither item enables anything.

### 8. F-6 (D86): resident brain, one work package

**F-6 is one package: autoload, bounded reply check, no fallback and the honest unavailable state.** No "F-6a only" completion claim may be made (addendum 1 ruling 1). The full binding object and evaluation gate stay in Phase 2.

- **Default model.** `default_config.json:12` changes from the `llama3.1:8b` placeholder to `qwen3:8b`, and its note cites D86. This is a shipped-default change, delivered only through ADR-114.
- **Autoload.** Session C section 8.1: rule check (a CJ-written `resident:autostart=off` wins, and pause blocks). Then the local switch under `rule=D86`, the service, model present, digest, warm. JARVIS never pulls a model. A dedicated writer accepts only `rule='D86'`; `local.switch` stays CJ-only (`local.py:20-28`).
- **Bounded reply check.** One fixed probe through the real `wrapper.call` Chat path, with a small `max_tokens` and a deadline. It is mandatory before ready. A non-empty reply means ready. It is never written to Chat history. RB-09 must fail on empty or timed-out replies.
- **No fallback.** Chat uses only the resident, in any mode. `brain.apply`'s `auto` branch (`brain.py:341-342`) is not used for lane `chat` (`chat.py:443`, `wrapper.py:170-175`).
- **Honest unavailable state.** Chat says *"My resident model (qwen3:8b) isn't available: <plain reason>. I won't use another model."* and offers Retry now. Reason codes are Session C section 8.2's as amended: `ollama_binary_changed` is removed, and the RC-02 and addendum 2 codes are added.
- **Launcher.** A fourth fixed form, `launcher.start_ollama()`: `[pinned_exe, "serve"]` only, minimal environment with `OLLAMA_HOST=127.0.0.1:11434`, own Job Object (`launcher.py:115`).
- **Authenticode.** New `authenticode.py`, `WinVerifyTrust` through ctypes, one locked handle for the hash, the checks and the launch. Checked before every start and on the 5-minute re-check. **No approved binary hash is pinned, and CJ never re-pins one.** The publisher record is in a new `ollama` section of `registry.json`, with the exact full subject DN from addendum 2 section 2, `policy_version` 1. `registry.py:54` rejects unknown top-level keys, so this needs a format change.
- **Exact-file offline cache.** Addendum 2 section 8.5.1. When revocation status is unavailable, a start proceeds as `offline_warn` only if this exact file (raw SHA-256, size, DN, policy ID) passed a full online check before. HMAC-protected, DPAPI key, outside `backup_state.ROOTS`, never in a backup. It is a cache identity, not an approved hash. DPAPI use is new to this repo.
- **Files:** `default_config.json`, `registry.json`, `registry.py`, new `authenticode.py`, `launcher.py`, `local.py`, `brain.py`, `chat.py`, `wrapper.py`, `core.py`, the GUI's Chat state, `10_DOCS/OUTBOUND_INVENTORY.md` if the inventory changes, new test files.
- **Tests:** **RB-01 to RB-06, RB-08 to RB-12; RB-07a to RB-07e, RB-07c-DN and its control arm, through both launch and listener paths; RB-13 to RB-15; RB-16a to RB-16s; T-B1 (= RB-08) and T-B5 (= RB-12).** T-B2 to T-B4 and the evaluation gate belong to Phase 2.
- **Refusal rule, as CJ's sign-off rules it:** for RB-16o, the model-digest case, start-up, version and tag checks may run before refusal, with zero chat or generate requests. Every other refusal case keeps zero spawn and zero requests.
- **Acceptance:** all the above pass. Fixtures are real binaries, and no test certificate is added to any trust store (addendum 1 line 194). Separately, an authorized installed-state check plus a bounded real Chat acceptance settles live readiness (Session C line 412).
- **Known limits to carry forward:** the listener path proves the file, not the memory image. It covers the executable, not its libraries. Same-user code could forge the cache. Cache entries do not expire.

### 9. Rollback checks its expected tags (CJ, 2026-11-05)

- **Scope:** `rollback-jarvis.ps1` takes an expected current tag and an expected target tag, and refuses on any mismatch before it stops the task. Today it has no target parameter: it re-reads `current` and picks the target itself (`jarvis-deploy-lib.ps1:280-286`).
- **Why:** it closes M3's residual race, where the target could change between the playbook's final recheck and the script's own read. CJ did not adopt a D8 branch for v1.1.7, so that case stays "stop and report" until this exists.
- **Files:** `30_SCRIPTS/rollback-jarvis.ps1`, `Invoke-JarvisRollback` in `30_SCRIPTS/jarvis-deploy-lib.ps1`, new tests under `40_TESTS`. The next recovery playbook passes both tags.
- **Tests (proposed):** a wrong expected current and a wrong expected target each refuse with zero change: task not stopped, nothing restored, `current` unmoved. Matching tags run as today.
- **Acceptance test:** Codex's D8 drill (`60_AUDIT/AUDIT_20261105_p03_p07_recheck.md`, task 8). On a disposable root, force a history-write failure plus a put-back failure, leaving `current` a verified v1.1.7 and history unchanged. Then run the actual rollback path and confirm the DB is preserved, v1.1.6 starts and `previous` is v1.1.5. Also force an unknown `current` and an unrepaired `history.json.tmp`, and require refusal.
- **Not for v1.1.7:** any `30_SCRIPTS` change voids that candidate. Whether a later playbook covers the D8 case stays CJ's decision, after this passes.

## Gates for the candidate

Any missing, failed or unverified gate blocks release (Session B section 10.2). Nothing here is waived.

| Gate | Evidence |
|---|---|
| Full clean-copy suite at the exact SHA | Total, passed, skipped, failed, exit code, log path |
| Staged D4 suite at the exact SHA | Same reporting. The test count goes up, so the tag's `Tests:` line changes. |
| Every skip explained | No applicable protected test skipped. The three file-symlink tests need Developer Mode, so plan for that run again. |
| Security, isolation, migration, backup/restore, rollback gates | Each with evidence. Name the expand/contract stage for items 5 and 6. |
| Free-cloud and Claude guards | F-1 and F-2 in the candidate with tests passed, if the release could enable either lane |
| **Different-model audit** | Exact READY at the final SHA, with tests re-executed. Claude builds, so Codex audits. One audit of F-1 to F-4 and F-6 (Session B line 572). |
| Every finding fixed and rechecked | At the final SHA |
| Immutable annotated tag | `Audit:` and `Tests:` lines, on a commit containing the audit |
| **CJ approval** | Fresh, immediately before install, bound to exact hashes, target, material state, evidence and recovery plan. The approval request in `10_DOCS/RELEASE_v117_INSTALL_RUNBOOK.md` is the template. |

## Recovery: what this candidate changes

- **P-03 does not cover this release.** It is pinned to v1.1.7 to v1.1.6, and a new playbook is needed. Its section 12 expiry needs CJ's reading first (see `10_DOCS/RELEASE_v117_INSTALL_RUNBOOK.md` step 2c).
- **With items 5 or 6 the schema changes, so rollback always takes the data-restored path.** The rollback restores data whenever the schema result differs (`jarvis-deploy-lib.ps1:216-219`), and an older engine refuses a newer DB. So P-03's paused branch would become the normal route, and everything written since install would move aside. The new playbook must say so plainly, and that is the main reason for the cut line.
- **Items 1 to 4 keep schema 22,** so rollback stays code-only.
- **Rollback from F-6** brings back the fallback exposure and the placeholder default. Session B calls this R-std: every fix only narrows behaviour, so the prior release restores the old behaviour with known exposure.
- The new playbook needs its own drill, different-model review and CJ signature. The drill harness in `70_LOGS` can be adapted, with CJ's authorization.

## Suggestions outside the plans

These are not named in any plan, so they are not in the order above. CJ may add or drop them. They came from the v1.1.7 runbook and the P-03 drill.

| Suggestion | Why |
|---|---|
| Print `Database` in `rollback-jarvis.ps1:23` | P-03 has to infer the path from folders, because the wrapper drops the value |
| Restart the engine, or report more loudly, after a D6, D7 or D8 failure | Jarvis is left stopped on the old release, and no playbook covers it |
| Make `HEALTHY: NO` a non-zero exit | Today the installer exits 0 (`jarvis-install-lib.ps1:533-535`) |
| Add a P-03-style read-only report as a real script in `30_SCRIPTS` | `P03_POST_CHECKS.py` sits in `10_DOCS` only because `30_SCRIPTS` is frozen |

## Not in this candidate

K5, K13, K9 and K11's live part stay open. The 2-A to 2-D foundations, the PEE, the self-change work (D85) and every other Phase 2+ item stay behind D80(b) and CJ's lift of D66.

**Not authorized. D66 stays. Building starts only on CJ's explicit go.**
