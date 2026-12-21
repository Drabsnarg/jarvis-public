# Supervised manager capability map — 2026-10-30

Historical checkpoint map. For current classifications and v1.1.1 release scope, use `JARVIS_MASTER_CAPABILITIES_AND_ROADMAP_20261101.md` and the independent full-system audit. Tables below retain their original provenance and do not establish enabled production integrations.

Builder: Codex under CJ's explicit implementation authorization. Baseline 0d57a41. This is code tracing, not independent approval or installed-state verification. Decision authority is RESUME D50–D64.

| Slice | Existing code path inspected | Gap / next work |
|---|---|---|
| Sphere and Board | `jarvis_gui/runtime.py:graph`, `sphere.py:build`, static `controls.js:open`; common RuntimeView/SQLite | Worker detail needs explanation/editors; synthetic groups and project controls differ. |
| Custom instructions | `agents.py:clean_spec`, `_save_version`, `edit`, `history`, `add_knowledge`; console Instructions/Training/Knowledge | Versions already persist, model/settings already editable. Knowledge content currently listed by name. Automatic improvements not implemented. |
| Creation | `agent-console.js:newAgent`, `runtime.py:agent_action`, `chat.py:confirm` | Sphere needs creation entry; guided missing-requirement collection incomplete. |
| Hierarchy and jobs | `tree.py` is single-parent config tree; `agent_work.py` core worker; `agents.py:task_create` | Shared-parent ownership/delegation and durable wait/retry orchestration missing. Do not infer support from sphere lines. |
| Prospect manager | `prospecting/manager.py:step`, `plan_searches`, `plan_builds` | Rules only; startup config search scope. No AI prompt to train. Editable scope should affect subsequent passes. |
| Site finder | `site_finder.py:handler_for`, `prospecting/finder.py:run_search`, `scoring.py:analyze`, `sources.py` | Fixed search/scoring workflow, no AI. Production source `none`; no working pilot/browser. Editable thresholds must be actual inputs, not persona text. |
| Sample maker | `sample_maker.py:handler_for/run`, `sample.py:ai_intro`, `prompt_for/build`, `pitch.py:draft` | Bundled escaped HTML and fixed email draft; optional AI intro. Production adapters empty, no renderer. Expose editable AI guidance without pretending template/draft rules are AI. |
| Approval/dispatch | `approval_queue.py`, local server Host/Origin/token checks | Local review exists; structured project dispatch/waivers/phone auth not built. Do not relax loopback binding. |
| Lifecycle | Agent pause/kill/version rollback, approval held/rejected states | Trash/archive/duplicate/shared-link job semantics not built. |
| Accounts/memory/skills/voice | `connectors.py`, `memory.py`, `skills.py`, `research.py` | Refusing/limited implementations, not full account flows/export adapters/voice/skill creation. |
| Quiet hours/alerts | `profiles.py`, `alerts.py`, `digest.py`, `agent_work.py` | D57/D58 require behavioral reconciliation; decision record alone changes no runtime settings. |

Delivery: complete worker management/edit persistence first (B), verify through real SQLite and fake-provider workflow calls. No new dependency, paid call, real sign-in/send/publishing/deploy/backup/remote-policy change. Broader slices remain requested work until tested and documented.

## Stage B implementation update

Implemented and verified with disposable SQLite, real loopback HTTP and headless Edge: shared worker consoles for all three prospecting nodes; readable responsibilities/rules and on/off controls; versioned, optimistic-concurrency protected settings with atomic action logging and restore-as-new-version; subsequent manager/finder/sample calls consume the saved values. Custom agents expose their actual next-run system instructions and knowledge text. Sphere Agents group opens creation with a review step. This completes a first B vertical slice, not every-item lifecycle or stage C.

No schema migration or dependencies. Worker overrides use namespaced engine_state rows. Production source/renderer/AI wiring remains unconfigured. No worker model is invented for the manager/finder; sample-maker shows the existing lane and inherited limits. Current quiet behavior and pilot-scoring limitations remain visible rather than silently reinterpreted.

Current continuation update: exact local approvals/waivers, owned isolated draft dispatch and availability/recovery are implemented at 4e2f3e0 (real CLI configuration off/unverified). The next checkpoint implements guided Chat creation, nested protected ordinary project reads and a configurable off HTTPS prospect source with persistent daily cap and original-copy safeguards. These extend the earlier initial map; phone authentication, full tool checkpoints, account-aware sends and later integrations remain unfinished. See current RESUME and latest builder handoff for tested evidence rather than treating the initial requested column as current implementation status.

## Current builder implementation at 78f5fb5 (historical map above retained)

These are implemented paths with disposable/fake-provider evidence, not installed-state or independent approval. The separate audit records its own findings and test executions.

| Slice | Actually available in development checkout | Remaining scope / setup |
|---|---|---|
| Main management | Sphere/Board share persisted custom-agent details, effective instruction/knowledge text, version editors, tasks, reviewed creation and scoped grants. Built-in prospecting workers expose fixed responsibilities and actual versioned workflow inputs. | Not every synthetic/service/project item has all lifecycle controls. |
| Guided creation | Chat collects six requirements without AI, retains draft, shows complete configuration and requires confirmation; sphere creation and optional AI grant commit atomically. | No general freeform AI conversation-to-configuration parser. |
| Shared children | Owned DAG links, cycle/depth/creation/day/queue limits, multparent provenance, generation-bound unlink cancellation, globally serial persistent claims. | Delegation supports AI drafting only; arbitrary tool delegation and parallel execution unsupported. |
| Lifecycle | Custom-agent archive/trash/recover/duplicate/export retain data and shared links, cancel affected jobs and revoke grants. Duplicates/recovery stay paused without active schedules/grants. | Fixed built-in worker duplication/archive/trash and permanent deletion are unfinished. |
| Approvals/dispatch | Exact hashed local action inbox, expiry/nonce/replay protections, scoped expiring/revocable waivers, fixed structured PowerShell bridge, held-handle/JobObject process ownership and cancellation. | Real CLI/profile/account setup off and unverified; draft isolation only, project editing unfinished. Phone approvals require authenticated remote implementation. |
| Quiet/recovery | Home timezone,23:00-05:30 quiet, monitoring,05:30 digest,02:00 maintenance, mutes and opt-in critical wake. Persistent busy waits/six attempts plus spec-bound known-tool checkpoints; cancel/Stop/pause/shutdown retain conservative uncertain-side-effect refusal. | Physical overnight delivery acceptance unverified. |
| Prospecting | Editable Queens/Brooklyn plumber/HVAC defaults, scoped HTTPS SearXNG JSON search/page retrieval with robots checks, persistent20/day maximum, evidence/uncertainty scoring, original private sample/draft generation. | Search endpoint off/unconfigured; HTML evidence is not visual browser/mobile validation. Claude planning access/3perday and account-aware sends unfinished. |
| Accounts/backup | Multiple pending Google configurations, separate read/calendar/send/Drive permission requests; fake-tested single-use PKCE boundary; Drive root backups/encryption-only configuration. Separate reviewed inbox/outreach agent templates. | No production vault/exchange/callback, mail/calendar/send/Drive adapter or live sign-in. No live backup/upload/restore. |
| Memory/skills | Local strict text-only ChatGPT/Claude JSON import, unchanged originals/hashes, CJ-only derived edits/revisions, local retrieval, quarantined text skill creation and exact-content activation; code stays inert. | Copilot, rich/ZIP formats unsupported; no blanket format claim or cloud upload. |
| Research/voice | Cited on-demand custom research helper with actual retrieved-source provenance and exact private outbound URL grants. Optional bounded local STT/TTS adapters, independent mic/speech controls and push-to-talk text review. | Legacy research/optimizer prototypes remain; speech packages/models absent, real speech/mic acceptance unverified, wake word unavailable/off. |
| Remote | Existing approval GUI remains local with Host/Origin/write-token protections. | Authenticated Tailscale phone access unfinished; no service exposure or live policy change. |

No dependencies were added. Schema14-22 adds manager/account/job state while preserving old rows; older binaries refuse the newer schema. No deployed database was accessed. Benchmark evidence is limited to four synthetic local Qwen prompts (stage-B handoff), not browser/tool enforcement proof. Defaults retain global local AI off and paid integrations disabled.

## First manager candidate scope — D66, 2026-10-31

CJ has frozen development and narrowed release scope to completed sphere/agent management, fixed worker management, lifecycle, quiet/mute controls and existing local content tools. Google connectors are preserved separately on preserved/google-connections-20261031 (ecfbe02), removed from candidate source. Project CLI/file dispatch, account/Drive setup, private phone listener, voice and pilot configuration are explicitly blocked in the app. Production skips dispatch/private startup and leaves finder no-source; these are excluded functions, not enabled features awaiting credentials. Preserved backend tests use explicit disposable preview injection and do not prove production activation.

Release-blocker correction adds manager files to encrypted backups with guarded offline restore and replay prevention; no dependency/schema addition. Qualification and fresh independent candidate audit remain pending. Historical capability tables above describe their original checkpoints and do not override this scope.
