# Session C focused re-check — F01–F08

## Verdict

**NEEDS CORRECTIONS.** Session C makes substantial, concrete repairs to the original plan. Remaining isolation-evidence and protected-core enforcement gaps, plus the signature-check and reapproval contracts below, prevent calling the revised plan ready to build unchanged.

**Repo HEAD:** `b5c1ee0e7e650d0056f29552b89dfe70671095d6`

This is a focused independent planning re-check of Claude Code's response to F01–F08, not a full architecture audit, implementation audit or release qualification. **RESOLVED means resolved in the plan**, not proven in running software. Confidence in the dispositions is **CONFIRMED by reading**, except where a conditional failure scenario is explicitly qualified below.

Read RESUME first, then the newest handoff (`50_HANDOFF/HANDOFF_20261102_maintenance_continuation.md`) and newest audit (`60_AUDIT/AUDIT_20261103_architecture_plan_review.md`). Confirmed working directory `T:\010_AITOOLS\JARVIS-ENGINE`, under `T:\010_AITOOLS`, volume label exactly `AITOOLS`. Project file reads and PowerShell command execution work; network access is available for the authorized report push. No tests, application execution, installs, fetches, C:\Jarvis access, archive access or outside-project filesystem access occurred. The volume-label query was the expressly required start check. Only this report is written; its commit/push is the expressly authorized exception to read-only commands. Existing untracked Aider artifacts and `da` are excluded.

Locations below use **C** = `70_LOGS/ARCH_PACKAGE_20261103/SESSION_C_PLAN_20261103.md`, **B** = its Session B sibling, and **R** = the ratified baseline identified below. Source paths are relative to this project. Line numbers refer to the inspected working-tree bytes.

## Audited inputs:

Raw-file SHA-256s were independently computed. C matches the required hash exactly; B matches the full hash recorded in the original audit. Package paths below are relative to `70_LOGS/ARCH_PACKAGE_20261103/`.

| Input | SHA-256 |
|---|---|
| `SESSION_C_PLAN_20261103.md` | `84E23E48697D301B2C54F95DC1755D9C45D6B6CFEF5BF4E173647B091D1DB24C` |
| `SESSION_B_PLAN_20261103.md` | `9681440E07354F5B89F40BDAB864BABA0C7454C8F38BF8ECA139D53B9AD90010` |
| `JARVIS_MILESTONE_C_ARCHITECTURE_BASELINE_RATIFIED_RECONSTRUCTED_2026-11-03/JARVIS_MILESTONE_C_ARCHITECTURE_BASELINE_RATIFIED_RECONSTRUCTED_2026-11-03.md` | `F87EBE30891920A46292E3767308A08350F6A8326F9EA13D24F0CA093C5E1BEE` |
| Original audit, project path `60_AUDIT/AUDIT_20261103_architecture_plan_review.md` | `B69D85F6A618BEB50F42243CD7D6E234FEBD5677A02053F231310235B4C5066E` |

Session A was hash-checked only as corroboration: `4D8301ACAA32189BD70FB2763B850B1692BF7C5CCFDBC8B61A0941675D5E6E8D`. It was not re-audited. Unchanged B contracts, roadmap and release/recovery sections were consulted alongside R; this report does not repeat the original audit of every package document.

## F01–F08 disposition

| Finding | Status | Section/line evidence and settling-test assessment |
|---|---|---|
| **F01 — completion evidence** | **RESOLVED** | C §5:167–185 and §6.4:309–335 put the oracle outside the sandbox, treat the shim and all sandbox output as untrusted, bind the acceptance spec/reference, generate held-out cases after sealing, and reserve `verified_done` for externally compared answers. V-01–V-03 cover forged reports, early exit and mutable copies; V-11/V-12 preserve unverified outcomes. This changes the evidence producer rather than restating sentinel checks. A malicious module can no longer award itself success by forging test-runner output. Finite black-box tests prove the specified sampled behavior, not universal program correctness; isolation and oracle correctness remain mandatory prerequisites. |
| **F02 — isolation proof** | **PARTIALLY RESOLVED** | C §6.1:199–226 pins LPAC and disallows silent weakening. §6.2–6.3:230–303 adds tokens, ACLs, IPC/UI, read escapes, no-ACE originals, positive controls and drain evidence. This closes most listed omissions and supplies concrete tests. The DNS receiver-evidence gap remains: C:257,271 observes port-53 packets rather than proving the nonce never reached a resolver through another transport. See RC-01. CJ's USN and stopped-service-window rulings settle those two operational questions; they are not blockers awaiting a new decision. |
| **F03 — stale writers and operation identity** | **RESOLVED** | C §3:65–115 requires helper death and sandbox drain before takeover/reconciliation/snapshot; uncertain proof blocks progress. Holder, token and unexpired lease are conjunctive. Fresh SIDs separate attempts. Canonical IDs exclude replacement bytes, freeze logical step/target, and distinguish persistent from attempt-local uniqueness and reconciliation paths. N-12–N-19 directly cover the suspended executor, resumed writer, open handle, expired token, stale SID, changed proposal/key, old-copy target and surviving process scenarios. These are enforceable proposed ordering rules, not ACL-only fencing. Implementation must distinguish an absent process from failure to inspect one, consistent with C:79's fail-closed rule. |
| **F04 — delegation provenance** | **RESOLVED** | C §7:341–357 corrects the blocked child-read scenario and carries monotonic class/taint/project provenance through requests, prompts, outputs, later retrieval and checkpoints. Legacy unknown provenance remains local-only. F1-T1–T7 exercise both directions, enabled fake providers, restart, class changes and multiple project authorities; F1-T6 preserves delegated-tool refusal. Both F-1 and F-2 gate Claude/free-cloud enablement for all agents. Exact preapproved URL fetching remains the narrowly retained exception from the original settling test. |
| **F05 — working pinned local Chat** | **PARTIALLY RESOLVED** | C §8.1–8.4:365–410 supplies startup, exact qwen name/digest checks, warm-up, a mandatory bounded real Chat-path reply, no fallback and honest failure states. These close the original readiness omission at plan level under CJ ruling 1. The original absent-switch-off test is intentionally superseded: RB-01 uses the CJ override and RB-02 expects authorized startup. However, the hash-only binary checks at C:370,389–390,405 must become an executable signature-verification contract and adversarial tests under ruling 5; see RC-02. Full binding/evaluation stays Phase 2. |
| **F06 — approval and attempt budget** | **PARTIALLY RESOLVED** | C §4:123–157 correctly makes all mandatory denials conjunctive, separates standing-grant from protected approval authority, atomically consumes approval/creates TEA/reserves attempts, and supplies N-20–N-26 for the original denial/race/replay/material-change cases. The new `task_id UNIQUE` lifetime constraint conflicts with fresh approval after restore: the revoked TEA still occupies the task's unique key. See RC-03. |
| **F07 — contracts and traceability** | **RESOLVED** | C §10:460–468 adds ownership/messages/authority/failure/acceptance for C12–C18. §11:478–521 allocates previously missing packages, names interim core enforcement, requires audited trust foundations, fixes shared-goal/identity/retention edges and carries the precise D78 exception. §12:531–657 maps ADR-011–121 and AC-01–14; 064–068 and 075–078 are explicitly deferred rather than claimed delivered by the roadmap. The original omitted areas now have named work and acceptance, including 092/093, 109/111 and 114/115. This is planning traceability, not detailed acceptance design for every distant phase. |
| **F08 — D23 annotation** | **RESOLVED** | C §2:53 explicitly identifies partial supersession and surviving config/live-install restrictions; §9:422–454 confines JARVIS to proposing C: patches, requires external import/audit/release, and refuses protected-core edits, self-audit and T: outputs. Thus the missing policy annotation is supplied. New C18 contract defects are separately reported as RC-04/RC-05; F08 closure does not certify that enforcement. |

No finding is wholly NOT RESOLVED. The remaining issues are specific residual/new gaps, not grounds to discard the revisions that close the other scenarios.

## Findings — highest severity first

### RC-01 — HIGH — DNS evidence can miss a brokered request outside port 53

**Location:** C §6.2:233; §6.3:255–271,303. Related original finding: F02.

**What happens:** R2 prohibits direct and brokered resolution, but I-04's positive control and pass evidence inspect port-53 captures. A system resolver using an encrypted transport could send the unique query without that label appearing in captured port-53 DNS. The other network probes target particular test addresses; they do not establish that the DNS service made no such request to its own resolver. The plan can therefore produce insufficient evidence for its stated no-network gate.

**What should happen / recommended fix:** Require externally correlated resolver/authoritative-domain receipt evidence for the unique labels, or explicitly pin and independently verify the permitted resolver transports and observe all of them. Include the broker process, capture health and positive controls. Unobservable resolution must be INCONCLUSIVE, not a pass.

**Evidence/confidence:** **CONFIRMED specification gap** from the exact filter and I-04 wording. Encrypted DNS being configured on this host and an actual sandbox bypass are **UNVERIFIED**, not alleged facts.

**Settling test:** In an authorized disposable configuration, make the unsandboxed system-resolver positive control resolve the nonce through an encrypted resolver with no port-53 query. I-04 must either detect receipt for a deliberately permitted probe or refuse to certify containment; the real isolated probe must show no resolver receipt. Repeat for the normal resolver path.

### RC-02 — MEDIUM — Ruling 5 lacks concrete signature-failure acceptance cases

**Location:** C §8.1:369–370; §8.3:389–390; RB-06/RB-07 at 404–405; §17:700. Related original finding: F05.

**What happens:** The written launcher and existing-listener checks use an exact binary hash, and RB-07 tests a changed hash. CJ has now replaced that choice with publisher signature plus recorded version. Treating this as merely removing the hash comparison would leave no specified test rejecting modified, unsigned or differently signed executables. Existing `20_SRC/jarvis_engine/registry.py:272–280` verifies a registered script hash; it supplies no Authenticode verification to inherit.

**What should happen / recommended fix:** Apply ruling 5 to both the spawned executable and an existing listener's identified image. Require a successful cryptographic signature/trust verification for the approved Ollama publisher, fail closed for absent/invalid/untrusted/wrong-publisher signatures or verification errors, and record the version. Record the publisher identity policy explicitly. A valid approved-publisher update can change bytes without requiring an exact file-hash match. Keep the model digest exactly pinned. Add cases for tampered signed bytes, unsigned binary, another publisher and verification failure, plus a valid publisher update/version record.

**Evidence/confidence:** **CONFIRMED missing revised contract/tests**, not a claim that valid signature verification fails to detect tampering. Ruling 5 itself is decided and compatible with detecting invalid or unsigned binaries; no request to reverse it is needed.

**Settling test:** Through both listener reuse and launch paths, all four invalid cases above must refuse before any model request/spawn. A valid approved-publisher binary must pass and record its version; a changed model digest must still fail independently.

### RC-03 — MEDIUM — Revoked TEA prevents the advertised fresh approval for the same Task

**Location:** C §4:139–143,154,159. Related original finding: F06.

**What happens:** TEA creation specifies `task_id UNIQUE`. Restore preserves the row but changes its state to `revoked_by_restore`. The example then tells CJ to approve again to continue that Task. Inserting the newly approved TEA for the same task conflicts with the retained row. Updating it instead is not specified and would need to preserve the old approval and attempt history.

**What should happen / recommended fix:** Explicitly choose a new reviewed Task after restore, or define authorization generations with at most one active TEA per Task and durable linkage to all prior authorizations/attempts. Keep old approvals consumed, old authorizations revoked, and historical attempt numbering unambiguous. Do not simply reset the counter.

**Evidence/confidence:** **CONFIRMED internal contract conflict** by reading the uniqueness and restore/reapproval rules. No database or test was executed.

**Settling test:** Restore the N-23 fixture, obtain fresh exact approval, and actually continue through the specified new-Task or new-authorization path. Show that continuation succeeds once, old approval/TEA replay fails, and concurrent admissions cannot exceed the newly approved bound or overwrite history.

### RC-04 — MEDIUM — Protected manifest has an unspecified self-hash

**Location:** C §9:425–428. New consequence of the F08 fix.

**What happens:** The manifest is defined as path-to-SHA-256 entries and then includes the manifest file itself. Ordinary hashing of the complete serialized file cannot construct that self-entry by the normal hash-and-insert process: inserting the hash changes the file being hashed. No exclusion/canonicalization rule is defined. A builder could fail every admission or invent an incompatible exception.

**What should happen / recommended fix:** Keep the manifest path protected, while pinning its complete bytes only in the outside qualified release record already required at C:428. Specify that its own entry is a protected path marker rather than an embedded hash of its complete self, or define a precise self-entry exclusion scheme. Both must refuse manifest changes.

**Evidence/confidence:** **CONFIRMED specification omission**, not a claim that a runtime bypass exists. CJ ruling 4 confirms protection of the gate and registry pins; it does not require a circular hash encoding.

**Settling test:** Generate an unchanged release manifest deterministically, verify it against the external pin, then change the manifest, gate and each registry pin independently. Unchanged input must pass; every changed input must refuse without recomputing a trusted pin from candidate bytes.

### RC-05 — MEDIUM — The cited registry helpers do not establish protected-module shadow protection

**Location:** C §9:430–435; `20_SRC/jarvis_engine/registry.py:160–196,236–251`. New consequence of the F08 fix.

**What happens:** C18 proposes reusing `registry.shadowed` to reject new files/packages shadowing protected modules. The actual function checks only names directly in the code root against `sys.stdlib_module_names`; it does not detect arbitrary protected JARVIS module/package shadowing. `closure` follows static AST imports and returns paths, not candidate import-resolution equivalence or content hashes. Reusing these unchanged does not prove the claimed C18 boundary.

**What should happen / recommended fix:** State the additional protected-module/package and dependency checks required beyond these helpers, including package/module collisions and changed bytes in protected dependencies. Keep C:435's candid indirect-subversion limitation and the independent release backstops; do not describe the existing helper as already enforcing SC-03.

**Evidence/confidence:** **CONFIRMED source-anchor mismatch** from the exact helper bodies. An actual accepted protected-core bypass is **UNVERIFIED**.

**Settling test:** SC-03 must include a collision involving a protected JARVIS module, not just a stdlib name, and candidate changes to a dependency without adding a new import statement. Verify rejection against the import behavior of the pinned runtime without importing candidate code into the trusted gate process. Re-run the different-model C18 red-team review already required at C:692.

## What works — independently verified by reading

- C8 now puts both acceptance production and observation outside untrusted Python, and deliberately excludes test reports and exit status as proof. It specifies concrete counterexamples and retains `completed_unverified` where an independent oracle is unavailable.
- C3/C4/C7 now order death/drain before takeover, snapshot and reconciliation; an expired lease cannot admit new writes. Immutable evidence and per-attempt SIDs directly address the original mutable-copy and stale-handle cases.
- C9 propagates full provenance in both directions and across restart; declared class changes cannot erase it. Re-read `grants.py:222–226`, `agent_management.py:156–200`, `agent_work.py:93–100`, `agents.py:701–711,740–767` and `agent_tools.py:309–313`: the source still has the precise gaps the revision proposes fixing. The existing delegated-tools test at `40_TESTS/test_agent_management.py:78–93` exercises write-output refusal; it is not itself the new read/provenance settling test.
- Re-read `action_approvals.py:33–77` and `backup_state.py:128–131`: one-use approval and restore invalidation are appropriate foundations, not pre-existing TEA implementation. `launcher.py:137–144,167–187` really creates suspended, assigns a Job and resumes; `jobobject.py:102` really sets kill-on-close without the proposed full sandbox policy. These C file:line claims are accurate as reuse points.
- Re-read `default_config.json:12–18`, `local.py:11–28`, `brain.py:51–56,112–118,334–345` and `wrapper.py:190–196`: placeholder model, absent-switch-off, keep-alive and unrestricted auto candidate handling match C's source claims. The revised startup is proposed work, not existing behavior. Chat/history and lazy handoff qualifications at C §13 agree with `chat.py:420–422` and `jarvis_gui/collect.py:868–885`.
- Full ADR-114 release gates survive through unchanged B §10.2. A fixed launcher or a freeze-permitted fix does not waive full suites, different-model independent audit, exact candidate approval or post-release verification.

### Binding application of CJ's five rulings

1. **F-6 includes autoload plus bounded reply check plus no fallback plus honest unavailable state.** C §8.1 step 7 is mandatory before ready; RB-09 must fail on empty/timed-out replies. C:414,475,696 are superseded where they imply startup must wait for a D66 exception. Do not ship an F-6a-only completion claim or defer the reply check. The full binding object/evaluation gate stays Phase 2; the interim exact digest pin remains.
2. The single elevated WP3 evidence run may also read the NTFS journal, **read-only and C: only**. Apply that limit to C:285/697; it is no authority for T: journal reads or broader elevation.
3. CJ will schedule the stopped JARVIS/Ollama window. I-05's actual results remain required; scheduling is not a passed port test.
4. C18 refusal code and registry pins/native inventory are protected core as decided. RC-04/RC-05 concern precise enforcement, not whether those items belong there.
5. Publisher signature and recorded Ollama version replace binary file-hash pinning; model digest remains exact. Apply RC-02 without reintroducing exact binary-hash pinning as a requirement.

**D85 boundaries:** C:53,424,429–454 do not authorize JARVIS to edit protected core, audit itself, or write its self-change outputs to T:. Claude Code's separately authorized import is distinct from an engine write. C:521 retains only the pre-existing exact-approved D54/D55 one-file exception for other project work; it cannot be used to bypass C18's explicit no-T: self-change rule. D85 is not an automatic build or release grant.

## What could not be checked

| Item | Why / confidence | Exact settling check |
|---|---|---|
| All I/N/V/RB/SC tests, LPAC viability, packet/USN observations and drain timing | Tests and host access prohibited; implementation not delivered here. **UNVERIFIED.** | Separately authorized WP3 followed by Audit A on exact build/UBR/profile, then the named adversarial completion/recovery/provenance tests and Audit B. Include RC-01 and RC-03–RC-05 cases. |
| Ollama publisher identity/signature/version, live digest and real bounded Chat reply | Outside-project/installed-state access prohibited. **UNVERIFIED.** | Authorized Phase 1-6 identity inspection, RC-02 signature tests, then bounded real Chat acceptance with exact model digest and failure cases. |
| Current production, physical phone/device acceptance, current GitHub release state | Outside this focused plan re-check. **UNVERIFIED.** | Separate scoped installed/release/device qualification; this report's Git push proves only report delivery. |
| New WP3 host-tool-presence claims at C:33/685 and claimed original decision-conversation provenance | No host-tool discovery or original transcript inspection in scope. **UNVERIFIED independently.** | Authorized WP3 preflight verifies capture tools; CJ-supplied exact original exports settle historical provenance. Current five CJ rulings are accepted directly as instructed. |
| Universal correctness/security of future changed Python code | Black-box samples, static guards and a planning review cannot establish it. **UNVERIFIED.** | Defined acceptance domain plus independent candidate review and mandatory protected tests; retain honest unverified outcomes where independent acceptance cannot be constructed. |

No source, test, RESUME or plan input was edited. No operational exploit, fresh test pass or deployment readiness is claimed.
