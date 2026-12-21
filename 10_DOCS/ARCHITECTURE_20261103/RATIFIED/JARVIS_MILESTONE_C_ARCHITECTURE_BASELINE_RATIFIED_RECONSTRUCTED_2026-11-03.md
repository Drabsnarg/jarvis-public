# JARVIS — INTERNAL Milestone C Architecture Baseline

**Ratified reconstructed decision register and Claude planning-only handoff**  
**Decision date:** 2026-11-03  
**Decision authority:** CJ  
**Coverage:** ADR-011–ADR-121 = **111 adopted ADRs**; AC-01–AC-14 = **14 compatible audit clarifications**; primary repository decisions D1–D67 preserved as a **separate numbering series**.  
**This export:** Standalone Markdown reference, created from the existing reconstructed register, audit clarifications and Claude Code's supplied consolidated findings.  
**Ratification scope:** CJ ratified the **reconstructed architecture wording and the explicit dispositions below on 2026-11-03**. It is not a representation that the text is a verbatim extract of the old conversations or is already present in the repository.  

> **NON-AUTHORIZATION:** This document authorizes **no implementation, source edit, repository write, commit, tag, test execution, dependency installation, credential change, configuration change, service restart, live deployment, release or production action**. Its creation is a documentation export only. Claude remains **PLANNING ONLY**. Any later code/repo/host work needs distinct, express CJ authorization and applicable independent gates. A policy's ratification is not an operational grant.

## Reading this export

- **ADOPTED ARCHITECTURE / RATIFIED TEXT** means CJ accepted this consolidated *meaning* as governing future design. It does **not** establish existence of running software.
- **Reconstructed wording, ratified by CJ 2026-11-03** is the exact status label of *every* ADR in §5. It is deliberately **not** labelled verbatim.
- **R / N / A / X** are Claude Code's **historical pre-ratification repository provenance categories** (R corroborated, N repository source missing, A material ambiguity, X conflict with older primary source). They are not a measure of whether CJ ratified the record. The reported pre-ratification counts are **R 52, N 52, A 5, X 2**.
- **D1–D67** remain their own earlier numbered decision register. The proposed **D68+** entries in §8 are *draft additions for `RESUME.md`*, not changes made there. Never renumber D entries as ADRs or vice versa.
- Existing tests, logs and installations are **historical evidence**, not new test results or a current live-machine inspection.

## 1. CJ's 2026-11-03 binding ratification rulings

The following resolves the material questions in Claude Code's consolidated baseline (§§4, 7, 7A), the subsequent choices CJ explicitly made, and this export's authority boundaries.

| Issue | Binding CJ ruling | Effect / boundary |
|---|---|---|
| **C1 / ADR-114** — release approval | **Every actual NEW live release**, including a local development install, canary, staged production update or JARVIS self-update, needs CJ's **fresh explicit approval immediately before that release**, bound to exact candidate/source identity, target, material configuration/state, evidence, risk and recovery plan. A material change invalidates approval. | Supersedes D67's *advance/conditional local-install authorization*. Autonomous preparation is not autonomous approval or deployment. |
| **C2 / ADR-113** — mandatory checks | Require the **full clean-copy / staged D4 regression** and all applicable mandatory security, privilege, isolation, migration, backup/recovery and compatibility gates for **every NEW live release**. Missing, failed or unverified mandatory gates block release. | Supersedes D67's full-suite and independent-review deferrals for future releases. Usage limits, elapsed time or costs are not an excuse to skip required checks. Nonapplicable platform skips must be independently explained, never used to waive an applicable protected test. |
| **A8** — independent audit | Require an **independent different-model audit** before **each new release**. Separate agents using the same model can supplement but do not substitute. Builder and auditor duties stay independent, with recorded evidence. | Old one-off / expedited same-model exceptions remain historical, not standing future authority. |
| **Emergency recovery** | Preapproved, tightly scoped **containment or rollback to an already-qualified known-good version** may execute under its exact CJ-approved recovery playbook. | Emergency recovery is **not** permission for a new code version, skipped release checks or irreversible change. Report and reconcile effects. |
| **P1 / D57** — overnight operations | **B: 24/7 authorized work inside existing grants.** Quiet hours ordinarily govern notifications and interruptions; individual tasks retain schedules, resource limits and explicit stop windows. | Supersedes D57's ordinary overnight-work pause *as a future governing design*. Existing code remains unchanged until separately authorized. |
| **A5 / P2 / D38** — resident brain | **B: pinned resident model. Interim model = `qwen3:8b`. ONLY CJ can change it, and only after a gated evaluation.** Approved model/provider routing and fallback apply to specialist workers, not automatic replacement of the resident brain. | D38's routing-chain behavior is scoped to worker/specialist lanes. Do not silently interpret a model switch as a CJ grant. |
| **A4 / D53** — knowledge | **B: autonomously promote independently verified, privacy-filtered, nonpersonal reusable knowledge into scoped shared knowledge within existing grants.** | D53's CJ-reviewed draft requirement remains for **agent instructions** and **protected personal memories**; promotion does not grant permission or import secrets. |
| **A6 / D4 / ADR-100** — executable tools | **B: separate, strictly isolated execution workers and independently controlled fixed verification harnesses are allowed for authorized synthetic fixture work**, rather than unrestricted in-process core execution. | Before any broader access, the lane must **pass its OWN isolation tests** on synthetic fixtures proving **no network, no inherited credentials, no path escape, and refusal of hard-linked inputs**. The **first Project Execution Engine (PEE) slice** is how the isolation claim is proven. Until then no touching existing projects/real data. Tool promotion still uses independent audit and per-release approval. |
| **D66** — feature freeze | **A: the existing feature freeze remains in force** until CJ explicitly lifts/changes it. | Read-only planning is allowed; this document does not authorize construction of the PEE slice, its tests or any other feature. |
| **A7 / D54** — AITOOLS reads | **B: authorized per-agent access to ordinary guarded, allowlisted read-only content in existing AITOOLS projects**, with per-file/path activity logging and data-class/local-first controls. | D49 scoped read grants still govern. Project **writes, dispatch, command execution, deletion and sending project material off-machine** require distinct project-scoped authority. Log-path coverage and cloud-lane flows are verification/implementation gaps, not assumed implemented. |
| **P3** — proposed global switches | **NOT ADOPTED.** Do not assert or create a global *master autonomy switch* or a *default-OFF general routine approval gate* as an adopted policy. | **D49 per-agent scoped standing grants are the sole no-prompt authorization mechanism.** Existing per-action approvals, revocation, emergency stop and protected gates are unaffected. Older package language claiming a default-OFF global gate is superseded editorially, not endorsed. |

**C1 + C2 together:** D67's older advance deployment authorization **and** its test/audit deferral clauses are superseded for future new releases. Nonconflicting defensive requirements (disabled integrations remain disabled absent authority; stop on critical blockers; preserve known-good; don't weaken safeguards) survive. Historical signed exceptions stay documented without being generalized.

**A6 staging versus D66:** The proposed synthetic fixture PEE/isolation demonstration is the *first engineering acceptance target after a separate build authorization*. It is **not authorized now** by ratifying this architecture. A sandbox's naming is not proof of actual network, credential or filesystem containment.

## 2. Remaining material readings and technical qualifications

| Claude ID | Disposition | Technical work not decided by this ratification |
|---|---|---|
| **A1 / ADR-023** | CJ's **64% threshold** and below-threshold mandatory research **and report** remain. UNKNOWN is reported. | A calibrated, noninvented confidence measurement and auditable escalation contract must be designed; no arbitrary numeric confidence permitted. |
| **A2 / ADR-037/062/117** | Protected incidents use a **single CJ-controlled list of exact preapproved recovery/containment playbooks**, enforced by policy. | Define identifiers, bounds, expiry, state predicates, evidence and rollback requirements. No generic emergency exception. |
| **A3 / ADR-042 vs D49** | Per-agent standing grants are valid only when **explicit, scoped, revocable, rate/budget-capped and logged**. They do not silently bypass safety or protected gates. | Clarify grant precedence/renewal/expiry and negative restrictions in engine policy contracts. |
| **A4** | Resolved by §1 (B). | Implement privacy filtering, verification and provenance before automatic shared promotion. |
| **A5 / P2** | Resolved by §1 (B): pinned interim `qwen3:8b`, CJ-only changes after gated evaluation. | Current source may not implement a separated core-brain role; Claude must plan without altering current model settings. |
| **A6** | Resolved by §1 (B) with mandatory synthetic isolation proof. | Specify actual OS process and filesystem/network boundaries, reviewable harness, evidence checks and test plan. |
| **A7** | Resolved by §1 (B), including **per-file path logging**. | Claude found current tool-level records but not necessarily the actual file path (K16), and cloud export path needs tracing (K17). |
| **A8** | Resolved by §1 (Option A): different-model independent audit per new release. | Historical releases without that verification are not retroactively claimed audited. |
| **P1** | Resolved by §1 (B). | Current quiet-hours code apparently still pauses agent work; change is separate future authorized engineering. |
| **P2** | Resolved by A5 above. | The original source wording remains reconstructed, not verbatim. |
| **P3** | **Rejected / NOT ADOPTED.** | Remove unsupported blanket switch/default-OFF claims from future planning documents. D49 remains binding. |
| **P4** | Correct historical description. | D67 allowed certain **conditional** expedited local deployments, not unconditional automatic deployment. Its applicable clauses are superseded as specified in §1. |

**No new ADR identifiers are introduced here.** The register continues to contain 111 consecutive ADRs, 011–121. CJ may later provide source-conversation exports for audit-grade historical provenance; this ratification makes the *reconstructed* wording authoritative for forward planning without claiming original phrasing.

## 3. Supersession and coexistence matrix

| Earlier repo rule | Governing reconstructed architecture now | Documentation/implementation effect |
|---|---|---|
| **D67** expedited release policy | **ADR-113 + ADR-114**, C1 + C2 + A8: full required regression, different-model independent audit, CJ-specific immediate pre-release approval for every new release. | Mark D67 advance authorization and test/audit-waiver portions **SUPERSEDED**. Preserve defensive clauses and historical record. Do not backdate or silently relabel prior releases. |
| **D57** ordinary quiet hours and pause | **P1 B:** authorized tasks may run 24/7; quiet hours default to interruption/notification policy, subject to individual task limits. | Proposed D70 and future scheduler change (not performed). |
| **D4** prohibition on engine-generated code execution | **A6 B:** no unrestricted in-process core model-code execution; strictly isolated worker/harness execution for synthetic fixtures after proven containment; subsequent access separately gated. | Proposed D73. Sandbox proof is required, not assumed; first PEE slice is the proof vehicle. |
| **D53** agent instruction and example improvement | **A4 B:** shared nonpersonal knowledge can be autonomously promoted when independently verified and within scope, while agent instruction and protected personal-memory changes remain CJ-reviewed. | Proposed D72. |
| **D38** general model routing/fallback | **A5 B:** worker routing is separate from pinned resident brain. Interim `qwen3:8b`; only CJ changes core after gated evaluation. | Proposed D71. |
| **D66** feature freeze | **STAYS ACTIVE** until CJ explicitly lifts it. | Proposed D74 records reaffirmation; no permission to build. |
| **D49 / D54** scoped grants and project reads | **A7 B:** D49 no-prompt scoped grants and guarded ordinary reads, per-file logging; separate authority for writes/commands/dispatch/export. | Proposed D75 and D76 for rejection of P3. |
| **ADR-089 + ADR-118** default event-based vs continuous Work Mode | Event-driven outside active Work Mode, fully continuous authorized perception *inside* opted-in Work Mode, with honest gap reporting. | Complementary scoped modes, not conflict. |

### What this does *not* retroactively establish

- Original verbatim ADR language, original user prompt URLs, or availability of raw source conversations within the repo.
- Implementation or rollout of `qwen3:8b` as a distinct pinned core, 24/7 scheduling change, Work Mode, tool execution lane or file-path logging.
- Passage of any new full suite, independent audit, physical phone test, OS isolation test or current machine acceptance.
- CJ consent to modify `RESUME.md` or any source file just because draft proposed D68+ entries appear below.

## 4. Audit provenance, source map and factual corrections

**Reference source:** Claude Code's user-supplied report **`Pasted text(20261103-180919).txt`**, title *JARVIS consolidated architecture baseline: for CJ ratification (Stages 1–2, planning only)*, **§§1–8 and Appendix** (provided as a chat attachment on 2026-11-03). Its classifications, line ranges and findings are reproduced or cited here **as the report's conclusions**, not independently re-audited by this export.

**Primary repository records cited by Claude:** `10_DOCS/OPENJARVIS_PARITY_MAP.md` (D1–D34, D37–D49), `RESUME.md` (D35–D67), `10_DOCS/EXPEDITED_LOCAL_RELEASE_POLICY.md` (D67), `CLAUDE.md` (builder/auditor separation), `10_DOCS/JARVIS_MASTER_CAPABILITIES_AND_ROADMAP_20261101.md`, and additional source/test/release documents listed in Claude's Appendix. **The D1–D67 texts have NOT been copied or renumbered in this export.** Consult those originals for the primary record.

### 4.1 Historical pre-ratification provenance tally

| Claude class | Count | Meaning |
|---|---:|---|
| **R** | **52** | Corroborated by a compatible primary repository record; exact wording was still reconstructed. |
| **N** | **52** | No corresponding repository source found; **absence is not contradiction**. |
| **A** | **5** | Material ambiguity identified against the repo record or its earlier scope. |
| **X** | **2** | Older primary repo record materially conflicted (ADR-113 and ADR-114 against D67). |
| **TOTAL** | **111** | Historical *source provenance*, not the new CJ ratification result. |

C1 and C2 are both resolved by §1 and govern forward policy, but their X classifications are intentionally preserved as Claude's **pre-ratification evidence trail**. A categories likewise record historical ambiguity; the latest decisions resolve A4, A5, A6, A8 and clarify other A readings. Source-provenance gaps (N) remain even though wording is now ratified.

### 4.2 Claude's historical conflicts, readings and missing provenance

- **C1:** `ADR-114` versus `D67` advance conditional local-install permission (Claude §4A). **Resolved:** fresh material-state-bound CJ approval per actual new release, even local/canary.
- **C2:** `ADR-113` versus `D67` broad regression / independent-audit deferral (Claude §4A). **Resolved:** no such deferral for new releases; full required suites + different-model audit.
- **A1–A8:** Full register and exact proposed interpretations are in Claude §4B/§7A; the resolutions are summarized in §2 of this export. **A8** appeared in Claude's material issues even though the 111-row provenance tally contains only five ADR cells marked A.
- **P1–P4:** Full provenance table in Claude §4C; P1 B ratified, P2 resolved as pinned brain, P3 rejected, P4 corrected historic D67 characterization.
- **K1–K17:** Full original gap register and evidence detail in Claude §8; a condensed standalone copy appears in §7 below.

### 4.3 Fact corrections (as evidenced in Claude Code's report, NOT newly verified live)

1. **Hard-link issue F1**: Claude reported **FIXED in source**, change `97d69b7`, present in **v1.1.2+**, with v1.1.2 post-install closure recorded in `AUDIT_20261101_v112_postinstall.md`. This replaces the old package statement that the finding remained open; **current installed bytes are not freshly inspected by this export**. See Claude §4D and K1.
2. **Documented installed version**: Claude found **v1.1.6 installed per 2026-11-02 repository records**, with v1.1.6 manifest/pins/schema 22 recorded healthy; running machine **currently UNVERIFIED**. Do not call v1.1.1 the latest installed baseline merely because the prior package was dated Nov 1.
3. **Candidate version**: Claude recorded **v1.1.7 qualified candidate, untagged and not installed**. It is not a live release; release gates and CJ approval would apply before actual new deployment.
4. **Private HTTPS**: local reverse-proxy scheme `:9443` → `127.0.0.1:8766` reportedly live, with limited remote write routes; user/phone acceptance incomplete.
5. **D65–D67 exist** and D66 establishes a freeze; the `RESUME.md` snapshot was stale beyond the later release history. Record absence of later status in historical files accurately.

## 5. Full ratified reconstructed ADR register — ADR-011 through ADR-121

**Each row carries the exact label:** `Reconstructed wording, ratified by CJ 2026-11-03`. The decision summary is the ratified reconstructed wording; **none is represented as a verbatim original transcript**. The per-row `Repo provenance (pre-ratification)` and `Implementation (Claude report)` columns preserve the November 3 read-only historical assessment, not a new verification.

| ADR | Area | Ratified reconstructed decision summary | Repo provenance (pre-ratification) | Reported implementation | Ratification / source-status label |
|---|---|---|---|---|---|

| **ADR-011** | Core | Hybrid strategic control: JARVIS orchestrates and delegates bounded specialist work. | **R**; D1, D18 | Partial | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-012** | Execution | Code-first, enforceable workflows govern real actions, not unverified model claims. | **R**; D1 ("rules decide"), D21 | Partial (F3 open, disabled) | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-013** | Execution | Maintain a versioned shared capability library with separate scoped access. | **R**; D5, D53 | Partial (inert skills) | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-014** | Autonomy | Pursue approved goals proactively when relevant events arise. | **N**; — | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-015** | Core | Hierarchical objectives, extendable to an explicit goal/dependency graph. | **N**; — | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-016** | Memory | Learn from verified evidence, outcomes and CJ corrections. | **R**; D53 (suggestions are drafts for CJ) | Partial | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-017** | Governance | Resolve conflicting recommendations by evidence, risk and governing policy. | **N**; — | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-018** | Memory | Unified knowledge access with strict project/agent/privacy boundaries. | **R**; D54, D62 | Partial | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-019** | Autonomy | Agent evolution is evaluated and adopted only through controls. | **R**; D7, D53 | Partial | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-020** | Reliability | Stage capability evolution with validation and recovery. | **R**; D22, D24 | Partial | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-021** | Governance | CJ defines governing values and outcome scorecards. | **N**; — | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-022** | Autonomy | Tier experiments by risk, isolation and reversibility. | **N**; — | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-023** | Governance | Confidence below 64% or UNKNOWN triggers additional permitted research **and** a report to CJ; never invent confidence. | **A**; **A1** | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-024** | Autonomy | Low-risk reversible work may continue during uncertainty within existing grants. | **N**; — | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-025** | Security | Match isolation and recovery requirements to risk and side effects. | **N**; (D27 covers storage only) | Partial (Job Objects) | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-026** | Reliability | Recover interrupted workflows durably without duplicate effects. | **R**; D59 ("never repeat uncertain side effects") | Partial | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-027** | Resources | Combine local-first and explicitly permitted external capacity within limits. | **R**; D34, D38 | Partial | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-028** | Core | Substitute approved specialist models, never silently swap the protected resident brain. | **A**; **A5** vs D38 | Partial | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-029** | Autonomy | Continuously evaluate model/agent candidates independently before use. | **R**; D11 | Partial | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-030** | Core | Protect the core brain; preserve future training portability without authorizing training now. | **R**; D7, D53 ("not weight training") | Consistent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-031** | Memory | Curate future training data with provenance; fine-tuning remains deferred. | **R**; D7 | Absent (deferred) | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-032** | Security | Local-first processing, with governed external data export. | **R**; D8, D54 | Partial | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-033** | Memory | Synthetic learning material requires verification and labeling. | **N**; — | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-034** | Business | Evidence-gated business research/offer preparation; spending and outreach protected. | **R**; D60, D61 | Prototype/disabled | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-035** | Governance | Finance and material spending remain CJ-controlled. | **R**; D55, D60 | Consistent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-036** | Autonomy | Optimize/pause authorized projects; CJ gates permanent retirement or abandonment. | **R**; D55, D56 | Partial (agents, not projects) | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-037** | Reliability | Apply protected production incident fixes only through exact CJ-preapproved playbooks. | **A**; **A2** | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-038** | Business | Model customer commitments and SLAs as verifiable obligations. | **N**; — | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-039** | Reliability | Closed-loop incident evidence, root causes and corrective follow-up. | **N**; — | Process only | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-040** | Security | Independent safety supervisor with observe/restrict/suspend/stop powers within policy. | **N**; (D15 kill switch is related) | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-041** | Governance | Only CJ may change governing policies and protected limits. | **R**; D21; RESUME `:59` | Partial | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-042** | Governance | Explicit, scoped, time-bounded and revocable grants; standing grants remain restricted. | **R**; D49, D54; minor note **A3** | Partial | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-043** | Governance | Persistent approval queue; CJ silence is never assent. | **R**; D15, D21 | Partial | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-044** | Governance | Approval is bound to exact action and material state; changes invalidate it. | **R**; D55 | Partial | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-045** | Identity | Browser passphrase suffices for CJ authentication; action authorization is separate. | **R**; D55; CJ-accepted private access | Partial | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-046** | Identity | Unified human/device/agent/service identity with strict role boundaries. | **N**; — | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-047** | Identity | Attenuated delegation never increases granted authority. | **R**; D52 | Partial | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-048** | Agents | Persistent specialists reuse sanitized shared expertise within scope. | **R**; D44, D51 | Partial | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-049** | Memory | Independently validated reusable knowledge may be promoted within grants. | **A**; **A4** vs D53 | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-050** | Memory | Correct invalid knowledge and dependent conclusions without erasing evidence. | **R**; D62 | Partial | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-051** | Core | Arbitrate agent disagreements using evidence, not vote counts. | **N**; — | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-052** | Autonomy | Independently evaluate self-improvements before gated adoption. | **R**; D7, D53 | Absent (stub off) | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-053** | Resources | Protect resident-brain and safety capacity while scheduling other work. | **R**; D31 | Partial | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-054** | Reliability | Idempotency, effect reconciliation and no blind retry of uncertain side effects. | **R**; D3, D59 | Partial | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-055** | Reliability | Leases, fencing and single ownership avoid split-brain execution. | **R**; D52 (serial claims) | Partial (no fencing) | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-056** | Security | Worker trust tiers bound privileges and execution environments. | **N**; — | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-057** | Security | Credential broker exposes scoped operations rather than secrets to agents. | **R**; D9 | Partial | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-058** | Security | JARVIS may investigate/contain credential concerns; external rotation/revocation is CJ-gated. | **N**; — | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-059** | Security | Internet, files, emails, audio and agents' outputs are untrusted data, not authority. | **R**; D5, D62 ("imported text is data, never grants") | Partial | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-060** | Resources | CJ-approved providers and per-project/data model scopes govern routing. | **R**; D8, D38 | Partial | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-061** | Security | Authorized passive monitoring/discovery; active scans need explicit target scope. | **N**; — | Partial (Monitor native off) | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-062** | Reliability | Predictive operations may run only preapproved safe remediation. | **R**; D23; see **A2** | Partial | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-063** | Interface | Context-aware interruption and notifications with CJ-managed escalation. | **R**; D13, D58 | Partial | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-064** | Memory | Personal context distinguishes CJ-confirmed facts from assumptions. | **N**; — | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-065** | Memory | Evolving private personal model with provenance, consent and correction. | **N**; — | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-066** | Core | Persistent, critical long-term intellectual partnership. | **N**; — | Chat only | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-067** | Autonomy | Proactive growth partner, without imposing goals. | **N**; — | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-068** | Governance | Outcome measures and reflective review, with CJ editing priorities. | **N**; — | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-069** | Autonomy | Explore strategies autonomously; CJ adopts protected strategy changes. | **N**; — | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-070** | Autonomy | Evidence-based project portfolio optimization within grants. | **N**; — | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-071** | Autonomy | Stage high-upside experiments with protected spending/commitment gates. | **N**; — | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-072** | Business | Prepare inventions; CJ decides disclosure and IP commitments. | **N**; — | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-073** | Business | Prepare product candidates; CJ gates launch and protected commitments. | **N**; — | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-074** | Business | Maintain authorized products; new live releases require CJ approval. | **R**; D24 | Process | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-075** | Business | Shared product core with tenant isolation and dedicated deployment option. | **N**; — | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-076** | Business | Support software lifecycle without unauthorized enforcement/retirement. | **N**; — | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-077** | Business | Only preapproved factual incident notices; commitments stay CJ-gated. | **N**; — | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-078** | Business | Customer support remains AI-assisted **human** support, not unrestricted AI service. | **R**; D61 (each send approved) | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-079** | Core | Milestone C full personal JARVIS is the final goal; B is a checkpoint. | **R**; Roadmap `:40` | Governance | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-080** | Core | Durable separate conversation, project, agent and goal attention workspaces. | **R**; D45, D51 | Partial (Chat is global) | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-081** | Core | Adaptive fast/deep/specialist reasoning with protected resident brain. | **R**; D50, D59 | Partial | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-082** | Security | Independent watchdog catches reasoning loops, weak evidence and resource misuse. | **R**; D14, D31 | Partial | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-083** | Memory | Source/time/confidence-aware memory separates facts, observations, hypotheses and history. | **N**; — | Partial (source hashes) | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-084** | Memory | Consolidate and expire authorized memory while retaining protected audit evidence. | **N**; — | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-085** | Memory | Evidence-grounded knowledge graph with scoped causal hypotheses. | **N**; — | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-086** | Autonomy | Independently research useful initiatives within existing grants and escalate protected acts. | **R**; D63 (research is on demand, the narrower case) | Prototype | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-087** | Resources | Graceful pause/checkpoint/resume, except urgent safety stops. | **R**; D57 ("finish safe step then pause") | Implemented/tested | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-088** | Perception | Optional, CJ-controlled and visible local-first environmental sensing. | **R**; D63 (mic indicator, push-to-talk) | Prototype/disabled | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-089** | Perception | Efficient event-driven sensing is the default foundation; see ADR-118 for full Work Mode. | **N**; — | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-090** | Perception | Adaptive interruptible voice and natural turn-taking; ambient media is untrusted. | **R**; D12, D63 | Prototype/disabled | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-091** | Interface | Shared JARVIS identity, conversations and controlled cross-device handoff; eventual ambient presence. | **R**; D55 | Partial (private HTTPS) | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-092** | Reliability | Failover only after exclusive authority/fencing and effect reconciliation. | **N**; — | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-093** | Resources | Adaptive resource-aware work placement across approved hardware. | **N**; — | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-094** | Perception | Milestone C predictive multimodal world model, grounded in validated sensor state. | **N**; — | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-095** | Perception | Persistent evidence-linked device/object identity, provisional vs verified. | **N**; — | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-096** | Perception | Passive object/device discovery; separate trust admission and active control. | **N**; — | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-097** | Perception | Verify physical/digital hypotheses using simulation and permitted low-risk tests. | **N**; — | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-098** | Perception | Independently calibrate world model, quarantine unreliable knowledge and preserve CJ correction controls. | **N**; — | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-099** | Governance | Evaluate intelligence by real CJ outcomes, not activity or gamed metrics. | **N**; — | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-100** | Execution | Create missing tools in authorized isolated projects with builder/auditor/testing gates. | **A**; **A6** vs D4 | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-101** | Execution | Versioned tool contracts, compatibility tests, shadow/canary and rollback paths. | **R**; D24 (qualified tags/pins) | Partial | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-102** | Execution | Deprecate reversibly; CJ gates irreversible deletion and project retirement. | **R**; D55, D56 | Partial | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-103** | Execution | Consolidate duplicate capabilities after independent checks; never transfer secrets/grants. | **N**; — | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-104** | Reliability | Living architecture, versioned runbooks and independently demonstrated human-only recovery. | **R**; D30 | Partial (no live drill) | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-105** | Reliability | Declarative versioned infrastructure, drift detection, dry-run and governed reconciliation. | **R**; D43 | Partial | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-106** | Identity | Trusted broker and independently recoverable, CJ-controlled credential root. | **R**; D9, D64 | Partial | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-107** | Identity | Verifiable human/device/worker/service identity with scoped, expiring sessions. | **R**; D55 | Partial | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-108** | Security | Graduated compromised-worker isolation, preserved forensics and verified-safe task recovery. | **N**; (D27 is a different scope) | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-109** | Security | Track provenance/contamination, quarantine affected dependencies and gate restoration. | **N**; — | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-110** | Reliability | Tamper-evident causal event ledger with offline buffering and explicit uncertainty. | **R**; D10, D15 | Partial (not tamper-evident) | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-111** | Reliability | Replay incidents in isolated environments with external effects simulated/blocked. | **N**; — | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-112** | Execution | Promote independently verified incident regressions; CJ gates weakening/removal of protected tests. | **R**; CLAUDE.md ("never… weaken") | Process | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-113** | Resources | Resource-aware optional testing; required gates never skipped, incomplete checks block release. | **X**; **C2** vs D67 | — | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-114** | Release | Long-term autonomous release controller, **CJ approval immediately before EACH actual live release**, including local/canary; approval bound to exact candidate/target/material state; only previously approved safe recovery afterwards. | **X**; **C1** vs D67 | — | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-115** | Release | Rolling upgrades with compatible interfaces, dependency order and controlled isolation. | **N**; — | Partial (single host) | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-116** | Release | Expand–migrate–contract schemas, isolate rehearsals, prove recovery and flag irreversible boundaries. | **N**; — | Partial (`db.py:440`) | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-117** | Release | Independent health gates; halt rollout and use only preauthorized containment/rollback. | **N**; — | Partial (installer) | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-118** | Perception | Opt-in, genuinely continuous environmental awareness during enabled Work Mode; disclose gaps. | **N**; — | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-119** | Memory | Searchable Work Mode archive with user-controlled capture, history, retention and deletion. | **N**; — | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-120** | Identity | Routine voice within grants; fresh action-bound spoken challenge for eligible reversible acts, trusted authenticated approval for high-risk/destructive/release actions. | **N**; Consistent with D55 (approvals local) | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

| **ADR-121** | Perception | Mask/exclude sensitive screen content before storage/model exposure; stop affected capture source when protection cannot be trusted. | **N**; — | Absent | Reconstructed wording, ratified by CJ 2026-11-03 |

**ADR notes and binding cross-links**

- **ADR-023:** Below-64% / UNKNOWN confidence requires further permitted research **and mandatory CJ report** even if later improved. A calibrated method is technical planning, not a new authority grant.
- **ADR-028, ADR-030, ADR-060, ADR-081:** The resident brain is **CJ-pinned to interim `qwen3:8b`**; only CJ may change it after gated evaluation. Model routing remains within approved specialist lanes.
- **ADR-037, ADR-054, ADR-062, ADR-117:** Recovery and production actions use exact CJ-approved playbooks, verified current state, logs, and effect reconciliation. No general emergency override.
- **ADR-041–045, 047, 107:** CJ alone controls policy and approvals; grants must be scoped and independently enforceable. P3 global routine-approval toggle and a master-autonomy switch are **NOT adopted**.
- **ADR-049 and D53:** Autopromotion pertains only to independently verified, sanitized shared *nonpersonal* knowledge within grants. Agent instruction/personal-memory changes retain CJ review.
- **ADR-100, ADR-113, ADR-114:** Developing and testing tools in isolated approved workspaces does not mean promoting them to live capabilities. Every new release needs full gates, different-model audit, CJ exact approval.
- **ADR-089/118–121:** Work Mode is explicitly opted into, continuously aware to the extent permitted/provably maintained, has searchable authorized experience history, tiered permissions and fail-closed sensitive-screen protection; truthful observation gaps must be shown.
- **ADR-120:** Voice recognition is a convenience cue. Reversible voice confirmations require ephemeral exact-action challenge inside an authenticated session; high-risk/destructive/release actions require independent trusted-interface CJ approval. Spoken secrets/challenges are excluded from routine archives while sanitized approval-audit metadata is retained.

## 6. Audit clarifications AC-01–AC-14 (not separate ADRs)

The selections below were checked for compatibility with earlier ADRs; they add no new ADR numbers beyond ADR-118–121 already in §5. Their text is a reconstructed clarification of CJ's selected options, not a claim that the repo implemented them.

| Clarification | Topic | CJ selection | Ratified architectural interpretation / existing fit |
|---|---|---|---|

| AC-01 | Task state ownership | B | JARVIS reasons, but a persistent task engine owns tasks, checkpoints, progress and verified results. Same state is exposed in Holosphere. Fits 012,054,055,080. |

| AC-02 | Memory sharing | B | Project/agent memories remain scoped; non-secret, validated reusable lessons can be promoted to shared knowledge. Fits 018,049,050,083–085. Separate logical access scopes do not require separate physical databases. |

| AC-03 | Resident brain outage | B | Previously assigned, narrowly scoped tasks may finish only while independent authorizations, leases and safety controls remain verifiable. Otherwise pause; no new goals or self-promoted controller. Fits 054,055,087,092,107. |

| AC-04 | Multi-device handoff | B now / C goal | Share conversation and active objective across devices first; fully ambient authorized device presence and automatic handoff are the final Milestone C ambition. Fits 091. |

| AC-05 | Interruptions | B | Context-aware notices based on urgency, current activity, quiet hours and CJ settings. Fits 063. |

| AC-06 | Other people nearby | B | Shared-space sensing operates only under applicable recording/consent/privacy boundaries; avoid unnecessary third-party retention. Fits 088. |

| AC-07 | Work Mode compute | B plus CJ controls | Graduated resource modes: Balanced, Work Focused, Work Mode Priority, plus CJ-requested stronger suspension and automatically pausing more optional work under approved pressure limits. Never pause mandatory safety, authorization or audit. Fits 053,087,093. |

| AC-08 | End of Work Mode | C | Capture stops immediately; CJ picks full permitted archive, summary-only with eligible raw content discarded, or discard eligible session data. Protected audit evidence follows separate retention. Authorized background jobs resume safely. Fits 119,053,087. |

| AC-09 | Conflicting grants | C | JARVIS may analyze and propose a narrow temporary exception; until CJ authorizes it, explicit deny and protected safety policy win. Fits 041,042,044,047. |

| AC-10 | Supervisor outage | B | Restricted safety mode: pause work that needs missing enforcement; only independently enforceable, safe operations may continue; preserve evidence and notify. Fits 040,087,108. |

| AC-11 | Mid-operation revocation | B | Block new effects immediately, cancel in-flight work where safe, fence stale owners and reconcile partial/uninterruptible effects. Fits 042,054,055,107,110. |

| AC-12 | Unknown external outcome | B | Inspect real state and operation/effect ledger before retry; never blindly duplicate an uncertain operation. Fits 054,055,110. |

| AC-13 | Autonomous project creation | B | JARVIS may create isolated *new* projects only under CJ's existing authority. Pre-existing AITOOLS projects require explicit project-level grant; creation grants no deployment, spending or new credentials. Fits 014,034,036,070 and project-engine direction. |

| AC-14 | Completion and upkeep | C | Independently verify actual delivered outcomes, monitor continuing health when authorized, and open scoped follow-up work. A newly degraded outcome does not erase historical completion evidence. Fits 039,099,112. |

**Further CJ control requirements carried throughout:** Human-readable before/after progress notes, engineering change journal, exact task and effect evidence, limitations and uncertainty; CJ can inspect/export, annotate/correct, reject, pause/stop/revoke, alter authorized priorities or approaches, deny new grants, and request controlled recovery/rollback. The independent supervisor and protected ledger are never treated as optional merely to free compute for Work Mode. All actor/model data and sensor observations remain untrusted until verified.

**Work Mode resource tiers:** Balanced, Work Focused, Work Mode Priority, plus explicit CJ-requested stronger suspension and automated optional-work reductions within authorized limits. Hardware shortage does not justify disabling mandatory safety/audit or falsely claiming uninterrupted perception. Work Mode shutdown can retain the full authorized archive, keep permitted summary while expiring eligible raw, or discard eligible session content; security audit evidence follows distinct mandatory retention.

## 7. Claude Code's K1–K17 defect / gap register (source report §8)

These statuses are **Claude's reported read-only findings** and may be stale after the stated repository revision. They are not new results of this export.

| ID | Finding | Reported status / planning disposition |
|---|---|---|
| **K1** | Board hard-link read vulnerability (F1) | **RESOLVED** in source/v1.1.2+ per Claude; current live host bytes still need explicitly authorized verification. |
| **K2** | `list_md` can list hard-linked `.md` files which later reads refuse | LOW hypothesis; follow callers and check consistency in a separately authorized future test plan. |
| **K3** | GUI README hard-link wording inaccurate | CONFIRMED documentation defect; plan later safe documentation correction. |
| **K4** | `RESUME.md` current-status narrative stale after v1.1.3 | CONFIRMED process documentation drift; propose append, preserve history. |
| **K5** | Disabled dispatch labels `done` from process exit zero | OPEN, disabled; independent artifact/acceptance verifier needed for PEE. |
| **K6** | Phone identity, denied-device ACL and real CJ session acceptance | OPEN / UNVERIFIED physical-device acceptance. |
| **K7** | v1.1.7 candidate, tag and install incomplete | OPEN gate; untagged / not deployed as of Claude report. |
| **K8** | One-off v1.1.4/1.1.5 install wrappers, one aborted mid-switch | Recorded incident resolved; lessons and safeguards still process risk. |
| **K9** | No different-model cross-audit since v1.1.1 | OPEN historically; **new releases now require** it per A8, no presumed retrospective compliance. |
| **K10** | Real model, DPAPI, Google, voice, GPU and overnight notifications | UNVERIFIED real-provider/hardware acceptance. |
| **K11** | Actual live restore/rollback recovery drill | UNVERIFIED; test on isolated copies when separately authorized. |
| **K12** | 18 test skips in historic run | Limitation; classify applicability; never silently waive a required gate. |
| **K13** | No OS-enforced execution sandbox | GAP: must be built/verified on synthetic fixtures before PEE may touch non-synthetic data/projects. |
| **K14** | Missing foundations (task engine, supervisor, identity, causal ledger, Work Mode, etc.) | GAP; design dependency-aware roadmap, do not claim completed. |
| **K15** | ADR register lacks full verbatim source provenance | UNVERIFIED historical wording. **CJ has now ratified reconstructed summaries** for forward design; originals still not claimed recovered. |
| **K16** | AITOOLS read tool events lack actual file-path detail | CONFIRMED at reported source; A7 requires per-file path event logging in future authorized work. |
| **K17** | Possible AITOOLS read content flow to cloud model lanes | UNVERIFIED; trace model lane/data class/connector routing read-only, then gate any repair separately. |

## 8. Proposed D68+ entries for future `RESUME.md` update — NOT WRITTEN

**These are suggested NEW D-series entries, distinct from ADRs.** This export has not inspected later live changes after Claude's reported HEAD; before a separately authorized documentation update, recheck `RESUME.md` for any newer D identifiers. **No ID or repo file is reserved or modified by this export.** The D1–D67 series remains intact and traceable.

| Proposed repo ID | Decision entry to append if available | Ratification/source |
|---|---|---|
| **D68 (PROPOSED)** | CJ confirms ADR-113/114: each NEW live release incl. local/canary requires full required clean-copy/D4 regression and all protected checks, a different-model independent audit, and immediate CJ approval bound to exact candidate/target/material state. D67's advance local release authorization and test/audit deferral portions superseded; historical defensive controls remain. Qualified emergency rollback obeys separate CJ-approved recovery playbook. | CJ 2026-11-03 C1/C2; A8 release audit, previously approved. |
| **D69 (PROPOSED)** | Distinguish builder and **different-model** independent auditor: same-model reviewer is supplemental only, no permanent time/budget waiver. | CJ 2026-11-03 A8 Option A (already captured in D68, split for audit trace). |
| **D70 (PROPOSED)** | 24/7 autonomous tasks within CJ-granted scopes; quiet hours govern notifications by default, per-item schedules still binding; D57 overnight-pause default superseded for governing future design. | CJ 2026-11-03 P1 B. |
| **D71 (PROPOSED)** | Pin resident JARVIS core to interim `qwen3:8b`. Only CJ can change the model after gated evaluation. D38 model-routing chain and fallback apply to approved specialists/workers, not automatic core substitution. | CJ 2026-11-03 A5 B + addition. |
| **D72 (PROPOSED)** | Independently validated, non-secret, privacy-filtered shared *nonpersonal* knowledge may be auto-promoted within explicit grants. D53 CJ-reviewed drafts still apply to agent instruction updates and protected personal memory. | CJ 2026-11-03 A4 B. |
| **D73 (PROPOSED)** | D4 narrowed: no unrestricted AI-written code execution inside resident engine. A separately owned, OS-isolated execution worker with controlled verifier may run authorized synthetic fixture code **only after** isolation tests prove blocked network, inherited credentials, path escapes and hard-linked inputs. First PEE fixture slice proves this before broader access; any promotion requires AITOOLS release gates. | CJ 2026-11-03 A6 B + exact proof conditions. |
| **D74 (PROPOSED)** | Reaffirm D66 feature freeze until CJ explicitly lifts it; read-only planning permitted, ratification implies no implementation. | CJ 2026-11-03 D66 A. |
| **D75 (PROPOSED)** | D49-scoped per-agent grants may read D54-permitted ordinary AITOOLS files through guarded local-first access, with **per-file canonical path logging**. Writes, dispatch, commands and off-machine material require separate explicit scoped authority. | CJ 2026-11-03 A7 B. |
| **D76 (PROPOSED)** | P3 is expressly **NOT ADOPTED**: no global master-autonomy switch or default-OFF routine-approval gate has been authorized by this architecture ratification. Only D49 per-agent scoped standing grants permit no-prompt routine actions; protected gates remain active. | CJ 2026-11-03 explicit rejection of P3. |

**D-series supersession annotations to propose when repo documentation updates are separately authorized:** D67 → ADR-113/114 (authorization + test/audit deferral superseded); D57 → P1 B; D4 → A6 B; D53 → A4 B; D38 → A5 B. D66 stays active. D49 and D54 gain the A7 and P3 clarifications. Preserve every earlier record as historical evidence; append, don't rewrite its authorship or backdate approval.

## 9. Implementation status, gap analysis and recommended planning sequence

**Important status source:** Claude Code consolidated report, §6, inspected `T:\010_AITOOLS\JARVIS-ENGINE` at HEAD `709be47` with a stated read-only workflow. This export did **not** re-open a live deployment or rerun its commands.

| Capability cluster | Reported evidence | Planning implication |
|---|---|---|
| Local supervised core, lifecycle, scheduler, pause and Holosphere | Implemented/tested in source; some host acceptance historical | Reuse what exists; inspect current GUI and shared state, don't rebuild by assumption. |
| D49 grants, exact-action approvals, no-replay checkpoints | Implemented/tested foundation | Extend enforcement to new connectors, leases and authenticated high-risk actions; no P3 shortcut. |
| Private HTTPS | Source/recorded operation, physical phone acceptance incomplete | Design further identity/device constraints and acceptance tests; do not claim finished secure remote access. |
| Encrypted backups, installer, schema migration and rollback | Fixtures and prior install logs | Respect CJ's new full-suite/new-release policy and rehearse recovery on separate authorized copies before release. |
| Project dispatch and real project edits | Prototype / disabled, process exit ≠ outcome | Plan durable PEE with independent verification and synthetic-first strict isolation proof. |
| Identity/safety supervisor/OS sandbox/tamper-evident ledger | Missing/partial | Fundamental trust boundaries; design before broad autonomous tool execution. |
| Work Mode, archive, sensitive-screen filters and predictive world model | Not delivered | Long-term Milestone C, staged without abandoning continuous-awareness end goal. |
| Live model/provider access, Google, voice, cloud-lane privacy, overnight | Unverified or disabled per report | Evidence-based separate acceptance. No silent provider access or new paid calls. |

**Recommended read-only planning order** (not build authorization):

1. Reconcile HEAD, active release and known fixes using nonmutating evidence inspection; map the D-series and ratified ADR constraints to actual modules and tests. Label source claims as confirmed/reported/unverified.
2. Specify authoritative persistent Project/Task/Attempt/Artifact/Effect contracts, CJ identity and grant checks, effect reconciliation, ownership/lease/fencing, independent completion verifiers and separate auditor roles.
3. Specify OS-level sandbox design and exact synthetic proof matrix (no network, no inherited credentials, no path escape, hard links refused), including independently measured counterexamples. **D66 freeze remains; design-only.**
4. Design the isolated, reversible first PEE fixture vertical slice and bounded connectors with accept/reject tests; distinguish future implementation gates from present authorization.
5. Plan shared Holosphere/phone/voice state, scoped memory and Work Mode continuous perception, raw archive, fail-closed masking, retention, sensor/privacy rules and resource tiers toward full Milestone C.
6. Prepare a staged dependency roadmap and review-only future builder brief with risks, effort assumptions, acceptance evidence, recovery strategy and explicit CJ decision requests. Don't turn it into an execution instruction.

## 10. Claude PLANNING ONLY contract

**Role:** Independent architecture-planning partner, not an implementation worker. The document permits *review and recommendation*, not execution or changing any real system.

**Inputs to inspect read-only:** This ratified reconstructed baseline; current `RESUME.md` and D-series originals; `CLAUDE.md`/`AGENTS.md`; current Git metadata; relevant source, tests, release plans, audit reports and manifests where access is appropriately authorized. No need to copy private repo files to external services without existing data permissions. Note that reading content for analysis is distinct from authorization to modify it.

**Required output:**

- Exact capability/evidence matrix: `OPERATIONAL` (current verifiable acceptance), `IMPLEMENTED/TESTED`, `PROTOTYPE/DISABLED`, `PLANNED/ABSENT`, and `UNKNOWN`, with source location and constraints.
- D-series vs ADR-011–121 crosswalk and precise supersession addendum, retaining original D texts; list any material policy question for CJ instead of choosing a weaker rule.
- Component contracts and data/state ownership for resident brain `qwen3:8b`, durable task engine, sandboxed execution lane, scoped capability registry, independent safety/identity/credential broker, work/archive memory, Holosphere/phone/voice, and effect-aware ledger/recovery.
- First PEE synthetic fixture plan and **test evidence specification**, with network isolation, credentials, hard-links, path traversal, no writes to originals, crash/retry/revocation behavior, independently verified outcome; do NOT run tests during planning.
- Release policy checklist: full clean-copy/D4 suite, independent different-model audit, exact pre-release CJ approval, separately bounded emergency recovery; no reversion to D67 exceptions.
- Ranked dependency roadmap toward complete Milestone C, incorporating privacy-preserving continuous Work Mode, resource priority tiers and searchable experience archive.
- Inspectable progress/evidence journal design and CJ controls to review, correct, reject, pause, change approved approach, revoke authority and request recovery.
- Detailed list of implementation gaps and confidence levels. Do not invent current installed state, test results, provider readiness or security assurances.

**Hard prohibitions during this planning session:** No code or tests, new files in the repository, CLI execution with side effects, edits to `RESUME.md`, writes/commits/tags/pushes, installations, restores, paid calls, config changes, live sensor capture, unattended actions, new account access or deployment. Not even a 'small corrective fix' is implicitly approved. Request a distinct CJ authorization before any follow-on build or verification that mutates state.

## 11. Source references and traceability

1. **Claude Code consolidated baseline report:** `Pasted text(20261103-180919).txt` (user-attached, 2026-11-03), §§1–8, especially §3 111 ADR provenance matrix, §4A conflicts C1/C2, §4B A1–A8, §4C P1–P4, §4D factual corrections, §7A recommended dispositions and §8 K1–K17. This is the principal source for repository evidence **as reported by Claude**.
2. **Pre-ratification summary register:** `JARVIS_01_ADR_Register_011-121.md` (conversation export, normalized summaries). Wording was reconstructed; this ratification affirms it for forward architecture.
3. **Architecture audit summary:** `JARVIS_02_Audit_Clarifications.md` (AC-01–AC-14 and ADR-118–121). No extra ADR IDs arise from compatible clarifications.
4. **Previous baseline / handoff:** `JARVIS_00_Baseline_Review.md`, `JARVIS_03_Claude_Planning_Only.md` and `JARVIS_CLAUDE_MASTER_ARCHITECTURE_HANDOFF_2026-11-01_v1.1.1.md`. Historical status and P3 master-switch/default-OFF wording in these documents is **superseded** by this 2026-11-03 ratification where conflicting; do not adopt it accidentally.
5. **Primary repo D decisions:** `10_DOCS/OPENJARVIS_PARITY_MAP.md`, `RESUME.md`, `10_DOCS/EXPEDITED_LOCAL_RELEASE_POLICY.md`, `CLAUDE.md` plus the release/audit files named in source #1. This export does not copy or alter them.
6. **CJ's current-turn explicit ratification:** P1=B; A5=B with pinned `qwen3:8b` and CJ-only gated changes; A4=B; A6=B with mandatory synthetic sandbox isolation proof; D66=A; A7=B with file read auditing; P3 not adopted. Earlier 2026-11-03 CJ choice fixed C2/A8 at full-suite/different-model Option A; ADR-114 per-release approval remains binding.

### Exact baseline status

**Ratified for forward architecture meaning:** 111 reconstructed-wording ADR summaries, the 14 previously adopted audit clarifications, and today's express supersessions and readings.  
**Still not historically verbatim:** Original ADR sentence-by-sentence source transcript.  
**Not yet implemented merely by ratification:** Everything in the future-capability and D68+ proposal tables.  
**Not authorized:** Development, testing, installation, release or any repository mutation.

> **FINAL AUTHORIZATION BOUNDARY:** **NO IMPLEMENTATION, RELEASE OR REPOSITORY CHANGE IS AUTHORIZED BY THIS DOCUMENT.** Any future implementation requires separate CJ-directed scope; each new live release requires full required regression, a different-model independent audit and CJ's fresh candidate-specific approval. Emergency recovery is limited to previously authorized playbooks for already-qualified state.
