# JARVIS INTERNAL — Architecture Audit Clarifications (DRAFT)

**Prepared:** 2026-11-03  
**Decision status:** 14 compatibility clarifications; these do not add 14 ADRs. Four genuinely new policies became ADR-118 through ADR-121.

The six audit sessions checked whether JARVIS's previously adopted decisions form one coherent system. This document keeps the original choice and the practical operating meaning. CJ's selected options are authoritative; these descriptions are normalized interpretations for confirmation.

| No. | Review area | CJ choice | Meaning and existing-ADR fit |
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

## Four NEW decisions created during audit

| ADR | Selected rule | What it adds |
|---|---|---|
| 118 | Opt-in continuous environmental Work Mode | During CJ-enabled sessions, awareness should remain continuous across permitted inputs, with honest gap reporting; this is more demanding than default event-based sensing. |
| 119 | Searchable experience archive | A searchable, time-linked history of permitted work-session audio/screen/observations, with per-source retention and CJ controls, separate from verified knowledge. |
| 120 | Risk-based voice authorization | Natural routine commands; fresh expiring challenge for eligible reversible actions; authenticated interface approval for high-risk, destructive and release actions. |
| 121 | Fail-closed sensitive-screen protection | Exclude/mask sensitive screen material *before* entering archive, model context or workers; stop affected capture when reliable masking is impossible. |

## Human oversight requirements retained throughout

- Show meaningful progress notes, completed/blocked task states, before/after records, source/evidence links, uncertainty and impact.
- Let CJ review/inspect/export, correct with recorded provenance, reject, pause, adjust approved priorities/approaches, revoke, and request rollback or recovery.
- Keep immutable original audit evidence separate from editable interpretations; no silent destructive cleanup.
- CJ alone can change governing policy, protected permission thresholds or release requirements; never treat a general routine-approval toggle as a blanket grant.
- Per-release CJ approval under ADR-114 is binding, including local releases and live canaries. Recovery after an approved release is limited to exact preauthorized procedures.

## Items that are still engineering questions, not automatically new CJ policy

1. Define concrete contracts for task IDs, scope, policy evaluation, effect idempotency, ownership and checkpoints.
2. Decide implementation layering for persistent memory, private raw experience archive and independently retained security audit evidence.
3. Specify what qualifies as a Work Mode continuous-awareness gap and how it is measured/displayed.
4. Test practical sensitive-screen protection, including unknown applications and redaction failure handling.
5. Define deterministic supervisor-independent controls for restricted operations during supervisor outage.
6. Verify that deployed project UI truly supports project-scoped state and grants; don't infer from labels.

**Status:** Audit clarifications recorded; technical contracts to be designed in Claude's PLANNING phase. No implementation authorized.
