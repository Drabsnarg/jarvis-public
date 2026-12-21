# P-03 draft 5 and P-07 draft 2: different-model re-check

## 1. Verdict

**NEEDS CORRECTIONS**

P-03: NEEDS CORRECTIONS. Resume authority is removed, but the restored-state report overstates completeness and the clone's no-hooks claim is not enforced.

P-07: NEEDS CORRECTIONS. Its bounded restart scope is appropriate, but its final task-state gate fails open on a read error; its failure inventory also needs one correction.

Runbook: NEEDS CORRECTIONS. The cache clearer can traverse a junction at a tree root before the subsequent scan, and approval/recheck ordering is contradictory.

Audited HEAD: `cd3c922537d95257b46fc76274b63967998615a4`.

Reviewer tool: **Codex**. Model name exposed by the session instructions: **GPT-6**, OpenAI, not Claude. Requested reasoning effort: high. **UNVERIFIED:** A more specific runtime model SKU/version is not exposed; no exact deployment identifier can honestly be attested beyond GPT-6. No other model or subagent performed this review. Builder: Claude Code (Opus 5.5), per the handoffs.

**CONFIRMED:** Working directory is `T:\010_AITOOLS\JARVIS-ENGINE`; T: volume label is exactly `AITOOLS`. File reads and command execution worked; GitHub network access worked through `git pull --ff-only`, which returned `Already up to date.` HEAD above is the post-pull SHA. Initial index was empty. Existing untracked Aider files/cache and `da` were left alone. Both required diffs were empty: `b11a4a75..HEAD` for the four helpers, and `2b4f0a8..HEAD` for `20_SRC`, `30_SCRIPTS`, `40_TESTS`.

### Reviewed identities

**CONFIRMED:** All requested identities match; there was no substituted HEAD text. Paths below are relative to the project. The four helpers remain at the specified pin `b11a4a75c6d78205323ac3266cee905781aeea16`.

| File | Reviewed Git blob |
|---|---|
| `10_DOCS/RECOVERY_PLAYBOOK_P03_ROLLBACK_v116.md` | `c58af5923f0fd282cf86f75de5c297ae46a3e865` |
| `10_DOCS/RECOVERY_PLAYBOOK_P07_FAILED_APPLY.md` | `bdd30e3865e18cddb8caadd7b83255b5453c9b50` |
| `10_DOCS/RELEASE_v117_INSTALL_RUNBOOK.md` | `d7a761907222579c6324286fecce921355cfa5a2` |
| `10_DOCS/RECOVERY_CLEAR_T_CACHES.ps1` | `1d4d00d21a11b9bd0a462c502689c91b7d6ddee5` |
| `10_DOCS/RECOVERY_TOOLS_PREFLIGHT.ps1` | `0bf835bc377b26d27637deb4669f580901111c27` |
| `10_DOCS/P03_POST_CHECKS.py` | `dc14d79caf078e9d503090243470b1f5451e7f64` |
| `10_DOCS/P03_RESTORED_STATE_REPORT.py` | `dc57916e19c7652d0ee7f5cb6b3cbf923065a2ff` |
| `10_DOCS/INSTALLED_STATE_CHECK_1-6.py` | `0d64fbc609b8e571289ebec4c1a0a40afa0bf72f` |
| `30_SCRIPTS/rollback-jarvis.ps1` | `63629901f8d06360e0223af059104fc03b6a9279` |
| `30_SCRIPTS/jarvis-deploy-lib.ps1` | `33de9b8440fab3d5dde6c10833aedfa2a5383fe0` |
| `30_SCRIPTS/jarvis_release.py` | `f6e2d62d7a2186a9a000184b2becc39b94d2b6ca` |
| `30_SCRIPTS/manager-recovery.py` | `280d1bb9a3a0cdaabefe95eb8c64129bbb54db55` |

**CONFIRMED:** `30_SCRIPTS` tree is `0442d368ae7654a232845df26a90fa26c42484ee`; `20_SRC` tree is `2a5cceb7f5f23531e931719346dd3a83f1ad87d7`. Working hashes of the four recovery scripts match their blobs. The installer working hash is `df95b4deef7aeacdcb2a6f768207a5e8def4a287`.

Confidence vocabulary: **CONFIRMED** means exact text/code inspection, hashing, or the stated independent read-only/in-memory probe. **UNVERIFIED** means not exercised independently. **HYPOTHESIS** identifies a conditional scenario, not an observed host incident. No finding alleges poisoned caches or actual data loss. References without a revision prefix mean Audited HEAD. P-03, P-07 and runbook abbreviate the three document paths above.

## 2. Earlier findings and requested clarifications

| Finding | Status | Evidence and remaining issue |
|---|---|---|
| H1 | PARTLY RESOLVED | P-03:27,284-319,323-325,414 expressly ends restored recovery paused and lists whole-restore effects. The report addresses every named category, but its completeness/error reporting is inadequate (N2). No resume is authorized. |
| H2 | PARTLY RESOLVED | P-03:61-84 and preflight:65-138 add effective clone/candidate checks. Runbook:54-76 adds T: clear/scan. Interpreter and installed-cache limits are disclosed. The no-hooks guarantee is incomplete (N4); clearing has a separate boundary defect (N1). |
| M1 | PARTLY RESOLVED | P-03:431 now correctly says a release subsequent to v1.1.7, removing the original next-release problem. The retained-previous clause still has a pre-activation ambiguity; task 6 below reports it without changing CJ's wording. |
| M2 | PARTLY RESOLVED | Post-checks:28-52,97 expose node restrictions; P-03:231,262,276-280 distinguishes liveness/dashboard response from readiness. P-03:310-319 explains preserved restrictions without authorizing resume. The blanket assertion about any own pause preventing health is incorrect (N8). |
| M3 | RESOLVED | P-03:120,187-210 and runbook:20,353-374 implement the requested exclusive window and final gated recheck and disclose the remaining race. This is procedural mitigation, not atomic target binding; task 4 gives limits. |
| M4 | RESOLVED | P-03:118,175-178,232,266-279 and post-checks:91-96 derive private listener expectations from recorded enabled/port state. An alternate port must be added as instructed. |
| M5 | RESOLVED | P-03:117,252 accepts preservation of only the original DB-set members. Report:235-257,308 handles missing/damaged failed DB and reports comparison unavailable. Live missing-DB recovery remains unexercised. |
| M6 | RESOLVED | P-03:373-388,424 explicitly describes unknown/mixed state, best-effort reversal, retained marker and no retry. This agrees with `backup_state.py:153-175` and `jarvis_release.py:594-654`. |

**CONFIRMED Q8:** P-03:113,166-184,195-198 and runbook:419-422,451 count exact `.db` basenames, excluding WAL/SHM/zip, and stop on ambiguity. The final check binds the basename, not the backup's bytes; replacement with the same name is within the disclosed maintenance-window limitation, not independently prevented.

**CONFIRMED Q18:** P-03:28,115 deliberately excludes an intentionally paused/killed, otherwise readable broken v1.1.7. This is CJ's accepted restriction; resuming it to qualify is not permitted.

**CONFIRMED Q19:** P-03:414-416 now distinguishes forbidden additional manual changes from the restore's own effects. The old resume exception has been removed.

**CONFIRMED, earlier handoff's four refinements:** (1) There is no configurable bind field: `20_SRC/jarvis_gui/private_access.py:23,35-37` has enabled/origin/port/hash/revision and specifies loopback. Recording actual listener address is appropriate. (2) A failed dashboard mark also survives code-only rollback: restore is skipped at deploy-lib:216-218 and core:232-248 honors the mark. (3) Readiness/reconciliation now informs CJ's separate decision, since P-03 ends paused. (4) Omitting the optional heartbeat wait is conservative; P-03:276 correctly calls a failed immediate heartbeat check unconfirmed liveness. A healthy startup can still fail that check; no retry/start is thereby authorized.

## 3. New findings, highest severity first

### N1 — HIGH — Cache clearing does not guard tree roots before traversing them

- **Location:** `10_DOCS/RECOVERY_CLEAR_T_CACHES.ps1:36-45,62-71,97-108`; runbook:63-65,357-358.
- **What happens:** `Get-CacheFolders` tests that `20_SRC`/`30_SCRIPTS` are containers, pushes them, and enumerates their children. Only the children are tested for reparse points. A junction at either starting directory is therefore followed. The checkout check does not reject reparse components either. Deletion happens before ScanT, so a later failed scan cannot undo deletion of caches in an external target.
- **What should happen:** Every traversed component, including repo ancestors and both starting directories, must be a plain directory within the authorized checkout before any clearing.
- **Evidence:** Exact traversal and deletion path above; retained `test_clear.ps1:72-87` tests junctions *inside* `20_SRC`, not a junction replacing `20_SRC` itself. Independent read-only inspection shows the actual two tree roots currently have `Directory` attributes, so this review found no live escape and deleted nothing.
- **Confidence:** **CONFIRMED** missing root checks and conditional out-of-tree deletion path by inspection; **HYPOTHESIS** that such a junction exists on a future run. This is a boundary defect present before the operation, not solely a change during the scan/import race.
- **Smallest fix:** Validate all path components and both source-tree roots before building the plan, then verify containment again before deletion. Add a disposable-root test replacing each tree root with a junction and assert the external canary remains untouched.
- **Additional limit, CONFIRMED:** Extension plus untracked status is not proof a file is a rebuilt cache. `Get-CacheFiles:82-86` accepts any plain `.pyc`, even an orphan with no tracked source; the harness deliberately uses text `x` as cache content (`test_clear.ps1:14-16,27-29`). It cannot delete arbitrary non-`.pyc` entries in a stable validated cache, but it can delete an irreplaceable file misnamed `.pyc`. Restrict accepted names to disposable caches associated with tracked source, and state the residual provenance assumption. No such live orphan was established here.

### N2 — MEDIUM — A partial restored-state report can say comparison is complete

- **Location:** `10_DOCS/P03_RESTORED_STATE_REPORT.py:181-189,210-220,260-289,309-314`; P-03:294,304-306.
- **What happens:** `comparison` becomes `complete` whenever the failed DB opened, even if whole sections return `could not be read`. The backup's readable/absent/damaged status is discarded. These section errors do not cause a nonzero exit. Counts also do not detect same-count row changes or equal-sized substitutions of pending requests; they are not an exhaustive reconciliation of other post-backup effects.
- **What should happen:** The report must distinguish available, partial and unavailable evidence; failed sections or an unreadable backup must never be summarized as complete. A successful report must not imply all effects are known merely because counts match.
- **Evidence:** An independent in-memory invocation of the exact helper's `build` with two SQLite `:memory:` DBs printed `partial-comparison-label= complete` and `grants-section= could not be read (OperationalError)`. A same-count changed `approval_item` produced `row_counts_that_differ={}`. No files or real DBs were created/read by the probe. `pending` aggregates states and `row_counts` compares only counts; neither compares individual approval identity/content.
- **Confidence:** **CONFIRMED** logic and in-memory counterexamples. **UNVERIFIED:** Whether a real retained schema-22 DB contains any such uncertainty. The absent-table probe models a partial readable DB; it does not establish that a normal schema-22 restore lacks tables.
- **Smallest fix:** Aggregate section/backup status into an explicit partial/unknown result, fail or require a stop on section errors, and document same-count/content limitations. Use privacy-preserving identity/change comparisons where completeness is claimed. Keep the paused end state. Helper changes require a new reviewed pin.

### N3 — MEDIUM — P-07's final task-state check permits a start after a failed read

- **Location:** P-07:156-164, especially `-and $tsk -ne 'Running'` at :160.
- **What happens:** `Get-ScheduledTask` has no `-ErrorAction Stop`/checked result here. A missing task or a nonterminating query error yields empty task text; empty is not `Running`, so the start branch remains eligible. Earlier successful preflight does not establish that the final read succeeded. `Start-ScheduledTask` also lacks `-ErrorAction Stop`, so the pasted block can continue into wait-start after a start error, though that subsequent command is read-only.
- **What should happen:** A final query failure must stop before the one permitted start. The task must freshly exist and have an explicitly acceptable state.
- **Evidence:** Independent evaluation of the exact boolean condition, with all other checks passing and `$tsk=''`, returned `True`. This probe evaluated only the condition; no task commands ran. P-07:99,150 promises a present stopped task and no action if the recheck fails.
- **Confidence:** **CONFIRMED** fail-open condition; **HYPOTHESIS** a missing/transiently unreadable task at execution.
- **Smallest fix:** Obtain and validate one task object inside a fail-closed try/catch, reject unknown/absent/running state, and use `-ErrorAction Stop` for the start. Verify with mocked final-query and start failures on a disposable fixture.

### N4 — MEDIUM — Empty Git template does not enforce the clone's no-hooks claim

- **Location:** preflight:159-162; P-03:68; inherited by P-07:38 and runbook clone setup.
- **What happens:** `--template=` omits template hooks, but these Git invocations do not override an inherited `core.hooksPath`. A globally configured post-checkout hook can execute at checkout, before `Assert-ExactClone`. Git attributes/filters and Git's executable remain trusted external inputs too. A clean clone afterwards does not prove no hook ran.
- **What should happen:** The documented no-hooks control must disable hooks for clone/checkout themselves, or disclose the additional executable-input trust boundary.
- **Evidence:** Exact command arguments above contain no `core.hooksPath` override. The retained test only counts `<clone>/.git/hooks` (`test_preflight.ps1:24-25`), which does not inspect or override an alternate hooks path.
- **Confidence:** **CONFIRMED** missing enforcement by command inspection; **UNVERIFIED** whether this host has an alternate hooks path. No external Git configuration or hooks were read or run for this review.
- **Smallest fix:** Explicitly disable hooks for both Git operations and control executable checkout filters, or require/document verified trusted Git configuration. Test an external synthetic post-checkout canary with no production access. This finding does not allege an actual malicious hook.

### N5 — MEDIUM — Approval checklist depends on a block that immediately runs Apply

- **Location:** runbook:345-371,573-582.
- **What happens:** Step 9 requires approval before step 10, yet the approval checklist requires step 10's final recheck to have printed all expected values. Step 10 is to be pasted as one block and immediately runs Apply on passing checks. Following all these instructions literally leaves no point to see the required result and then complete approval before Apply.
- **What should happen:** The exact approval must be reviewable and complete before the authorized mutation, with revalidation afterwards if needed.
- **Evidence/confidence:** **CONFIRMED** ordering contradiction in those lines. **UNVERIFIED:** No real approval/install session was exercised.
- **Smallest fix:** Provide a read-only final-check phase for completing approval, followed by the existing repeated fail-closed check immediately before Apply; make the checklist refer to the first phase. Preserve the exclusive window and single-use rule.

### N8 — MEDIUM — An unrelated node's own pause does not prevent dashboard health

- **Location:** P-03:119; P-07:103.
- **What happens:** Both say any `own_pauses` entry would keep health from reaching 200 and require escalation on that basis. A pause on an independent job or service does not pause the dashboard. This can unnecessarily block recovery from an otherwise supported state, or misdescribe a legitimate partial pause as inevitable health failure.
- **What should happen:** Preserve and report all restrictions, while distinguishing those that prevent the dashboard from starting from restrictions on unrelated components.
- **Evidence/confidence:** **CONFIRMED** by `core.py:178-184` and `control.py:80-84`: pause is checked on the named node and its ancestors, not every node. Registry dashboard's parent is `jarvis`; `server.py:260-261` returns 200 when the dashboard answers. A paused sibling is therefore not in that dependency path. **UNVERIFIED:** Real paused-sibling startup/health acceptance.
- **Smallest fix:** Limit the health-prevention assertion to dashboard/ancestor restrictions and continue to save all other restrictions for CJ. This does not authorize resuming any paused node.

### N6 — LOW — D7 manager failure does not imply the companion zip is absent

- **Location:** P-07:75; `30_SCRIPTS/manager-recovery.py:36`.
- **What happens:** The row says a complete DB with no `.manager.zip`. The script renames the completed bundle to `.manager.zip` and only then removes its work directory. If that removal raises, the script returns failure even though the companion already exists. The row's restart decision remains conservative because preconditions require fresh state and no restore is allowed.
- **What should happen:** Inventory should allow absent, partial/incomplete, or already-completed companion/work artifacts according to the failure point; never infer usability from existence.
- **Evidence/confidence:** **CONFIRMED** operation order and generic error exit at manager-recovery:89-92; **HYPOTHESIS** post-rename directory-removal failure on a real run.
- **Smallest fix:** Say companion/work-folder state depends on where snapshot failed; list and retain it, without using it as a recovery input in P-07.

### N7 — LOW — No explicit next review date

- **Location:** P-03:429-431; P-07:263-267; Session B:788.
- **What happens:** Both provide expiry and a dated review history, but no explicit next review date, although section 10.3 requests expiry *and review date*.
- **What should happen:** Record the review scheduling field without silently changing either CJ-set expiry.
- **Evidence/confidence:** **CONFIRMED** document text. **Smallest fix:** Add a distinct review-date field; the owner can choose it. This report does not choose or amend an expiry.

## 4. Answers to tasks 2 to 9

### Task 2 — H2, off-T: operation and executable inputs

**CONFIRMED:** The four recovery tools work from their own code location by inspection: rollback:18-22 resolves its library/tool; deploy-lib:271-309 has no repo-label requirement; release:65-85 resolves its own `20_SRC`; manager-recovery:13-16 resolves its source and release module. Destination guards still require safe non-AITOOLS data paths. No real C: clone or production run was performed.

**CONFIRMED:** This install/Apply path cannot use the proposed C: tools clone: install:39 derives repo from itself, install-lib:250-254 permits AITOOLS or the special bootstrap clone, but deploy-lib:126-127 unconditionally rejects a non-AITOOLS repo. The special `C:\Jarvis\source` exception is therefore inconsistent between preflight and actual deploy, as the earlier handoff reported. This is an existing D43 path defect, not evidence that T: Apply fails at that check. "Cannot leave T:" is shorthand for the verified AITOOLS volume here, not a universal drive-letter test.

**CONFIRMED:** Clone checks reject dirty/untracked/ignored files throughout the clone, reparse entries outside `.git`, and the listed Python candidates. ScanT checks all Git leftovers in the two trees as well as candidates, so it also rejects ordinary untracked executable files beyond the listed extensions. Neither makes the execution environment wholly pinned: N4, Python/site `.pth` and `sitecustomize`, standard/native interpreter dependencies, command resolution, and installed-release caches remain external inputs. P-03:84 and P-07:51 disclose the Python and installed-cache limits. `INSTALLED_STATE_CHECK_1-6.py:23-25` imports installed code before checking its manifest; moving the helper to a clone does not isolate that import. No claim of poisoned input is established.

**CONFIRMED:** Runbook classification is practically appropriate for install, recovery, qualify/stage/verify/schema, installed checks and CJ's installed doctor. It overstates the necessity for `run-test-suite.ps1` to remain on T:: that script can run from another checkout; it simply clones its own HEAD and logs relative to it (:20-21,53). Keeping it on the candidate T: checkout is a reasonable selection choice, with no new unsafe path found. The table omits the step-5 inline standard-library Python command (:224), Git and the pure PowerShell gates; under `-I -B` that inline command does not add T: imports. Describe the table as application tools rather than every executable. There is no demonstrated T: recovery-tool import path from `40_TESTS` or `70_LOGS` in these commands.

### Task 3 — H1, report coverage, privacy and retained files

**CONFIRMED:** Named categories are represented: grants/revocations (:107-119); local/brain/connectors and other settings (:31-44,75-104); lifecycle/team/profile tables (:136-140); agent/job schedules (:156-178); pending requests (:181-189); alerts/digest (:43,192-207); action/AI counts and other table counts (:210-232). Provider/lane flags are shipped config (`config.py:32,398-431`), reported by the installed-state helper:84-89, and backup config is checked but not restored (`backup_state.py:85,92-100`).

**CONFIRMED limitations:** N2 prevents treating this as an exhaustive safe-state certificate. Aggregate pending counts do not identify individual outstanding requests. Same-count table changes are omitted. `schedules:160` uses `MAX(ts)` where actual agent due logic uses the latest task by ID (`agent_work.py:39-46`); a backward clock can make their notions of last task differ (**HYPOTHESIS** occurrence). Schedule specs return `not read`/`unreadable` rather than establishing schedule equivalence. These are reasons to preserve unknowns for the separate decision, not to resume.

**CONFIRMED privacy behavior:** Scope, task text, details, token refs, verifier, password hash and ordinary setting values are not selected for report output. The report intentionally prints raw values for `SHOW_VALUE`/`SHOW_PREFIX`; it therefore does print some setting values, by design. It does not validate those values' types/enums before printing (`shown:71-72`), and schedule fields/private port are similarly returned without output validation (:103-104,153). An in-memory fake value in `brain:mode` was echoed, while `connector:key_senders` was redacted. **HYPOTHESIS:** A corrupted or deliberately contaminated allowed field could expose sensitive text; no actual secret leak was observed or secret read. The sentinel harness tests excluded sensitive columns, not every arbitrary malformed allowed field. Prefer validated enums/numbers and bounded model labels, with invalid values redacted.

**CONFIRMED retained-file behavior:** Failed DB/WAL/SHM and backup are hashed and copied, and only copies are opened writable (:235-257,308-319); no intentional write to those retained originals exists. Kept manager JSON is read directly (:143-153) and is not included in `retained_files_unchanged`. That flag covers hashes of the present failed DB members and backup DB, not all retained files, backup sidecars or manager trees. The live DB uses `mode=ro`, which can still create/update SQLite sidecars; the playbook itself acknowledges that SQLite behavior at :353. Temp copies contain plaintext Jarvis data and cleanup is normal-finally cleanup, not a crash-proof erasure guarantee. **UNVERIFIED:** Real-host byte/metadata/sidecar behavior.

**CONFIRMED:** Nothing grants a resume under P-03. Sections :27,286,308-319,414,427 expressly forbid it and leave the system paused. The table heading "before resume" at :220 and discussion of a separate future decision do not override these explicit prohibitions; renaming the heading to "paused end state" would remove stale wording. Code-only recovery starts a running-state engine as intended; that is not a global resume command.

### Task 4 — M3, gates and residual race

**CONFIRMED:** With the exact expected helpers and ordinary failures, the P-03 step-3 gate requires checked clone status, expected current/previous, verified target, expected manifest, one matching backup basename and no restore marker. Runbook step 10 captures clear/scan/check/qualify exit codes, requires all zero, expected current, a valid v1.1.6, absent v1.1.7 destination and expected tag commit. A returned failed clear or scan cannot enter its Apply branch. Python current/previous/verify exit codes are not individually captured, but their actual CLI failure paths print refusal/error rather than the required success strings (`jarvis_release.py:754` onward). Capture those codes too for clearer fail-closed diagnostics; no ordinary exact-helper refusal producing the accepted output was found.

**CONFIRMED:** Neither block proves every byte/material field unchanged. P-03 does not rehash the backup/zip, recheck its schema, or bind target selection inside rollback. Runbook checks do not constitute a second full 1-6/material-state comparison. A change after the corresponding read can pass; rollback selects again at deploy-lib:280-286, and installer imports while running. Both documents honestly disclose the race and impose exclusivity. The window is procedural, not an OS lock or defense against spontaneous disk damage. These residual limits do not undo the requested M3 mitigation. N3 is a separate P-07 failure-gate defect; N5 is approval ordering.

### Task 5 — First P-07 review and Session B compliance

**CONFIRMED by code inspection, not failure injection:**

| Section 3.1 row | Assessment |
|---|---|
| D6 current unreadable | Correct No: deploy-lib:148-149 stops before calling StopEngine. Unknown current and probably still running are appropriately qualified. |
| D6 stop error/timeout | Correct conditional: :151-153 wraps the exception; :316/319 can fail while the task still runs. Fresh not-running state is necessary. Not every stop error has a duplicated prefix: the table specifically explains the nested timeout failure. |
| D7 DB backup failed | Correct stopped-current branch, absent concurrent changes; release:471-497 can refuse before creating destination or leave a partial copy. Read-only backup may affect SQLite sidecars, so unchanged DB means logical data, not every byte/metadata of the set. |
| D7 manager snapshot failed | Restart eligibility is appropriate, and the message really reuses D6's `$cur`. Artifact assertion needs N6 correction. A retained plaintext work folder is correctly warned about. |
| D8 refused before change | Correct for release:380-390's handled pre-mutation refusals. Full matched backup has already been made under this attempt's preconditions. |
| D8 retarget failure, put back | Correct for :396-403,407-423 with a successful put-back. History temp can remain (:432-435). |
| D8 put-back failed/did not hold | Correct No. Current is not proven safely v1.1.6; P-03's successful-install trigger also fails. Unknown/unlisted cases stop. |

**CONFIRMED:** D5 promotion and scratch leftovers precede these rows; D9 alone marks the new release failed; shortcut/command/tray changes follow successful deploy (deploy-lib:145-188,244; install-lib:514-530). Handled D8 history-write failure gains no committed v1.1.7 switch row. With the recorded earlier history, previous remains v1.1.5 after putting current back to v1.1.6. Read-error/closed-window/crash cases without matching console evidence are excluded, appropriately. The install log is attempted, not guaranteed: install-lib:546-550 catches log-write errors.

**HYPOTHESIS, correctly marked by P-07:86:** Task Scheduler's failure-restart behavior after a manual stop is not proved by repository code. The task has an at-logon trigger and failure-restart settings (`jarvis-task-lib.ps1:35-38`); the tray source contains no task-start call found by search. "Nothing restarts ... until next logon" should retain its qualification; Windows acceptance is unverified.

**CONFIRMED:** Session B:779-798's structure is present: ID/version P-07:7; observable trigger :53-64; pinned known target :22-51; steps :113-190; preconditions :88-105; forbidden actions :243-253; evidence/report/interim journal :231-241; rollback-of-rollback :255-261; expiry :263-267; approval/review :273-295. N7 is the missing explicit next review date. Signature is blank, so it is not yet an approved entry. This report supplies different-model review, not approval or a waiver of release gates.

**CONFIRMED scope:** Its sole operational recovery mutation is one `Start-ScheduledTask` of the existing task. It neither switches version, repairs, restores, resumes, nor retries. Extra restrictions, wait-start/health checks and rows 12-16 are read-only verification consistent with CJ's start-and-verify scope. The clone setup does create a scratch tools folder, as explicitly described; statements :111,257 that P-07 writes no file are too broad if applied to clone setup or normal engine writes. They do not authorize additional recovery mutations. The engine's ordinary writes are already disclosed at :111. No P-07 drill exists; retained tests do not prove a failed-Apply restart.

### Task 6 — Expiry as written, without changing CJ's ruling

**CONFIRMED:** P-03:431 no longer expires merely because v1.1.7 installs: its first clause explicitly says a release subsequent to v1.1.7. Its second clause does not explicitly state when the condition becomes active. The recorded present previous release is v1.1.5, not v1.1.6; evaluating "v1.1.6 no longer being the retained previous release" as a present-state expiry predicate could invalidate it before the attempt. Conversely, "no longer" can imply an earlier period when v1.1.6 was previous. The text supplies no explicit activation test. This is an ambiguity, not a ruling that it has already expired. A successful ordinary P-03 also changes previous away from v1.1.6, consistently preventing reuse. CJ owns the wording; this review neither rewrites it nor silently adds "only after install."

**CONFIRMED:** P-07:265 can expire before a later need if the attempt is abandoned first, or after v1.1.7 is installed and verified; those limits match its stated one-attempt purpose. It has no analogous retained-previous clause. Expiry because a pin changes or the date arrives can intentionally precede any recovery need in either playbook.

**CONFIRMED assessment of the two marked readings (:267):** Defining "installed and verified" as completion of runbook step 11 is a sensible operational interpretation because that step explicitly checks installed identity/integrity/health; it is not literally specified by CJ's sentence. Requiring a recorded CJ abandonment is a useful evidence rule, but "abandoned" in the sentence itself does not require a handoff entry. Neither marked reading can extend authority when the literal expiry has already occurred. **UNVERIFIED:** CJ's intended handling of such boundary cases. This report identifies the difference and does not decide the expiry terms.

### Task 7 — Clear-and-scan, continuation and cache recreation

**CONFIRMED:** In a stable plain tree, clearing is limited to direct plain `.pyc` members of `__pycache__` within the two trees, and deletes directories nonrecursively (:107-108). Foreign files/nested folders/tracked caches/descendant reparse points stop validation before deletion; loose candidates remain for ScanT. N1 explains why "never outside" and "only rebuilt" are not unconditional guarantees. Partial deletion on an IO error is possible and correctly disclosed by runbook:74.

**CONFIRMED independent read-only runs:** `RECOVERY_CLEAR_T_CACHES.ps1 -ListOnly` exited successfully and listed 104 `.pyc` files in five folders (73 engine, 12 GUI, 8 services, 8 prospecting, 3 scripts). `RECOVERY_TOOLS_PREFLIGHT.ps1 -Mode ScanT` reported STOP with 109 candidates and 104 Git entries. Nothing was cleared. No unapproved non-list clear was executed.

**CONFIRMED:** The shared runbook block :58-68 runs ScanT even after a clear error and prints both exit codes; it does not machine-gate the separately pasted step 3a/6 command. However :70-74,136,245 explicitly forbids proceeding on either error, even if the later scan succeeds. Thus a compliant operator must stop; the block by itself is not an automatic fail-fast chain. Step 10 captures both codes and gates Apply, so either failure prevents its mutation. Embedding step 3a/6 inside an equivalent gate would remove reliance on operator inspection; do not describe those separate commands as automatically gated.

**CONFIRMED by the inspected command paths:** Recovery/installer Python calls use `-I -B` (deploy-lib:24-31); the clean-copy runner sets `PYTHONDONTWRITEBYTECODE` and runs tests in its new clone (run-test-suite:22,53-66); D4 runs tests from its staged checkout (deploy-lib:83-108). No necessary self-induced recreation of T: caches before later installer imports was found. Installed/staged code may have its own caches, which is a different disclosed boundary. **UNVERIFIED:** All runtime behavior of every test/subprocess; no suite was authorized. Concurrent writers or changed hooks/interpreter behavior can still create a cache after scan. N4 is an additional unchecked executable source, not proof a cache actually appears.

**CONFIRMED for these tool import paths:** Leaving T:'s `40_TESTS`/`70_LOGS` caches outside the scan is appropriate: the four recovery tools add only their own `20_SRC`/`30_SCRIPTS`, and `-I` excludes current-directory/PYTHONPATH injection. The T: runner's Python test discovery is in a new clone, and installer's D4 discovery is in staging. Those tests do import their own `40_TESTS` helpers; that does not reach the existing T: test/log caches. This conclusion is limited to the listed commands and trusted interpreter/Git environment, not arbitrary execution from T:.

### Task 8 — CJ's D8 question: recommend a distinct, checked branch, not a trigger-only widening

**CONFIRMED current authority:** The D8 put-back-failed row is uncovered. Stop, take no pre-approved action and report. No P-03 change or recovery action was made by this audit.

**CONFIRMED code reading:** If a fresh trustworthy read establishes `current=v1.1.7`, the absence of a v1.1.7 history row does not prevent existing rollback:

1. `previous()` skips the current tag and walks successful switch history in reverse (`jarvis_release.py:458-467`). With intact recorded history and valid v1.1.6, it selects v1.1.6 even though v1.1.7 never entered history.
2. Rollback reads that current/previous, stops the task, finds the pre-v1.1.7 backup, and compares live/backup integrity-schema strings (deploy-lib:280-299,211-232). With v1.1.7 never started and both DBs `ok 22`, it skips restoration. It then switches to v1.1.6 and starts it normally. The complete companion is retained but unused on this code-only path.
3. Once current is v1.1.6, `previous()` skips v1.1.6. Since history gained no v1.1.7 row, it normally returns v1.1.5, **not** v1.1.7. A mere promoted v1.1.7 folder is not enough to make it previous.
4. If current is unreadable/unknown, rollback stops at R0 or cannot establish the required source tag (:280-283). Do not turn "unknown" into permission to guess, hand-retarget or restore.

**CONFIRMED required document differences:** Today's trigger requires success (P-03:91); section 7 expects a prior v1.1.7 `core_start`, and its after-previous predicate requires v1.1.7 (:223,227,237,278). Those are false in the D8 branch. The branch must instead require saved D8 failure evidence, fresh confirmed v1.1.7 junction and manifest identity, the existing stopped task/no surviving listener, verified v1.1.6 selection, one complete attempt-matched backup pair, healthy unchanged DB/pause state, no marker, an exclusive window and CJ's decision. It must record that v1.1.7 never started and that post-recovery previous is the pre-attempt earlier target, normally v1.1.5. The no-resume/no-retry rules remain. Do not infer changed data needs restoring solely from a failed switch.

**CONFIRMED limitation:** A D8 failure may reflect an unresolved history write, junction or filesystem problem. Retrying that failing primitive inside rollback is not guaranteed to succeed just because the DB pair is complete; an unsafe `history.json.tmp` can make switch refuse before changing current (release:387,428). Retain stop-on-failure behavior and require diagnosis/evidence of preconditions rather than bypass guards. Neither playbook currently authorizes that diagnosis to mutate state.

**Recommendation:** CJ should consider authorizing a separately documented D8 branch only for verifiably current v1.1.7 with all the above checks. Do not widen P-03 to unknown current, or only remove the installer-success clause. **UNVERIFIED:** Successful end-to-end recovery from this exact state. A separately authorized disposable drill must force history-write failure plus put-back failure, leave current verified v1.1.7 and history unchanged, then exercise the actual rollback path and validate DB preservation, v1.1.6 startup and previous=v1.1.5. Also force unknown-current and unrepaired history-temp cases and require refusal. The recommendation does not authorize execution; the decision is CJ's.

### Task 9 — Other safety issues and verified strengths

**CONFIRMED:** N1-N8 are the new findings. No CRITICAL defect was established. Existing disclosed interpreter/installed-cache trust limits, dynamic target selection, no-retry hazard, plaintext retained copies, non-atomic composite restore, absent live drill and excluded paused branch remain material limits; this report does not convert them into newly observed incidents. The installer bootstrap-clone mismatch is confirmed by code and already disclosed, not fixed here.

**CONFIRMED what works:** Whole-restore effects and the nine sanitizing rewrites agree with `backup_state.py:104-133,159-166`; data restoration is conditional, not forced (deploy-lib:214-218); failed marks survive a code-only rollback; conditional private-port predicates agree with GUI settings; the exact-backup-name count excludes sidecars; errors/interrupted restore stop and retain evidence; both playbooks forbid repeat recovery and shipping new code. All 25 PowerShell document blocks independently parsed with zero errors. Parsing is not execution evidence.

## 5. Evidence records and checks not performed

**CONFIRMED:** Both named handoffs and the previous audit were read. `70_LOGS/p03d4_test` exists. All five requested files were read: `test_preflight.ps1`, `mk_synth.py`, `preflight_test.txt`, `test_clear.ps1`, `clear_test.txt`. The retained logs report 28/28 and 31/31 respectively. Their harness assertions support the stated ordinary cases, but do not cover N1 root junctions, N3 failed final task queries, N4 external hooks or a complete failed-Apply recovery. They were not rerun.

**CONFIRMED:** Every SHA-256 entry in both handoffs was independently recomputed. All eleven committed-blob SHA-256 entries match their historical/current blobs, using raw `git cat-file blob` bytes to avoid CRLF conversion. Both first-handoff harness hashes and both second-handoff harness/output hashes match:

| Retained file | SHA-256 |
|---|---|
| `70_LOGS/p03d4_test/test_preflight.ps1` | `abeb3705e294fdbd0c75cfe633c9b6d769f73ea2c10e971e9fd24f40ceb1f439` |
| `70_LOGS/p03d4_test/mk_synth.py` | `9f2522491f6064896d492e0690560de10220aa2bc84e36adbe1a1f08155a3125` |
| `70_LOGS/p03d4_test/test_clear.ps1` | `7dc9f29ff9b4f95b8a38ca6ebd84e87aeaf9067856efb548c23f90f31185def0` |
| `70_LOGS/p03d4_test/clear_test.txt` | `da578f13f7592d9dc1c4bc22c2de568b53e671ec32850aa0ffc1f66f7534a55f` |

**CONFIRMED scope:** No access of any kind to `C:\Jarvis`, no credentials/DPAPI/secret inspection, no installer/rollback/drill/suite execution, no Mode Clone, no clearing/moving/deleting caches or tags, and no source/config/helper/playbook changes. Independent helper probes used only synthetic SQLite memory databases and an in-memory condition; they created no files. The only authored file is this audit. No scratch output was written. Git pull and the requested final report commit/push are the authorized Git mutations.

| UNVERIFIED item and reason | Exact check that would settle it, under separate authorization where required |
|---|---|
| Actual installed state, ports, task, data, backup integrity/provenance; production reads forbidden | Fresh authorized 1-6 read, private-port/node report, exact attempt-linked backup/zip validation and target-manifest check. |
| Real C: tools clone behavior; clone writes forbidden | Run corrected Mode Clone with trusted Git configuration in a permitted disposable C: parent, verify all pins and import resolution; first use no production data. |
| Cache-clear escape and orphan cases on disk; mutation tests forbidden | Disposable repositories with junctions at each tree root and ancestor plus an external canary; require stop before deletion. Include orphan `.pyc` with no source and require explicit rejection. |
| P-07 task/query/start failure handling and Windows automatic restart behavior | Mock query/start failures against the exact revised final block; separately force each D6/D7/D8 stop on a disposable root/task, observe scheduling through the restart interval and logon boundary, then start once and verify rows 1-11 and freshness. |
| Real retained-file privacy/immutability, WAL behavior, complete report categories | Revised-helper synthetic schema-22 fixture with every named category, same-count row changes, malformed allowed fields, missing backup/section, backward timestamps and WAL-only rows. Compare bytes/sidecar inventories of retained originals before/after; verify no sentinel leaks and partial evidence is never complete. A separately authorized representative real read would address real data scale. |
| Hook/filter exclusion | Disposable external post-checkout/filter canaries with supplied synthetic Git config; require zero execution during corrected clone/checkout and verify exact bytes. Do not use real hooks or secrets. |
| Final P-03/runbook gated blocks under changed target, IO errors and failed checks | Disposable/mocked block execution covering each failed check and controlled mutations between reads; assert zero mutation on failed gates and document the residual concurrent-change case. Include N5's approval ordering. |
| D8 rollback from v1.1.7 with no v1.1.7 history row | The task-8 failure-injection drill above, including previous=v1.1.5 after rollback and unknown-current refusal. |
| More specific exact runtime model ID | Runtime/session metadata supplied by the hosting application that identifies the executing model; no repository file can attest that identity. |

Neither playbook is signed by this review. No expiry or ID ruling is made, and no install or recovery is authorized.
