# Personal tasks and reminders

Personal tasks are stored in `personal_task`, separate from `task` (agent recovery proposals) and
`agent_task` (agent work). Migration 23 adds the task table, its active duplicate key, the reminder
delivery ledger, and local preferences. Migrations run through the existing transactional SQLite
upgrade path; completed and dismissed rows older than the configured retention are purged during
task reads and reminder polling. Active rows are never purged automatically.

Due times are accepted as timezone-qualified ISO instants and stored in UTC, with the browser's
current IANA timezone retained for display and attribution. The browser converts local date/time
inputs to instants, so DST offsets are resolved when the task is entered. Changing the computer's
timezone changes local display and quiet-hour evaluation without changing the instant of an already
scheduled task.

The tray polls the fixed `task-reminders` CLI command. It atomically claims at most one due reminder
per poll in `personal_task_delivery`, then displays only the task title in a local tray balloon; notes
are not included. Unique `(task_id, reminder_utc)` keys prevent duplicate delivery after a restart.
Quiet hours use the current Windows local clock and can cross midnight. Notifications are local and
can be disabled in the task settings.
