# Holosphere completeness and System Monitor — builder handoff

Baseline: v1.1.2 repository `6a3074f`. CJ explicitly authorized builder source/tests/documentation changes. No package, tag, installation, deployment, running-instance access, live telemetry, private files, credentials, Protocol modification or execution-engine implementation. Existing unrelated Aider files and `da` are preserved. This is builder verification, not independent review.

## Delivered

- Inventoried every graph kind and all default identities in `10_DOCS/HOLOSPHERE_SYSTEM_MONITOR.md`. Child/shared agents retain their actual `user_agent` identity, shared editor and persistent serial queue. No new permission framework.
- Existing project/central manager/agent/worker controllers remain shared. Generic runtime workspaces now display identity, kind and bounded node-filtered Logs & history. Configuration-defined agents explicitly explain their read-only editor limitation. Fixed service/job nodes no longer display an AI training toggle. Synthetic groups explain that they do not execute or own permissions/models/lifecycle.
- System Monitor mounts in the left navigation, main dashboard tab and central manager workspace. One reference-counted browser controller and one demand-sampled provider supply all views. Preferences persist in existing `engine_state`, are validated/token-protected/logged, and propagate between mounted views.
- Utilization meters with configurable thresholds, CPU/memory trends, resource formatting, expandable hardware details, sortable/filterable Windows process table, separate actual JARVIS task/worker queue summaries and durations/history. Missing values have reasons. Loading, empty, disabled, unsupported, provider-error, transport-error and stale states are covered in real Edge.
- Default collection is disabled. A dormant Windows counter adapter consumes an explicitly authorized/enabled injected backend. Tests use only synthetic collectors/backends. Counter warm-up/reset, normalized CPU, PID reuse and omitted protected processes are handled. No new dependency is installed or imported; the adapter has a psutil-compatible interface for a future separately qualified backend.
- Only the two services whose pinned Python package closure changed (`aitools-watcher`, `dashboard`) were re-pinned using the existing tool. Registry policy and other entries are unchanged.

## Tests and evidence

All fixture temp/profile/output paths were directed into this project's `70_LOGS` with `TEMP`/`TMP`; Python bytecode disabled. Tests use disposable engine state and local fixture servers, not the running installation. New provider/adapter tests also run under the existing network/process-spawn prohibition.

Environment for commands, from project root:

```powershell
$env:PYTHONDONTWRITEBYTECODE='1'
$env:TEMP=Join-Path $PWD '70_LOGS'
$env:TMP=$env:TEMP
$env:PYTHONPATH=Join-Path $PWD '40_TESTS'
```

Broad directly affected command:

```powershell
python -B -m unittest test_windows_telemetry test_system_monitor test_system_monitor_browser test_worker_management test_worker_lifecycle test_worker_management_browser test_gui_v02 test_sphere test_sphere_controls test_sphere_corrections test_sphere_grants test_manager_release test_outbound_inventory test_runtime_registry test_runtime_pin test_project_document_security -v
```

**208 total, 207 passed, 1 skipped, no failures/errors, 72.022 seconds**, exit 0. Evidence: `70_LOGS/system_monitor_regression_final.txt`. The one skip is the existing file-symlink security case because Windows symlink privilege is unavailable; hard-link, containment, ordinary-content and race guards ran and passed.

After final monitor-meter threshold and graph-summary wording polish, reran directly affected new tests/browser, all served-JS syntax, sphere page controls and registry checks:

```powershell
python -B -m unittest test_windows_telemetry test_system_monitor test_system_monitor_browser test_gui_v02.ServedScriptSyntax test_sphere_controls.Page test_runtime_registry -v
```

**33/33 passed, 15.915 seconds**, exit 0: `70_LOGS/system_monitor_final_recheck.txt`. These overlap the broader suite; counts must not be added as unique tests. `python -I -B 30_SCRIPTS/repin_services.py --write` reported every service pin current on that final recheck. `git diff --check` passed after whitespace cleanup.

The browser evidence enumerates all **28** canvas double-click identities across root/group/project/agent/user_agent/service/job/brain/provider/AITOOLS types, including actual one-parent and two-parent agent links. Real canvas dblclick handler, raycaster, dialogs and guarded HTTP APIs run; only coordinate inspection is appended to the served module by the test-only handler. Reduced motion makes geometry deterministic. These are synthetic DOM mouse events, not physical pointer automation. Existing browser suites exercise actual agent creation, worker settings/history, lifecycle and recovery persistence.

Monitor browser assertions: three simultaneous views, saved refresh preferences propagated to all, process sort/filter, unit/missing formatting, real trend SVG, internal queue records, stale/provider/transport errors, disabled/empty state, narrow layout, idempotent view cleanup and no further monitor requests after the last close. Zero recorded browser errors. Synthetic screenshot `70_LOGS/system_monitor_fixture.png` was visually inspected for readability at 1280×900; the interaction/layout run uses 650×900.

Earlier 203-test run found two regressions (jargon in one description and a six-tab expectation after adding Monitor): fixed without weakening plain-English or security assertions. Raw failed run retained as `70_LOGS/system_monitor_regression.txt`. Initial browser coordinate harness attempts needed camera matrix synchronization and reduced motion; no passing claims are based on those failed attempts.

## Supported metrics and remaining limitations

Contract and fake-backend tests cover overall/per-core CPU, frequency, OS-usable RAM/used/available/percentage, fixed-volume capacity/free space, disk/network throughput, interface status, uptime, caller-provided OS description, optional battery percentage and visible-process CPU/memory/count. Native metrics are not operational in the default application: there is no native backend dependency, installed consent/enablement wiring or dashboard enable action.

Physical installed RAM capacity (distinct from OS-usable RAM), GPU/VRAM, disk active percentage, responsiveness, temperatures, per-job/agent CPU/memory and stall detection remain explicitly Unavailable with reasons. Native backend latency, hardware behavior and resource overhead are not measured. The process pass has a 500-entry/150 ms best-effort limit; one slow native call cannot be interrupted by that limit. History is 10–360 samples; no visible monitor means no monitor polling; sample request frequency is 2–60 seconds and cached across clients. Sustained CPU warnings require continuous samples spanning the configured window.

JARVIS running/queued/failed counts use existing tables and do not infer task success from process exit. Recorded running agents can be stale if their executor is absent; that qualification is explicit. Disabled project dispatch and all unfinished integrations remain disabled. Project-local Chat/settings/grants are not invented. A complete native Windows acceptance test requires a future separately authorized installed backend and representative hardware; it was prohibited here. Full regression, packaging/installer gates and independent review were not run as release qualification because no release or installation is being made; existing security/integrity/backup/recovery/installer policies are unchanged.

## Exact delivery files

```text
10_DOCS/HOLOSPHERE_SYSTEM_MONITOR.md
20_SRC/jarvis_engine/registry.json
20_SRC/jarvis_gui/README.md
20_SRC/jarvis_gui/runtime.py
20_SRC/jarvis_gui/server.py
20_SRC/jarvis_gui/telemetry.py
20_SRC/jarvis_gui/windows_telemetry.py
20_SRC/jarvis_gui/static/controls.js
20_SRC/jarvis_gui/static/holosphere-workspaces.js
20_SRC/jarvis_gui/static/index.html
20_SRC/jarvis_gui/static/shell.js
20_SRC/jarvis_gui/static/system-monitor.css
20_SRC/jarvis_gui/static/system-monitor.js
40_TESTS/test_gui_v02.py
40_TESTS/test_sphere_controls.py
40_TESTS/test_system_monitor.py
40_TESTS/test_system_monitor_browser.py
40_TESTS/test_windows_telemetry.py
50_HANDOFF/HANDOFF_20261101_holosphere_system_monitor.md
60_AUDIT/AUDIT_20261101_holosphere_system_monitor.md
70_LOGS/system_monitor_regression.txt
70_LOGS/system_monitor_regression_final.txt
70_LOGS/system_monitor_final_recheck.txt
70_LOGS/system_monitor_fixture.png
README.md
RESUME.md
```

Commit/push evidence is recorded in the final session delivery after Git confirms the pushed HEAD. This avoids embedding a self-referential commit ID in the commit being described.
