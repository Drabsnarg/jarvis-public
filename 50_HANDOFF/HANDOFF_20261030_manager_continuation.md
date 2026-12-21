# Manager continuation — builder record

Codex builder under CJ’s renewed authorization, from b3180af (original manager range starts 0d57a41). This is not an independent audit or READY statement. Builder identity exposed by the session: Codex based on GPT-6; a finer runtime SKU is not exposed in these instructions. Final different-model review will record its explicit configured model. Checkpoints do not await Claude.

## Creation investigation and correction (CONFIRMED)

Prior 409 reproduced in 12 full-page cold-start browser runs on checked C: fixtures: one failed with chained `DataRootRefused: jarvis.db-shm resolves elsewhere` (`70_LOGS/continuation_creation_browser12.txt`). 60 in-process concurrent rounds alone did not reproduce it. Store opening now makes up to three guarded attempts for transient WAL/SHM `redirected`/`unreadable` failures, before any caller action. Each attempt reruns all existing guards; no action is replayed. Persistent sidecar links still refuse, as do database-file/volume failures. Post-fix 12 browser rounds pass (`continuation_creation_fixed12.txt`, 35.023 s). Focused creation/DB/Chat/grants/browser: 66 OK, one privilege-dependent symlink test skipped.

A separate defect was verified: failed action logging could leave an activated agent despite the API refusal. Agent version operations now serialize read/check/write, activate/history/log within a transaction, retain immutable orphan files on failure and allocate fresh retry names. Knowledge resubmission reuses an orphan only when its guarded content exactly matches CJ’s text. Stale GUI versions refuse inside the write lock. Duplicate create clicks are disabled. Tests force logging failure, concurrent creates, stale edits and pre-action retries.

The earlier real-service failures are separate: rerunning the same team/dashboard selection on checked C: fixtures gives **25 tests OK** (`continuation_c_process_tests.txt`, 38.992 s). No deployed C:\Jarvis access. CJ expressly authorized checked C: scratch in the continuation.

## Shared agents and recoverable lifecycle

Migration 14 preserves old grants/tasks, adds owned links, management limits, delegation provenance and task cancellation. Existing source/grant SQL checks are retained and extended only for the explicit management tool/delegation source. An upgrade test constructs the version-13 schema and proves row preservation and refusal of non-grantable code execution.

CONFIRMED in disposable tests: multi-parent links, cycles and depth/creation limits, ownership restrictions, explicit CJ approval to link an existing child, creation attribution, no new standing grants/schedules, concurrency-safe daily/queue caps, parent-charged AI use and restrictive model/data/token limits. Delegated execution deliberately supports AI drafting only; even a child’s broader standing tools are unavailable. This is a documented implementation limit, not a claim of general tool delegation. Parent results are scoped to their own jobs and retrieval carries the child’s data class.

Jobs persist in the existing task queue with a separate parent/child/link-generation record. Default is globally serial; write-locked claims prevent duplicate claims. Link removal cancels only that parent’s queued jobs and stops its running delegation at a safe step. Relinking cannot revive old jobs. Running Stop is visible to the provider cancellation callback and discards its result.

Lifecycle semantics were defined before controls: archive/trash keep configuration, notes, versions and all shared links; cancel affected queued jobs; stop at safe steps; revoke the item’s standing grants. Other parents’ links and unrelated work remain. Recover stays paused and grants are not restored. Duplicate copies independent text/settings/notes, no grants/history/jobs/links or active schedules, and starts paused. Export is inert local JSON, not an activation/import grant. Permanent deletion is not implemented.

Sphere/Board/side tabs use the same persisted state. Relationships and Archive & trash tabs expose these actions. Shared links draw additional sphere connections without inventing a new execution parent. Inactive items leave the sphere but remain recoverable from Agents. No model selector is introduced for non-AI services.

Validation so far: **91 tests OK, one skipped** (`continuation_management_tests.txt`, 26.428 s); **58 tests OK** (`continuation_management_surfaces.txt`, 11.073 s) cover new management, browser, grant and sphere behavior. All use fake providers. Further full committed-copy checks follow this checkpoint; test evidence is not independent approval.

Next work continues with exact-payload approvals and owned project dispatch, then quiet profiles/notifications, prospecting drafts and remaining configured capabilities. Unconfigured integrations remain off. No sends, paid calls, public publishing, terms, live network changes, deployment/tags, forbidden-file edits or deployed-installation access.
