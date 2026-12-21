# Architecture plan review — 2026-11-03

## Verdict

**NEEDS CORRECTIONS.** The plans preserve the ratified release gates and identify real source gaps, but their completion proof, isolation proof, delegation-taint coverage and stale-owner handling are not sufficient for a builder to claim safe, independently verified execution. These are findings about the architecture plan; no implementation, live compromise or test failure is claimed.

**Repo HEAD:** `709be4749000031495558a6eedf5f0e28fd2a559`

Reviewer: Codex, independently reviewing Claude Code's planning output. This is a different-model planning review, not release qualification or an independent execution of the proposed tests. The precise runtime model SKU is not independently attested here.

## Scope and evidence method

Read RESUME first, then the newest handoff and audit, both `20261102_maintenance_continuation.md`; also consulted the maintenance independent review. Confirmed the working directory is `T:\010_AITOOLS\JARVIS-ENGINE` and T: has the exact volume label `AITOOLS`. File access and PowerShell command execution work. Network access is available; read-only public Microsoft documentation research was used for Windows security semantics, and the final audit push is separately authorized by CJ.

The present instruction overrides AGENTS.md's normal requirement to execute tests: **no tests, application code, installer, benchmark, local-model call or host inspection was run**. No git fetch, installation, branch switch, tag, production access, archive access or outside-project filesystem read/write was performed. Only this report is authorized for writing and committing. Existing untracked Aider artifacts and `da` are outside this change.

`CONFIRMED` below means exact text/code or a read-only Git/hash result was inspected. It does not turn an unexecuted attack scenario into a demonstrated exploit. `STRONGLY INDICATED` marks a traced failure scenario requiring the specified fixture test. `POSSIBLE` denotes an attack surface whose availability is not established. `UNVERIFIED` denotes unavailable runtime/history evidence.

For locations below, **A** means `70_LOGS/ARCH_PACKAGE_20261103/SESSION_A_PLAN_20261103.md`; **B** means the sibling `SESSION_B_PLAN_20261103.md`; **Ratified** means the ratified Markdown in its named subdirectory. Source modules are under `20_SRC/jarvis_engine/` unless `jarvis_gui/` is specified. Line numbers refer to the reviewed bytes at the HEAD above.

## Audited inputs:

All eight designated package inputs were read and hashed as raw files. Paths in this table are relative to `70_LOGS/ARCH_PACKAGE_20261103/`.

| Input | SHA-256 |
|---|---|
| `SESSION_A_PLAN_20261103.md` | `4D8301ACAA32189BD70FB2763B850B1692BF7C5CCFDBC8B61A0941675D5E6E8D` |
| `SESSION_B_PLAN_20261103.md` | `9681440E07354F5B89F40BDAB864BABA0C7454C8F38BF8ECA139D53B9AD90010` |
| `JARVIS_MILESTONE_C_ARCHITECTURE_BASELINE_RATIFIED_RECONSTRUCTED_2026-11-03/JARVIS_MILESTONE_C_ARCHITECTURE_BASELINE_RATIFIED_RECONSTRUCTED_2026-11-03.md` | `F87EBE30891920A46292E3767308A08350F6A8326F9EA13D24F0CA093C5E1BEE` |
| `JARVIS_ARCHITECTURE_BASELINE_RECREATED_2026-11-03/JARVIS_00_Baseline_Review.md` | `2427051D14FABE4E95F5C3466045AECFC608AC12CCDCC5146828C869A89FD6DD` |
| `JARVIS_ARCHITECTURE_BASELINE_RECREATED_2026-11-03/JARVIS_01_ADR_Register_011-121.md` | `B61423E7E8E225A1E7691A5B74427897A259F6D0D0C0CECBD2527A71B0E0C6B9` |
| `JARVIS_ARCHITECTURE_BASELINE_RECREATED_2026-11-03/JARVIS_02_Audit_Clarifications.md` | `60507E96D964DA3AFBE6B1A9F5C150FF39BBD67787DCC28456154AE283B5A962` |
| `JARVIS_ARCHITECTURE_BASELINE_RECREATED_2026-11-03/JARVIS_03_Claude_Planning_Only.md` | `B703E5E027C448B59B8493C40A27401C5E4D18AED70E5A8B2477BEAE800D0587` |
| `JARVIS_ARCHITECTURE_BASELINE_RECREATED_2026-11-03/JARVIS_PACKAGE_MANIFEST.txt` | `B8406C8824E8EF5090954C7181899432032324662F59E2138B842F8FC615D340` |

**CONFIRMED:** A matches CJ's required SHA-256. Each of the four original Markdown files matches both its manifest byte count and SHA-256. The manifest identifies a reconstructed draft; the later ratified export governs forward policy where it supersedes that draft. B's later proposed D77–D84 rulings are evaluated as recorded planning decisions, not as implemented settings or separately recovered conversation transcripts.

## Findings — highest severity first

### F01 — HIGH — The verifier still accepts results controlled by the code being tested

**Location:** B:240–246, 294–305, 391–401, 425–434; Ratified:362, 388 (AC-01/AC-14).

**Plan says:** A separate pinned verifier and helper decide completion; pinned tests, a must-fail sentinel, a must-pass sentinel, expected IDs/count and a second order/seed detect forged success. B:301 correctly acknowledges that tested code shares the Python test-runner process and can forge its results, but B:398–401 still treats those results as sufficient for `verified_done`.

**Actually true:** Hashing the harness proves its initial bytes, not the integrity of its execution after it imports adversarial code. Such code can alter Python test-runner functions, intercept assertions/result reporting, terminate the process after emitting a plausible report, or selectively leave the sentinels intact. It can report the expected IDs/count and sentinel outcomes while the actual acceptance condition fails. Reordering or seeding a second run does not create a new trust boundary. An outside helper hashing that report establishes which bytes were reported, not whether the tests happened. A later human/different-model review of the diff is valuable but is not a per-Task completion oracle.

**Evidence/confidence:** **CONFIRMED design gap** from the same-process arrangement and completion rule; **STRONGLY INDICATED false-success scenario**, not executed here. Structural checks do independently prove the bounded diff and unchanged originals, but do not establish functional acceptance.

**Correction:** Require acceptance evidence whose producer and observation cannot be controlled by the changed code; define that trust boundary explicitly. Where a fixture cannot provide it, keep the result `completed_unverified` until independent acceptance is recorded. Do not describe sentinels as proof against a malicious test subject.

**Settling test:** A malicious allowlisted `calc.py` keeps the required operation wrong, leaves all pinned harness/test files unchanged, and forges the expected report with correct sentinels/IDs/count on both runs. It must never produce `verified_done`. Also test `os._exit(0)` after a forged success stream and a background writer that changes the copy during verification.

### F02 — HIGH — The isolation candidate is reasonable, but the mandatory matrix can certify weaker protection than R1–R9 require

**Location:** B:318–374, 410–421, 506–520.

**Plan says:** AppContainer, preferably LPAC, plus a hardened Job Object is primary. All I-01… I-19 passing is the proof gate before model-written execution. Several passes are defined by missing tokens/output, a probe-reported error, zero accepts, or unchanged final hashes.

**Actually true:** AppContainer/LPAC is a sound **candidate** on Windows Home; it is not Windows Sandbox and does not depend on having the Pro-only Sandbox feature. However, regular AppContainer and LPAC are materially different profiles. Microsoft documents default system/registry/COM access for regular AppContainers and more restrictive LPAC access. A SID, zero capabilities and unspecified “UI restrictions” do not fully specify the effective boundary. The reported build 26300.9711 remains host-specific and unverified by this audit. [Microsoft launch/LPAC documentation](https://learn.microsoft.com/en-us/windows/win32/secauthz/implementing-an-appcontainer), [Windows Sandbox edition requirements](https://learn.microsoft.com/en-us/windows/security/application-security/application-isolation/windows-sandbox).

The matrix has these concrete gaps:

| Gap | Why current evidence is insufficient | Required correction/test |
|---|---|---|
| Probe execution and positive controls | An empty/crashed/no-op probe can produce no canaries and zero listener accepts. I-01's failed connection could be an unreachable endpoint. DNS failure can be unrelated to containment. | Require an externally correlated per-case start/completion record, native operation/result evidence from the fixed reviewed probe, and an equivalent unsandboxed disposable positive control proving each canary/listener/operation is reachable. Crash, timeout or missing evidence is failure/inconclusive, never pass. |
| Network coverage | One public TCP target and loopback ports do not cover IPv6, UDP, direct DNS, brokered requests or existing per-container loopback exemptions. A failed DNS lookup does not show that no DNS packet left the machine. | Test IPv4/IPv6 TCP and UDP with controlled receivers, unique DNS labels with receiver evidence, loopback aliases and exemption state. Record the actual token/capabilities and effective policy. Any essential visibility unavailable without admin remains an unmet proof gate; it is not a passing I-01. |
| Local IPC and broker bypass | No cases cover named pipes, COM/RPC/ALPC, shared sections/memory, accessible helper process handles, registry-based channels, print/spool brokers or clipboard/UI access. These could expose data or induce a more privileged process to act without a direct sandbox socket/file open. | Enumerate permitted IPC explicitly and add disposable deny probes for these channels, including a helper/broker that must refuse sandbox requests. Pin the exact clipboard read/write, USER-handle and global-atom restrictions, or prohibit the unneeded UI subsystem. |
| Effective filesystem authority | “Nothing else gets an ACE” does not remove existing inherited/broad ACEs or default container storage. Sanitizing environment variables does not prevent calls that discover profile paths. R4 also needs an explicit runtime/system-read allowance for Python and OS dependencies. | Verify effective ACLs and actual process token outside the sandbox; specify exact read/write roots and trusted runtime dependencies. Test reads as well as writes through alternate path namespaces, UNC/device paths, reparse races and cross-attempt roots. Exclude any executable search/load path in a writable copy from trusted helper execution. |
| Hard links and original writes | I-13b's unchanged canary does not by itself prove that link creation was refused. I-14's equal before/after hashes prove net equality, not absence of transient writes followed by restoration. | Check native denial plus outside file IDs/link counts. Establish original trees as read-only to the sandbox token; test create/write/delete/rename/ADS attempts and races. Freeze/drain the process tree before final verification. |

Microsoft documents separate clipboard and USER-handle Job restrictions, and network loopback exemptions; these are properties to inspect/test rather than assume from the sandbox name. [Job UI restrictions](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_basic_ui_restrictions), [loopback exemption documentation](https://learn.microsoft.com/en-us/windows/security/operating-system-security/network-security/windows-firewall/troubleshooting-uwp-firewall). Its [IPC documentation](https://learn.microsoft.com/en-us/windows/apps/develop/communication/interprocess-communication) also describes ACL-mediated pipes, shared memory and RPC; this does **not** establish that a particular endpoint is reachable on CJ's host.

**Evidence/confidence:** **CONFIRMED missing requirements/weak pass criteria**; the actual bypasses are **POSSIBLE**, not demonstrated. AppContainer/LPAC on this exact build is **UNVERIFIED**. The plan appropriately requires a spike, independent re-execution and an OS-build binding; retain all three.

**Correction:** Select and pin the exact LPAC/AppContainer profile and strengthen the proof matrix before Audit A can issue READY. Treat the low-privilege-account/firewall fallback at B:327 as a fresh candidate requiring the entire strengthened matrix; it is not an automatic safe escalation. Outbound firewall rules alone do not prove credentials, local IPC, loopback or filesystem containment.

### F03 — HIGH — Fencing and reconciliation do not establish that the old writer is finished

**Location:** B:175–177, 188–193, 215–234, 381–387, 395–401.

**Plan says:** Reject older fencing tokens; remove the old root's sandbox ACL at lease replacement; reconcile an uncertain write by observing preimage/postimage, then retry a preimage under the same `op_id`.

**Actually true:** Database fencing cannot cancel a filesystem write already admitted before the token changed. Changing an ACL does not revoke an already-open Windows handle. Nor does removing access to the **old** root prove that an old process cannot access a **new** root if the same AppContainer SID is reused. A new pathname is useful separation, but is not by itself a new security principal. The contract does not require a per-attempt principal or prove absence of all old writers before reconciliation/verification.

A concrete race is: writer A is admitted and suspended before its write; recovery observes the preimage and allows B to retry; A later resumes its admitted filesystem operation. A DB rejection of A's later status update cannot undo that I/O. Similarly, final hashes are not stable acceptance evidence while sandbox descendants retain write handles. Microsoft explains that access rights are checked when a handle is opened and are not revoked by later DACL changes. [Windows Internals, security chapter](https://download.microsoft.com/download/1/4/0/14045a9e-c978-47d1-954b-92b9fd877995/97807356648739_samplechapters.pdf).

**Evidence/confidence:** **CONFIRMED contract omissions and Windows handle semantics**; **STRONGLY INDICATED race**, unexecuted. Fresh attempt directories reduce the blast radius and the single DB store is appropriate; neither settles stale admitted I/O.

**Correction:** Define the effect executor's ownership/quiescence protocol. Before a retry or final snapshot, prove that prior mutators/descendants are terminated and drained or otherwise cannot affect the target. Validate holder, current token **and unexpired lease** at admission/renewal; expiry alone must prevent new admissions. Specify per-attempt identities/ACL separation and immutable, non-writable evidence snapshots. Preserve uncertainty if quiescence is not provable.

Also finish the `op_id` contract: use canonical unambiguous encoding and an enforced unique key; freeze the logical step and target identity across retries, with preimage/spec binding. Including `postimage_sha256` is safe only if a changed proposal cannot create a new logical operation that bypasses the previous one. B:226 correctly requires resolving **all** pending Task effects; retain that rule even when the next proposal has different bytes. Explain how logical targets map to fresh attempt-copy paths, rather than comparing an old effect with an unrelated fresh copy.

**Settling tests:** Suspend the actual filesystem executor after durable admission, expire its lease, and attempt takeover/reconciliation. Resume it while B attempts admission; no target can receive two writes. Repeat with an already-open write handle and a child holding it. Test current-but-expired token, shared-SID cross-attempt access, changed replacement bytes/step key, old-copy versus fresh-copy reconciliation, and a process surviving the first verifier pass. No completion or retry may rely on a mutable/incorrect target observation.

### F04 — HIGH — K17's proposed fix/test misses request-side delegation taint, and its stated return-side exploit is blocked at HEAD

**Location:** B:73–74, 261–263, 526, 565–566, 752–753. Source: `agent_tools.py:112–115,309–313`; `agent_management.py:156–178,189–200,218–223`; `grants.py:222–226,248–250`; `agent_work.py:93–100`; `agents.py:701–711,764–767`.

**Plan says:** A public delegated child with a read grant reads AITOOLS, returns content tagged only by its declared public class, and lets a parent use free cloud or public fetch. F-1 propagates the completed child's run taint back to the parent; F-1 is the hard gate before free-cloud enablement.

**Actually true:** The declared-class return tag is exactly as cited, but the described child read does not pass the current runtime. `agent_work` sets `delegation_task`; `grants.effective()` then exposes **only delegated `use_ai`**, returning no grants for `read_folders`. `grants.use()` refuses that read before invoking the tool. The existing `test_agent_management.py:78–93` explicitly checks the delegated-tools restriction for `write_output` (read, not run here). A direct read grant to the child does not override this restriction. Thus the plan's specific exploit and F-1 acceptance fixture cannot succeed as written.

There is a separate **request-side** path the plan omits: a public parent reads guarded content (its own run becomes sensitive), then includes that text in `manage_agents(delegate, text=...)`. `agent_management.delegate()` enqueues plain text without the parent's actual run taint; the child receives only the parent's declared `data_class`, not that run's carried class/project provenance. A public child can consequently make a less-restricted model call on the delegated text. F-1's output-only fix and F-2's read-only taint assignment do not specify fixing this edge. A missing cloud key prevents a particular cloud call, not the loss of the classification. Public fetch is also an independently granted HTTPS tool, not controlled by free-cloud model keys/caps (`production.py:64–68`; `cli.py:792–795`; `agent_tools.py:253–259`).

**Evidence/confidence:** Return tag and blocked delegated read: **CONFIRMED exact code paths**. Request-side taint loss: **CONFIRMED absent propagation in the inspected path**; actual off-machine disclosure **STRONGLY INDICATED under enabled provider/grant preconditions**, not executed and not claimed live. Free-cloud disclosure additionally requires public effective wrapper ancestry/root, enabled providers/keys/caps, and a parent/child mode that permits that kind; a forced-local parent prevents a cloud call through model inheritance. Claude disclosure requires its own enabled/cap/mode conditions but not a public root. B:526's assertion of current unreachability cannot be proved from shipped defaults; installed keys/settings were not inspected.

**Correction:** Propagate the full class/taint **and source-project authority set in both directions**, including durable delegation payloads, child prompts, outputs, checkpoints and later result retrieval. Unknown provenance must not lose the AITOOLS-local-only restriction by collapsing to today's generic `sensitive`, which still permits Claude. Correct K17's status and fixture rather than relaxing delegated-tool restrictions. Make both edges part of the F-1/F-2 enablement gates.

**Settling tests:** Public parent reads a fake AITOOLS file, delegates its text to a public child that performs **no file read**, and the child attempts fake free-cloud and Claude calls without project authority. Both must be refused. Return that result to a later parent run; provider and non-exact public-URL egress must remain refused. Repeat across checkpoint/restart, changed declared classes and legacy outputs with unknown provenance. Separately assert the original delegated-child-read scenario is refused as `no_grant`.

### F05 — MEDIUM — F-6's existing gate does not yet define a working, pinned local Chat model

**Location:** B:111–122, 570, 583, 590, 717. Source: `default_config.json:12–18,29–30`; `local.py:8–17`; `brain.py:112–118,334–345`; `wrapper.py:170–195,216–218`; `chat.py:443–455`.

**Plan says:** Interim forced-local Chat removes cross-kind fallback; D80 later gates F-6 on Phase 1-6 confirming “the local model is on.”

**Actually true:** **Yes: under current shipped defaults, forced-local Chat has no working model.** `local.on()` returns false when `local:switch` is absent/unreadable, even though the Ollama provider's config says `enabled:true`. The wrapper skips local providers while that switch is off. Forced-local mode filters Claude out before attempts. A newly defaulted installation already has no working AI provider; forcing local does not fix that, and could remove a working Claude path on a differently configured installation. Installed behavior remains unverified.

Furthermore “on” is not a successful call or the ratified resident identity: the config placeholder is `llama3.1:8b`, while the ratified interim brain is `qwen3:8b`. A selected, installed model name without a successful bounded response and digest check is not readiness. F-6 otherwise precedes the Phase 2-B binding/evaluation work that establishes identity.

**Evidence/confidence:** **CONFIRMED from config and exact selection/switch paths**, without executing a call. D80 is a useful correction already present in the plan; this finding strengthens it rather than removing it.

**Correction:** Make F-6 conditional on separately authorized evidence of switch on, service reachable, exact approved `qwen3:8b` identity/digest selected and a bounded Chat-path response, with an honest unavailable state if any check fails. Do not silently turn on local AI or change CJ's selected model. No-fallback does not itself require default-on AI. Keep the full new binding/priority/evaluation capability in Phase 2 as feature work under D66.

**Settling tests:** Fresh default DB + forced-local + fake available Ollama must make zero provider calls and show an explicit local-switch-off reason. Then test switched-on/wrong model, missing qwen, changed digest and service failure. A separately authorized installed-state check and bounded real Chat acceptance settle live readiness.

### F06 — MEDIUM — C5 needs an unambiguous approval path and atomic attempt budget

**Location:** B:197–211, 172–177, 380, 407–415. Source reused by the plan: `action_approvals.py:71–77`.

**Plan says:** Deny wins; protected operations need exact approval; step 4 requires a scoped standing grant; step 7 checks exact approval. A per-Task approval authorizes up to `max_attempts`, but the reused approval is one-use and N-01 refuses a consumed approval.

**Actually true:** As written, a protected “run code” operation can never satisfy step 4 because it is deliberately not grantable. Treating step 2's exact approval as an early return instead would skip the explicit-deny and data/project checks that follow. The text does not supply the branch/combination rule. The current one-use consume changes `approved` to `consumed`; simply calling it for each Attempt cannot authorize Attempt 2. Conversely, reusing an approval without an atomic budget reservation risks concurrent excess attempts.

**Evidence/confidence:** **CONFIRMED specification ambiguity**, not evidence of a present runtime bypass. The plan's stated deny-wins policy is correct.

**Correction:** State that all hard denies, revocations, classes and project checks are mandatory conjunctions. Only after those pass may the appropriate authority be either a permitted standing grant or an exact protected-action approval. Define an atomically created bounded Task execution authorization after the one-time approval consume, or separately approve each Attempt; distinguish legitimate reserved retries from replay. Specify expiry/revoke/restore behavior and monotonic attempt accounting.

**Settling tests:** Exact approval plus explicit deny, revoked authority, stopped task or disallowed egress always refuses. A protected fixture run with exact approval needs no impossible standing `run_code` grant. Two concurrent admissions at the final remaining attempt yield one success. Restart/restore cannot reset the budget; consumed approval cannot authorize another Task/spec. A completed or stopped Task cannot be relaunched by replay.

### F07 — MEDIUM — Deliverables 5/6 leave adopted components and dependency edges without concrete work/acceptance contracts

**Location:** B:92–106, 536–695; original `JARVIS_03` Stage 3 and Deliverables 5/6; Ratified:470–474.

**Plan says:** C1–C11 are the component contracts and the roadmap reaches full Milestone C without lowering the goal.

**Actually true:** The PEE-related contracts are much more concrete than the rest. The independent safety supervisor, unified identity, credential broker, scoped memory/knowledge, raw archive and capability registry get roadmap descriptions but no comparable message, authority, failure and ownership contracts. Several ratified outcomes have no explicit roadmap package/acceptance: personal facts/model and sustained intellectual partnership (ADR-064–068), resource placement/failover (092/093), contamination/quarantine and incident replay (109/111), and the long-term gated release controller/compatible rollout (114/115). Product tenancy and human-assisted customer support (075–078) are also not explicitly allocated or named as deferred. A general Phase 11 “business and product preparation” bullet does not make those requirements traceable.

Dependency examples: Phase 7's shared objective depends on Phase 6's conversation/goal state as well as device identity, but only the latter is named. Phase 9 refers to masking, archive policy and protected audit work without an explicit complete Phase 4 prerequisite; Phase 3's reference to live “supervisor checks” predates 4-A's independent supervisor. This can be coherent for synthetic-only work if the interim enforcement owner is stated; currently it is implicit. B:617 also says “No T: writes” immediately after naming the single approved one-file-write exception—carry D78's exact exception consistently.

**Evidence/confidence:** **CONFIRMED planning/traceability omissions**. The roadmap explicitly retains continuous Work Mode, masking first, archive choices and ambient handoff; there is no evidence that those goals were deliberately reduced.

**Correction:** Add a compact ADR/AC-to-work-package/contract/acceptance/dependency crosswalk. For each unallocated requirement, either name its package and acceptance or explicitly defer it without claiming the full roadmap covers it. Define the synthetic slice's interim enforcement and make shared-state, identity, safety and retention prerequisites explicit before real sensing/cross-device/execution broadening. This completes the requested plan; it does not require redesigning the product.

**D66 assessment:** F-1–F-4 are narrowly scoped corrective work under the recorded D80 ruling, subject to separate build/release authorization. Per-file logging requires a schema addition but remedies the ratified A7 gap; it is not automatically feature creep. F-6 is corrective only to the limited no-fallback behavior with F05's gate. A new resident binding, digest enforcement, evaluation harness, scheduler or sandbox remains Phase 2+ feature work. No plan text by itself lifts the freeze.

### F08 — MEDIUM — D23's self-upgrade prohibition needs an explicit coexistence/supersession annotation

**Location:** `10_DOCS/OPENJARVIS_PARITY_MAP.md:275–283`; Ratified:26, 65, 328, 434; B:616, 740–805.

**Plan/baseline say:** ADR-114 includes a long-term autonomous release controller and CJ-approved JARVIS self-updates. Supersession notes identify D67, D57, D4, D53 and D38, but not D23.

**Actually true:** D23 expressly says JARVIS never edits **or upgrades** its own code/config and routes code changes through Claude Code → Codex audit → CJ. The new gated release-controller policy can preserve those authoring/audit boundaries while permitting mechanical deployment of an approved immutable package, but that distinction is not recorded as an amendment to D23. This is a forward-policy documentation conflict, not a reason to reject CJ's ratified release ruling.

**Evidence/confidence:** **CONFIRMED exact conflicting wording and missing annotation** in the reviewed supersession matrices.

**Correction:** Add an explicit D23 annotation explaining which upgrade mechanics ADR-114 supersedes and which code-authoring/config/approval restrictions survive. Keep code generation in authorized isolated projects separate from permission to alter JARVIS's own code or configuration. Do not treat a recovery playbook as the new release controller.

## What works — independently checked by reading/hashing/Git

### Required source-evidence recheck

| Claim | Independent trace and conclusion | Confidence |
|---|---|---|
| K5/F3: `done` from exit zero | `project_dispatch.py:180–190` takes `run.poll()` and sets `done` for zero unless cancelled. No acceptance verifier is consulted there. `core.py:211–219` constructs the dispatcher only under `release_policy.INTEGRATION_PREVIEWS`, currently false at `release_policy.py:6`. | **CONFIRMED**, disabled production path; no runtime test |
| K16: no per-file audit path | `grants.py:234–238` logs agent/tool/why; `db.py:324–327` has no path field. `agents.py:787–789` can retain args/results in a truncated transcript/checkpoint, which is not an independently structured per-file event. B's proposed ReadEvent addresses a real gap. | **CONFIRMED** |
| K17-A direct read | `agent_tools.py:112` marks reads sensitive; `agents.py:742,764–767` restores/carries tags; `lanes.py:20,68–82` permits local/Claude for sensitive; `wrapper.py:154,162–195` enforces class and enabled/switch rules per candidate. Claude is disabled by config default; cloud caps also govern. | **CONFIRMED** source route; installed exposure **UNVERIFIED** |
| K17-B returned result tag | `agent_tools.py:309–312` uses the child's current declared class; `agent_management.py:189–200` returns up to 8,000 characters, not run taint. `grants.py:108–112` validates folder scope without a class condition. But actual delegated jobs have AI-only grants (`grants.py:222–226`), invalidating B's specific read scenario. See F04 for the omitted forward edge. | Tagging **CONFIRMED**; claimed child-read exploit **not reproduced and blocked by inspected code** |
| K2: hard-linked document listing | `project_guard.py:174–190` filters regular files/reparse/symlink status but not link count. `jarvis_gui/collect.py:672,691` can select/display such an entry. `server.py:126,133` can accept/select its name, but the later guarded read/path check refuses content. | **CONFIRMED** source inconsistency; dynamic fixture unrun |
| K2 turn/fallback detail | `collect.py:850–884` has no retry to an older readable document. The handoff refusal sets `fields_ok=False` **when that fallback is actually read**; `read_newest_handoff()` is lazy, used only when RESUME needs it. Thus B:63's unconditional turn-impact phrasing needs this qualification. Selection also uses Git add times for committed files, not simply mtime. | **CONFIRMED conditional impact**, LOW |
| Quiet-hours behavior | `agent_work.py:89` sets `observes_quiet=not task['priority']`; `agents.py:744–756,779` stops ordinary work at step boundaries; `availability.py:59–62` uses per-spec quiet or global times. `availability.py:80–82` separately handles notification mutes. B's future scheduler change is needed for ratified P1; it is not already deployed by ratification. | **CONFIRMED**; priority bypass must be included in tests |
| F1/K1 hard-link fix | `project_guard.py:163–171` requires `st_nlink==1`; `:255–285` rechecks identity/path/link/metadata before and after the read. Read-only `git merge-base --is-ancestor 97d69b7 v1.1.6` and `... HEAD` each returned 0; the v1.1.2 check also returned 0. Full fix commit: `97d69b7ad43f077b3e13155e0156ad94777de73b`. | **CONFIRMED source and ancestry**, not fresh installed closure |
| D4, D8, D18 | Parity map `:82–86` prohibits engine code execution/targets AITOOLS; `:107–110` allows sensitive local/Claude; `:181–191` identifies root brain and inherited limits. B accurately recovers the missing full-text nuances. Ratified A6 narrows D4; recorded D77 narrows D8. | **CONFIRMED** |
| D21, D23 | Parity `:231–240` protects program launch/outside writes and credentials; `:275–283` limits self-repair and same-qualified-service restarts. C5's exact Task approval is a reasonable launch authority concept once F06 is resolved; D23 needs F08's annotation. | **CONFIRMED** |
| D34, D38, constraint 10 | Parity `:463–466` has switch-off/no-local-caps policy; `:505–516` has selector/forced-no-fallback and local-switch-off defaults; `:577` says no T: writing/control. The later resident, priority and single-file exception rulings have recorded annotations in Ratified/B; do not generalize that exception to arbitrary T: work. | **CONFIRMED** |

### Other defect/gap claims checked

- **K3/K4 — CONFIRMED:** GUI README:150 still says the guard cannot distinguish a hard link, contradicted by the source above. RESUME's last tracked change is `83a2a84e4cc409f26505eb1c05f200da7d791ff7`; its current narrative ends at v1.1.3, while the latest handoff records v1.1.6 and a qualified, uninstalled v1.1.7 candidate. This confirms documentation drift, not the present installed version.
- **K7/K8/K9/K12 — CONFIRMED as retained records only:** newest handoff/audit state no official v1.1.7 yet, same-model maintenance review, and 18 disclosed skips. `AUDIT_20261101_https_port_release.md:16–17` and `native_login_release.md:16` record suite waivers and one-off wrappers. None is a fresh remote-tag, test or release verification. A8 supersedes old deferrals for future releases.
- **K13 — CONFIRMED inspected launch gap:** `launcher.py:29–30,54–56,137–144,179–187` retains profile/appdata variables and uses ordinary Popen; `project_process.py:64–72` does likewise. `jobobject.py:102` sets kill-on-close, without the proposed sandbox/resource/UI controls. No AppContainer launcher exists in those actual paths. This supports planning a new sandbox; it does not justify inferring current actual credential access from a successful exploit.
- **K14 — STRONGLY INDICATED absence of the proposed new foundations:** targeted searches in source/tests found no `ResidentBrainBinding`, `ReadEvent`, AppContainer security-capabilities launch, `fencing_token`, `verified_done` or hash-chain contract. Existing serial claims, normal logs and append-only protections are partial foundations, not those new interfaces. A negative text search is not proof that every equivalent concept is absent.
- **Existing persistence safeguards — CONFIRMED:** `db.py:433–440` refuses a newer schema and `:488–489` refuses an interrupted restore marker. `action_approvals.py:33–77` binds nonce/action/payload hash/expiry and consumes once. `project_changes.py:123–139` commits approval consume plus durable intent before the bounded write and retains uncertain state. `job_checkpoint.py:9–22` persists tags and refuses pending-tool replay. These are appropriate reuse points, with the new contracts still requiring F03/F06.
- **Chat claim — CONFIRMED only in its narrow sense:** `chat.py:286–321` defines status/health/alert/approval/agent facts, not a project-file read tool. B:76's “no AITOOLS file content enters Chat” is too broad: conversation messages are user-controlled (`chat.py:420–444`) and can contain pasted project text; status/agent metadata can also derive from earlier activity. The verified claim is absence of an automatic AITOOLS document-reading tool in that facts table.
- **Private/voice defaults — CONFIRMED source facts:** the private write allowlist is in **`20_SRC/jarvis_gui/private_access.py`**, `:25,230`, not the engine package; it contains three routes. `voice.py:36` refuses wake-word enablement, and production deferred routes remain blocked in `release_policy.py:8–9`. No phone/voice acceptance was performed.

### Release checklist and recovery playbooks

**CONFIRMED policy consistency:** B:740–775 requires both full suites, explained nonapplicable skips, protected gates, different-model READY with independently re-executed tests, exact candidate/material-state evidence, fresh expiring approval immediately before release, and post-release verification. These match Ratified:26–29,38 (C1/C2/A8), rather than resurrecting D67. The checklist is a future release requirement; this read-only plan audit does not satisfy its execution gates.

**CONFIRMED recovery boundary:** B:779–798 requires a qualified known-good target or containment, pinned bounded steps, state predicates, CJ approval/expiry, evidence and different-model review, and explicitly forbids new versions/skipped checks/irreversible change. P-01…P-06 are **candidates**, not approved executable playbooks. P-04 additionally remains CJ-started. No stated playbook permits shipping new code or waiving a mandatory new-release gate. A future P-03 must pin its actual target/hash and matched DB/file recovery state; “previous qualified tag” alone is not an operational approval. A recovered old tag is not retroactively qualified under the new policy merely because it exists—record the qualification standard and known defects accepted by the exact recovery approval.

**CONFIRMED preserved milestones:** B keeps privacy filtering before sensing ingestion, continuous opted-in Work Mode, honest gaps, searchable archives, B-now/C-goal handoff, nonpersonal-only knowledge promotion, no model weight training, protected safety resources, local high-risk approvals and separate release authority. D77–D84 are proposed D entries, not a renumbering of ADRs. Their approval provenance remains the recorded plan, not an independently authenticated original exchange.

## What could not be checked — and the exact check that settles it

| Unchecked item | Why / current confidence | Settling check, under separate scope where needed |
|---|---|---|
| AppContainer/LPAC, Python compatibility and every I/N/B-test | No such implementation is delivered, and CJ prohibited test execution. **UNVERIFIED.** | Authorized WP3 with the strengthened F02 matrix, then a different-model auditor independently reruns it on the exact OS build/UBR/profile; later run F01/F03/F06 adversarial completion/recovery cases. |
| Actual K17 egress | No model/provider/tool execution and no installed-state access. Return-side tag loss is real; plan's read scenario is blocked; forward disclosure is **STRONGLY INDICATED** under enabled-provider conditions. | Run F04's fake-provider/fake-fetch fixture through the real queue/delegation/checkpoint path. Separately inspect installed effective grants, providers and caps without printing secrets if CJ authorizes that scope. |
| F-6 installed readiness | `C:\Jarvis`, Ollama and runtime DB were excluded. **UNVERIFIED** live; shipped-default no-model outcome **CONFIRMED** by code. | Authorized read of effective local switch, brain mode/model binding, provider config and model digest; bounded exact-model Chat-path response before F-6 installation. |
| Current Home edition/build 26300.9711, preview setting, GPU/VRAM | These are B's retained OS observations/CJ reports; no host WMI/registry/Settings/hardware inspection was authorized here. **UNVERIFIED independently.** | Authorized `Win32_OperatingSystem` Caption/Version/BuildNumber/SKU plus UBR read, current Insider Settings evidence, and bounded GPU/model-footprint measurement. Do not infer Windows Pro from old shared notes. |
| K21 outside-project document and missing Claude.ai handoff | CJ prohibits outside-project access. B's claim that the shared note says Pro is not reproduced here. **UNVERIFIED.** | Owner supplies a copy of the relevant exact passage inside this project, or separately authorizes that read. Original Claude.ai knowledge content requires its own available evidence. |
| Current installation/tag/phone/recovery status (K1 live, K6–K12) | Only repository records were inspected; no live installation, remote-tag query or physical-device action. **UNVERIFIED currently.** | Authorized immutable-tag remote qualification and installed manifest/pins/DB/readiness check; separate phone/denied-device/CJ-session acceptance and matched rollback/restore drill. Source ancestry alone does not settle installed bytes. |
| Historical execution/model independence claims | Logs and reports are retained evidence, not independently rerun tests or runtime model attestations. **CONFIRMED reports; UNVERIFIED fresh execution.** | Review the exact original execution logs/audited commits and model/session provenance, or perform the required independent different-model tests for the future candidate. |
| K2 and F1 dynamic behavior at HEAD | Read exact code and ancestry only; fixture creation/tests forbidden. **CONFIRMED source; UNVERIFIED fresh execution.** | Rerun document-security tests under authorized disposable fixtures; test K2 with known Git times and both RESUME fallback-present/fallback-absent cases. Repeat privileged symlink cases in an appropriate environment. |
| Original verbatim ADR/D77–D84 decision conversations | Only reconstructed ratification and plan records supplied. **UNVERIFIED original wording.** | Compare against CJ-supplied original exports/hashes. Forward ratified policy is accepted as directed; historical provenance is not invented. |

No current `CONFIRMED OPERATIONAL` assertion is made from these read-only traces. No code, RESUME or policy source was changed. The only deliverable is this audit report; its commit/push is report delivery, not a release, architecture ratification or authorization to implement the corrections.
