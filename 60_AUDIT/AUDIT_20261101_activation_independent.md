# Private-access activation — independent review

## Verdict

**READY** for the narrowly scoped source candidate under CJ's accepted same-user trust boundary. Independent activation/security/hash/browser checks and mandatory disposable release/recovery fixtures below pass; this verdict does not attest installed health or actual Tailscale/phone acceptance, which remain deployment-owner gates.

Audited HEAD: `4a95bc931d243c135bac143dd30157e1be0fc17b`

## Scope and identity

Reviewer: separate Codex agent `/root/independent_review`, inherited model configuration. This is independent from the coordinator implementing production corrections, but not a different-model review or independently attested model identity. Reviewer wrote four activation tests and a browser assertion, no production source. Shared mutable checkout; not an immutable clone. Read RESUME first, latest private handoff, AGENTS, exact private listener/HTTP dispatcher/runtime paths and D67 policy; verified project path and T: volume label AITOOLS. File, command and network capabilities available. No installed current/home/releases, personal files, credentials or live Tailscale state inspected by this reviewer. Native fixture rerun uses only explicitly authorized application scratch C:\Jarvis\scratch after verifying path and ancestors are plain, resolved, non-reparse directories. Parent coordinates commit/push.

## Findings

### Historical proxy provenance finding — deployment impact reassessed

**CONFIRMED**, `20_SRC/jarvis_gui/private_access.py`, `PrivateHandler._host_ok`: a local program can forge Host and forwarding headers. These headers cannot authenticate tailscaled. Valid application credentials/session are still required; forged headers alone do not bypass authentication. Under CJ's explicit accepted same-user execution boundary, this is a documented residual risk rather than an independent activation blocker. This does not establish resistance to a compromised CJ account or validate tailnet routing/ACLs. It does not relax remote endpoint authority or authorize public exposure. Historical audits remain valid records of the prior threat-model requirement.

### Production activation unavailable at baseline — corrected

**CONFIRMED**, `20_SRC/jarvis_services/dashboard.py:65` and `20_SRC/jarvis_engine/release_policy.py:7`: baseline production startup was gated by INTEGRATION_PREVIEWS=False and private configuration deferred. Candidate introduces separate PRIVATE_ACCESS availability, persistent enabled=False default, local-only protected configuration and dedicated owned loopback listener, retaining the other integration gates. Independent production HTTP verifies authentication plus refusal of private setup, administration, permissions and dispatch even after login; local setting change is still guarded by existing Host/Origin/token. A false capability gate independently refuses configuration. No baseline vulnerability implied.

### MEDIUM — Workspace private setup targeted hidden global drawer; corrected

**CONFIRMED**, `20_SRC/jarvis_gui/static/settings.js:237–253`: previous privateAccess() ignored the workspace target and appended its controls to global #connections-settings. The root workspace's AI & model tab could not show private setup where requested. Expected: render and refresh inside the existing workspace container. Coordinator corrected parent propagation, scoped old-panel lookup and save refresh. Independently ran actual headless Edge: double-clicked root sphere node, selected AI & model and verified a visible private panel and Save button inside UI.top().body. All 28 fixture nodes, shared monitor behavior and browser error checks also passed. This is a fixture/browser correction, not installed acceptance.

### Child dashboard startup regression — fixture mismatch corrected

**CONFIRMED code path and corrected tests**, `40_TESTS/test_dashboard_service.py:236–282`: parent fixture injected FakeVolumes while isolated child used native volume identities and correctly refused an AITOOLS-hosted data root. Correction injects only synthetic volume answers into that disposable child BOOT, preserves native path/link/file validation and captures child stderr. No production launcher or guard is changed. Independently ran all four UnderTheCore tests successfully, including startup/heartbeat, forced restart, hung heartbeat, tray pause/resume and occupied port. Actual installed/native service behavior remains separately qualified by release owner.

## What works

Independently ran with PYTHONDONTWRITEBYTECODE=1, TEMP=TMP=<project>/70_LOGS and PYTHONPATH=<project>/40_TESTS:

- `python -B -m unittest test_private_access test_manager_release.Candidate test_runtime_registry -v`: **34 passed**, 38.539 s, no failures/errors/skips. Evidence: `70_LOGS/activation_independent_baseline_20261101.txt`.
- `python -B -m unittest test_manager_release.Recovery -v`: **9 passed**, 1.157 s, no failures/errors/skips. Evidence: `70_LOGS/activation_independent_recovery_20261101.txt`.
- `python -B -m unittest test_dashboard_service.UnderTheCore -v`: **4 passed**, 18.771 s, no failures/errors/skips. Evidence: `70_LOGS/activation_independent_children_20261101.txt`.
- Independent `70_LOGS/activation_independent_lifecycle_probe.py`: **1 passed**, 1.070 s. Verified default OFF, loopback bind, unauthenticated 401, disable, occupied-port visibility, retry, rebind, close and closed-owner no resurrection.
- `python -B -m unittest test_private_activation test_private_access test_runtime_registry -v`: **40 passed**, 48.418 s, no failures/errors/skips. Evidence: `70_LOGS/activation_independent_candidate_20261101.txt`.
- `python -B -m unittest test_system_monitor_browser -v`: **1 passed**, 9.364 s. Actual Edge evidence privateSetupVisible=true; no browser errors. `70_LOGS/activation_independent_workspace_browser_20261101.txt`.
- Committed source `4a95bc9`: `python -B -m unittest test_runtime_registry test_manager_release.Candidate -v`: **13 passed**, 4.046 s, no failures/errors/skips. `70_LOGS/activation_independent_committed_recheck_20261101.txt`.

Counts overlap and must not be added as unique coverage. Tests of release fixtures using real native guards require non-AITOOLS disposable roots. Initial T:-TEMP run of eleven release/recovery modules completed **77 tests with 9 failures and 7 errors**, 67.819 s; exact failures include expected native aitools_volume refusals before intended assertions. This failed setup is retained at `70_LOGS/activation_independent_release_fixtures_20261101.txt`; unchanged tests are rerun under authorized checked OS-volume scratch, not weakened or skipped.

Final unchanged mandatory fixture rerun with TEMP=TMP=C:\Jarvis\scratch **passed all 77 tests**, no failures/errors/skips, exit 0. Command: `python -B -m unittest test_deploy test_deploy_switch test_deploy_containment test_deploy_ps test_deploy_recovery_ps test_install_ps test_backup test_backup_failures test_backup_snapshot_guard test_backup_ps test_a108_restore -v`. Evidence: `70_LOGS/activation_independent_release_fixtures_os_20261101.txt`. Both Windows PowerShell 5.1 and pwsh reported deploy **40 checks**, recovery **26**, installer **96** and encrypted backup/restore **42**, all PASS. Native safety guards were not mocked in the native-resolver cases; the AITOOLS-volume refusal setup failures disappear when the fixture uses its intended non-AITOOLS volume.

Exact code review confirms salted scrypt, constant-time digest comparison, secure host-only cookies, bounded session count, one-hour expiration, revision/restart/logout revocation, bounded login admission, private authentication before all data/assets, exact Origin for POST, per-start token and post-body authorization reload, explicit remote POST allowlist and duplicate framing/security header rejection. Tests prove exercised cases, not every concurrency interleaving.

Reviewed runtime Chat send: guided setup can create inert drafts; remote Chat confirmation is refused and cannot create an agent or queue its task. Monitor writes accept numeric display preferences and cannot activate host telemetry. Local Host/Origin/token protection remains in the shared handler. No new remote authentication bypass or administrative privilege grant confirmed at baseline.

## What could not be checked

Installed source/manifest, live backup/key availability, real HTTPS proxy/header behavior, tailnet policy, phone acceptance and actual network routing are not verified by this reviewer. Parent owns those release checks. Synthetic HTTP success is not evidence of genuine tailnet access. Full regression and different-model audit are not claimed. No independent performance benchmark beyond test duration was run. Source inspection confirms listener reconciliation is event-driven on startup/save rather than background polling; it does not prove measured host CPU/memory improvement.
