# D93 Daily Operations Brief candidate handoff — 2026-11-11

This handoff belongs to the exact candidate commit that contains it. The installed release
remains v1.1.17/schema 40 until the one-time local development install is recorded separately.
The candidate is D92 **Full** with the D93 timing exception in
`10_DOCS/D93_SCOPED_FULL_DEFERRAL.md`. Its required label is
**UNQUALIFIED LOCAL DEVELOPMENT INSTALL — FULL SUITE PENDING**. The complete suite is due
2026-11-12 against the exact installed source checkout; it has not run tonight.

## Implemented

- Corrected the stale Calendar fixture to use a valid 32-hex account ID and canonical
  permissions; it now expects `not_configured` for a client with no saved secret.
- `/api/situation` reads important unread and apparent reply-needed Gmail messages through
  `GmailWorkflows.important_unread` and `needs_reply`. The read-only service skips Gmail journals,
  uses account-pinned transports, caps the view at two accounts and five messages of each kind
  per account, and applies a 12-second per-account deadline. The response includes account
  alias/ID, source, fetched time, omitted-account count and degraded state. It omits bodies,
  snippets, recipient addresses, credentials and tokens.
- Situation GET derives next actions in memory. It skips notification sync, task state reopening,
  and task/notification retention cleanup. A fake-provider test seeds expired tasks and a
  cleanup-eligible notification, then proves repeated reads do not change SQLite `data_version`
  or create a Gmail journal. Existing mutation gates remain off.
- The Situation's Morning and Now views display Gmail facts, reply suggestions, today's Calendar
  state/events, tasks, commitments, waiting counts, alerts, health and next actions. The palette
  opens the brief; Chat has a `/brief` button and a deterministic local-only answer path that
  remains useful without Ollama or a hosted provider. That path sends no brief facts to a model.
- Global rail labels, rows, focus and contrast were enlarged and clarified. The same project-owned
  multi-size `jarvis.ico` now serves the tray, with the old generated dots as malformed/missing
  asset fallback. Tooltip and menu retain health/status text.
- The dashboard now serves `/providers.js`; a focused private-access browser check caught the
  missing static route and passed after correction.

## Source patterns consulted

| Primary source | Native pattern used | Limit |
|---|---|---|
| https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages/list | Bounded query result, then detail lookup for selected IDs via the existing Gmail workflow | The brief does not claim a complete mailbox count or read message bodies. |
| https://developers.google.com/workspace/calendar/api/v3/reference/events/list | Bounded local-day time window through the existing Calendar agenda service | Consent and disconnected states remain visible; no real account was accessed in tests. |

No external code, new connector, OpenClaw package, or dependency was added.

## Focused evidence and remaining gates

The combined development gate in `70_LOGS/gate_20261111_*.txt` completed 27 affected modules,
220 tests, all passing at the time of that run. Later targeted checks covered the stronger
read-only invariant, personal-task/notification defaults, and D93 installer changes. Exact
post-freeze gate totals, reviewer findings, migration/backup, dry run, rollback and installed
health must be appended in the separate post-install evidence record. Browser navigation
screenshots are `70_LOGS/d93_nav_before.png` and `70_LOGS/d93_nav_after.png`; both use an isolated
temporary home and no real account. The original CSS was read from the feature baseline commit.

The next protected steps are: complete all affected focused gates on the frozen candidate,
read-only reviewer, clean staged source check, installer dry run and matching Plan ID, verified
schema-40 backup and manager snapshot, verified v1.1.17 rollback target, then normal installer
Apply and installed smoke. Any failed protected check stops installation. Real Google consent,
real-account acceptance, and the uninterrupted Full suite remain for CJ and tomorrow.
