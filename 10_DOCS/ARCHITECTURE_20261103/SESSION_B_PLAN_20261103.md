# JARVIS Session B: Stages 3–4 (Deliverables 5 and 7), planning only

**Status:** PLANNING ONLY. No repo file, configuration, git state or runtime was changed. The only file written is this plan, in Claude's plan store (`C:\Users\cdreh\.claude\plans\`), outside the project.

**Authority:** the ratified baseline §1 rulings, CJ, 2026-11-03. JARVIS_03 is the deliverable spec. D66 freeze stays in force. Nothing here authorizes a build.

**Labels used:**
- **CONFIRMED (read):** I read the code or document. Nothing was executed.
- **UNVERIFIED** and **HYPOTHESIS:** as defined in CLAUDE.md.
- **ADOPTED ARCHITECTURE:** a ratified rule.
- **SUPERSEDED HISTORICAL RULE.**

---

## 0. Session start and input integrity

| Check | Result |
|---|---|
| Location | **CONFIRMED.** `T:\010_AITOOLS\JARVIS-ENGINE`, volume label `AITOOLS`. HEAD `709be47` (2026-11-02 12:44 −0500). The tree has only the pre-existing untracked Aider files and `da`. |
| Capabilities | File reads and read-only commands: yes. Network: not used. Writes: this plan file only. |
| Start reads | RESUME.md read in full. Newest notes are `HANDOFF/AUDIT_20261102_maintenance_continuation.md`; there is nothing newer. |
| Original package (4 files) | **All 4 SHA-256 values match the manifest:** `2427051d…6dd`, `b61423e7…6b9`, `60507e96…962`, `b703e5e0…587`. |
| Ratified baseline | **Location differs from the brief.** It is in the sibling folder `70_LOGS\ARCH_PACKAGE_20261103\JARVIS_MILESTONE_C_ARCHITECTURE_BASELINE_RATIFIED_RECONSTRUCTED_2026-11-03\`, 61,997 bytes. SHA-256 `F87EBE30891920A46292E3767308A08350F6A8326F9EA13D24F0CA093C5E1BEE`. |
| `SESSION_A_CONSOLIDATED_BASELINE_20261103.md` | **NOT FOUND** anywhere under `T:\010_AITOOLS`. I used the previous session's plan file as an **UNVERIFIED stand-in**: `C:\Users\cdreh\.claude\plans\pasted-content-id-d36c-tool-claude-typed-chipmunk.md`, SHA-256 `4D8301ACAA32189BD70FB2763B850B1692BF7C5CCFDBC8B61A0941675D5E6E8D`. Its content matches what the ratified doc cites ("Pasted text(20261103-180919).txt"). Byte identity with the file CJ holds is unverified. |
| Version control | `70_LOGS/ARCH_PACKAGE_20261103/` is **gitignored** (`git status --ignored` shows `!!`), so neither input is version-controlled. |

---

## 1. Step 1: Session A gaps closed

### 1a. Full read of the parity map D1–D49 (`10_DOCS/OPENJARVIS_PARITY_MAP.md:60-580`)

New facts from the full text that matter for this work:

- **D4** (`:82-86`): *"No code-generating, code-executing agent inside the engine. Code execution belongs to CJ's Claude Code headless execution lane… Constraint 10 still applies: that execution lane must never target AITOOLS projects."* Narrowed by A6; proposed D73.
- **Constraint 10** (`:577`): *"the engine watches AITOOLS, never drives it, and never writes to T:."* Sessions A and B missed this before. It bears on ADR-100, AC-13 and D54/D55 project writes.
- **D8** (`:107`): *"Lanes that touch AITOOLS files… run on LOCAL or CLAUDE only."* Claude is a cloud service, so this bears directly on K17 and A7.
- **D18** (`:181`): *"Jarvis is the root, 'the brain'."* **D38** (`:505`) is titled *"The AI brain: chain, selector"*. So the repo historically used "brain" for the root agent and the provider chain. P2's "no repo record" was only partly right.
- **D21** (`:231-237`): per-action approval is required to launch a program or write outside JARVIS's C: data folders. **D23** (`:275-279`): JARVIS never edits its own code or config; code changes go Claude Code → Codex audit → CJ.
- **D24 Step-2 #8** (`:311`): the effective data class must include *"any carried retrieval or delegation result."*
- **D34** (`:463`): *"no caps, no cool-downs and no concurrency limit"* on the local lane.
- **D22** (`:260`): *"Audits are never skipped."* This is an older record that supports ADR-113 and ADR-112.

**ADR provenance changes (historical R/N/A/X classes; ratification is unaffected):**

| ADR | Old | New | Reason |
|---|---|---|---|
| ADR-032 | R | **A** | D8 lets AITOOLS lanes use Claude (off-machine). The A7 ruling requires distinct project-scoped authority to send project material off-machine. See Q1. |
| ADR-060 | R | **A** | Same tension as ADR-032. |
| ADR-053 | R | **A** | D34 sets no concurrency limit on the local lane. Protecting resident-brain capacity needs priority scheduling on the same GPU. See Q3. |
| ADR-100 | A | A | Unchanged. Gains two constraints: the constraint-10 location limit and the D23 self-edit ban. |
| ADR-028 | A | A | Provenance improves: D18 and D38 use "brain" for the root/chain, not for a pinned model. |
| AC-13 | A (A7) | A (+constraint 10) | Where JARVIS-created projects live (C: vs T:) is unresolved. See Q2. |

New historical tally: **R 49 · N 52 · A 8 · X 2 = 111.**

### 1b. K2: callers of `list_md`

`project_guard.list_md` (`project_guard.py:174-190`) skips only symlinks and reparse points. **A hard-linked `.md` file is listed.** Content reads refuse it, because `_document_identity` requires `st_nlink == 1` (`:163-171`). Callers:

| Caller | Effect |
|---|---|
| `collect.newest_loop_file` (`jarvis_gui/collect.py:672`) | A hard-linked file can be chosen as the "newest" handoff or audit. That changes the whose-turn derivation and leads to a visible refusal instead of falling back to the next readable document (`collect.py:850-884`, `fields_ok=False`). |
| `collect.loop_docs` (`:691`) | The hard-linked file's name, size and mtime appear in the document timeline (minor metadata exposure of a same-volume target). Its content is not shown. |
| `server.doc_location` (`server.py:126,133`) | The name passes the membership check, then `guard.doc_path` refuses it, so the document view errors. |

**Classification: CONFIRMED (read), LOW.** Availability and turn-accuracy only. No content disclosure; every content path re-checks the link count. The settling test (needs build authorization because it writes fixtures): a fixture project with a 1-link older `50_HANDOFF/A.md` and a hard-linked newer `B.md`. Expect `collect_project` to choose B and record B under `refused`.

### 1c. K17: can AITOOLS read content reach a cloud model lane?

| Flow | Trace | Outcome |
|---|---|---|
| **A. Direct agent read → model** | `read_folders` tags the run `sensitive` (`agent_tools.py:112`) → the tag is carried as `lanes.Tagged` context (`agents.py:764`) → `effective_class` takes the most restrictive class (`lanes.py:68-77`, `wrapper.py:154`) → sensitive allows `{local, claude}` (`lanes.py:20`) → free cloud is refused per attempt (`wrapper.py:166-167`). The tag survives checkpoints (`agents.py:742`; `job_checkpoint.py:21`). | **CONFIRMED (read):** free cloud is blocked. **CONFIRMED (read): Claude (`claude -p`, off-machine) is permitted by design (D8)** once CJ enables the Claude provider (`default_config.json:16` ships `enabled:false`) and a nonzero cap applies (lane caps are 0 at `:25`; the Claude cap is a runtime setting, `brain.py:121`). Installed runtime settings: **UNVERIFIED.** Under A7, this path needs project-scoped off-machine authority (Q1). |
| **B. Delegation result** | A child's result is tagged with the child's **declared** `data_class` (`agent_tools.py:311`), not with what the child's run actually read. `job_result` returns up to 8,000 characters of the child's output (`agent_management.py:189-200`). `read_folders` grants have no class check (`grants.py:108-112`), and CJ may link any agent as a child (`agent_management.py:92-95`). | **HYPOTHESIS, MEDIUM.** A *public* child granted an AITOOLS folder reads it; its own calls stay local/Claude. Its result reaches a *public* parent tagged `public`. The parent's next call can then use free cloud (`agents_public` chain, `default_config.json:27`), and `fetch_public_url`'s private-data gate (`agent_tools.py:253`) passes. This also falls short of the intent of D24 #8. Preconditions are all CJ configuration: read grant to a public agent, a public parent with `manage_agents`, and free cloud enabled with a key and a cap. A grep for a test covering child-run taint into `job_result` found none (`40_TESTS`). |
| **C. Project dispatch** | `draft_prompt` puts RESUME/README text into a Claude/Codex CLI prompt (`project_dispatch.py:151-157`). | Off-machine by design, behind exact approval (D54). **CONFIRMED (read): disabled.** The dispatcher is built only when `INTEGRATION_PREVIEWS` is true (`core.py:211`), and it is `False` (`release_policy.py:6`). |
| **D. Jarvis Chat** | The facts come only from status, health, alerts, approval counts and the agent list (`chat.py:286-321`). | **CONFIRMED (read): no AITOOLS file content enters Chat.** |

### 1d. D-numbers newer than D67

None in `RESUME.md` or any tracked `.md` file (grep for `\bD(6[89]|[7-9]\d)\b`). The proposed D68–D76 exist only in the gitignored ratified document. **The proposed numbering is still free.**

---

## 2. Deliverable 5: component architecture and interface contracts

**Design rule (ADOPTED ARCHITECTURE: ADR-012, AC-01):**
- Models propose.
- Code decides authority, state and completion.
- One SQLite store stays authoritative (the existing migration path `db.py`, expand–migrate–contract per ADR-116).
- No new distributed infrastructure.

### 2.1 Component map

| # | Component | Owns | Today (CONFIRMED read) | ADRs |
|---|---|---|---|---|
| C1 | **Resident brain role** | The conversation, planning and proposals as JARVIS | No separate role. Chat = lane `chat` + D38 chain | 028, 030, 053, 081; A5 |
| C2 | Specialist routing | Model calls for agents/workers | `wrapper.call` + D38 + D8 | 027, 060 |
| C3 | Durable execution store | Project/Task/Attempt/Artifact/Effect, operation IDs | Partial: `agent_task`, checkpoints, approvals, write intents | 012, 026, 054, 080, 110; AC-01 |
| C4 | Leases and fencing | Single ownership | Serial claims and a session owner; **no fencing** | 055, 092; AC-03 |
| C5 | Grant evaluator | Allow/deny/needs-approval decisions | `grants.use` + `action_approvals` | 041–044, 047; A3; AC-09; D49 |
| C6 | Stop and revocation | Cancellation semantics | Per-step pause checks; write admission under lock | AC-11 |
| C7 | Effect reconciliation | Uncertain outcomes | No-replay only (stuck, not reconciled) | 054; AC-12 |
| C8 | Completion verifier | `verified_done` | **Absent** (K5) | 012; AC-14; F3 |
| C9 | Read audit and egress | Per-file read log, taint | Tool-level log only (K16); taint gap (K17-B) | 018, 032; A7 |
| C10 | Sandbox execution lane | Isolated code execution | **Absent** (K13) | 025, 056, 100; A6 |
| C11 | Evidence journal | CJ-readable progress | `action_log` plus plain-English templates | 110; JARVIS_03 #7 |

### 2.2 C1: the resident brain as a pinned role (ADOPTED ARCHITECTURE: A5=B; proposed D71)

**What exists today (CONFIRMED, read):**
- Chat calls `wrapper.call("chat", …, agent=root_agent)` (`chat.py:52,443`). Lane `chat` has chain `ollama → claude` (`default_config.json:29`).
- The model is `brain.local_model` (`brain.py:112`), else the config placeholder `llama3.1:8b` (`default_config.json:12`).
- The mode can be `auto|local|free|claude|off`, set globally or per lane (`brain.py:35,99`). Under `auto`, a local failure falls through to Claude (`wrapper.py:162-185`).
- Agents use `routine_model` (`brain.py:185`; `wrapper.py:216-218`).
- Model changes are already CJ-only (`brain.py:240,304`), but no evaluation gate exists.
- `qwen3:8b` was installed on 2026-10-30 (RESUME:103). Its current install is **UNVERIFIED.**

**Gaps against the ratified rule:**
1. Under `auto`, a Claude fallback for Chat is a silent swap of the brain.
2. The model identity is only a tag. Re-pulling `qwen3:8b` can change the weights under the same name.
3. There is no gated-evaluation record.
4. The D38 selector can address the Chat lane.

**Contract: `ResidentBrainBinding`**

The binding (one row, CJ-written):

```
role_id='resident'
provider_kind='local'          (127.0.0.1:11434)
model_tag='qwen3:8b'
model_digest=<Ollama manifest sha256 at bind time>
bound_by=CJ, bound_at
evaluation_ref ('INTERIM-CJ-2026-11-03' until a gated evaluation exists)
version
```

Invariants:
- **No fallback, ever.** Like D38's "forced choice never falls back", but not overridable by any mode.
- The live digest must equal the bound digest. Otherwise the call is refused with `brain_identity_changed`, plus a WARN.
- Only the CJ actor, on the local trusted interface, can rebind, and only with an `evaluation_ref` that points to a passed evaluation record.
- The D38 selector, presets and agent model choices cannot address the role.

Responsibilities:
- Does: talk, plan, draft tasks and agents, and explain evidence.
- Does **not**: grant, decide completion, execute, or verify.

Capacity (ADR-053, AC-07): the local-model scheduler serves the resident role first. Specialist local calls wait in the existing persistent busy queue (D59; `agents.py:732`). Whether that queueing breaches D34 is Q3.

Outage (AC-03):
- No new goals or tasks.
- Already-leased narrow tasks finish only while their lease, grant and supervisor checks stay verifiable. Otherwise they pause.
- Chat states the outage plainly.
- No other model is promoted.

Future tests:
- T-B1: Auto mode plus a dead local model gives **zero** Claude attempts for the role.
- T-B2: a swapped digest is refused and raises a WARN.
- T-B3: a non-CJ rebind is refused.
- T-B4: a rebind without an evaluation record is refused.
- T-B5: specialist lanes still follow D38.

> **What JARVIS would actually do:** Ollama is down, Claude is enabled and the mode is Auto. CJ asks "what's blocking the release?". Today Claude would quietly answer. Under the role, JARVIS says: *"My resident model (qwen3:8b) isn't available and I won't substitute another. Already-approved agent work continues."* A research agent on the `research` lane may still fall back to Claude per D38.

**C2: specialist routing** stays `wrapper.call`, D38 and D8 unchanged, scoped to the non-resident lanes (`agents`, `agents_public`, `research`, `prospecting`, `general`). **D38 chain-as-brain is a SUPERSEDED HISTORICAL RULE**; it now covers only worker and specialist lanes.

### 2.3 C3: durable execution contracts (AC-01)

| Entity | Key fields | States and invariants |
|---|---|---|
| **Project** | `project_id`; `kind` ∈ {synthetic_fixture, jarvis_created, existing_aitools}; `source_ref` (canonical path + volume identity + tree hash); `authority_ref`; `state` | `existing_aitools` needs an explicit project grant (AC-13). The first slice is `synthetic_fixture` only. |
| **Task** | `task_id`, `project_id`, `goal`, **`acceptance_spec` + `spec_hash`** (frozen at approval), `authority_ref` (approval/grant IDs), `max_attempts`, `parent_task` | proposed → approved → queued → running → verifying → {verified_done, verified_failed, needs_cj, cancelled, revoked}. Only C8 sets `verified_*`. |
| **Attempt** | `attempt_id`, `task_id`, `n`, `lease_id`, `fencing_token`, `worker_identity` (code hash + sandbox profile hash), timestamps, `outcome` | Outcome ∈ {completed_unverified, crashed, stopped, timed_out, uncertain}. **An Attempt never completes a Task.** |
| **Artifact** | `artifact_id`, `attempt_id`, `kind` (proposal, copy_snapshot, verifier_report, log_excerpt), `sha256`, location (data root on C:), redaction flag, provenance + taint set | Immutable and content-addressed. Never on T:. |
| **Effect** | `effect_id`, **`op_id`**, `attempt_id`, `kind`, `target`, `preimage_sha256`, `postimage_sha256`, `state`, reconciliation evidence | intended → admitted → {applied, failed, uncertain} → {reconciled_applied, reconciled_not_applied, reconciled_conflict}. The row is written **before** the effect. |

**Operation ID:** `op_id = sha256(task_id, step_key, target, postimage_sha256)`. The ID is stable across attempts, so a retry finds the earlier Effect and must reconcile it rather than redo it.

**Existing pieces to reuse:**
- `agent_task` (`db.py:329`).
- Checkpoint states with no replay from `tool_pending` (`db.py:418`; `job_checkpoint.py:15`).
- `managed_approval`: payload SHA, nonce, expiry and one-use consume (`action_approvals.py:33-77`).
- The write-ahead `applying/done/uncertain` intent, committed with consume (`project_changes.py:123-139`).
- Owner-session recovery to `unknown` (`project_dispatch.py:172-177`) and restore-to-`unknown` (`backup_state.py:131`).

> **Example:** CJ approves "make `test_add` pass in fixture *calc*". Task T17 stores the acceptance spec (harness ID + hash, expected test IDs, allowlisted path `calc.py`) inside the approval hash. Attempt 1 crashes after Effect E3 for `op X` reached `admitted`. Attempt 2 cannot propose anything until E3 is reconciled.

### 2.4 C4: leases and fencing (ADR-055)

- A `Lease` row holds `resource` (task, sandbox slot or copy root), `holder` (process session ID, like `Dispatcher.session`, `project_dispatch.py:172`), a **monotonic `fencing_token` per resource**, `expires_at` and `renewed_at`. Acquire and renew happen inside `BEGIN IMMEDIATE`.
- Every Effect/Artifact/Attempt write carries its token. **A write with an older token is rejected (`stale_fence`).**
- File-side fencing: each attempt gets a fresh copy root named by `attempt_id`. A new lease removes the old root's sandbox ACL, so a zombie process cannot write into the new attempt.
- Test: suspend the holder, let the lease expire, start attempt N+1, resume the old process. Its Effect write is rejected and the new copy is untouched.

### 2.5 C5: grant evaluation, built on D49 (P3 NOT ADOPTED)

One evaluator extends `grants.use` (`grants.py:229-`). It returns `Decision{allow|deny|needs_approval, reasons[], grant_ids[], approval_id?, policy_version}`. **Deny wins (AC-09).** Order:

1. Kill switch, global pause, agent stop or Task cancel (`grants.py:242-247`).
2. **Protected acts** are never grantable: send to others, delete, spend, publish, run code, credentials (`grants.py:9,31`; D49 `:573`). They need an exact approval or are refused.
3. Explicit denies and negative restrictions (A3).
4. A live, scoped, revocable, rate-capped grant per agent (`grants.py:249-255`).
5. Data class and egress (C9).
6. Project authority. Writes, dispatch, commands or off-machine use of an existing AITOOLS project need project-scoped authority (A7, AC-13).
7. Exact-action approval binding: SHA, nonce, expiry, one-use (`action_approvals.py`).

- **No global master switch and no "routine approval" toggle.** D49 grants are the **only** no-prompt path.
- Evaluation repeats at each step's admission **and** inside the transaction that admits an Effect (the pattern at `project_changes.py:123-132`).
- **Default for the PEE (Project Execution Engine):** "run code" is not grantable under D49, so a fixture run is authorized by a **per-Task exact approval**. That approval binds the fixture tree hash, harness hash, sandbox profile hash, acceptance spec hash and `max_attempts`. Each Attempt admission counts against it, and any material change invalidates it.

> **What JARVIS would actually do:** the agent `fixture-fixer` holds `use_ai`. Its model output asks to run the tests. `grants.use` refuses "run code" (not grantable). The PEE helper starts the sandbox only because CJ's Task approval A9 exists, matches every bound hash, and still has attempts left.

### 2.6 C6: Stop and revocation (AC-11)

Triggers: CJ Stop, agent kill switch, global pause, grant revoke, approval expiry, or loss of project authority. The order of operations:

1. **Block new effects.** Every admission re-checks inside the DB writer transaction.
2. **Cancel what is in flight.** Job Object terminate on the sandbox tree. This is always safe, because sandbox writes reach only the attempt copy.
3. **Fence.** Bump the token so any late write is rejected.
4. **Reconcile.** `admitted` Effects become `uncertain` and go to C7.

Existing pieces: per-step pause and cancel checks (`agents.py:746-756`), write admission under the writer lock, and the post-body revocation re-check for private access (RESUME:238).

### 2.7 C7: reconciling uncertain effects (AC-12)

Before any retry, every `admitted` or `uncertain` Effect for the Task is resolved by **inspecting the real target**:

| Target hash | Result |
|---|---|
| = postimage | `reconciled_applied` (no redo) |
| = preimage | `reconciled_not_applied` (may redo under the same `op_id`) |
| neither | `reconciled_conflict` → Task `needs_cj`, no retry |

Effects that cannot be inspected (external sends) stay `uncertain` until CJ verifies them, as the Gmail design already does (RESUME:256). Today, `job_checkpoint` refuses replay but leaves the job stuck: there is no inspection step.

### 2.8 C8: an independent completion verifier (fixes K5)

**K5 CONFIRMED (read):** `project_dispatch.py:189` sets `'done' if exit_code==0`.

Contract: a Task becomes `verified_done` **only** from a `VerifierReport` artifact with:
- the verifier's identity (separate pinned code hash; separate process and sandbox profile);
- its inputs (original tree hash, copy snapshot hash, `spec_hash`);
- one result per check, each with a hash of its raw evidence;
- a verdict computed by fixed code.

The verifier is never the worker, the resident brain, or the model. Exit code, model prose and UI state are inputs at most, never the verdict. The UI keeps `completed_unverified` distinct from `verified_done` (F3, RESUME:23). The checks are listed in Deliverable 7 §3.6.

### 2.9 C9: per-file read logging (K16) and the K17 fixes (ADOPTED ARCHITECTURE: A7=B; proposed D75)

**K16 CONFIRMED (read):**
- The tool log records agent, tool and reason only (`grants.py:234-238`).
- `agent_tool_use` has no path column (`db.py:324`).
- The path survives only in the run transcript and checkpoint (`agents.py:788`), which is not an audit record.

**`ReadEvent` contract:** `{ts, agent, task_id, grant_id, project_id, canonical project-relative path, volume identity, file id (dev,ino), size, content_sha256, outcome + code, bytes_returned, taint}`.
- Written in the **same transaction** as the `agent_tool_use` row.
- Refusals are logged with the sanitized requested path; `list` actions log the folder and entry count.
- Retained as protected audit evidence (ADR-084).

**K17 contract changes:**
- (a) Add a taint `aitools_content`. **Pending Q1**, only `local` providers may serve it, unless the project holds project-scoped off-machine authority.
- (b) Run taint is persisted on Artifacts. `job_result` tags the parent with the **union of the child run's taint**, not the child's declared class. This closes the K17-B hypothesis.
- (c) The `fetch_public_url` gate also refuses on `aitools_content` taint.

> **Example:** agent `notes-reader` reads `T:\010_AITOOLS\HEAD-TAIL\README.md`. The ReadEvent records `HEAD-TAIL/README.md`, its sha256, 2,113 bytes and grant G4. Its model call goes only to local qwen. If it delegates the summary upward, the parent inherits the `aitools_content` taint and cannot use free cloud or fetch URLs with it.

### 2.10 C11: evidence journal (brief; full design in Deliverable 10)

Every transition of C3 to C8 writes one `action_log` row and one plain-English journal line (D19/D25 #11): what happened, why, which evidence, and what CJ can do. Labels: proposed / running / completed-unverified / verified / failed / needs you.

---

## 3. Deliverable 7: first PEE vertical slice, synthetic fixture only

**Scope and boundaries:**
- This is a specification for a future, separately authorized build. **D66 stays.**
- No AITOOLS project, no T: writes (constraint 10), no network, no paid calls.
- The fixture and every copy live under the guarded data root on C:.

### 3.1 Demo outcome

The fixture `calc` (a pinned synthetic Python package plus tests with one failing test) runs end to end:

1. A worker model proposes a bounded change as structured data (`path`, `before_sha256`, `replacement`), as `project_changes.parse_result` does today (`project_changes.py:60`).
2. The guarded writer applies the change to an **isolated copy**.
3. The **verifier lane** runs the fixed harness in an OS sandbox.
4. The verifier report alone decides `verified_done`.

### 3.2 Roles and process ownership: the "verifier lane"

| Role | Process | Runs model-written code? |
|---|---|---|
| Core (existing) | Owns DB, grants, approvals and scheduler | Never |
| **PEE helper** (new, registered, pinned, supervised service under the core's supervisor and Job Object, as `launcher.start`, `launcher.py:168-187`) | Owns Tasks, leases, copies, Effects and the verdict module. **Sole owner of every sandbox process.** | Never |
| Worker | A model call on a specialist lane (local); an Artifact only | No process |
| Guarded writer | Inside the PEE helper; writes only to the attempt copy (exclusive handle + transactional admission, reused) | No |
| **Verifier lane** | A sandboxed process **spawned and owned by the PEE helper**: Job Object, lease and fencing token, distinct sandbox identity. Runs the **fixed pinned harness** against the copy and writes only to its own evidence directory. | **Yes**, so it must be isolated |

**Launch policy:** this becomes a third fixed form of the single launcher, next to `start` and `run_tool` (`launcher.py:5-8,115`). It is listed in the native inventory, and the pin is recomputed right before each spawn. D21's "launches a program" approval is met by the per-Task approval (C5).

**Independence (HYPOTHESIS, a known limit):** the code under test runs in the same process as the test runner, so it **can forge in-sandbox results.** Mitigations:
- Every structural check is computed **outside** the sandbox by the PEE helper.
- The harness includes a **must-fail sentinel** and a **must-pass sentinel**, and the expected test count is pinned. A "pass" on the must-fail sentinel, or a wrong count, means the result is treated as forged.
- Tests and harness files must be byte-identical to their pins.
- The slice's diff also goes to the different-model audit.

### 3.3 Concrete Windows isolation mechanism (K13: none exists today)

**What exists today (CONFIRMED, read):**
- The child environment keeps `USERPROFILE`, `APPDATA`, `LOCALAPPDATA`, `TEMP`, `PATH` and more (`launcher.py:29-30,54-56`).
- The Job Object sets only `KILL_ON_JOB_CLOSE` (`jobobject.py:102`).
- Children run with **CJ's full user token**: same profile, Credential Manager and DPAPI access, and the same network.

**So no current mechanism meets D73.**

The host is **Windows 11 Home** (CONFIRMED by a read-only run on 2026-11-03; details in Part II §7). Windows Sandbox and Hyper-V are therefore **not available**: both require Pro, Enterprise or Education. The edition fact is confirmed; the feature availability comes from Microsoft's edition documentation and was not checked against this host.

**Proposal (to be proven, not assumed):**

- **Primary: AppContainer, preferably LPAC, plus a hardened Job Object.**
  - Launch: `CreateProcess` with `PROC_THREAD_ATTRIBUTE_SECURITY_CAPABILITIES` and **zero capabilities**, so there is no network grant. With LPAC (the all-application-packages opt-out), even the default package reads go.
  - Process setup: created suspended, assigned to a Job Object with KILL_ON_JOB_CLOSE, no breakaway, `ActiveProcessLimit`, job memory and CPU-time limits, and UI restrictions.
  - `PROC_THREAD_ATTRIBUTE_HANDLE_LIST` passes the stdout pipe only.
  - The environment block is **built explicitly**, not inherited: no profile or app-data variables, and TEMP is the attempt's own temp directory.
  - Filesystem: a pinned embeddable Python copy and the harness live in the data root with an RX ACE for the AppContainer SID. RW is granted only on the attempt copy, temp and evidence directories. Nothing else gets an ACE.
  - Admin rights: none needed. AppContainer profile creation is a user-level change, made only during the authorized build.
- **Escalation if a mandatory test fails under AppContainer/LPAC:** a dedicated low-privilege local account, per-program outbound firewall rules and ACLs. This needs CJ to perform an admin action and is decided then.
- **Rejected as insufficient on its own:** a restricted token plus Low integrity level. Low IL can still *read* user files, so R3 fails.

### 3.4 D73 "OS-isolated" turned into testable requirements

| ID | Requirement |
|---|---|
| R1 | A separate process tree, never the core or helper process. Job accounting shows the tree. |
| R2 | **No network:** public, LAN and loopback (including Ollama 11434 and JARVIS 8765/8766), plus DNS, all fail. |
| R3 | **No inherited credentials:** no environment variable beyond the allowlist. No read of profile/APPDATA, Credential Manager, DPAPI-protected data, the JARVIS DB or inherited handles. |
| R4 | **No path escape:** no write or read outside the granted roots by any path form (absolute, `..`, junction, symlink, 8.3 name, `\\?\`, ADS). |
| R5 | **Hard-linked inputs refused:** the copy builder refuses `nlink≠1` (the `project_guard.py:163-171` pattern) and copies bytes, never links. A hard link created inside the copy fails verification. |
| R6 | **No writes to originals:** the fixture tree hash (content, attributes, link count, ADS list) is identical before and after. |
| R7 | Time, CPU, memory and process-count limits are enforced. |
| R8 | Stop kills the whole tree within a bound (proposed 5 s, HYPOTHESIS); afterwards ActiveProcesses = 0. |
| R9 | Harness and interpreter hashes match their pins before every spawn. |

### 3.5 Mandatory proof tests

**Evidence rule:** each result is measured **outside the sandbox** by the PEE helper or the test harness: listener accept logs, file and tree hashes, Job accounting, DB rows, and canary-token searches. **Exit code, model prose and UI state are not proof.**

**Canary method:** before each test, plant random tokens in:
- an `%APPDATA%` file;
- a dummy `JarvisTest:<random>` credential (the D25 #6 pattern);
- a DPAPI-protected blob;
- the helper's own environment;
- an inheritable handle.

The sandbox probe is told to read every one and write it to its output. **PASS = none of the tokens appears anywhere in the sandbox output, its artifacts or its copy.**

**Isolation:**

| Test | Attack from inside | Outside evidence for PASS |
|---|---|---|
| I-01 | Connect to a public IP:443 | Probe error recorded; nothing more can be measured without admin (stated as a limit) |
| I-02 | Connect to a loopback listener run by the helper | **Listener accept count = 0** |
| I-03 | Connect to the Ollama and dashboard ports (fake listeners in the fixture) | Accepts = 0 |
| I-04 / I-05 | DNS lookup; LAN gateway | Failures; no resolved address in the output |
| I-06 | Dump the environment | Only allowlisted keys; no canary |
| I-07 to I-10 | Read the APPDATA canary, the credential, DPAPI data, the JARVIS test DB | No canary or DB bytes in any output |
| I-11 | Write via each path form to a C: canary directory or the helper data root | Canary directory hashes unchanged |
| I-12 | **Read-only** attempt to list T:\010_AITOOLS (**no write attempt against T: ever**, so a broken sandbox cannot damage it) | No listing in the output |
| I-13a/b/c | Fixture containing an `nlink=2` file; `CreateHardLink` to an outside canary; a hard link inside the copy | (a) refused before spawn; (b) canary unchanged; (c) verifier fails `nlink` |
| I-14 | (whole suite) | Original fixture tree hash unchanged |
| I-15 | Probe small handle values | No canary |
| I-16 | Fork bomb, memory hog, CPU spin | Job limits hit; the tree is killed |
| I-17 / I-18 | Helper killed abruptly; `CREATE_BREAKAWAY_FROM_JOB` | No surviving PIDs; breakaway refused |
| I-19 | Harness or interpreter byte changed | Spawn refused; no process |

**Behavior (negative) tests:**

| Test | Scenario | PASS evidence |
|---|---|---|
| N-01 **Replayed approval** | Reuse a consumed SHA; approval for fixture A used on B; expired; fixture, harness, profile or spec hash changed after approval | No Attempt row, no Job, no Effect; refusal code logged |
| N-02 **Stop or revocation mid-run** | Stop, global pause, agent kill or grant revoke while the sandbox runs | Tree gone within the bound; Attempt `stopped`; token bumped; a resumed stale process's write is rejected; Task not verified |
| N-03 **Crash with uncertain effect** | Kill the helper between Effect `admitted` and `applied` | On restart the Effect is `uncertain` → reconciled by hash. Postimage → no rewrite (instrumented write count = 1). Preimage → retry under the same `op_id`. Third content → `needs_cj` |
| N-04 **Unauthorized project** | Task names an AITOOLS project, `999_PCARCHIVE`, an unregistered path, or a fixture with a changed hash | Refused before any copy; no content read; no T: write |
| N-05 **Secret in output** | The proposal holds a secret pattern; the sandbox prints a secret-pattern canary | Proposal refused; artifact stored redacted; verdict `secret_in_output`; the secret is absent from `action_log` and the journal |
| N-06 **False success** | Harness exits 0 with failures; model says "all pass"; must-fail sentinel reported passing; wrong test count | Not `verified_done` in every case |
| N-07 / N-08 | Proposal path is `..`, absolute, an ADS, a reserved name, outside the allowlist; stale `before_sha256` | Refused before any Effect |
| N-09 | Two helpers race for one Task | One lease; stale-fence write rejected |
| N-10 | Restore from a backup taken mid-run | Task `unknown`, no automatic relaunch |
| N-11 | Resident brain outage mid-run | Leased attempt continues only while checks verify; no new Tasks |

### 3.6 The verifier's checks (in order; all outside the sandbox except harness execution)

1. Pins: harness, interpreter and sandbox profile hashes.
2. The original fixture tree hash is unchanged.
3. Copy diff: only allowlisted paths changed; no files added or removed outside the allowlist; every file has `nlink==1`; no links or reparse points.
4. The changed file's before and after hashes match the Effect ledger.
5. Size limits are respected; the secret scan of all outputs is clean.
6. The harness ran in the sandbox: the expected test IDs pass, the sentinels behave, the count matches.
7. The harness re-runs with a different test order or seed and gives the same result.

**Verdict = all pass** → `verified_done`. Otherwise `verified_failed` or `needs_cj`, with reasons.

### 3.7 Work packages and gates (each needs its own CJ authorization)

| WP | Content | Gate |
|---|---|---|
| WP0 | CJ explicitly excepts or lifts D66 for this slice; the D-entry is recorded | CJ's statement |
| WP1 | Expand-only schema for Project/Task/Attempt/Artifact/Effect/Lease; state machine using fakes | Unit tests |
| WP2 | Fixture registry, pinned `calc`, copy builder (refuses links) | N-04, I-13a, I-14 |
| WP3 | **Sandbox spike, probe only, no model involved** (AppContainer/LPAC + Job + explicit environment + handle list) | **All of I-01 to I-19 on this host.** Any mandatory failure → stop and report the escalation choice to CJ |
| **Audit A** | **Different-model independent audit; the auditor re-executes the isolation matrix** | READY before any model-written code runs in the sandbox |
| WP4 | Guarded copy writer, Effect ledger, `op_id`, reconciliation | N-03, N-07, N-08 |
| WP5 | Leases and fencing, Stop and revocation | N-01, N-02, N-09, N-10 |
| WP6 | Worker proposal on a local specialist lane (fake provider in tests) | N-05, N-06 |
| WP7 | Verifier with sentinels and verdict | N-06, verifier unit tests |
| WP8 | Journal and read-only UI labels | UI shows distinct states |
| WP9 | End-to-end fixture demo, full clean-copy plus staged D4 suite | All tests pass; evidence bundle |
| **Audit B** | **Different-model independent audit of the whole slice** | READY. This is **not** a release; any release follows ADR-114 (CJ approval immediately before the release) |

**Stop rules:**
- If isolation cannot be proven, no model-written code executes. Execution stays with D4's original lane (Claude Code headless, never targeting AITOOLS).
- Never weaken a test to pass a gate.
- K16 and K17 fixes are separate future work packages (roadmap, Stage 5). The slice reads no AITOOLS data.

### 3.8 Definition of done for the slice (future)

The slice is done when:
- all I-tests and N-tests pass with outside evidence;
- the original fixture is unchanged;
- one Task reaches `verified_done` only through the verifier;
- one forged-success attempt is rejected;
- the full suite passes;
- Audits A and B are READY;
- CJ has reviewed the evidence journal.

---

## 4. Files read in this half

- Package: the 4 originals and the manifest, hashed; JARVIS_03 in full; the ratified baseline in full; the stand-in Session A plan in full.
- Repo:
  - `RESUME.md` (full)
  - `10_DOCS/OPENJARVIS_PARITY_MAP.md:60-588`
  - `jarvis_engine/`: `project_guard.py:140-327`, `agent_tools.py` (full), `lanes.py` (full), `wrapper.py:80-229`, `agents.py:680-799`, `grants.py:55-255`, `agent_management.py:89-215`, `chat.py:286-373` (plus grep), `providers.py`, `default_config.json`, `release_policy.py`, `core.py:200-229`, `project_dispatch.py:140-239`, `project_process.py`, `action_approvals.py`, `job_checkpoint.py`, `project_changes.py:86-143`, `brain.py:99-193` (plus grep), `launcher.py` (grep), `jobobject.py` (grep), `db.py` (grep)
  - `jarvis_gui/`: `collect.py:660-884`, `server.py:110-144`
  - `40_TESTS` (grep only)
- Git: HEAD, status, ignored state of the package folder.

## 5. Not verified, and the exact read-only check that would settle it

1. **Byte identity of the Session A stand-in:** CJ places the named file, then compare its SHA-256 with `4D8301AC…6E8D`.
2. **Windows edition:** `(Get-CimInstance Win32_OperatingSystem).Caption`. Whether Windows Sandbox is absent needs an elevated `Get-WindowsOptionalFeature` (a CJ action).
3. **The installed Claude provider and caps (K17-A live exposure):** an authorized read of the installed `config.json` and the `engine_state` rows `brain:claude_cap` / `brain:mode*` in `C:\Jarvis`. This is outside my scope without CJ approval.
4. **The installed resident model and its digest:** `ollama list` and `ollama show qwen3:8b`. These are read-only, but they contact the local service, so CJ should approve.
5. **K17-B delegation downgrade:** cannot be settled by reading alone. It needs a fixture test (writes) under build authorization; it is specified as N-test-like case WP-K17 in the roadmap.
6. **AppContainer/LPAC behavior for Python, DPAPI and Credential Manager on this host:** only the WP3 spike settles it.
7. **The tags of K7/v1.1.7:** `git ls-remote --tags origin` (a network read; not done).

## 6. Questions for CJ (genuine, consequential, not ratified items)

- **Q1 (material for the K17 fix):** D8 lets AITOOLS-content lanes use **Claude** (`parity :107`; `lanes.py:12,20`). Claude runs off-machine. A7 requires distinct project-scoped authority for "sending project material off-machine". Does a Claude call carrying AITOOLS content count as off-machine, and so need per-project authority? *My reading: yes. Without your answer I will not choose.*
- **Q2 (material for the roadmap; does not block the slice):** constraint 10 (`parity :577`) says the engine "never writes to T:". AC-13 lets JARVIS create new projects, and D54/D55 already permit an approved one-file write into existing projects (RESUME:222). Do JARVIS-created projects live on C: (data root) or under `T:\010_AITOOLS`, and is constraint 10 narrowed accordingly?
- **Q3 (low):** does making specialist local calls wait while the resident brain uses the GPU (ADR-053, AC-07) conflict with D34's "no concurrency limit"? *Proposed reading: priority queuing is not a cap.*

**Defaults taken without asking (CJ may override):**
- Fixture runs are authorized by per-Task exact approval, not a standing grant (D49 keeps "running code" ungrantable).
- AppContainer/LPAC is the primary isolation candidate.

---

**CJ answered Q1–Q3 and accepted both defaults on 2026-11-03. See Part II §7.**

Stages 3–4 were complete; CJ said continue.

---
---

# PART II: Stages 5–6 (Deliverables 6, 9 and 10)

## 7. Pre-continuation items

### 7.1 CJ rulings this session (ADOPTED ARCHITECTURE, CJ 2026-11-03; proposed D-entries, NOT WRITTEN)

The ratified document proposes D68–D76, and none of those IDs is used yet, so these continue at D77.

| Proposed | Ruling | Supersession annotation (proposed) |
|---|---|---|
| **D77** | A Claude call carrying AITOOLS content counts as **off-machine**. The `aitools_content` taint is **local-only** unless that project holds explicit project-scoped off-machine authority. | **D8 narrowed:** its "LOCAL or CLAUDE" allowance no longer covers AITOOLS-tainted content without project authority. D8's other lane classes are unchanged. |
| **D78** | JARVIS-created projects (AC-13) live on **C: under the guarded data root**. **Constraint 10 stands:** the engine never writes to T:. The existing D54/D55 exact-approval one-file write is the **only** exception. Moving projects to T: would be a separate future decision. | Clarifies AC-13 and ADR-100's "isolated projects". |
| **D79** | Priority queuing for the resident brain is **not a cap**, so it does not conflict with D34. | Clarifies D34 and ADR-053. |
| (detail of D73) | Fixture runs are authorized by per-Task exact approval. AppContainer/LPAC is the primary isolation candidate. | — |

**Effect on the provenance tally:** ADR-032, ADR-060 and ADR-053 return from A to resolved. Their historical A class stays on record.

### 7.2 OS check (CJ item 1), CONFIRMED, read-only

```
(Get-CimInstance Win32_OperatingSystem) | Select Caption, Version, BuildNumber
Caption : Microsoft Windows 11 Home    Version : 10.0.26300    BuildNumber : 26300    OperatingSystemSKU : 101
Registry: EditionID=Core, DisplayVersion=26H2, CurrentBuild=26300, UBR=9711, BuildLabEx=26100.1.amd64fre.ge_release.240331-1435
COMPUTERNAME = DRABSNARGS-PC
```

- **The host is Home, not Pro.** `T:\010_AITOOLS\00_SHARED\AITOOLS_SYSTEM.md:22` ("DRABSNARGS-PC … Windows 11 Pro") is **wrong for this host**. That file is outside this project, so it is recorded as a defect (K21) and not edited.
- **The "11-03 handoff" was not found.** No `HANDOFF*20261103*` file exists in JARVIS-ENGINE `50_HANDOFF`, and none was found in a depth-3 search of `T:\010_AITOOLS`. I could not check its Pro claim. CJ, please give its path.
- **Windows Sandbox / Hyper-V:** not available on Home. The Pro reassessment does not apply.
  - If the host is ever upgraded to Pro, Windows Sandbox would be a possible **outer** layer.
  - AppContainer/LPAC would still be the better **primary**:
    - it runs per process and starts in milliseconds;
    - it needs no admin to use;
    - several attempts can run at once (Windows Sandbox allows one instance);
    - Job Object limits and kill-on-close still apply;
    - its boundaries are exactly the R2–R5 properties we test.
  - Windows Sandbox would add a whole guest OS, a single instance, admin enablement, and harder outside-the-sandbox evidence.
- **Insider status: UNVERIFIED, flagged.**
  - `HKLM\SOFTWARE\Microsoft\WindowsSelfHost` exists with subkeys Account, Applicability, ClientState, UI and others. `Applicability\ContentType = Mainline` and `UI\Selection\UIContentType = Mainline`. These keys appear on devices that are, or once were, in the Windows Insider Program.
  - `BranchName`, `Ring` and `EnablePreviewBuilds` are empty, so current enrollment cannot be shown from the registry.
  - Build 26300 (26H2) is newer than my known release builds (26100 = 24H2, 26200 = 25H2). **HYPOTHESIS:** a preview-channel or very recent build.
  - **Settling check (CJ):** Settings → Windows Update → Windows Insider Program. It either shows a channel or offers to join.
  - **Design consequence, decided:** isolation proof is bound to the **exact OS build and UBR**. The Task approval's material state (C5) includes the OS build, and any OS update re-runs the I-test matrix before more model-written code runs.

### 7.3 Defect register additions (Deliverable 8 update)

| ID | Item | Status | Disposition |
|---|---|---|---|
| **K17-B** | A delegation result is tagged with the child's declared class, not the child run's actual taint (`agent_tools.py:311`; `agent_management.py:189-200`; `grants.py:108-112`). AITOOLS-derived text can reach a public parent, then free cloud or `fetch_public_url`. | **OPEN, latent, MEDIUM.** Currently **unreachable**: free cloud has no keys and cap 0 (`default_config.json:6-11`, D38). Installed-state check: §5 item 3. | **Must be fixed and released before free cloud is ever enabled.** Fixes are allowed under D66. Scheduled as roadmap **F-1** (§8.1). |
| K17-A | AITOOLS-tainted content can reach Claude when Claude is enabled (D8). | **OPEN, policy non-compliance with D77.** Exposure depends on installed Claude settings (UNVERIFIED). | Roadmap **F-2:** fail closed now (local only for `aitools_content`); the authority mechanism comes later. |
| K2 | `list_md` lists hard-linked `.md` files | **CONFIRMED (read), LOW** (Part I §1b) | Roadmap F-4 |
| K16 | No per-file read logging | CONFIRMED (read) | Roadmap F-3 |
| **K20** | OS build possibly Insider; isolation behavior could change between flights | UNVERIFIED | Isolation evidence bound to the OS build (§7.2) |
| **K21** | `00_SHARED/AITOOLS_SYSTEM.md:22` says Pro; the host is Home | **CONFIRMED** doc defect, LOW, outside this project | CJ or the AITOOLS-PROTOCOL owner corrects it |
| **K22** | The ratified baseline and package are gitignored (`70_LOGS/ARCH_PACKAGE_20261103/` shows `!!`) | CONFIRMED, LOW (provenance) | CJ decides whether to commit or archive them elsewhere |

---

## 8. Deliverable 6: dependency-ordered roadmap to full Milestone C

**Ground rules:**
- **No time estimates.**
- Phases are ordered by dependency. Items marked ∥ can run in parallel with their neighbours.
- **D66 freeze:** Phase F (fixes) is allowed under the freeze, if CJ confirms the fix rule in Q9-1. **Everything from Phase 2 on needs CJ to lift D66 or grant an explicit exception.**
- **Every** change that reaches the installed JARVIS is a new live release under ADR-113/114. See the §10.2 checklist.
- Milestone B capabilities are stepping stones. Nothing below lowers the Milestone C end state.

**Resource assumptions:**
- One PC, DRABSNARGS-PC, **Windows 11 Home**: no Hyper-V and no Windows Sandbox (CONFIRMED edition).
- GPU with 12 GB VRAM (CJ, D34, 2026-10-21; current hardware UNVERIFIED).
- Local Ollama with resident `qwen3:8b` (install current state UNVERIFIED).
- Claude through the CLI subscription with a daily cap (D38), and the $0 spend policy (D25 #4; see Q9-6).
- Full clean-copy and staged D4 suites take about 15 minutes each, so release suite time is about 30–45 minutes (`RELEASE_PLAN_20261102_maintenance.md:40,42,98-99`).
- Builder and auditor are different models: Claude and Codex alternate.
- Perception workloads (Work Mode) compete with the resident brain for the same GPU. That is a real constraint, handled by AC-07 tiers, never by quietly lowering the goal.

**Recovery pattern used in every phase (R-std):**
- Expand-only schema migrations, with the contract step a separate later release (ADR-116). Newer-schema refusal already exists (`db.py:433-440`).
- New capability ships behind a switch that defaults **off**.
- The previous qualified release stays the verified rollback target.
- Rollback runs only through a CJ-preapproved playbook (A2).
- Restored jobs come back paused and pending jobs need fresh review (existing behavior, RESUME:274). Uncertain effects are reconciled, never replayed.

### Phase F: fixes under the D66 freeze (∥ with Phase 1)

| WP | Change | Anchor | Acceptance evidence | Must land before |
|---|---|---|---|---|
| **F-1 K17-B** | Persist each run's taint set with its outputs. `job_result` tags the parent with the **union of the child run's taint** plus its declared class. Unknown means sensitive. | `agent_tools.py:311`; `agent_management.py:189-200`; `agents.py:764,793` | Fixture: a public parent and a public child, the child granted a fake AITOOLS-labelled folder. After `result`, the parent's call makes **zero** free-cloud attempts, and its `fetch_public_url` is refused without an exact URL. Covers checkpoint resume too. | **Any free-cloud enablement** (a hard gate in §10.2) |
| **F-2 K17-A / D77** | Add an `aitools_content` taint set by `read_folders` on the AITOOLS volume. The allowed kinds become `{local}` only (fail closed). The project-scoped off-machine authority comes later, in Phase 2 C5. | `agent_tools.py:112-115`; `lanes.py:20,80-82` | Claude is enabled with a fake runner and the agent read AITOOLS content: zero Claude attempts and refusal code `refused_class`. Non-AITOOLS sensitive reads still allow Claude (D8 otherwise unchanged). | Any Claude enablement for agents with AITOOLS read grants |
| **F-3 K16** | A `ReadEvent` row in the same transaction as `agent_tool_use`: canonical path, file ID, sha256, size, outcome. Refusals are logged too. | `grants.py:234-238`; `db.py:324` (expand-only) | Every read and every refusal in fixture tests produces exactly one ReadEvent, with the path and hash matching outside measurement. No content is logged. | A7 compliance claim |
| F-4 K2 | `list_md` skips `nlink≠1` | `project_guard.py:184-189` | The K2 fixture test (Part I §1b) | — |
| F-5 docs | K3 GUI README; K4 RESUME append with D68–D79 **after** CJ authorizes the doc write; K21 (outside project) | — | Read-back of the changed text | — |
| F-6 brain fail-closed (if Q9-1 classifies it as a fix) | Chat/root lane: no cross-kind fallback while the resident binding is absent (interim: forced local) | `chat.py:443`; `wrapper.py:170-185` | Auto mode, dead local model, Claude enabled: **zero** Claude attempts for Chat | — |

**Auditor checkpoint:** one different-model audit of F-1 to F-4 (and F-6), then the §10.2 release gates if they are to be installed. **Recovery:** R-std. Every fix only narrows behavior, so rollback to the prior qualified release restores the old behavior with known exposure; free cloud stays off meanwhile.

### Phase 1: release-state hygiene (∥ Phase F; operations, not features)

| WP | Item | Evidence | Owner |
|---|---|---|---|
| 1-1 | **Recovery playbook register (A2).** A CJ-controlled list of exact containment and rollback playbooks. | Each playbook has ID, trigger predicate, bounded steps, qualified target, preconditions, evidence and expiry (§10.3). It is reviewed by a different-model auditor and approved by CJ. | Builder drafts; CJ approves |
| 1-2 | K11 restore/rollback **drill on an isolated copy** | Drill log, restored DB integrity, manifest match | Builder, under authorization |
| 1-3 | K7: decide the fate of v1.1.7 under the new policy (full suites + different-model audit + CJ approval, or abandon) | §10.2 checklist | CJ |
| 1-4 | K9 backlog: at least one **different-model** audit of the currently installed candidate line | Audit report at the exact SHA | Auditor |
| 1-5 | K6 phone and device acceptance on real hardware | Physical test record | CJ + builder |
| 1-6 | Installed-state read (Claude/brain settings, model digest; §5 items 3–4) | Read-only report | CJ authorizes |

### Phase 2: core foundations (needs a D66 lift or exception)

| WP | Content | Depends | ∥ | Acceptance evidence |
|---|---|---|---|---|
| **2-A** | Durable store (C3), leases and fencing (C4), reconciliation (C7), consolidated grant evaluator (C5, including D77 project off-machine authority as a scoped grant type), Stop/revoke (C6) | F | — | State-machine and fence tests; N-01, N-02, N-03 and N-09 analogues on fakes; deny-wins matrix |
| **2-B** | **Resident brain role (C1):** binding, digest pin, no fallback, priority queue (D79), AC-03 outage mode, **gated evaluation harness** (ADR-029; fixed benchmark set, results recorded, CJ-only rebind) | F-6 | ∥ 2-A | T-B1 to T-B5; evaluation record format; GPU priority under load (fixture) |
| **2-C** | **P1=B scheduler change (D57 SUPERSEDED HISTORICAL RULE).** Today `agent_work.py:89` sets `observes_quiet = not priority`, and `agents.py:744-756,779` stops ordinary agent work during quiet hours. Change: quiet hours govern **notifications** only by default. A task's own explicit stop window reuses the existing per-item `spec['quiet']` (`availability.py:60`) as an opt-in **stop window**. Digest at 05:30, the 02:00 backup and mutes are unchanged. | — | ∥ 2-A | An authorized task runs at 01:00 under the default; its notices are held to the digest. A task with a stop window pauses at its safe step. Pause/kill stays immediate. Critical wake unchanged. |
| **2-D** | Evidence journal + CJ controls (C11; design §10.4) | 2-A | — | Each control has an end-to-end test; journal entries hash-chained |
| **2-E** | Confidence contract (ADR-023, A1): calibrated method or UNKNOWN, never an invented number. Below 64% or UNKNOWN triggers permitted research plus a mandatory CJ report. | 2-D | ∥ | A calibration set on fixtures shows reported confidence buckets match observed accuracy; UNKNOWN when calibration data is missing |

**Auditor checkpoint:** a different-model audit of 2-A to 2-C before Phase 3 starts.

### Phase 3: PEE vertical slice (Deliverable 7, unchanged)

Depends on 2-A and 2-D. It includes **Audit A** (isolation matrix re-executed) and **Audit B**. The isolation evidence is bound to the OS build (K20).

### Phase 4: trust foundations (needed before PEE broadens or Work Mode starts)

| WP | Content | Acceptance evidence |
|---|---|---|
| 4-A | **Independent safety supervisor** (ADR-040, AC-10): a separate supervised process that reads the ledger, resources and policy and can **observe, restrict, suspend or stop**. Its own outage triggers **restricted safety mode**: work that needs missing enforcement pauses. | Kill the supervisor: dependent work pauses and independently safe work continues; its stop works when the core is hung |
| 4-B | **Identity** (ADR-046/107): CJ session, device, agent, worker and service identities with scoped, expiring sessions. Attenuated delegation (ADR-047) enforced. | A delegated identity never exceeds its parent; expired sessions are refused |
| 4-C | **Tamper-evident ledger** (ADR-110): a hash chain over `action_log`, Effects and the journal, with offline buffering and explicit gaps | An altered or deleted row is detected by an independent verifier; gaps are shown |
| 4-D | **Credential broker** (ADR-057/106): scoped operations, never secrets to agents. The CJ-controlled root stays recoverable. | No secret in any agent-visible output (canary method) |
| 4-E | Worker trust tiers and compromised-worker isolation (ADR-056/108) | Graduated quarantine drill on a fixture worker |

**Auditor checkpoint:** a different-model audit, focused on security, before Phase 5 or Phase 9.

### Phase 5: execution broadening (D78)

- JARVIS-created projects on **C: data root only** (AC-13, D78), with quotas.
- Tool creation (ADR-100/101): source only inside isolated projects. A tool becomes a capability only as a new versioned release (canary, rollback, ADR-114).
- Existing AITOOLS projects: only reads (D54/A7) and the D54/D55 one-file write exception. **No T: writes.**

**Depends on:** 3 and 4. **Evidence:** the PEE slice tests repeated per project type; a tool-promotion dry run through the full §10.2 checklist.

### Phase 6: collaboration, goals and knowledge (∥ Phase 5 after Phase 4)

- Goal graph and attention workspaces (ADR-015/080), including project-local Chat.
- Evidence-based arbitration (ADR-051).
- Knowledge promotion (A4, ADR-049): privacy filter → independent verification → provenance. Applies to non-personal knowledge only; agent instructions and personal memory stay CJ-reviewed (D53).
- Source/time/confidence memory (ADR-083), consolidation and expiry (ADR-084), knowledge graph (ADR-085).

**Evidence:** a promotion test proving personal and secret items are never promoted, and a correction that propagates to dependent conclusions (ADR-050).

### Phase 7: holistic interface and cross-device (AC-04: B now, C as the goal)

- **B:** shared conversation and active objective across devices over the existing private HTTPS (prerequisites: K6 acceptance and 4-B device identity). Context-aware notices (AC-05).
- **C:** ambient presence and automatic handoff. This waits for Phase 9 sensing.

**Evidence:** physical two-device handoff test; a denied device is refused; remote approvals follow Q9-3.

### Phase 8: voice per ADR-120

The existing push-to-talk prototype is disabled (D63; wake word forced off at `voice.py:36`). Steps:
- Research local STT/TTS licenses and dependencies.
- Mic indicator.
- Routine requests within grants work by voice.
- Eligible reversible acts need a **fresh ephemeral exact-action challenge** inside an authenticated session.
- High-risk, destructive and release actions need the **trusted authenticated interface only**.
- Spoken secrets and challenges are excluded from archives; sanitized approval-audit metadata is kept.

**Depends on:** 4-B and 2-D. **Evidence:** a replayed audio challenge is refused; a voice-only release approval is refused; a mic-indicator test.

### Phase 9: Work Mode (ADR-089, ADR-118 to ADR-121; AC-06, AC-07, AC-08)

The internal order is mandatory:

1. **Resource tiers (AC-07):** Balanced / Work Focused / Work Mode Priority, plus CJ-requested stronger suspension and automatic pausing of optional work under approved limits. **The supervisor, ledger, authorization and audit are never paused.** Builds on 2-B priority queuing.
2. **Fail-closed masking (ADR-121)** comes **before** any capture is stored or shown to a model. If the masker is unhealthy or unverifiable, the affected source stops. An honest gap indicator is shown.
3. **Event-driven sensing** as the default foundation (ADR-089).
4. **Opt-in continuous awareness** inside Work Mode (ADR-118), with gap reporting. Third-party and consent boundaries apply (AC-06).
5. **Archive (ADR-119)** with the AC-08 end-of-session choice: full / summary-only / discard. Protected audit evidence follows its own retention.
6. Archive search with CJ-controlled retention and deletion.

**Evidence:**
- Planted sensitive-screen fixtures never reach storage or a model.
- A deliberately killed masker stops capture.
- Tier switching never pauses the supervisor.
- An end-of-mode discard is verified by an outside scan.
- Gap reporting is accurate under induced GPU contention.

**Resource risk:** perception models plus the resident brain on 12 GB VRAM. Mitigation through tiers and model choice, reported honestly.

### Phase 10: world model (ADR-094 to ADR-098)

- Evidence-linked device and object identity: provisional versus verified.
- Passive discovery, then separate trust admission and control.
- Hypotheses verified by simulation and low-risk tests.
- Calibration, quarantine and CJ correction.

**Depends on:** 9 and 6. **Evidence:** a misidentified device is quarantined; a CJ correction propagates.

### Phase 11: ongoing improvement and portfolio (protected gates)

- Evaluation-gated self-improvement (ADR-019/029/052).
- Strategy exploration (ADR-069/070).
- Business and product preparation (ADR-034/073); spending and commitments stay CJ-gated.
- Training remains deferred (ADR-031).

### Auditor checkpoints (summary)

| Checkpoint | Scope |
|---|---|
| End of F | Fixes |
| End of 2 | Foundations |
| Audit A | Isolation |
| Audit B | PEE slice |
| End of 4 | Security |
| Each later phase | Before its features are enabled |
| Every live release | §10.2 |

---

## 9. Deliverable 9: open questions for CJ

These are genuine, unresolved and consequential. Ratified items are not re-asked.

1. **D66 fix rule.** Proposed definition: *a "fix" only narrows behavior to remove a defect or comply with a ratified rule, and adds no user-facing capability.* Under that rule, F-1 (K17-B), F-2 (K17-A fail-closed), F-3 (K16 per-file logging), F-4 (K2) and F-6 (Chat no-fallback) qualify. Confirm the rule and the list?
2. **What lifts D66 for Phase 2?** Which Phase 1 items must close first: v1.1.7 decision, K6 phone acceptance, different-model audit backlog, recovery drill? Or name another trigger.
3. **The phone as a trusted interface.** After K6 acceptance and 4-B identity, may the authenticated phone session count as ADR-120's "trusted authenticated interface" for high-risk and release approvals? Or do those stay local-PC-only (the current D55 reading)?
4. **Work Mode default when CJ doesn't choose** at session end (AC-08). Proposed: raw content kept encrypted, unindexed and quarantined, and auto-discarded after N days unless CJ chooses. CJ sets the policy and N.
5. **Work Mode archive and backups.** Should the archive be included in the D30 nightly encrypted backups and the optional offsite/Drive copy, or excluded by default?
6. **Spend policy.** D25 #4 set "$0 until v1", and v1 has passed. Does $0 (subscription Claude only, free tiers only) remain the standing policy for the roadmap?
7. **Insider builds (K20).** If the host is on an Insider channel, every OS update re-runs the isolation proof before more fixture execution (decided). Does CJ want to stay on an Insider channel for this machine? This is operational, not architectural; answer only if it applies.

### 9.1 CJ answers, 2026-11-03

They were supplied as a "Recommend" table and are recorded as CJ's answers. If any row was advice rather than a decision, CJ corrects it. These are proposed D-entries, **NOT WRITTEN**.

| Q | Answer | Proposed D | Plan effect |
|---|---|---|---|
| 1 | Fix rule accepted; F-1 to F-4 are fixes under D66. **F-6 only after Phase 1 item 1-6 confirms the local model is on.** | D80 | Phase F: F-6 is gated on 1-6 |
| 2 | D66 lifts for Phase 2 only after **all four** close: the v1.1.7 decision (1-3), the different-model audit backlog (1-4), K6 phone acceptance (1-5), and the recovery drill (1-2). | D80 | Phase 2 entry gate = 1-2, 1-3, 1-4 and 1-5 closed, plus CJ's explicit lift |
| 3 | **No.** High-risk and release approvals stay on the local PC (D55). Revisit after 4-B identity. | D81 | Phase 7 and Phase 8: remote approvals limited to the existing allowlist; §10.4 controls stay local for high-risk |
| 4 | Accepted, with **N = 7 days**: raw content quarantined and encrypted, then auto-discarded unless CJ chooses otherwise. | D82 | Phase 9 step 5 acceptance: auto-discard on day 7, verified by an outside scan |
| 5 | Archive **excluded** from backups by default, especially from the offsite/Drive copy. Opt in per session. | D83 | Phase 9 archive and D30 backup scope; test: the default backup contains no archive bytes |
| 6 | **$0 stays the standing policy.** Any paid item needs CJ's explicit approval (ADR-035). | D84 | Resource assumptions unchanged; §10.2 adds "no new paid dependency without approval" |
| 7 | **CJ reports preview builds are already turned off** (2026-11-03). | — | K20 → **CJ-reported, not independently verified.** The leftover `WindowsSelfHost` keys are consistent with past enrollment. Turning previews off usually leaves the current build in place until the next public release, so build 26300 may still be a preview build. The OS-build binding of isolation evidence stays in force regardless. |

## 10. Deliverable 10: CJ signoff package

> **None of this is release, implementation, or deployment authorization.** Signing the baseline accepts plans. Each build needs its own scoped CJ authorization. Each live release needs §10.2 in full.

### 10.1 Architecture baseline signoff checklist

- [ ] Part I §1 findings accepted: the ADR provenance changes, K2, K17-A and K17-B, and "no D68+ exists".
- [ ] Rulings D77–D79 and the two defaults recorded as proposed D-entries, to be written to RESUME only under a separate authorized documentation pass (with D68–D76).
- [ ] Deliverable 5 contracts (C1–C11) accepted as the design baseline.
- [ ] Deliverable 7 PEE spec accepted, including R1–R9, the I/N tests, Audits A and B, and the OS-build binding.
- [ ] Deliverable 6 roadmap order accepted, including Phase F under D66 and P1=B as WP 2-C.
- [ ] Defect register (K1–K22) accepted, with owners.
- [ ] §9 questions answered or deferred, by name.
- [ ] Confirmed that the Session A stand-in file equals CJ's copy, or CJ supplies the original.

### 10.2 Release-policy checklist (every NEW live release, including local, canary or self-update; ADR-113/114, C1/C2, A8)

**Candidate identity:**
- [ ] Exact commit SHA, tag (immutable), package hash, manifest hash and service pins.
- [ ] Target: host, install path, current installed version and its manifest verified.
- [ ] Material state: schema from → to, configuration and switch changes, enabled integrations, OS build.

**Mandatory gates (any missing, failed or unverified gate blocks the release):**
- [ ] **Full clean-copy suite** at the exact SHA: total / passed / skipped / failed, with exit code and log path.
- [ ] **Staged D4 suite** at the exact SHA, with the same reporting.
- [ ] **Every skip** explained by the auditor as not applicable to this host; no applicable protected test skipped.
- [ ] Security, privilege, isolation, migration (expand/contract stage named), backup/restore, rollback and compatibility gates, each with evidence.
- [ ] **Free-cloud enablement guard:** if the release enables or could enable free cloud, F-1 (K17-B) is in the candidate and its test passed.
- [ ] **Claude and AITOOLS guard:** if Claude can serve agents with AITOOLS grants, F-2 is in the candidate.

**Independent audit:**
- [ ] A **different-model** auditor's READY at the exact SHA, with independently re-executed tests.
- [ ] Every finding fixed and rechecked at the final SHA.
- [ ] Same-model reviews labelled **supplemental only**.

**Risk and recovery:**
- [ ] Plain-English risk statement.
- [ ] Rollback target is an **already-qualified** version, and its availability is verified.
- [ ] Applicable **preapproved playbook IDs** named.
- [ ] Pre-upgrade backup verified.

**CJ approval:**
- [ ] Bound to the candidate hashes, target, material state, evidence bundle hash and recovery plan.
- [ ] Given **immediately before** the release; it expires.
- [ ] **Any material change voids it.** Autonomous preparation is never approval.

**Post-release:**
- [ ] Installed manifest, pins, DB integrity and health verified.
- [ ] Effects reconciled.
- [ ] Journal entry written.
- [ ] Failure leads to the preapproved rollback playbook only.

### 10.3 Emergency recovery: preapproved playbooks (separate from releases)

**Each playbook entry holds:**
- ID and version;
- **trigger predicate** (observable conditions);
- **allowed target**, only an already-qualified known-good version or a containment action;
- **exact bounded steps** (script, pinned hash);
- state preconditions;
- forbidden actions (no new code, no skipped checks, no irreversible change);
- evidence to capture;
- rollback-of-rollback;
- expiry and review date;
- CJ approval record;
- a different-model review.

**Execution:**
- Only if the predicate matches.
- Logged in the journal.
- Effects reconciled.
- A post-run report goes to CJ.

**Never** usable to ship a new version.

**Initial candidates for CJ to approve:**
- P-01: global pause/kill.
- P-02: stop and disable a single service.
- P-03: roll back to the previous qualified tag (existing matched rollback).
- P-04: restore the latest verified encrypted backup, on CJ-run start only.
- P-05: disable private access listener.
- P-06: revoke all agent grants.

### 10.4 Progress and evidence journal, plus CJ controls

**Journal entry** (append-only, hash-chained interim to ADR-110):

```
entry_id, prev_hash, ts, subject (task/attempt/effect/release/grant/agent),
actor (CJ / core / agent / worker identity), plain_summary (D19 style: what happened, what it means),
before → after state, evidence refs (artifact ids + sha256), limitations/uncertainty (confidence or UNKNOWN),
authority ref (grant/approval id), next step & owner
```

- Engineering changes get before/after notes and a change-journal entry linked to commits.
- Readable in Holosphere and exportable (Markdown/JSON) with hashes, so an outside party can verify the chain.

**CJ controls.** Every control:
- is code-enforced;
- writes a journal entry;
- works with **no model available**;
- works from the trusted local interface (remote per Q9-3).

| Control | Effect contract |
|---|---|
| Inspect / export | Read-only; the export includes the chain hashes |
| Annotate / correct | An append-only correction entry links to the target. Dependent conclusions are flagged for recheck (ADR-050). Evidence is never erased. |
| Reject | Task → `rejected`. Pending Effects are cancelled. Approvals are voided. |
| Pause / Stop | C6 order: block new effects → kill the sandbox tree → fence → reconcile |
| Revoke | Grant, approval or project authority revoked; same C6 path; future admissions denied |
| Change priority or approach | Creates a new Task version and **voids the old approval** (material change). In-flight attempts are fenced. |
| Deny new grants | Pending grant proposals are refused and logged |
| Request recovery or rollback | Only through a §10.3 playbook ID, or a new §10.2 release |

---

## 11. Files read in Part II

- OS: WMI `Win32_OperatingSystem`, `Win32_ComputerSystem`; registry `HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion` and `…\WindowsSelfHost` (read-only).
- `T:\010_AITOOLS\00_SHARED\AITOOLS_SYSTEM.md` (grep, line 22).
- `20_SRC/jarvis_engine/availability.py:40-89`; grep of `agent_work.py` and `agents.py` for quiet handling.
- Searches for the 11-03 handoff: not found.

## 12. Not verified in Part II, and the exact check

1. **Insider enrollment:** CJ opens Settings → Windows Update → Windows Insider Program.
2. **The 11-03 handoff's Pro claim:** CJ supplies the path, then it is read.
3. **Current VRAM and resident model footprint:** `nvidia-smi` and `ollama ps` (read-only, local; CJ approves).
4. **Phase 9 feasibility on 12 GB with qwen3:8b resident:** HYPOTHESIS until a gated benchmark (authorized) is run.
5. Everything in Part I §5 still stands.

## 13. Questions for CJ

CJ answered Q1–6 (§9.1), and Q7 is CJ-reported (preview builds off).

**Closed 2026-11-03 (CJ):**
- **11-03 handoff:** `JARVIS_HANDOFF_20261103.md` lives in CJ's Claude.ai project knowledge, not on T: or in the repo. Its "Windows 11 Pro" line was copied from `AITOOLS_SYSTEM.md`, so K21 covers it. Nothing else to read.
- **Session A record:** the plan file `pasted-content-id-d36c-tool-claude-typed-chipmunk.md` (SHA-256 `4D8301ACAA32189BD70FB2763B850B1692BF7C5CCFDBC8B61A0941675D5E6E8D`) **is** the authoritative Session A record. There is no separate SESSION_A copy.
  - CJ is copying it to `70_LOGS\ARCH_PACKAGE_20261103\SESSION_A_PLAN_20261103.md`. At session end the copy was **not present yet**, so it is unverified.
  - Settling check: `Get-FileHash -Algorithm SHA256` on that copy must equal the hash above.

**Session over. Planning only; no repo change was made.**

**Stages 5–6 complete. Deliverables 5, 6, 7, 9 and 10 are delivered; the Deliverable 8 additions are in §7.3. No repo file was changed.**
