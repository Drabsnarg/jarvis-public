# First manager release candidate — deployment handoff in preparation

Historical preparation plan retained for provenance. As of 2026-11-01, repository records show v1.1.0 and v1.1.1 released and v1.1.1 installed under the later D67 authorization; the pending/name/approval statements below describe the earlier checkpoint. Current scope, independent audit limits and next development proposal are in `JARVIS_MASTER_CAPABILITIES_AND_ROADMAP_20261101.md` and `../60_AUDIT/AUDIT_20261101_v111_full_system.md`. No installation action is authorized by this document update.

Status: **qualification pending; no approval to tag or deploy**. The final candidate/audited SHA and full-suite results will be recorded here after all blockers and rechecks. Proposed unused release name: `v1.1.0` (not created). Installed release/state remain unverified because CJ prohibits access to deployed `C:\Jarvis` during this build.

## Included user workflows

- Sphere, Board and side tabs share persisted agent state. Double-click opens real purpose, instructions/examples/knowledge, AI settings only where meaningful, permissions, schedule, jobs and history.
- Sphere and guided Chat creation show a configuration proposal before confirmation. Text edits are versioned; supplied markup is escaped. Imported knowledge and skill code are data, never new executable authority.
- Owned multi-parent links, cycle/authority/creation limits, persistent serial AI-draft delegation, queue/history/provenance, pause/Stop/cancellation and bounded retry/wait checkpoints.
- Custom-agent recoverable trash, archive/export, paused recovery and isolated duplication without active grants/schedules. Fixed worker editors, safe archive/trash/recovery, configuration export/inactive copies. A fixed worker copy is not another running service.
- Home-timezone quiet hours23:00–05:30, monitoring available, no default overnight wake,05:30digest, existing02:00backup exception, explicit Backup now while paused; mute/aggregation/dedupe/retry controls.
- Existing guarded read-only AITOOLS monitoring and local memory/text-skill tools. Supported memory formats remain bounded text-only subsets, not full Copilot/rich/ZIP compatibility.

Global local AI ships off. A working queue does not imply a configured model: actual AI use still requires an available permitted provider, grants and caps. No real model/provider calls are part of release qualification.

## Excluded and disabled

Google connector implementation is preserved separately on `preserved/google-connections-20261031` at `ecfbe02`, excluded from this candidate. Account/Drive setup, project CLI/file dispatch, private phone access, voice and pilot configuration are blocked by production app routes. No setting/environment/request can enable them. Production entry points skip dispatcher/private-listener startup even if old DB preferences enable them; finder keeps its no-source adapter. Preserved integration backend tests explicitly inject disposable preview access; that is not a production feature.

No live email, account connection, backup upload, publication, website terms acceptance, paid provider, Tailscale/certificate/network setup, arbitrary commands or parallel child execution is enabled. Research/optimizer prototypes, visual prospect audits, automated Claude planning, full outreach pipelines, wake word, hand gestures, Alexa and SMS/calls remain outside scope.

## Database, backup and rollback

The most recent existing tag v1.0.6 has schema13 (verified from Git, not from the deployed home). Candidate migrates through14–22 transactionally. Disposable verification preserves queued task IDs/content and grant IDs/caps across13→22; older-schema code refuses22. Downgrade restores the matching predeploy database; it never attempts a backwards migration.

Encrypted nightly backup format2 includes DB, defaults and immutable manager file trees. Restore validates manifest/hashes/path/count/size limits and supported schema before stopping; legacy DB-only archives with file-backed agent references are refused. Restored jobs require fresh review; old managed approvals expire, accounts require reconnecting, stored process IDs are not adopted, and work remains paused. External credential stores/recovery keys/model caches are not included.

Predeploy recovery additionally keeps a matched manager-file companion beside the existing local predeploy DB backup. These installation rollback copies are **local plaintext recovery material**, protected by the same guarded local root as the existing DB backup; they must never be uploaded or used as the offsite encrypted backup. Any account blobs remain opaque. No credential store is read to make them.

When a schema downgrade needs DB restoration, it restores the companion's matching manager trees and retains the newer DB/files for later recovery. This prevents legacy version-file/name collisions. Missing required companion or failed validation refuses downgrade and keeps Jarvis stopped. An interrupted composite restore leaves `home\manager-restore.json`; every candidate Store.open refuses until the retained state is reconciled. Do not blindly remove the marker. Preserve the original archive, marker, retained old/new trees and DB set; compare the target backup and retained snapshots before an explicitly authorized recovery. No automatic guess or destructive cleanup occurs.

## Required evidence before candidate approval

Focused actual HTTP/browser workflows, permissions/shared-parent/cycle/concurrent queue/lifecycle/quiet boundaries; disposable complete encrypted backup/restore, future/missing-file refusal, interruption and matching DB/file downgrade; PowerShell5.1/7 installer and restore fixtures; fresh separate-model code review/probes/rechecks; full clean-copy and safe Live-on-C-clone on final committed source. Failures remain in70_LOGS. Live run captures real AITOOLS Git state before/after, excludes archive/links and disables fsmonitor/optional Git writes. No deployed home access.

Builder identity exposed: Codex based on GPT-6; exact runtime SKU unavailable. Reduced-candidate reviewer configured `gpt-6.1-sol`; configuration is not independent runtime attestation. Its report under60_AUDIT owns its verdict; builder test success is not independent READY.

## Concrete post-approval sequence (not executed)

1. CJ approves the exact candidate and this scope. Only then create/push a new immutable annotated tag naming the independently qualifying audit and exact test count. Do not move old tags. Existing qualifier requires independent READY and forbids non-allowlisted changes after audit; no gate is bypassed.
2. Run the existing installer **without `-Apply`** for that tag, review its actual host plan. This requires newly authorized read access to deployed installation state; fixture dry runs are not host preflight. Inspect installed version, paths, Python/PowerShell, task/shortcut/command/PATH plan and available backup space. Refuse surprises and report them before application.
3. Apply only the approved plan: stage/verify exact tagged files; rerun candidate tests; stop owned engine; capture matching DB/manager rollback state; switch release; start and verify. Installer may register the logon task, write CJ's shortcuts/startup/command/PATH and start the tray only under that explicit deployment approval. No integration is enabled as part of installation.
4. Verify actual included sphere/agent workflows locally with disposable new items; preserve preexisting data. Confirm quiet defaults and excluded integration notices. If health/schema checks fail, use the checked matching rollback path, retaining newer state. Report INSTALLED/STARTED/HEALTHY independently.

No command in this section has been run against the deployed host. Real-account sign-in and external acceptance are future separate approvals, not prerequisites to this reduced release.
