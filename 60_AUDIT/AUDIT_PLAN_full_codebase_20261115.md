# Full-codebase audit plan — 2026-11-15

PIN: `673eb9f9ad7d56e7579f7b5e636f672af746e463`
Selection rule: No `HANDOFF_*_v1120_install.md` on `origin/main`; selected the last commit touching `20_SRC`, `30_SCRIPTS` or `40_TESTS` on `origin/main` after fetch.
Inventory: 551 tracked files. Physical line counts are newline-delimited records, including blank lines; binary counts are mechanically counted and have no source-line meaning. No tracked files excluded. No generated/log files appeared in the selected tracked paths.

## Parts and checklists

### Part 1: Permissions, grants, approvals and action gates (14 files)

- P1.1: Trace every effect sink to permissions.check and exact CJ approval, including dev profile.
- P1.2: Trace grant intersection, scope narrowing and taint propagation before tool effects.
- P1.3: Check rate/daily caps and refusal paths before effects; verify resume behavior and tests.

### Part 2: Agents, subagents, planner and task record (19 files)

- P2.1: Trace production callers into planned and legacy loops, persistent plan/check rows and restart recovery.
- P2.2: Verify D112 depth, child count, per-child budget, run-wide ceiling and parent/child cap attribution before effects.
- P2.3: Check legacy transcript bounds, child failures and tests for each boundary.

### Part 3: Claims, chat and report evidence (11 files)

- P3.1: Trace evidence from passed rows and current chat uses through claims.gate to both answer sinks.
- P3.2: Test negation, multiple actions, target identity, pending proposals and child attribution.
- P3.3: Check state block accuracy and recent-record horizon on failure/restart.

### Part 4: Gmail actions, drafts, spam filter and send cards (15 files)

- P4.1: Trace Gmail op selection to grants/permissions, owner and message scope, and journaled effect.
- P4.2: Verify spam-filter label/archive 20/run, Spam/Trash proposal and send approval/replay behavior.
- P4.3: Trace mail taint, draft recipients and D105a notice exception; test refusals.

### Part 5: Search, web privacy and SearXNG (23 files)

- P5.1: Trace every search caller to query_privacy with code-set origin and D100r1 tiers.
- P5.2: Check mail/web taint, private-file content, SearXNG boundaries, redirect/loopback behavior.
- P5.3: Check tested query patterns, service pinning and failure handling.

### Part 6: AI wrapper, providers and fallback (15 files)

- P6.1: Trace sensitive/free_cloud/paid_cloud routing and auto fallback on cap, 429 and outage.
- P6.2: Check provider key handling, log redaction, budgets before calls and config/UI consistency.
- P6.3: Run focused fake-provider tests for forced and auto modes.

### Part 7: Mail watch, event loop, personal memory and tasks (12 files)

- P7.1: Trace inbox-watcher review/notices, event loop cursors and deduplication.
- P7.2: Check memory proposal approvals, taint and local-source-only rules.
- P7.3: Check queue/resume failure handling and data retention tests.

### Part 8: Database, configuration and core state (18 files)

- P8.1: Review migrations and all callers for schema 42-46 consistency and rollback assumptions.
- P8.2: Trace state writes, transaction boundaries, locks and crash recovery.
- P8.3: Check config defaults, path safety and data tests.

### Part 9: GUI server, runtime and access (27 files)

- P9.1: Trace authenticated routes to state-changing handlers and approval source.
- P9.2: Check private access origin/session/token/body race handling and bounded requests.
- P9.3: Check server/runtime API error paths and security tests.

### Part 10: GUI browser assets and interaction (89 files)

- P10.1: Trace browser action inputs to exact backend route, confirmation and rendered state.
- P10.2: Check unsafe text rendering, stale state, grants/limits forms and browser tests.
- P10.3: Check assets for packaging and syntax coverage.

### Part 11: Backup, restore, deployment and installer (70 files)

- P11.1: Trace backup/restore bytes, hash/schema validation and overwrite/delete guards.
- P11.2: Review installer/deploy/recovery script path containment and idempotency on disposable roots.
- P11.3: Check pin/release consistency and PowerShell test coverage.

### Part 12: Services, workers, alerts and process control (58 files)

- P12.1: Trace service worker starts, process ownership, pause and kill paths.
- P12.2: Check alert delivery bounds, state recovery and task scheduling.
- P12.3: Check test coverage for races, restart and failure paths.

### Part 13: Other product features and connectors (80 files)

- P13.1: Trace connectors, project/file operations and outbound network boundaries.
- P13.2: Check approvals, paths and data minimization before effects.
- P13.3: Review representative tests for product behavior and error handling.

### Part 14: General test harness and maintenance tools (76 files)

- P14.1: Map remaining test helpers to production risks and identify blind spots.
- P14.2: Check suite discovery, isolation and false-positive/mocking patterns.
- P14.3: Run focused tests only where they settle a concrete claim.

### Part 15: Vendored dependencies and static assets (24 files)

- P15.1: Account for every vendored/binary/static file and its provenance.
- P15.2: Check use in packaging and license/security boundary.
- P15.3: Report areas not manually reviewable as partial.

## Inventory

Each row is assigned to exactly one part. `Lines` is a physical newline count.

| Part | Lines | File |
|---:|---:|---|
| 13 | 0 | `20_SRC/core/__init__.py` |
| 8 | 12 | `20_SRC/core/config.py` |
| 13 | 0 | `20_SRC/core/io/__init__.py` |
| 13 | 4 | `20_SRC/core/io/input.py` |
| 13 | 4 | `20_SRC/core/io/output.py` |
| 8 | 30 | `20_SRC/core/memory.py` |
| 13 | 17 | `20_SRC/core/router.py` |
| 13 | 6 | `20_SRC/jarvis_engine/__init__.py` |
| 13 | 7 | `20_SRC/jarvis_engine/__main__.py` |
| 13 | 82 | `20_SRC/jarvis_engine/acceptance.py` |
| 13 | 168 | `20_SRC/jarvis_engine/accounts.py` |
| 1 | 87 | `20_SRC/jarvis_engine/action_approvals.py` |
| 1 | 107 | `20_SRC/jarvis_engine/actionlog.py` |
| 2 | 292 | `20_SRC/jarvis_engine/agent_management.py` |
| 2 | 101 | `20_SRC/jarvis_engine/agent_templates.py` |
| 2 | 662 | `20_SRC/jarvis_engine/agent_tools.py` |
| 2 | 268 | `20_SRC/jarvis_engine/agent_work.py` |
| 2 | 1265 | `20_SRC/jarvis_engine/agents.py` |
| 12 | 645 | `20_SRC/jarvis_engine/alerts.py` |
| 13 | 95 | `20_SRC/jarvis_engine/anthropic_api.py` |
| 1 | 428 | `20_SRC/jarvis_engine/approval_queue.py` |
| 1 | 51 | `20_SRC/jarvis_engine/approvals.py` |
| 13 | 77 | `20_SRC/jarvis_engine/automations.py` |
| 13 | 103 | `20_SRC/jarvis_engine/availability.py` |
| 11 | 470 | `20_SRC/jarvis_engine/backup.py` |
| 11 | 137 | `20_SRC/jarvis_engine/backup_crypto.ps1` |
| 11 | 214 | `20_SRC/jarvis_engine/backup_state.py` |
| 13 | 120 | `20_SRC/jarvis_engine/bench.py` |
| 6 | 537 | `20_SRC/jarvis_engine/brain.py` |
| 6 | 570 | `20_SRC/jarvis_engine/brain_providers.py` |
| 13 | 106 | `20_SRC/jarvis_engine/calendar_connector.py` |
| 1 | 105 | `20_SRC/jarvis_engine/caps.py` |
| 13 | 72 | `20_SRC/jarvis_engine/capture.py` |
| 13 | 427 | `20_SRC/jarvis_engine/channels.py` |
| 3 | 1041 | `20_SRC/jarvis_engine/chat.py` |
| 3 | 151 | `20_SRC/jarvis_engine/chat_calendar.py` |
| 3 | 146 | `20_SRC/jarvis_engine/chat_gmail.py` |
| 3 | 142 | `20_SRC/jarvis_engine/chat_web.py` |
| 3 | 257 | `20_SRC/jarvis_engine/claims.py` |
| 6 | 77 | `20_SRC/jarvis_engine/claude_cli.py` |
| 13 | 964 | `20_SRC/jarvis_engine/cli.py` |
| 13 | 81 | `20_SRC/jarvis_engine/command_palette.py` |
| 13 | 85 | `20_SRC/jarvis_engine/commitments.py` |
| 8 | 439 | `20_SRC/jarvis_engine/config.py` |
| 13 | 153 | `20_SRC/jarvis_engine/connectors.py` |
| 13 | 66 | `20_SRC/jarvis_engine/contacts.py` |
| 12 | 234 | `20_SRC/jarvis_engine/control.py` |
| 3 | 42 | `20_SRC/jarvis_engine/conversation_exports.py` |
| 8 | 481 | `20_SRC/jarvis_engine/core.py` |
| 13 | 47 | `20_SRC/jarvis_engine/credprobe.py` |
| 13 | 40 | `20_SRC/jarvis_engine/daily_brief.py` |
| 13 | 55 | `20_SRC/jarvis_engine/dashboard.py` |
| 8 | 431 | `20_SRC/jarvis_engine/dataroot.py` |
| 8 | 739 | `20_SRC/jarvis_engine/db.py` |
| 8 | 64 | `20_SRC/jarvis_engine/default_config.json` |
| 13 | 281 | `20_SRC/jarvis_engine/digest.py` |
| 13 | 46 | `20_SRC/jarvis_engine/drive_connector.py` |
| 7 | 159 | `20_SRC/jarvis_engine/event_loop.py` |
| 13 | 155 | `20_SRC/jarvis_engine/file_inbox.py` |
| 4 | 137 | `20_SRC/jarvis_engine/gmail_api_transport.py` |
| 4 | 836 | `20_SRC/jarvis_engine/gmail_oauth.py` |
| 4 | 543 | `20_SRC/jarvis_engine/gmail_triage.py` |
| 4 | 70 | `20_SRC/jarvis_engine/gmail_triage_mcp.py` |
| 4 | 746 | `20_SRC/jarvis_engine/gmail_workflows.py` |
| 13 | 378 | `20_SRC/jarvis_engine/google_calendar.py` |
| 1 | 409 | `20_SRC/jarvis_engine/grants.py` |
| 12 | 45 | `20_SRC/jarvis_engine/heartbeat.py` |
| 8 | 100 | `20_SRC/jarvis_engine/home_time.py` |
| 13 | 75 | `20_SRC/jarvis_engine/idea_execution.py` |
| 13 | 37 | `20_SRC/jarvis_engine/job_checkpoint.py` |
| 12 | 179 | `20_SRC/jarvis_engine/jobobject.py` |
| 8 | 243 | `20_SRC/jarvis_engine/keystore.py` |
| 13 | 100 | `20_SRC/jarvis_engine/knowledge_library.py` |
| 6 | 102 | `20_SRC/jarvis_engine/lanes.py` |
| 13 | 199 | `20_SRC/jarvis_engine/launcher.py` |
| 13 | 28 | `20_SRC/jarvis_engine/local.py` |
| 13 | 313 | `20_SRC/jarvis_engine/local_context_mcp.py` |
| 7 | 309 | `20_SRC/jarvis_engine/mail_watch.py` |
| 8 | 305 | `20_SRC/jarvis_engine/memory.py` |
| 7 | 173 | `20_SRC/jarvis_engine/notifications.py` |
| 6 | 466 | `20_SRC/jarvis_engine/ollama.py` |
| 13 | 197 | `20_SRC/jarvis_engine/openai_compat.py` |
| 12 | 324 | `20_SRC/jarvis_engine/outbound.py` |
| 13 | 60 | `20_SRC/jarvis_engine/page_requests.py` |
| 12 | 59 | `20_SRC/jarvis_engine/pause.py` |
| 1 | 174 | `20_SRC/jarvis_engine/permissions.py` |
| 7 | 106 | `20_SRC/jarvis_engine/personal_memory.py` |
| 7 | 279 | `20_SRC/jarvis_engine/personal_tasks.py` |
| 13 | 144 | `20_SRC/jarvis_engine/pilot.py` |
| 2 | 269 | `20_SRC/jarvis_engine/planner.py` |
| 13 | 144 | `20_SRC/jarvis_engine/production.py` |
| 13 | 96 | `20_SRC/jarvis_engine/profiles.py` |
| 13 | 142 | `20_SRC/jarvis_engine/project_changes.py` |
| 13 | 239 | `20_SRC/jarvis_engine/project_dispatch.py` |
| 13 | 29 | `20_SRC/jarvis_engine/project_dispatch_bridge.ps1` |
| 13 | 330 | `20_SRC/jarvis_engine/project_guard.py` |
| 13 | 95 | `20_SRC/jarvis_engine/project_process.py` |
| 6 | 81 | `20_SRC/jarvis_engine/provider_credentials.py` |
| 6 | 32 | `20_SRC/jarvis_engine/providers.py` |
| 5 | 71 | `20_SRC/jarvis_engine/public_fetch.py` |
| 5 | 219 | `20_SRC/jarvis_engine/query_privacy.py` |
| 11 | 258 | `20_SRC/jarvis_engine/registry.json` |
| 11 | 459 | `20_SRC/jarvis_engine/registry.py` |
| 11 | 100 | `20_SRC/jarvis_engine/release.py` |
| 8 | 10 | `20_SRC/jarvis_engine/release_policy.py` |
| 4 | 63 | `20_SRC/jarvis_engine/reply_drafts.py` |
| 3 | 124 | `20_SRC/jarvis_engine/report.py` |
| 5 | 87 | `20_SRC/jarvis_engine/research.py` |
| 5 | 406 | `20_SRC/jarvis_engine/research_desk.py` |
| 13 | 28 | `20_SRC/jarvis_engine/run_jarvis.py` |
| 12 | 135 | `20_SRC/jarvis_engine/scheduler.py` |
| 5 | 275 | `20_SRC/jarvis_engine/searxng_builtin.py` |
| 5 | 82 | `20_SRC/jarvis_engine/searxng_local.py` |
| 13 | 83 | `20_SRC/jarvis_engine/secretscan.py` |
| 13 | 136 | `20_SRC/jarvis_engine/selfcheck.py` |
| 4 | 164 | `20_SRC/jarvis_engine/send_cards.py` |
| 13 | 337 | `20_SRC/jarvis_engine/skills.py` |
| 2 | 229 | `20_SRC/jarvis_engine/subagents.py` |
| 12 | 299 | `20_SRC/jarvis_engine/supervisor.py` |
| 2 | 286 | `20_SRC/jarvis_engine/task_record.py` |
| 13 | 80 | `20_SRC/jarvis_engine/tasks.py` |
| 2 | 274 | `20_SRC/jarvis_engine/team.py` |
| 13 | 112 | `20_SRC/jarvis_engine/trace.py` |
| 13 | 136 | `20_SRC/jarvis_engine/training.py` |
| 13 | 111 | `20_SRC/jarvis_engine/tree.py` |
| 5 | 153 | `20_SRC/jarvis_engine/universal_search.py` |
| 13 | 59 | `20_SRC/jarvis_engine/useful_now.py` |
| 13 | 123 | `20_SRC/jarvis_engine/voice.py` |
| 13 | 26 | `20_SRC/jarvis_engine/watcher_state.py` |
| 12 | 146 | `20_SRC/jarvis_engine/worker.py` |
| 8 | 221 | `20_SRC/jarvis_engine/worker_config.py` |
| 6 | 362 | `20_SRC/jarvis_engine/wrapper.py` |
| 9 | 168 | `20_SRC/jarvis_gui/README.md` |
| 9 | 6 | `20_SRC/jarvis_gui/__init__.py` |
| 9 | 55 | `20_SRC/jarvis_gui/__main__.py` |
| 9 | 168 | `20_SRC/jarvis_gui/about.py` |
| 9 | 1035 | `20_SRC/jarvis_gui/collect.py` |
| 9 | 7 | `20_SRC/jarvis_gui/guard.py` |
| 9 | 583 | `20_SRC/jarvis_gui/plain.py` |
| 9 | 161 | `20_SRC/jarvis_gui/plainfields.py` |
| 9 | 336 | `20_SRC/jarvis_gui/private_access.py` |
| 9 | 2907 | `20_SRC/jarvis_gui/runtime.py` |
| 9 | 1033 | `20_SRC/jarvis_gui/server.py` |
| 9 | 252 | `20_SRC/jarvis_gui/sphere.py` |
| 10 | 69 | `20_SRC/jarvis_gui/static/about.js` |
| 10 | 632 | `20_SRC/jarvis_gui/static/agent-console.js` |
| 10 | 199 | `20_SRC/jarvis_gui/static/agents.js` |
| 10 | 198 | `20_SRC/jarvis_gui/static/alerts.js` |
| 10 | 553 | `20_SRC/jarvis_gui/static/app.css` |
| 10 | 949 | `20_SRC/jarvis_gui/static/app.js` |
| 10 | 217 | `20_SRC/jarvis_gui/static/approvals.js` |
| 10 | 53 | `20_SRC/jarvis_gui/static/automations.js` |
| 10 | 4 | `20_SRC/jarvis_gui/static/backup-center.js` |
| 10 | 72 | `20_SRC/jarvis_gui/static/calls.js` |
| 10 | 74 | `20_SRC/jarvis_gui/static/camera.js` |
| 10 | 10 | `20_SRC/jarvis_gui/static/capture.js` |
| 10 | 322 | `20_SRC/jarvis_gui/static/chat.js` |
| 10 | 13 | `20_SRC/jarvis_gui/static/commitments.js` |
| 10 | 12 | `20_SRC/jarvis_gui/static/contacts.js` |
| 10 | 430 | `20_SRC/jarvis_gui/static/controls.js` |
| 10 | 84 | `20_SRC/jarvis_gui/static/doctor.js` |
| 10 | 8 | `20_SRC/jarvis_gui/static/file-inbox.js` |
| 10 | 80 | `20_SRC/jarvis_gui/static/filters.js` |
| 10 | 8 | `20_SRC/jarvis_gui/static/fonts.css` |
| 15 | 865 | `20_SRC/jarvis_gui/static/fonts/IBMPlexMono-Medium.ttf` |
| 10 | 93 | `20_SRC/jarvis_gui/static/fonts/IBMPlexMono-OFL.txt` |
| 15 | 833 | `20_SRC/jarvis_gui/static/fonts/IBMPlexMono-Regular.ttf` |
| 10 | 93 | `20_SRC/jarvis_gui/static/fonts/Manrope-OFL.txt` |
| 15 | 473 | `20_SRC/jarvis_gui/static/fonts/Manrope-wght.ttf` |
| 10 | 153 | `20_SRC/jarvis_gui/static/holosphere-workspaces.js` |
| 10 | 1 | `20_SRC/jarvis_gui/static/icon.svg` |
| 10 | 11 | `20_SRC/jarvis_gui/static/idea-execution.js` |
| 10 | 388 | `20_SRC/jarvis_gui/static/index.html` |
| 15 | 50 | `20_SRC/jarvis_gui/static/jarvis.ico` |
| 10 | 21 | `20_SRC/jarvis_gui/static/local-context.js` |
| 10 | 134 | `20_SRC/jarvis_gui/static/memory.js` |
| 10 | 105 | `20_SRC/jarvis_gui/static/notifications.js` |
| 10 | 284 | `20_SRC/jarvis_gui/static/palette.js` |
| 10 | 42 | `20_SRC/jarvis_gui/static/personal-tasks.js` |
| 10 | 82 | `20_SRC/jarvis_gui/static/project-dispatch.js` |
| 10 | 251 | `20_SRC/jarvis_gui/static/providers.js` |
| 10 | 10 | `20_SRC/jarvis_gui/static/reply-drafts.js` |
| 10 | 104 | `20_SRC/jarvis_gui/static/research-desk.js` |
| 10 | 15 | `20_SRC/jarvis_gui/static/search.js` |
| 10 | 474 | `20_SRC/jarvis_gui/static/settings.js` |
| 10 | 98 | `20_SRC/jarvis_gui/static/shell.css` |
| 10 | 162 | `20_SRC/jarvis_gui/static/shell.js` |
| 10 | 115 | `20_SRC/jarvis_gui/static/skills.js` |
| 10 | 359 | `20_SRC/jarvis_gui/static/sphere-core.js` |
| 10 | 84 | `20_SRC/jarvis_gui/static/sphere.css` |
| 10 | 1359 | `20_SRC/jarvis_gui/static/sphere.js` |
| 10 | 14 | `20_SRC/jarvis_gui/static/system-monitor.css` |
| 10 | 245 | `20_SRC/jarvis_gui/static/system-monitor.js` |
| 10 | 146 | `20_SRC/jarvis_gui/static/theme.css` |
| 10 | 194 | `20_SRC/jarvis_gui/static/ui.css` |
| 10 | 323 | `20_SRC/jarvis_gui/static/ui.js` |
| 10 | 104 | `20_SRC/jarvis_gui/static/useful-now.js` |
| 15 | 21 | `20_SRC/jarvis_gui/static/vendor/three.LICENSE.txt` |
| 15 | 6 | `20_SRC/jarvis_gui/static/vendor/three.module.min.js` |
| 10 | 69 | `20_SRC/jarvis_gui/static/voice.js` |
| 10 | 157 | `20_SRC/jarvis_gui/static/worker-console.js` |
| 9 | 243 | `20_SRC/jarvis_gui/telemetry.py` |
| 9 | 106 | `20_SRC/jarvis_gui/terminal.py` |
| 9 | 64 | `20_SRC/jarvis_gui/timeline.py` |
| 9 | 162 | `20_SRC/jarvis_gui/windows_telemetry.py` |
| 12 | 3 | `20_SRC/jarvis_services/__init__.py` |
| 12 | 51 | `20_SRC/jarvis_services/acceptance_fixture.py` |
| 12 | 149 | `20_SRC/jarvis_services/aitools_watcher.py` |
| 12 | 89 | `20_SRC/jarvis_services/base.py` |
| 12 | 109 | `20_SRC/jarvis_services/dashboard.py` |
| 12 | 66 | `20_SRC/jarvis_services/mount.py` |
| 12 | 3 | `20_SRC/jarvis_services/prospecting/__init__.py` |
| 12 | 117 | `20_SRC/jarvis_services/prospecting/finder.py` |
| 12 | 197 | `20_SRC/jarvis_services/prospecting/manager.py` |
| 12 | 64 | `20_SRC/jarvis_services/prospecting/pitch.py` |
| 12 | 350 | `20_SRC/jarvis_services/prospecting/sample.py` |
| 12 | 117 | `20_SRC/jarvis_services/prospecting/scoring.py` |
| 12 | 107 | `20_SRC/jarvis_services/prospecting/sources.py` |
| 12 | 60 | `20_SRC/jarvis_services/prospecting/work.py` |
| 12 | 60 | `20_SRC/jarvis_services/prospecting_manager.py` |
| 5 | 81 | `20_SRC/jarvis_services/research_agent.py` |
| 12 | 89 | `20_SRC/jarvis_services/sample_maker.py` |
| 5 | 210 | `20_SRC/jarvis_services/searxng.py` |
| 12 | 70 | `20_SRC/jarvis_services/site_finder.py` |
| 12 | 195 | `20_SRC/jarvis_tray/jarvis-tray-lib.ps1` |
| 12 | 174 | `20_SRC/jarvis_tray/jarvis-tray.ps1` |
| 13 | 26 | `20_SRC/main.py` |
| 15 | 1 | `20_SRC/psutil-7.2.2.dist-info/INSTALLER` |
| 15 | 29 | `20_SRC/psutil-7.2.2.dist-info/LICENSE` |
| 15 | 542 | `20_SRC/psutil-7.2.2.dist-info/METADATA` |
| 15 | 28 | `20_SRC/psutil-7.2.2.dist-info/RECORD` |
| 15 | 0 | `20_SRC/psutil-7.2.2.dist-info/REQUESTED` |
| 15 | 5 | `20_SRC/psutil-7.2.2.dist-info/WHEEL` |
| 15 | 1 | `20_SRC/psutil-7.2.2.dist-info/top_level.txt` |
| 15 | 2485 | `20_SRC/psutil/__init__.py` |
| 15 | 861 | `20_SRC/psutil/_common.py` |
| 15 | 429 | `20_SRC/psutil/_ntuples.py` |
| 15 | 546 | `20_SRC/psutil/_psaix.py` |
| 15 | 904 | `20_SRC/psutil/_psbsd.py` |
| 15 | 2269 | `20_SRC/psutil/_pslinux.py` |
| 15 | 549 | `20_SRC/psutil/_psosx.py` |
| 15 | 363 | `20_SRC/psutil/_psposix.py` |
| 15 | 704 | `20_SRC/psutil/_pssunos.py` |
| 15 | 92 | `20_SRC/psutil/_psutil_windows.pyd` |
| 15 | 1096 | `20_SRC/psutil/_pswindows.py` |
| 13 | 5 | `20_SRC/skills/__init__.py` |
| 13 | 26 | `20_SRC/skills/base.py` |
| 13 | 0 | `20_SRC/skills/tracker/__init__.py` |
| 13 | 95 | `20_SRC/skills/tracker/skill.py` |
| 11 | 238 | `30_SCRIPTS/Install-Jarvis.cmd` |
| 11 | 73 | `30_SCRIPTS/README.md` |
| 11 | 224 | `30_SCRIPTS/bootstrap-jarvis.ps1` |
| 11 | 63 | `30_SCRIPTS/build_install_cmd.py` |
| 14 | 123 | `30_SCRIPTS/check-ai.ps1` |
| 5 | 32 | `30_SCRIPTS/check-tls.ps1` |
| 5 | 68 | `30_SCRIPTS/check_tls.py` |
| 11 | 32 | `30_SCRIPTS/deploy-jarvis.ps1` |
| 11 | 41 | `30_SCRIPTS/download_piper_voice.py` |
| 11 | 31 | `30_SCRIPTS/install-jarvis-task.ps1` |
| 11 | 146 | `30_SCRIPTS/install-jarvis.ps1` |
| 5 | 47 | `30_SCRIPTS/install-searxng.ps1` |
| 11 | 243 | `30_SCRIPTS/jarvis-backup-lib.ps1` |
| 11 | 483 | `30_SCRIPTS/jarvis-deploy-lib.ps1` |
| 11 | 653 | `30_SCRIPTS/jarvis-install-lib.ps1` |
| 11 | 58 | `30_SCRIPTS/jarvis-secrets-lib.ps1` |
| 11 | 75 | `30_SCRIPTS/jarvis-suite-lib.ps1` |
| 11 | 65 | `30_SCRIPTS/jarvis-task-lib.ps1` |
| 11 | 1169 | `30_SCRIPTS/jarvis_release.py` |
| 14 | 107 | `30_SCRIPTS/make_jarvis_icon.py` |
| 14 | 52 | `30_SCRIPTS/make_test_tracker.py` |
| 11 | 92 | `30_SCRIPTS/manager-recovery.py` |
| 11 | 52 | `30_SCRIPTS/probe-credential-store.ps1` |
| 11 | 83 | `30_SCRIPTS/release-class-policy.json` |
| 11 | 57 | `30_SCRIPTS/repin_services.py` |
| 11 | 6 | `30_SCRIPTS/requirements-dev-venv.txt` |
| 4 | 25 | `30_SCRIPTS/requirements-gmail-triage-win-py312.lock` |
| 11 | 3 | `30_SCRIPTS/requirements-monitor-win-py312.lock` |
| 5 | 850 | `30_SCRIPTS/requirements-searxng-win-py312.lock` |
| 11 | 92 | `30_SCRIPTS/restore-jarvis.ps1` |
| 11 | 29 | `30_SCRIPTS/rollback-jarvis.ps1` |
| 11 | 21 | `30_SCRIPTS/run-d91-combined.ps1` |
| 11 | 96 | `30_SCRIPTS/run-gui-alpha.ps1` |
| 11 | 87 | `30_SCRIPTS/run-test-suite.ps1` |
| 5 | 152 | `30_SCRIPTS/searxng_provision.py` |
| 11 | 22 | `30_SCRIPTS/send-test-alert.ps1` |
| 11 | 91 | `30_SCRIPTS/set-alert-secrets.ps1` |
| 11 | 104 | `30_SCRIPTS/set-backup-key.ps1` |
| 11 | 100 | `30_SCRIPTS/set-provider-key.ps1` |
| 14 | 294 | `30_SCRIPTS/setup-dev-venv.ps1` |
| 11 | 73 | `30_SCRIPTS/take-a109-screens.ps1` |
| 11 | 58 | `30_SCRIPTS/take-ui-screens.ps1` |
| 14 | 70 | `30_SCRIPTS/test_stt.py` |
| 14 | 50 | `30_SCRIPTS/test_tts.py` |
| 11 | 27 | `30_SCRIPTS/uninstall-jarvis-task.ps1` |
| 14 | 113 | `30_SCRIPTS/v1120_checkpoint_a.py` |
| 14 | 136 | `30_SCRIPTS/v1120_checkpoint_b_dev.py` |
| 14 | 16 | `30_SCRIPTS/v1120_cpb_peek.py` |
| 14 | 167 | `30_SCRIPTS/v1120_s3_live_readonly.py` |
| 14 | 151 | `30_SCRIPTS/v1120_tool_reliability.py` |
| 4 | 21 | `30_SCRIPTS/write-gmail-wheel-lock.ps1` |
| 12 | 93 | `40_TESTS/alert_support.py` |
| 14 | 15 | `40_TESTS/bench/general.json` |
| 14 | 11 | `40_TESTS/bench/prospecting.json` |
| 10 | 307 | `40_TESTS/browser_support.py` |
| 14 | 90 | `40_TESTS/check_ps_commands.ps1` |
| 14 | 90 | `40_TESTS/demo_fullrun.py` |
| 14 | 62 | `40_TESTS/demo_step3.py` |
| 11 | 102 | `40_TESTS/deploy_support.py` |
| 14 | 224 | `40_TESTS/engine_support.py` |
| 14 | 129 | `40_TESTS/fullrun_fixtures.py` |
| 14 | 88 | `40_TESTS/golive_simulation.py` |
| 11 | 48 | `40_TESTS/install_real_snapshot.ps1` |
| 14 | 1 | `40_TESTS/legacy/__init__.py` |
| 14 | 655 | `40_TESTS/legacy/test_legacy_characterization.py` |
| 14 | 59 | `40_TESTS/ps51_module_path_probe.ps1` |
| 12 | 316 | `40_TESTS/runtime_support.py` |
| 12 | 126 | `40_TESTS/soak_fullrun.py` |
| 12 | 105 | `40_TESTS/soak_step3.py` |
| 12 | 168 | `40_TESTS/soak_step4.py` |
| 12 | 134 | `40_TESTS/soak_step5.py` |
| 12 | 101 | `40_TESTS/stress_first_access.py` |
| 2 | 181 | `40_TESTS/team_support.py` |
| 11 | 193 | `40_TESTS/test_a106_release_names.py` |
| 14 | 276 | `40_TESTS/test_a107_wording.py` |
| 11 | 144 | `40_TESTS/test_a108_restore.py` |
| 10 | 86 | `40_TESTS/test_a109_app_window.py` |
| 14 | 532 | `40_TESTS/test_a109_local_ai.py` |
| 10 | 216 | `40_TESTS/test_a109_sphere_browser.py` |
| 10 | 137 | `40_TESTS/test_a109_sphere_core.py` |
| 10 | 78 | `40_TESTS/test_a109c_gui.py` |
| 14 | 419 | `40_TESTS/test_a109c_local_ai.py` |
| 10 | 363 | `40_TESTS/test_a109d_corrections.py` |
| 10 | 74 | `40_TESTS/test_a109e_corrections.py` |
| 14 | 249 | `40_TESTS/test_acceptance.py` |
| 14 | 96 | `40_TESTS/test_account_boundaries.py` |
| 2 | 196 | `40_TESTS/test_agent_gmail.py` |
| 2 | 200 | `40_TESTS/test_agent_management.py` |
| 2 | 327 | `40_TESTS/test_agents.py` |
| 12 | 74 | `40_TESTS/test_alert_commands.py` |
| 12 | 84 | `40_TESTS/test_alert_restart_text.py` |
| 12 | 137 | `40_TESTS/test_alert_sinks.py` |
| 12 | 128 | `40_TESTS/test_alerts_dispatch_bounds.py` |
| 12 | 148 | `40_TESTS/test_alerts_escalation.py` |
| 12 | 143 | `40_TESTS/test_alerts_model.py` |
| 12 | 127 | `40_TESTS/test_alerts_policy.py` |
| 1 | 319 | `40_TESTS/test_approval_queue.py` |
| 14 | 29 | `40_TESTS/test_automations.py` |
| 10 | 32 | `40_TESTS/test_automations_browser.py` |
| 11 | 428 | `40_TESTS/test_backup.py` |
| 11 | 52 | `40_TESTS/test_backup_center.py` |
| 10 | 46 | `40_TESTS/test_backup_center_browser.py` |
| 11 | 250 | `40_TESTS/test_backup_failures.py` |
| 11 | 125 | `40_TESTS/test_backup_ps.py` |
| 11 | 149 | `40_TESTS/test_backup_scripts.ps1` |
| 11 | 106 | `40_TESTS/test_backup_snapshot_guard.py` |
| 14 | 212 | `40_TESTS/test_bench_calls.py` |
| 11 | 95 | `40_TESTS/test_bootstrap.py` |
| 11 | 130 | `40_TESTS/test_bootstrap_scripts.ps1` |
| 6 | 359 | `40_TESTS/test_brain.py` |
| 6 | 345 | `40_TESTS/test_brain_providers.py` |
| 3 | 257 | `40_TESTS/test_brief_gui_answer.py` |
| 10 | 355 | `40_TESTS/test_browser_support.py` |
| 10 | 36 | `40_TESTS/test_calendar_browser.py` |
| 13 | 58 | `40_TESTS/test_calendar_connector.py` |
| 13 | 331 | `40_TESTS/test_calendar_production.py` |
| 14 | 36 | `40_TESTS/test_camera_lifecycle.js` |
| 13 | 33 | `40_TESTS/test_capture.py` |
| 10 | 34 | `40_TESTS/test_capture_browser.py` |
| 14 | 128 | `40_TESTS/test_channels_email.py` |
| 14 | 119 | `40_TESTS/test_channels_push.py` |
| 3 | 157 | `40_TESTS/test_chat_calendar.py` |
| 3 | 250 | `40_TESTS/test_chat_gmail.py` |
| 14 | 142 | `40_TESTS/test_check_ai.py` |
| 5 | 45 | `40_TESTS/test_cited_research.py` |
| 14 | 76 | `40_TESTS/test_command_palette.py` |
| 14 | 41 | `40_TESTS/test_commitments.py` |
| 13 | 142 | `40_TESTS/test_connectors.py` |
| 13 | 36 | `40_TESTS/test_contacts.py` |
| 10 | 38 | `40_TESTS/test_contacts_browser.py` |
| 14 | 448 | `40_TESTS/test_core_cleanup.py` |
| 14 | 128 | `40_TESTS/test_core_event_retention.py` |
| 13 | 77 | `40_TESTS/test_d39_new_project.py` |
| 9 | 466 | `40_TESTS/test_dashboard_service.py` |
| 11 | 192 | `40_TESTS/test_deploy.py` |
| 11 | 197 | `40_TESTS/test_deploy_containment.py` |
| 11 | 111 | `40_TESTS/test_deploy_ps.py` |
| 11 | 212 | `40_TESTS/test_deploy_recovery.ps1` |
| 11 | 38 | `40_TESTS/test_deploy_recovery_ps.py` |
| 11 | 151 | `40_TESTS/test_deploy_scripts.ps1` |
| 11 | 104 | `40_TESTS/test_deploy_switch.py` |
| 14 | 196 | `40_TESTS/test_digest.py` |
| 14 | 122 | `40_TESTS/test_digest_pending.py` |
| 13 | 33 | `40_TESTS/test_drive_connector.py` |
| 14 | 133 | `40_TESTS/test_engine_caps.py` |
| 6 | 173 | `40_TESTS/test_engine_claude.py` |
| 14 | 134 | `40_TESTS/test_engine_cleanup.py` |
| 8 | 167 | `40_TESTS/test_engine_config.py` |
| 8 | 340 | `40_TESTS/test_engine_dataroot.py` |
| 8 | 340 | `40_TESTS/test_engine_db.py` |
| 9 | 119 | `40_TESTS/test_engine_http.py` |
| 1 | 123 | `40_TESTS/test_engine_injection.py` |
| 8 | 189 | `40_TESTS/test_engine_keys.py` |
| 8 | 90 | `40_TESTS/test_engine_keystore.py` |
| 6 | 95 | `40_TESTS/test_engine_lanes.py` |
| 8 | 43 | `40_TESTS/test_engine_pause.py` |
| 14 | 80 | `40_TESTS/test_engine_trace.py` |
| 6 | 456 | `40_TESTS/test_engine_wrapper.py` |
| 11 | 231 | `40_TESTS/test_expedited_local_install.py` |
| 13 | 51 | `40_TESTS/test_file_inbox.py` |
| 10 | 35 | `40_TESTS/test_file_inbox_browser.py` |
| 14 | 35 | `40_TESTS/test_fullrun_demo.py` |
| 4 | 501 | `40_TESTS/test_gmail_production.py` |
| 4 | 41 | `40_TESTS/test_gmail_review_browser.py` |
| 4 | 325 | `40_TESTS/test_gmail_triage.py` |
| 4 | 496 | `40_TESTS/test_gmail_workflows.py` |
| 1 | 238 | `40_TESTS/test_gui_approvals.py` |
| 10 | 446 | `40_TESTS/test_gui_collect.py` |
| 10 | 133 | `40_TESTS/test_gui_collect_batch.py` |
| 10 | 364 | `40_TESTS/test_gui_d20.py` |
| 10 | 273 | `40_TESTS/test_gui_fixpass.py` |
| 9 | 224 | `40_TESTS/test_gui_guard.py` |
| 10 | 90 | `40_TESTS/test_gui_health_tile.py` |
| 9 | 268 | `40_TESTS/test_gui_live.py` |
| 10 | 369 | `40_TESTS/test_gui_plain.py` |
| 10 | 20 | `40_TESTS/test_gui_readme_wording.py` |
| 9 | 282 | `40_TESTS/test_gui_runtime.py` |
| 9 | 67 | `40_TESTS/test_gui_server_backlog.py` |
| 10 | 127 | `40_TESTS/test_gui_step4.py` |
| 10 | 285 | `40_TESTS/test_gui_terminal.py` |
| 10 | 272 | `40_TESTS/test_gui_turn.py` |
| 10 | 135 | `40_TESTS/test_gui_ui_round.py` |
| 10 | 610 | `40_TESTS/test_gui_v02.py` |
| 14 | 49 | `40_TESTS/test_guided_creation.py` |
| 14 | 120 | `40_TESTS/test_health_age.py` |
| 12 | 109 | `40_TESTS/test_heartbeat.py` |
| 14 | 113 | `40_TESTS/test_holo_about.py` |
| 14 | 38 | `40_TESTS/test_home_time.py` |
| 14 | 39 | `40_TESTS/test_idea_execution.py` |
| 10 | 37 | `40_TESTS/test_idea_execution_browser.py` |
| 11 | 77 | `40_TESTS/test_install_ps.py` |
| 11 | 163 | `40_TESTS/test_install_real_dryrun.py` |
| 11 | 288 | `40_TESTS/test_install_scripts.ps1` |
| 12 | 111 | `40_TESTS/test_job_checkpoints.py` |
| 12 | 45 | `40_TESTS/test_job_recovery.py` |
| 14 | 99 | `40_TESTS/test_local_context_mcp.py` |
| 14 | 69 | `40_TESTS/test_local_context_production.py` |
| 6 | 340 | `40_TESTS/test_local_lane.py` |
| 14 | 93 | `40_TESTS/test_manager_creation_atomic.py` |
| 11 | 196 | `40_TESTS/test_manager_release.py` |
| 7 | 269 | `40_TESTS/test_memory.py` |
| 7 | 96 | `40_TESTS/test_memory_exports_skills.py` |
| 7 | 150 | `40_TESTS/test_notifications.py` |
| 7 | 131 | `40_TESTS/test_notifications_browser.py` |
| 1 | 661 | `40_TESTS/test_outbound_cap.py` |
| 14 | 276 | `40_TESTS/test_outbound_deadlines.py` |
| 14 | 358 | `40_TESTS/test_outbound_inventory.py` |
| 14 | 54 | `40_TESTS/test_owned_dispatch_process.py` |
| 14 | 118 | `40_TESTS/test_p08_gate_module_path.py` |
| 10 | 67 | `40_TESTS/test_palette_browser.py` |
| 7 | 152 | `40_TESTS/test_personal_tasks.py` |
| 7 | 83 | `40_TESTS/test_personal_tasks_browser.py` |
| 13 | 66 | `40_TESTS/test_pilot_source.py` |
| 9 | 359 | `40_TESTS/test_private_access.py` |
| 9 | 132 | `40_TESTS/test_private_access_browser.py` |
| 9 | 92 | `40_TESTS/test_private_access_burst.py` |
| 9 | 91 | `40_TESTS/test_private_access_read_budget.py` |
| 9 | 334 | `40_TESTS/test_private_activation.py` |
| 14 | 226 | `40_TESTS/test_profiles.py` |
| 13 | 187 | `40_TESTS/test_project_changes.py` |
| 13 | 30 | `40_TESTS/test_project_content.py` |
| 13 | 115 | `40_TESTS/test_project_dispatch.py` |
| 13 | 185 | `40_TESTS/test_project_document_security.py` |
| 13 | 80 | `40_TESTS/test_project_guard_list_md.py` |
| 6 | 121 | `40_TESTS/test_providers_gui.py` |
| 14 | 85 | `40_TESTS/test_ps_commands.py` |
| 4 | 37 | `40_TESTS/test_reply_drafts.py` |
| 4 | 34 | `40_TESTS/test_reply_drafts_browser.py` |
| 5 | 186 | `40_TESTS/test_research.py` |
| 5 | 163 | `40_TESTS/test_research_desk.py` |
| 5 | 109 | `40_TESTS/test_research_desk_browser.py` |
| 11 | 113 | `40_TESTS/test_restore_note.py` |
| 11 | 130 | `40_TESTS/test_rollback_expected.ps1` |
| 11 | 142 | `40_TESTS/test_rollback_expected_ps.py` |
| 1 | 117 | `40_TESTS/test_runtime_actionlog.py` |
| 1 | 82 | `40_TESTS/test_runtime_approvals.py` |
| 12 | 150 | `40_TESTS/test_runtime_cli.py` |
| 12 | 107 | `40_TESTS/test_runtime_core.py` |
| 12 | 104 | `40_TESTS/test_runtime_inherited.py` |
| 12 | 78 | `40_TESTS/test_runtime_jobobject.py` |
| 12 | 162 | `40_TESTS/test_runtime_killswitch.py` |
| 12 | 207 | `40_TESTS/test_runtime_pin.py` |
| 12 | 114 | `40_TESTS/test_runtime_policy.py` |
| 12 | 242 | `40_TESTS/test_runtime_registry.py` |
| 12 | 125 | `40_TESTS/test_runtime_scheduler.py` |
| 12 | 133 | `40_TESTS/test_runtime_selfcheck.py` |
| 12 | 200 | `40_TESTS/test_runtime_supervisor.py` |
| 7 | 312 | `40_TESTS/test_runtime_watcher.py` |
| 13 | 415 | `40_TESTS/test_sample_maker.py` |
| 11 | 85 | `40_TESTS/test_secrets_ps.py` |
| 14 | 81 | `40_TESTS/test_secrets_scripts.ps1` |
| 14 | 164 | `40_TESTS/test_setup_dev_venv.ps1` |
| 13 | 195 | `40_TESTS/test_site_finder.py` |
| 10 | 68 | `40_TESTS/test_situation_browser.py` |
| 13 | 257 | `40_TESTS/test_skills.py` |
| 14 | 26 | `40_TESTS/test_source_warnings.py` |
| 14 | 20 | `40_TESTS/test_sp_process.ps1` |
| 10 | 352 | `40_TESTS/test_sphere.py` |
| 3 | 265 | `40_TESTS/test_sphere_chat.py` |
| 10 | 203 | `40_TESTS/test_sphere_controls.py` |
| 10 | 413 | `40_TESTS/test_sphere_corrections.py` |
| 1 | 502 | `40_TESTS/test_sphere_grants.py` |
| 10 | 99 | `40_TESTS/test_sphere_refresh_browser.py` |
| 10 | 133 | `40_TESTS/test_sphere_vendor.py` |
| 14 | 193 | `40_TESTS/test_step2_gates.py` |
| 14 | 121 | `40_TESTS/test_step4_e2e.py` |
| 14 | 252 | `40_TESTS/test_step5_e2e.py` |
| 14 | 44 | `40_TESTS/test_suite_count.py` |
| 11 | 120 | `40_TESTS/test_suite_runner.ps1` |
| 11 | 45 | `40_TESTS/test_suite_runner_ps.py` |
| 10 | 222 | `40_TESTS/test_system_monitor.py` |
| 10 | 221 | `40_TESTS/test_system_monitor_browser.py` |
| 10 | 39 | `40_TESTS/test_system_monitor_packaging.py` |
| 14 | 49 | `40_TESTS/test_task_ps.py` |
| 11 | 61 | `40_TESTS/test_task_scripts.ps1` |
| 13 | 144 | `40_TESTS/test_tasks.py` |
| 2 | 134 | `40_TESTS/test_team_cli.py` |
| 2 | 280 | `40_TESTS/test_team_manager.py` |
| 2 | 262 | `40_TESTS/test_team_runtime.py` |
| 5 | 278 | `40_TESTS/test_tls_trust.py` |
| 13 | 151 | `40_TESTS/test_training.py` |
| 14 | 49 | `40_TESTS/test_tray_ps.py` |
| 14 | 209 | `40_TESTS/test_tray_scripts.ps1` |
| 14 | 43 | `40_TESTS/test_unittest_summary_ps.py` |
| 5 | 45 | `40_TESTS/test_universal_search_browser.py` |
| 5 | 76 | `40_TESTS/test_universal_search_library.py` |
| 14 | 213 | `40_TESTS/test_useful_now.py` |
| 2 | 220 | `40_TESTS/test_v1120_r5.py` |
| 14 | 661 | `40_TESTS/test_v1120_s1.py` |
| 14 | 465 | `40_TESTS/test_v1120_s1_fix.py` |
| 14 | 551 | `40_TESTS/test_v1120_s1_fix2.py` |
| 14 | 844 | `40_TESTS/test_v1120_s2.py` |
| 5 | 483 | `40_TESTS/test_v1120_s2_searxng.py` |
| 2 | 1217 | `40_TESTS/test_v1120_s3.py` |
| 2 | 170 | `40_TESTS/test_v1120_s3_perf.py` |
| 14 | 429 | `40_TESTS/test_v1120_s4.py` |
| 13 | 62 | `40_TESTS/test_voice_local.py` |
| 14 | 111 | `40_TESTS/test_windows_telemetry.py` |
| 12 | 103 | `40_TESTS/test_worker_lifecycle.py` |
| 12 | 281 | `40_TESTS/test_worker_management.py` |
| 10 | 258 | `40_TESTS/test_worker_management_browser.py` |
| 5 | 324 | `40_TESTS/tls_support.py` |

## Checkpoint rule

Each part's results must name evidence for every checklist item. Unverified items are PARTIAL. Commit and push the progress file after each part before starting the next.
