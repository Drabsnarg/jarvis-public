# Reduced manager candidate audit â€” 2026-10-31

Audited HEAD: `57ae37f603246f81b2d8f2faa79a4f1118f3e23c`

## Verdict

**NOT READY — qualification pending.** Original candidate `9b5028a4d2a07c10e64fbe2719522e0cbd54c123` had three confirmed restore defects. All three are independently verified corrected in `b3a585c5630d0f858df49cbf119b099665888724`; full final-code qualification remains outstanding. The subsequent matching-database rollback defect is independently verified corrected in `7cd47fe6a113b0e4cdc4f5f4039e01104b514f92`. All four confirmed findings are closed; final full-suite qualification remains outstanding. The D66 reduced sphere/agent manager scope is the subject of this report; neither the original product vision nor excluded integrations are approved.

Reviewer: Codex, configured model gpt-6.1-sol. This is a separate review execution; the model identity is configuration information, not independently attested runtime evidence. Builder identity exposed is Codex based on GPT-6, with exact runtime SKU unavailable; historical AGENTS attribution to Claude Code is not proof of actual authorship.

Verified workspace `T:\010_AITOOLS\JARVIS-ENGINE`, volume label exactly `AITOOLS`. Project file access and command execution succeeded. Network is available in the session configuration; this review made no provider/account calls. Read RESUME first, the current reduced-manager handoff, AGENTS, README and the capability map including its D66 section. No implementation files changed.

## Findings — original candidate, all closed by recheck

### 1. HIGH â€” Future-schema backup passes validation and can replace the usable database

**CONFIRMED.** `20_SRC/jarvis_engine/backup_state.py:103`; `30_SCRIPTS/manager-recovery.py:28`; `30_SCRIPTS/jarvis-backup-lib.ps1:209`.

`safe_database` checks integrity and the existence of schema_version but does not reject versions above this engine's supported 22. The companion checks only whether the returned version is truthy. PowerShell treats that as successful validation, then stops the engine and restores the incompatible database. Subsequent Store migration refuses the newer schema, leaving the app unable to start. Old database files are retained, so this is an availability failure, not established permanent data loss.

Evidence: an actual disposable engine snapshot was given a schema_version row of 999. `safe_database` returned normally and the reused release helper returned `('ok', 999)`. See `70_LOGS/audit_reduced_restore_probe.py` and `.txt`. The stop/restore consequence follows the exact PowerShell path read above; no live engine was stopped.

Expected: refuse an unsupported backup before stopping or replacing anything. Recommended fix: validate the backup version against supported versions in the new companion, preserving the unchanged release helper contract. Add a companion/PowerShell test proving stop/start callbacks are untouched on rejection.

### 2. MEDIUM â€” General Resume can replay a restored queued tool plan

**CONFIRMED.** `20_SRC/jarvis_engine/backup_state.py:103`; `20_SRC/jarvis_engine/agent_work.py:198`; `20_SRC/jarvis_engine/job_checkpoint.py:9`; `20_SRC/jarvis_engine/agents.py:776`.

Restore pauses the global switch, but preserves queued tasks and their runnable planned checkpoints. If a snapshot predates a notification or local manager action that subsequently completed, restoring it and clicking general Resume admits the old action again. Startup marks running tasks interrupted, but does not hold queued tasks. Included grants allow notify_cj and local management/card creation, so limiting delegated jobs to drafts does not remove this replay path. No real external send or destructive command was demonstrated or is implied.

Evidence: restored task 51 remained queued with a planned notify_cj checkpoint. After changing the restored global pause to running, the real `_next_eligible` selected task 51 (agent existence/lifecycle/quiet checks mocked to isolate restore admission). `job_checkpoint.load` returned its old plan. The runner consumes such a planned checkpoint directly. Probe code/output are retained in `70_LOGS/audit_reduced_restore_probe.*`; no notification/provider was called.

Expected: ordinary Resume should not authorize replay of pre-restore actions whose later outcome is unknowable. Recommended fix: cancel or explicitly hold restored outstanding tasks and checkpoints pending individual review/recreation; cover other persisted worker queues according to their possible effects. Verify that Resume cannot claim the restored task.

### 3. MEDIUM â€” Legacy DB-only restore can report success with unusable custom agents

**CONFIRMED.** `20_SRC/jarvis_engine/backup_state.py:134`; `20_SRC/jarvis_engine/agents.py:306`.

Legacy restore refuses when the current home already contains manager trees. On a fresh recovery home without those trees, it restores a DB-only backup even when that database contains active agent references whose instruction/version files are absent. Restore reports success and Store opens, but reading the agent fails. This is a partial recovery failure; the original legacy backup never contained those external files.

Evidence: created a real disposable agent; generated a format1 bundle using the historical make_bundle contract without manager state; restored through the real release DB restore into a fresh disposable home. Restore returned schema22, agents.names returned legacy-agent, and agents.get raised DataRootRefused. See `70_LOGS/audit_reduced_restore_probe.*`.

Expected: identify the unrecoverable manager references before stopping/replacing state. Recommended fix: reject legacy backups containing file-backed manager references, while allowing actual DB-only legacy state without such references. Explain that a complete manager backup is required.

## What works

Independently executed 89 focused tests, all passing:

- 27 tests: test_manager_release and test_backup; 16.100 seconds, `70_LOGS/audit_reduced_independent_focused.txt`.
- 62 tests: test_agent_management, test_worker_management, test_worker_lifecycle, test_profiles, test_job_checkpoints and test_memory_exports_skills; 25.167 seconds, `70_LOGS/audit_reduced_independent_management.txt`.

These verify disposable schema13-to22 migration and matching rollback, real SQLite/file restore consistency, retained prior agent files, hash/path/duplicate/hardlink rejection, failed DB callback reversal with startup refusal, approval expiry, process non-adoption, persistent shared links/lifecycle/worker controls, profiles, safe checkpoints and local memory/text-skill import boundaries. They do not cover the three independent probes above.

Read the actual production gates: GUI deferred-route GET returns disabled state and authorized POST refuses without reaching RuntimeView; core skips project dispatcher; owned dashboard skips private listener; finder retains configured no-source when preview constant is false. Explicit constructor preview remains a fixture mechanism. The HTTP gate test verifies every declared deferred route refuses activation.

## What could not be checked

Full clean-copy and safe Live suites are being run separately by the coordinating builder; their results are not independent evidence for this report. The final browser execution below was independently run after earlier full-suite browser work completed. Release/installer approval remains pending full qualification and independent rechecks of corrections. No deployed C:\Jarvis, credential/certificate store, native DPAPI, real Ollama/Google/provider, Tailscale/phone, send, tag or deployment was accessed or executed.

## Independent correction recheck — b3a585c5630d0f858df49cbf119b099665888724

All three findings above are **CLOSED / CONFIRMED corrected** by independently executing the original failure scenarios against the new implementation.

- Future version999 now raises before changing the staged database's pause state. The actual companion subprocess refuses unpack, so the PowerShell X3 check exits before X4 stopping. No stop callback or live engine was exercised.
- Restored queued agent task51 is cancelled and fixed team order52 failed with review explanations. The planned notify checkpoint remains as provenance, but after ordinary global Resume the real queue selector returns no task. The checkpoint cannot become eligible merely by resuming.
- The actual companion refuses a legacy bundle with a real active agent and missing external files. It also refuses a format2 bundle whose referenced active version was deliberately omitted. A complete format2 bundle with the real agent succeeds as UNPACKED ok22.

Evidence: `70_LOGS/audit_reduced_restore_recheck.py` and `.txt`. The subprocesses used the real Windows volume guard on checked disposable C: roots and invoked only the new companion's unpack action, never restore or service controls. The new companion checks references before printing UNPACKED; PowerShell's unchanged X3/X4 ordering enforces refusal before Stop.

Independently reran test_manager_release and test_backup: **28 tests OK in16.987seconds**, `70_LOGS/audit_reduced_independent_recheck.txt`. Combined with the earlier62 management checks, focused regression evidence now covers90 tests, with the original27-test execution also retained. The management implementation was unchanged by this correction commit. These focused passes do not substitute for full clean-copy/Live and actual included GUI workflow qualification on final code.

## Additional rollback finding — audited at e82b47d (code b3a585c)

### HIGH — Matching DB rollback leaves external files that break the prior release's agent edits/creation

**CONFIRMED.** `30_SCRIPTS/jarvis-deploy-lib.ps1:200` and `:213`; actual `v1.0.6:20_SRC/jarvis_engine/agents.py`, function `_save_version`.

The deployment recovery/rollback path restores the pre-deployment database when the newer engine migrated it, but does not restore the matching external manager tree. The actual prior v1.0.6 agent writer chooses max(training_run.version)+1 from the rolled-back DB and creates that exact file exclusively. Agent versions/agents created during use of the new release remain on disk, so the old engine collides with those files. It can start and display the earlier agent, but editing that agent or recreating a name first used after upgrade raises FileExistsError. Retained files prevent overwriting, so permanent data loss is not established.

Evidence: `70_LOGS/audit_reduced_rollback_probe.py` and `.txt`. Loaded the actual unchanged v1.0.6 agents module from git; constructed a real schema13 DB and agentv1; took a DB backup; opened it with the current Store to migrate to22; edited to v2 and created another agent; restored the matching schema13 DB using real jarvis_release.restore_db. Both the legacy existing-agent edit and new-agent creation raised FileExistsError. All data was disposable; no deployed home was accessed.

Expected: rollback restores a coherent database and external agent state that the matching older engine can continue editing. Recommended minimal correction: retain a matched manager-file snapshot with the pre-deployment DB and restore it together when that DB is restored, using the interrupted-restore startup guard and retaining post-upgrade state. Do not delete colliding files or modify the prior engine. Independently repeat this exact upgrade/use/rollback/use sequence after correction, plus failure/marker tests, before approval.

## Independent matched rollback recheck — 7cd47fe6a113b0e4cdc4f5f4039e01104b514f92

The additional HIGH rollback finding is **CLOSED / CONFIRMED corrected**. Independently executed the actual PowerShell Invoke-JarvisDbRestoreIfNeeded function under both Windows PowerShell5.1 and PowerShell7, invoking the real new deployment companion and unchanged release DB restore against checked disposable C: fixtures.

For each shell, constructed schema13 and an existing agent using the actual unchanged git:v1.0.6 agents module, saved the matching deployment companion, migrated the database through current Store to22, edited the existing agent and created a new agent. Temporarily moving only the fixture companion aside produced explicit refusal and left schema22 and newer files unchanged. Restoring the companion then restored schema13 and matched manager files. The exact legacy existing-agent edit and formerly-new-name creation that previously raised FileExistsError both succeeded. Post-upgrade version2 content was retained under restore-kept rather than deleted.

Evidence: `70_LOGS/audit_reduced_rollback_recheck.py`, `.txt` and `_wrapper.ps1`. The initial scratch wrapper used an incorrect relative path and yielded an empty result; the wrapper path was corrected before the passing independent execution. No product change was needed for that harness error.

Independently reran test_manager_release: **10 tests OK in1.916seconds**, `70_LOGS/audit_reduced_rollback_regression.txt`. Read the deployment D7 wiring: it creates the manager companion after stopping and DB backup, before switching releases; R3 chooses matched restoration when the schema differs and refuses a DB-only downgrade with existing manager trees. The predeployment companion is local plaintext like the existing predeployment DB; it is separate from encrypted nightly/offsite backup and documented in the release plan. No deployed installation or provider was touched.

No unresolved confirmed code defect remains from this focused audit/recheck. This is not final release approval: actual included browser workflows and full final-code clean-copy/Live qualification are still pending.

## Final code and included browser workflows - 57ae37f603246f81b2d8f2faa79a4f1118f3e23c

Independently ran actual headless Edge against production GUI routes on disposable data: test_worker_management_browser plus test_manager_release, **12 tests OK in 6.390 seconds**, no skips (`70_LOGS/audit_reduced_final_browser.txt`). The full sphere page saved quiet hours, required proposal confirmation before agent creation, displayed effective instructions, preserved global local AI off, opened the shared fixed-worker console, archived/recovered its worker paused, and showed an inert disabled voice panel. The worker editor persisted its version/history and treated supplied HTML as text without execution.

Read the final asset exclusions: production voice.js contains only the disabled notice and cannot install microphone handlers before the asynchronous API response. Production project-dispatch.js sets its integration object to null, suppressing unavailable action entry points. Fixture previews retain original scripts. Independently executed the actual HTTP asset/gate test within the12-case run. Independently parsed every served source JavaScript/ES module: **1 test OK in 0.778 seconds**, no skip (`70_LOGS/audit_reduced_final_syntax.txt`). No microphone permission, provider or integration was used.

Audited source is the full SHA above. All four confirmed findings remain closed. The earlier full clean-copy pass on9b5028a is historical builder evidence and cannot qualify later fixes. Final committed-source clean-copy and safe Live qualification remain required; NOT READY expresses that outstanding release gate rather than an unresolved reproduced defect. Deployment, actual-account/provider/model behavior, credentials, phone/TLS and physical overnight notification delivery remain unverified and outside this reduced candidate's operational acceptance.
