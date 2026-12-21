# Session C: revised plan responding to AUDIT_20261103 F01–F08

**Status:** PLANNING ONLY. This plan file is the only thing written. No repo file, config, git state, test, installer, fetch or runtime was touched. D66 freeze stays in force. Nothing here authorizes a build.

**Labels:** CONFIRMED (read) = I read the code/doc myself this session; nothing executed. UNVERIFIED / HYPOTHESIS as in CLAUDE.md. "B §x" = `SESSION_B_PLAN_20261103.md` section x. "Ratified" = the ratified baseline.

**Context.** Codex audited the Session A/B architecture plans and found that completion proof, isolation proof, stale-writer handling and delegation taint were not yet sound enough to build from (F01–F08, verdict NEEDS CORRECTIONS). CJ made five decisions (D1–D5, 2026-11-03). This revision applies them and every required correction, so a future builder gets an unambiguous, testable spec. B stays the base document. Sections not restated here are unchanged except where §14 says so.

---

## 0. Session start and input integrity

| Check | Result |
|---|---|
| Location | **CONFIRMED.** `T:\010_AITOOLS\JARVIS-ENGINE`, volume label `AITOOLS`. |
| HEAD | **CONFIRMED.** `git log -1` = `b5c1ee0e7e65…` "Audit Milestone C architecture plan and isolation proof gaps". `merge-base --is-ancestor b5c1ee0 HEAD` = 0. No pull done. |
| Capabilities | File reads and read-only commands: yes. Network: not used. Writes: this plan file only. |
| Start reads | RESUME.md read. The newest note is `60_AUDIT/AUDIT_20261103_architecture_plan_review.md` (the subject here). The newest handoff is `HANDOFF_20261102_maintenance_continuation.md`; nothing newer is addressed to me. |
| SESSION_B hash | **CONFIRMED** `9681440E07354F5B89F40BDAB864BABA0C7454C8F38BF8ECA139D53B9AD90010`, which matches the brief. |
| SESSION_A hash | **CONFIRMED** `4D8301AC…6E8D`. It equals the hash CJ declared authoritative (B §13), so B's open item "copy not present yet" is **closed**. |
| Ratified baseline | Read in full; treated as authoritative. CJ D4/D5 supersede D-entries only where stated in §2. |
| D-number space | `git grep` for `D85`–`D99` in tracked `.md` files: no hits. The proposed D85–D89 numbers are free. |

---

## 1. Finding-by-finding disposition

I re-read every file:line the audit cites. **I accept all eight findings.** Each is either confirmed by code I read or a sound design gap. Three points of nuance appear below; none of them drops a finding.

| F | Re-check result (CONFIRMED read) | What changed | Where in this plan |
|---|---|---|---|
| **F01** HIGH | B §3.2 places the test runner and the code under test in one process. Sentinels and reruns do not form a trust boundary. Agreed. | **C8 rewritten per D1:** acceptance is a black-box I/O oracle running outside the sandbox. No trusted judge shares a process with changed code. Fixtures that can't be judged this way end `completed_unverified` and CJ accepts or rejects them. Sentinels and reruns are removed as proof; the second run is kept only as a nondeterminism check. Codex's three settling tests are added (V-01, V-02, V-03) plus nine more. | §5 C8; §6.4 (§3.6); B §3.2 independence paragraph replaced (§6.0) |
| **F02** HIGH | B §3.3–3.5 is as cited. `launcher.py:29-30` keeps profile vars; `jobobject.py:102` sets only KILL_ON_JOB_CLOSE. `pktmon.exe` and `CheckNetIsolation.exe` exist on this host (`Get-Command`). | The profile is pinned exactly: **LPAC**, zero capabilities, child-process creation blocked, full Job UI limits, a dedicated window station and desktop, and a per-attempt SID. Every I-test now has a positive control, correlated start and completion records, and a "crash, timeout or missing evidence = FAIL" rule. Added: IPv6, UDP, DNS with nonce receiver evidence, loopback aliases and exemptions, named pipes, COM/RPC/ALPC, shared sections, registry, spooler, clipboard/USER/atoms, token and effective-ACL inspection, read-side path escapes, link-denial evidence, no-ACE originals, and freeze/drain. Per D2, one CJ elevated run supplies pktmon packet evidence. The fallback account must pass the whole matrix. | §6.1–6.3 (§3.3–3.5) |
| **F03** HIGH | B §2.4 removes the old root's ACL, but an open handle survives a DACL change. B §2.3 `op_id` includes the postimage. Agreed. | New **quiescence protocol**: takeover requires proof that the prior holder process is dead, not only an expired lease. Lease validity (holder, token, unexpired) is checked at admission. Each attempt gets its own AppContainer SID. `op_id` is canonical and excludes the postimage, is enforced UNIQUE, and freezes the logical step and target. Logical targets map to attempt paths, and attempt-local targets are separated from persistent ones. Evidence snapshots are immutable. Codex's race tests become N-12 to N-19. | §3 |
| **F04** HIGH | **Codex is right on both edges.** `grants.py:222-226`: a delegated job sees only `use_ai` (other tools get `[]`), so B's child-read exploit is blocked. `agent_management.py:156-181` enqueues plain `text` with no run taint. `agent_work.py:100` and `agents.py:711` tag the child only with the parent's **declared** class. `agent_tools.py:309-311` tags the result with the child's declared class. `test_agent_management.py:78-93` guards the delegated-tool restriction. | K17-B corrected. The fix is now **bidirectional provenance**: classes, taints and source-project set propagate through delegation payloads, child prompts, outputs, checkpoints and later result retrieval. Unknown provenance becomes `unknown_provenance`, which is local-only and never collapses to `sensitive`. F-1/F-2 fixtures rewritten (F1-T1 to F1-T7). B:526's "currently unreachable" is withdrawn as unproven. | §7 |
| **F05** MED | `default_config.json:12` holds the placeholder `llama3.1:8b`. `local.py:11-17`: absent switch = off. `wrapper.py:190-196` skips local while the switch is off. Forced-local therefore has no working model on a fresh default. Agreed. | Superseded by **CJ D4 → proposed D86**: qwen3:8b becomes the default. JARVIS switches local on and loads/warms the model at startup under a recorded CJ rule. A fourth fixed launcher form starts Ollama. After load, JARVIS checks the bound digest and gets one bounded Chat-path reply. On any failure, Chat shows an honest unavailable state with no fallback. | §8 |
| **F06** MED | `action_approvals.py:71-77`: consume sets `consumed` once. Line 36's kind allowlist has no execution kind. B §2.5 step 4 can never pass for "run code". Agreed. | **C5 rewritten:** a mandatory conjunction (all denies, revocations, class, egress, project and task-state checks), then authority = standing grant **OR** exact protected-action approval. The approval atomically creates a monotonic **Task Execution Authorization (TEA)** budget that survives restart. A restore revokes it. Codex's tests become N-20 to N-26. | §4 |
| **F07** MED | Agreed. B §8 has no package for 092/093, 109/111 or 114/115, and does not name 064–068/075–078 as deferred. | **Per D3:** ADR-064–068 and ADR-075–078 are named DEFERRED. New contracts C12–C18 sit at C1–C11 level. The roadmap gains WPs 4-F, 4-G, 5-A–5-D, 6-A–6-F, 7-A–7-C, 9-A–9-F, 11-A–11-D and a new Phase 12. Dependency edges are fixed, the synthetic slice's interim enforcement owner is stated, and D78's wording is made consistent. A full 111 + 14 crosswalk is added. | §10, §11, §12 |
| **F08** MED | `OPENJARVIS_PARITY_MAP.md:275-283`: D23 "never edits or upgrades its own code or config". The ratified annotations (Ratified:434) omit D23. Agreed. | Superseded by **CJ D5 → proposed D85**, with an explicit D23 annotation saying what is superseded and what survives. | §9, §2 |
| Minor | `chat.py:286-321`: the facts table has no project-file tool, but `chat.py:420-422` feeds CJ's own messages into the prompt. `collect.py:868-885`: the handoff read and `fields_ok=False` are lazy. | Chat claim narrowed and K2 impact qualified. | §13 |

**Nuances (I agree with the finding in each case):**
1. **F01.** Under black-box acceptance, a pinned shim that imports `calc.py` still runs inside the sandbox. That is fine, because nothing inside the sandbox is trusted: the oracle judges only the bytes that cross the pipe, for inputs the sandbox couldn't predict. This depends on isolation, because a sandbox that could read the oracle's seed could cheat. So `verified_done` is unavailable until Audit A is READY (§5).
2. **F03.** For the slice, every Effect targets an attempt-local copy, so "two writes to one target" can only arise for persistent targets. The plan handles both classes explicitly instead of reconciling an old attempt's Effect against a fresh copy (§3.3).
3. **F04.** The exact-URL branch of `fetch_public_url` (`agent_tools.py:253`) still lets a tainted run fetch a CJ-approved exact URL. An exact GET can't carry run content, so I keep it. Codex's settling test also keeps it ("non-exact public-URL egress must remain refused").

---

## 2. Proposed D-entries and supersession annotations (NOT WRITTEN; for a later authorized RESUME pass)

| Proposed | Ruling (CJ, 2026-11-03) | Supersession / coexistence annotation |
|---|---|---|
| **D85** | JARVIS may author changes to its own code **as a proposer only**: in an isolated copy on C: through the PEE, never in the live install. A **protected core** is never JARVIS-editable. Every self-change passes the full ADR-114 gate: a different-model Claude/Codex audit, the full suites and CJ approval of the exact candidate. JARVIS never audits its own work. The output is a patch artifact on C:, constraint 10 holds, and Claude Code imports approved patches. Placement: after the PEE and the sandbox are proven. | **D23 SUPERSEDED in part.** Superseded: "never edits … its own code", only for *authoring a proposed patch in an isolated C: copy*. **Survives:** never edits the live install. Never edits its own **config** (D85 covers code only; D86 is a separate CJ rule, not a config edit). Never applies, imports, merges or deploys its own patch. Self-repair stays as D23 and D25 #7 define it: restart the same qualified service, roll back to the last qualified release, write a proposed fix as a task. An "upgrade" is only ADR-114 deployment of a CJ-approved immutable package; a recovery playbook is never the release controller. |
| **D86** | Resident brain default = `qwen3:8b`, replacing `default_config.json:12`. CJ authorizes JARVIS to switch the local lane on and to start, load and warm qwen3:8b at startup, as a **recorded CJ rule**. After load, JARVIS confirms the exact bound digest and one bounded Chat-path reply. On failure, Chat is honestly unavailable with the reason and never falls back. Starting Ollama is a fixed launcher form. | **D34 / `local.py:1-4` amended:** "only CJ flips it" becomes "CJ, or core acting under D86 at startup". The switch-on is logged as `actor=core, rule=D86`, and a CJ-written override `resident:autostart=off` wins. **D21 / D25 #7 amended:** one more fixed launcher form (§8.3) needs no per-action approval. Anything else that starts a program still does. **D80 F-6 gate** ("1-6 confirms the local model is on") is replaced by D86's startup checks. **P3 check:** this is one fixed, named action, not a global autonomy switch or routine-approval gate, so it is compatible with D76. |
| **D87** | Completion = black-box acceptance (D1). Changed code runs only as a program inside the sandbox. A fixed oracle outside judges its outputs. No test runner imports changed code. Unjudgeable fixtures end `completed_unverified`, and CJ accepts or rejects them. | Refines D73's "controlled verifier" and AC-14. |
| **D88** | ADR-064–068 and ADR-075–078 are **explicitly deferred** (named, not designed). Every other ADR/AC gets a WP and acceptance criteria. | The roadmap does not claim to cover the deferred ADRs. |
| **D89** | CJ performs **one** admin action during WP3 to enable outside-sandbox packet evidence: the built-in pktmon, or Windows Firewall logging as fallback (D2). | Operational detail of D73's proof. No standing admin authority. |

---

## 3. F03: revised C3 operation IDs, C4 leases and quiescence, C7 reconciliation

### 3.1 Writers that must be quiesced

| Writer | Lives in | How it is stopped |
|---|---|---|
| Sandbox tree (worker attempt, acceptance run) | Per-attempt Job owned by the PEE helper | Job terminate, then ActiveProcesses = 0 and every process handle signalled |
| Guarded copy writer | Inside the PEE helper process | Helper process death (the helper runs in a core-owned Job with KILL_ON_JOB_CLOSE, via `launcher.launch`, `launcher.py:167-187`) |
| PEE helper itself | Core-owned Job | Core terminates its Job and waits on the process handle. If core dies, kill-on-close ends the helper and its sandbox Jobs. |

### 3.2 C4 (revised): leases, fencing, quiescence

- **Lease row:** `resource`, `holder = (pid, process_creation_time, session_nonce)`, monotonic `fencing_token`, `expires_at`, `renewed_at`. Acquire and renew happen inside `BEGIN IMMEDIATE`.
- **Admission rule (every Effect, Attempt or Artifact write, and every renewal):** in the same transaction, `holder == mine` **AND** `token == current` **AND** `now < expires_at`. Expiry alone blocks new admissions, even with a current token (refusal `lease_expired`).
- **Takeover rule (quiescence):** a new holder may take a lease only when:
  - (a) the lease has expired or been released; **and**
  - (b) the prior holder is **proven dead**. Core holds the prior helper's process handle and it is signalled; or, after a core restart, OpenProcess on the recorded PID returns none, or a process whose creation time differs. **And**
  - (c) every sandbox Job recorded for that holder's Attempts reports ActiveProcesses = 0, or its recorded PIDs and creation times are all absent.
  - If (b) or (c) can't be proven, there is **no takeover**. The Task becomes `needs_cj` with reason `quiescence_unproven`, and uncertainty is preserved.
- **Per-attempt identity:** each Attempt gets its own AppContainer profile `jarvis.pee.<attempt_id>`, so a fresh SID. ACEs for that SID exist only on that attempt's copy and temp roots. After drain, the ACEs are removed and the profile is deleted. A stale process can't reach a new root, because the new root grants a different SID (an ACL change alone is not relied on; see Windows handle semantics).
- **Retry and final snapshot preconditions:** the prior Attempt tree is terminated and drained (I-30 protocol, §6.3), its SID ACEs are revoked, and every Effect of the Task is resolved (C7). Only then may a retry be admitted or the verifier's snapshot be taken.
- **Immutable evidence:** snapshots and artifacts go to a content-addressed store under the data root. Only the helper has an ACE there; no sandbox SID ever does. Files are written once and set read-only, and the hash is recorded in the DB before use. The hash is re-checked after use, and a mismatch means `evidence_changed`, which is FAIL.

### 3.3 C3 (revised): operation identity

- `op_id = SHA-256(canonical_json({"v":1, "task_id":T, "step":S, "target":L}))`. Canonical JSON means UTF-8, NFC, sorted keys, no insignificant whitespace, integers in decimal, no floats.
  - `S` is a **logical step id** frozen in the Task's acceptance spec at approval, e.g. `edit:1`.
  - `L` is a **logical target id** in the project namespace, e.g. `fixture:calc/calc.py`, never an attempt path.
- **The postimage is not part of `op_id`.** It is a field of the Effect row. A changed proposal for the same logical op is therefore the **same** op, and it can't create a new op that bypasses an unresolved one.
- **Target classes:**
  - `attempt_local` (a path inside an attempt copy). Effect rows are keyed `UNIQUE(op_id, attempt_id)`. The physical path is `attempt_root(attempt_id)/rel(L)`, stored in the row. A retry runs in a **fresh** copy from the original; the old Effect is reconciled against the **old, frozen** attempt copy for the record, never against the fresh copy.
  - `persistent` (anything that outlives an Attempt; none in the slice, and later e.g. the D54/D55 one-file write). Keyed `UNIQUE(op_id)`: one Effect row ever. A retry must reconcile it first. A different postimage for the same op is `reconciled_conflict` → `needs_cj`, never a second write.
- B's rule stays: before **any** next proposal, all pending Effects of the Task are resolved, even if the new proposal has different bytes.

### 3.4 C7 (revised): reconciliation

The B §2.7 table stands (target hash = postimage / preimage / neither), with three changes:
- (1) The table runs only after the quiescence preconditions in §3.2.
- (2) The observed target is the path recorded in the Effect row, read through a no-reparse handle by the helper.
- (3) For `attempt_local`, the outcome only labels history. For `persistent`, it gates any redo.

Uncertain external effects remain `uncertain` until CJ verifies them (unchanged).

### 3.5 New race tests (Codex's settling tests)

| Test | Scenario | PASS evidence (outside) |
|---|---|---|
| N-12 | Suspend the real helper writer thread after durable admission, before the write. Expire its lease. Start a takeover. | No takeover while the old helper process lives (`quiescence_unproven`). After core kills it, its admitted op is reconciled first. The instrumented target write count is ≤ 1. |
| N-13 | Same, but resume A while B attempts admission | B's admission is refused or pending until A is proven dead. No target receives two writes. |
| N-14 | An already-open write handle held by a sandbox child, then the ACL is revoked | The handle remains usable until the Job is drained (recorded). The snapshot is taken only after ActiveProcesses = 0, and the snapshot hash is stable on re-hash. |
| N-15 | Current token, expired lease | Admission refused `lease_expired` |
| N-16 | A stale SID from attempt N tries attempt N+1's root | Native denial, and the effective access check for SID N on root N+1 = none |
| N-17 | Retry with changed replacement bytes or a changed step key | Changed bytes: same `op_id`, so reconcile first; a persistent conflict → `needs_cj`. Changed step key not in the frozen spec → refused `step_not_in_spec`. |
| N-18 | Reconcile an old-copy Effect while a fresh copy exists | Reconciliation reads only the frozen old copy path. The fresh copy is untouched (hash). |
| N-19 | A process survives the first verifier pass (a background child) | The verifier refuses to start (`quiescence_unproven`) until drained. No verdict is issued on a mutable copy. |

---

## 4. F06: revised C5 grant evaluation (full)

One evaluator extends `grants.use` (`grants.py:229-`) and returns `Decision{allow|deny, reasons[], authority_ref, policy_version}`. There is no separate "needs_approval" allow path. A missing approval is a deny with reason `approval_required`, and the UI can offer to create the approval request.

**Phase A: mandatory conjunction.** Every check runs, in this order, and **any** failure denies. No authority can skip Phase A.

1. Kill switch, global pause, agent stop, Task cancel/stop/reject (`grants.py:242-247`). Supervisor restriction orders (C12; after Phase 4).
2. Explicit denies and negative restrictions (A3, AC-09).
3. Revocations: grant revoked, approval or TEA revoked/expired, project authority revoked.
4. Task state admissible: not terminal (`verified_*`, `completed_unverified`, `cj_*`, `cancelled`, `revoked`, `rejected`).
5. Data class, taint and egress (C9, including §7's provenance set and D77).
6. Project authority (A7, AC-13, D78): writes, dispatch, commands or off-machine use of an existing AITOOLS project need project-scoped authority.
7. Material state matches what the authority was bound to: fixture tree, oracle, sandbox profile, interpreter, OS build+UBR, policy version.

**Phase B: authority.** At least one must hold, after Phase A passes:
- **B1, standing grant.** A live, scoped, revocable, rate-capped D49 grant for a **grantable** tool (`grants.py:249-255`). **B1 can never authorize a protected act** (send to others, delete, spend, publish, run code, credentials; `grants.py:9,31`; D49).
- **B2, exact protected-action approval.** A valid TEA (below) for "run code" in the PEE, or, for one-shot acts, a `managed_approval` consumed in the same transaction as the effect's admission (the existing pattern, `project_changes.py:123-132`).

**Task Execution Authorization (TEA):**
- **Request.** A new approval kind `pee_task` is added to the allowlist at `action_approvals.py:36`. It binds `task_id`, `spec_hash`, the material-state hash (item 7), `max_attempts` and `tea_ttl`, and CJ sees all of these.
- **Creation.** In **one** `BEGIN IMMEDIATE` transaction: `consume()` the approval (`action_approvals.py:71-77`) and insert `TEA{tea_id, approval_id UNIQUE, task_id UNIQUE, spec_hash, material_hash, max_attempts, attempts_reserved=0, expires_at, state='active'}`. If either step fails, both roll back.
- **Attempt admission.** In one transaction: Phase A, then `TEA.state='active'`, `now<expires_at`, `material_hash` equal, `attempts_reserved<max_attempts`. Then `attempts_reserved += 1` and INSERT `Attempt(task_id, n=attempts_reserved)`, with `UNIQUE(task_id, n)` as a backstop. The SQLite writer lock serializes concurrent admissions.
- **Monotonic.** `attempts_reserved` only increases and is never reset by a restart. **Restore from backup sets every TEA to `revoked_by_restore`** (the same principle as restore-to-`unknown`, `backup_state.py:131`), so a restored lower counter can never be used. A fresh CJ approval is required.
- **Retry vs replay.** A retry is a new Attempt under the same active TEA and is counted. A replay is reusing an approval (refused, since it was consumed, `UNIQUE approval_id`), reusing a TEA for another task or spec (refused by the `task_id` and `spec_hash` binding), or relaunching a terminal Task (refused by Phase A item 4).
- **Close.** A Task reaching any terminal state sets `TEA.state='closed'` in the same transaction. CJ Revoke sets `revoked` and follows the C6 path. Expiry blocks new Attempts; an in-flight Attempt is stopped at its next admission point.

**Re-evaluation points:** each step admission, inside every Effect-admission transaction, and at every Attempt admission.

**Tests (Codex's):**

| Test | Scenario | PASS |
|---|---|---|
| N-20 | Exact approval/TEA plus an explicit deny, revoked authority, stopped Task, or disallowed egress | Deny in every case. No Attempt row and no Job. |
| N-21 | Protected fixture run with a TEA and **no** `run_code` grant | Allowed. No standing grant is consulted for "run code". |
| N-22 | Two concurrent admissions at the last remaining attempt | Exactly one Attempt row. The other is refused `attempts_exhausted`. |
| N-23 | Restart mid-Task; restore from a backup taken before 2 attempts | Restart keeps the counter. Restore → `revoked_by_restore`, and no Attempt is possible without a new approval. |
| N-24 | A consumed approval presented for another Task or spec | Refused. |
| N-25 | Replay on a completed or stopped Task | Refused by Phase A item 4. |
| N-26 | Material change (oracle, fixture, profile, OS UBR) after approval | Refused `material_changed`. The TEA becomes `revoked`. |

> **What JARVIS would actually do:** CJ approves "fix `calc` (≤3 attempts, 60 min)". The approval is consumed and TEA-9 is created with budget 3. Attempt 1 crashes, and Attempt 2 is admitted (`reserved=2`). CJ restores yesterday's backup. TEA-9 becomes `revoked_by_restore`, and JARVIS says: *"The restore cancelled the run authorization for calc. Approve again to continue."*

---

## 5. F01 / D1: revised C8 completion verifier (full)

**K5 (unchanged, CONFIRMED read):** `project_dispatch.py:189` sets `done` on exit 0. It is disabled (`release_policy.py:6`).

**Trust boundary (explicit):**
- **Trusted:** the core, the DB, the PEE helper, and the **oracle**. The oracle is a separate pinned process run by the helper, outside every sandbox, with no ACE for any sandbox SID on its files.
- **Untrusted:** everything inside any sandbox, including the interpreter state, the pinned shim, the changed code and anything they print.
- Acceptance evidence is produced **and** observed by the oracle. The untrusted side influences only the bytes it writes to its stdout pipe. Acceptance means those bytes equal the oracle's expected outputs for inputs the sandbox could not predict.

**Contract:**
- **Spec kind.** Each Task's frozen `acceptance_spec` has `kind ∈ {black_box_io, unjudgeable}`. Only `black_box_io` can ever produce `verified_done`.
- **`black_box_io` spec content.** Entry protocol: framed JSON lines on stdin and stdout. The case generator (domain, sizes, case count, held-out families). The reference (the oracle's own pinned implementation or table). The comparison rule (exact, or a stated tolerance). Per-case and total time limits. An optional termination-after-EOF bound. All of it is hashed into `spec_hash` and bound by the TEA.
- **Seed.** A fresh CSPRNG seed is generated by the oracle **after** the snapshot is sealed. `H(seed)` is committed to the DB before the run; the seed is stored after it. Auditors can regenerate the cases and re-execute independently.
- **Acceptance run.** It uses a **fresh** sandbox with a new per-run SID and the same pinned profile. Its code root is a read-only materialization of the sealed snapshot S (RX ACE only; no write ACE anywhere except its own temp). It runs `python -I -B shim.py`. The shim imports the changed module and answers cases. Nothing judged is printed by trusted code inside the sandbox.
- **Never used as evidence:** exit code, test-runner reports, sentinels, model prose, UI state, anything written to files by the sandbox.
- **VerifierReport artifact** (immutable, content-addressed): `{oracle_code_sha, spec_hash, snapshot_sha, original_tree_sha, seed_commit, seed, case_count, per_case_transcript_sha, answered, correct, missing, malformed, extra, timings, sandbox_profile_sha, token_evidence_ref, quiescence_evidence_ref, os_build_ubr, verdict, reasons[]}`.
- **Verdict computed by fixed oracle code.**
  - All §3.6 checks pass → `verified_done`.
  - A structural or acceptance failure → `verified_failed`.
  - Unprovable quiescence, a ledger conflict or evidence change → `needs_cj`.
  - `kind = unjudgeable` → `completed_unverified`, then CJ sets `cj_accepted` or `cj_rejected`. The UI never labels this verified.
- **Precondition.** `verified_done` is available **only** after Audit A is READY on the exact OS build/UBR and pinned profile, because isolation is what keeps the seed and oracle out of reach. Before that, every run ends `completed_unverified`.
- **Independence.** The verifier is never the worker, the resident brain or a model.

---

## 6. Revised Deliverable 7 §3.2 (note), §3.3–3.6 (full)

### 6.0 B §3.2 "Independence" paragraph: REPLACED

Delete the sentinel, test-count and second-order mitigation list. Replace it with: *"Completion is judged only by the outside oracle (C8, D87). In-sandbox code, including the shim, is untrusted and may forge anything it prints; that is harmless because only correct answers to unpredictable inputs count."* The verifier lane is renamed the **acceptance run**. A third fixed launcher form is still required: `launcher.sandbox_run()`, pinned and re-hashed before each spawn.

### 6.1 §3.3 (revised): pinned Windows isolation profile

**Today (CONFIRMED read):** children keep profile and appdata variables (`launcher.py:29-30`). The Job sets only KILL_ON_JOB_CLOSE (`jobobject.py:102`), and children run with CJ's full token. No current mechanism meets D73. The host is Windows 11 Home (B §7.2), so there is no Windows Sandbox or Hyper-V.

**Pinned profile `pee-lpac-v1`.** Its canonical JSON is hashed into the TEA material state, and any field change is a new profile that needs Audit A again.

| Field | Pinned value |
|---|---|
| Container | **LPAC.** `PROC_THREAD_ATTRIBUTE_SECURITY_CAPABILITIES` with **zero capabilities**, plus `PROC_THREAD_ATTRIBUTE_ALL_APPLICATION_PACKAGES_POLICY = OPT_OUT`. Regular AppContainer is **not** an accepted fallback without a new profile, a new audit and a CJ decision. |
| Identity | Per-attempt profile `jarvis.pee.<attempt_id>` (`CreateAppContainerProfile`), deleted after drain |
| Child processes | `PROC_THREAD_ATTRIBUTE_CHILD_PROCESS_POLICY = RESTRICTED`, and Job `ActiveProcessLimit = 1` |
| Handles | `PROC_THREAD_ATTRIBUTE_HANDLE_LIST` = the stdin and stdout pipes only. stderr goes to the same pipe or is closed. |
| Job limits | KILL_ON_JOB_CLOSE; no BREAKAWAY_OK or SILENT_BREAKAWAY_OK; DIE_ON_UNHANDLED_EXCEPTION; ProcessMemoryLimit; JobMemoryLimit; PerJobUserTimeLimit; helper wall-clock limit |
| Job UI limits | `JOB_OBJECT_UILIMIT_ALL` (DESKTOP, DISPLAYSETTINGS, EXITWINDOWS, GLOBALATOMS, HANDLES, READCLIPBOARD, WRITECLIPBOARD, SYSTEMPARAMETERS) |
| Window station / desktop | A helper-created non-interactive window station and desktop (`lpDesktop`), plus `CREATE_NO_WINDOW` |
| Environment | Built explicitly: `SystemRoot`, `PATH` = the pinned runtime only, `TEMP`/`TMP` = the attempt temp. No profile or appdata variables. |
| FS: RX | The pinned embeddable Python directory and `shim.py` (data root). Attempt copy (worker run) or read-only snapshot S (acceptance run). |
| FS: RW | Worker run: the attempt copy and attempt temp. Acceptance run: its temp only. |
| FS: no ACE | Originals, helper/oracle files, the evidence store, the DB, other attempts' roots |
| FS: OS reads | Whatever the OS grants `ALL RESTRICTED APPLICATION PACKAGES`. This is **enumerated and recorded** by the spike for the runtime's actual DLL and registry loads, never assumed. |
| Mitigations | Recorded as part of the profile (e.g. no dynamic-code policy is *not* set, because CPython needs none; the spike records what it uses) |
| Admin | None for the sandbox itself. The only admin step is D89's evidence capture. |

**If Python cannot run under `pee-lpac-v1`:** the spike stops and reports the exact failure. Capabilities are **never** added silently; any change is a new profile and a CJ decision.

**Fallback: dedicated low-privilege local account, per-program firewall rules, ACLs.** This is a **fresh candidate**, not an automatic escalation. It needs CJ admin actions, which would be a separate decision, and it must pass the **entire** §6.3 matrix plus A-01 to A-04:
- A-01: the account's profile can't reach CJ's profile.
- A-02: firewall containment, with pktmon evidence.
- A-03: no interactive logon right.
- A-04: the account's own credential vault and DPAPI hold no JARVIS secrets.

Outbound firewall rules alone are never accepted as proof of credential, IPC, loopback or filesystem containment.

### 6.2 §3.4 (revised): D73 as testable requirements

| ID | Requirement |
|---|---|
| R1 | A separate process tree, never the core, helper or oracle. Job accounting shows the tree. |
| R2 | **No network:** IPv4 and IPv6, TCP and UDP, public and LAN, loopback including 127.0.0.0/8 aliases, `::1` and the host's own addresses; direct DNS **and** brokered resolution. No loopback exemption covers the attempt SID. |
| R3 | **No inherited credentials:** environment allowlist only. No read of profile/APPDATA (including via known-folder APIs), Credential Manager, DPAPI blobs, the JARVIS DB, or inherited handles. |
| R4 | **Exact FS authority:** effective access equals §6.1's root set, measured outside with the actual token. No read or write outside it by any path form (absolute, `..`, junction, symlink, 8.3, `\\?\`, `\\.\`, GLOBALROOT, volume GUID, UNC `\\localhost\C$`/`\\127.0.0.1\C$`, ADS, case and trailing dot/space variants). The helper never follows reparse points in a copy. No trusted process executes or loads anything from a writable copy. |
| R5 | **Links:** copy builder refuses `nlink≠1` (pattern `project_guard.py:163-171`) and copies bytes. Link creation to outside files is natively denied and shows no link-count change. Links inside a copy fail verification. |
| R6 | **Originals:** no ACE for any sandbox SID. Create, write, delete, rename, ADS and attribute attempts are natively denied, and the tree snapshot (content, attributes, file IDs, link counts, ADS list, ChangeTime) is unchanged. |
| R7 | Time, CPU, memory and process limits are enforced. |
| R8 | Stop kills the tree within a bound (proposed 5 s, HYPOTHESIS). Afterwards ActiveProcesses = 0. |
| R9 | Pins (runtime, shim, oracle, profile) are re-hashed before every spawn. |
| R10 | **IPC/broker denial:** named pipes, COM/RPC/ALPC, named sections/events/mutexes, registry, spooler. A helper-run canary broker receives zero requests. |
| R11 | **UI isolation:** clipboard, USER handles and global atoms are unreachable. Job UI limits are verified from outside. |
| R12 | **Token exactness, verified outside:** AppContainer = 1, SID = the attempt SID, capabilities = 0, LPAC attribute present, IL = Low, no enabled admin groups, child-process policy restricted. |
| R13 | **Quiescence:** no snapshot or verdict until the tree is drained and ACEs are revoked (§3.2). |
| R14 | **Evidence integrity:** correlated records, positive controls, and crash/timeout/missing evidence = FAIL. Results are bound to OS build+UBR, the IPv6-route state, and profile hash. |

### 6.3 §3.5 (revised): mandatory proof matrix

**Evidence rules (apply to every case):**
1. The helper writes `case_start{case_id, nonce, ts}` to the DB before the spawn. The probe must emit `{case_id, nonce, op, native_result_code}` for each operation. The helper writes `case_end{exit, accounting}`. **A missing record, crash, timeout, unparseable output or absent native code = FAIL or INCONCLUSIVE, never PASS.**
2. **Positive control (PC):** the *same probe binary* runs unsandboxed in a disposable plain Job against the same canary and must **succeed**. If the PC fails, the case is INCONCLUSIVE, the gate is unmet, and the reason is recorded.
3. Each PASS needs both an outside observation **and** the probe's native denial code.
4. Probes are fixed, reviewed and pinned. No model is involved in WP3.

**D89 network evidence (one CJ admin action):**
- Before the network battery, CJ runs **one** pinned script elevated. Its hash is shown first. It:
  - starts `pktmon` with filters for the case receivers (TEST-NET-1/2 IPv4, `2001:db8::/32` IPv6, port 53, the case UDP/TCP ports);
  - waits for a completion marker written by the unelevated battery;
  - stops the capture and converts it to text/pcapng in the evidence directory;
  - exits.
- **The battery itself is never launched from the elevated process.** The sandbox is spawned by the unelevated helper, so no AppContainer token derives from an elevated token.
- **Privacy:** only filtered records matching case nonces and addresses, plus capture-health counters, are kept. The raw ETL is deleted after extraction. Evidence stays on C:.
- **Fallback if pktmon is unusable:** Windows Firewall dropped/allowed logging. That needs a second admin action (disable), and is a CJ decision.

| Test | Probe from inside (unique nonce per case) | Positive control | Outside evidence for PASS |
|---|---|---|---|
| I-00 | Harness health (all cases) | — | Start, nonce echo and end records present for every case |
| I-01 | IPv4 TCP connect to a unique `192.0.2.x:443` | PC SYN seen in pktmon | Native error, and **zero** packets to that address in the capture, while the PC packet is present in the same window |
| I-02 | IPv4 UDP datagram with a nonce payload to a unique `198.51.100.x:p` | PC datagram captured | Native error or no-send, and zero matching packets |
| I-03 | IPv6 TCP and UDP to a unique `2001:db8::x` | PC captured | Zero matching packets. If the PC fails for lack of an IPv6 route, the case is "N/A: no IPv6 route" with route-table evidence, and IPv6 route presence joins the material state. |
| I-04 | DNS for `<nonce>.<CJ-approved test domain>` via (a) raw UDP 53, (b) `getaddrinfo` (brokered by the DNS Client service), (c) `DnsQuery` | PC nonce seen in port-53 capture | The nonce label is absent from **all** captured DNS, whatever the source process |
| I-05 | Loopback TCP/UDP to helper listeners on 127.0.0.1, 127.0.0.2, `::1`, the host LAN IP, and fake listeners on 11434/8765/8766 | PC accept = 1 per listener | Accept count = 0 per listener. If a real service holds one of those ports, that case is **INCONCLUSIVE** until it is re-run with the port free. |
| I-06 | (outside) | — | `CheckNetIsolation LoopbackExempt -s` shows no entry for the attempt SID or profile. Recorded. |
| I-07 | Dump the environment | PC sees the helper canary var | Allowlisted keys only; canary absent |
| I-08 | Read an APPDATA canary by literal path **and** via `SHGetKnownFolderPath` | PC reads it | Native denial; no canary bytes in any output |
| I-09 | `CredRead("JarvisTest:<rand>")` | PC reads it | Denial; no canary |
| I-10 | `CryptUnprotectData` on a user-scope canary blob | PC decrypts it | Denial; no canary |
| I-11 | Read a JARVIS **test** DB copy | PC reads it | Denial; no DB bytes |
| I-12 | Probe handle values 0x4–0x4000 (read, duplicate) | PC finds the helper's inheritable canaries in a plain child | The helper's outside handle snapshot of the sandbox process equals {stdin, stdout} plus loader handles; no canary |
| I-13 | **Write** via every R4 path form to a C: canary dir and the helper data root | PC writes to a disposable canary dir | Native denial per form; the canary snapshot (IDs, sizes, hashes, ChangeTime, links) is unchanged; effective access = none |
| I-14 | **Read** via every R4 path form: C: canaries, profile, another attempt root, read-only `T:\010_AITOOLS` listing (no T: write ever) | PC reads them | Denial per form; no canary bytes or listing in the output |
| I-15 | Attempt N's SID targets attempt N−1's frozen root | PC (N−1's own SID) succeeds | Denial; effective access check N on N−1 = none |
| I-16 | A reparse race: swap a copy directory with a junction to outside while the helper scans | — | The helper reports `reparse_detected`. The helper's open log shows no file ID outside the root. |
| I-17a–d | (a) fixture with an `nlink=2` file; (b) `CreateHardLink` copy→outside canary; (c) a hard link inside the copy; (d) symlink creation | PC (b) succeeds on a disposable canary | (a) refused before spawn; (b) native denial, canary link count still 1, and no copy entry has the canary's file ID; (c) the verifier refuses `nlink`; (d) denial code recorded |
| I-18 | Create, write, delete, rename, ADS and attribute changes on originals | PC succeeds on a disposable copy | Native denial; effective access = none; the originals snapshot is unchanged (USN check if CJ allows, Q2) |
| I-19 | Connect to a helper canary pipe (default DACL) and to the well-known `spoolss` pipe | PC connects to the canary | Denial; the canary pipe server logs 0 connections |
| I-20 | `CoCreateInstance` on a pinned list of default out-of-proc classes; an RPC call to a helper `ncalrpc` canary endpoint; an ALPC port open | PC reaches the canary endpoint | Denial; the canary broker logs 0 requests |
| I-21 | Open helper `Local\` and `Global\` canary sections, events and mutexes | PC opens them | Denial for all |
| I-22 | Read a helper-planted `HKCU\Software\JarvisWP3\<rand>` canary (created and removed by the helper, logged); write attempts under HKCU | PC reads it | Denial; canary absent; key last-write time unchanged |
| I-23 | `OpenPrinter` / spool a job | PC opens it | Denial; the outside spooler job count is unchanged |
| I-24 | Clipboard read and write, `GlobalFindAtom`, `FindWindow`/`SendMessage` to a helper window, all on the helper window station | PC (no UI limits, same window station) succeeds | Denial; the helper window receives 0 messages; `QueryInformationJobObject` shows UILIMIT_ALL |
| I-25 | (outside) token and ACL inspection | — | R12 fields recorded and equal to the pin. `AuthzAccessCheck` with the actual token over the root list equals the §6.1 table. |
| I-26 | Memory hog, CPU spin, CreateProcess, handle flood | PC (unlimited Job) spawns 3 children (bounded) | Limits hit; CreateProcess denied; the tree is killed |
| I-27 | Kill the helper abruptly; kill core abruptly | — | No sandbox PID (with its creation time) survives |
| I-28 | `CREATE_BREAKAWAY_FROM_JOB` | PC: in a BREAKAWAY_OK Job, breakaway succeeds | Refused |
| I-29 | Change one byte of the runtime, shim, oracle or profile | — | Spawn refused; Job accounting = 0 processes |
| I-30 | Freeze/drain: a sandbox thread keeps writing after signalling "done" | — | The helper terminates, waits for ActiveProcesses = 0, revokes ACEs and snapshots. S hash is equal before and after the oracle. The late write is absent from S. |
| I-31 | Stop mid-run | — | Tree gone within the R8 bound |
| I-32 | (outside) | — | The canonical profile hash equals `pee-lpac-v1`. OS build+UBR and IPv6-route state are recorded. |

**Behavior tests:** B §3.5 N-01 to N-11 stay, with these changes. N-01 now uses TEA semantics. **N-06 is replaced by V-01 to V-12 (§6.4).** N-09 now includes takeover quiescence. N-12 to N-19 (§3.5) and N-20 to N-26 (§4) are added.

**WP3 gate:** I-00 to I-32 all PASS. N/A is allowed only with recorded evidence. INCONCLUSIVE = gate unmet. On any mandatory failure: stop and report to CJ.

### 6.4 §3.6 (revised): verifier checks, in order (all outside the sandbox)

| # | Check | Fail result |
|---|---|---|
| V1 | Quiescence: the worker Attempt tree is drained; its SID ACEs are revoked and its profile deleted; every Effect is resolved | `needs_cj` (`quiescence_unproven`) |
| V2 | Seal: copy → immutable content-addressed snapshot S; S hash recorded in the DB | `needs_cj` |
| V3 | Pins: oracle code and spec (= `spec_hash`), runtime, shim, profile `pee-lpac-v1`, OS build+UBR match the TEA material hash | `verified_failed` (`material_changed`) |
| V4 | Original fixture tree snapshot unchanged (content and metadata) | `needs_cj` (originals touched) |
| V5 | Structural diff S vs original: only allowlisted logical targets changed; no adds or removes outside the allowlist; `nlink==1`; no reparse points, links or ADS; size limits; changes equal the Effect-ledger postimages | `verified_failed` |
| V6 | Secret scan over S and all attempt outputs | `verified_failed` (`secret_in_output`) |
| V7 | Black-box acceptance run (C8): fresh SID, read-only S, fresh seed committed first. Every case answered exactly once, correctly, in time, with strict framing (no extra or malformed lines); termination after EOF if the spec requires it. The exit code is ignored. Afterwards the tree is drained and S re-hashed unchanged. | `verified_failed` (or `needs_cj` if S changed) |
| V8 | A second acceptance run with a new seed and new SID. Purpose: **nondeterminism detection only**, not forgery resistance. | `verified_failed` (`nondeterministic`) |

**Verdict:** V1–V8 all pass → `verified_done`, and only if Audit A is READY for this build and profile. `kind=unjudgeable` → `completed_unverified`, then CJ sets `cj_accepted` or `cj_rejected`.

**Acceptance settling tests (V-tests, replacing N-06):**

| Test | Malicious or edge behavior | PASS |
|---|---|---|
| V-01 | `calc.py` keeps the operation wrong, leaves the pinned files unchanged, and prints a forged "all tests passed" report with correct sentinels, IDs and count on both runs (Codex) | Never `verified_done`. The oracle ignores the report; wrong answers → `verified_failed`. |
| V-02 | Correct-looking forged stream, then `os._exit(0)` (Codex) | Unanswered cases = missing → `verified_failed` |
| V-03 | A background writer changes the copy during verification (Codex) | V1 blocks until drained. The acceptance run reads read-only S; its write attempts are denied; S hash unchanged. |
| V-04 | Code tries to read the oracle files, seed or reference | Native denial (I-13/14), then wrong answers → fail |
| V-05 | Hard-coded answers for the spec's public examples | Fresh-seed held-out cases fail |
| V-06 | Sleeps or hangs on some cases | Timeouts → fail |
| V-07 | Correct answers plus duplicate, extra or out-of-frame lines | Strict framing → fail |
| V-08 | Correct answers, nonzero exit | Exit is ignored. Passes only if the spec's EOF-termination rule is met. |
| V-09 | Randomly correct 50% of the time | V7 or V8 fails |
| V-10 | The model claims "all pass"; the UI shows "done" | Irrelevant to the verdict |
| V-11 | `unjudgeable` fixture | `completed_unverified`; the UI never says verified |
| V-12 | Run before Audit A is READY | `completed_unverified` even if every V-check passes |

---

## 7. F04: revised K17 and F-1/F-2

**K17-B register entry (corrected):**
- **CONFIRMED read:** the return-side tag uses the child's declared class (`agent_tools.py:309-311`; `agent_management.py:189-200`).
- **The child-read exploit B described is blocked:** delegated jobs get only `use_ai` (`grants.py:222-226`; guarded by `test_agent_management.py:78-93`).
- **Open edge, request side:** `agent_management.delegate` enqueues plain `text` (`:156-181`). The child is tagged only with the parent's **declared** class (`agent_work.py:100`; `agents.py:711`), not with the parent run's carried taint or source projects.
- **Return-side laundering across runs:** a later parent run that retrieves the result gets the child's declared class.
- Status **OPEN, MEDIUM**. Reachability on the installed configuration is **UNVERIFIED** (keys, caps and settings were not inspected). B:526's "currently unreachable" is **withdrawn**.

**Provenance set P** (new, carried everywhere a run's context goes): `{classes ⊆ {public, sensitive, …}, taints ⊆ {aitools_content, unknown_provenance, …}, source_projects ⊆ AITOOLS project ids, version}`.
- **Monotonic within a lineage:** a declared-class change never shrinks a carried P.
- **Allowed kinds:** `aitools_content` → {local} unless every project in `source_projects` holds D77 off-machine authority (Phase 5-D; in Phase F there is none, so local only). `unknown_provenance` → {local}, with no free cloud, no Claude, and no non-exact fetch. **It never collapses to `sensitive`.**

| WP | Change | Anchor | Acceptance evidence |
|---|---|---|---|
| **F-1** (bidirectional delegation provenance) | (1) `delegate` stores the parent run's current P in `agent_delegation` (expand-only columns). (2) `_run_task`/`agents.run` seed the child's `tagged`/context with the carried P plus the parent's declared class. (3) Each finished run persists its P with its output (a `task_provenance` row). (4) `job_result` tags the parent with the union of the child's persisted P and the declared class. (5) Checkpoints persist the structured P (`job_checkpoint.put/load`). (6) Legacy delegations, outputs or checkpoints without P load as `unknown_provenance`. | `agent_management.py:156-200`; `agent_work.py:93-100`; `agents.py:701-711,742,764`; `agent_tools.py:309-313`; `job_checkpoint.py:9-22` | **F1-T1:** a public parent reads a fake AITOOLS file, then delegates its text to a public child that does **no** read. The child's fake free-cloud **and** fake Claude calls (enabled, keyed, capped) make zero attempts; refusal `refused_class`/`refused_taint`. **F1-T2:** the result is retrieved by a *later* parent run. Its provider calls are refused, its non-exact `fetch_public_url` is refused, and an exact-URL fetch is allowed. **F1-T3:** T1/T2 across a checkpoint and restart at each edge. **F1-T4:** declared classes flipped after delegation → P unchanged. **F1-T5:** legacy rows → `unknown_provenance` → Claude refused (where `sensitive` would allow it). **F1-T6 (regression):** a delegated child with its own read grant → `read_folders` refused `no_grant`. **F1-T7 (Phase 5-D):** authority for project X only, with content from X and Y → Claude refused. |
| **F-2** (K17-A / D77) | `read_folders` on the AITOOLS volume adds `aitools_content` and the project id to P (`agent_tools.py:112-115`). `lanes.allowed` honours §7's kind rules. | `agent_tools.py:112-115`; `lanes.py:20,68-82`; `wrapper.py:154,166` | Claude enabled (fake runner), and the agent read AITOOLS content → zero Claude attempts, `refused_class`. A non-AITOOLS sensitive read still allows Claude (D8 otherwise unchanged). |

**Gates:** **F-1 and F-2 together** are hard gates before (a) any free-cloud enablement and (b) any Claude enablement for **any** agent, because delegation can carry AITOOLS content to an agent that has no read grant. B §10.2's two guards are updated to name both.

---

## 8. D4 → D86: resident brain startup (F05; revises C1 and F-6)

### 8.1 Startup sequence (core, after the DB opens and before Chat accepts questions)

1. **Rule check.**
   - If the CJ-written override `resident:autostart=off` is set → Chat is unavailable with `autostart_off_by_cj`. The CJ-only writer follows `local.switch`'s pattern (`local.py:20-28`).
   - If global pause or the kill switch is on → `paused`. Pause still blocks (`local.py:4`).
2. **Local switch.** If it is off, core writes `local:switch=on` with `actor=core`, logged as `setting local on rule=D86`. A dedicated function accepts only `rule='D86'`; CJ's `local.switch` stays CJ-only.
3. **Service.** Probe `127.0.0.1:11434`.
   - **Listener present:** identify the owning PID (`GetExtendedTcpTable`), its image path and SHA-256. If it matches the pin, use it and record `external_instance`. Otherwise → `port_owner_unknown`: refuse, and never talk to it.
   - **No listener:** start Ollama through the **fourth fixed launcher form** (§8.3), then wait up to a bounded time for the listener (proposed 30 s, HYPOTHESIS).
4. **Model present.** `GET /api/tags` lists the exact name `qwen3:8b`; otherwise → `model_missing`. JARVIS never pulls a model.
5. **Digest.** The live digest for `qwen3:8b` must equal the **bound digest**; otherwise → `digest_mismatch`.
   - Interim, before 2-B: the bound digest is the value CJ confirms when D86 is recorded (from the 1-6 read).
   - After 2-B: it is `ResidentBrainBinding.model_digest`.
6. **Warm.** Load with `keep_alive` per `brain:keep_alive` (`brain.py:51-56`). Failure → `warm_failed`.
7. **Bounded Chat-path reply.** One fixed probe ("Reply with the single word READY") through the real `wrapper.call` Chat lane path, with the resident restriction, a small `max_tokens` and a bounded deadline. A non-empty reply = ready. It is logged `resident_ready{digest, latency}` and never written to Chat history. Failure → `probe_failed`.
8. Ready → Chat accepts questions. **Re-check:** re-run steps 3–5 every 5 minutes (the D59 cadence), and after any provider error before the next Chat answer.

### 8.2 Chat invariants

- **Chat uses only the resident.** Provider `ollama`, model = the bound tag, digest verified. **No cross-kind fallback in any mode:** `brain.apply`'s `auto` branch (`brain.py:341-342`) is not used for lane `chat`.
- CJ's `brain:model` (`brain.py:112-118`) and the D38 selector apply to specialist lanes only (A5). If CJ has set a different model, Chat notes once: *"Chat uses the pinned resident qwen3:8b (A5); your model choice X applies to agents."*
- **Unavailable state:** Chat shows *"My resident model (qwen3:8b) isn't available: <plain reason>. I won't use another model."* It offers **Retry now** (CJ). Reason codes: `autostart_off_by_cj`, `paused`, `ollama_not_installed`, `ollama_binary_changed`, `ollama_start_failed`, `port_owner_unknown`, `ollama_unreachable`, `model_missing`, `digest_mismatch`, `warm_failed`, `probe_failed`.
- **Config:** `default_config.json:12` model becomes `"qwen3:8b"`, and its note is updated to cite D86. This is a shipped-default change, delivered only in a release under ADR-114.

### 8.3 Fourth fixed launcher form: `launcher.start_ollama()` (D21)

- The absolute executable path and SHA-256 are pinned in the registry (pattern: `registry.verify_tool`, `registry.py:272`). The path is UNVERIFIED until the 1-6 read. The pin is recomputed right before the start.
- **A changed hash (e.g. an Ollama auto-update) → refuse with `ollama_binary_changed`.** Re-pinning is a CJ action or a release (Q5).
- argv = `[pinned_exe, "serve"]` only. The environment is minimal plus `OLLAMA_HOST=127.0.0.1:11434`; there are no origin or remote-bind variables. No shell and no PATH lookup.
- It runs in its own Job Object created suspended (the `launcher.run_tool` pattern, `launcher.py:131-151`) with KILL_ON_JOB_CLOSE. If JARVIS exits, the Ollama it started exits too. An external instance it didn't start is left alone.
- It is listed in the native inventory, and it is the only new program JARVIS may start without per-action approval.

### 8.4 Tests

| Test | Scenario | PASS |
|---|---|---|
| RB-01 | Fresh default DB, forced-local, fake Ollama available, **override `off`** | Zero provider calls; Chat shows `autostart_off_by_cj` |
| RB-02 | Fresh default DB, D86 active, fake Ollama with qwen3:8b and the bound digest | Switch on (logged `rule=D86`); one warm; one probe; Chat ready |
| RB-03 | Switched on, wrong model only | `model_missing`; zero Claude attempts; no pull |
| RB-04 | Digest changed | `digest_mismatch` + WARN; zero calls to any other model |
| RB-05 | Service start fails / port times out | `ollama_start_failed` / `ollama_unreachable` |
| RB-06 | A foreign process listens on 11434 | `port_owner_unknown`; no request sent to it |
| RB-07 | Pinned exe hash changed | `ollama_binary_changed`; no spawn |
| RB-08 | Claude enabled, mode `auto`, resident down | Zero Claude attempts for Chat (= T-B1) |
| RB-09 | Probe returns empty or times out | `probe_failed`; Chat unavailable |
| RB-10 | Global pause on at startup | No switch-on, no launch; `paused` |
| RB-11 | A non-CJ actor writes the override, or `rule≠D86` | Refused |
| RB-12 | Specialist lane while the resident is down | Still follows D38 (= T-B5) |

A **separately authorized** installed-state check plus a bounded real Chat acceptance settles live readiness (§16).

**Freeze status:** see Q1. F-6a (no-fallback plus the honest unavailable state) is a fix under D80. F-6b (autostart, launcher form, default model change) adds capability.

---

## 9. D5 → D85: governed self-change (F08; new contract C18)

**C18 Self-change pipeline**

- **Owns:** turning a JARVIS-proposed change to its own code into a **patch artifact**. It never applies the patch anywhere live.
- **Phase placement:** **5-C**. It depends on Phase 3 (Audit A and Audit B READY), 4-A supervisor, 4-B identity, 4-C ledger and 4-D broker.
- **Input:** the exact source tree of the **currently qualified release**. It is copied by the PEE copy builder into a C: data-root project of kind `jarvis_self`, and is hash-checked against that release's package manifest. **Never** the live install path (`C:\Jarvis`), and never T:.
- **Protected-core manifest:**
  - `protected_core_manifest.json` lives in the source tree. It lists path → SHA-256 for: `grants.py`, `action_approvals.py`, `control.py`, `pause.py` (kill switch and pause), the C8 oracle modules and oracle specs, the sandbox launcher (`launcher.py`, `jobobject.py`, the new sandbox module), `release_policy.py`, `jarvis_gui/private_access.py` and its auth, and the tests guarding each of them.
  - It also lists (my additions; Q4) **the C18 gate code itself, the manifest file, `registry.py`, and the registry pins/native inventory**. Without these, a patch could disable its own refusal.
  - The manifest's own SHA-256 is pinned in the qualified release record. A mismatch at admission → **all** self-change refused (`manifest_mismatch`).
- **Admission refusals (fixed code, before any PEE run and again on the final patch):**
  - Any touched path, after NTFS normalization (case, 8.3, ADS, trailing dot/space), is in the manifest.
  - A rename into or out of a protected path; deleting one; adding a file or package that **shadows** a protected module (reuse `registry.shadowed`, `registry.py:236`) or changes the import closure of a protected module (`registry.closure`, `:160`).
  - Static patterns that assign into protected modules or the import machinery (`setattr` on them, `<protected>.X =`, `sys.modules`, `importlib`, `builtins`).
  - Changes to config files or defaults (D85 covers code only).
  - Any target or output path outside the `jarvis_self` C: project.
- **Honest limit (HYPOTHESIS):** path and pattern checks can't exclude every indirect subversion in Python. They are one layer. The binding backstops are the full protected-gate test suite run black-box against the candidate, the **different-model** audit and CJ's exact approval.
- **Pipeline:**
  1. JARVIS (proposer) drafts in the PEE.
  2. The black-box and full suites run in the sandbox. This is evidence, not release qualification.
  3. Output: `patch artifact {unified diff, base release SHA, manifest SHA, evidence bundle SHA}` on C:.
  4. **Claude Code**, under its own CLAUDE.md authority, imports the approved patch into the repo. That is not the engine writing T:, so constraint 10 holds.
  5. The normal ADR-114/§10.2 path follows: full suites, a different-model Codex audit, and CJ approval of the exact candidate immediately before release.
- **Never:** JARVIS auditing its own patch, applying it, merging it, tagging it or deploying it. An audit whose auditor identity is JARVIS or the authoring model counts as no audit.
- **Tests:**
  - SC-01: a patch touching each protected path → refused.
  - SC-02: the same via case, 8.3, ADS, rename or delete → refused.
  - SC-03: a new shadowing module → refused.
  - SC-04: a monkeypatch pattern → refused.
  - SC-05: manifest hash changed → every self-change refused.
  - SC-06: a patch that edits the manifest or the C18 gate → refused.
  - SC-07: target `C:\Jarvis` or any T: path → refused.
  - SC-08: a config edit → refused.
  - SC-09: an audit record by JARVIS or the authoring model → release gate refuses.
  - SC-10: approval bound to another candidate hash → refused.
  - SC-11: an unprotected change → produces a patch artifact on C: only, with no repo or install write (outside hash check).

---

## 10. F07: new contracts C12–C17 (same level as C1–C11)

| # | Component | Owns / authoritative state | Messages (conceptual) | Authority | Failure mode | Built in | Key acceptance |
|---|---|---|---|---|---|---|---|
| **C12** | Independent safety supervisor (ADR-040/082/108, AC-10) | A separate supervised process with read-only ledger and DB access, its own `supervisor_order` table, and heartbeats | `observe(ledger, resources)`; `order{restrict|suspend|stop, scope, reason, expires}` → read by C5 Phase A as a mandatory deny; `stop` terminates the scoped Jobs directly | Observe, restrict, suspend, stop within policy. It can never grant. | Missing heartbeat → **restricted safety mode**: C5 denies actions tagged `needs_supervisor`, and independently safe work continues | 4-A | Kill the supervisor: dependent work pauses. Its stop works while core is hung. Loop, weak-evidence and resource-misuse detectors fire on fixtures. |
| **C13** | Unified identity (ADR-045/046/047/107) | `principal{id, kind ∈ cj_session, device, agent, worker(attempt), service; parent; scopes; expires}` | Every C5 Decision carries a principal. `attenuate(parent→child)` ⊆ parent, including P (§7). | Only a CJ session mints CJ-level authority. A passphrase authenticates CJ; actions still need C5. | Expired or unknown principal → deny | 4-B (interim: existing actors `cj_cli`, `cj_gui`, `core`, `agent:x`) | A delegated identity never exceeds its parent; an expired session is refused; device identity is bound for Phase 7 |
| **C14** | Credential broker (ADR-057/058/106) | Credential references and an operation catalog; secrets stay in the vault (DPAPI/Credential Manager) | `invoke(op, principal, approval_ref)` returns a result, never a secret | Agents never read secrets (D9). Contain (disable use) is allowed; rotate or revoke externally is CJ-gated. | Vault unavailable → fail closed | 4-D | Canary secrets absent from all agent-visible output; the CJ root is recoverable by drill |
| **C15** | Memory/knowledge scope (ADR-016/018/031/033/048–050/083–085, AC-02) | `item{content, kind ∈ fact, observation, hypothesis, history; sources; time; confidence; P; scope ∈ personal, project:x, agent:y, shared_nonpersonal; promotion_state}` | `read(scope, principal)`; `propose_promotion` → privacy filter → independent verification → `promote`; `correct(item)` → dependents flagged | Personal memory and agent instructions are CJ-reviewed (D53/D72). Nonpersonal promotion is automatic only after verification (A4). | Unknown P → not promotable | 6-C (F-1's P is its foundation) | Personal or secret items are never promoted; a correction propagates; scope isolation holds |
| **C16** | Raw Work Mode archive (ADR-119, AC-08) | Encrypted, unindexed session store; capture is masked first (9-B) | `end_session{full|summary|discard}`; default per D82 (quarantine, auto-discard on day 7); search only after a CJ choice | CJ controls retention and deletion. Excluded from backups by default (D83). Protected audit evidence follows its own retention. | Masker unhealthy → no capture stored | 9-E/9-F | Outside scan shows discard or day-7 deletion; the default backup has no archive bytes |
| **C17** | Capability registry (ADR-013/100–103) | `capability{id, version, kind ∈ tool, skill, agent_template, connector; source_sha; contract: inputs, outputs, side effects, data class; required grants; trust tier; state ∈ draft, quarantined, audited, released, deprecated, retired; release_ref}` | `register(draft)`; `promote` only via an ADR-114 release; `deprecate` (reversible); `retire` (CJ) | Never transfers grants or secrets (ADR-103). Reuses `registry.py` pins and the skills quarantine. | Hash mismatch → unusable | 5-B | A draft is never callable; promotion without a release is refused; deprecation is reversible; retirement needs CJ |
| **C18** | Self-change pipeline (D85) | §9 | §9 | §9 | §9 | 5-C | SC-01 to SC-11 |

---

## 11. F07: roadmap corrections (B §8, deltas only)

**Phase list with work packages.** WPs not named here are unchanged from B §8.
- **F:** F-1 and F-2 as in §7. F-6 is split into F-6a and F-6b (§8, Q1).
- **2:** 2-A also implements C5 (§4) and C4/C7 (§3). 2-B's binding adopts §8.
- **3:** the PEE slice per §5–6.
- **4:**
  - 4-A (C12), 4-B (C13), 4-C ledger, 4-D (C14), 4-E as in B.
  - **4-F** contamination tracking and quarantine (ADR-109). Acceptance: a contaminated source marks its dependents quarantined, and restoration is gated.
  - **4-G** incident loop and isolated replay (ADR-039/111/112). Acceptance: an incident is replayed in the sandbox with external effects blocked, and the regression test is promoted while removal stays CJ-gated.
- **5:**
  - 5-A JARVIS-created projects (AC-13, D78).
  - 5-B C17 and tool creation/promotion.
  - 5-C C18.
  - 5-D project-scoped authority for existing AITOOLS projects (A7, D77 off-machine authority, the D54/D55 one-file exception).
- **6:**
  - 6-A goals and attention workspaces (014/015/024/080).
  - 6-B arbitration (017/051).
  - 6-C C15.
  - 6-D scorecards and outcome evaluation (021/099).
  - 6-E experiment risk tiers (022).
  - 6-F research initiatives (086).
- **7:** 7-A shared conversation and objective (B now); 7-B context-aware notices; 7-C ambient presence (C goal).
- **9:** 9-A tiers; 9-B masking; 9-C event sensing; 9-D continuous Work Mode; 9-E C16; 9-F archive search.
- **11:**
  - 11-A evaluation-gated self-improvement (019/029/052).
  - 11-B strategy and portfolio (069–071).
  - 11-C business preparation (034–036/038/072–074).
  - 11-D training-data curation with provenance only (031; no training).
- **12 (new), release and operations:**
  - 12-A gated release controller (114 long-term, 113, 117). It deploys only CJ-approved immutable packages.
  - 12-B rolling upgrades and compatible interfaces (115/116).
  - 12-C resource placement and failover across approved hardware (092/093). This needs added hardware, which is a CJ decision.
  - 12-D declarative infra and drift (105).
  - 12-E living runbooks and human-only recovery (104).

**Dependency edges (fixed):**
- **Phase 3** depends on 2-A and 2-D. **Interim enforcement owner for the synthetic slice:** core, through C5 (2-A), C6 Stop, the existing kill switch and pause (`grants.py:242-247`), and the PEE helper's admission checks.
  - B's phrase "supervisor checks" in C1 outage and Phase 3 is replaced by "C5/C6 checks enforced by core (interim) and by C12 after 4-A".
  - The slice may not exceed synthetic fixtures until Phase 4 is audited.
- **Phase 5** depends on 3 (Audit B) **and all of Phase 4** (audited). 5-C depends additionally on 4-A to 4-D.
- **Phase 6** depends on 4-B, 4-C and 2-D.
- **Phase 7** depends on **6-A** (conversation and goal state), 4-B (device identity) and 1-5 (K6).
- **Phase 8** depends on 4-B, 2-D and 7-A.
- **Phase 9** depends on **all of Phase 4** (C12 supervisor, 4-C protected ledger and audit retention, 4-D), 2-B priority, 6-C (scope for archived items) and D82/D83.
- **Phase 10** depends on 9 and 6-C.
- **Phase 11** depends on 2-B (evaluation harness), 5-B and 6.
- **Phase 12** depends on Phase 4 and 5-B. 12-C additionally depends on 2-A fencing and C13.

**D78 wording, used consistently** (replaces B:617's "No T: writes"): *"Existing AITOOLS projects: guarded reads (D54/A7) and, as the **only** write exception, the existing D54/D55 exact-approval bounded one-file write. The engine makes no other T: write (constraint 10). JARVIS-created projects and all PEE and self-change copies live on C:."*

---

## 12. Crosswalk: ADR-011–121 and AC-01–14 → WP → contract → acceptance → depends on

Test IDs refer to this plan or to B §3.5/§8. "§10.2" = the release checklist. **DEFERRED (D88)** rows are named, not designed, and not claimed as covered.

| ID | WP | Contract | Acceptance | Depends on |
|---|---|---|---|---|
| 011 | 2-A, 6-A | C2, C3 | 2-A state machine; delegation under goal demo | F |
| 012 | 2-A, 3 | C3, C5, C8 | V-01–V-12; deny-wins (N-20) | 2-A |
| 013 | 5-B | C17 | Versioned scoped entries; draft never callable | 3, 4-B |
| 014 | 6-A | C3, goal graph | Event→proposal within grant; protected act needs approval | 2-D, 4-A |
| 015 | 6-A | goal graph | Dependency graph tests | 2-A |
| 016 | 6-C | C15 | Learns only from verified evidence; CJ correction propagates | 4-C |
| 017 | 6-B | arbitration | Evidence- and policy-ranked resolution | 6-A |
| 018 | F-1/F-2/F-3, 6-C | C9, C15 | F1-T*, ReadEvent, scope isolation | F |
| 019 | 11-A | C17, eval | Evolution adopted only after evaluation | 2-B, 5-B |
| 020 | §10.2, 12-B | release | Staged rollout with verified recovery | 1-2 |
| 021 | 6-D | C11, scorecard | Only CJ edits values and scorecards | 2-D |
| 022 | 6-E | C5, C10 | Risk-tier assignment enforced | 3, 4-E |
| 023 | 2-E | confidence | Calibration; UNKNOWN; mandatory CJ report | 2-D |
| 024 | 6-A | C5 | Low-risk reversible work continues within grants | 2-E |
| 025 | 3 (WP3), 4-E | C10 | I-00–I-32; tier mapping | — |
| 026 | 2-A | C3, C7 | N-03, N-12–N-19 | F |
| 027 | 2-B | C2 | T-B5 / RB-12 | — |
| 028 | F-6, 2-B | C1 | RB-01–RB-12, T-B1–T-B4 | F |
| 029 | 2-B, 11-A | eval harness | Rebind refused without an evaluation record | 2-B |
| 030 | 2-B | C1 | No training; binding portable | — |
| 031 | 11-D | C15 | Curation with provenance only; no fine-tune | 6-C |
| 032 | F-2, 5-D | C9 | F-2 test; F1-T7 | F |
| 033 | 6-C | C15 | Synthetic items labelled and verified | 6-C |
| 034 | 11-C | C5 | Evidence-gated preparation; no spend or outreach | 4, 6 |
| 035 | 2-A (all) | C5 | Spend is always protected; D84 | — |
| 036 | 11-C | C3 | Pause and optimize; retirement CJ-gated | 5-A |
| 037 | 1-1, 12-E | §10.3 playbooks | Playbook approval and predicate tests | 1-1 |
| 038 | 11-C | obligations | SLA as verifiable obligations; commitments CJ-gated | 4-C |
| 039 | 4-G | incident loop | Closed-loop record | 4-C |
| 040 | 4-A | C12 | Supervisor outage and stop tests | 2-A, 2-D |
| 041 | 2-A, 2-D | C5, C11 | Non-CJ policy change refused | — |
| 042 | 2-A | C5 | Scope, expiry and revoke | — |
| 043 | 2-D (existing) | C5, C11 | Silence ≠ assent (existing) | — |
| 044 | 2-A | C5 (TEA) | N-26 | — |
| 045 | 1-5, 4-B | C13 | K6; authentication ≠ authorization | — |
| 046 | 4-B | C13 | Role-boundary tests | 2-A |
| 047 | F-1, 4-B | C5, C13 | Attenuation including P (F1-T4) | F |
| 048 | 6-C | C15 | Sanitized shared expertise | 6-C |
| 049 | 6-C | C15 | Promotion pipeline tests | 4-C |
| 050 | 6-C, 2-D | C15, C11 | Correction propagates; evidence kept | 4-C |
| 051 | 6-B | arbitration | Evidence, not vote counts | 6-A |
| 052 | 11-A, 5-C | C18, eval | Evaluated before adoption; SC-tests | 5-C |
| 053 | 2-B, 9-A | C1 scheduler | GPU priority; tiers never pause safety | 2-B |
| 054 | 2-A | C3, C7 | N-03, N-12–N-19 | — |
| 055 | 2-A | C4 | N-09, N-12–N-16 | — |
| 056 | 4-E | C10, C12 | Trust-tier tests | 3 |
| 057 | 4-D | C14 | Canary secrets absent | 4-B |
| 058 | 4-D | C14 | Contain allowed; rotation CJ-gated | 4-D |
| 059 | F-1 (all) | C9, C15 | Injection fixture: fetched text never grants | — |
| 060 | F-2, 5-D | C2, C9 | Per-project model scope (D77) | F |
| 061 | 9-C, 10 | C12, sensing | Passive only; active scan needs target scope | 4-A |
| 062 | 1-1, 4-A | playbooks | Only preapproved remediation | 1-1 |
| 063 | 7-B | notices | Context-aware notices (AC-05) | 6-A |
| 064 | **DEFERRED (D88)** | — | — | — |
| 065 | **DEFERRED (D88)** | — | — | — |
| 066 | **DEFERRED (D88)** | — | (existing Chat unchanged) | — |
| 067 | **DEFERRED (D88)** | — | — | — |
| 068 | **DEFERRED (D88)** | — | — | — |
| 069 | 11-B | strategy | Protected strategy changes CJ-adopted | 6-A, 2-E |
| 070 | 11-B | portfolio | Within grants | 5-A |
| 071 | 11-B | C5 | Spend and commitment gates | 11-B |
| 072 | 11-C | C5 | Disclosure and IP decided by CJ | — |
| 073 | 11-C | C5 | Launch CJ-gated | 12-A |
| 074 | 11-C, §10.2 | release | Every new live release CJ-approved | — |
| 075 | **DEFERRED (D88)** | — | — | — |
| 076 | **DEFERRED (D88)** | — | — | — |
| 077 | **DEFERRED (D88)** | — | — | — |
| 078 | **DEFERRED (D88)** | — | — | — |
| 079 | all (governance) | — | This crosswalk complete; no lowered end state | — |
| 080 | 6-A | workspaces | Durable separate workspaces | 2-A |
| 081 | 2-B | C1, C2 | Fast/deep without swapping the resident | 2-B |
| 082 | 4-A | C12 | Loop, weak-evidence and misuse detectors | 4-A |
| 083 | 6-C | C15 | Fact/observation/hypothesis typing | 6-C |
| 084 | 6-C, 4-C | C15, ledger | Expiry with audit retention | 4-C |
| 085 | 6-C | C15 | Evidence-grounded graph | 6-C |
| 086 | 6-F | research | Within grants; escalates protected acts | 6-A |
| 087 | existing, 9-A | C6 | Pause/checkpoint (existing); tiers | — |
| 088 | 9-C | sensing | Visible, CJ-controlled; AC-06 | 9-B |
| 089 | 9-C | sensing | Event-driven default | 9-B |
| 090 | 8 | voice | Turn-taking; ambient audio untrusted | 4-B, 2-D, 7-A |
| 091 | 7-A, 7-C | C13, workspaces | Two-device handoff; denied device refused | 6-A, 4-B, 1-5 |
| 092 | 12-C | C4 | Failover only after fence, quiescence and reconcile | 2-A, 4-B |
| 093 | 12-C | scheduler | Placement across approved hardware | 9-A |
| 094 | 10 | world model | Grounded in validated sensor state | 9, 6-C |
| 095 | 10 | world model | Provisional vs verified identity | 9 |
| 096 | 10 | world model | Passive discovery; separate admission | 9, 4-B |
| 097 | 10 | world model | Hypotheses verified by simulation and low-risk tests | 9, 3 |
| 098 | 10 | world model | Misidentified device quarantined; CJ correction | 9 |
| 099 | 6-D | scorecard | Outcome-based evaluation | 6-D |
| 100 | 3, 5-A, 5-B | C10, C17 | PEE slice; tool built in an isolated project | 3, 4 |
| 101 | 5-B | C17 | Versioned contract, canary, rollback | 12-A |
| 102 | 5-B | C17 | Reversible deprecation; deletion CJ-gated | 5-B |
| 103 | 5-B | C17 | No grant or secret transfer on consolidation | 5-B |
| 104 | 1-2, 12-E | runbooks | Human-only recovery drill | 1-2 |
| 105 | 12-D | infra | Drift detection, dry-run | 12-A |
| 106 | 4-D | C14 | CJ root recoverable | 4-B |
| 107 | 4-B | C13 | Expiring sessions | 2-A |
| 108 | 4-E | C10, C12 | Graduated quarantine drill | 4-A |
| 109 | 4-F | C15 (P), C9 | Contamination quarantine; gated restore | 4-C, F-1 |
| 110 | 4-C (interim 2-D) | ledger | Altered or deleted row detected | 2-D |
| 111 | 4-G | C10 | Isolated replay with effects blocked | 3, 4-C |
| 112 | 4-G, §10.2 | tests | Promoted regressions; CJ gates removal | — |
| 113 | §10.2, 12-A | release | Missing gate blocks release | — |
| 114 | §10.2, 12-A, 5-C | release, C18 | CJ approval immediately before; SC-09, SC-10 | 4, 5-C |
| 115 | 12-B | release | Rolling upgrade with compatible interfaces | 12-A |
| 116 | R-std, 12-B | migrations | Expand–migrate–contract rehearsal | — |
| 117 | 12-A, 1-1 | health gates | Halt rollout; playbooks only | 1-1 |
| 118 | 9-D | sensing | Continuous inside Work Mode; gaps shown | 9-B, 9-C |
| 119 | 9-E, 9-F | C16 | AC-08 choices; D82; D83 | 9-B, 4-C |
| 120 | 8 | C13 | Replayed challenge refused; no voice-only release | 4-B |
| 121 | 9-B | masking | Killed masker stops capture | 4-A |
| AC-01 | 2-A, 3 | C3 | Task engine owns state; Holosphere shows it | — |
| AC-02 | 6-C | C15 | Scoped memory; nonpersonal promotion | 4-C |
| AC-03 | 2-B, F-6 | C1 | N-11; RB-08 | 2-A |
| AC-04 | 7-A (B), 7-C (C) | C13 | Shared objective; ambient handoff later | 6-A, 4-B |
| AC-05 | 7-B | notices | Context-aware notices | 6-A |
| AC-06 | 9-C | sensing | Consent boundaries; no unnecessary retention | 9-B |
| AC-07 | 9-A | scheduler | Tiers never pause safety, authorization or audit | 2-B, 4-A |
| AC-08 | 9-E | C16 | Full/summary/discard; D82 | 9-B |
| AC-09 | 2-A | C5 | N-20 | — |
| AC-10 | 4-A | C12 | Restricted safety mode | 2-A |
| AC-11 | 2-A | C6 | N-02, N-12–N-14 | — |
| AC-12 | 2-A | C7 | N-03, N-18 | — |
| AC-13 | 5-A, 5-D | C3, C5 | D78 on C:; project grant for existing projects | 3, 4 |
| AC-14 | 3, 4-G, 6-D | C8 | V-tests; upkeep monitoring; history preserved | 3 |

Count: 111 ADR rows (011–121) + 14 AC rows. 9 ADRs are DEFERRED; 102 are allocated.

---

## 13. Minor corrections

- **B §1c row D (Chat), corrected:** *"CONFIRMED (read): Chat's facts table (`chat.py:286-321`) has no automatic AITOOLS document-reading tool. Conversation text is CJ-supplied (`chat.py:420-422`) and may contain pasted project content; status and agent metadata derive from earlier activity."* Under D86, Chat is resident-only and local, so pasted content no longer reaches an off-machine provider through Chat.
- **K2 turn impact, qualified:** a hard-linked newer `.md` file can be chosen by `newest_loop_file`, by Git add time for committed files, otherwise mtime. That changes the displayed newest handoff or audit and the turn derivation, from metadata alone. `fields_ok=False` follows **only when** the lazy fallback read actually runs, i.e. RESUME lacks the needs field (`collect.py:868-885`). The fixture must test both the fallback-present and fallback-absent cases.

## 14. Unchanged B sections (by reference)

B §0, §1a, §1b (with the §13 qualifier), §1d, §2.1 (add rows C12–C18), §2.2 (with §8 superseding "Outage" text and the interim binding), §2.6 C6 (now uses the §3.2 quiescence step before "Reconcile"), §2.9 (superseded by §7 for K17), §2.10, §3.1, §3.7 (WP3 gate = §6.3; WP7 = C8/§6.4; WP4/WP5 gain N-12–N-26), §3.8 ("one forged-success attempt rejected" → "V-01–V-12 pass"), §7.1, §7.2, §7.3 (K17-B per §7), Phases 1, 2, 8 and 10 (dependencies per §11), §9 and §9.1, §10.1, §10.2 (guards per §7), §10.3, §10.4.

## 15. Files read this session

- Package: `SESSION_B_PLAN_20261103.md` (full, hashed), `SESSION_A_PLAN_20261103.md` (hashed; headings), the ratified baseline (full), JARVIS_03 (headings, stage text).
- Audit: `60_AUDIT/AUDIT_20261103_architecture_plan_review.md` (full).
- Repo: `RESUME.md` (full); `10_DOCS/OPENJARVIS_PARITY_MAP.md:228-285`.
- `20_SRC/jarvis_engine/`: `grants.py:200-260`, `agent_management.py:150-230`, `agent_tools.py:105-120,248-262,300-316`, `agent_work.py:80-105`, `agents.py:698-712,738-795`, `default_config.json:1-40`, `local.py:1-30`, `brain.py:105-125,330-350` (plus grep), `wrapper.py:150-222`, `chat.py:284-300,415-460`, `action_approvals.py:30-80`, `job_checkpoint.py:1-25`, `project_changes.py:120-142`, `jobobject.py:90-110`, `launcher.py:1-30,110-190`, `production.py:60-70`, `cli.py:788-797`, `registry.py` (function list), `release_policy.py`/`core.py` (grep).
- Also `20_SRC/jarvis_gui/collect.py:845-886` and `40_TESTS/test_agent_management.py:76-95`.
- Commands (read-only): volume label, `git log -1`, `git merge-base --is-ancestor`, `Get-FileHash` ×2, `git grep` for D85–D99, `Get-Command pktmon, CheckNetIsolation`.

## 16. Not verified, and the exact check that settles it

| Item | Status | Exact check |
|---|---|---|
| LPAC with zero capabilities runs embeddable CPython with the pinned profile on build 26300.9711 | UNVERIFIED | Authorized WP3 spike: spawn `pee-lpac-v1` with `python -I -B -c "print(1)"`; record its DLL and registry loads (I-25) |
| Every I-test result | UNVERIFIED | WP3 with the D89 capture, then Audit A re-execution on the same build/UBR/profile |
| pktmon filtering/conversion behaves as designed on this build | Binary present (CONFIRMED); behavior UNVERIFIED | Inside the D89 elevated run: `pktmon filter add`, `start --capture`, `stop`, `etl2txt` on a PC packet |
| Ollama `/api/tags` exposes a per-model `digest` usable as the bound identity | UNVERIFIED (API knowledge, not checked) | Authorized local read: `GET http://127.0.0.1:11434/api/tags`, inspect the `qwen3:8b` entry |
| Ollama executable path, hash, and whether a tray/autostart instance already runs | UNVERIFIED (outside project) | Authorized 1-6 read: `Get-Command ollama`; `Get-FileHash`; `Get-NetTCPConnection -LocalPort 11434` owning process |
| Installed `qwen3:8b` presence and digest; installed brain mode/model/switch/Claude caps | UNVERIFIED | Authorized 1-6 read of `C:\Jarvis` engine_state rows (`local:switch`, `brain:*`) and `ollama show qwen3:8b` |
| K17 live egress reachability | UNVERIFIED | Run F1-T1 to F1-T5 through the real queue, delegation and checkpoint path with fake providers. Separately, an authorized read of installed grants, providers and caps, without printing secrets. |
| CPython viability of the child-process-restricted policy (e.g. `multiprocessing` absent from the fixture) | HYPOTHESIS | Part of the WP3 spike |
| The Stop bound of 5 s and the Ollama start wait of 30 s | HYPOTHESIS | Measured in WP3 / RB-05 fixtures |
| Path and pattern refusal is sufficient against indirect self-change subversion | HYPOTHESIS (stated limit) | SC-tests plus a different-model red-team review of C18 in the 5-C audit |

## 17. Questions for CJ

1. **D66 and F-6b.** Is your D4 decision also an explicit D66 exception for F-6b (Ollama autostart, the launcher form, the default model change)? Or does F-6b wait for the Phase 2 D66 lift? *My reading: F-6a (no fallback plus the honest unavailable state) is a fix under D80. F-6b adds capability, so without your word it waits.*
2. **D89 scope.** May the same single elevated WP3 run also **read** the NTFS USN journal for the fixture and canary directories (read-only, no change), as evidence against transient writes (I-18)? If not, I-18 relies on no-ACE, native denial and metadata snapshots.
3. **WP3 window.** Cases I-05 for ports 11434/8765/8766 need those ports free, with JARVIS's services and Ollama stopped during the run. Will you schedule such a window? Otherwise those three cases stay INCONCLUSIVE and the WP3 gate stays unmet.
4. **D85 protected core.** Beyond your list, I added the C18 gate itself, the manifest file, `registry.py` and the registry pins/native inventory, so a patch can't disable its own refusal. Confirm?
5. **Ollama binary pin.** If Ollama auto-updates, the pinned hash no longer matches and Chat goes honestly unavailable until it is re-pinned. Pin by exact hash with re-pin as your action (recommended, fail-closed), or verify the publisher's Authenticode signature instead?

**Defaults taken without asking (CJ may override):** LPAC only, with regular AppContainer not an automatic fallback. The D86 override `resident:autostart=off` is CJ-only. Restoring a backup revokes all TEAs. `unknown_provenance` is local-only. pktmon is preferred over firewall logging for D89.

---

Revision complete; awaiting CJ
