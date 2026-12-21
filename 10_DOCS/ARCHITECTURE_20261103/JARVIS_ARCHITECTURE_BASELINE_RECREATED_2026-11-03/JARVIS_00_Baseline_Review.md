# JARVIS INTERNAL — Architecture Baseline Review (DRAFT)

**Date:** 2026-11-03  
**Owner:** CJ  
**Target:** Complete personal JARVIS, Milestone C; staged capability checkpoints are not the final product.  
**Decision coverage:** 111 adopted ADRs (ADR-011–121), 14 audit clarifications, 4 new ADRs created during audit (118–121).  
**Decision:** **SUITABLE FOR READ-ONLY TECHNICAL PLANNING REVIEW; NOT A FROZEN OR CJ-APPROVED FINAL BASELINE.**

## Purpose

Preserve CJ's adopted policy and end-state requirements while letting Claude inspect the actual repository *without changing it* and produce a practical, dependency-aware plan. This is not permission for source edits, tool execution with side effects, releases, training, spending, account creation, sensor activation or host changes.

## Files in this package

- `01_ADR_REGISTER_011-121.md` — 111 normalized one-row summaries plus binding amendments. **Not verbatim source extracts.**
- `02_AUDIT_CLARIFICATIONS.md` — 14 audit clarifications and ADR-118 through ADR-121.
- `03_CLAUDE_PLANNING_ONLY_HANDOFF.md` — the exact assignment to paste into Claude.
- `00_BASELINE_REVIEW.md` — review status, known conflicts, verification gaps, source references and CJ signoff conditions.

## Five non-negotiable architectural boundaries

1. **CJ owns policy and protected actions.** He can review, correct, reject, pause, revoke, adjust priorities/approved work and request recovery. Explanations and progress notes are mandatory.
2. **Every actual live release requires CJ's explicit material-state-bound approval**, including local self-updates, canaries and distributed rollout candidates. JARVIS may autonomously prepare and test, not skip this gate.
3. **No automatic work on existing AITOOLS projects without CJ's specific authorization.** New projects may be created only within existing grants and budget limits. Agent delegation cannot expand them.
4. **Pinned resident brain, specialist model flexibility.** Local-first with controlled provider/data access; full Milestone C environmental, intellectual and operational capability remains the destination.
5. **Real outcome evidence and recoverability.** Separate builder/auditor, mandatory verification, effect tracking, causal audit, independently possible human recovery, and truthful reporting of uncertainty or reduced capability.

## Historical implementation evidence — NOT live verification

Primary historical references in the user's Library:

- `JARVIS_CLAUDE_MASTER_ARCHITECTURE_HANDOFF_2026-11-01_v1.1.1.md` — then-current vision, approved operating rules, older local-release exception and reported v1.1.1 status.
- `RESUME(2).md` / current repository `RESUME.md` — old D-series decision history, audit status and change evidence.
- `JARVIS_MASTER_CAPABILITIES_AND_ROADMAP_20261101.md` — implementation classification and proposed isolated first execution-engine work slice.
- `AUDIT_20261101_v111_full_system.md` — independent audit: **NEEDS CORRECTIONS**, confirmed MEDIUM hard-link file-read boundary issue, plus lower-risk status/documentation findings.

**Evidence interpretation:** The last inspected independent audit dates to Nov 1, 2026 and examined v1.1.1. Later discussion may refer to different installed versions; do not assert what is currently deployed without a separately authorized read-only check. The November audit reports that the board-document reader accepted multiply linked files that another reader rejected; whether that was subsequently fixed is **UNVERIFIED**. General autonomous project execution, project-local chat/grants, broad terminal/tool delegation, Autonomy Control Center, voice/Work Mode and production external integrations were not established as operational by that report.

## Supersession and conflict matrix

| Older source / rule | Current adopted rule and interpretation | Evidence work still required |
|---|---|---|
| 2026-11-01 handoff section 13 permitted standing expedited **automatic local deployments** | **ADR-114 as amended supersedes this**: CJ approves EACH actual live release and canary, bound to candidate, target and current material state. Temporary expedited testing history cannot waive mandatory review. | Label older exception superseded without deleting history. Verify any still-active deploy automation before a future implementation phase. |
| Older D57 ordinary quiet hours 23:00–05:30 were interpreted as stopping most work | CJ's later autonomy clarification permits 24/7 *authorized* work; quiet hours principally govern notification interruptions, while task-specific restrictions still apply. | Check actual scheduling and notification configuration during technical planning. |
| Older handoff allowed general approval gate OFF for routine tasks | This is only a prompt convenience toggle. Explicit grants, protected approvals, security policy and per-release approval remain active. | Trace all entrypoints to a single effective authorization policy model. |
| Flexible model routing | Only specialist worker models may substitute; the resident JARVIS core stays pinned. | Trace current model lanes; do not change model settings during planning. |
| D53 revisions and approved knowledge import protections vs ADR-049/050 knowledge promotion | Permit independently validated shared reusable knowledge within grants, but do not autonomously rewrite CJ's protected imported personal memories or perform fine-tuning. | Trace mutable knowledge classes and exact permission/retention boundaries. |
| Legacy local release/audit exception reports independent cross-audit deferred | New mandatory audit/release requirements apply to future releases; a historical approved exception does not become standing permission to bypass them. | Determine current release/test evidence and unresolved exceptions, without running mutating tests in planning. |
| ADR-089 event-driven default sensing | **ADR-118** requires truly continuous awareness *during explicitly activated Work Mode*, with honest gap reporting. Outside Work Mode, lightweight event-driven sensing can remain the default. | Design practical hardware/perception architecture without pretending uninterrupted capture always succeeds. |

## Architecture-to-component map for Claude to validate

| Logical subsystem | Owns / does | Must not do |
|---|---|---|
| Resident JARVIS brain | Intent understanding, reasoning, goal planning, user interaction, worker orchestration | Bypass execution gateway, self-change policy, self-deploy a new release |
| Durable task/project engine | Task definitions, queue, state transitions, checkpoints, result ownership | Accept worker prose as proof of completion; modify pre-existing projects without grant |
| Scoped worker pool | Implement, research, test and report under scoped identities/leases | Inherit secrets, expand grant, issue protected commands directly |
| Authorization and credential broker | Enforce identity, current grants, action-bound approvals, protected tool interfaces | Treat trusted network presence, sensor audio or general toggle as authorization |
| Independent safety supervisor | Detect unsafe behavior, contain workers, enforce restricted mode | Be bypassable by worker model; silently expand privileges after failure |
| Knowledge and memory | Source-aware facts/hypotheses, private project memory and validated reusable knowledge | Copy protected raw data into common memory |
| Work Mode capture and archive | Continuous opted-in awareness, sensitive-screen filtering before ingestion, controlled raw archive/retention | Capture protected content if masking fails; turn sensor output into orders |
| Causal ledger/recovery | Auditable event/side-effect evidence, checkpoints, reconciliation, versioned human recovery | Assert complete certainty from incomplete or compromised logs |
| Holosphere, phone, voice | Multiple interfaces into the same state/authority; CJ correction/approvals | Maintain separate hidden permissions or issue high-risk voice-only approvals |
| Release controller | Staged testing/rollout *after* CJ approval of exact candidate; preapproved containment | Start a new real release/canary without fresh CJ approval |

## Current readiness verdict

**Complete enough to invite technical planning:** Core system ownership, authorization, privacy, development standards, milestone target, memory/work-mode requirements, recovery principles and live-release governance are defined.

**Not yet ready to freeze as the final authoritative baseline:**

1. The 111 ADR descriptions were normalized from conversation context; exact original wording and options have not been independently cross-linked to a complete source conversation export.
2. The full older D-series must be cross-indexed to identify remaining superseded rules in deployed configuration and older handoffs.
3. The actual repository and installed release have not been inspected in this review. The v1.1.1 hard-link defect needs a fresh status classification.
4. Runtime component interfaces and implementation details belong in Claude's read-only planning phase, not as invented facts in this register.
5. CJ has not yet reviewed and explicitly approved a frozen architecture baseline.

## Signoff sequence

- [ ] CJ reviews reconstructed ADR summaries and corrects any mismatch.
- [ ] Claude performs a strictly read-only technical inventory, reports drift/conflicts and proposes architecture-to-code mapping, dependencies and testing strategy.
- [ ] Any new policy-level conflicts return to CJ for a decision; no silent reinterpretations.
- [ ] Updated baseline and planning outputs receive CJ review/signoff.
- [ ] **Separate later implementation authorization**, with exact scope, may then be issued. No implied authority from approving a document.

**This package does not itself request or authorize any implementation.**
