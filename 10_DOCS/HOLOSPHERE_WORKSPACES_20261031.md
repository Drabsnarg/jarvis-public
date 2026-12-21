# Holosphere workspace capability inventory — 2026-10-31

The Holosphere workspace controllers mount existing controllers and read the same runtime, workspace, and manager APIs. No parallel project or agent store is introduced.

| Existing capability | Holosphere workspace | Shared API/controller | Focused evidence |
|---|---|---|---|
| Project overview, source path, status, Board activity and project documents | Project → Board | `app.js` `renderProjectPanel`; `GET /api/workspaces`; safe `/api/file` | `test_worker_management_browser` project workspace flow; `test_gui_v02` Board and containment tests |
| User initiated project terminal | Project → Board / Settings & access | `JarvisBoardWorkspace.terminalButton`; `POST /api/open-terminal`; `terminal.py` guarded launcher | `test_gui_terminal` path, junction, token, Origin, injection-safe argv and explicit PowerShell tests |
| Jarvis Chat and history | Project → Chat; Jarvis → Chat | `JarvisChat.mount`; existing `/api/chat` and database | `test_worker_management_browser` mount; existing Chat persistence and browser tests |
| Live job, queue, approval and agent records | Project → Jobs & agents; Jarvis → Queues & diagnostics | `GET /api/runtime`, `GET /api/agents/list` | `test_worker_management_browser`; runtime/API tests |
| Project configuration and grants | Project → Settings & access | Shared workspace identity; existing project dispatch/grant routes remain release-disabled | Browser verifies explicit disabled state; D66 release gate tests verify refused writes |
| Global health, pause/resume, profiles, backup/recovery commands, alerts/quiet hours and local scripts | Jarvis → Health & controls | `JarvisManagerControls`; existing `controls.js` controllers and runtime/doctor APIs | `test_worker_management_browser`; manager health/profile/backup and alert tests |
| Model and local AI selection | Jarvis → AI & model | `JarvisBrainPanel`; existing brain status/config APIs | `test_worker_management_browser`; `test_runtime_pin` and brain settings tests |
| Agent creation and management; instructions, grants, jobs, relationships, lifecycle, history | Jarvis → Agents; direct double-click for agent/child/shared agent | Existing `JarvisAgentConsole` and agent APIs | `test_worker_management_browser`; agent management persistence and permission tests |
| Fixed worker configuration, tools, schedule, jobs, history and lifecycle | Jarvis → Workers & services; direct worker double-click | Existing `JarvisWorkerConsole`, worker/runtime APIs | `test_worker_management_browser` lifecycle and no-model-selector checks |
| Approval decisions and sandboxed sample review | Jarvis → Approvals | Existing approvals controller mounted by `JarvisApprovals`; `/api/approvals` and exact token/hash decision API | `test_gui_approvals`; Holosphere browser tab workflow |
| Memory import/review/edit and skill quarantine/review | Jarvis → Memory & skills | Existing `JarvisMemory` and `JarvisSkills`; same memory/skills APIs and persistent stores | Browser mount plus memory/skills API and persistence tests |

## Boundaries and deferred work

- Jarvis Chat history remains global and shared; there is no project-private conversation store.
- The current release exposes no project-local settings or project-scoped grant editor API. Project dispatch remains disabled under the D66 release scope; the workspace says so and does not offer a dead control.
- Google, remote access, voice, sending and external automation remain disabled/unconfigured. Shared connectors are not granted to an agent by display or parent relationship.
- Fixed services keep their existing capabilities and do not receive model selectors.
- Full regression and the independent Claude/Codex review are deferred under CJ's standing exception. Their exact follow-up requirements are recorded in the release audit backlog.
