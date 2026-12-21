# JARVIS consolidated architecture baseline: for CJ ratification (Stages 1–2, planning only)

**Context.** CJ asked for a read-only review of the 2026-11-03 architecture package against this repo, and for one consolidated baseline that CJ can review and explicitly ratify.

- All 111 ADR IDs are kept, each with its recorded intent.
- Each ADR is checked against the primary records in this repo.
- Missing history (no record found) is kept separate from real conflicts.
- Settled decisions are not reopened unless there is a specific, material concern.

**Status of this document:** **ADOPTED ARCHITECTURE — RECONSTRUCTED WORDING — NOT YET RATIFIED.** Every ADR text below is copied from the package's reconstructed register and must not be read as CJ's original words.

**What approving it does:** nothing operational. There is no repo write, no implementation, no configuration change, no commit and no deploy. The only next step is CJ's ratification decisions in section 7.

Session facts:
- **Location: CONFIRMED.** I am in `T:\010_AITOOLS\JARVIS-ENGINE`, on the volume labeled `AITOOLS`. HEAD = origin/main = `709be47` (as of the last local fetch).
- **What I did:** read-only file reads and read-only commands. No network, no tests, no `C:\Jarvis` access.
- **Package integrity:** all 4 package hashes match the manifest. The files are in the subfolder `…\JARVIS_ARCHITECTURE_BASELINE_RECREATED_2026-11-03\`.

---

## 1. Primary records used for cross-checking

| Record | Covers | Reliability |
|---|---|---|
| `10_DOCS/OPENJARVIS_PARITY_MAP.md:62-565` | D1–D34, D37–D49 (CJ-approved, dated 2026-10-18 to 10-29) | Primary repo record |
| `RESUME.md:61-77,146,153,248-290` | D35, D36, D50–D67 | Primary repo record; **stale after v1.1.3** |
| `10_DOCS/EXPEDITED_LOCAL_RELEASE_POLICY.md` | Full text of D67 | Primary |
| `10_DOCS/JARVIS_MASTER_CAPABILITIES_AND_ROADMAP_20261101.md` | The approved vision and operating limits | Auditor's record of CJ direction |
| `10_DOCS/PHASE0_GROUND_TRUTH_20261017.md` (grep hits) | Operating hours: "while-home hours first, easing into 24/7" | Primary, historical |
| `CLAUDE.md` | Builder/auditor separation and evidence rules | Primary governance |
| Source and audits | Implementation status (section 6) | Evidence |

**Not available (UNVERIFIED):**
- No ADR-011–121 source text exists in the repo. The register says so itself (`01_…md:146`).
- `JARVIS_CLAUDE_MASTER_ARCHITECTURE_HANDOFF_2026-11-01_v1.1.1.md` and `RESUME(2).md` are absent; glob found nothing.

## 2. Provenance classes

- **R — Corroborated.** A repo primary record states a compatible rule. Only the exact wording needs ratifying.
- **N — Missing provenance.** No repo record exists, and nothing contradicts it. It needs wording confirmation only, and is **not** a conflict.
- **A — Material ambiguity.** The recorded intent can be read in ways that change authority or architecture, given a repo record. CJ should confirm a reading (section 4B).
- **X — Real conflict.** A dated repo primary record says otherwise (section 4A).

**Tally: R 52 · N 52 · A 5 · X 2 = 111.**

## 3. Consolidated ADR baseline (all 111; intent = reconstructed register text)

| ADR | Recorded intent (RECONSTRUCTED) | Prov | Primary record / note | Implementation (section 6 labels) |
|---|---|---|---|---|
| 011 | Hybrid strategic control; JARVIS orchestrates and delegates bounded specialist work | R | D1, D18 | Partial |
| 012 | Code-first enforceable workflows govern real actions, not model claims | R | D1 ("rules decide"), D21 | Partial (F3 open, disabled) |
| 013 | Versioned shared capability library, scoped access | R | D5, D53 | Partial (inert skills) |
| 014 | Pursue approved goals proactively on relevant events | N | — | Absent |
| 015 | Hierarchical objectives → goal/dependency graph | N | — | Absent |
| 016 | Learn from verified evidence, outcomes, CJ corrections | R | D53 (suggestions are drafts for CJ) | Partial |
| 017 | Resolve conflicting recommendations by evidence, risk, policy | N | — | Absent |
| 018 | Unified knowledge access with strict project/agent/privacy boundaries | R | D54, D62 | Partial |
| 019 | Agent evolution adopted only through controls | R | D7, D53 | Partial |
| 020 | Stage capability evolution with validation and recovery | R | D22, D24 | Partial |
| 021 | CJ defines governing values and outcome scorecards | N | — | Absent |
| 022 | Tier experiments by risk, isolation, reversibility | N | — | Absent |
| 023 | Confidence <64% or UNKNOWN → more permitted research **and** report to CJ; no invented confidence | A | **A1** | Absent |
| 024 | Low-risk reversible work may continue during uncertainty within grants | N | — | Absent |
| 025 | Match isolation and recovery to risk and side effects | N | (D27 covers storage only) | Partial (Job Objects) |
| 026 | Durable recovery of interrupted workflows without duplicate effects | R | D59 ("never repeat uncertain side effects") | Partial |
| 027 | Local-first plus explicitly permitted external capacity within limits | R | D34, D38 | Partial |
| 028 | Substitute approved specialist models; never silently swap the protected resident brain | A | **A5** vs D38 | Partial |
| 029 | Evaluate model/agent candidates independently before use | R | D11 | Partial |
| 030 | Protect core brain; keep training portability; no training now | R | D7, D53 ("not weight training") | Consistent |
| 031 | Curate future training data with provenance; fine-tuning deferred | R | D7 | Absent (deferred) |
| 032 | Local-first processing, governed external export | R | D8, D54 | Partial |
| 033 | Synthetic learning material verified and labeled | N | — | Absent |
| 034 | Evidence-gated business research/offers; spending and outreach protected | R | D60, D61 | Prototype/disabled |
| 035 | Finance and material spending CJ-controlled | R | D55, D60 | Consistent |
| 036 | Optimize/pause authorized projects; CJ gates retirement/abandonment | R | D55, D56 | Partial (agents, not projects) |
| 037 | Production incident fixes only via exact CJ-preapproved playbooks | A | **A2** | Absent |
| 038 | Customer commitments/SLAs as verifiable obligations | N | — | Absent |
| 039 | Closed-loop incident evidence, root cause, follow-up | N | — | Process only |
| 040 | Independent safety supervisor: observe/restrict/suspend/stop | N | (D15 kill switch is related) | Absent |
| 041 | Only CJ changes governing policies and protected limits | R | D21; RESUME `:59` | Partial |
| 042 | Explicit, scoped, time-bounded, revocable grants; standing grants restricted | R | D49, D54; minor note **A3** | Partial |
| 043 | Persistent approval queue; silence is never assent | R | D15, D21 | Partial |
| 044 | Approval bound to exact action and material state | R | D55 | Partial |
| 045 | Browser passphrase suffices for CJ authentication; action authorization separate | R | D55; CJ-accepted private access | Partial |
| 046 | Unified human/device/agent/service identity, strict roles | N | — | Absent |
| 047 | Attenuated delegation never increases authority | R | D52 | Partial |
| 048 | Persistent specialists reuse sanitized shared expertise | R | D44, D51 | Partial |
| 049 | Independently validated reusable knowledge may be promoted within grants | A | **A4** vs D53 | Absent |
| 050 | Correct invalid knowledge without erasing evidence | R | D62 | Partial |
| 051 | Arbitrate agent disagreements by evidence, not votes | N | — | Absent |
| 052 | Independently evaluate self-improvements before gated adoption | R | D7, D53 | Absent (stub off) |
| 053 | Protect resident-brain and safety capacity while scheduling | R | D31 | Partial |
| 054 | Idempotency, effect reconciliation, no blind retry of uncertain effects | R | D3, D59 | Partial |
| 055 | Leases, fencing, single ownership | R | D52 (serial claims) | Partial (no fencing) |
| 056 | Worker trust tiers bound privileges and environments | N | — | Absent |
| 057 | Credential broker exposes scoped operations, not secrets | R | D9 | Partial |
| 058 | Investigate/contain credential concerns; rotation/revocation CJ-gated | N | — | Absent |
| 059 | Internet/files/email/audio/agent outputs are untrusted data | R | D5, D62 ("imported text is data, never grants") | Partial |
| 060 | CJ-approved providers and per-project/data model scopes govern routing | R | D8, D38 | Partial |
| 061 | Authorized passive monitoring; active scans need explicit scope | N | — | Partial (Monitor native off) |
| 062 | Predictive operations run only preapproved safe remediation | R | D23; see **A2** | Partial |
| 063 | Context-aware interruptions; CJ-managed escalation | R | D13, D58 | Partial |
| 064 | Personal context separates CJ-confirmed facts from assumptions | N | — | Absent |
| 065 | Evolving private personal model with provenance, consent, correction | N | — | Absent |
| 066 | Persistent critical long-term intellectual partnership | N | — | Chat only |
| 067 | Proactive growth partner without imposing goals | N | — | Absent |
| 068 | Outcome measures and reflective review; CJ edits priorities | N | — | Absent |
| 069 | Explore strategies; CJ adopts protected strategy changes | N | — | Absent |
| 070 | Evidence-based portfolio optimization within grants | N | — | Absent |
| 071 | High-upside experiments with spending/commitment gates | N | — | Absent |
| 072 | Prepare inventions; CJ decides disclosure/IP | N | — | Absent |
| 073 | Prepare product candidates; CJ gates launch | N | — | Absent |
| 074 | Maintain authorized products; new live releases need CJ approval | R | D24 | Process |
| 075 | Shared product core, tenant isolation, dedicated option | N | — | Absent |
| 076 | Lifecycle support without unauthorized enforcement/retirement | N | — | Absent |
| 077 | Only preapproved factual incident notices | N | — | Absent |
| 078 | Customer support stays AI-assisted **human** support | R | D61 (each send approved) | Absent |
| 079 | Milestone C full personal JARVIS is the goal; B is a checkpoint | R | Roadmap `:40` | Governance |
| 080 | Durable separate conversation/project/agent/goal workspaces | R | D45, D51 | Partial (Chat is global) |
| 081 | Adaptive fast/deep/specialist reasoning, protected resident brain | R | D50, D59 | Partial |
| 082 | Independent watchdog for loops, weak evidence, resource misuse | R | D14, D31 | Partial |
| 083 | Source/time/confidence-aware memory separating facts/hypotheses | N | — | Partial (source hashes) |
| 084 | Consolidate/expire memory; keep protected audit evidence | N | — | Absent |
| 085 | Evidence-grounded knowledge graph with scoped causal hypotheses | N | — | Absent |
| 086 | Independently research initiatives within grants; escalate protected acts | R | D63 (research is on demand, the narrower case) | Prototype |
| 087 | Graceful pause/checkpoint/resume except urgent safety stops | R | D57 ("finish safe step then pause") | Implemented/tested |
| 088 | Optional, CJ-controlled, visible local-first sensing | R | D63 (mic indicator, push-to-talk) | Prototype/disabled |
| 089 | Event-driven sensing as default foundation (see 118) | N | — | Absent |
| 090 | Adaptive interruptible voice; ambient media untrusted | R | D12, D63 | Prototype/disabled |
| 091 | Shared identity/conversations, controlled cross-device handoff | R | D55 | Partial (private HTTPS) |
| 092 | Failover only after exclusive authority/fencing and reconciliation | N | — | Absent |
| 093 | Resource-aware placement across approved hardware | N | — | Absent |
| 094 | Predictive multimodal world model grounded in validated sensors | N | — | Absent |
| 095 | Persistent evidence-linked device/object identity | N | — | Absent |
| 096 | Passive discovery; separate trust admission and control | N | — | Absent |
| 097 | Verify hypotheses via simulation and permitted low-risk tests | N | — | Absent |
| 098 | Calibrate world model, quarantine unreliable knowledge | N | — | Absent |
| 099 | Evaluate intelligence by real CJ outcomes | N | — | Absent |
| 100 | Create missing tools in authorized isolated projects with builder/auditor gates | A | **A6** vs D4 | Absent |
| 101 | Versioned tool contracts, compatibility tests, canary, rollback | R | D24 (qualified tags/pins) | Partial |
| 102 | Deprecate reversibly; CJ gates irreversible deletion/retirement | R | D55, D56 | Partial |
| 103 | Consolidate duplicates; never transfer secrets/grants | N | — | Absent |
| 104 | Living architecture, runbooks, independently demonstrated human recovery | R | D30 | Partial (no live drill) |
| 105 | Declarative versioned infrastructure, drift detection, dry run | R | D43 | Partial |
| 106 | Trusted broker, recoverable CJ-controlled credential root | R | D9, D64 | Partial |
| 107 | Verifiable identities, scoped expiring sessions | R | D55 | Partial |
| 108 | Graduated compromised-worker isolation, forensics, safe recovery | N | (D27 is a different scope) | Absent |
| 109 | Provenance/contamination tracking, quarantine, gated restore | N | — | Absent |
| 110 | Tamper-evident causal event ledger, offline buffering, uncertainty | R | D10, D15 | Partial (not tamper-evident) |
| 111 | Replay incidents in isolation with effects blocked | N | — | Absent |
| 112 | Promote verified incident regressions; CJ gates weakening tests | R | CLAUDE.md ("never… weaken") | Process |
| 113 | Resource-aware optional testing; required gates never skipped; incomplete checks block release | **X** | **C2** vs D67 | — |
| 114 | CJ approval immediately before EACH live release incl. local/canary, bound to exact candidate/target/state | **X** | **C1** vs D67 | — |
| 115 | Rolling upgrades, compatible interfaces, dependency order | N | — | Partial (single host) |
| 116 | Expand–migrate–contract schemas, rehearsals, irreversible flags | N | — | Partial (`db.py:440`) |
| 117 | Independent health gates; halt; only preauthorized rollback | N | — | Partial (installer) |
| 118 | Opt-in continuous awareness in enabled Work Mode; disclose gaps | N | — | Absent |
| 119 | Searchable Work Mode archive with CJ capture/retention/deletion control | N | — | Absent |
| 120 | Routine voice within grants; spoken challenge for reversible acts; authenticated approval for high-risk | N | Consistent with D55 (approvals local) | Absent |
| 121 | Mask/exclude sensitive screen content first; stop capture if protection fails | N | — | Absent |

**Binding amendments (register `:133-142`):**
- Amendment 1 (ADR-114): **X**, see C1.
- Amendment 2 (089 + 118): N, internally consistent.
- Amendment 3 (091): R (D55).
- Amendment 4 (119 + 121): N.
- Amendment 5 (120 with 044/045/059/107): N, consistent with D55.
- Amendment 6 (023): A1.
- Amendment 7 (078): R (D61).
- Amendment 8 (keep the D-series separate): R (RESUME `:59` practice).

**Audit clarifications:**
- AC-01: R; roadmap `:54,60` says a task engine owns states and a verifier owns completion.
- AC-02: A4.
- AC-03: N.
- AC-04: R (D55).
- AC-05: R (D58).
- AC-06: N.
- AC-07: N.
- AC-08: N.
- AC-09: N.
- AC-10: N.
- AC-11: R; private revocation is rechecked after the body read (RESUME `:238`).
- AC-12: R (D59).
- AC-13: A7.
- AC-14: R (roadmap `:48`, F3).

**The package's "five non-negotiable boundaries" (`00_…md:20-26`):**
1. R.
2. X (C1).
3. A7.
4. Missing provenance, P2, plus A5.
5. R (CLAUDE.md evidence rules).

---

## 4. Material issues register

### 4A. Real conflicts with a dated repo primary record: CJ decides

The package's own precedence rule (JARVIS_03 `:40`: "CJ's newest explicitly adopted policy choices… control") would settle both conflicts *once the ADR wording is ratified*. The material concern is to confirm the exact wording and the scope of what survives from D67. This does not reopen anything.

**C1 — HIGH — ADR-114 vs D67**

- **D67** (`EXPEDITED_LOCAL_RELEASE_POLICY.md:3`): *"CJ authorizes routine packaging and local installation of narrowly scoped development releases without repeated approval, when the current request also authorizes deployment."*
- **ADR-114 amendment** (`01_…md:135`, reconstructed): *"Every actual live release, including a local release, requires its own CJ material-state-bound approval."*
- **What actually differs:** D67 is not automatic deployment, because it still needs a request that authorizes deployment. But that request can come before the candidate exists, so it isn't tied to the candidate hash, the target or the risks. Practice already lines up: v1.1.7 is waiting for separate CJ approval (`RELEASE_PLAN_20261102_maintenance.md:46`).
- **Proposed interpretation:** if ADR-114 is ratified, it supersedes D67's *authorization* clause. Whether D67 survives as a test-breadth rule depends on C2.

**C2 — HIGH — ADR-113 vs D67 and v1.1.4/v1.1.5 practice**

- **ADR-113** (reconstructed): *"required gates never skipped, incomplete checks block release."*
- **D67** (`:8`): *"Full regression and separate Claude/Codex cross-audit may be deferred."*
- **Evidence of practice:** the broad D4 suite was waived and one-off install wrappers were used (`AUDIT_20261101_https_port_release.md:17`, `native_login_release.md:16`).
- **Material ambiguity:** whether full clean-copy/D4 regression counts as a "required gate".

### 4B. Material ambiguities: CJ confirms a reading, nothing is reopened

| ID | ADR vs record | The ambiguity | Proposed reading |
|---|---|---|---|
| A1 | ADR-023 | How "64% confidence" is measured is not defined anywhere | Engineering defines a calibrated method in Stage 3; CJ confirms only that the threshold is CJ's own number |
| A2 | ADR-037 / 062 / 114 | Three phrases name one class: "CJ-preapproved playbooks", "preapproved safe remediation", "previously approved safe recovery" | One CJ-maintained list of preapproved containment/rollback actions; nothing outside it is allowed |
| A3 | ADR-042 vs D49 | "Standing grants remain restricted" vs per-agent standing grants used "without asking" | D49 grants (explicit, scoped, revocable, rate-capped, logged) *are* the restricted form; no change (low) |
| A4 | ADR-049 / AC-02 vs D53 | D53: *"automatic suggestions remain drafts for CJ"*; ADR-049 lets validated knowledge be *promoted* within grants | Autonomous promotion applies only to shared non-personal knowledge; agent instructions and personal memories stay CJ-reviewed drafts |
| A5 | ADR-028 + boundary 4 vs D38 | **No repo record of a "pinned resident brain"** (searched, 0 hits). D38: *"local → free cloud → Claude last"* plus a manual selector | Missing provenance plus a material ambiguity: is the D38 chain "the brain", or must the core be pinned to one model with the chain for specialists only? |
| A6 | ADR-100 vs D4 | D4: *"No code-generating, code-executing agent inside the engine."* | A structured-edit Project Execution Engine with a fixed verifier fits D4; creating executable tools (ADR-100) needs CJ to narrow D4 explicitly |
| A7 | Boundary 3 / AC-13 vs D54 | D54: *"Ordinary read-only project content across AITOOLS authorized"* vs "no autonomous work on pre-existing projects without grant" | Reads are not "work"; D54 stands; writes and dispatch need a per-project grant (D54 already says so) |
| A8 | JARVIS_03 `:45` independence vs D35 and practice | Every release from v1.1.1 to v1.1.7 had a "same-model separate-agent" review, with the different-model review deferred | CJ defines what "independent auditor" means for release gates |

### 4C. Package claims that would change a primary record but have no primary source (missing provenance)

| ID | Package claim | Repo record | Disposition |
|---|---|---|---|
| P1 | `00_…md:44`: *"CJ's later autonomy clarification permits 24/7 authorized work; quiet hours principally govern notification interruptions"* | D57 (RESUME `:70`): *"Default availability 24/7, ordinary quiet hours 23:00–05:30… finish safe step then pause"*. Code: `agents.py:744-745`. Roadmap `:42`: *"existing quiet hours must remain the default"* | No source for the "later clarification" (searched). **D57 stays authoritative** until CJ ratifies P1 |
| P2 | "Pinned resident brain" (boundary 4; JARVIS_03 `:43`) | None | See A5 |
| P3 | "Master autonomy switch and default-OFF routine approval prompt gate" (JARVIS_03 `:42`; `00_…md:45`) | No such toggle recorded. Closest is D49's grants without a prompt | Confirm the wording and what it refers to (low) |
| P4 | "Historical handoff section 13 allowed expedited **automatic** local deployment" | Source file absent; repo D67 is conditional, not automatic | Treat as a description of D67; the wording overstates it |

### 4D. Factual drift in the package: not policy, correct before ratifying

- **Hard-link F1 is RESOLVED in source.** The fix is `project_guard.py:163-171,255-285`, in `97d69b7`, which is an ancestor of v1.1.2, v1.1.6 and HEAD (CONFIRMED via `git merge-base`). Installed closure is recorded for v1.1.2 (`AUDIT_20261101_v112_postinstall.md:31-38`).
- **The deployed baseline is v1.1.6** per dated evidence (2026-11-02), not v1.1.1.
- **Private HTTPS** at `:9443 → 127.0.0.1:8766` is recorded as live. Remote writes are limited to 3 routes (`private_access.py:25,230`).
- **v1.1.7** is a qualified source/package candidate: no tag, not installed.
- **D65–D67 exist**, and D66 is a feature freeze.

### 4E. Settled: recorded only, not reopened

- CJ accepted the same-user localhost proxy-provenance risk (`PRIVATE_ACCESS_QUALIFICATION.md:17`).
- D16 → D34 (local models).
- D50 approval.
- D60–D64 product direction.
- D27's accepted same-user storage risk.
- One-time gate waivers D28, D29, D32 and D41 (historical).
- D36 and D65: SUPERSEDED HISTORICAL RULES.

### 4F. Sequencing, not a conflict

**D66 feature freeze.** Its status is unclear because features were added later through per-task exceptions (`b867798`, private-access activation). It gates whether Stage 4 work can ever be authorized, so CJ should state its current status.

## 5. Proposed D-series supersession annotations

These are proposals only. They take effect only after ratification, and nothing has been written to the repo.

| D | Proposed annotation |
|---|---|
| D67 | "Authorization clause superseded by ADR-114 (ratified <date>); test-breadth clause per C2 ruling." |
| D57 | Unchanged unless CJ ratifies P1. |
| D38 | Annotate per the A5 ruling. |
| D53 | Annotate the scope of ADR-049 per A4. |
| D4 | Annotate per A6. |
| D54 | Cross-reference AC-13 per A7. |
| D16, D17, D28, D29, D32, D36, D41, D65 | Already superseded or historical; no change. |
| All other D1–D66 | Active; cross-indexed in section 3 and in the appendix. |

## 6. Stage 1 summary: implementation evidence

**Implemented and tested** (source plus recorded tests; I did not re-run any):
- Supervised core, pause and scheduler.
- Holosphere/Board, plus System Monitor.
- Versioned agents with a lifecycle and owned DAG delegation (`agent_management.py`).
- Grants (`grants.py:74,100,152`).
- Exact-action approvals (`action_approvals.py:19-20,39`).
- No-replay checkpoints (`job_checkpoint.py:1-14`).
- Quiet hours (`availability.py:59-62`; `agents.py:744`).
- Migrations, newer-schema refusal and restore marker (`db.py:433-440,488`).
- Encrypted backup, installer and rollback (fixtures only).
- Private HTTPS with a passphrase (`private_access.py`).

**Recorded operational** (2026-11-02; current state UNVERIFIED): v1.1.6 installed, with healthy manifest, pins and schema 22.

**Prototype or disabled** (`release_policy.py:6-9`): project dispatch (F3: `done` = exit 0, `project_dispatch.py:189`), Google, prospecting, voice (push-to-talk; wake word forced off, `voice.py:36`).

**Planned or absent:** Project Execution Engine, safety supervisor, unified identity, tamper-evident ledger (0 hits for a hash chain), OS sandbox (`jobobject.py` covers lifetime only), goal graph, Work Mode, archive and masking (0 hits), world model.

## 7. CJ ratification checklist

**Approving this checklist is not implementation or release authorization.**

- [ ] Confirm or correct the reconstructed wording of all 111 ADRs. Priority order: X, then A, then N. The R rows match existing records.
- [ ] **C1:** ratify the ADR-114 wording. Does it replace D67's authorization clause?
- [ ] **C2:** is full clean-copy/D4 regression a required gate for every live release, local ones included?
- [ ] **A8:** what counts as an "independent auditor": a separate same-model agent, or a different model?
- [ ] **P1:** quiet hours. Keep D57 (routine work pauses 23:00–05:30) or adopt "24/7 authorized work, quiet hours for notifications only"? If the latter, where is it recorded?
- [ ] **A5/P2:** what is the "resident brain"? Keep the D38 chain and selector for the core?
- [ ] **A4:** may JARVIS autonomously promote validated shared knowledge, despite D53's "drafts for CJ"?
- [ ] **A6:** does D4 still forbid engine-generated executable tools (ADR-100)?
- [ ] **A2, A3, A7, A1, P3:** confirm the proposed readings (low impact).
- [ ] **D66:** is the feature freeze still in force, and what would lift it?
- [ ] Approve the section 5 annotations for a *future, separately authorized* documentation pass.

## 7A. Recommended dispositions received: **RECOMMENDED, not yet CJ-ratified**

The recommendations were pasted into this session. They are recorded here as recommendations, not as CJ decisions. Their wording ("Your call") reads as advice to CJ, so I have not marked anything as ratified.

The pasted text uses my first draft's numbers. In this document: C3 = A8, C4 = P1, C5 = A5/P2, C6 = D66, C7 = A6, C8 = A7, C10 = K15/provenance.

| Item | Recommendation (as received) | Repo check / note |
|---|---|---|
| C1 | ADR-114 replaces D67's authorization clause; D67 survives only as a test-breadth rule inside a per-candidate approval | Consistent with the precedence rule. **Interaction with C2 (material):** if C2 is adopted, D67's test-breadth clause has nothing left to do. What would survive of D67 is only its safety clauses (keep integrations disabled; stop on an unresolved critical/high issue; keep the current qualified version until the new one is verified; never weaken gates). CJ should ratify C1 + C2 together, worded so as not to imply that test waivers remain. |
| C2 | Always require the full suite for any release | **CONFIRMED in the record:** full clean copy 912.002 s, staged D4 909.528 s (`RELEASE_PLAN_20261102_maintenance.md:40,42`), about 15 min each. The installer's Apply also runs its own staged D4 (`:98-99`), so one release is about 30–45 min of suite time. **Scope question:** ADR-114 treats preauthorized rollback to an already-qualified tag as recovery, not a release. Confirm that the full-suite rule doesn't block emergency rollback. |
| C3 | A different-model audit is mandatory before release; same-model review is a pre-check only; any exception is named in that release's approval request | Consistent with CLAUDE.md (builder and auditor roles). **Practical effect:** v1.1.1–v1.1.6 shipped without a different-model audit (K9). Under this rule, v1.1.7 needs one before release. When Codex built, Claude is the different-model auditor. |
| C4 | CJ's call: if CJ said it, record it as D68; otherwise D57 stands | Repo search found no record (section 4C, P1). **Interaction with C6:** a D68 also needs a behavior change (`agents.py:744-745` holds agent work during quiet hours). The ruling can be recorded now, but the code change would wait for a separately authorized build. |
| C5 | The resident brain is a role pinned to one CJ-named model, changed only by CJ; the D38 chain stays for workers and specialists | Partly supported by RESUME `:50`: *"a forced brain choice never falls back."* **Gap:** today's code has no separate brain role; Chat uses the lane/chain machinery (`wrapper.py:94`). Adopting this is a future design item (Stage 3), not a settings change. The qwen3:8b HYPOTHESIS stands; RESUME `:103` records only a 4-prompt synthetic benchmark. **CJ must name the model.** |
| C6 | The freeze stays; Stages 3–6 *planning* is allowed; building the Stage 4 slice waits for v1.1.7, phone acceptance and the Claude cross-audit backlog | Consistent with the handoff's next owner (gated v1.1.7 preflight) and with K6 and K9. Also holds D68 (C4) and the C5 brain-role work. |
| C7, C8 | Pending exact readings. C8 is acceptable "only if reads stay scoped and logged" | Exact readings below |
| C10 | Before Session B, check at minimum the ADR-114 amendment, ADR-118–121 and AC-01–14; ideally put the original export in `70_LOGS\ARCH_PACKAGE_20261103\` | Agreed. That folder is **inside the repo**, so placing the file is a repo write that CJ does or authorizes separately. This planning session cannot do it. |

### Exact proposed reading for C7 (D4 vs ADR-012/100). CJ confirms or rejects.

> **D4 as narrowed (proposed):**
> D4 forbids the JARVIS engine itself (the core and its in-process agents) from generating and executing code.
>
> D4 does **not** forbid:
> - (a) a worker returning structured edit data (path, original SHA-256, replacement bytes), never commands or scripts;
> - (b) a fixed, reviewed, versioned verification harness running against an isolated copy, in a separate owned process with a deadline, no inherited credentials and restricted network. That separate process is treated as D4's "execution lane".
>
> ADR-100 tool creation is allowed only as source code inside an authorized isolated project. A created tool becomes executable by JARVIS only as a new versioned capability, after builder/auditor gates, a different-model audit (C3) and per-release CJ approval (ADR-114).
>
> Until an OS-enforced sandbox exists (K13), (b) is limited to synthetic fixture projects.

**Why CJ must confirm:** (b) does run model-written code (the edited fixture) through the fixed harness. The original D4 places all code execution in *"CJ's Claude Code headless execution lane."* This reading widens that lane to an owned, isolated verifier process. **If CJ rejects it, the Stage 4 slice must send all validation through the Claude Code lane.**

### Exact proposed reading for C8 (D54 vs AC-13). CJ confirms or rejects.

> **D54 reads (proposed):**
> D54 lets JARVIS and its granted agents **read** ordinary content in pre-existing AITOOLS projects without a per-project grant, only:
> 1. through the content guard: allowlisted text extensions, protected-name denylist, no links or hard links, `999_PCARCHIVE` excluded, size cap, secret scan;
> 2. under an explicit, revocable per-agent read grant (D49);
> 3. with the content staying on the machine unless D8/ADR-032 data-class rules allow otherwise;
> 4. with every read logged.
>
> **"Work"** on a pre-existing project means any write, dispatch, command execution, deletion, or sending its content off the machine. Work needs an explicit per-project grant (AC-13).

**Repo evidence for the "scoped and logged" condition:**
- **Scoped: CONFIRMED.** The guard is at `project_guard.py:296-326`. The agent read path is `agent_tools.py:143-164`, with a secret scan at `:163`. Reads go through the grant check in `grants.py:229` onward.
- **Logged: only PARTLY CONFIRMED.** Each tool use writes `agent_tool_use` and an action-log line with agent, tool and result (`grants.py:235-238`). **The file path that was read is not recorded** (new item K16). If CJ requires per-file logging, condition 4 is not met today and needs a future change.
- **Stays on the machine: UNVERIFIED.** Whether read text can reach a cloud model lane depends on each agent's D8 data class. I have not traced it. Settle by reading `agents.py` `system_prompt`/lane selection and the `grants.py` data-class checks.

## 8. Known-defect and gap register (Deliverable 8)

| # | Item | Status | Verify (read-only) |
|---|---|---|---|
| K1 | F1 Board hard-link read | **RESOLVED** in source/v1.1.2+ (see 4D); limit: no atomic snapshot against a hostile same-user process | Current install: an authorized installed-manifest read |
| K2 | `list_md` lists multiply-linked `.md` entries (`project_guard.py:184-190`) that reads then refuse | HYPOTHESIS, LOW | Grep the callers of `list_md` |
| K3 | `jarvis_gui/README.md:150` says the guard can't tell hard links apart | CONFIRMED doc defect, LOW | — |
| K4 | RESUME stale since `83a2a84` (no v1.1.4–v1.1.7) | CONFIRMED, MEDIUM (process) | — |
| K5 | F3: dispatch `done` = exit 0 | OPEN, disabled | — |
| K6 | Private access: phone, denied-device ACL, CJ-session acceptance | OPEN/UNVERIFIED | Physical test |
| K7 | v1.1.7 untagged, no host preflight, not installed | OPEN gate | `git ls-remote --tags origin refs/tags/v1.1.7` |
| K8 | v1.1.4/v1.1.5 one-off install wrappers; one aborted mid-switch | RESOLVED incident; process risk | — |
| K9 | No different-model audit since v1.1.1 | OPEN (A8) | — |
| K10 | Real model, DPAPI, Google, voice, GPU, overnight delivery | UNVERIFIED | Bounded acceptance runs (authorized) |
| K11 | Live restore/rollback drill | UNVERIFIED | Authorized drill on a copy |
| K12 | 18 disclosed test skips | Limitation | — |
| K13 | No OS sandbox | GAP (blocks a safe PEE) | — |
| K14 | Absent foundations (section 6) | GAP | — |
| K15 | ADR register is reconstructed | UNVERIFIED provenance | CJ supplies the original exchanges |
| K16 | Agent AITOOLS reads are logged as tool events, without the path read | CONFIRMED (`grants.py:235-238`); a gap only if CJ requires per-file logging (C8) | — |
| K17 | Whether AITOOLS read content can reach cloud lanes | UNVERIFIED | Trace the agent lane/data-class selection in `agents.py` / `grants.py` |

## Appendix (a) Files actually read

- **Package:** the 4 files plus the manifest.
- **Repo:**
  - `RESUME.md` (full)
  - `10_DOCS/EXPEDITED_LOCAL_RELEASE_POLICY.md`
  - `10_DOCS/RELEASES.md`
  - `10_DOCS/RELEASE_PLAN_20261102_maintenance.md`
  - `10_DOCS/JARVIS_MASTER_CAPABILITIES_AND_ROADMAP_20261101.md`
  - `50_HANDOFF/HANDOFF_20261102_maintenance_continuation.md`
  - `60_AUDIT/AUDIT_20261101_v111_full_system.md`
  - `20_SRC/jarvis_engine/project_guard.py:150-327`
  - `release_policy.py`
  - `availability.py:55-84`
  - `agents.py:470-489,735-754`
  - `jarvis_gui/README.md:140-155`
- **Excerpts only (headings and grep hits):**
  - `OPENJARVIS_PARITY_MAP.md` (first lines of D1–D49)
  - `PHASE0_GROUND_TRUTH_20261017.md`
  - `PRIVATE_ACCESS_QUALIFICATION.md`
  - Audits: `document_security_recheck`, `v111_corrections`, `v112_qualification`, `v112_postinstall`, `activation_release`, `https_port_release`, `native_login_release`
  - Source: `private_access`, `action_approvals`, `job_checkpoint`, `project_dispatch`, `db`, `core`, `server`, `grants`, `agent_work`, `wrapper`, `jobobject`, `voice`, plus the test names in `test_project_document_security.py`
- **Git:** log, tags and targets, `merge-base`, `show --stat`.

## Appendix (b) What I could not verify, and the check that would settle it

1. **Installed state.** Settle with a CJ-authorized read-only manifest/pin/DB check, or an installer dry run without `-Apply`.
2. **Remote tag state.** Settle with `git ls-remote --tags origin` (a network read).
3. **Whether K1's tests pass at HEAD.** Not run, because the run writes fixtures; needs build authorization.
4. **The absent library files.** CJ places copies in the project.
5. **ADR source wording and the P1 clarification.** CJ exports the source conversation.
6. **Whether CJ approved each install from v1.1.2 to v1.1.6 at the time.** Repo records say so; CJ confirms.
7. **K2's impact.** Grep the callers of `list_md`.
8. **Full D1–D49 text.** Read `OPENJARVIS_PARITY_MAP.md:62-570` in full. I read only the first lines, so a D-row nuance could change an R/A class.

## Appendix (c) Questions only CJ can answer

These are the section 7 items C1, C2, A8, P1, A5, A4, A6 and D66, plus confirmation of the low-impact readings. No other questions are raised, and no settled decision is reopened.

**Stop point.** Stages 3–6 have not started. No repo file, configuration, commit or deployment was touched.
