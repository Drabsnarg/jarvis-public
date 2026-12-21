# Audit: Private Activation SQLite lock correction (2026-11-10)

## Verdict

**NOT READY.** The Private Activation lock failure is addressed in the current worktree and the focused module passes. The exact current combined candidate has not passed the complete suite; the previous complete-suite run at `5ef9488` recorded 21 failures and one error, and those other failure groups were outside this review.

## Findings

### LOW — Nested read-first transactions retain a snapshot-upgrade limitation

**File/lines:** `20_SRC/jarvis_engine/availability.py:30-41`.

**What happens:** Standalone decorated calls use `BEGIN IMMEDIATE`, which reserves the SQLite writer slot before the operation reads. If a caller has already started a deferred transaction and read from the database, the decorator uses a savepoint; a concurrent WAL commit can still make a later write fail with `SQLITE_BUSY_SNAPSHOT`.

**Evidence:** Inspected the transaction branch and decorated production call sites. The Private Activation save uses a standalone connection and does not enter this nested path. No current production caller using a read-first outer transaction was identified in the inspected call sites.

**Confidence:** **CONFIRMED** behavior of the nested branch; **UNVERIFIED** as an active production failure.

**Recommended fix:** Document that a caller-owned transaction must reserve the writer before reading when it will invoke a decorated mutation. Add a focused test if read-first nested usage is intended.

## What works

- The prior trace `70_LOGS/trace_private_activation_latest.txt` shows `jarvis-notification-sync` and `MainThread` opening separate connections to the same fixture `jarvis.db`. The notifier commits between the main thread's `SAVEPOINT availability_change` and `_put`; the main write then fails. Both connections close normally, so the trace does not indicate a leaked connection.
- The failure occurs in `private_access.configure` at `availability._put`, before listener reconciliation or health checks. The remaining complete-suite failures in `70_LOGS/full_suite_bcd_5ef9488.txt` are separate failure groups, not a cascade from this SQLite error.
- The current outer transaction path in `availability.atomic` begins with `BEGIN IMMEDIATE`, preventing the notifier from committing inside the settings operation's read/write window.
- The new deterministic regression uses the real notifier `notification_feed` path, forces its first write to meet the protected save, verifies the save and subsequent sync, checks notifier connections close, and confirms shutdown joins the worker.
- Focused verification passed: `test_notification_sync_write_cannot_interrupt_private_save_and_shutdown`, `test_busy_port_visible_retry_local_gui_survives`, and the full `test_private_activation` module (**10 passed**, 17.626 seconds).

## What could not be checked

- The complete suite was not run against the current combined worktree; no claim is made that the other previously logged failure groups are resolved.
- No install, rollback, hardware, or external-service acceptance was performed.
