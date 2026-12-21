# OpenJarvis parity map and recorded decisions (JARVIS-ENGINE) - 2026-10-18

**Current-status clarification, 2026-10-30:** [RESUME](../RESUME.md) is the single current decision list, including supersessions, open approvals and deferred choices. This map preserves the dated decision record and historical implementation snapshots; "PLANNING", "not built", old provider orders/counts and section 6 statuses below describe their original rounds, not today. D34 replaces D16; D38 updates routing and the Claude cap; D45-D49 replace the earlier views and agent limits. D35/D36 provenance is the [2026-10-26 on-track handoff](../50_HANDOFF/HANDOFF_20261026_a106-ontrack.md). D50 is recorded in the [A109C handoff](../50_HANDOFF/HANDOFF_20261029_a109.md), but explicit CJ approval was not located: it remains uncertain in RESUME, not newly approved here. Current A109E READY/release/test evidence is also in RESUME. Historical questions below must not be treated as an additional action list.

Author: Claude Code (Opus 5.5), builder, on machine `CJ`. Repo HEAD when written: `1fe5b17`.
Evidence labels: **CONFIRMED** = read in this repo's code or in the OpenJarvis docs (source given). **UNVERIFIED** = not checked, or the docs read do not confirm it. **HYPOTHESIS** = my inference.

---

## 1. Purpose and status

**STAGE: PLANNING.** The decisions in section 2 were approved by CJ on 2026-10-18 (D1-D16; D17, the GUI alpha exception, D18, the agent hierarchy, D19, plain-English first, and D20, plain-English dropdowns and the Needs-you inbox, were added later the same day; D21, standing grants vs per-action approval, and D22, build cadence, were added after the combined audit; D23, network view style and self-repair limits, and D24, the C1-C8 ruling, were added with the Step 1 fix pass; D25, Step 2 operating choices, and D26, GUI v0.2, were approved on 2026-10-19; D27, the storage threat model, and D28, a one-time gate waiver for Step 3, were approved later on 2026-10-19). The build order is now D22's five steps, each gated as D24 says; the earlier proposal in section 4 is kept for reference only. Nothing here is approved for implementation beyond what the decisions say.

**What is built (L1).** Only the GUI alpha (D17) is built: `20_SRC/jarvis_gui/`, with its plain-English layer (D19, row N18), the D20 dropdowns, Needs-you inbox and turn rule (rows N19-N21, Step 1 of D22), and its one Open in terminal launcher. It is dev-run only, not deployable, and **satisfies no phase gate**. **Update 2026-10-19:** GUI v0.2 (D26) is built on it, and the Step 2 engine side is built and tested with fakes, all switched off (`20_SRC/jarvis_engine/`: data-root guard, config and $0 spend policy, lanes with inherited data class, caps, pause switch, call log, key store, provider wrapper; handoff `50_HANDOFF/HANDOFF_20261019_step1-close-gui-v02-step2.md`). The legacy code now lives in `20_SRC/` and `30_SCRIPTS/` (move commit `1661201`). Step 2 is not done until Codex audits it. Everything else in this document is plan.

This document does two things:
1. Records CJ's decisions D1-D28 so later sessions and audits do not re-argue them.
2. Maps each OpenJarvis component onto this engine: what it does, what exists here today, and whether we keep, adapt, drop or add it.

**Recorded as decisions (CJ, 2026-10-18):**
- **OpenJarvis is the outline, not the codebase.** JARVIS-ENGINE follows its component structure closely. The code is CJ's own, built through AITOOLS (Claude Code builds, Codex audits).
- **Prefer reimplementation over copying.** Any OpenJarvis code that is copied must keep its Apache 2.0 `LICENSE` and `NOTICE`, plus an attribution comment in the file that contains it. OpenJarvis's license is Apache-2.0 (CONFIRMED, S1).

**Phase 0 status is unchanged by this document.** The second Phase 0 re-audit (`60_AUDIT/AUDIT_20261017_phase0-reaudit2.md`, verdict NEEDS CORRECTIONS) still has F1/U4 (MEDIUM: the U4 block does not check each command's exit code) and P1 (LOW: WAL probe provenance) open. This session did not touch them. **Update 2026-10-18 (later):** both were fixed in the Phase 0 doc (`0c9f794` U4 fail-fast, `0fba3a0` P1 provenance) and await the combined Codex audit. **Update 2026-10-18 (combined audit, `8d8a8bc`):** Phase 0 is **closed**. F1-F10 and P1 are FIXED as documentation findings (not proof that the proposed engine, deploy or recovery works). The audit's new findings M1-M4 and L1 concern the GUI and this map; they are addressed in Step 1 (D22).

### 1.1 Sources read (all on 2026-10-18)

| Id | Source | Notes |
|---|---|---|
| R1 | `RESUME.md`, `50_HANDOFF/HANDOFF_20261017_phase0-reaudit-fixes.md`, `60_AUDIT/AUDIT_20261017_phase0-reaudit2.md`, `10_DOCS/PHASE0_GROUND_TRUTH_20261017.md` | In this repo |
| R2 | `T:\010_AITOOLS\AITOOLS-PROTOCOL\10_DOCS\Jarvis Unified Architecture.md` (baseline, "JUA") | Read-only, as authorized by CJ. The first path worked. The fallback path `T:\010_AITOOLS\JARVIS\10_DOCS\...` does not exist (`Test-Path` -> `False`), although RESUME and the Phase 0 doc still cite it |
| R3 | `main.py`, `core/config.py`, `core/memory.py`, `core/router.py`, `core/io/input.py`, `core/io/output.py`, `skills/base.py`, `skills/__init__.py`, `skills/tracker/skill.py`, `scripts/*.py` (headers), `requirements.txt`, `.env.example` | Read only, not run |
| S1 | https://github.com/open-jarvis/OpenJarvis (README) and https://raw.githubusercontent.com/open-jarvis/OpenJarvis/main/README.md | |
| S2 | https://open-jarvis.github.io/OpenJarvis/ (home and navigation) | |
| S3 | https://open-jarvis.github.io/OpenJarvis/getting-started/installation/ | |
| S4 | https://open-jarvis.github.io/OpenJarvis/getting-started/install/ | |
| S5 | https://open-jarvis.github.io/OpenJarvis/getting-started/windows-native/ | |
| S6 | https://open-jarvis.github.io/OpenJarvis/getting-started/configuration/ | Only the first 100k characters were read |
| S7 | https://open-jarvis.github.io/OpenJarvis/architecture/overview/ | |
| S8 | https://open-jarvis.github.io/OpenJarvis/architecture/agents/ | |
| S9 | https://open-jarvis.github.io/OpenJarvis/architecture/engine/ | |
| S10 | https://open-jarvis.github.io/OpenJarvis/architecture/memory/ | |
| S11 | https://open-jarvis.github.io/OpenJarvis/architecture/learning/ | |
| S12 | https://open-jarvis.github.io/OpenJarvis/user-guide/agents/ | Only the first 100k characters were read |
| S13 | https://open-jarvis.github.io/OpenJarvis/user-guide/skills/ | |
| S14 | https://open-jarvis.github.io/OpenJarvis/user-guide/cli/ | |
| S15 | https://open-jarvis.github.io/OpenJarvis/user-guide/telemetry/ | |
| S16 | https://open-jarvis.github.io/OpenJarvis/user-guide/scheduler/ | |
| S17 | https://open-jarvis.github.io/OpenJarvis/user-guide/channels-and-connectors/ | |
| S18 | https://open-jarvis.github.io/OpenJarvis/user-guide/security/ | |
| S19 | https://open-jarvis.github.io/OpenJarvis/user-guide/morning-digest/ | |
| S20 | https://open-jarvis.github.io/OpenJarvis/user-guide/deep-research/ | |
| S21 | https://open-jarvis.github.io/OpenJarvis/user-guide/evaluations/ | Only the first 100k characters were read |
| S22 | https://open-jarvis.github.io/OpenJarvis/deployment/docker/ | |

**Method limits.** OpenJarvis was read only through a web-fetch tool. Nothing was cloned, installed or downloaded to T:. The tool returns a model-made rendering of each page, not the raw HTML, so short quotes below come from that rendering. Three long pages (S6, S12, S21) were read only up to 100k characters. Where a feature appears nowhere in the pages read, it is labelled UNVERIFIED, not "absent".

---

## 2. Recorded decisions

D1-D24 were approved by CJ on 2026-10-18 and D25-D28 on 2026-10-19; all are recorded here as decisions, not proposals. "Default" is the setting the decision fixes. Where the decision does not fix a value, the entry says so and gives a **proposed** default for CJ to confirm. Rationale is CJ's stated reason where the brief gives one; otherwise it is the builder's summary of why the decision fits the existing plan.

### D1 Routing: HYBRID
- **Decision.** Rules pick the lane and agent. A provider chain (D2) picks the model. Inside a lane, the model may run agentically, but it may only use that lane's tool allowlist.
- **Rationale.** Keeps "AI summarizes, rules decide" (JUA constraint 11) for *which* work happens, while letting a lane do multi-step work like OpenJarvis's `orchestrator` loop (S8). The tool allowlist bounds what the model can touch.
- **Supersedes.** JUA constraint 2 in part: "No LLM in the router" still holds for lane selection, but a model may now choose tools inside a lane. JUA "Don't borrow: the LLM router" in part (same split). JUA comparison row "Who decides the next step: Rules route; Claude reasons within the lane" (now any provider, not only Claude).
- **Default.** Lane selection is rules only. Agentic mode per lane: not fixed by the decision. Proposed default: OFF for each lane until that lane has a tool allowlist and a benchmark (D11), with a hard `max_turns` cap per lane (OpenJarvis's loop also stops at `max_turns`, S8).

### D2 Providers: multiple, in a configurable priority chain
- **Decision.** Local models (Ollama) plus cloud APIs with keys (free tiers, credits), in a configurable priority chain. Claude via `claude -p` on CJ's subscription is the **last** fallback. There is still no `ANTHROPIC_API_KEY`.
- **Rationale.** Cheap work goes to cheap or free models (JUA cost lever 5, AJ's priority chain), and Claude's shared subscription allowance (Phase 0 g.1) is spent last.
- **Supersedes.** JUA constraint 2 "no local LLM anywhere". JUA comparison row "Models: Claude only, no local LLM". JUA "Don't borrow: ... local-model dependence" in part: local models are allowed as one provider among several, not as a dependence. JUA constraint 5 is narrowed: `claude -p` stays the only Claude path, but it is no longer the only model path. Q6 (no `ANTHROPIC_API_KEY`) is **kept**.
- **Default.** Chain: Groq -> Cerebras -> OpenRouter (free models only) -> Claude (D25 #2). Every provider ships disabled with cap 0; Claude stays DISABLED with cap **0** until CJ enables it, so nothing can spend anything until CJ configures it. Local providers are disabled on DRABSNARGS-PC (D16).

### D3 Calls and retries: one provider-call wrapper; one attempt per provider
- **Decision.** Every model call goes through one provider-call wrapper, and every call is logged. The Claude lane keeps the `claude_call()` rules from Phase 0 h.1: daily cap, no automatic retry. Each provider gets **one attempt per request**, then the request moves down the chain. The chain has a configured maximum length. This is not retry-forever.
- **Rationale.** One choke point makes cost, logging and data rules (D8, D10) enforceable. Bounded fallback prevents runaway spending and loops.
- **Supersedes.** Nothing in JUA. Extends Phase 0 h.1 from Claude only to every provider; h.1 itself stays in force for the Claude lane.
- **Default.** One attempt per provider per request (fixed). Maximum chain length: **4** (D25 #2; was proposed 3); disabled entries count toward the length but are skipped and are not attempts; an overlong config is refused, never truncated. Claude daily cap: 0 until CJ sets it (h.1).

### D4 CodeAct (`native_openhands`) is DROPPED
- **Decision.** No code-generating, code-executing agent inside the engine. Code execution belongs to CJ's Claude Code headless execution lane.
- **Rationale.** Executing model-written code is the riskiest capability, and CJ already has a supervised path for it.
- **Supersedes.** Nothing. Consistent with the JUA comparison row "Execution: Claude Code, headless". **Constraint 10 still applies:** that execution lane must never target AITOOLS projects (Phase 0 c.2 X5; constraint 10, unchanged below).
- **Default.** Not built.

### D5 Skills: agentskills.io format; imports land in quarantine
- **Decision.** Skills follow the agentskills.io format. Skills can be imported, but they land in QUARANTINE: disabled, pinned to a source commit, with the source recorded. A skill is enabled only after CJ reviews it or Codex audits it. No bulk auto-enable.
- **Rationale.** Imported skills are third-party instructions and possibly scripts. OpenJarvis's documented defaults are `enabled = true`, `active = "*"` and `auto_update = true` ("pull latest on sync"), with no documented pinning (CONFIRMED, S13). Those defaults are the opposite of what this decision requires.
- **Supersedes.** Nothing in JUA. JUA constraint 1 (core and skills separate) still applies.
- **Default.** Imported = disabled, pinned, source recorded. No auto-sync or auto-update.

### D6 Memory import: staging, secret scan, CJ approval
- **Decision.** Imported memory lands in a staging area, tagged with its source, and gets a secret scan. It merges into live memory only after CJ approves it.
- **Rationale.** Exports from other assistants can carry secrets and wrong facts. Staging keeps live memory clean (JUA constraint 3).
- **Supersedes.** Nothing.
- **Default.** Nothing merges without CJ's approval.

### D7 Skill optimization and training: switch, default OFF
- **Decision.** On/off switch, default **OFF**, with its own budget. It runs on local or free providers only and never uses the Claude cap. Every run is versioned and can be rolled back.
- **Rationale.** JUA defines "train" as adjusting instructions, prompts, settings and skills, not model weights. Optimization is optional and must not eat the shared Claude allowance.
- **Supersedes.** Nothing. It specifies JUA Phase 5 "train". OpenJarvis's own default is also off (`auto_optimize = false`, S13).
- **Default.** OFF. Budget: not fixed by the decision; proposed **0** until CJ sets it. While D16 is in force and no free-tier provider is configured, it has nowhere to run (HYPOTHESIS, follows from D7 + D16).

### D8 Data rule per lane
- **Decision.** Each lane gets a data class. Lanes that touch AITOOLS files, work data, or personal memory run on LOCAL or CLAUDE only. Free cloud tiers get only lanes explicitly marked safe for them.
- **Rationale.** Free tiers may use submitted data under their own terms (open question 6.3). The wrapper (D3) enforces the class on every call.
- **Supersedes.** Nothing. It narrows JUA cost lever 5 ("send grunt work to a cheaper model by lane").
- **Default.** Every lane is not free-tier-safe unless CJ marks it safe.

### D9 Keys: Windows Credential Manager
- **Decision.** Keys may be entered in a GUI field, but they are stored in Windows Credential Manager. Never in SQLite, plaintext config, logs or git.
- **Rationale.** Lets CJ manage keys from the GUI (AJ's pattern) without plaintext copies.
- **Supersedes.** JUA constraint 6 "API keys come from environment variables only". JUA comparison row "Keys: Environment variables only" and JUA "Don't borrow: ... keys stored by the GUI" in part (GUI entry is now allowed; the GUI still does not store them). JUA prospecting rule "its own keys from the environment". In this repo: the Phase 0 doc's Q8 default (SMTP password in `C:\Jarvis\jarvis.env`) and the f.2 description of `jarvis.env` as holding secrets. Those Phase 0 texts are not edited here; they are listed in section 5.
- **Default.** Credential Manager only. Code may record presence flags, never values (as Phase 0 f.4 already requires for `ANTHROPIC_API_KEY`).

### D10 Per-call trace log
- **Decision.** Every call logs provider, model, lane, latency, tokens, cost and pass/fail. The GUI shows it. The router can demote providers that keep failing.
- **Rationale.** Without per-call data, cost and provider quality are guesses. Demotion keeps a flaky free tier from slowing every request.
- **Supersedes.** Nothing. Generalizes Phase 0 h.1's `claude_calls` table to all providers; h.1's rule "never the prompt or response text" is kept.
- **Default.** Always on. Demotion thresholds: not fixed by the decision (open question 6.10).

### D11 Lane benchmarks
- **Decision.** Each lane has a small test set, so changing a lane's provider is measured. Benchmark results become part of the qualified-release gate.
- **Rationale.** A provider swap must not silently degrade a lane.
- **Supersedes.** Nothing. Extends Phase 0 f.3 release qualification.
- **Default.** A lane's provider change is not released without its benchmark result.

### D12 Presets, doctor, read-only connectors, voice later
- **Decision.** Presets (config profiles such as home / 24-7 / offline-only), a `doctor` health command, read-only-scope OAuth connectors (Gmail, Calendar) for the digest, and voice in/out as a later lane.
- **Rationale.** Mirrors useful OpenJarvis features (S1, S19) while keeping connectors read-only.
- **Supersedes.** Nothing. Voice stays at JUA Phase 6.
- **Default.** Active preset: not fixed; proposed `home`. Connectors: none connected until CJ connects one. Voice: not built.

### D13 Alerting with escalation
- **Decision.**
  - INFO: digest only.
  - WARN: email.
  - CRITICAL: push notification (ntfy or Pushover) plus a text.
  - CRITICAL not acknowledged after N minutes: a voice call (Twilio) that reads the alert aloud.
  - Twilio (texts and calls) has its own on/off switch, because it is the only part that costs money.
  - Carrier email-to-text gateways are not used.
  - Each alert contains: what broke, when, what Jarvis already tried, CJ's one action, and a log link. Alerts are template-first, so they still send when every model provider is down. An AI summary is added only if a provider is available.
  - Rules: dedupe and rate limit; acknowledging from the phone stops escalation; quiet hours with a critical override; a "live production" mode that holds non-critical alerts.
- **Rationale.** Email alone (JUA Phase 1) misses urgent failures. Template-first means alerting never depends on a model.
- **Supersedes.** Nothing. Extends JUA Phase 1 "email alerts" and Phase 0 h step 1.6 (SMTP, 1 mail per event key per 15 min).
- **Default.** Twilio switch: not fixed; proposed **OFF** until CJ enables it (it costs money). With Twilio off, CRITICAL is push only (HYPOTHESIS: follows from the switch). N minutes and quiet hours: open questions 6.6 and 6.7. Live production mode: proposed off.
- **Approval (D21).** Alerts to CJ's **own** configured channels are standing grant (b): no per-action prompt. Anything that reaches another person needs per-action approval. The kill switch stops these alerts while paused (D21).

### D14 Dead-man's switch: REQUIRED
- **Decision.** Jarvis pings an external watchdog (for example Healthchecks.io). If the pings stop, the external service alerts CJ.
- **Rationale.** It covers the PC dying, which Jarvis cannot report on itself.
- **Supersedes.** Nothing.
- **Default.** Required. Ping interval and grace period: not fixed (open question 6.12).
- **Approval and health (D21).** Heartbeats to the configured service are standing grant (a). A heartbeat is sent only when the core loop, the DB check and the alert path are healthy; a failing self-check stops it. While paused (D15), heartbeats continue and report "PAUSED".

### D15 Kill switch, action log, backups, approval queue
- **Decision.** A global pause / kill switch (from the GUI and from the phone). An action log separate from the call log. A nightly encrypted DB backup to a second location on C: plus offsite, **never T:**. A phone approval queue for outbound actions.
- **Rationale.** CJ must be able to stop everything from anywhere, see what Jarvis *did* (not only what it asked models), recover the DB, and approve anything that leaves the machine.
- **Supersedes.** Nothing. Extends JUA's prospecting approval queue to every outbound action. Extends Phase 0 f.3/f.5 backups (pre-deploy and pre-migration, on C:) with a nightly encrypted copy and an offsite copy.
- **Default.** Outbound actions need approval. Backup: nightly. Offsite target and encryption key custody: open questions 6.13 and 6.14.
- **Scope of approval and pause (D21).** D21 lists the only three standing grants (heartbeats, alerts to CJ's own channels, in-lane model calls under the cap); every other outbound or side-effecting action goes through this approval queue. The kill switch is durable across restarts, blocks auto-restart, and stops grants (b) and (c).

### D16 Hardware safety: no local models on DRABSNARGS-PC for now
- **Decision.** Local models do NOT run on DRABSNARGS-PC until the source of the burning smell is found and resolved. Until then, use cloud and Claude lanes or another machine.
- **Rationale.** Physical safety of the host.
- **Supersedes.** Nothing. It limits D2 on this host.
- **Default.** Local providers disabled on DRABSNARGS-PC. Whether "local models" includes local speech models (faster-whisper STT, Piper TTS in `scripts/`) is open question 6.4.

### D17 GUI alpha: a recorded exception to the phase gates
- **Decision.** "GUI alpha built ahead of phase gates by CJ's decision 2026-10-18. Read-only, stdlib-only, localhost-only, dev-run from the repo, NOT deployable and NOT a qualified release. It does not satisfy any phase gate."
- **Rationale.** CJ wants to see real AITOOLS state on a node canvas now. The alpha only reads, so it cannot violate constraint 10.
- **Supersedes.** Nothing. It is an exception to the build order (section 4, step 5) and to JUA's phase order (Phase 2 GUI after Phase 1). The JUA Phase 2 gate ("plugging in the drive lights its node") and every other gate stay open.
- **Update (CJ, 2026-10-18, later the same day).** "Read-only except one launcher: Open in terminal spawns an empty shell at the project folder and runs nothing in it." This is constraint 10's "empty terminal on your click" allowance: the shell opens only when CJ clicks, Jarvis types nothing into it, and the folder comes only from the server's own project list. The endpoint's guards (per-start token, loopback Host and Origin, label and direct-child re-check, rate limit) are in `20_SRC/jarvis_gui/README.md`.
- **Replaced in part by D37 (CJ, 2026-10-27):** the dashboard is no longer dev-run only; it is deployed with the release as a supervised service. Everything else in D17 (read-only toward T:, the one terminal launcher, localhost only) stands.
- **Default.** Not deployed; run by hand with `30_SCRIPTS/run-gui-alpha.ps1`. Code: `20_SRC/jarvis_gui/` (README there). Tests: `40_TESTS/test_gui_collect.py`, `40_TESTS/test_gui_terminal.py`, `40_TESTS/test_gui_plain.py`, `40_TESTS/test_gui_live.py` (live part opt-in with `JARVIS_GUI_LIVE=1`). Handoffs: `50_HANDOFF/HANDOFF_20261018_gui-alpha.md`, `50_HANDOFF/HANDOFF_20261018_gui-terminal-plain.md`.

### D18 Agent hierarchy (supervision tree)
- **Decision (CJ, 2026-10-18).**
  - Jarvis is the root, "the brain".
  - Manager agents report to Jarvis; workers report to their manager. Example: Jarvis -> Website Prospecting manager -> Finder + Sample-maker. Jarvis makes sure the manager keeps its workers working.
  - Each layer watches the layer below: health, restarts, alerts (D13).
  - Training is a per-agent switch with a per-agent budget (extends D7).
  - Every agent has its own call cap and uses the D3 chain, so managers can't multiply calls without limit.
  - AITOOLS attaches to Jarvis by a WATCH edge, never a control edge (constraint 10), and is drawn visually distinct.
  - Views: Board (current, the DEFAULT); Network view (2D tree with Jarvis at center), planned; 3D "neural network" view, optional and later. 3D needs a vendored 3D library, which needs its own decision. (Network view style refined by D23.)
  - AJ's build (based on OpenJarvis) is a reference, not a spec.
- **Rationale.** CJ's model of how Jarvis runs services: a tree of supervisors, each responsible for the layer below, with costs capped per agent.
- **Supersedes.** Nothing. It shapes N2 (supervised services, constraint 8) into a tree and extends D7 (per agent) and D3 (per-agent caps on the same chain).
- **Inheritance (D21).** Every agent inherits its parent's data class, budget ceiling, pause state and filesystem limits, and can only narrow them. Builder's reading of "inherit the budget ceiling": a child's own call cap counts against its parent's ceiling and never adds to it (audit: "Retain the global Claude cap across all agents; do not reset it per child or request").
- **Default.** Board view stays the default GUI view. Per-agent training: OFF with budget 0 (D7's default, applied per agent). Per-agent call cap: not fixed by the decision; proposed **0** until CJ sets it, so a new agent spends nothing (HYPOTHESIS: follows D2's cap-0 default). Network view: planned, not built. 3D view: not built; no 3D library is vendored.

### D19 Plain-English first
- **Decision (CJ, 2026-10-18).** "Plain-English first. Every GUI surface leads with a human summary. Raw data lives under Details. Template-first now; an AI rewrite lane comes later, on local or Claude only per D8. A RESUME 'PLAIN SUMMARY:' field, written by the agents, takes priority when present. Adding that field to the AITOOLS templates is owned by the AITOOLS-PROTOCOL project."
- **Rationale.** CJ reviewed the GUI alpha: the text read like raw data he had to decode. He wants it to say what happened, like a person would.
- **Supersedes.** Nothing. It applies to D17's GUI and to every later GUI surface (step 5).
- **Extended by D25 #11 (2026-10-19):** summaries say what happened and what it means, outcome first, in 1-2 sentences, never how the system works inside; rule 11's jargon words (commits, blobs, parsing, SHA, schema, and the like) join the forbidden list for generated text.
- **Default.** Templates in `20_SRC/jarvis_gui/plain.py`, no model calls. Generated text never uses: STATUS.json, stale, derived, staging, porcelain, HEAD, ref, tracking, verdict, parse, unparsed (plus rule 11's words, D26). The AI rewrite lane is not built. The `PLAIN SUMMARY:` field in the AITOOLS templates is not added here (owner: AITOOLS-PROTOCOL); JARVIS-ENGINE's own RESUME carries the first example.

### D20 Plain-English dropdowns and Needs-you inbox
- **Decision (CJ, 2026-10-18).**
  - Each project in the GUI gets three expandable sections:
    - "What happened": the existing summary (D19).
    - "Decisions made": in plain words, each linked to its source doc.
    - "What it needs from you": every open question or decision waiting on CJ.
  - A "Needs you" inbox at the top of the GUI collects every "needs from CJ" item across all projects.
  - Sources, in priority order:
    1. RESUME fields `PLAIN SUMMARY:`, `DECISIONS (plain):` and `NEEDS FROM CJ:`, written by the agents. Adding these to the shared templates is owned by the AITOOLS-PROTOCOL project.
    2. Fallback: the existing "Needs CJ decision" sections in handoffs, labeled "from the handoff".
    3. Later: an AI rewrite lane (local or Claude only, per D8).
  - Whose turn: when RESUME is newer than the newest handoff and audit, RESUME's "next action and owner" wins over file-order derivation. This fixes the known TECH-RESOURCES gap. ("Newer" is defined in Default #1 below, revised after audit M4.)
  - Build: in the round after the combined Codex audit, which is Step 1 of D22.
- **Rationale.** Builder's summary (the decision gives no reason): D19 made each project say what happened, but CJ still has to open each project to find what is waiting on him. The turn rule fixes a known wrong reading: the GUI alpha shows TECH-RESOURCES as "waiting for Codex" although its RESUME says it waits on CJ's answers (`50_HANDOFF/HANDOFF_20261018_gui-terminal-plain.md`, Known limits).
- **Supersedes.** Nothing. Extends D19 (adds two sections and the inbox) and the GUI alpha's whose-turn rule (D17). The alpha decides the turn from the order of the newest handoff and audit, or from a fresh STATUS.json (`50_HANDOFF/HANDOFF_20261018_gui-alpha.md`, choices 1-2). It parses RESUME's next action and shows it under Details, but does not use it for the turn (CONFIRMED by reading `20_SRC/jarvis_gui/collect.py:76` and `20_SRC/jarvis_gui/README.md:105`).
- **Default.** Built in Step 1 of D22: turn rule `da03b67`, parser `41c7968`, dropdowns and inbox `f53d5e6`, tests `cf489b3` (handoff `50_HANDOFF/HANDOFF_20261018_step1-fixes-d20.md`). The "Needs you" inbox is separate from the D15 approval queue (N7): the inbox lists questions and decisions, and the queue holds outbound actions. Three details, all **APPROVED by CJ, 2026-10-18** (#1 as revised after audit M4, which rejected the first proposal):
  1. **Newer = the commit time of the last commit that CHANGED each document's content.** Handoff and audit: `git log -1 --format=%ct -- <file>`. RESUME: the last commit that changed its next-action/owner field (the real field name `NEXT SINGLE ACTION AND OWNER`, or `NEXT SINGLE ACTION`, any case, bold allowed). Precedence: (1) a fresh STATUS.json wins; (2) otherwise RESUME's owner wins only if its owner-field commit is **strictly** newer than both the newest handoff's and the newest audit's last-change commits; (3) an equal time is decided by the **tie rule** below; (4) otherwise file-order derivation. Uncommitted edits never count; they only raise the existing uncommitted-changes alert. This holds for the audit too: a committed audit's verdict is read from its committed blob, not the working file (audit S1, Step 1 fix pass); a never-committed audit keeps the labelled file-time policy. If the owner can't be read, #2 applies.
     - **Tie rule: APPROVED by CJ, 2026-10-18** (it applies after a fresh STATUS.json, which wins first). RESUME's owner wins an equal-time tie **only** when the RESUME owner-change commit SHA **equals** the selected newest handoff's last-change SHA (one session snapshot). If the newest audit also changed in that same commit, RESUME still wins. Different commits with an equal `%ct`: "Turn unclear" if they disagree, the shared owner if they agree; an audit tied at that second in another commit is such a different-commit tie and is never swept into the same-commit exception. A commit that changes only other RESUME fields never elevates an unchanged owner (the owner-change SHA stays the commit that last changed the field). Limits: squash, amend, rebase or import can merge or re-time commits and so change what counts as one commit. Built in the Step 1 fix pass (`6ae17f8`; tests `40_TESTS/test_gui_fixpass.py`).
     - **Owner reading (audit S2, Step 1 fix pass).** Relative indentation is kept through parsing; only top-level items (an unindented line or bullet, with its wrapped lines) name the owner, and an explicit "Owner: X" counts only on a top-level item. The field history compares (nesting level, words) per item, so a nesting-only change is a change and re-wrapping is not. Several top-level owners, or an owner Jarvis does not know, fall back to file order with the reason in Details.
     - **Builder's implementation notes (for CJ to confirm; see the Step 1 handoff):** (a) the RESUME change is found by comparing the parsed field value commit by commit in the committed text, not with `git log -G`, because `-G` sees only the label line and misses owners written as bullets under an empty label (TECH-RESOURCES' form). (b) A same-second tie in which RESUME and file order name the **same** owner keeps that owner (now part of the approved tie rule). (c) The newest handoff/audit is still chosen by add time; its last-change time is what is compared.
  2. If RESUME's owner can't be read, the turn falls back to file-order derivation, and Details says why.
  3. The handoff fallback (source 2) reads only the newest handoff. The GUI labels those items "from the handoff" and says older handoffs are not read.
     - **Heading list: APPROVED by CJ, 2026-10-18.** The section is found only under exactly one of these whole headings, insensitive to case, emphasis and a trailing colon (and, from D25 #8, a curly apostrophe counts as a straight one): "Needs CJ decision", "Needs CJ decisions", "Needs CJ's decision", "Needs CJ's decisions", "Decisions for CJ", "Known issues / decisions for CJ", "Questions waiting for CJ", "Questions waiting for CJ (not blocking)". Generic headings ("Known issues", "Questions", "Decisions made", "Recommendations") and suffix variants are never accepted. Built in `3cdf898` (`plainfields.HANDOFF_HEADINGS`). Scan on 2026-10-18 (`70_LOGS/overnight_A2_heading_scan.txt`): only JARVIS-ENGINE's newest handoff has such a section; the four extra variants are prospective. The durable fix is `NEEDS FROM CJ:` in every RESUME, a template change owned by AITOOLS-PROTOCOL.

### D21 Standing grants vs per-action approval
- **Decision (CJ, 2026-10-18).**
  - **Standing grants** (no per-action prompt):
    - (a) watchdog heartbeats to the configured service (D14);
    - (b) alerts to CJ's **own** configured channels only (D13);
    - (c) model calls inside a lane's data class (D8) and call cap (D3, D18).
  - **Per-action approval** (the D15 queue) for anything that:
    - reaches a person other than CJ;
    - publishes or posts;
    - spends beyond a cap;
    - writes outside Jarvis's own C: data folders;
    - launches a program. The D17 terminal launcher stays the only launcher, and it is CJ-click-only.
  - **Inheritance.** Agents inherit their parent's data class, budget ceiling, pause state and filesystem limits, and can only narrow them.
  - **Kill switch (D15) is durable.** It persists across restarts, blocks auto-restart, and stops grants (b) and (c). Heartbeats continue but report "PAUSED".
  - **Watchdog (D14).** The heartbeat is sent only when the core loop, the DB check and the alert path are healthy. A failing self-check stops the heartbeat.
  - **Credentials (D9).** No grant ever reads or exports keys. Only the provider wrapper reads keys. Keys are never logged and never displayed after entry.
  - **Constraint 10 is unchanged.**
  - **Acceptance cases** (expected results are the builder's wording of the rules above):
    1. A denied outbound action: it is not performed, the action log records the denial, and nothing retries it.
    2. A child agent trying to widen a limit (data class, budget, pause, filesystem): refused; the child keeps the parent's limit; the attempt is logged.
    3. Pause, then restart: still paused after the restart; nothing auto-restarts; no grant (b) alerts or (c) model calls; heartbeats report "PAUSED".
    4. Watchdog self-check failure: no heartbeat is sent, so the external service alerts CJ after its grace period.
    5. A key never appearing in logs: after entry, the key is absent from every log file, trace row, error text and GUI response.
- **Rationale.** Audit M3 (`60_AUDIT/AUDIT_20261018_combined-phase0-close-gui-parity.md`): D15 required approval for everything leaving the machine, while D13/D14 require automatic alerts and pings and D2/D3 permit cloud calls. D21 names the only automatic traffic and keeps everything else behind approval.
- **Supersedes.** Nothing in JUA. Narrows D15's "approve anything that leaves the machine" by exactly grants (a)-(c). Constraint 10 and the D17 launcher rule are unchanged.
- **Default.** Not built (Step 3 of D22 enforces it). **Still open, not settled by D21** (from the audit's Part 2 safety list, for the Step 3 design): binding each approval to the exact action, payload and destination with expiry and replay protection; failing closed when the phone link is lost; who may resume after a pause; cap unit, window and concurrent reservation (D3/D18); the D9 key-entry details (write-only, CSRF-protected entry; fail closed if Credential Manager is unavailable); constraint-10 path checks against the actual AITOOLS volume across drive letters.

### D22 Build cadence
- **Decision (CJ, 2026-10-18).** To reach v1, use **5 combined steps**. Each step is one build, one Codex audit, and fix passes.
  1. Audit fixes plus D20.
  2. Phase 1 characterization tests, the restructure, and the provider wrapper (Groq, Cerebras, Claude fallback) with call log and caps.
  3. Agent runtime, scheduler, supervision tree, kill switch, action log, D21 enforcement, plus the 2D network view.
  4. Alerts (email, push), dead-man's switch, digest, and the 24/7 service on DRABSNARGS-PC. **This is v1.**
  5. First agent team (website prospecting manager, finder, sample-maker) with an approval queue.

  After step 5, return to small rounds. **Audits are never skipped.**
- **Rationale.** Builder's summary (the decision gives no reason): fewer, larger rounds reach a running v1 sooner, while every step still gets a full Codex audit.
- **Supersedes.** The earlier proposed build order in section 4 (steps 1-8), which was never approved. Section 4 keeps it for reference only.
- **Default.** Step 1 is this round. Builder's notes, not decided (for CJ): the old section 4 items D22 does not name (skills registry, skill and memory imports, optimization, presets, connectors and memory retrieval) wait for the "small rounds" after step 5. The key store (D9) is needed by step 2 for the Groq and Cerebras keys (HYPOTHESIS). The Phase 0 first-deploy gap must be closed by step 4. Conflict C1 (Phase 0's Phase 1 gate item 6 forbids a `claude` spawn site) is ruled on by D24.

### D23 Network view style and self-repair limits
- **Decision (CJ, 2026-10-18).** AJ's build is a reference, not a spec.
  - **Network view (Step 3).** An Obsidian-style force-directed graph in vanilla JS, with no library, and Jarvis at the center.
  - **Every node is real and clickable**, with three tabs:
    - Use: the tool or agent UI;
    - Supervise: status, audit, approvals;
    - Stats: speed, tokens, cost and quality, from the D10 trace log.
  - **Edges are real connections** and pulse ONLY on real events from the D15 action log.
  - **AITOOLS** hangs on a dotted WATCH edge (D18, constraint 10).
  - The 3D "holosphere" comes in a later round, with its own library decision.
  - **Self-repair limits.** Jarvis may:
    - restart a service;
    - roll back to the last qualified release;
    - WRITE a proposed fix as a task.
    It never edits or upgrades its own code or config. Code changes go only through Claude Code, then a Codex audit, then CJ's OK. An error it cannot fix alerts CJ (D13).
  - **A "money research" agent** is on-demand only, and its outputs go to the approval queue (D21).
- **Rationale.** Builder's summary (the decision gives no reason): the graph shows the real supervision tree and real activity, never decoration, and self-repair stays inside actions that cannot change what Jarvis is.
- **Supersedes.** Refines D18's "Network view (2D tree with Jarvis at center), planned" into the force-directed style. D18's 3D view becomes the later "holosphere" round. Nothing in JUA.
- **Restart rule (CJ, 2026-10-19, D25 #7).** Restarting a service the supervisor **already** runs, with the same program and the same qualified release, needs no per-action approval. Starting anything new, or a different release, needs approval (D21 "launches a program"). Rollback goes only to the last qualified release and respects pause: while paused, nothing restarts or rolls back on its own.
- **Step 3 answers (CJ, approved 2026-10-19).**
  - **Watcher git queries:** approved as part of the read-only collector, inside the watcher's Job Object. They are not a new launcher.
  - **"Approved by commit" becomes strict in Step 4:** only the deployed release folder on C: runs. The dev tree is never the runtime.
  - **Timings:** watcher every 300 s, self-check every 300 s, `max_restarts` 5 per hour.
  - **Network motion:** a gentle continuous drift that FREEZES while the pointer is over the graph or a node panel is open. `prefers-reduced-motion` means fully still. Event pulses stay.
  - **Proposed-fix task:** a failing helper writes a plain-English, template-based task (what failed, when, the last log lines, the obvious next step) to the action log and the Needs-you inbox. No AI.
- **Default.** Not built (Step 3). No graph or 3D library is vendored. Notes: (a) settled by the restart rule above; (b) rollback uses Phase 0 f.3 R3 and needs that path to exist (Step 4); (c) settled by D25 #10: the money research agent comes after Step 5, on demand only, with outputs to the approval queue; (d) a "pulse" needs a defined event-to-edge mapping from the action log (Step 3 design).

### D24 C1-C8 ruling
- **Decision (CJ, 2026-10-18).**
  - D22's five steps **replace** JUA phase numbering for the engine.
  - Each step's gate is a **READY Codex audit plus that step's acceptance tests**, listed below.
  - **C1.** The Phase 0 "no `claude` spawn site" gate (Phase 1 gate item 6) applies to the Step 2 characterization and restructure commit only. After that, the Claude fallback lane may be built in Step 2, **DISABLED by default with cap 0** until CJ enables it. Its tests use a fake provider and never spawn `claude`.
  - **C2-C8** are settled by D22 plus these gates (how each is settled is in section 4.1).
  - The JUA baseline update belongs to the AITOOLS-PROTOCOL project (Needs CJ).
- **Rationale.** Builder's summary: one numbering, and every step has a concrete gate, so "done" is a test result and an audit, not a judgment call.
- **Supersedes.** JUA's phase numbering and phase gates for this engine. Each JUA gate item is mapped either to a step below or to a **gated deferred round** after Step 5 ("GUI control gates" and "Not placed in Steps 2-5" below); none is dropped. (Corrected 2026-10-19 after audit O3: the first version said every item was in a step, but JUA Phase 5's agent launch, settings, training and GUI key entry controls had no gate.) Phase 0's Phase 1 gate item 6, narrowed to one commit. Section 4.1's "not resolved" status. Open question 6.17.
- **Default.** Step 1's gate is the Step 1 Codex audit (with the fix pass). Steps 2-5 gates below. Items in parentheses name their source: JUA = baseline phase gate; P0 = the Phase 0 doc step or gate item; D = a decision. Lists are the builder's mapping of each source item to the step that builds it; the expected results are the sources' own.

**Step 2 acceptance tests** (characterization, restructure, provider wrapper, call log, caps):
1. Legacy characterization tests pass before the restructure and after it, unchanged (P0 1.1, e.2 S1/S3).
2. At the characterization-and-restructure commit, `git grep` finds no `claude` spawn site in `20_SRC` (P0 Phase 1 gate item 6, as narrowed by D24 C1).
3. After that commit, the only `claude` spawn site is the one Claude-lane module (P0 h.1 grep check).
4. The Claude lane is DISABLED with cap 0 by default: a call on it is refused, recorded, and spawns nothing (D24 C1, D2). Its tests use a fake provider; a fake `Popen` asserts no process started.
5. Config paths come from env (`JARVIS_HOME`), so tests never write next to the code or to T: (P0 1.2). Extended by audit O2: the data root must sit under the fixed base `C:\Jarvis`, and is refused before anything is created if it is on the AITOOLS volume by GUID or serial under any letter or mount, reached through a junction, or on an unknown or ambiguous volume. No approval overrides this (`10_DOCS/STEP2_DESIGN.md` section 3).
6. SQLite contract for the call log: WAL, `synchronous=FULL`, startup `integrity_check`, schema version and migration tests (P0 1.3, T-db1...T-db3).
7. One wrapper, one attempt per provider, the configured chain cut at the max length (D3, open question 6.9).
8. Data class enforced per call: a lane not marked free-tier-safe never reaches a free-tier provider (D8). Extended by audit O1: the effective class is the most restrictive of the lane, the calling agent and all its trusted ancestors, and any carried retrieval or delegation result; a sensitive parent calling through a public child lane is refused with zero provider attempts and the denial logged.
9. Per-agent and per-lane caps: a call over the cap is refused and logged, and a child cap counts against its parent's ceiling (D18, D21 grant c).
10. Every attempt writes one trace row (provider, model, lane, latency, tokens, cost, pass/fail); no key and no prompt or response text from sensitive lanes (D10, P0 h.1).
11. Key store fails closed when Credential Manager is unavailable; a key never appears in logs, trace rows, error text or responses (D9, D21 acceptance case 5).
12. Groq, Cerebras and OpenRouter adapters are tested against a fake HTTP layer; no network in tests (OpenRouter added by D25 #2).
13. A T: snapshot before and after the suite is unchanged (constraint 10, P0 f.4).
14. The $0 spend policy (D25 #4): a paid provider or model, or a non-zero spend ceiling, is refused at load and again at call time.
15. A 4-entry chain loads; a disabled entry is skipped and not counted as an attempt; a 5-entry chain is refused at load (D25 #2).
16. The pause state persists across a restart and blocks every call (engine side only; the GUI control is Step 3, item 5).

The Step 2 key-entry script (D25 #5) does **not** satisfy the GUI key-entry gate below.

**Step 3 acceptance tests** (agent runtime, scheduler, supervision tree, kill switch, action log, D21 enforcement, network view):
1. Killed-process detection: `taskkill` of the fixture service logs an exit event and it restarts with backoff (JUA Phase 1 gate, part; P0 1.5). The alert email is Step 4.
2. Mount detection: `aitools_watch` states `mounted(<letter>)` / `not_mounted_here` / `ambiguous`, read-only, state changes only (P0 1.4, T-m1, T-m2).
3. Plugging in the drive lights its node in the network view (JUA Phase 2 gate).
4. D21 acceptance cases 1-3: a denied action is not performed, logged, not retried; a child cannot widen a limit; pause survives a restart, blocks auto-restart and stops grants (b) and (c), with heartbeats reporting PAUSED.
5. Each control (pause, resume) is logged and works from the GUI (JUA Phase 5 gate, part; the other Phase 5 controls are in "GUI control gates" below).
6. Network view: every node is real and clickable with Use / Supervise / Stats tabs; edges pulse only on action-log events; AITOOLS on a dotted WATCH edge (D23).
7. Self-repair stays inside restart, rollback and "write a proposed fix as a task"; a test asserts Jarvis writes nothing under its own code or config folders (D23).
8. A T: snapshot over a 30-minute run shows no change made by the engine (P0 f.4, JUA constraint 10).

**Step 4 acceptance tests** (alerts, dead-man's switch, digest, 24/7 service; v1), all on DRABSNARGS-PC from a deployed C: release:
1. JUA Phase 1 gate, as made concrete in P0 h: T: unplugged at start gives exactly one `not_mounted_here` and no alerts after 30 minutes (T-m3); plug in -> `mounted(T)` within 60 s; unplug -> `not_mounted_here` within 60 s; all in SQLite on C:.
2. `taskkill` the fixture service -> exit logged, restart, and **one** alert email (JUA Phase 1 gate; P0 h gate item 2; P0 1.6).
3. Alerts: template-first (they send with every provider down), dedupe and rate limit, acknowledgement stops escalation; push for CRITICAL (D13).
4. Dead-man's switch: a failing self-check stops the heartbeat, so the external service alerts (D14, D21 acceptance case 4).
5. Digest: clicking a node gives an accurate summary without reading raw logs (JUA Phase 3 gate).
6. Release qualification and rollback: f.3 tests (a)-(e), U4 fail-fast run three times, and the first-deploy path closed (P0 h gate items 4-5, Phase 1 step 1.8; open issue in RESUME).
7. Nightly encrypted backup to C: plus offsite, never T:, with a restore test (D15).

**Step 5 acceptance tests** (first agent team with the approval queue):
1. One end-to-end pitch lands in the queue; killing the service triggers an alert; the builder is unaffected (JUA Phase 4 gate).
2. Approving or rejecting a pitch is logged and works from the GUI (JUA Phase 5 gate, part).
3. Each approval is bound to the exact action, payload and destination, expires, and cannot be replayed; a lost phone link fails closed (D21 "still open" items, settled before this step is audited).
4. Nothing reaches a person other than CJ without an approval (D21, acceptance case 1 for real outbound actions).

**GUI control gates (audit O3, 2026-10-19).** JUA Phase 5 names these GUI controls and ends with "each control is logged and works from the GUI". That gate is attached to each control in the step or gated deferred round that delivers it. A control is not done until its own gate passes there; a test of another control does not count.

| JUA Phase 5 control | Delivered in | Gate attached there |
|---|---|---|
| Pause / resume (kill switch) | Step 3 | It works from the GUI and each use is logged in the action log (Step 3 item 5). Step 2 builds only the engine-side persistent switch; that is not the GUI control. |
| Approve / reject (approval queue) | Step 5 | It works from the GUI and each approval or rejection is logged (Step 5 item 2). |
| Launch a terminal agent | Gated deferred round after Step 5 (needs its own CJ decision, because D21 keeps the D17 launcher as the only launcher) | It works from the GUI, each launch is logged, and it passes D21 per-action approval. **D17's "Open in terminal" is a different thing:** an empty shell that runs nothing. Its tests (`40_TESTS/test_gui_terminal.py`) do not prove a logged agent launch and do not count toward this gate. |
| Edit settings | Gated deferred round after Step 5 | It works from the GUI and each change is logged; a change by CJ only (D23: Jarvis never edits its own config). |
| Train a node | Moves with training (D7 optimization, a gated deferred round after Step 5) | It works from the GUI and each run is logged, versioned and can be rolled back. If training moves, this gate moves with it. |
| Key entry | Gated deferred round after Step 5, unless CJ moves it earlier | It works from the GUI (write-only, CSRF-protected, fails closed if Credential Manager is unavailable; D21 "still open") and each entry is logged without the key. **The Step 2 script (D25 #5) does not satisfy this gate.** |

**Not placed in Steps 2-5** (small rounds after Step 5, per D22; each keeps its source gate): JUA Phase 6 (voice, phone, liveliness, Alexa relay), except the phone path that Step 4's acknowledgements need (open question 6.15); the 3D holosphere (D23); skills registry and imports (D5, D6); optimization and node training (D7, with its GUI gate above); presets and connectors (D12); the money research agent (D23, D25 #10: on demand, outputs to the approval queue); the GUI agent launch, settings and key-entry controls (gates above).

### D25 Step 2 operating choices
- **Decision (CJ, approved 2026-10-19).**
  1. **Dev environment.** A venv at `C:\JarvisDev\venv`, never on T:, with exact pinned openpyxl and python-dotenv. `30_SCRIPTS\setup-dev-venv.ps1` and a pinned requirements file are written; CJ runs the script. `Scripts.test_make_test_tracker` is completed and may skip until the venv exists.
  2. **Provider chain:** Groq -> Cerebras -> OpenRouter (free models only) -> Claude. Claude is DISABLED with cap 0 until CJ enables it. The maximum chain length is 4, and a 4-entry config loads. Disabled entries are skipped and not counted as attempts. An overlong config is refused, not truncated.
  3. **Lanes.** Free cloud providers serve ONLY lanes marked public (non-sensitive). AITOOLS, work and memory lanes are Claude-only; local models stay blocked by D16.
  4. **Spending: $0 until v1.** Only providers and models with a $0 price may be called. Paid routing is refused at load and at call time, as an explicit spend policy.
  5. **Keys** are entered through a one-time PowerShell script with no echo (`Read-Host -AsSecureString`) and written straight to Windows Credential Manager. Never stored in environment variables, files, the DB or logs. `30_SCRIPTS\set-provider-key.ps1` is written; CJ runs it.
  6. **Credential probe:** write, then delete, one dummy credential named `JarvisTest:<random>`. `30_SCRIPTS\probe-credential-store.ps1` is written; CJ runs it. Automated tests use a fake credential backend only.
  7. **Restart rule (D23):** restarting a service the supervisor already runs, with the same program and the same qualified release, needs no per-action approval. Anything new, or a different release, needs approval. Rollback goes only to the last qualified release and respects pause.
  8. **Curly apostrophe:** "CJ’s" (U+2019) is accepted the same as "CJ's" in the handoff heading list (D20 #3).
  9. **C3 confirmed:** services are separate supervised processes; lanes are calls.
  10. **Money research agent:** after Step 5, on demand only, outputs to the approval queue.
  11. **Plain-English writing rule (extends D19).** Every PLAIN SUMMARY and every GUI summary says WHAT HAPPENED and WHAT IT MEANS, for someone walking up. Never HOW the system works inside. Lead with the outcome, in 1-2 sentences, with no jargon (for example: commits, blobs, parsing, SHA, schema).
     - Bad: "Whose turn it is now comes only from saved files, nested owner bullets read correctly..."
     - Good: "Fixed the dashboard so it shows whose turn it really is and gathers your open questions in one place."
- **Rationale.** CJ's answers to the Step 2 design's open questions and to Codex's O5 (`60_AUDIT/AUDIT_20261019_step1-fixpass-step2-prep.md`). Builder's summary: free and capped first, nothing that can cost money before v1, sensitive work only on Claude, and keys never in plain text.
- **Supersedes.** D3's proposed max chain of 3 (now 4); open questions 6.8 (members and order) and 6.9 (length). D23's builder notes (a) and (c). The Step 2 design's `getpass` key command and its `Jarvis/test/<random>` probe name.
- **Default.** Built in Step 2 (`20_SRC/jarvis_engine/`, design `10_DOCS/STEP2_DESIGN.md`): every provider ships disabled with cap 0; the root agent and the example lane ship `sensitive`; the spend ceiling is $0. The three scripts are written and not run. Still open for CJ: cap numbers, which lanes and whether the root agent are marked public, provider facts and data terms (6.3), pinned hashes, enabling Claude.

### D26 GUI v0.2
- **Decision (CJ, approved 2026-10-19).** CJ's feedback on the alpha: too flat, explains mechanics, no project description. v0.2:
  - **About each project.** Source priority: (1) a RESUME `ABOUT:` field; (2) JARVIS-ENGINE's own `10_DOCS/PROJECT_ABOUT.json`, with a drafted 1-2 sentence description per project, written by Claude Code after reading each repo's README and RESUME read-only, each marked `"confirmed": false` until CJ confirms it; (3) "No description yet." (normal for a new project, D39). Shortened on cards, in full on the project page, with a "draft" tag while unconfirmed.
  - **Plain English (D25 #11).** Every generated sentence leads with the outcome and never explains the mechanics. A jargon test covers rule 11's words plus D19's forbidden words and runs live across all 14 repos.
  - **Less flat.** A stage bar on every card (Plan -> Build -> Audit -> Fix -> Ready), derived only from real data, else "stage unknown" greyed out, never guessed. Filter chips ("Needs me", "Codex's turn", "Claude Code's turn", "Idle", "Turn unclear"), search over name and About, sort by last activity, name or needs-me count, remembered in the browser. A project page with About, What happened, What it needs from you, Decisions made, and a plain-English activity timeline (newest first) built from real commits, handoffs and audits, each linking through the safe viewer; every handoff and audit is listed. A recent-activity feed (last 20 events across all projects) in a collapsible strip under the inbox. A "Copy path" button (clipboard only). Hover states, a smooth panel slide, clear hierarchy and status accents; reduced motion respected.
  - **Not approved:** "Open folder in Explorer". D17 allows one launcher (Open in terminal).
- **Rationale.** CJ's review of the alpha. Builder's summary: someone walking up should see what each project is for, where it stands and what it needs, without decoding.
- **Supersedes.** Nothing. Extends D17, D19 and D20. It is still the D17 exception: read-only toward T:, the containment guard, the per-start token, escaping, stdlib only, no CDN, no new launchers. It satisfies no step gate.
- **Default.** Built in this round (`20_SRC/jarvis_gui/`); the About drafts await CJ's confirmation.

### D27 Storage threat model
- **Decision (CJ, approved 2026-10-19).**
  - **In scope, enforced as built:** misconfiguration; `JARVIS_HOME` or parent-folder redirects; links or reparse points that already exist on the database file or its `-wal`/`-shm`/`-journal` sidecars before an open; data on the AITOOLS volume under any drive letter (by volume GUID or serial). These are refused before SQLite is reached (`20_SRC/jarvis_engine/dataroot.py`, `db.py`; STEP2_DESIGN section 3).
  - **Accepted residual risk (CJ's decision):** a hostile process **already running as CJ's Windows user** that plants a sidecar link during the milliseconds of an open, after the pre-check and before SQLite creates that sidecar. This is audit R7-1 (`60_AUDIT/AUDIT_20261019_fix7-reaudit.md`), including the late WAL, SHM and journal cases. In the WAL and SHM cases SQLite may already have written through the link before the post-check refuses and closes. In the journal case the journal is gone again before the post-check, so the open can **succeed and return a connection** after SQLite wrote through the link. Neither case is prevented.
  - **Rationale (CJ's):** such a process could already read the keys and the database directly. NTFS hard links cannot cross volumes, so a planted hard link cannot reach T:. File symlinks need admin rights or Developer Mode. CJ keeps the PC free of malware.
  - **R7-1 status:** **ACCEPTED RISK (D27)**, not fixed.
- **Rationale.** Builder's summary: the guard is meant to stop mistakes and pre-existing redirects, not a live attacker who already has CJ's user rights, because that attacker already has everything the guard protects.
- **Supersedes.** The broad wording of the S2-1 fix (`50_HANDOFF/HANDOFF_20261019_fix-7.md`, "can no longer be steered somewhere else"; "caught by the post-check, which refuses and closes"). STEP2_DESIGN section 3 and that handoff are corrected to state exactly the scope above.
- **Default.** No code change. If the threat model changes (for example the engine runs as a different account from CJ's, or Developer Mode is turned on), R7-1 must be reopened.

### D28 One-time gate waiver for Step 3
- **Decision (CJ, approved 2026-10-19).** Step 3 starts before a READY re-audit of the R7 findings. The next Codex audit covers the R7 leftovers (R7-2, the test cleanup retry, R7-1 judged against D27) **and** all of Step 3 together. D24's gates apply normally afterwards.
- **Rationale.** Builder's summary: the only open storage finding is now an accepted risk, and the remaining items are test-only, so one combined audit saves a round without skipping an audit (D22: audits are never skipped).
- **Supersedes.** D24's rule that a step starts only after the previous step's READY audit, for Step 3 only, once. Step 2 is still not done until that combined audit says READY.
- **Default.** One combined audit next; no other waiver.

### D29 One-time gate waiver for Step 4
- **Decision (CJ, approved 2026-10-19).** Step 4 starts before a READY re-audit of the Step 3 findings (S3-1 to S3-5, `60_AUDIT/AUDIT_20261019_d27-step3.md`). The next Codex audit covers the S3 fixes **and** all of Step 4 together.
- **Rationale.** Builder's summary: the S3 findings are fixed with regression tests in the same session, and one combined audit saves a round without skipping an audit (D22).
- **Supersedes.** D24's rule that a step starts only after the previous step's READY audit, for Step 4 only, once. Step 3 is still not done until that combined audit says READY.
- **Default.** One combined audit next; no other waiver.

### D30 Backup, secrets display, go-live gates
- **Decision (CJ, approved 2026-10-20).**
  1. **Nightly encrypted backup.**
     - A consistent SQLite snapshot (the sqlite3 backup API) of the Jarvis DB plus config (no secrets).
     - AES-256 in an authenticated scheme (AES-CBC + HMAC-SHA256 encrypt-then-MAC, or AES-GCM if available), using .NET System.Security.Cryptography from PowerShell. Python's standard library has no AES, so the crypto step is a PowerShell module that the backup job calls through the fixed launcher, as a pinned, registered component (or, alternatively, a PowerShell-only scheduled job step; the builder picks the simpler and says why).
     - The key is a random 256-bit key in Credential Manager. A recovery key (base64) is shown ONCE, by a CJ-run setup script only, for CJ's password manager. This is the single approved secret display.
     - Local destination `C:\JarvisBackup`, with the full guard (resolved path, no reparse point or junction on any component, volume identity not AITOOLS, fail closed). 14 nightly copies are kept.
     - Offsite: an optional configurable folder, default OFF. When set it gets the same guard and may never be on the AITOOLS volume. Only the encrypted file is copied there.
     - Restore: a CJ-run script that verifies the MAC before writing anything, stops Jarvis, follows R3 (the old DB, WAL and SHM moved aside, never deleted), restores, checks integrity and restarts.
     - Pause blocks the nightly job (it is not a grant). A backup failure raises a WARN alert.
  2. **ntfy topic (audit S4-07).** CJ creates the topic and subscribes to it in the ntfy phone app first, then enters it with no echo. The script never generates or prints a topic; it returns status only.
  3. **Go-live gates.** D24's physical acceptance is NOT waived. Manual CJ steps in the go-live checklist: (a) a real CRITICAL test with phone acknowledge; (b) a deliberately missed watchdog ping, confirming the Healthchecks email and then recovery; (c) a backup and restore test on the live install; (d) unplugging the AITOOLS drive once with Jarvis running, then replugging it. v1 counts as LIVE only after all four pass.
- **Rationale.** Audit `60_AUDIT/AUDIT_20261020_s3fix-step4.md` (D24 Step 4 item 7 not built; S4-07; the go-live checklist review). Builder's summary: the database can be recovered from an encrypted copy that only CJ's key opens, and v1 is called live only after the real-world checks pass.
- **Supersedes.** Open questions 6.13 (offsite target: optional folder, default off) and 6.14 (key custody: Credential Manager plus a one-time recovery key). STEP4_DESIGN section 9's generated ntfy topic. The previous handoff's "optional physical check".
- **Default.** Built in this round (STEP4_DESIGN section 14). Crypto approach chosen by the builder: the PowerShell module called by the core's backup job through the fixed launcher (not a separate scheduled task), because that keeps one scheduler, the durable pause, the action log and the WARN alert in one place and adds no second launcher or task. Offsite off.

### D31 Bounded outbound workers
- **Decision (CJ, approved 2026-10-20).**
  1. Python cannot interrupt a blocked `getaddrinfo` or socket call. The deadline therefore abandons the call (S4B-03), and a GLOBAL cap bounds how many outbound workers can exist at once. Default 4, for all outbound work combined (email, push, heartbeat, digest). Configurable.
  2. An abandoned (timed-out) worker keeps counting against the cap until its thread actually exits.
  3. Cap full: no new worker starts; the send stays queued and is retried later; per-channel due and escalation state are unchanged; nothing is dropped or duplicated.
  4. Cap full past a threshold (default 5 minutes): record one "network stuck" event and raise a WARN with the count of waiting sends, deduped. The WARN itself queues behind the cap, so the action log and the GUI health tile show it immediately even if it can't be sent.
  5. Workers are daemon threads: they never block shutdown or restart. Any socket a worker holds is closed when it is abandoned, wherever possible.
  6. Pause still applies on the first tick however many workers are stuck.
  7. DNS: where practical, the host is resolved once with its own short deadline, inside the same capped worker, so a DNS stall is recorded as `dns_timeout` separately from `send_timeout`. No new dependencies.
- **Rationale.** Audit `60_AUDIT/AUDIT_20261020_s4b-reaudit.md`, finding S4BR-01 (MEDIUM): twenty injected DNS-stall timeouts left twenty abandoned worker threads alive. Builder's summary: a stuck network can no longer pile up threads; messages wait their turn and nothing is lost, and CJ is told once if it lasts.
- **Supersedes.** Nothing earlier; it completes S4B-03 (STEP4_DESIGN section 15) with the worker cap.
- **Default.** Built in the S4BR round (STEP4_DESIGN section 16): `outbound.max_workers` 4, `outbound.stuck_warn_min` 5 (`default_config.json`), the DNS deadline `channels.DNS_TIMEOUT_S` 10 s inside the 30 s send deadline. Provider calls (all off in v1) share the cap; a refused one is a `network_error` attempt, and they have no separate DNS phase.
- **Approval of the defaults (CJ, 2026-10-21).** D31's built defaults are APPROVED: 4 outbound workers, a stuck WARN after 5 minutes (and with them the 10 s name-lookup limit, the 2-minute digest retry and the unqueued heartbeat, as built).

### D32 One-time gate waiver for Step 5
- **Decision (CJ, approved 2026-10-20).** Step 5 is built directly on `main` before the S4BR re-audit (main at `13bb0b4`, the S4BR-01 fix, not yet re-audited). ONE combined Codex audit afterwards covers S4BR-01 **and** all of Step 5, range `9e5d146..HEAD`. No branches.
- **Rationale.** Builder's summary: the S4BR-01 fix is small and has its own tests and handoff; one combined audit saves a round without skipping an audit (D22).
- **Supersedes.** D24's rule that a step starts only after the previous step's READY audit, for Step 5 only, once. Step 4 (v1) is still not done until that combined audit says READY.
- **Default.** Step 5 ships DISABLED: the team's autostart is off (`engine_state` `team:prospecting` absent = disabled) and every provider stays off with cap 0. Design: `10_DOCS/STEP5_DESIGN.md`. One combined audit next; no other waiver.

### D32 follow-up: decide when enabling the team (CJ, 2026-10-21)
Step 5 handoff (`50_HANDOFF/HANDOFF_20261021_step5.md`) "Needs CJ decision" 2-7 are parked until CJ switches the team on; nothing changes until then: (2) the screenshot renderer; (3) the web search source and page download; (4) target areas and categories; (5) the team's data class and AI budget; (6) the AI step on or off while AI is off; (7) the builder's team defaults and the draft wording.

### D33 Full roadmap run
- **Decision (CJ, 2026-10-21).** The remaining approved roadmap is built in one unattended run, in order: (1) hardening of S4BR-01 and Step 5 with an outbound inventory; (2) profiles and a doctor report (D12); (3) AI call stats and lane benchmarks (D10, D11); (3B) the local model lane (D34); (4) memory and import staging (D6); (5) skills library and import quarantine (D5); (6) the training/optimization switch (D7, D18); (7) the holosphere view and About confirmation (D23, D26); (8) read-only digest connectors (D12); (9) the money-research agent (D23, D25 #10). **Everything ships OFF or DISABLED.** Nothing in the run sends, downloads, connects or calls a model for real.
- **Rationale.** Builder's summary: one build round ahead of one combined audit, with every new capability behind its own switch.
- **Supersedes.** The "small rounds after Step 5" cadence of D22 for these items, once. Audits are still never skipped: Codex audits `9e5d146..HEAD` before anything is enabled.
- **Explicitly NOT built in this run (for CJ):**
  - the voice lane (JUA Phase 6): needs its own audio/device decision and D16-era review of local speech models;
  - phone-to-PC remote controls (kill switch, approvals, acks from the phone beyond ntfy's acknowledgement): need inbound access such as Tailscale, open question 6.15;
  - AITOOLS-PROTOCOL template changes (PLAIN SUMMARY / NEEDS FROM CJ fields): owned by that other project;
  - skill execution: imported skills are stored, scanned and reviewed only (D5), never run;
  - Twilio texts and calls: the only paid channel, its switch stays off (D13).

### D34 Local models re-enabled
- **Decision (CJ, 2026-10-21; supersedes D16's block).** CJ cleaned the PC and reseated every component; the burning smell is gone. The GPU has 12 GB VRAM. Local models (Ollama) may run on DRABSNARGS-PC. CJ wants **no caps, no cool-downs and no concurrency limit** on the local lane: it has only an on/off switch, OFF until CJ installs Ollama and turns it on.
- **Rationale.** CJ's: the hardware fault is resolved; local calls cost nothing and keep private data on the PC.
- **Supersedes.** D16 (no local models on this host) and `config.LOCAL_MODELS_ALLOWED = False`; D2's "local providers disabled on DRABSNARGS-PC"; D8's local option becomes usable: local counts as PRIVATE (it may serve sensitive lanes). Its public chain has five entries, so D25 #2's maximum chain length becomes **5** (an overlong chain is still refused, never truncated), and D24 Step 2 acceptance item 15 reads "a 5-entry chain loads; a 6-entry chain is refused at load".
- **Default.** Chains: sensitive lanes local -> Claude (Claude disabled, cap 0), never free cloud; public lanes Groq -> Cerebras -> OpenRouter (free) -> local -> Claude. The global pause (D21) still blocks local calls. The switch is off; the adapter talks only to `http://127.0.0.1:11434` through an injected transport; the real wiring in `production.py` refuses until the switch is on. No Ollama install and no model download by any script.

### D37 The dashboard as a supervised service; one installer
- **Decision (CJ, 2026-10-27).** It replaces D17's "dev-run only" for the dashboard.
  - **The engine runs on its own.** The dashboard is never required for anything.
  - **The dashboard becomes a registered, pinned, supervised service** under the core:
    - autostart ON, deployed with the release from `C:\Jarvis\current`;
    - health-checked and restarted like every helper, with a WARN alert if it fails;
    - localhost only (127.0.0.1:8765, the `gui_url` alert emails link to), with the same token, Host and Origin protections;
    - it reads T: read-only and starts cleanly with "not mounted here" when AITOOLS is unplugged;
    - the About Confirm/Edit write stays refused in a deployed layout.
  - Closing the browser window changes nothing.
  - **A tray icon** (a small PowerShell NotifyIcon script, started at logon, normal user, no admin) offers:
    - Open dashboard;
    - Stop or Start dashboard (the core's per-service pause and resume);
    - Pause or Resume Jarvis (the kill switch, with a confirmation);
    - Quit tray.
    - Its icon is green, amber or red from the core's health. It has no "kill engine" item.
  - **A Start-menu and Desktop shortcut "Jarvis"** opens the dashboard in Edge app mode (`msedge --app=http://127.0.0.1:8765/`), falling back to the default browser.
  - **One installer** (`30_SCRIPTS/install-jarvis.ps1`):
    - a dry run by default; install/upgrade, repair, uninstall;
    - it reuses the deploy and task libraries and never bypasses the audit gate;
    - uninstall never deletes data, releases, backups or Credential Manager entries.
  - Not built: remote access, auto-update, anything needing admin rights.
- **Rationale.** CJ's: v1.0.2 runs on its own; seeing it should not need a hand-started dev server, and the alert emails' dashboard link should work.
- **Supersedes.** D17's "dev-run only, not deployable" for the dashboard. D17's read-only rule, its one launcher, D21 and constraint 10 are unchanged.
- **Default.**
  - The dashboard autostarts with v1.0.3. A failed dashboard alerts at WARN, never CRITICAL (registry key `optional`), and never affects the heartbeat.
  - Design: `10_DOCS/INSTALLER_DESIGN.md`.

### D39 A new project with no description is normal
- **Decision (CJ, 2026-10-28).** A real AITOOLS project with no entry in `10_DOCS/PROJECT_ABOUT.json` (and no RESUME `ABOUT:` line) is NORMAL: it is a new project.
  - The dashboard's About shows the plain line "No description yet." for it, with no error.
  - The live GUI test accepts that state for projects absent from the drafts file. It still requires a description for every project the file covers, and the jargon check covers the "No description yet." line too.
  - Claude Code may add a DRAFT entry for a new project from its own README/RESUME, read-only, marked `"confirmed": false` for CJ to confirm. It never writes to that project's folder.
- **Rationale.** CJ created `T:\010_AITOOLS\HEAD-TAIL` on 2026-10-28; the live test treated the missing description as a failure, so every new project would have failed it.
- **Supersedes.** Nothing. It clarifies D26's source (3) "No description yet." as a normal state.
- **Default.** Built in A107 round C (a199fea): `test_gui_live.about_problem`, `40_TESTS/test_d39_new_project.py`, a HEAD-TAIL draft (`confirmed: false`). Handoff: section 10.3 of `50_HANDOFF/HANDOFF_20261027_a107-installer.md`.

### D38 The AI brain: chain, selector, local model choice
- **Decision (CJ, 2026-10-28).**
  - **Chain:** local (Ollama on this PC) -> free cloud (Groq, Cerebras, OpenRouter: kept in the chain, dormant, no keys) -> Claude last.
  - **A manual brain selector on the dashboard:** Auto | Local only | Free cloud only | Claude only | Off, globally and per lane. An option that cannot work right now is greyed out with a plain reason.
  - **A local-model dropdown** lists the models really installed in Ollama (`GET http://127.0.0.1:11434/api/tags`). The choice is a runtime setting in the engine DB, never committed config.
  - **A forced choice never falls back** to another kind: it shows the failure and raises a WARN. Auto follows the chain.
  - **Sensitive work never goes to free cloud**, even when Free cloud only is selected: refused with a plain reason.
  - **The Claude daily cap defaults to 20.**
  - **Every change** is token-protected, localhost-only and action-logged.
- **Rationale.** CJ's: Ollama is installed on this PC; CJ wants to see and pick which brain answers, and never to have work silently go somewhere else.
- **Supersedes.** D34's "only an on/off switch" for the local lane gains a model choice (still no cap, no cool-down, no concurrency limit). D25 #2's order for public lanes becomes local first. The local switch itself (D34) is unchanged and stays OFF as shipped.
- **Default.** Mode Auto everywhere; local switch off; local model = the config's placeholder until CJ picks an installed one; Claude cap 20 (Claude itself stays disabled in config until CJ enables it). Built in the UI round (PART 2): `20_SRC/jarvis_engine/brain.py`.

### D40 Tag v1.0.4 is history only
- **Decision (CJ, 2026-10-28).** Tag v1.0.4 was created by mistake with placeholder "Audit:" and "Tests:" lines; deploy refused it. It is history only: it can never qualify and is never moved or deleted. The next releases are **v1.0.5** (this round, after a READY audit) and then **v1.0.6** (the docs-only release for go-live check (g)). A correcting line is in `10_DOCS/RELEASES.md`.
- **Rationale.** Tags already on GitHub are never moved (D36's rule).
- **Supersedes.** The v1.0.4 line in RELEASES.md as a plan (the line stays as history).

### D41 One-time gate waiver for the UI round
- **Decision (CJ, 2026-10-28).** The UI round builds on the unaudited A108-01 fix. One combined Codex audit of `691be35..HEAD` (A108 + the UI round) follows. Audits are never skipped.
- **Supersedes.** D22's audit-before-next-step cadence, once (like D28, D29, D32).

### D42 Holoscape-first GUI redesign
- **Decision (CJ, 2026-10-28).** The dashboard is redesigned around the holoscape (the holosphere view), full screen, themed from CJ's own website (`https://drabsnarg-v05.pages.dev/`, design reference only, `10_DOCS/THEME_FROM_SITE.md`). Left menus Notifications and Board; a Settings section; node overlays; collapsible parent nodes; clear active/inactive states; an editable, saved layout. No runtime network (no CDN, no remote fonts). The frontend is static and embeddable later (theme tokens, a configurable API base, no secrets); any public or remote access is NOT built (a separate security decision).
- **Supersedes.** D26's page layout (its content rules stay); D23's network view style is kept and extended (edges still pulse only on real events).

### D43 A downloadable bootstrap installer
- **Decision (CJ, 2026-10-28).** One downloadable `Install-Jarvis.cmd` with a companion PowerShell bootstrap (built-ins only, no exe, no build tools): shows a plan and asks before any change (`-WhatIf` supported); checks or installs prerequisites with winget, per user where possible (Python 3.12, Git; PowerShell 7 and Ollama each asked separately); clones `Drabsnarg/Jarvis` into `C:\Jarvis\source` (Git Credential Manager's normal sign-in; it never stores tokens); picks the newest QUALIFIED tag (or `-Tag`); runs the existing `install-jarvis.ps1`. The gate (D4: qualify against GitHub, a READY audit, the release's own tests) is never bypassed.
- **The installer's "repo is on AITOOLS" preflight is relaxed** to also accept the verified clone at `C:\Jarvis\source`. Why: on a new PC there is no AITOOLS drive to install from; the clone is checked the same way (a git work tree whose origin is Drabsnarg/Jarvis, the tag qualified against GitHub), and the release folder is still built from the tag, never from the working tree. The engine still only ever reads T:.
- Uninstall and repair never delete data, backups or secrets. Publishing the file as a GitHub release asset is CJ's step.

### D44 User-created agents
- **Decision (CJ, 2026-10-28).** CJ creates agents from the dashboard or with `jarvis agent create`: name, purpose, instructions, examples, knowledge notes (local files CJ picks, copied into the guarded data root and secret-scanned), model choice (default Local; Auto/Local/Free/Claude per D38), data class (default sensitive), schedule (on demand by default) and caps. Agents sit under an "Agents" parent node and inherit pause, caps and data-class rules (D18). "Train" = editing instructions, examples and knowledge, plus CJ's thumbs-up/down with notes; each change is a new version with rollback. No model weight training. An agent takes NO outside action: no sending, posting, buying, web access, file writes outside its own output folder, or running code. Results go to Approvals / Needs-you. Every run goes through the one provider wrapper and the call log, refused cleanly when AI is off.

### D45 One 3D sphere view
- **Decision (CJ, 2026-10-29).** The Holoscape, the Sphere and the Network list are merged into ONE 3D sphere, front and centre, built with three.js vendored into the release (a pinned version from its official source, its MIT LICENSE kept, the SHA-256 in `10_DOCS/THIRD_PARTY.md`, no runtime fetch). Everything the holoscape did lives on the sphere:
  - collapsible parent groups (AITOOLS, AI brain, Prospecting manager, Core services, Agents), collapsed showing their aggregate state counts;
  - orbit, zoom, click-to-focus; a double-click opens the node's overlay;
  - an Edit layout mode: drag nodes in 3D with snap; positions saved in the DB through a token-protected, action-logged API; Reset layout;
  - clear state visuals: running = bright with a live glow/pulse; idle/scheduled = calm; off = dim; paused = amber; failed = red; not mounted = dashed/hollow; plus the legend;
  - edges animate only on real events, with direction;
  - no overlapping labels (they avoid collisions or show on hover/focus);
  - smooth, a 60 fps target with 80 nodes on this PC; prefers-reduced-motion respected;
  - an accessible fallback: the Board tab lists everything.
- **Supersedes.** D42's 2D holoscape canvas, the D33 part 7 holosphere view and D23's SVG network list as separate views (D23's rule that edges light only on real events stays).
- **Default.** Design: `10_DOCS/SPHERE_DESIGN.md`. Saved 2D layouts are migrated (PART 6).

### D46 The look
- **Decision (CJ, 2026-10-29).** CJ's site palette and structure (`10_DOCS/THEME_FROM_SITE.md`) with the glassy, glowing, smooth style CJ showed: dark glass panels, soft glows, depth, crisp type, subtle motion. The site may be re-fetched read-only. Fonts: if the site's fonts are OFL-licensed, vendor the font files plus the license text from the font's official source (one-time fetch); otherwise a matching system stack; recorded in `10_DOCS/THIRD_PARTY.md`. Cleaner than the overnight build: fewer words on screen, generous spacing, consistent components. Still embeddable in CJ's website later (static, theme tokens, a configurable API base, no secrets). No public or remote access is built.
- **Supersedes.** D42's system-font fallback (if the OFL files are vendored) and its denser layout.

### D47 Control from Jarvis
- **Decision (CJ, 2026-10-29).** Side tabs: Jarvis Chat, Notifications, Board, Agents, Settings, Health. Overlays and dropdown menus control everything that already has an engine command: pause/resume (all or one), start/stop services, approvals, backup-now, test alert, AI brain, profiles, quiet hours, team enable/disable, agent management. Risky actions get a confirm dialog. Every write is token-protected, localhost-only and action-logged. Restore, deploy, rollback and install stay CJ-run scripts: the overlay shows the exact command to copy.
- **Builder's reading (recorded, safest):** "start/stop a service" is the engine's existing per-service resume/pause (the only start/stop the engine has); backup-now and test alert from the page are durable requests the core carries out (the dashboard process still never sends and never calls a model).

### D48 The agent overlay and Jarvis Chat
- **Decision (CJ, 2026-10-29).** Clicking any agent, including the prospecting manager (its workers appear as sub-agents), opens an overlay with tabs: Overview (status, current task, last runs); Chat (optional, secondary); Tasks (queue, history, create, run now); Goals; Instructions (system prompt / persona); Knowledge (CJ-chosen files and notes, copied to the guarded data root, secret-scanned); Tools & grants (D49); Model (the D38 brain choice per agent, default local; temperature, max tokens); Training (examples, thumbs up/down with notes, versions with rollback); Schedule (on demand / interval / daily time); Limits (caps, budget, data class, quiet hours); Activity log. An agent is made from the Agents tab, or Jarvis Chat DRAFTS one and CJ confirms with one click.
- **Jarvis Chat** is the main chat, always one side tab away: it answers from Jarvis's own data (status, alerts, health, approvals, agents) with read-only internal tools; it can draft agents and tasks for one-click confirmation; messages go through the one provider wrapper and the D38 chain (local first) with caps, the call log and the data-class rules; while AI is off it says so plainly; the history is kept in the DB and can be cleared.
- **Builder's reading (recorded, safest):** runs, schedules and chat replies are carried out by the core (it holds the one wrapper engine, built only in `production.py`); the dashboard writes CJ's request and reads the result. This settles the UI round's Needs CJ decision 1 and 2 in the direction D48 states. The `chat`, `agents` and `agents_public` lanes ship ENABLED with a cloud cap of 0: only local AI (CJ's switch, off as shipped) can answer; free cloud and Claude stay refused by their caps and switches. The prospecting manager's workers are shown and paused as sub-agents, but they keep their Step 5 code: grants do not apply to them.

### D49 Standing grants per agent
- **Decision (CJ, 2026-10-29).** CJ pre-approves tools per agent; a granted agent uses them without asking. Each grant is explicit, scoped, revocable, rate-capped, action-logged and visible in the overlay. Plus a per-agent kill switch, and pause stops all of them. The catalog this round:
  1. `read_folders`: CJ-picked folders, read-only; T: only through the existing read-only guard; never a write to T:.
  2. `write_output`: the agent's own folder under the guarded data root.
  3. `notify_cj`: CJ's own email/push only, through the alert channels and their rate limits.
  4. `create_task` / `create_approval`.
  5. `fetch_public_url`: GET only, a per-agent domain allowlist, size/time caps, through the D31 outbound pool; added to the outbound inventory gate.
  6. `use_ai`: under the agent's caps and data class.
- **Not grantable (later CJ decisions):** sending to anyone but CJ, deleting files, spending money, posting publicly, running code or commands, Credential Manager access.
- **Builder's reading (recorded, safest):** enforcement lives in ONE function (`grants.use`); every tool call, allowed or refused, is one action-log row; `fetch_public_url` accepts https only and refuses any address that is not public (loopback, private, link-local, reserved), checked after the lookup; `create_task` makes a to-do card for CJ, never a run.

### Unchanged (restated, not altered)
- **Constraint 10:** the engine watches AITOOLS, never drives it, and never writes to T:. AITOOLS appears as an observed-workspace node.
- **Host:** DRABSNARGS-PC, running from a deployed copy on C:. The DB is on C:.
- **Deploy only qualified releases:** a READY Codex audit, passing tests, and a GitHub release (Phase 0 f.3, Q12).
- **The folder restructure happens only after characterization tests exist** (Phase 0 e.2, Q4).

---

## 3. Component map

Verdicts, as used here:
- **KEEP:** adopt the OpenJarvis concept as it is (reimplemented, not copied).
- **ADAPT:** adopt the concept with changes required by our decisions or constraints.
- **DROP:** do not adopt.
- **NEW:** ours; OpenJarvis has no matching component in the docs read.

Verdicts dictated by a decision (for example D4 -> DROP) are recorded decisions. All other verdicts and every "proposed phase" are **PROPOSED**. "Step n" refers to the earlier section 4 proposal, now replaced by D22; where D22 names a row's work, the cell also says "D22 step k", and that is the plan. "Ours today" was verified by reading the code at `1fe5b17`. A grep of the code for `subprocess|claude|anthropic|ollama|keyring|schedul|http` found only `core/config.py:9` (`ANTHROPIC_API_KEY`, loaded and never used) and a Hugging Face URL in `scripts/download_piper_voice.py:10` (CONFIRMED).

### 3.1 OpenJarvis components

| # | OpenJarvis component | What it does (from its docs) | Ours today | Verdict | Decision | Proposed phase |
|---|---|---|---|---|---|---|
| 1 | Engine / provider layer | Inference runtimes behind a registry: `ollama`, `vllm`, `sglang`, `llamacpp`, `mlx`, `lmstudio`, `exo`, `nexa`, `lemonade`, `uzu`, `apple_fm`/`afm`, `litellm`, `cloud` (OpenAI, Anthropic, Google SDKs). `get_engine` tries the requested key, then the config default, then "any healthy engine" via `discover_engines()`. Cloud keys come from env vars `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`. Hardware detection recommends an engine. CONFIRMED (S9). | none (CONFIRMED by grep: no model calls, no subprocess) | ADAPT: one provider-call wrapper with a configured chain, one attempt per provider per request, and a Claude lane via `claude -p` only. Drop OpenJarvis's `ANTHROPIC_API_KEY` path and its health-based "any healthy engine" fallback. | D2, D3, D9, D10, D16, D21 | Step 1; D22 step 2 |
| 2 | Intelligence / router policy | Picks the model per query: `[learning.routing] policy = "heuristic"` (default), `learned`, `sft`, `grpo`; `fallback_model`, `preferred_engine` in `[intelligence]`. CONFIRMED (S6, S11). | `core/router.py`: token rules pick a skill; fallback text "I don't know how to do that yet." No model selection. | ADAPT: rules pick the lane (extend `core/router.py`'s approach). The configured chain picks the model. No learned model routing. | D1, D2 | Step 2 |
| 3 | Agent `morning_digest` | Scheduled daily briefing from email, calendar, health and news, with TTS audio. Sources include `gmail`, `gcalendar`, `google_tasks`, `oura`, `weather`, `news_rss`. `jarvis digest`, `--schedule "0 6 * * *"`, `--text-only`. CONFIRMED (S1, S19). | none | ADAPT: a digest lane using read-only connectors. Personal data stays on LOCAL or CLAUDE lanes. Text first; audio comes with the voice lane. HYPOTHESIS: JUA's "digest layer" (summaries of node logs) and this personal briefing are two digests on the same lane machinery. | D1, D8, D12 | Step 6 (JUA Phase 3) |
| 4 | Agent `deep_research` | On demand. Multi-hop research with citations over indexed docs plus web. Tools `knowledge_search`, `knowledge_sql`, `scan_chunks`, `think`, `web_search`; `max_turns = 8`. CONFIRMED (S1, S20). | none | ADAPT: a research lane with that allowlist and a turn cap. Data class decides the providers. | D1, D8 | After step 6 (not in JUA) |
| 5 | Agent `monitor_operative` | Continuous long-horizon monitoring with memory, compression and retrieval. Strategy axes: memory extraction (`causality_graph`, ...), observation compression (`summarize`, `truncate`), retrieval (`hybrid_with_self_eval`, ...). CONFIRMED (S1, S12). | none. Proposed in the Phase 0 doc, not built: `aitools_watch` and `supervisor` (h steps 1.4, 1.5). | ADAPT: monitoring decisions stay rules (constraint 11). A model only writes summaries and alert text, and only if a provider is up (D13 template-first). | D1, D13 | Step 4 (JUA Phase 1) |
| 6 | Agent `orchestrator` | On demand. Multi-turn tool-calling loop (`function_calling` or `structured`): call the engine, run any `tool_calls`, repeat until there are none or `max_turns` is reached. CONFIRMED (S8). | none | ADAPT: this is the "agentic inside a lane" loop. Tools come only from the lane allowlist, every model call goes through the wrapper, and there is a hard turn cap. | D1, D3 | Step 2 |
| 7 | Agent `native_react` | On demand. ReAct loop parsing `Thought:`, `Action:`, `Final Answer:`. CONFIRMED (S8). | none | DROP for now. HYPOTHESIS: the orchestrator loop covers it. Revisit only if a chosen provider lacks function calling. | no decision applies (related: D1) | none |
| 8 | Agent `operative` | Continuous persistent autonomous agent with state management. Each tick restores session history, recalls state JSON from memory, and auto-persists state. CONFIRMED (S1, S12). | none | ADAPT: continuous work runs as supervised services in their own processes (constraint 8). State lives in the handoff card (constraint 9), not a growing session. | D1, D15 | Step 2 runtime; services at JUA Phase 4 |
| 9 | Agent `native_openhands` | On demand. CodeAct: generates Python and runs it through `code_interpreter`. The docs do not say it is sandboxed; isolation is a separate `SandboxedAgent` + `ContainerRunner` (Docker, network none). CONFIRMED (S8). | none | **DROP** (decided) | D4 | none |
| 10 | Agent `simple` | Single-turn chat, no tools. CONFIRMED (S1, S8). | `main.py` text loop (`get_input` -> `route` -> `send_output`). No model call. | KEEP: a single-turn, no-tool lane is the cheapest lane. | D1, D2 | Step 2 |
| 11 | Other registered agents (`rlm`, `openhands`, `claude_code`, `OpenCodeAgent`, `SandboxedAgent`) | `claude_code` runs `@anthropic-ai/claude-agent-sdk` through a Node subprocess. `openhands` wraps `openhands-sdk`. CONFIRMED (S8, S12). Not among the 8 built-ins listed in S1. | none | DROP: our only Claude path is `claude -p` via the wrapper. Code execution: D4. | D2, D3, D4 | none |
| 12 | Three agent modes (on-demand, scheduled, continuous) | Named in S1. Scheduled runs: a daemon thread polls every 60 s, tasks persist in SQLite `scheduler.db`, cron / interval / once, `jarvis scheduler start` runs in the foreground, `[scheduler] enabled = false` by default, not wired into default startup. CONFIRMED (S16). How "continuous" differs mechanically from "scheduled": UNVERIFIED (S12 describes Operators as running "on a schedule ... between ticks"). | `main.py` is on-demand only. No scheduler. | ADAPT: on-demand = console/GUI request; scheduled = the engine's own scheduler with SQLite on C:; continuous = supervised service processes. All three obey the kill switch. | D1, D15 | Step 2 |
| 13 | Skills catalog and format | A skill is a directory with `SKILL.md` and/or `skill.toml`. Frontmatter follows agentskills.io (`name`, `description` required). Trust tiers Bundled / Indexed / Unreviewed / Workspace. Capability-gated executor. Imported `scripts/` are skipped unless `--with-scripts`. CONFIRMED (S13). | `skills/base.py` (`BaseSkill`, `SkillInput`, `SkillResult`), `skills/__init__.py` (`SKILLS = [TrackerSkill()]`), `skills/tracker/skill.py` | KEEP the agentskills.io format. Keep `BaseSkill` as the contract for Python skills (constraint 1). | D5 | Step 3 |
| 14 | Skill import | `jarvis skill install hermes:...` / `openclaw:...` / `github:...`, `skill sync`, `skill update`. Defaults `enabled = true`, `active = "*"`, `auto_update = true`. No pinning documented. CONFIRMED (S13). | none | ADAPT: quarantine (disabled, pinned commit, source recorded), enable only after CJ review or Codex audit, no auto-update. | D5 | Step 7 |
| 15 | Skill optimization | `jarvis optimize skills --policy dspy\|gepa --min-traces 3`. Results are sidecar overlays; original skill files are untouched. `auto_optimize = false` by default. `jarvis bench skills` with conditions `no_skills`, `skills_on`, `skills_optimized_dspy`, `skills_optimized_gepa`. CONFIRMED (S13). | none | ADAPT: switch default OFF, own budget, local/free providers only, versioned with rollback. Overlays-not-edits fits the rollback rule (HYPOTHESIS). | D7, D11 | Step 8 (JUA Phase 5 "train") |
| 16 | Memory | Default backend SQLite/FTS5 at `~/.openjarvis/memory.db`. FAISS, ColBERTv2 and BM25 are in-memory only; Hybrid uses RRF. `jarvis memory index/search/stats`, chunk size 512, overlap 64. CONFIRMED (S10, S14). | `core/memory.py`: one `events` table (`id`, `type`, `text`, `timestamp`); only `input` and `tracker_add` are logged | ADAPT: SQLite on C: (constraint 3, Phase 0 f.5). Personal memory is LOCAL/CLAUDE only. UNVERIFIED: that the sqlite3 bundled with Python 3.12.10 on the host has FTS5. Test: `python -c "import sqlite3;sqlite3.connect(':memory:').execute('CREATE VIRTUAL TABLE t USING fts5(x)');print('fts5 ok')"`. | D8 | Step 6 |
| 17 | Retrieval | FTS5 BM25, dense FAISS, ColBERTv2, Hybrid (S10). `monitor_operative` retrieval strategies `keyword`, `semantic`, `hybrid_with_self_eval` (S12). CONFIRMED. | none | ADAPT: "retrieval, not stuffing" (constraint 4). Start with FTS5 keyword search (no extra dependencies, HYPOTHESIS). | D8 | Step 6 |
| 18 | Compression | `monitor_operative` observation compression: long tool outputs "summarized (via LLM) or truncated" (S12). The memory page covers only chunking (S10). CONFIRMED. | none | ADAPT: the handoff card (constraint 9: rewrite state, append the log) replaces transcript compression. Any LLM summary goes through the wrapper and the lane's data class. | D3, D8 | Step 2 (card schema is Phase 0 h step 1.3) |
| 19 | Memory import (from other assistants) | Not covered. S10 documents only file and directory ingestion (`ingest_path`). UNVERIFIED. | none | NEW: staging plus source tag plus secret scan plus CJ approval. | D6 | Step 7 |
| 20 | GUI (local API server + browser frontend) | `jarvis gui` starts the local API server and frontend and opens the browser (S1). The server is FastAPI, OpenAI-compatible: `/v1/chat/completions`, `/v1/models`, `/health`, channels routes (S7, S14). Browser quickstart opens `http://localhost:5173` (S2). Node.js requirement conflicts between pages: 22+ (S1) vs 18+ (S3). React is named only as "Tauri/React desktop app" (S5). CONFIRMED as cited. | GUI alpha (D17): `20_SRC/jarvis_gui/`, stdlib `http.server` on 127.0.0.1 plus vanilla JS. Read-only node canvas (Board view) of the AITOOLS repos and the host, plain-English first (D19), with one launcher (Open in terminal). Dev-run only, not deployable. | ADAPT: JUA borrows "a local server plus a browser front end". Our GUI is the node canvas (JUA), plus the trace log view, key entry field, kill switch and approval queue. Proposed: loopback bind only. Note: OpenJarvis refuses to bind `0.0.0.0` without an API key (S22). | D17 (alpha built ahead of the gates); D9, D10, D15 | Alpha now (D17, no gate met); full GUI step 5 (JUA Phases 2 and 5) |
| 21 | Desktop app (Tauri) | Installers `.exe`, `.dmg`, `.deb`, `.rpm`, `.AppImage` (S1). Built with `npm run tauri build` (S3). A native window connecting to `http://localhost:8000` (S2). "Tauri/React desktop app" (S5). CONFIRMED. | none | DROP for now. HYPOTHESIS: the browser GUI covers it without a Rust/Node build chain. | no decision applies | none |
| 22 | Presets | `jarvis init --preset <name> --force`; presets `morning-digest-mac/linux/minimal`, `deep-research`, `code-assistant`, `scheduled-monitor`, `chat-simple` (S1). S14 lists only `jarvis init` / `--force`, without `--preset`. CONFIRMED as cited. | none (`core/config.py` constants and `.env`) | ADAPT: profiles home / 24-7 / offline-only. HYPOTHESIS: under D16, offline-only has no model lanes on DRABSNARGS-PC (rules and alerts only). | D12, D16 | After step 2 |
| 23 | `doctor` | `jarvis doctor` shows install and background-download status (Rust extension, models) (S1, S4). CONFIRMED. Fuller behaviour UNVERIFIED (not documented in the pages read). | none | ADAPT: a read-only health command. Proposed checks: DB `integrity_check`, provider reachability, key presence flags (never values), dead-man ping age, task registration, kill-switch state. | D12 | Step 4 |
| 24 | Connectors | `jarvis connect gdrive`: one OAuth flow for Gmail, Calendar, Tasks (S1); also Contacts and Drive (S19). Drive consent is "read-only". Gmail/Outlook use an IMAP app password. The Slack data source has write scopes (`chat:write`). Credentials are files under `~/.openjarvis/connectors/` with mode `0600`. CONFIRMED (S17, S19). | none | ADAPT: read-only OAuth scopes only (Gmail, Calendar). Tokens go in Credential Manager, not JSON files. No write-scope connectors. Personal data uses LOCAL/CLAUDE lanes. | D8, D9, D12 | Step 6 |
| 25 | TTS (and voice) | Digest audio via `tts_backend = "cartesia"` or `"openai"` with `CARTESIA_API_KEY` / `OPENAI_API_KEY` (S19). Voice input: UNVERIFIED (not described in the pages read). | `core/io/output.py` = `print()` with a TODO for TTS. `core/io/input.py` = `input()` with a TODO for STT. `scripts/test_tts.py` (Piper, local) and `scripts/test_stt.py` (faster-whisper, local), never run (Phase 0 a.1). | ADAPT: voice in/out as a later lane. Cloud TTS sends digest text off-device, so D8 applies to it. Local Piper/Whisper may fall under D16 (open question 6.4). | D8, D12, D16 | Last (JUA Phase 6) |
| 26 | Telemetry | `TelemetryRecord`: `model_id`, `engine`, `agent`, prompt/completion/total tokens, `latency_seconds`, `ttft`, `cost_usd`, `energy_joules`, `power_watts`, `timestamp`, `metadata`. Append-only SQLite `telemetry.db`. `jarvis telemetry stats/export/clear` (`clear` deletes everything). Capture is automatic. No per-call pass/fail; traces have `success`/`failure`. Whether data leaves the device: UNVERIFIED. CONFIRMED otherwise (S14, S15). | none (`core/memory.py` events only) | ADAPT: add `provider`, `lane` and pass/fail per call. Never prompt or response text (h.1). Shown in the GUI. No bulk-delete command (HYPOTHESIS: deletion conflicts with an audit trail). | D10 | Step 1 |
| 27 | Evals / benchmarks | `jarvis eval {list,run,compare,report}`; 40 registered benchmarks, including synthetic use-case sets (DailyDigest, EmailTriage, MorningBrief, ...); `jarvis bench run` (latency, throughput); a `benchmark_gate` module is listed but not explained. CONFIRMED (S14, S21). | none. No automated tests at all (Phase 0 a.3). | ADAPT: a small per-lane test set in `40_TESTS`, with results in the release gate. The academic suites are not needed (HYPOTHESIS). | D11 | Step 2 |
| 28 | Learning loop | `TraceStore` (append-only SQLite). `TraceDrivenPolicy` / `SFTRouterPolicy` learn which model handles each query class. `observe()` can switch the preferred model online. Spec search uses `CheckpointStore` (git-backed config rollback) and `BenchmarkGate`; prompt and agent-class edits are queued for user approval (`review` tier). LoRA is "Never auto-apply". `HeuristicRouter` is the default. Whether the loop runs by default: UNVERIFIED. CONFIRMED otherwise (S11). | none | ADAPT narrowly: rule-based demotion of failing providers (D10) and the D7 optimizer. DROP online model switching (`observe()`); the configured chain decides (D1/D2). No weight training. | D1, D2, D7, D10 | Step 8 |
| 29 | Windows scheduled-task service | Optional, "equivalent to the systemd unit and launchd plist". Managed by `deploy\windows\jarvis-service.ps1 install\|status\|uninstall`; the installer offers to register it (skip with `-SkipService`). Task name, trigger, user and action are not stated (they are in `deploy/windows/README.md`, not read). CONFIRMED (S5); details UNVERIFIED. | none. Proposed in the Phase 0 doc f.4, not built: task `JarvisEngine`, At logon, Interactive, `RunLevel Limited`, runs a qualified release from C:. | ADAPT: use our own f.4 task definition, not theirs. | no new decision (unchanged host and deploy rules) | Phase 1 step 1.8 (Phase 0 doc) |
| 30 | Docker / cloud deploy | `deploy/docker` compose file with an `ollama` service, binding `0.0.0.0` (requires `OPENJARVIS_API_KEY`); CPU and GPU images. `render.yaml` exists in the repo (S1); its contents are UNVERIFIED. CONFIRMED (S22). | none | DROP: cloud hosting was rejected (Phase 0 f.1). The host is DRABSNARGS-PC from a C: release folder. | no new decision (unchanged host rule) | none |
| 31 | Local models / Ollama | The installers set up Ollama plus a starter model (S1). `ollama pull qwen3:0.6b`, `jarvis model list` (S3). Hardware detection recommends an engine (S9). CONFIRMED. | none (the old constraint 2 forbade local LLMs) | ADAPT: one provider in the chain, disabled on DRABSNARGS-PC until D16 is cleared. | D2, D16 | After D16 clears (or another machine) |
| 32 | Rust extension | Built in the background by the installer; `jarvis doctor` shows its status. A memory feature fails while it is unbuilt (S1, S4). Build: `uv run maturin develop -m rust/crates/openjarvis-python/Cargo.toml` (S3). On Windows it is built for x64 (S5). What it accelerates: UNVERIFIED (not stated in the pages read). | none | DROP: stdlib-first Python engine (Phase 0 h). | no decision applies | none |
| 33 | Security: secret scan, guardrails, audit log, data-boundary scan | `SecretScanner` (regex for API keys, tokens, PEM keys). `GuardrailsEngine` WARN/REDACT/BLOCK. `AuditLogger` writes to append-only SQLite. `jarvis scan --data-boundaries` classifies the config as local-only / cloud-capable / mixed. `enforce_tool_confirmation` is "not currently enforced". CONFIRMED (S18). | none | ADAPT: a secret scan for D6 imports and for anything logged. A boundary check that verifies every lane's data class against its chain (D8). Our confirmations must actually be enforced (D15 approval queue). | D6, D8, D15, D21 | Steps 1 and 7 |
| 34 | Messaging channels | iMessage/SMS via SendBlue (webhook, needs a public URL such as ngrok). Slack via Socket Mode. Discord, WhatsApp, Telegram modules exist but are not described. CONFIRMED (S17). | none | DROP as a chat surface for now. Phone alerts use D13's channels instead. Phone chat access is a JUA Phase 6 open question. | D13 (related) | none |

### 3.2 NEW rows: what OpenJarvis lacks (in the docs read)

| # | Component | What it does | Ours today | Verdict | Decision | Proposed phase |
|---|---|---|---|---|---|---|
| N1 | AITOOLS observed-workspace node | Detects the `AITOOLS` volume (`mounted(<letter>)` / `not_mounted_here` / `ambiguous`), reads status files read-only, and shows the node on the canvas. Never drives or writes. | Engine watcher: none. Proposed in the Phase 0 doc f.4/f.6 (`aitools_watch`), not built. The GUI alpha (D17) shows read-only workspace nodes from repo files and git, on demand; it is not a watcher and has no mount-state events. | NEW | Constraint 10 (unchanged), D17 | Step 4 (watch, JUA Phase 1); step 5 (node, JUA Phase 2) |
| N2 | Supervised services (website prospecting first) | Always-on services as separate processes; Jarvis starts, watches and restarts them (constraint 8). Prospecting pipeline ends in an approval queue. | none | NEW | Constraint 8 (unchanged), D15 | JUA Phase 4 (not placed in the proposed order; see section 4) |
| N3 | Lanes with data class and tool allowlist | The routing unit: rules -> lane; lane -> allowed tools, data class, provider chain, benchmark. | `core/router.py` (rules -> skill) is the nearest thing | NEW | D1, D8, D11 | Step 2 |
| N4 | Provider-call wrapper and Claude lane | One wrapper for every model call; the Claude lane keeps `claude_call()` (cap, no retry, no key). | none. `claude_call()` is specified in Phase 0 h.1, not built. | NEW | D2, D3, D21 (grant c) | Step 1; D22 step 2 |
| N5 | Key store (Windows Credential Manager) | Keys entered in the GUI, stored only in Credential Manager. UNVERIFIED how Python will read it: stdlib `ctypes` calling `CredReadW` vs the third-party `keyring` package (installing it is out of scope here). | none (`ANTHROPIC_API_KEY` from `.env` via `core/config.py:9`, unused) | NEW | D9, D21 (only the wrapper reads keys) | Step 1; D22 step 2 (HYPOTHESIS: needed for its keys) |
| N6 | Handoff card | Fixed-schema card per task instead of a transcript (constraint 9). | none. Schema planned for Phase 0 h step 1.3. | NEW | Constraint 9 (unchanged) | Step 2 |
| N7 | Approval queue (phone) | Every outbound action waits for CJ's approval, from the GUI or the phone. | none | NEW | D15, D21 | Step 5 (GUI); phone access with step 4's alert channel (HYPOTHESIS); D22 step 5, D21 rules enforced from D22 step 3 |
| N8 | Alerting with escalation | INFO/WARN/CRITICAL, push, text, Twilio call, ack, quiet hours, dedupe, live-production hold, template-first. | none. Phase 0 h step 1.6 proposes SMTP with dry-run, not built. | NEW | D13, D21 (grant b) | Step 4; D22 step 4 |
| N9 | Dead-man's switch | Periodic ping to an external watchdog; the watchdog alerts if pings stop. | none | NEW | D14, D21 (grant a) | Step 4; D22 step 4 |
| N10 | Global pause / kill switch | Stops every lane, schedule and service from the GUI or the phone. | none | NEW | D15, D21 (durable pause) | Step 4 (engine side); step 5 (GUI); phone (open question 6.15); D22 step 3 |
| N11 | Action log | What Jarvis did (starts, stops, sends, approvals, config changes), separate from the call log. | none (`events` table covers input and tracker only) | NEW | D15, D21 (denials logged) | Step 4; D22 step 3 |
| N12 | Nightly encrypted DB backup | A second location on C: plus offsite; never T:. | none. Phase 0 f.3/f.5 propose pre-deploy and pre-migration backups on C:, not built. | NEW | D15 | Step 4 |
| N13 | Qualified-release deploy and rollback | Deploy only a qualified GitHub release; roll back to the previous one. | none. Phase 0 f.3 proposal; reaudit2's F1/U4 fixed on 2026-10-18 (`0c9f794`), not yet re-audited. | NEW | Unchanged deploy rule, D11 | Phase 1 step 1.8 |
| N14 | Supervision tree | Jarvis (root) -> manager agents -> workers. Each layer watches the one below (health, restarts, alerts). Every agent has its own call cap on the D3 chain. AITOOLS hangs off Jarvis by a WATCH edge only. | none. N2 (supervised services) is the flat version, not built. | NEW | D18; constraint 8 and 10 (unchanged); D3, D13, D21 (inheritance) | D22 step 3 |
| N15 | Per-agent training switch | D7's switch and budget, held per agent instead of globally. Default OFF, budget 0. | none | NEW | D18, D7 | Step 8 |
| N16 | Network view (2D tree) | GUI view of the supervision tree with Jarvis at the center; AITOOLS drawn distinct on a watch edge. The Board stays the default view. | none. The GUI alpha has the Board view only. | NEW | D18, D17 | Step 5 (planned); D22 step 3 |
| N17 | 3D "neural network" view | Optional 3D view of the tree. Needs a vendored 3D library, which needs its own decision. | none | NEW | D18 | Later; after its library decision |
| N18 | Plain-English layer | Every GUI surface leads with 2-3 human sentences (what happened, what it waits on, your move); raw data under Details. Templates now; an AI rewrite lane later (local or Claude only, D8). A RESUME `PLAIN SUMMARY:` wins when present. | GUI alpha: `20_SRC/jarvis_gui/plain.py` (templates, banned-word check), cards, top bar and panel. | NEW | D19, D8, D17 | Alpha now (D17); AI lane after step 2 |
| N19 | Plain-English dropdowns | Three expandable sections per project: "What happened", "Decisions made" (each linked to its source doc), "What it needs from you". Sources in order: RESUME `PLAIN SUMMARY:` / `DECISIONS (plain):` / `NEEDS FROM CJ:`; the handoff's "Needs CJ decision" section, labeled "from the handoff"; later an AI rewrite lane (local or Claude only, D8). | GUI alpha (Step 1): all three sections built (`20_SRC/jarvis_gui/plainfields.py`, `plain.py`, `static/app.js`). Browser rendering not yet checked by CJ. | NEW | D20, D19, D8 | D22 step 1 (GUI alpha, D17) |
| N20 | Needs-you inbox | A list at the top of the GUI that collects every "needs from CJ" item across all projects, each linked to its project and source. Separate from the approval queue (N7), which holds outbound actions. | GUI alpha (Step 1): built (`plain.inbox`, `static/app.js`), capped at 100 items. Browser rendering not yet checked by CJ. | NEW | D20 | D22 step 1 (GUI alpha, D17) |
| N21 | RESUME-owner turn rule | When RESUME's next-action/owner field last changed in a commit strictly newer than the last-change commits of the newest handoff and audit, RESUME's owner decides whose turn it is, instead of file-order derivation; a fresh STATUS.json still wins; a tie is "Turn unclear" (D20 Default #1). Fixes TECH-RESOURCES reading "waiting for Codex" while its RESUME waits on CJ. | GUI alpha (Step 1): built, `collect.decide_turn` and `collect.resume_owner_claim` (`20_SRC/jarvis_gui/collect.py`). | NEW | D20, D17 | D22 step 1 (GUI alpha, D17) |

### 3.3 Verdict counts

- **OpenJarvis rows (3.1, 34 rows):** KEEP 2 (rows 10, 13), ADAPT 24, DROP 7 (rows 7, 9, 11, 21, 30, 32, 34), NEW 1 (row 19, memory import, not covered by OpenJarvis docs).
- **NEW rows (3.2):** 21 (N14-N18 added with D18 and D19; N19-N21 with D20).
- **Total (55 rows):** KEEP 2 / ADAPT 24 / DROP 7 / NEW 22.

Every row names a decision or says "no decision applies" / "no new decision".

---

## 4. Build order: replaced by D22 (earlier proposal kept for reference)

**Change, 2026-10-18 (CJ, D22).** The build order is now D22's five combined steps (section 2). The eight-step table below was a proposal that was never approved. It is kept only so earlier handoffs and the C1-C8 notes still make sense; do not build from it. The conflicts C1-C8 are settled by D24 (section 4.1 says how).

**Precondition (from the Phase 0 doc; not new, not reordered here):** Phase 1 steps 1.0-1.3. That is pinned dependencies, characterization tests, the restructure into numbered folders (only after those tests exist), the `JARVIS_HOME` config, and the SQLite contract. It also includes closing reaudit2's F1/U4 and P1. Every step below assumes that base.

| Step | Work | Decisions | Maps to baseline (JUA) phase |
|---|---|---|---|
| 1 | Provider-call wrapper + per-call trace log + key store. One wrapper, configured chain, one attempt per provider, max chain length, Claude lane = `claude_call()` (cap 0 by default), data class check per call, trace table, Credential Manager read. | D2, D3, D8, D9, D10 | Phase 1 builds the engine skeleton. Model calls first appear in Phase 3 (digest). |
| 2 | Agent runtime and modes: lanes (N3), rules router to lanes, per-lane tool allowlist and turn cap, on-demand / scheduled / continuous, handoff card in use, the `simple` lane, lane benchmarks. | D1, D11 | Phase 1 (supervisor, handoff card schema) and Phase 3 |
| 3 | Skills registry: agentskills.io format next to `BaseSkill`, enable/disable state, capability allowlist. | D5 | Not a JUA phase. Nearest: constraint 1 and Phase 5 "train". |
| 4 | Monitoring and alerting + dead-man's switch: `aitools_watch`, supervisor, alert escalation, dead-man ping, kill switch (engine side), action log, nightly backup, `doctor`. | D12, D13, D14, D15 | Phase 1 (health checks, mount detection, email alerts) |
| 5 | GUI: local API + browser canvas, AITOOLS and system nodes, trace log view, key entry, kill switch, approval queue. | D9, D10, D15 | Phase 2 (view-only) and Phase 5 (controls) |
| 6 | Digest and connectors: node digests, morning digest, read-only Gmail/Calendar OAuth, memory + FTS5 retrieval. | D8, D12 | Phase 3 |
| 7 | Imports: skill import into quarantine, memory import into staging with a secret scan. | D5, D6 | No JUA phase |
| 8 | Optimization: the D7 switch, budget, versioned runs with rollback; provider demotion tuning. | D7, D10, D11 | Phase 5 ("train") |

Not placed by the brief's order (listed, not resolved): presets (D12; needs step 2), the website prospecting service (JUA Phase 4), local models (D16), voice in/out (D12; JUA Phase 6).

### 4.1 Conflicts with the baseline (settled by D24, CJ 2026-10-18)

The step numbers in C1-C8 are the old proposal's (the table above). Each line ends with how D24 settles it; the D22 step and gate lists are in D24.

- **C1.** Step 1 builds the model-call wrapper first. JUA puts the first model use in Phase 3, and the Phase 0 doc's Phase 1 gate item 6 requires "no `claude` spawn site exists in `20_SRC`". A built Claude lane would fail that gate as written, even with cap 0. **Settled (D24 C1):** the no-spawn-site gate applies to the Step 2 characterization-and-restructure commit only; the Claude lane may then be built in Step 2, DISABLED with cap 0, tested with a fake provider that never spawns `claude`.
- **C2.** Step 4 (monitoring, alerts) comes fourth. JUA Phase 1 is exactly that work and is the first phase. Its gate (mount detection, killed process detected, alert email) would arrive after steps 1-3 instead of first. **Settled:** D22 orders it; mount detection and killed-process detection are Step 3 tests, and the full JUA Phase 1 gate with the alert email is Step 4's gate on the host.
- **C3.** Step 2 adds an agent runtime with in-engine lanes and scheduled agents. JUA has no agent runtime. Its always-on work runs as separate supervised processes (constraint 8). How in-engine "continuous" lanes relate to constraint 8 is not settled. **Settled:** the runtime and supervision tree are D22 Step 3, and its gate includes killed-process detection and restart. **Confirmed by CJ, 2026-10-19 (D25 #9):** a long-running service stays a separate supervised process (constraint 8); in-engine lanes are calls, not services. A service is still supervised and still obeys pause.
- **C4.** Step 3 (skills registry) and step 7 (imports) have no JUA phase. **Settled:** they need none (D24 replaces JUA numbering); they wait for the small rounds after Step 5 (D22).
- **C5.** Step 5 puts GUI controls (kill switch, key entry, approval queue) in one step. JUA splits the GUI into Phase 2 (view-only) and Phase 5 (controls), with the digest (Phase 3) and prospecting (Phase 4) in between. **Settled:** D22 spreads them: the key store (engine side, script entry) with Step 2, the kill switch with Step 3, the approval queue with Step 5. JUA's Phase 5 gate ("each control is logged and works from the GUI") is attached to **every** Phase 5 control in the step or gated deferred round that delivers it, as listed in D24 "GUI control gates": pause/resume Step 3; approve/reject Step 5; terminal agent launch, settings, node training and GUI key entry in gated deferred rounds. The Step 2 key script does not satisfy the GUI key-entry gate. (Corrected 2026-10-19, audit O3.)
- **C6.** Step 6 puts the digest after the GUI. That matches JUA (Phase 2 before Phase 3). The morning digest with connectors is new scope inside Phase 3. **Settled:** the digest is D22 Step 4 and carries JUA's Phase 3 gate; connectors wait for the small rounds (D12).
- **C7.** The website prospecting service (JUA Phase 4) has no slot in the proposed order. **Settled:** it is D22 Step 5 and carries JUA's Phase 4 gate.
- **C8.** JUA phase gates say "each phase ends at a gate that proves it works before the next starts". The proposed steps have no gates yet. **Settled:** each D22 step's gate is a READY Codex audit plus its D24 acceptance-test list.

---

## 5. Superseded baseline constraints

Quoted from `T:\010_AITOOLS\AITOOLS-PROTOCOL\10_DOCS\Jarvis Unified Architecture.md` (CONFIRMED, read 2026-10-18). **The baseline file was not edited.** It is outside this project.

| Baseline text (quoted) | Superseded or amended by | Extent |
|---|---|---|
| Constraint 2: "**Rule-based routing first.** No LLM in the router, and no local LLM anywhere." | D1, D2 (limited on this host by D16) | "No LLM in the router" is kept for lane selection; a model may now choose tools inside a lane (D1). "No local LLM anywhere" is superseded (D2). |
| Constraint 5: "**Claude Code runs headless** (`claude -p`) through a subprocess, wrapped in one swappable function." | D2, D3 | Amended. `claude -p` stays the only Claude path, inside the one wrapper. Claude is now the last fallback in a multi-provider chain, not the only model. |
| Constraint 6: "**API keys come from environment variables only.** Never hardcoded, never in the repo." | D9 | Superseded: keys live in Windows Credential Manager. "Never hardcoded, never in the repo" still holds. |
| Constraint 11: "**AI summarizes, rules decide.** ... Claude is called only for ambiguous judgment and for digests." | D1, D2 | Amended. "Rules decide" holds for health checks, mounts, exit codes and lane choice. Any provider (not only Claude) may be called, and a lane model may act agentically within its allowlist. |
| System layers table, Digest layer: "Calls the Claude API." | D2 (and Q6, already settled) | Superseded: digests go through the provider chain; Claude via `claude -p`, never the API. |
| Reference section: "OpenJarvis is a feature reference, not a base. It conflicts with constraint 2, since it's built around local models and lets an LLM do the routing." | Section 1 decision (OpenJarvis is the outline), D1, D2 | Amended. OpenJarvis is now the outline. The conflict with constraint 2 is resolved by D1/D2. |
| Comparison table rows: "Who decides the next step: Rules route; Claude reasons within the lane"; "Models: Claude only, no local LLM"; "Keys: Environment variables only" | D1; D2; D9 | Superseded row by row. |
| "**Don't borrow:** the LLM router, local-model dependence, or keys stored by the GUI." | D1, D2, D9 | Amended. The LLM still does not pick the lane (D1). Local models are allowed, without dependence (D2). Keys may be entered in the GUI but are stored in Credential Manager, not by the GUI (D9). |
| Website prospecting isolation: "its own keys from the environment" | D9 | Superseded: Credential Manager. |

**Not superseded:** constraints 1, 3, 4, 7, 8, 9, 10; the handoff and resume design; the prospecting pipeline and its approval queue (extended by D15); the phase gates principle.

**Related texts in this repo, superseded and not edited** (the brief forbids editing the Phase 0 doc):
- Phase 0 doc Q8 default: "the password lives only in `C:\Jarvis\jarvis.env`" (SMTP). Superseded by D9.
- Phase 0 doc h.1 heading: "`claude_call()`: the only way the engine may call Claude". Still true for Claude. Every model call now also passes through the D3 wrapper.
- Phase 0 doc Phase 1 gate item 6 (zero Claude calls, no spawn site). Narrowed by D24 C1 to the Step 2 characterization-and-restructure commit.
- JUA phase numbering and phase gates: replaced for this engine by D22's steps with D24's gates (each JUA gate item is mapped to a step or a gated deferred round in D24).

**Needs CJ decision:** update the baseline in the AITOOLS-PROTOCOL chat to reflect D1, D2, D9, D22-D24 and the rows above (owner: AITOOLS-PROTOCOL).

---

## 6. Original questions, reconciled 2026-10-30

Current actions and detailed provenance are maintained only in [RESUME](../RESUME.md). Question IDs and original subjects are retained below as a cross-reference, not another request list.

| # | Original question | Current classification | Current source |
|---|---|---|---|
| 6.1 | Twilio pricing for SMS and voice calls (per message, per minute, number rental) | Deferred until Twilio enablement | [Current register](../RESUME.md) |
| 6.2 | Pushover vs ntfy (cost, phone acknowledgement support, hosted vs self-hosted, how an "ack" reaches Jarvis) | Shipped ntfy; actual service/phone behavior requires verification | [Current register](../RESUME.md) |
| 6.3 | Free-tier providers' data-use terms, checked per provider before any lane is marked free-tier-safe (D8) | Verification before free-cloud enablement | [Current register](../RESUME.md) |
| 6.4 | Which local models fit the hardware, and whether D16 also covers local speech models (faster-whisper, Piper) | D16 superseded by D34/D38; speech deferred with voice | [Current register](../RESUME.md) |
| 6.5 | Memory-import source formats: which exports CJ wants to bring in | Deferred until memory import; current file formats implemented | [Current register](../RESUME.md) |
| 6.6 | N minutes before a CRITICAL escalates to a call | Call escalation deferred with Twilio; push defaults still await CJ | [Current register](../RESUME.md) |
| 6.7 | Quiet-hours times | Builder defaults shipped; CJ approval unlocated | [Current register](../RESUME.md) |
| 6.8 | Which cloud providers go in the chain, and in what order | D25 order superseded by D34/D38 local-first brain routing; prospecting exception retained | [Current register](../RESUME.md) |
| 6.9 | Maximum chain length (D3) | D25 maximum four superseded by D34 maximum five | [Current register](../RESUME.md) |
| 6.10 | Provider demotion thresholds (D10): failures in a row or a rate, demotion length, how a provider is restored | Deferred until provider demotion enabled | [Current register](../RESUME.md) |
| 6.11 | How Python reads Credential Manager (stdlib `ctypes` `CredReadW` vs the `keyring` package), and whether long OAuth tokens fit a generic credential | ctypes implemented; OAuth token-size validation deferred to connector setup | [Current register](../RESUME.md) |
| 6.12 | Dead-man's switch: which service (Healthchecks.io or another), ping interval, grace period, free-tier limits | Healthchecks setup shipped; external account/timing behavior requires verification | [Current register](../RESUME.md) |
| 6.13 | Offsite backup target for D15 | Decided D30: optional guarded folder, off by default; choose target when enabling | [Current register](../RESUME.md) |
| 6.14 | Backup encryption: where the key lives. HYPOTHESIS: if the key exists only on DRABSNARGS-PC, losing the PC also makes the offsite copy unreadable. | Decided D30: Credential Manager plus one-time recovery key | [Current register](../RESUME.md) |
| 6.15 | Phone path for the kill switch, acknowledgements and the approval queue, without exposing the PC (VPN such as Tailscale, a push service's callback, or another relay) | ntfy acknowledgement implemented; other remote controls deferred D33 | [Current register](../RESUME.md) |
| 6.16 | Whether lane benchmarks (D11) that call models during release qualification may use the Claude cap | Deferred until benchmarks become a release gate | [Current register](../RESUME.md) |
| 6.17 | Whether the build order replaces JUA's phase numbering or maps into it (conflicts C1-C8) | Decided D24: D22 steps replace JUA numbering | [Current register](../RESUME.md) |
| 6.18 | OpenJarvis details not confirmed by the pages read: what the Rust extension accelerates; the Windows task's name/trigger/user (`deploy/windows/README.md`); `doctor`'s full checks; whether telemetry leaves the device; frontend framework beyond "Tauri/React"; voice input; `render.yaml` contents | Unverified external-reference research; check when needed | [Current register](../RESUME.md) |
