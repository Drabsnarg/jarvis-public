# D93 — one-time local Full-suite timing exception (2026-11-11)

CJ explicitly authorizes a **single local development installation tonight** of the exact
frozen JARVIS-ENGINE candidate completed in this build, replacing installed v1.1.17 with
v1.1.18. The candidate remains **D92 Full** because it touches Gmail, Calendar, credentials,
Chat and release machinery. Only the timing of the complete Full suite moves to the morning
of 2026-11-12. This decision does not qualify the release, change D92's normal Full rule, or
authorize Gmail or Calendar mutations or real-account access during verification.

The exact record label is **UNQUALIFIED LOCAL DEVELOPMENT INSTALL — FULL SUITE PENDING**.
The normal installer accepts this exception only with its explicit `-ScopedFullDeferral` flag,
`-ReleaseClass Full`, a full `-FrozenCommit` SHA equal to the candidate HEAD, a matching dry-run
Plan ID, v1.1.18 as identity, v1.1.17 as current rollback release, and its D93 authorization
record. The local stage records the label, Full class, pending Full-suite date, focused tests,
Plan ID and exact source commit in release and manifest metadata. History and installer logs
must carry the label. A second attempt cannot overwrite the v1.1.18 release folder; after a
successful install the current-release precondition also ceases to match.

The exception is contingent on all affected focused gates passing, a read-only independent
review with no unresolved critical/high findings, a real installer dry run, schema 40-to-41
migration and integrity evidence, a verified database backup, a verified manager snapshot,
an immediate rollback target and healthy installed smoke checks. Any failed condition stops
installation. The installer still stages a clean clone and verifies package pins; the focused
test selection runs again from that stage before promotion. The normal qualified Full path
still requires a READY audit and the staged D4 full suite.

Tomorrow, use the installed release's source checkout so the Full suite runs against exactly
the installed candidate:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File C:\Jarvis\releases\v1.1.18\30_SCRIPTS\run-test-suite.ps1 -Log 70_LOGS\d93_full_v118_20261112.txt -CopyName d93-v118-full
```

Preserve the complete log and exit status. Qualification follows only if that run is clean.
Any later source change is a new candidate and requires its own evidence.
