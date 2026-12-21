# Phase 0 ground-truth audit — 2026-10-17

## Verdict

**NEEDS CORRECTIONS.** The code inventory and architectural diagnosis are largely sound, and the onboarding diff is within scope. Release qualification, recovery, task security, absent-drive behavior, and executable verification instructions need correction before this becomes the Phase 1 build contract.

Audited HEAD: `615f3b9`; original-code baseline: `4b80f92`. Auditor: Codex. Verified working directory `T:\010_AITOOLS\JARVIS-ENGINE` and volume label exactly `AITOOLS` using `Get-Volume` (required elevated read after sandbox access denial). Read RESUME, newest handoff, ground-truth document, every tracked Python file, requirements, .env.example **names only**, ignore rules, legacy CLAUDE.md, README, full available `git log --all --stat`, and the requested architecture/boundary/shared references. No code, rules, RESUME, or sibling project was edited. No packages installed, app network calls, or Claude calls made. External reads were the two billing pages; GitHub push is the authorized end-of-session operation.

Locations below refer to `10_DOCS/PHASE0_GROUND_TRUTH_20261017.md` unless another file is named. Findings concern the planning document; proposed functionality is not treated as implemented.

## Findings

### F1 — HIGH — Annotated tags do not establish tested releases; updates and rollback are incomplete

**Location:** lines 209–212 (f.2), 257–263, 284.

**What happens:** The proposal accepts an annotated tag and a clean tree, but neither establishes passing tests or a READY audit for that exact commit. It proposes tags rather than explicitly qualified GitHub releases. `git checkout --detach <tag>` and the requirements path have no explicit working directory after the initial `git -C ... fetch`; following these commands from T: could operate in the source repo. Updating before stopping the running engine can mix old processes with changed files/dependencies. Rolling back only the checkout does not restore the mutated shared venv or account for a migrated database.

**Expected / recommended fix:** Define a release qualification record tying a release/tag to an immutable commit and passing checks plus the audit; refuse arbitrary tags, drafts/unqualified releases, and a moved tag. Use explicit C: working directories for every operation. Stop the task before switching, validate the candidate and dependencies before restart, and specify failure recovery. Retain the previous dependency environment and state a compatible database rollback/backup policy. Pinning requirements alone does not make the previous environment reappear.

**Evidence / confidence: CONFIRMED** by reading the exact deployment sequence and its gate. No updater exists to enforce additional conditions. Verification after implementation: reject an annotated but untested tag; deploy an approved release from a T: current directory without any T: change; inject dependency/startup failures and demonstrate previous-version recovery. No such deployment was run here.

### F2 — HIGH — Shutdown recovery and SQLite durability are absent from the contract

**Location:** lines 210–213, 252, 259–263; `core/memory.py:6–30`.

**What happens:** No SQLite journal/synchronous policy, interrupted-migration handling, integrity response, or unexpected-host-shutdown test is specified. Task restart settings address process failure but do not establish clean restart after power loss or at logon. The code uses ordinary SQLite transactions without explicit journal pragmas. This is a missing guarantee, **not evidence that the DB is corrupt**; DELETE journaling is a valid SQLite mode.

**Expected / recommended fix:** Specify and verify the chosen journal mode (WAL or an explicitly justified rollback journal), durability settings, connection closure, and local location of DB/journal/WAL/SHM and logs. Specify safe startup and migration recovery, single-instance behavior, and clean restart at CJ's logon with T: absent. Do not automatically discard a damaged database or recover against T:.

**Evidence / confidence: CONFIRMED** omission by source inspection. Executed the real `core/memory.py` with only its `core.config` dependency replaced by a scratch DB path: one event committed, `PRAGMA journal_mode` returned `delete`, `integrity_check` returned `ok` (`70_LOGS/audit_phase0_probe.py` and `.log`). This verifies ordinary insertion only. Future proof: interrupt a writer on disposable C: data, restart with T: absent, check integrity and previously committed rows; validate actual host restart/logon separately. A killed process is not equivalent to physical power loss; any stronger durability claim remains UNVERIFIED until a controlled disposable-data host test.

### F3 — MEDIUM — Task identity is named but privilege and launch behavior are underspecified

**Location:** lines 210–215.

**What happens:** “CJ's Windows user” does not explicitly rule out elevated execution. The task proposal uses At startup / whether logged on or not, whereas the requested recovery behavior includes restart at logon. It omits explicit executable, arguments, C: working directory, environment setup, duplicate-instance policy, and a check that API keys are absent from the task environment. Proposed `jarvis.env` secrets must not reintroduce the rejected Anthropic key; SMTP credentials are a separate issue.

**Expected / recommended fix:** Specify CJ's account at normal/least privilege, highest privileges disabled, never SYSTEM, and an At logon trigger consistent with initial while-home operation. Document any additional startup trigger separately. Set absolute C: interpreter/entry point/working paths, local environment and output paths, and prevent overlapping instances. Remove the Anthropic key declaration/example and exclude inherited Claude API-key authentication from the engine launch. Do not log secret values.

**Evidence / confidence: CONFIRMED** by the proposed task text and `core/config.py:7–9`. Future test: inspect the registered task XML and runtime identity/privilege, restart at logon, and verify key **presence flags only** and local output destinations. No scheduled task or host configuration was inspected here.

### F4 — MEDIUM — Absent-drive behavior lacks a quiet-state acceptance test

**Location:** lines 201–207, 253, 259–263.

**What happens:** The document acknowledges that the desktop cannot distinguish laptop-mounted from unplugged, but specifies only change events and hot-plug timing. It does not define initial absence as “not mounted here,” or ensure missing-volume probes do not flood logs, alerts, or service restart paths. A 30-second discovery poll is appropriate; repeated failures treated as outages are not.

**Expected / recommended fix:** Define a normal absent state, emitted once on transition/initialization, with display wording “not mounted here” when the node exists (GUI remains Phase 2). Continue bounded discovery without an error/retry storm. Test startup absent, long absence, mount, unplug during a read, remount with a different letter, and duplicate matching labels. Keep SQLite/logs/recovery local throughout. The boundary plan also requires tolerant reads of locked/invalid status files; carry that contract into the watcher when it begins reading them.

**Evidence / confidence: CONFIRMED** omission; no mount code exists today. Future proof: fake-volume transition tests plus a host run with the drive absent for 30 minutes, inspecting bounded event/alert counts and normal supervisor operation. Laptop vs unplugged cannot be inferred from the desktop alone.

### F5 — MEDIUM — Restructure prerequisites, path edits and proof steps are incomplete

**Location:** lines 158–186, 249–251; `skills/tracker/skill.py:45`; script docstrings and TTS instructions.

**What happens:** T-e0 requires a temporary-path env override that current config does not implement; that change is scheduled later in 1.2. T-e1 says “with 20_SRC on the path” without a runnable setup. T-e3 refers to unchanged T-a2 commands using `scripts\...` and root imports, which break after the move. If voice scripts are changed to import `core.config`, they also need `20_SRC` import setup. The actual tracker error response and script usage strings contain old script paths, while the claimed README references do not exist (`README.md` is only a title). Separate move commits before path fixes leave intermediate commits broken. Rollback restores tracked paths, not ignored generated data or dependency environments.

**Expected / recommended fix:** Keep the ranking “after characterization tests, early Phase 1.” First provide test isolation (patch the imported constants in tests, or implement the override before T-e0). Explicitly create `20_SRC`, `30_SCRIPTS`, and `40_TESTS`; the four git mv commands are otherwise valid. Pair dependent moves/path fixes in working commits. Give exact PowerShell environment/import setup and updated script commands, correct all live usage strings, and test console launch plus scripts/config/model/data paths, not just router/tracker tests. Preserve the legacy CLAUDE file verbatim. Revert complete working commits newest first and explain ignored-data limitations.

**Evidence / confidence: CONFIRMED** from imports/path expressions and the proposed ordering. The root calculation after moving config really needs one extra parent; main's sibling imports work when launched by absolute script path. `test_stt.py` currently imports no project modules, so changing its sys.path is optional cleanup, not a functional dependency. No move was performed. Post-move proof must include the same behavioral tests and path checks, compile, clean committed state, and history-follow check.

### F6 — MEDIUM — “Exact tests” are not fully executable or isolated, and overwrite hazards are omitted

**Location:** lines 37–41, 56, 73–78, 142; `scripts/make_test_tracker.py:35–43`; `scripts/download_piper_voice.py:26–35`; `skills/tracker/skill.py:53–89`.

**What happens:** T-a3 is a Python expression without interpreter/import/output assertions. T-a2 writes `data/` on this T: checkout and unconditionally recreates any existing test workbook; “test” in the filename does not prove it contains disposable data. Repetition also accumulates DB events, so “one tracker_add row” needs a baseline/delta or fresh DB. T-a5/a6 are abbreviated instructions, not complete commands/prerequisites. The API-drift probe at line 41 installs only Piper despite other imports and required model assets. The downloader writes directly to final filenames and skips any existing file, so an interrupted download can be retained as if complete. Corrupt workbook/missing sheet/save failures other than PermissionError escape; SQLite failure after the workbook save leaves an appended row despite failed command completion.

**Expected / recommended fix:** Supply exact commands with prerequisites and assertions; for example T-a3's interpreter command must import route and print/assert the result. Stage an isolated checkout and fresh test data under `70_LOGS` for this audit, or on disposable local C: storage for later authorized runtime tests, so the audit never creates root `data/` or `.venv/`. Never overwrite preexisting test data silently. Assert workbook cells and DB event deltas. Include the existing overwrite/partial-download/error boundaries in inventory and characterization coverage; recommend temporary download + validation before final-name promotion when voice work is authorized. Replace “Nothing touches T: today” with “no explicit drive reference; actual writes follow code location.”

**Evidence / confidence: CONFIRMED** exact code paths, not executed workbook/network failures. Current source-root DB and tracker paths target T: here. Future tests: isolated fresh workbook/DB success; repeat invocation; missing/corrupt/wrong-sheet/locked workbook; DB failure after save; interrupted download using a local fixture source. No package installation or network download was attempted.

### F7 — MEDIUM — Rare-call policy lacks the required per-call count and purpose logging

**Location:** lines 222–228, 245–265, 278; constraints table lines 137–143.

**What happens:** The document correctly warns that engine calls share interactive usage, and excludes calls from Phase 1. It never requires an auditable count and purpose for **every** future Claude invocation. No existing call wrapper or usage logging exists. The proposed limit-exhaustion loop would also intentionally spend CJ's shared allowance without a stated budget.

**Expected / recommended fix:** Record Q6 as decided: no Anthropic API key; rare subscription `claude -p` calls through one wrapper. Require purpose, invocation identifier/count, timestamps and outcome for every attempt including failures/retries, without sensitive prompt contents. Phase 1 gate: zero calls; Phase 3 gate: every call accounted for and bounded by a call policy. Prefer injected limit responses for failure handling; reserve any live exhaustion experiment for a specifically authorized bounded budget.

**Evidence / confidence: CONFIRMED** by complete code and proposal inspection. Future proof: wrapper tests assert count/purpose on success, timeout, failure and retry; compare recorded invocations with a controlled caller fixture. No Claude call made here.

### F8 — MEDIUM — Record CJ's decisions instead of retaining rejected host and 24/7 assumptions

**Location:** lines 3, 17, 201–207, 230–238, 273–278; `RESUME.md` host assumptions are also stale context for the builder.

**What happens:** Q1, Q2/Q3 and Q6 are still open. The cloud remains runner-up, 24/7 operation is assumed/treated as gate-critical, and the mini PC is absent. These conflict with the current audit brief, even though the draft preceded the decisions.

**Expected / recommended fix:** Record Q1 approved as specified; desktop hub chosen, while-home operation first, extend later; normal absence when T: is elsewhere; cloud rejected. Keep mini PC and iMac Pro VM as future portable-host possibilities subject to native mount visibility, not current deployment work. Store host/data configuration outside code rather than baking in DRABSNARGS-PC or a fixed T: letter. Record Q6 decided, and reflect it in ENGINE_NOTES and the next builder RESUME update. No renewed decision from CJ is needed.

**Evidence / confidence: CONFIRMED** comparison with the explicit CJ decisions in this dispatch. This is a documentation correction, not permission to implement the engine.

### F9 — LOW — Summary line count and history inference overstate the evidence

**Location:** lines 14, 51–52.

**What happens:** The 16 Python files contain **432 physical lines**, not approximately 330; their individual inventory counts already add to 432. There are six commits reachable at baseline, and twelve at audited HEAD, so the baseline qualifier should remain explicit. No deletions alone cannot prove a scaffold never existed: removed code can occur inside a modified file. A negative claim about unavailable/deleted refs cannot be proven from this clone.

**Expected / recommended fix:** Correct the total. Say no Alexa/Lambda/Node scaffold occurs in the available reachable history, supported by the actual complete file inventory/history inspection, rather than the no-deletions inference.

**Evidence / confidence: CONFIRMED** counted all tracked Python lines; ran baseline rev-list count, full all-ref log/stat and historical path list, and deletion log (empty). Available history contains README, this Python skeleton, and onboarding/docs only. One local main and origin/main, no tags/stash; no scaffold found. No claim is made about unreachable GitHub history.

### F10 — LOW — Legacy-rule review invents one retained item and overstates some conflicts

**Location:** lines 101–116, 173; old `CLAUDE.md:18–29,33–47`.

**What happens:** K5's sheet name and ten columns are in code, not the old CLAUDE.md. That file does not mandate a flat layout; X2 describes existing code organization. WSL is mentioned as an unresolved voice placement question, not a command to use WSL. Python 3.14 versus an installed 3.12 is an environment mismatch/open choice, not itself an AITOOLS rule violation. “Items 2–6” includes the SDK migration suggestion, which constraints 1–4 and 6 do not preserve. SDK adoption is a future option, not a locked rule to carry forward implicitly.

**Expected / recommended fix:** Separate explicit old rules, observed layout, and inferred environment assumptions. Remove K5 as an old-rule claim; retain tracker schema in code. Preserve K1–K4; the shared master already preserves honesty/small tested steps/one action, and the architecture reference preserves separation/routing/retrieval/SQLite. Explicitly park the SDK suggestion pending Q6-compatible evaluation rather than silently treating it as locked. No essential safety rule otherwise appears dropped.

**Evidence / confidence: CONFIRMED** direct comparison with all 47 legacy lines, the master builder rules, README and constraints 1–11.

## What works

- **CONFIRMED:** All sixteen tracked Python files independently compiled under direct `python` 3.12.10, exit 0; bytecode redirected to `70_LOGS/audit_phase0_pycache`. Evidence: `70_LOGS/audit_phase0_compile.log`. Initial `py -3.12` failed with “No installed Python found”; direct interpreter succeeded. Future instructions should allow this host's launcher-registration issue rather than assume the interpreter is missing.
- **CONFIRMED:** Every per-file Python line count and substantive code description is accurate apart from qualifications above. Text console, token router, one tracker skill, SQLite input/tracker events, swappable text I/O and hardware scripts exist. All six dependencies are unpinned and absent in the available interpreter (checked module availability without importing app code). No automated suite exists.
- **CONFIRMED:** No Claude/subprocess invocation exists in app code. `ANTHROPIC_API_KEY` is read only in config and unused. .env.example has that one name. No embedded credential found in reviewed code, no literal Windows drive path or `/mnt/` path, and no delete operation. Dynamic source-relative writes, workbook overwrites and model downloads remain real operations despite no literal T: string. No secret values were opened.
- **CONFIRMED:** Diff against `4b80f92` contains only four numbered-folder .gitkeeps, new AGENTS, new RESUME, the document/handoff, and exactly two appended ignore lines. Existing Python, requirements, example env, old CLAUDE and README are unchanged. Only `70_LOGS/.gitkeep` is tracked there; audit logs are ignored. Project AGENTS matches the shared master ignoring CR-at-EOL. No earlier audit was relied upon as proof.
- **CONFIRMED:** The billing conclusion matches both directly fetched sources on 2026-10-17: [subscription use of Agent SDK and claude -p](https://support.claude.com/en/articles/15036540-use-the-claude-agent-sdk-with-your-claude-plan) and [monthly API credits, particularly its claude -p FAQ](https://support.claude.com/en/articles/17154008-monthly-api-credits-for-max-and-team-plans). Plan authentication draws on subscription limits; API-key usage uses the separate credits. The draft explicitly addresses sharing CJ's interactive allowance. Actual plan tier, authentication and task operation were not tested.

### Constraint cross-check

| Constraint | Independently checked result |
|---|---|
| 1 | PARTIAL as documented: generic registry is reasonable for this size; tracker constants live in core. Importing the registry eagerly also imports openpyxl. |
| 2 | MATCH: deterministic token routing; no LLM/local LLM. |
| 3 | SQLite core exists; schema/version/error/response logging and explicit close incomplete. “Partial” reasonably describes proposed engine needs beyond the constraint's short wording. |
| 4 | Retrieval absent; no calls currently send any DB. Missing future feature, no present stuffing violation. |
| 5 | Missing; old scaffold claim false. |
| 6 | Current env loading satisfies JUA's env-only provision; CJ's stricter Q6 supersedes any permission to use an API key. |
| 7 | Personality absent, deferred to Phase 6 correctly. |
| 8 | Supervised processes absent, Phase 1 correctly. |
| 9 | Task cards absent; schema in Phase 1, call use later is consistent. Builder RESUME is not an engine task card. |
| 10 | No builder-driving code exists. Source-relative writes mean running here can write T:, correctly recognized in f.2 but contradicted in table wording (F6). Proposed no-git/read-only boundary is sound intent, unimplemented. |
| 11 | Rules decide current behavior; compatible. |

The Phase 1 scope fits the architecture gate and this small skeleton: local SQLite, mount detection, supervisor, alert and deployment, no GUI/voice/digests. The 500–800 line estimate remains a hypothesis, not an acceptance condition. Preserve openpyxl for the retained console/tracker and characterization tests even if the standalone engine does not import it; “stdlib plus dotenv” must not imply it can run the existing tracker without openpyxl. Add F1–F7's acceptance checks rather than expand the phase into deferred features.

## What could not be checked

- Full imports, router/Excel/console execution and hardware behavior: dependencies absent and installation forbidden. Only compilation and the explicitly isolated real-memory probe ran. Proposed tests are assessed statically, with corrections in F5/F6. The Piper API hypothesis remains **UNVERIFIED**; settle against a chosen pinned version with full prerequisites and a real local model when voice testing is authorized.
- DRABSNARGS-PC Python/Claude login, least-privilege task operation, SMTP delivery, mount/unplug transitions, releases/updater, task startup and recovery: absent implementation or host access. Tests that settle them are identified in F1–F4. No mail, task registration, app network operation, or physical-drive action was performed.
- Crash/power-loss durability: normal scratch DB integrity does not prove it. No power was interrupted, and nothing was tested destructively on T:.
- Remote-only/unreachable history and actual subscription exhaustion: not tested. Available history and directly retrieved billing policy are the evidence, not a guarantee about future policy or runtime limits.
- A path/size/mtime snapshot can support “no observed changes” in an otherwise idle run; it cannot prove every write attempt was prevented or attribute unrelated concurrent builder changes. Pair that gate with watcher path/operation review, isolated fixtures and read-only enforcement tests.

## Can Q1 and the restructure be applied next?

**Q1: yes, by the builder; already authorized by CJ.** Move the unchanged legacy file to `10_DOCS/LEGACY_CLAUDE_20260525.md`, copy the shared builder CLAUDE.md unchanged, and create ENGINE_NOTES with K1–K4, architecture references and the current decisions. Verify legacy content/history and master equality with Windows-compatible comparisons. Keep project-specific notes out of the master copy. No code execution/deployment approval is implied.

**Restructure: conditional, after Q1 and F5/F6 are corrected.** Establish isolated characterization tests first, define runnable pre/post commands, then move with working path fixes and updated usage strings. Run the behavioral/path/compile checks and review the complete diff; maintain a clean committed rollback point. The recommended “early Phase 1, after tests” ranking is justified. Do not execute the draft sequence unchanged or treat restructure success as evidence the engine is deployment-ready.
