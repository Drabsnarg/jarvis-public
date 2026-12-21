# Step 4 design: alerts, dead-man's switch, digest, deploy and rollback, logon service (Jarvis v1)

Written 2026-10-19 before any Step 4 code (HEAD `16dfffc`). Author: Claude Code (Opus 5.5), builder, machine `CJ`.
**Status: DESIGN.** A behaviour here is CONFIRMED only where the Step 4 handoff says a test ran and passed.
Inputs: parity map D13, D14, D15, D21, D23 (with CJ's Step 3 answers), D24 (Step 4 list), D25, D27, D29; STEP2/STEP3 designs; Phase 0 f.3-f.6; CJ's brief of 2026-10-19.
Gate: D29's combined Codex audit (S3 fixes + Step 4), then D24 as normal.

## 1. What v1 adds (one paragraph)
Jarvis tells CJ when something breaks (email, and a phone push for anything critical, repeated until he acknowledges it), pings an outside watchdog every 5 minutes only while it is really healthy, sends a plain morning summary, runs only from a checked release folder on C: (with a one-step way back to the previous one), and starts itself when CJ logs on. Every message is built from fixed templates, so it goes out even when every AI service is down. No AI is used anywhere in this step.

## 2. Alerts (D13, D21 grant b)
**Severities and channels**

| Level | Goes to | Repeats |
|---|---|---|
| INFO | the next daily digest only | never |
| WARN | email | never (one per dedupe window) |
| CRITICAL | push (ntfy) **and** email | push again every `escalate_min` (default 15) until acknowledged, at most `max_repeats` (default 8) |

- **Twilio SMS/voice: OFF behind a switch.** Config `alerts.twilio_enabled` exists and must be `false`; `true` refuses the config at load ("no Twilio adapter is built"). No Twilio code is wired; enabling it later is its own round.
- **Sources.** A supervised service that exits unexpectedly and is restarted: WARN `service_restarted` (one email per dedupe window, D24 item 2's "one alert email"). A service marked failed after too many restarts: CRITICAL `max_restarts` plus a proposed-fix task (section 6). A degraded self-check: WARN `health_degraded`. Mount changes never alert (Phase 0 f.6).
- **Template-first.** `alerts.render(alert)` fills a fixed template per code (unknown codes get a generic one) with: what broke, when (local time), what Jarvis already tried, CJ's one action, and a log link (`http://127.0.0.1:8765/` Network -> the node, and `python -B -m jarvis_engine status`). No provider or wrapper call exists on this path, so it sends with every model down.
- **Dedupe.** Key `node:code`. A new alert with the key of an alert that is still open, or was sent within `dedupe_min` (15, Phase 0 h "1 mail per event key per 15 min"), only increments that alert's `count` and logs `alert code=dedupe`.
- **Rate limit.** At most `max_email_per_hour` (10) emails and `max_push_per_hour` (20) pushes in any 60 minutes; anything over waits for the next free slot (logged once as `held` reason `rate_limited`).
- **Quiet hours** (`quiet_hours` 22:00-07:00, on by default, a GUI toggle): WARN email waits until they end; CRITICAL overrides them.
- **Live-production mode** (off by default, a GUI toggle): every non-critical alert, and the digest, waits until it is turned off; CRITICAL still goes.
- **Pause (D21).** The dispatch job does not run while paused (nothing is sent); alerts raised meanwhile are kept and go after resume.
- **Acknowledge.** GUI button (token-protected POST, actor `cj_gui`) or the ntfy action button on the phone (actor `cj_phone`). Either stops escalation and is logged (`ack`).
  Phone path without exposing the PC (open question 6.15, settled this way for acks only): the push carries an ntfy **http action** that POSTs `ack <alert id> <token>` to the topic `<topic>-ack` on the ntfy server. Jarvis polls that topic outbound (`GET <server>/<topic>-ack/json?poll=1&since=<last>`) in the dispatch job. The token is 24 random bytes per alert; only its SHA-256 is stored; a wrong or replayed token is refused and logged.
- **Own channels only (D21 b).** The email channel sends only to CJ's configured address and the push channel only to CJ's configured topic. A send with any other recipient or topic is refused (`refused_recipient`), logged, and the transport is never called. Alert data never supplies a recipient.

**Storage (migration 5).** `alert` gains `key, state (open|acked|closed), count, last_ts, tried, ack_hash, acked_ts, acked_by, email_ts, push_ts, escalations, attempts, held`. New append-only `alert_delivery` (alert, channel, outcome, ts). The action log is rebuilt once (rows and ids kept, triggers re-created) to allow new kinds `deliver, ack, escalate, setting, task, heartbeat, digest` and actors `cj_phone, alerts`. Settings `alerts:quiet_hours` and `alerts:live_production` live in `engine_state`. WARN closes once sent; CRITICAL stays open until acknowledged; INFO closes when a digest includes it.

## 3. Channels (injected transports; real ones only in `production.py`)
- **Email:** Gmail SMTP over TLS (`smtp.gmail.com:465`, `smtplib.SMTP_SSL`, `ssl.create_default_context()`), login = CJ's address, password = a Gmail **app password**. From and To are both CJ's address. Transport signature `smtp(host, port, user, password, to, message_bytes, timeout)`.
- **Push:** ntfy, `POST <server>/<topic>` with `Title`, `Priority` (5 critical, 4 warn), `Tags`, `Actions` headers. Server from config (`https://ntfy.sh`); the **topic is a long random name stored in Credential Manager** (anyone who knows it can read it). Transport signature `http(method, url, headers, body, timeout) -> (status, bytes)`.
- **Secrets** (Credential Manager, generic, written only by CJ's `set-alert-secrets.ps1`): `Jarvis/alert/email`, `Jarvis/alert/gmail_app_password`, `Jarvis/alert/ntfy_topic`, `Jarvis/alert/healthchecks_url`. `keystore.AlertSecrets.present()` for anyone; `read()` only by `channels.py` (test-checked), per send, never cached, never logged.
- Every transport failure is reduced to a category (`network_error, auth_error, http_error, timeout, refused_recipient, no_secret`); no exception text, URL, topic, address or password reaches a log, the DB, the console or the GUI.
- Tests use fake transports only; an audit hook fails any socket.

## 4. Dead-man's switch (D14, D21 grant a)
- Registry job `heartbeat`, every 300 s, `runs_while_paused`, effects `heartbeat`. It reads `selfcheck.heartbeat_payload()` (newest health row only, at most 15 minutes old).
- `OK` -> `POST <healthchecks url>` body `OK`. `PAUSED` -> the same URL with body `PAUSED` (Healthchecks stores the body, so a paused ping is distinguishable from healthy-running and does not trip the watchdog while CJ has paused Jarvis on purpose). `None` -> **no ping** (logged `heartbeat code=withheld`), so after the grace period the external service alerts CJ (D21 case 4).
- The URL must be `https://`; only the configured URL is ever pinged.
- **Alert path ready** (the self-check's third part): email and push channels wired, the four secrets present, and the last three email attempts not all failed.

## 5. Digest (JUA Phase 3 gate, D19/D25 #11 writing)
- Registry job `digest`, daily at `07:00` local, effects `alerts`. One plain-English email, template-first, no AI: what happened across AITOOLS (from the watcher's own summary on C:), the Needs-you items, Jarvis's health, held approvals, failed helpers and open proposed-fix tasks, and the INFO alerts since the last digest. Outcome first, no jargon (tested against the GUI's forbidden-word list).
- The watcher summary gains each project's plain summary and Needs-you items (short, capped), written only to Jarvis's data folder on C:.
- Node summaries (D24 item 5: "clicking a node gives an accurate summary without reading raw logs"): `digest.node_summary()` gives each node's one-sentence state, shown in the network view's Use tab.
- **Mount polling** (D24 item 1 needs plug/unplug seen within 60 s): the watcher checks the drive every 30 s (`--mount-poll 30`) and runs the full collector every 300 s (CJ's timing). Only state changes are logged.

## 6. Proposed-fix task (D23, CJ's answer)
When a service is marked failed, Jarvis writes a task (table `task`, action-log row `task code=proposed_fix`) and shows it in the Needs-you inbox: what failed, when, the node's last log lines (its last action-log rows, in words), and the obvious next step. Template only, no AI. It is closed when CJ resumes that node. Jarvis never edits code or config (D23).

## 7. Deploy and rollback (Phase 0 f.2/f.3, made strict per CJ's answer)
Layout: `C:\Jarvis\releases\<tag>\` (`20_SRC`, `40_TESTS`, `MANIFEST.json`, `RELEASE.json`), `C:\Jarvis\current` (a junction to the current release folder), `C:\Jarvis\home` (JARVIS_HOME: `data\jarvis.db`), `C:\Jarvis\backups`, `C:\Jarvis\releases\history.json`. Python is the system Python 3.12 (stdlib only; no venv needed).

**Qualified release** = an annotated tag `vX.Y.Z` whose message has `Audit: 60_AUDIT/<file>.md` and `Tests: <N>`, where that audit (read from the tag's own tree) says **READY** and names the audited commit (`Audited HEAD: <sha>` or the end of `Range reviewed: <a>..<sha>`), that commit is an ancestor of the tag, and **nothing outside `10_DOCS/`, `50_HANDOFF/`, `60_AUDIT/`, `70_LOGS/` and `RESUME.md` changed between them**. The local tag must equal the tag on GitHub (`git ls-remote`; a moved tag is refused).

`30_SCRIPTS\deploy-jarvis.ps1 -Tag vX.Y.Z` (CJ runs it; functions in `jarvis-deploy-lib.ps1`; Python steps in `30_SCRIPTS\jarvis_release.py`, stdlib, run with `-I -B`). Fail-fast like U4: each step checks its result before the next; the first failure throws `DEPLOY FAILED (<step>): <why>` and nothing later runs.
- D0 inputs: tag shape; root exactly `C:\Jarvis`; repo on the `AITOOLS` volume; python present; `releases\<tag>` absent.
- D1 qualify (above).
- D2 stage: a full clone of the repo (`--no-hardlinks`, `core.autocrlf=false`) into `releases\.staging-<tag>`, detached at the tagged commit (reads the repo only). As built: an export of only `20_SRC` and `40_TESTS` was tried first, but the release's own suite needs the whole checkout and its history (552 ran, 16 errors or failures there; a clone: 587 OK), so D4 could never pass from an export.
- D3 verify: the checkout is clean and at the tagged commit; every file outside `.git` has the git blob id of the tag's tree entry, nothing extra; write `MANIFEST.json` (SHA-256 per file of `20_SRC` and `40_TESTS`, what the runtime checks) and `RELEASE.json`.
- D4 tests: the staged release's own suite (JARVIS_GUI_LIVE unset, a temp JARVIS_HOME) must exit 0 with exactly one `Ran <N> tests` (N from the tag) followed by an OK line.
- D5 promote: rename the staging folder to `releases\<tag>`; verify the manifest again.
- D6 stop the logon task if it is installed and wait for the core to exit.
- D7 back up the live DB if it exists (online backup to `backups\jarvis_<ts>_pre-<tag>.db`). **First deploy:** no DB yet is fine; the core creates it on first open (closes the Phase 0 f.3 first-deploy gap).
- D8 switch: retarget the `current` junction in one call (`FSCTL_SET_REPARSE_POINT` on the existing junction, so there is never a moment without one); append to `history.json`.
- D9 start the task (if installed) and check: within 60 s the action log has `core_start` with `detail=release=<tag>`; otherwise roll back automatically.

`30_SCRIPTS\rollback-jarvis.ps1`: the previous entry in `history.json` whose folder still passes its manifest; stop the task; if the DB's schema is newer than that release knows, restore its pre-deploy backup the R3 way (**move** the failed `jarvis.db`, `-wal`, `-shm` into `backups\rolled-back_<tag>_<ts>`, check none is left, copy the backup, check `integrity_check` and the schema version); switch the junction back; start the task.

**Runtime strictness.** `jarvis core` resolves its own code root with `realpath` and refuses to run unless it is a release folder under `<allowed base>\releases\` whose `MANIFEST.json` matches every file; the registry pins then resolve against that folder only. The dev tree is never the runtime (tests and the demo construct the core directly on disposable folders). The legacy `core/config.py` data path stays as it is; the v1 runtime never runs from T: and never uses it.

## 8. Logon service (Phase 0 f.4)
`30_SCRIPTS\install-jarvis-task.ps1` (CJ runs it) registers task `JarvisEngine`: trigger at CJ's logon, CJ's own user, "Run only when user is logged on", RunLevel Limited, `MultipleInstances IgnoreNew`, no time limit, restart on failure every 1 minute up to 3 times, battery allowed. Action: `pythonw.exe -I -B C:\Jarvis\current\20_SRC\jarvis_engine\run_jarvis.py --home C:\Jarvis\home core`, working folder `C:\Jarvis`. `uninstall-jarvis-task.ps1` removes it. `jarvis doctor` reports the task's state (a read-only `schtasks.exe /Query` with an absolute path; tests inject the answer).

## 9. Setup scripts CJ runs once
- `set-alert-secrets.ps1`: CJ's address, the Gmail app password, the ntfy topic (D30 #2: CJ makes it up and subscribes in the ntfy app FIRST; the script never makes up or shows one) and the Healthchecks URL, each typed with no echo (`Read-Host -AsSecureString`), written straight to Credential Manager with the same compiled helper as `set-provider-key.ps1`; prints only `stored` / `not stored: <reason>`.
- `send-test-alert.ps1`: runs `run_jarvis.py ... test-alert` from `C:\Jarvis\current`: one test email, one test push, then one test heartbeat; prints one line per channel (`sent` or the failure category).

## 10. GUI
- **Alerts panel:** open and acknowledged alerts in plain words; **Acknowledge** (token, Host, Origin, JSON checks as the pause route; logged `ack actor=cj_gui`).
- **Quiet-hours and live-production toggles** (same guards; logged `setting`).
- **Health tile:** the newest health row, the last heartbeat outcome and its age, the core's tick.
- **Proposed-fix tasks** appear in the Needs-you inbox under "Jarvis".
- **Network motion (CJ's answer):** gentle continuous drift; it freezes while the pointer is over the graph or a node panel is open; `prefers-reduced-motion` = fully still; event pulses unchanged.

## 11. Testing rules
Fake transports only: no real email, push or heartbeat. Deploy/rollback against disposable temp roots (`jx-*`) via injected paths; never the real `C:\Jarvis`. PowerShell logic in functions, tested in Windows PowerShell 5.1 and PowerShell 7; no script's main part runs. Key/secret sink tests cover the four alert secrets and the ack token across the DB (+WAL/SHM), console, file log, exceptions, results and GUI JSON. `production.py` is never imported by a test.

## 12. D24 Step 4 acceptance, mapped
| # | Item | Test |
|---|---|---|
| 1 | Mount: unplugged at start gives one `not_mounted_here` and no alert in 30 min; plug -> `mounted(T)` within 60 s; unplug within 60 s; all in SQLite on C: | `test_step4_watcher` (30 s mount poll with injected volumes and a fake clock: one row, no alert, change seen within one poll); physical plug on the host: UNVERIFIED until CJ's go-live |
| 2 | `taskkill` the fixture -> exit logged, restart, **one** alert email | `test_step4_e2e` (real fixture process killed with `os.kill`, fake email transport receives exactly one message) |
| 3 | Template-first, dedupe and rate limit, ack stops escalation, push for CRITICAL | `test_alerts_*` (wrapper patched to fail: still sent; dedupe; rate limit; quiet/live; escalation stops on GUI and phone ack) |
| 4 | Failing self-check stops the heartbeat | `test_heartbeat` and `test_step4_e2e` (fake ping transport gets no call after a failure) |
| 5 | Clicking a node gives an accurate summary without raw logs | `test_digest` (node summaries match the real state), GUI test of the Use tab data |
| 6 | Release qualification and rollback: f.3 (a)-(e), U4 fail-fast three times, first deploy | `test_deploy` + `test_deploy_scripts.ps1` (fixture git repo and temp C: root, both shells) |
| 7 | Nightly encrypted backup to C: and offsite, never T:, restore test | D30, section 14: `test_backup*.py` (round trip on temp roots, wrong key, tampered file, guard refusals, offsite off/on), the crypto component's known-answer tests in both shells; the live backup/restore is go-live gate (c) |

End-to-end (fakes): a fixture service is killed until its restart limit -> a CRITICAL alert -> a fake push and a fake email with the template text -> acknowledge stops escalation -> each step in the action log -> the heartbeat becomes withheld when the self-check fails.

## 13. Defaults that need CJ's word (builder's choices)
Escalation 15 min, at most 8 repeats; dedupe 15 min; 10 emails / 20 pushes per hour; quiet hours 22:00-07:00; digest 07:00; WARN email on every unexpected restart (deduped); mount poll 30 s; ntfy.sh as the server; Healthchecks body `PAUSED` for a paused ping.

## 14. Nightly encrypted backup and restore (D30; added 2026-10-20 with the S4 fixes)
**What it is.** Every night at 02:00 (the registry job `backup`, daily, effects `local`, never while paused) Jarvis makes an encrypted copy of its database and its configuration and keeps the last 14 in `C:\JarvisBackup`; optionally it also copies each encrypted file to an offsite folder CJ names (off by default). Only CJ's key opens a copy.

**Crypto: AES-256-CBC + HMAC-SHA256, encrypt-then-MAC.** Python's standard library has no AES, so the cipher is a small PowerShell component, `20_SRC/jarvis_engine/backup_crypto.ps1`, using only built-in .NET classes (`Aes`, `HMACSHA256`, `RandomNumberGenerator`; AES-GCM is not in Windows PowerShell 5.1's .NET Framework, so CBC+HMAC). It is a **registered, pinned tool** (`registry.json` `tools.backup-crypto`, SHA-256 of the file) and runs only through the fixed launcher (`launcher.run_tool`): Windows PowerShell 5.1 by its absolute path, `-NoProfile -NonInteractive -ExecutionPolicy Bypass -File <the pinned file>`, inside a Job Object, no window, minimal environment, with a time limit; the pin is recomputed right before every run. The key reaches it on stdin only (never on the command line, in the environment or in a file). *Why not a PowerShell-only scheduled task:* that would be a second launcher and a second schedule outside the core's pause, action log and alerts.

**Key.** 32 random bytes, base64, in Credential Manager as `Jarvis/backup/key`, written only by CJ's `30_SCRIPTS/set-backup-key.ps1`, which shows the same base64 text ONCE as the **recovery key** for CJ's password manager (the single approved secret display, D30 #1) and refuses to replace an existing key unless `-Replace`. Only `backup.py` reads the key (keystore `BackupKey`), per run, never logged. From it two keys are derived: `enc = HMAC-SHA256(key, "jarvis-backup v1 enc")`, `mac = HMAC-SHA256(key, "jarvis-backup v1 mac")`.

**File format** (`jarvis-backup-YYYYMMDD-HHMMSS.jvbk`): `JVBKUP01` (8 bytes) | IV (16 random bytes) | AES-256-CBC(PKCS7) ciphertext | tag (32 bytes) = HMAC-SHA256(mac, magic|IV|ciphertext). Python checks the tag itself (stdlib `hmac`) after every encryption, and before any restore writes anything.

**Plain content (inside the ciphertext):** a zip with `jarvis.db` (a consistent snapshot through the SQLite backup API, integrity-checked), `config/default_config.json` and `config/registry.json` from the running release (no secrets: those live only in Credential Manager), and `BACKUP.json` (time, schema version, release, SHA-256 of each file).

**Steps** (`backup.run_backup`, on the core's backup worker thread with its own guarded DB connection, so the tick never waits on it):
1. The durable pause is checked again; paused -> nothing is written.
2. The key is read; missing -> `no_key`.
3. The local folder passes the full guard with itself as the allowed base (absolute drive path, no link or junction on any component, resolved path equal, known volume, not AITOOLS, fail closed) and is created folder by folder, each checked first.
4. Snapshot and bundle in `<JARVIS_HOME>\backup-work` (data-root guarded); encrypt to `<local>\.partial-<name>`; verify the tag in Python; rename to `<name>`; delete the plain snapshot and bundle.
5. Keep the newest 14 `jarvis-backup-*.jvbk` files; older ones (only names of that exact form) are deleted.
6. Offsite, if configured: the same guard with the offsite folder as its own base; copy the ENCRYPTED file only (partial, verify, rename); the same retention.
7. One `job_run` row for node `backup` (code `ok`, detail the file name; or `failed`, detail a fixed category). On failure a WARN alert `backup_failed`.

`backup-now` (CLI, CJ-run) runs the same steps at once (allowed while paused, because CJ asked; logged as `cj_cli`). `doctor` shows the last good backup's time and age, and a problem if the latest backup attempt failed.

**Restore** (`30_SCRIPTS/restore-jarvis.ps1 -File <backup>`, CJ-run): guard the root; read the key (Credential Manager, or `-UseRecoveryKey` typed with no echo); **verify the tag before writing anything** (a wrong key or a changed byte refuses, nothing changed); decrypt into a guarded work folder; unpack and integrity-check `jarvis.db` (`jarvis_release.py unpack-backup`); stop Jarvis (checked); R3 (`restore-db`: the live DB, WAL and SHM moved aside into `C:\Jarvis\backups
olled-back_<tag>_<time>`, never deleted; the copy put in; integrity and schema checked); start; wait for `core_start` of the current release; delete the plain work files; print what really happened.

**Config** (`default_config.json` `backup`): `local_dir` (`C:\JarvisBackup`), `keep` (14), `offsite_dir` (`null` = off). Time: the registry job's `daily` (02:00).

**`test-critical`** (CLI, go-live gate (a)): records a real CRITICAL alert, labelled TEST, through the normal router; the running core pushes and emails it and repeats the push until CJ presses Acknowledge on the phone.

## 15. Corrections after audit S4B (`60_AUDIT/AUDIT_20261020_s4fix-backup.md`; added 2026-10-20)
- **Backup snapshot (S4B-01).** `backup.snapshot()` opens `snapshot.db` the way `Store.open` opens the engine DB: `dataroot.pin_file` checks the work folder, the file and its `-wal`, `-shm` and `-journal` (absent or a plain regular file with one name, no reparse point, in place, not AITOOLS) BEFORE `sqlite3.connect`, holds the file, verifies it after the connect and the copy, and re-checks the sidecars after close. The leftover and final cleanups cover every sidecar.
- **Release switch (S4B-02).** `jarvis_release.switch` checks every write destination (the root holding `current`, the release, `history.json`, `history.json.tmp`) before the first change. A failure after `current` was retargeted puts it back (or removes a junction the switch made) and names the release `current` really points at. Every deploy (D6-D8), recovery and rollback failure message reads `current` back through the release tool; nothing is assumed. The `current` junction itself stays the one allowed junction.
- **Deadlines (S4B-03).** `outbound.py`: every real outbound transport (email, push, watchdog, acknowledgement poll, provider calls) runs its whole operation through `bounded()` with a wall-clock deadline (`channels.SEND_TIMEOUT_S`, 30 s; socket inactivity at most 20 s inside it). Past it the attempt is abandoned, its socket shut, and it is recorded as `timeout`. The heartbeat and the digest run on supervised workers like dispatch (the tick waits at most 2 s); the digest keeps its retry time in its saved state. After its jobs the tick reads the durable pause again, so a pause recorded while it waited is applied in the same tick.
- **Backup failures (S4B-04).** Every failure of a backup run (retention, cleanup, offsite, cipher, anything unexpected, a pass that dies before its record) is one `job_run` row `failed` with a reason, `,kept=<YYYYMMDD-HHMMSS>` when the encrypted copy was finished (it is never deleted), and one WARN `backup_failed`. The offsite failure is now `failed` too (it was `partial`).
- **Acceptance fixture (S4B-05).** Registry service `acceptance-fixture` (`jarvis_services/acceptance_fixture.py`): autostart false, the watcher's restart policy (5 restarts in 3600 s), writes only `<data root>\acceptance\heartbeat.json`. `jarvis acceptance start-fixture | stop-fixture | kill-fixture` records a request (valid 120 s); the running core acts on it at its next tick: a supervised start through the fixed launcher (refused while paused), a supervised stop, or ending the process it holds as if it crashed, so detection, restart, the WARN and, past the limit, the one CRITICAL alert are the real paths. A second qualified release for the real rollback is a docs-only v1.0.1 (`10_DOCS/RELEASES.md`).
- **Go-live.** v1 is LIVE only after checks (a)-(g) pass on the deployed PC: (a)-(d) as D30 #3, plus (e) a start with AITOOLS unplugged, (f) the fixture kill test, (g) a real rollback v1.0.1 -> v1.0.0. The simulated runs (`40_TESTS/golive_simulation.py`) are not physical acceptance.

## 16. Bounded outbound workers (D31, audit S4BR-01; added 2026-10-20)
- **The cap.** `outbound.bounded()` admits a new worker only while fewer than `outbound.max_workers` (config section `outbound`, default 4, 1..16; set by the core at start) outbound worker threads exist. That count includes abandoned workers: a place is freed only when the thread has really ended (`Thread.is_alive()` is false), never when its caller gave up. With the cap full, `bounded()` starts nothing and raises `OutboundBusy` at once. It is one cap for all outbound work together: alert email and push, the phone-acknowledgement poll, the watchdog ping, the digest and provider calls.
- **Busy is not a failure.** The channels answer `busy`. The dispatcher records nothing for it (no delivery row, no attempt, the channel's due and repeat schedule and the push's phone tokens as they were) and stops the pass (`deliver stopped_busy`, logged once while it lasts). The open alerts are the queue: later passes send them oldest first, each once. The digest stays pending without counting a failed try and looks again in 2 minutes (`digest.BUSY_RETRY_S`). A heartbeat is logged `busy` and is not queued; the next scheduled ping is its retry, and a long silence is what the outside watchdog reports.
- **DNS has its own deadline.** The real transports connect through `channels._connect`: the host is looked up once inside the bounded worker, in `outbound.resolving()`, with its own deadline (`channels.DNS_TIMEOUT_S`, 10 s, inside the 30 s operation deadline), then each address is tried with a socket registered for the deadline before it connects. HTTP goes through urllib with connection classes that use `_connect`; SMTP through `_ResolvedSMTP` (placed after `SMTP_SSL` in the class order, so TLS wraps the socket `_connect` made). A stall in the lookup raises `DnsTimeout` and is recorded as `dns_timeout`; any other deadline as `send_timeout`. The delivery row keeps the outcome `timeout` (the database's fixed list) with that cause in its `detail`; the action-log row's code is the cause. A lookup that returns after its worker was abandoned stops there and never connects, so an abandoned send cannot go out late. HTTP no longer goes through `urllib.request.urlopen` itself (tests redirect `channels._open` instead).
- **Stuck network.** Each tick the core reads `outbound.pressure()`. Once the cap has been full for `outbound.stuck_warn_min` (default 5 minutes, by the core's clock) it writes ONE `deliver network_stuck` row (`waiting=N,workers=M`), the `outbound:stuck` engine_state and ONE WARN `network_stuck` (deduped like every alert), all before any send. The GUI's health tile reads that state directly: amber at least, with "N messages are waiting". The WARN itself waits in the queue and goes out when the network does. The first free place again: `deliver network_ok`, the state cleared. A core start clears a report left by an earlier run.
- **Claude in the pool (audit A1-01, 2026-10-22).** The Claude lane's runner now runs inside `outbound.bounded` too (`claude_cli.ClaudeCli.attempt`), with the deadline `timeout_s + CHILD_GRACE_S` (10 s) as a backstop behind the runner's own timeout. Full pool -> the attempt is `network_error` with `spawned` 0 and the runner is never called; the place is held until the runner returns, i.e. until the child has really ended (an abandoned child keeps its place). The local lane stays outside the pool by CJ's decision D34. Before this fix the claim "one cap for all outbound work, provider calls included" did not hold for Claude.
- **Per-process, not machine-wide.** The pool is module state in the one Python process that runs it (the core). It is not an interprocess or system-wide connection limit. Today the outbound work runs in the core process (the team and research services wire no adapter), except two commands CJ runs by hand: `test-alert` (one email, push and ping) and `bench` (only when a lane's provider is switched on, all off now). Those run in the CLI's own process with its own pool of the default 4, so while one runs next to the core up to 4 + 4 outbound workers can exist on the machine. **Needs CJ decision (when such wiring is proposed):** an adapter that would run in a separate service process needs its own accounting there, or a shared mechanism (for example, a cross-process slot file or a request through the core), before it may make outbound calls.
- **Unchanged.** Workers stay daemon threads (they never hold up a shutdown or restart). A pause is applied by the first tick however many workers are stuck: with the cap full the jobs answer at once. Python still cannot interrupt the blocked call itself: an abandoned worker lives until its call returns, and the cap is what bounds the number of them.
