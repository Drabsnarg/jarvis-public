# Holosphere v1.1.1 release handoff — 2026-10-31

## Candidate source

- Source commit: `3475fd4bf947d347ebb179baa8b28c99e88e4b91` (`Add Holosphere management workspaces`), based on the v1.1.0 production line.
- Installed v1.1.1 from the qualified release; the prior installed v1.1.0 release remains present and verified for rollback.
- Google, remote access, voice, external sending and automation remain disabled or unconfigured. D66 scope remains frozen.

## Implemented workspaces

- Project double-click opens Board, shared Chat, live jobs/queues/agents and settings/access views. The Board is the existing Board renderer; project source paths/actions pass through the existing canonical-path guard.
- Jarvis double-click opens existing global health/controls, shared AI/model and connector status, Chat, agents, workers/services, approvals, memory/skills and runtime/doctor diagnostics.
- Custom, child and shared agents route to the existing agent console. Worker/service consoles retain their actual fixed capabilities and do not acquire model selectors.
- Open in PowerShell is an explicit user action and uses the project registration resolver plus canonical-path/volume/path checks; the launcher starts PowerShell with the checked path as `cwd`, with no raw path interpolation into command text.
- Approvals, Chat, memory and skills are mounted from their existing controllers and APIs, with timer/listener cleanup when a workspace closes or changes tab.

## Verification

- Focused Python suite: **147 tests passed, 1 platform symlink-privilege test skipped**. Command was run from `40_TESTS`: `python -m unittest test_gui_terminal test_gui_v02 test_worker_management_browser test_gui_approvals test_engine_db test_manager_release test_runtime_pin test_a106_release_names test_memory test_memory_exports_skills test_skills -v`. Full output: `70_LOGS/continuation_20261031_holosphere_targeted_final.txt`.
- Release-tool fixtures: **8 tests passed**. PowerShell 5.1 and pwsh both passed deploy (40 checks), recovery (26), installer (96), and backup (42). The run was `python -m unittest test_deploy_ps test_deploy_recovery_ps test_install_ps test_backup_ps -v` from `40_TESTS`.
- Static JS syntax checks passed for `holosphere-workspaces.js`, `app.js`, and `controls.js`; `git diff --check` had only an extra blank line at the end of the browser test (no whitespace or merge errors otherwise). Registry pin checker reported every service pin current.
- This targeted run is not full regression and is not an independent Claude/Codex audit. The full suite remains skipped unless the mandatory deploy D4 release gate runs it.
- Installed baseline checks before deployment: current=`v1.1.0`, its release manifest verified, database `integrity_check=ok`, schema 22, rollback release `v1.0.6` available.

## Known limits and risk

- Project-specific settings/grants APIs and a project-private Chat store do not exist in the current D66 release scope; the workspace states this and keeps project dispatch/grants disabled. Chat/history remain shared Jarvis Chat.
- Holosphere workspace state itself adds no database migration. Installer D4 may run full test discovery because the release procedure requires it; do not change that gate to preserve the expedited exception.
- Full regression and independent cross-audit remain backlog items. Real project PowerShell launch, Google sign-in/provider access and other disabled integrations are not exercised or enabled.

## Release state

## Deployment result

- Annotated tag `v1.1.1` points to `541d746fbad9eda721d25d8564832d980211337e`; the pushed tag's peeled commit was verified against the local candidate.
- Installer no-apply preflight succeeded; apply then passed the mandatory staged D4 suite (1,376 passed, 17 skipped), promoted the source, backed up the database, switched from v1.1.0, started the service and returned HEALTHY.
- Installed manifest verifies against tag commit. Live and pre-upgrade DB integrity are `ok`, schema remains 22. The manager snapshot zip integrity check passed. Non-action-log table row counts match between backup and live DB; action_log gained six startup/install entries.
- Rollback target is v1.1.0, retained and manifest verified. Exact rollback command and detailed output are in `70_LOGS/continuation_20261101_v111_postinstall_verification.md`.
- Independent Claude/Codex cross-audit remains deferred; no comprehensive-audit claim is made. The project-local settings/grants and private-Chat limitations remain explicit as described above.
