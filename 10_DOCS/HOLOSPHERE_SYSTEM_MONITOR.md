# Holosphere workspaces and System Monitor

Development baseline: v1.1.2, repository `6a3074f` before this work. This change is repository development only: no packaging, installation, tag, running-instance changes or host telemetry collection. The Project Execution Engine remains on hold. Existing AITOOLS Protocol, dispatch gates and interfaces are unchanged.

## Node inventory and double-click behavior

The source of truth is `jarvis_gui.runtime.RuntimeView.graph`, `sphere.build` and the shared `JarvisOverlay.open` router. A child or shared agent is a relationship of a `user_agent`, not another executing node class. The sphere draws additional relationship edges while retaining one agent identity, queue and editor. Single-click expands groups; double-click opens their workspace. Empty-space double-click recenters. Board and palette open the same workspaces.

| Real kind / identities | Double-click workspace and responsibilities | Editable settings / management | Explicit limits |
|---|---|---|---|
| `root`: Jarvis center (`jarvis`) | Health & controls; System Monitor; AI & model; Chat; Agents; Workers & services; Approvals; Memory & skills; Queues & diagnostics | Existing global settings, model/AI switches, agent creation, manager pause/resume, backup/test-alert requests, shared memory/skills/approval controllers | No autonomous project execution; unfinished integrations remain gated. This task's tests do not send an alert or perform a real backup. |
| `project`: `project:<id>` | Existing Board renderer: identity, source location, purpose, status, notes/activity/document views; shared Chat; manager job/agent records; settings/access explanation | Existing Board actions and validated PowerShell launch by explicit click; no new project database | Chat and job records are global and labeled as such. No separate project Chat/settings/grant API or dispatch. |
| `group`: `grp:core`, `grp:agents` | Member lists and aggregate states; Agents group can open the existing creation/research-helper dialogs | Existing member management through each member's console | Synthetic display containers have no model, permissions, schedule, training or lifecycle. |
| `agent`: extra agents defined in engine configuration | Read-only purpose, effective inherited limits, stats, recent node events | No independent editor for these configuration-defined identities | Explicitly explains that instructions/models cannot be independently edited here. Default config currently has no such extra node; browser fixture adds one. |
| `user_agent`: `agent:<name>` | Existing custom-agent console: Overview, Chat, Tasks, Goals, Instructions, Knowledge, Tools & grants, Model, Training, Schedule, Limits, Relationships, Archive & trash, Activity | Existing versioned instructions/examples/goals/model/limits; knowledge; exact standing grants; task controls; schedules; bounded relationships; recoverable lifecycle/copies | Training changes instructions/knowledge, not model weights. Tool/AI authorization remains enforced by existing APIs. |
| Child agents | Same `user_agent` identity and console, Relationships shows parent/child links | Existing parent link/policy and delegation controls | No new execution permission or inheritance. |
| Shared agents | Same `user_agent` console; one identity linked to multiple parents | Existing owner-specific links and persistent serial queue | No copied database, per-parent duplicate queue or parallel executor. |
| `service`: `prospecting-manager`, `site-finder`, `sample-maker` (fixed workers) | Existing worker editor: purpose/inputs/outputs/fixed rules; Instructions & settings; Tools & schedule; Queue & history; Versions; Lifecycle & copies; Activity | Existing versioned catalog fields, pause/resume, team switch, revisions, recoverable archive/trash/recover and configuration export/copies | Finder has no model selector. Optional AI-copy information appears only where supported. Production pilot adapter remains release-disabled. |
| Other `service`: `acceptance-fixture`, `aitools-watcher`, `dashboard`, `research-agent` | Actual runtime purpose/status/result; Controls; Stats; Logs & history | Existing pause/resume where runtime permits; no added model or training controls | These are fixed services, not custom AI agents. The acceptance fixture is a diagnostic service. |
| `job`: `alert-dispatch`, `backup`, `digest`, `heartbeat`, `self-check` | Actual schedule/next-due, limits/state/result, execution stats; Controls; Logs & history | Existing node pause/resume; fixed scheduling remains configuration-defined | No AI training/model editor; process exit code is a diagnostic, not verification of task completion. |
| `brain`: `brain` | AI-brain purpose, members, shared brain controls and usage stats/history | Existing shared AI/model Settings controller | Every model call still needs enabled lanes, grants and limits. |
| `provider`: `provider:ollama`, `provider:claude`, `provider:groq`, `provider:cerebras`, `provider:openrouter` | Actual configured provider identity/state/call counts/cost; Controls; Stats; Logs & history | Existing local-AI switch where supported; other provider configuration remains read-only here | No invented accounts, credentials or provider editor. A configured provider does not establish real acceptance. |
| `aitools`: `aitools` | Drive mount status, watcher identity and project members; stats/history | Read-only container; open member workspaces | No drive lifecycle, model, permission inheritance or cross-project execution controls. |

Generic runtime nodes now expose identity/kind and recent node-filtered event history (latest 200 event IDs only). Resource accounting is explicitly unavailable when the runtime does not provide it. Older records remain in the engine log. No new controls are added to fixed services for AI training.

## One monitor in three places

Open **System Monitor** in the left navigation, on the main dashboard tab or inside the central Jarvis workspace. All three mount `JarvisSystemMonitor`; they share one browser snapshot, one refresh chain and the server's one `TelemetryProvider`. Closing the last monitor or hiding the page stops its refresh timer. Mount cleanup is idempotent; an already-started HTTP request may finish after close but cannot schedule another poll without subscribers. Existing Board, Chat, Agents, Settings and Health containers remain.

`GET /api/system-monitor` requires the local per-start page token, matching local Host and acceptable Origin. There is no CORS grant or remote listener addition. Settings use the existing token-protected `POST /api/system-monitor/settings`, `RuntimeView.monitor_settings` and `engine_state` key `ui:system-monitor`; changes are logged with actor `cj_gui`. No schema migration, second database or telemetry upload is introduced. Telemetry/history stays in bounded volatile memory, never the preferences database.

Configurable integer settings: refresh 2–60 seconds (default 5); history 10–360 samples (default 120); elevated CPU/memory 50–94% (default 85); critical 95–100% (default 95); sustained CPU window 60–900 seconds (default 180). Invalid/unknown fields, including `enabled` and commands, are rejected visibly. Preferences survive a new runtime/server object. Changing one mounted view updates the other views in the same page. Other browser clients read the same persisted preferences on their next refresh.

## Telemetry contract and privacy

Collectors implement `collect() -> dict`; the normalized response contains explicit `{value, unit, reason}` metrics, per-core percentages, OS description, allowlisted process display rows, interface status and history. Unknown fields are dropped. Process output is limited to PID, short application name, normalized CPU percentage and resident bytes. No command line, executable path, working directory, username, addresses, file contents or credentials are queried or returned.

`TelemetryProvider` has no background thread. It samples only on demand, serializes collectors and returns its cached sample for requests within the refresh interval. It caps history at 360, cores at 256, visible processes at 500 and interfaces at 64. Provider failure retains the previous successful sample with an explicit error; after more than max(15 seconds, three refresh intervals) that sample is stale. Network failure also warns that retained readings may be stale. Exception details are not returned.

The default provider is deliberately **disabled** and never reads OS or hardware telemetry. There is no dashboard enable switch. Tests inject synthetic collectors and clearly label their readings. `windows_telemetry.WindowsCollector` is a dormant adapter requiring explicit `authorized=True` and `enabled=True` before accepting its backend; neither flag is exposed through HTTP. Its backend is dependency-injected and uses a psutil-compatible read-only interface. No psutil import, package install, new runtime dependency or live backend initialization occurs in this task. A future installed release must provide/qualify the backend, consent persistence and revocation wiring before enabling native collection.

The adapter computes nonblocking deltas from successive CPU, disk, network and process counters. The first sample, changed process identity and counter reset produce Unavailable rather than a fabricated zero. Windows CPU system time already includes DPC/interrupt time, so those counters are not counted twice. Process CPU is a percentage of total sampled CPU capacity; PID plus creation time prevents reuse errors. Only fixed disk volumes are considered (at most 32); no file listing is performed. Process scans consider at most 500 entries with a best-effort 150 ms elapsed budget. That budget cannot interrupt a blocked native call: a future backend must be qualified for latency/failure behavior. No routine admin elevation, disk-counter-enabling command, process termination or arbitrary shell facility exists.

Interface design reference: [psutil official API reference](https://psutil.io/api/). A future backend must pin and qualify a suitable Windows version separately. Using that API shape avoids inventing hardware-specific FFI and leaves GPU/sensor support modular; it does not add psutil to the current release.

## Metrics, display and explanations

| Measurement | Dormant adapter behavior / limitation |
|---|---|
| Overall and per-core CPU | Delta user/system/idle counters; two valid samples required; capped at 256 cores. |
| CPU frequency | Aggregate current frequency when backend exposes it; per-core frequency is not claimed. |
| RAM used, available, utilization, OS-usable total | Backend physical-memory counters. Physically installed module capacity is **Unavailable**, with OS-usable RAM separately labeled; they are not assumed equal. |
| GPU utilization / VRAM | **Unavailable**: needs separately qualified GPU-specific adapter. |
| Disk total/free | Sum of readable fixed volumes, capped at 32; not a complete per-disk inventory. |
| Disk read/write throughput | Counter deltas if OS counters exist. Disk active-time percentage **Unavailable** in this adapter. No enabling commands run. |
| Network upload/download; interfaces | Aggregate counter deltas and up/down state; no address/MAC or connection inspection. |
| Uptime; OS information | Backend boot time and caller-provided Windows description. OS version wiring awaits the installed backend. |
| System responsiveness | **Unavailable**: collection latency is not claimed to measure computer responsiveness. |
| Temperatures | **Unavailable**: no supported sensor adapter is supplied. |
| Battery | Percentage where exposed; otherwise explicit no-supported-battery explanation. |
| Windows activity | Process count and sortable/filterable visible application CPU/memory table. Protected/exited entries may be omitted; top rows describe the visible bounded set. |
| JARVIS activity | Existing agent tasks and worker orders, full-table running/queued/failed counts, distinct recorded running agents, descriptions, timestamp-based durations when valid, and bounded history (100 rows per queue). Service/scheduled-job graph is displayed separately. |
| JARVIS CPU/memory and stalls | **Unavailable**: no owned-process accounting or reliable stall detector. A running DB record does not prove current executor liveness. Disabled project-dispatch jobs are not activated or treated as verified task success. |

Utilization meters/bars, CPU/memory time-series and expandable hardware details favor readability. Graphs retain missing-sample gaps. Memory warnings describe paging risk using configured thresholds. CPU is described as persistently elevated/critical only after a continuous observed window; a single high sample never establishes a fault. Missing values prevent sustained claims. Retention must cover the configured observation window to establish a sustained CPU condition; otherwise more observation remains necessary. No overall computer-health verdict is inferred from absent metrics.

## Verification and remaining limits

Focused unit/HTTP tests use fake clocks, counters, process lists and disposable engine state. Browser tests use real headless Edge with a throwaway profile, software WebGL and synthetic data; they dispatch canvas double-click events through the actual handler/raycaster for every fixture node (28 identities across all supported kinds). They verify shared controls/state, sort/filter, byte formatting, trends, loading/empty/unavailable/error/stale states, narrow layout and stopped polling after teardown. Existing browser persistence tests verify agent creation, worker instructions/versions and worker lifecycle through the real guarded APIs. Native hardware, real process scanning, backend latency, physical pointer automation and installed-release acceptance are unverified by design.

See `50_HANDOFF/HANDOFF_20261101_holosphere_system_monitor.md` and `60_AUDIT/AUDIT_20261101_holosphere_system_monitor.md` for exact commands, results, skips and changed files. No broad/full release qualification or independent review is claimed.
