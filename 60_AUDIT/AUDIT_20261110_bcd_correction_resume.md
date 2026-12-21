# Audit: Checkpoint B+C+D correction gate (2026-11-10)

## Verdict

**NOT READY.** The exact source suite log is not clean (1,649 total, 17 skipped, 21 failures, 1 error). The Private Activation database lock reproduced in focused runs; its conflicting connection/process/lifecycle owner is not yet identified, so no correction can be safely recommended as a verified fix. Nothing in this audit qualifies or installs the candidate.

## Findings

### HIGH — Private Activation save intermittently fails with SQLite lock

**File/lines:** `20_SRC/jarvis_gui/runtime.py:873-888`; `20_SRC/jarvis_gui/private_access.py:77-89`; failing test `40_TESTS/test_private_activation.py:66-72`.

**What happens:** the settings write raises `sqlite3.OperationalError: database is locked` at `_put()` while configuring private access. The GUI/local activation flow therefore fails intermittently. The caller's intended behavior is to persist the exact reviewed settings and report the listener's busy-port state while keeping the local GUI available.

**Evidence:** the exact full-suite log `70_LOGS/full_suite_bcd_5ef9488.txt` records this error and stack. I ran `test_private_activation.Activation.test_busy_port_visible_retry_local_gui_survives` repeatedly: one run passed and two subsequent runs reproduced the same lock at `availability._put`. The harness creates a fresh disposable `temp_home`; the trace alone does not identify the lock owner.

**Confidence:** **CONFIRMED** failure/reproduction; **UNVERIFIED** lock owner and root cause.

**Recommended fix:** instrument/trace all opens and transaction lifetimes for this test's DB and identify the connection, thread, process, or lifecycle retaining the lock; then correct that owner and add exception/cancellation/restart/repeated-run cleanup coverage. Do not add retries, sleeps, or longer timeouts as a substitute. Exact settling check: focused reproducer plus lifecycle matrix against the corrected ownership path.

### MEDIUM — 22 suite problem instances remain unresolved

The table groups all 22 failure/error instances (21 test failures plus one error; the installer failure has two shell subcases). “Root cause” below describes the evidence-backed grouping, not a claim that every production behavior in that group is defective.

| Root-cause group | Suite problem instances | Evidence / likely correction class | Confidence |
|---|---|---|---|
| Private Activation SQLite write lock | `test_private_activation.Activation.test_busy_port_visible_retry_local_gui_survives` (error) | Reproduced focused; owner unresolved (see HIGH finding). | CONFIRMED failure; owner UNVERIFIED |
| Staging-copy fixture/subset failure | `test_a106_release_names.RunFromDottedCopy.test_subset_passes_from_a_staging_named_copy` | Child subset exits 1; captured stderr includes a failing assertion and unclosed `scandir` warnings. Inspect child failure before changing expected behavior. | CONFIRMED failure; specific child assertion STRONGLY INDICATED |
| Shipped GUI asset inventory expectation stale | `test_gui_v02.Escaping.test_no_cdn_and_no_new_launcher` (two suite instances) | Current route list includes newer first-party workflow assets beyond the older camera/sphere expectation. Align test to approved served assets while retaining CDN/launcher prohibitions. | STRONGLY INDICATED |
| Backup tool-pin expectation stale | `test_backup.ToolPin.test_only_the_backup_wiring_reads_the_key` | Actual key-reader set differs from fixture expectation; inspect recent backup wiring and intended pin ownership. | STRONGLY INDICATED |
| Browser workflow timeout/state expectation issues | `test_capture_browser.CaptureBrowser.test_situation_capture_creates_task_and_keeps_context`; `test_notifications_browser.NotificationApiAndBrowser.test_browser_read_dismiss_and_settings`; `test_private_access_browser.PrivateBrowser.test_navigation_monitor_chat_logout_and_narrow_view`; `test_worker_management_browser.Browser.test_sphere_overlay_creation_requires_review_and_worker_route_is_shared` | Captured outcomes are `start` vs `complete`, `failed` vs `complete`, and two UI timeouts. Determine whether current UI contract changed or production/browser lifecycle regressed; do not weaken assertions without tracing. | CONFIRMED failures; cause UNVERIFIED |
| Installer dry-run environmental/fixture mismatch | `test_install_real_dryrun.RealInstallerDryRun.test_real_dry_runs_change_nothing` (`powershell.exe`, `pwsh.exe`) | Both shell variants return exit 2. Inspect exact stderr and fixture path/installed-state assumptions before classifying as stale. | CONFIRMED failures; cause UNVERIFIED |
| Outbound inventory/gate fixtures out of sync with source | `test_outbound_inventory.ApprovedGoesNowhere.test_only_the_queue_schema_dashboard_and_cli_name_the_approved_state`; `Inventory.test_every_site_is_listed_and_every_listed_site_exists`; `NegativeMutations.test_an_own_name_lookup_in_a_file_that_imports_socket_fails_the_gate`; `NegativeMutations.test_every_spelling_fails_the_gate`; `NegativeMutations.test_the_unchanged_copy_passes` | Inventory and approved-file sets differ, and three mutations expected to fail/pass the source gate do not. This needs a source-aware investigation; preserve every negative mutation's security coverage. | CONFIRMED failures; whether tests or gate are stale UNVERIFIED |
| Schema expectation hard-coded to old version | `test_personal_tasks_browser.PersonalTaskBrowser.test_create_view_complete_reopen_snooze_and_settings` | Assertion expects 26 while verified source schema is 40. Update to the migration/schema contract without reducing migration coverage. | CONFIRMED stale expectation |
| Private access state expectation differs | `test_private_access.PrivateAccess.test_monitor_get_without_origin_and_with_exact_present_origin` | Test expects `disabled`, implementation reports `unavailable`; verify exact settings/availability contract and update only if intentional. | CONFIRMED mismatch; intent STRONGLY INDICATED |
| PowerShell command allowlist/environment | `test_ps_commands.PsCommandsResolve.test_every_shipped_script_calls_only_defined_commands` (`powershell.exe`) | `Get-FileHash` is reported unresolved in `write-gmail-wheel-lock.ps1:17`. Check command-resolution policy for the supported Windows host and preserve script validation. | CONFIRMED failure; correct policy UNVERIFIED |
| Sphere navigation expectation stale | `test_sphere_controls.Page.test_monitor_side_tab_and_every_older_container` | Actual nav includes Situation/Gmail/Calendar/Search-era panels where the assertion expects the older list. Confirm shipped behavior, then replace obsolete expected nav with current contract. | STRONGLY INDICATED |
| Engine/GUI boundary inventories stale or production regression | `test_step2_gates.SpawnSites.test_after_the_move_is_the_only_claude_spawn_site_is_the_claude_module`; `test_engine_imports_nothing_from_the_legacy_code_or_the_gui` (`cli.py` subcase); `test_engine_network_is_only_the_http_client` | Current source set contains additional spawn/import/network references vs older expectations. Review exact imported module/call paths; do not whitelist new escape paths without evidence. | CONFIRMED failures; root cause UNVERIFIED |

## What works

- Confirmed repository location `T:\010_AITOOLS\JARVIS-ENGINE`, on volume label `AITOOLS`; read access and command execution work. Network access is enabled.
- Git HEAD and `origin/main` both identify `5ef9488`; working tree has only untracked `.aider.chat.history.md`, `.aider.input.history`, `.aider.tags.cache.v4/`, and `da`. These were left untouched.
- The exact full-suite log exists and reports 1,649 tests, 17 skipped, 21 failures, 1 error.
- Installed `C:\Jarvis\current\RELEASE.json` and `MANIFEST.json` identify `v1.1.15`, source commit `89805a3897b4506f72a1e1aae5eb2f1424bf011f`; release metadata says `qualified: false`, full suite and final audit deferred.
- The latest handoff says source migrations reached 39; the user's claim that DB migration is verified through schema 40 is not independently established from the handoff examined here.
- The failure stack shows the private-access error is at settings persistence, before the busy-port outcome can be returned. The focused test is nondeterministic in this checkout.

## What could not be checked

- No 4/4 Idea-to-Execution rerun, combined 118-test delta gate, camera fixture rerun, full failure-by-failure focused correction, final clean suite, packaging/installed workflow matrix, installation, backup creation, rollback drill, or external-consent/hardware acceptance was performed. This session stopped at diagnosis of the first required blocker; no correction or installation evidence exists.
- GPU/CUDA/model/hardware configuration was not inspected or changed.
- The current private-access lock owner is unknown. The exact settling test is to trace connection acquisition/closure and transaction state for each thread/process in the focused reproducer, then run its exception, cancellation, restart, and repeated-run lifecycle cases after the ownership fix.
