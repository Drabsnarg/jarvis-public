# JARVIS INTERNAL — Consolidated Architecture Decision Register (DRAFT)

**Prepared:** 2026-11-03  
**Scope:** Complete *internal/personal* JARVIS, Milestone C  
**Owner/decision authority:** CJ  
**State:** 111 decisions adopted, ADR-011 through ADR-121 inclusive. **This is a normalized summary, not a verbatim transcript or final signed baseline.**

## How to read this register

- **Adopted** means CJ chose the architecture direction; it does **not** mean functionality is coded, tested or running.
- Each row condenses decisions previously made in the architecture interview. The short title is an editorial label, not necessarily the original question's exact title. Preserve source conversations and verify exact adopted wording before declaring this a frozen, independently traceable canonical register.
- **CJ alone** changes policy, permissions, protected safety gates, release requirements and other governing rules. Grants are scoped, expiring/revocable and audited. Every actual release, including local releases and live canaries, requires fresh CJ approval tied to the exact candidate and material state (ADR-114 as amended).
- Any action without provable current authority is refused or paused. Untrusted text, speech and sensor observations cannot authorize action. No autonomous action on pre-existing AITOOLS projects unless CJ expressly granted that project/scope. Every change must retain progress notes, before/after evidence, CJ review/correction/rejection/pause/authorized approach-change and recovery controls.
- The resident JARVIS brain stays pinned, while specialist workers can use approved alternative models. Milestone B is a practical checkpoint, **not** a substitute for the complete Milestone C goal.
- Previously recorded **D1–D67** are a distinct older decision series, not renumbered as ADRs. Where policy differs, see the supersession matrix in `00_BASELINE_REVIEW.md`.

## ADR decisions

| ADR | Area | Adopted decision, summarized |
|---|---|---|
| 011 | Core | Hybrid strategic control: JARVIS orchestrates and delegates bounded specialist work. |
| 012 | Execution | Code-first, enforceable workflows govern real actions, not unverified model claims. |
| 013 | Execution | Maintain a versioned shared capability library with separate scoped access. |
| 014 | Autonomy | Pursue approved goals proactively when relevant events arise. |
| 015 | Core | Hierarchical objectives, extendable to an explicit goal/dependency graph. |
| 016 | Memory | Learn from verified evidence, outcomes and CJ corrections. |
| 017 | Governance | Resolve conflicting recommendations by evidence, risk and governing policy. |
| 018 | Memory | Unified knowledge access with strict project/agent/privacy boundaries. |
| 019 | Autonomy | Agent evolution is evaluated and adopted only through controls. |
| 020 | Reliability | Stage capability evolution with validation and recovery. |
| 021 | Governance | CJ defines governing values and outcome scorecards. |
| 022 | Autonomy | Tier experiments by risk, isolation and reversibility. |
| 023 | Governance | Confidence below 64% or UNKNOWN triggers additional permitted research **and** a report to CJ; never invent confidence. |
| 024 | Autonomy | Low-risk reversible work may continue during uncertainty within existing grants. |
| 025 | Security | Match isolation and recovery requirements to risk and side effects. |
| 026 | Reliability | Recover interrupted workflows durably without duplicate effects. |
| 027 | Resources | Combine local-first and explicitly permitted external capacity within limits. |
| 028 | Core | Substitute approved specialist models, never silently swap the protected resident brain. |
| 029 | Autonomy | Continuously evaluate model/agent candidates independently before use. |
| 030 | Core | Protect the core brain; preserve future training portability without authorizing training now. |
| 031 | Memory | Curate future training data with provenance; fine-tuning remains deferred. |
| 032 | Security | Local-first processing, with governed external data export. |
| 033 | Memory | Synthetic learning material requires verification and labeling. |
| 034 | Business | Evidence-gated business research/offer preparation; spending and outreach protected. |
| 035 | Governance | Finance and material spending remain CJ-controlled. |
| 036 | Autonomy | Optimize/pause authorized projects; CJ gates permanent retirement or abandonment. |
| 037 | Reliability | Apply protected production incident fixes only through exact CJ-preapproved playbooks. |
| 038 | Business | Model customer commitments and SLAs as verifiable obligations. |
| 039 | Reliability | Closed-loop incident evidence, root causes and corrective follow-up. |
| 040 | Security | Independent safety supervisor with observe/restrict/suspend/stop powers within policy. |
| 041 | Governance | Only CJ may change governing policies and protected limits. |
| 042 | Governance | Explicit, scoped, time-bounded and revocable grants; standing grants remain restricted. |
| 043 | Governance | Persistent approval queue; CJ silence is never assent. |
| 044 | Governance | Approval is bound to exact action and material state; changes invalidate it. |
| 045 | Identity | Browser passphrase suffices for CJ authentication; action authorization is separate. |
| 046 | Identity | Unified human/device/agent/service identity with strict role boundaries. |
| 047 | Identity | Attenuated delegation never increases granted authority. |
| 048 | Agents | Persistent specialists reuse sanitized shared expertise within scope. |
| 049 | Memory | Independently validated reusable knowledge may be promoted within grants. |
| 050 | Memory | Correct invalid knowledge and dependent conclusions without erasing evidence. |
| 051 | Core | Arbitrate agent disagreements using evidence, not vote counts. |
| 052 | Autonomy | Independently evaluate self-improvements before gated adoption. |
| 053 | Resources | Protect resident-brain and safety capacity while scheduling other work. |
| 054 | Reliability | Idempotency, effect reconciliation and no blind retry of uncertain side effects. |
| 055 | Reliability | Leases, fencing and single ownership avoid split-brain execution. |
| 056 | Security | Worker trust tiers bound privileges and execution environments. |
| 057 | Security | Credential broker exposes scoped operations rather than secrets to agents. |
| 058 | Security | JARVIS may investigate/contain credential concerns; external rotation/revocation is CJ-gated. |
| 059 | Security | Internet, files, emails, audio and agents' outputs are untrusted data, not authority. |
| 060 | Resources | CJ-approved providers and per-project/data model scopes govern routing. |
| 061 | Security | Authorized passive monitoring/discovery; active scans need explicit target scope. |
| 062 | Reliability | Predictive operations may run only preapproved safe remediation. |
| 063 | Interface | Context-aware interruption and notifications with CJ-managed escalation. |
| 064 | Memory | Personal context distinguishes CJ-confirmed facts from assumptions. |
| 065 | Memory | Evolving private personal model with provenance, consent and correction. |
| 066 | Core | Persistent, critical long-term intellectual partnership. |
| 067 | Autonomy | Proactive growth partner, without imposing goals. |
| 068 | Governance | Outcome measures and reflective review, with CJ editing priorities. |
| 069 | Autonomy | Explore strategies autonomously; CJ adopts protected strategy changes. |
| 070 | Autonomy | Evidence-based project portfolio optimization within grants. |
| 071 | Autonomy | Stage high-upside experiments with protected spending/commitment gates. |
| 072 | Business | Prepare inventions; CJ decides disclosure and IP commitments. |
| 073 | Business | Prepare product candidates; CJ gates launch and protected commitments. |
| 074 | Business | Maintain authorized products; new live releases require CJ approval. |
| 075 | Business | Shared product core with tenant isolation and dedicated deployment option. |
| 076 | Business | Support software lifecycle without unauthorized enforcement/retirement. |
| 077 | Business | Only preapproved factual incident notices; commitments stay CJ-gated. |
| 078 | Business | Customer support remains AI-assisted **human** support, not unrestricted AI service. |
| 079 | Core | Milestone C full personal JARVIS is the final goal; B is a checkpoint. |
| 080 | Core | Durable separate conversation, project, agent and goal attention workspaces. |
| 081 | Core | Adaptive fast/deep/specialist reasoning with protected resident brain. |
| 082 | Security | Independent watchdog catches reasoning loops, weak evidence and resource misuse. |
| 083 | Memory | Source/time/confidence-aware memory separates facts, observations, hypotheses and history. |
| 084 | Memory | Consolidate and expire authorized memory while retaining protected audit evidence. |
| 085 | Memory | Evidence-grounded knowledge graph with scoped causal hypotheses. |
| 086 | Autonomy | Independently research useful initiatives within existing grants and escalate protected acts. |
| 087 | Resources | Graceful pause/checkpoint/resume, except urgent safety stops. |
| 088 | Perception | Optional, CJ-controlled and visible local-first environmental sensing. |
| 089 | Perception | Efficient event-driven sensing is the default foundation; see ADR-118 for full Work Mode. |
| 090 | Perception | Adaptive interruptible voice and natural turn-taking; ambient media is untrusted. |
| 091 | Interface | Shared JARVIS identity, conversations and controlled cross-device handoff; eventual ambient presence. |
| 092 | Reliability | Failover only after exclusive authority/fencing and effect reconciliation. |
| 093 | Resources | Adaptive resource-aware work placement across approved hardware. |
| 094 | Perception | Milestone C predictive multimodal world model, grounded in validated sensor state. |
| 095 | Perception | Persistent evidence-linked device/object identity, provisional vs verified. |
| 096 | Perception | Passive object/device discovery; separate trust admission and active control. |
| 097 | Perception | Verify physical/digital hypotheses using simulation and permitted low-risk tests. |
| 098 | Perception | Independently calibrate world model, quarantine unreliable knowledge and preserve CJ correction controls. |
| 099 | Governance | Evaluate intelligence by real CJ outcomes, not activity or gamed metrics. |
| 100 | Execution | Create missing tools in authorized isolated projects with builder/auditor/testing gates. |
| 101 | Execution | Versioned tool contracts, compatibility tests, shadow/canary and rollback paths. |
| 102 | Execution | Deprecate reversibly; CJ gates irreversible deletion and project retirement. |
| 103 | Execution | Consolidate duplicate capabilities after independent checks; never transfer secrets/grants. |
| 104 | Reliability | Living architecture, versioned runbooks and independently demonstrated human-only recovery. |
| 105 | Reliability | Declarative versioned infrastructure, drift detection, dry-run and governed reconciliation. |
| 106 | Identity | Trusted broker and independently recoverable, CJ-controlled credential root. |
| 107 | Identity | Verifiable human/device/worker/service identity with scoped, expiring sessions. |
| 108 | Security | Graduated compromised-worker isolation, preserved forensics and verified-safe task recovery. |
| 109 | Security | Track provenance/contamination, quarantine affected dependencies and gate restoration. |
| 110 | Reliability | Tamper-evident causal event ledger with offline buffering and explicit uncertainty. |
| 111 | Reliability | Replay incidents in isolated environments with external effects simulated/blocked. |
| 112 | Execution | Promote independently verified incident regressions; CJ gates weakening/removal of protected tests. |
| 113 | Resources | Resource-aware optional testing; required gates never skipped, incomplete checks block release. |
| 114 | Release | Long-term autonomous release controller, **CJ approval immediately before EACH actual live release**, including local/canary; approval bound to exact candidate/target/material state; only previously approved safe recovery afterwards. |
| 115 | Release | Rolling upgrades with compatible interfaces, dependency order and controlled isolation. |
| 116 | Release | Expand–migrate–contract schemas, isolate rehearsals, prove recovery and flag irreversible boundaries. |
| 117 | Release | Independent health gates; halt rollout and use only preauthorized containment/rollback. |
| 118 | Perception | Opt-in, genuinely continuous environmental awareness during enabled Work Mode; disclose gaps. |
| 119 | Memory | Searchable Work Mode archive with user-controlled capture, history, retention and deletion. |
| 120 | Identity | Routine voice within grants; fresh action-bound spoken challenge for eligible reversible acts, trusted authenticated approval for high-risk/destructive/release actions. |
| 121 | Perception | Mask/exclude sensitive screen content before storage/model exposure; stop affected capture source when protection cannot be trusted. |

## Binding amendments / cross-links

1. **ADR-114 (CJ amendment to Option C):** Every actual live release, including a local release, requires its own CJ material-state-bound approval. Autonomous staging/monitoring after approval cannot promote a different candidate without a new approval; a preauthorized rollback is not authority to release new code.
2. **ADR-089 + ADR-118:** Event-driven lightweight perception remains the resource-saving foundation outside Work Mode. When CJ expressly enables Work Mode, uninterrupted awareness is the objective; lightweight continuous perception can feed selective heavy analysis, but every awareness gap must be disclosed.
3. **ADR-091:** Shared device conversation is the near-term approach; ambient automatic movement between approved devices remains the Milestone C target.
4. **ADR-119 + ADR-121:** Work Mode archive is opt-in and scoped; raw data must be filtered for protected content before ingestion. CJ can choose shutdown retention profiles, without silently deleting protected forensic/audit evidence.
5. **ADR-120 + ADR-044/045/059/107:** Voice recognition and spoken confirmations are convenience and action confirmation, not unrestricted identity proof. High-risk approvals use authenticated CJ interface and exact action/material state; recording of one-time spoken codes in ordinary Work Mode archives is prohibited.
6. **ADR-023:** Low/UNKNOWN confidence must be investigated and reported, even if later resolved. Scores must be calibrated/evidence-based, not fabricated numeric estimates.
7. **ADR-078:** External customer-facing autonomy was explicitly limited to AI-assisted human customer support. Do not infer additional external support authority from broader personal JARVIS autonomy.
8. **Older D-series rules:** They are a separate historical register. Do not silently replace its text. Use a supersession annotation with direct references and CJ approval.

## Source and verification limits

**Source of ADR-011–121:** CJ's architecture discussion and the consolidated conversational decision context. The source Library files inspected (`JARVIS_CLAUDE_MASTER_ARCHITECTURE_HANDOFF_2026-11-01_v1.1.1.md`, `RESUME.md`, November 1 independent audit, master capability roadmap) do **not** themselves contain verbatim ADR-011–121 text. Therefore this register is a review-ready **reconstruction**, not independently source-line-verified canonical ADR wording. For formal freeze, attach/export original decision exchanges or check them against CJ's recorded approvals; explicitly mark any discrepancies. Do not claim the original 111 decisions were saved into the JARVIS repository.

**Status:** DRAFT — not implemented, not a frozen baseline, not a release authorization.
