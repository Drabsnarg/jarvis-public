# Builder checkpoint: fixed-worker lifecycle

CONFIRMED: archive/trash holds fixed prospecting workers, retains configurations, queues, history and fixed links. Recovery remains paused; ordinary Resume cannot bypass an archive/trash hold. The manager stops planning work for inactive children, leaves their held claims alone and stops requesting their restart. Worker safe-step interruption requeues without a failed attempt. Claims recheck lifecycle/pause inside serialized transaction and permit one claimed job per worker across competing claimers.

CONFIRMED: export and independent configuration copies persist. Copies are inert presets, explicitly not new live service identities. They contain settings/purpose/version only, no grants/jobs/secrets/active schedules. Reviewed apply creates a new configuration revision without changing lifecycle/paused state. Unknown/stale/non-CJ/logging-failure cases tested; shared custom-agent links untouched. New Lifecycle & copies tab uses same HTTP state from sphere/Board.

68testsOK35.712s including6newdirect lifecycle/concurrency cases, realHTTP and real full-page browser archive/recover. Evidence70_LOGS/continuation_20261031_worker_lifecycle_final.txt. Earlier wrong-module/log mock fixture failures retained and corrected. No dependency/schema change; pins regenerated. No deployed C:\Jarvis/other-project/credential-store changes or real network/provider use.

UNFINISHED: dynamic duplication into a second live fixed-workflow service is not supported. General project editing, authenticated remote, account adapters and remaining scope follow; no READY or final full-scope claim. Continue after checkpoint; final clean-copy/live suites and fresh reviewer required.
