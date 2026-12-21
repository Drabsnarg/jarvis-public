# Overnight feature continuation — 2026-11-09

## Installed state

- Destination: `C:\Jarvis`; current installed release is `v1.1.14`, healthy. Its `RELEASE.json` names source commit `f52ec472ce6ae63ab68a0482942e355feb44c121`, says `qualified: false`, and truthfully records the full suite, final audit, signature, OAuth consent and live Gmail acceptance as deferred/not claimed.
- Upgrade backup: `C:\Jarvis\backups\jarvis_20261109-080039_pre-v1.1.14.db` (7,122,944 bytes). The immediate previous release `v1.1.12` and requested older rollback target `v1.1.8` both pass `jarvis_release.py verify`.
- Exact rollback to the immediate prior release: `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\rollback-jarvis.ps1 -ExpectedCurrent v1.1.14 -ExpectedTarget v1.1.12`.
- `jarvis doctor`: “Result: nothing wrong”; `jarvis tray-status`: green; dashboard answers on loopback port 8765; database schema 24.

## Work completed and evidence

### System Monitor

- Production dashboard uses the pinned Windows `psutil` backend. Current installed sample reported `source=local Windows`, `state=current`, real CPU and memory percentages, advancing uptime, changing host metric samples, and 8 JARVIS health components. The packaged native extension is included and pinned.
- Focused tests previously passed for collector/runtime/API/preferences/history/packaging/lifecycle and a real Edge dashboard path. In this continuation, monitor browser and package tests also passed in the 64-test focused batch.
- A first `v1.1.10` staging omitted the native `.pyd` and was rolled back safely to `v1.1.9`; packaging was corrected and `v1.1.11` was verified healthy before task work. No such failure occurred in the current install.

### Personal Tasks and Reminders

- Separate SQLite personal-task domain (migration 23), CRUD/views, task reminder tray polling and restart recovery are installed; this is distinct from agent-process recovery tasks.
- Fake-provider live workflow on installed `v1.1.12` passed create → Useful Now card → complete → delete. After `v1.1.14` install, a second `gmail_fixture` task passed create → installed Useful Now card → complete → local delete. No Gmail request was made.
- Focused persistence, duplicate, timezone/DST, quiet-hours, missed-reminder, delivery idempotence, tray, browser workflow and Useful Now tests passed across the phase 2 and phase 3 runs.

### Local Context and Useful Now

- Production read-only stdio MCP launcher is exposed by authenticated `/api/local-context`; it exits on EOF and closes its RuntimeView. Installed launcher test returned all 10 read-only tools, no file-write/delete/command tools, and exited cleanly on EOF.
- Migration 24 stores settings; folder access is empty by default. Installed API check confirmed no configured folders and recent-files disabled. Focused fake-folder tests cover settings authorization, path allowlist, metadata-only scans, bounds, redaction, timestamps, source attribution, disabled/unavailable states and launcher tools.
- Settings and dashboard assets are served by the installed GUI. Useful Now reads real health, telemetry warnings, personal tasks, connector state, Local Context files and storage summaries; cards carry source/time/state, are deduplicated and bounded to three. No real message contents are displayed.
- `test_useful_now`, Local Context unit/API/launcher tests, task workflow, monitor dashboard/packaging, schema and release tests passed together: **64 tests run, 63 passed, 1 environment-dependent symlink test skipped**. `node --check` passed for the new Local Context and updated Useful Now scripts. `repin_services.py --check` passed.
- An additional headless Local Context settings interaction probe raced Edge virtual-time scheduling and was removed; it is not counted as passing evidence. Its authenticated API, static asset, launcher and fake-root integration checks passed. Full interactive Settings click-through in the installed GUI remains unverified.

## Commits and push

All commits are on `origin/main`:

- `f891d61` Wire production Windows system monitor
- `b775feb` Include psutil Windows metrics extension
- `a3d8f8c` Add SQLite personal tasks and tray reminders
- `f52ec47` Wire read-only Local Context and real Useful Now data

The phase 3 push succeeded (`a3d8f8c..f52ec47 main -> main`). Untracked user files `.aider.chat.history.md`, `.aider.input.history`, `.aider.tags.cache.v4/`, and `da` remain untouched.

## OAuth, qualification, and remaining scope

- Gmail has not been accessed. Gmail foundation remains locally installed; CJ must enter the Google Desktop OAuth client ID and secret in Settings → Accounts & Connectors and complete Google’s browser consent. No other step can complete that provider connection without CJ.
- Voice/camera were not activated or hardware-tested; no hardware acceptance is claimed.
- Full test suite and final audit remain deferred by CJ. This release is unqualified and unsigned; do not describe it as formally qualified.
- Other subsystems were not revisited in this feature-focused continuation: Calendar/Drive integrations, project dispatch/change workflow, backup, research/optimizer, training, prospecting/outreach, and provider-dependent Gmail remain at their prior status. Do not infer completion from presence in the repository.
- A previous local staging attempt for unused identity `v1.1.13` left `C:\Jarvis\releases\.staging-v1.1.13`. The installer refused to use it; it was inspected, confirmed to contain the `f52ec47` clone, and left untouched after cleanup was rejected. Installed `v1.1.14` is unaffected and verified. Do not reuse that identity without reviewing the staging folder.

## Next action

In Settings → Accounts & Connectors, enter the Google Desktop OAuth client ID and secret, then complete browser consent. JARVIS does not have Gmail access until this user action is done.
