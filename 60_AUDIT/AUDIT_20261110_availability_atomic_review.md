# Audit: availability atomic transaction change (2026-11-10)

## Verdict

**READY WITH MINOR FIXES.** The standalone `atomic` path reserves SQLite's writer slot before the decorated operation, and the exception path rolls back an outer transaction. The nested path preserves caller ownership but cannot repair a deferred transaction that already holds a read snapshot; document the caller contract before relying on nested calls in that state.

## Findings

### LOW — Nested read-first transactions can still encounter a WAL snapshot upgrade failure

**File/lines:** `20_SRC/jarvis_engine/availability.py:30-41`.

**What happens:** If `conn.in_transaction` is already true, `atomic` creates a savepoint rather than issuing `BEGIN IMMEDIATE`. When the existing transaction has already read from the database, a concurrent WAL writer can commit before this decorated operation writes. SQLite can then reject the write with `SQLITE_BUSY_SNAPSHOT`. The savepoint preserves the caller's transaction boundary but cannot upgrade its lock.

**Evidence:** Read the exact transaction branch at lines 30-41 and inspected current decorated call sites in `accounts.py`, `pilot.py`, and `voice.py`; none inspected wraps these decorated mutations in an existing read-first transaction. The code's standalone path uses `BEGIN IMMEDIATE`. No tests were run in this audit.

**Confidence:** **CONFIRMED** as a SQLite transaction limitation; **UNVERIFIED** as an active production failure because no current caller using this pattern was found and the scenario was not run here.

**Recommended fix:** Document that a caller-owned transaction used with a decorated mutation must acquire its write reservation before reading (or otherwise must not depend on upgrading a stale read snapshot). Add a focused integration test if such nested read-first usage is supported.

## What works

- Verified workspace is `T:\010_AITOOLS\JARVIS-ENGINE` and drive `T:` has label `AITOOLS`.
- `atomic` selects an outer `BEGIN IMMEDIATE` when there is no active transaction, commits on success, and rolls back on `BaseException` while the transaction remains active.
- The nested branch uses a savepoint and leaves the caller's transaction open after success.
- `40_TESTS/test_private_activation.py` contains focused cases for competing writers, rollback on exception/cancellation, and nested transaction ownership. These tests were inspected, not executed.

## What could not be checked

- Tests were not run; this review was limited to code and call-site inspection.
- The nested read-first transaction contention case was not reproduced in a test.
- No full-suite, runtime, or installation qualification was performed.
