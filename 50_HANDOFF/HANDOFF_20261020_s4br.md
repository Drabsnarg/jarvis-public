# Handoff: S4BR-01 bounded outbound workers (Jarvis v1, round 4)

Date: 2026-10-20. Builder: Claude Code (Opus 5.5). Auditor: Codex. Range `9e5d146..HEAD`.
Answers `60_AUDIT/AUDIT_20261020_s4b-reaudit.md` (NEEDS CORRECTIONS: S4B-03 PARTIAL, new MEDIUM S4BR-01). CJ decision D31 (approved 2026-10-20) is built and recorded.

## 1. In plain words

When the internet (or just its name lookup) got stuck, every alert Jarvis tried to send left behind a waiting helper thread, and those could pile up without limit. Now there are never more than 4 at once, counting stuck ones until they really end. While all 4 are stuck, Jarvis simply does not try new sends: every message waits in the queue untouched, and when the connection comes back they go out in order, each once. If it stays stuck for 5 minutes, Jarvis records it once and the dashboard's health tile says so at once ("N messages are waiting"); one WARN email follows when the network is back. A pause still takes effect on the very next tick. A stuck name lookup is now recorded as `dns_timeout`, separately from a stuck send (`send_timeout`). Measured: in the audit's 20-stall case, at most 4 threads alive (it was 20), and 0 left after the stall cleared. Over 100 mixed stalls: at most 4 threads and 1 open socket. Nothing real was sent, installed or deployed.

## 2. S4BR-01 (MEDIUM): fixed

- **Commits.** `466c5d1` "Runtime: S4BR-01 bounded outbound workers with queue and stuck WARN"; `b4bf62c` "Plan: D31 bounded outbound workers".
- **What changed (CONFIRMED by the tests below).**
  - `outbound.bounded()` admits a worker only while fewer than `max_workers` (default 4; config `outbound.max_workers`, 1..16; the core sets it at start) outbound worker threads exist. Abandoned ones count until `Thread.is_alive()` is false. A full cap raises `OutboundBusy` at once, before any thread starts. One cap for all outbound work: email, push, the acknowledgement poll, the heartbeat, the digest and provider calls.
  - DNS phase: the real transports connect through `channels._connect`, which looks the host up once inside the worker, in `outbound.resolving()`, with its own deadline (`channels.DNS_TIMEOUT_S` = 10 s, inside the 30 s send deadline). It then connects with a socket registered for the deadline BEFORE it connects, so an abandoned connect is shut too. HTTP: urllib opener with connection classes using `_connect` (`channels._open`). SMTP: `_ResolvedSMTP` placed after `SMTP_SSL` in the class order, so TLS wraps the socket. `DnsTimeout` gives `dns_timeout`; any other deadline gives `send_timeout`. A lookup that returns after its worker was abandoned stops there and never connects (no late send).
  - Channels answer `busy` (and `timeout` with `.why` = `dns_timeout` / `send_timeout`; it still equals "timeout"). Dispatcher: `busy` records nothing. There is no delivery row and no attempt, and the due/repeat schedule and phone tokens stay as they were. The pass stops with `deliver stopped_busy`, logged once while it lasts. Delivery rows keep outcome `timeout` (the DB's fixed list, no migration) with the cause in `alert_delivery.detail`; the action-log code is the cause. Digest: `busy` is not a failed try (stays pending, retried in 120 s). Heartbeat: logged `busy`, not queued (the next scheduled ping is the retry). Provider call: `ProviderError("network_error")`.
  - Core `_watch_outbound()` each tick: cap full for `outbound.stuck_warn_min` (5) by the core's clock produces ONE `deliver network_stuck` row (`waiting=N,workers=M`), the `outbound:stuck` engine_state and ONE WARN `network_stuck` (template "Jarvis can't send anything right now", deduped). All of these are written before any send. GUI health tile: amber at least, text "... N messages are waiting ...", `health.network = {stuck, waiting, since}`. A free place again: `deliver network_ok`, state cleared. A core start clears a stale report.
  - `registry.json` re-pinned (both services). `default_config.json` gained the `outbound` section.
- **Tests (new `40_TESTS/test_outbound_cap.py`, 16 tests; `test_outbound_deadlines.py` helpers adapted).** They failed first on 9e5d146: `70_LOGS/s4br_01_before_shim.txt` adds only the new names (no behaviour), so the run shows `AssertionError: 20 != 4 : [1, 2, ..., 20]` and `OutboundBusy not raised`. Also `s4br_01_before.txt` (import error) and `s4br_01_before_probe.txt` (Codex's probe: 20 threads). After: `s4br_01_after.txt` (71 tests OK), plus the full suites below.
  - 20 consecutive DNS stalls: threads never exceed 4; 4 `dns_timeout` + 16 refused in under 0.05 s each; 4 lookups only; 0 left after release.
  - A full cap starts nothing; a place frees only when the thread ends; the cap is configurable and checked.
  - Queue: 8 WARN alerts, real `EmailChannel` + SMTP transport against a loopback SMTP sink, DNS held. First 4 attempts are `timeout`/`dns_timeout`, 4 untouched; a later pass while stuck changes nothing (state compared exactly) and starts no lookup. After release the abandoned workers end with 0 connections to the sink; the next pass sends all 8 in order (subjects case0..case7), a further pass sends none (no duplicate); all closed. A busy push leaves the CRITICAL alert row exactly as it was (tokens included).
  - Exactly one `network_stuck` event and one WARN after 5 minutes (none at 299 s), with `waiting=2`, shown by `RuntimeView.graph()` at once (amber/not green, "2 messages are waiting", WARN in the alerts panel). Still one after 30 more minutes; the WARN has no delivery row (queued); `network_ok` and the tile clear after release.
  - Pause applies on the first tick with the cap full (svc paused, engine paused, no new worker, heartbeat logged `busy`).
  - A busy digest is not a failed try (`pending`, failures 0, then `busy`, `sent`).
  - DNS has its own shorter deadline (0.2 s inside a 5 s one); channels name `dns_timeout` vs `send_timeout`; every channel answers `busy`; a provider call is refused as `network_error`.
  - S4B-03 regression: real HTTP and SMTP trickle servers at the default 30 s deadline, both `timeout`/`send_timeout`, each between 29.5 and 32 s, connections closed.
  - 100 stalls (10 rounds of 5 DNS stalls released late + 5 trickles), measured after every send.
- **Measured thread and socket counts (CONFIRMED, same in all four suite runs):** `{'busy': 10, 'dns_timeout': 40, 'send_timeout': 50}; peak {'threads': 4, 'sockets': 1, 'os_sockets': 0} (cap 4); after {'threads': 0, 'sockets': 0, 'os_sockets': 0}`. `sockets` = open Python sockets connected to the fixture (gc). `os_sockets` = this process's SYN_SENT/ESTABLISHED/CLOSE_WAIT rows in the OS TCP table, sampled after each send returns; by then the trickle socket is already shut, so it reads 0. Audit DNS case, run to the end (`70_LOGS/s4br_dns_workers.txt`, exit 0): peak 4 threads, 16 refusals at 0.0 s, after release `outbound_threads 0 live 0 abandoned 0 aborters 0`.
- **Probe reruns on the fixed code** (`70_LOGS/s4br_rerun_<probe>.txt`, all run under `70_LOGS/s4br_probe_guard.py`, an audit hook in the probe's process that refuses any REAL non-loopback lookup or connect; a Python fake of getaddrinfo is unaffected):
  - `codex_s4b_dns_workers.py`: exit 1, as expected. TIMEOUT 1-4 with threads 1..4; call 5 raises `OutboundBusy` (the probe does not catch it); AFTER_RELEASE 0/0/0. This IS the fix; `s4br_dns_workers.py` is the same probe catching the refusal (exit 0, above).
  - `codex_s4b_deadlines.py`: exit 0. 20 HTTP + 20 SMTP short trickle timeouts with 0 outbound threads left; `HTTP_DEFAULT30 timeout 30.016`, `SMTP_DEFAULT30 timeout 30.031`; FINAL aborters 0 abandoned 0.
  - `codex_s4b_restore_links.py`, `codex_s4b_sidecars.py`, `codex_s4b_sixkills.py`, `codex_s4fix_edges.py`, `codex_s4fix_reruns.py`: exit 0. The reruns' five historical STOPPED lines are the same five as in the S4B round.
  - `codex_s4fix_sidecars.py`, `codex_s4fix_pause_heartbeat.py`, `codex_s4fix_backup_failure.py`: exit 1 on the same old-vulnerability assertions as in the S4B round (Codex's audit section 6 explains these).
  - `codex_s4fix_timeout.py`: exit 1; **the guard refused 1 real lookup of `fixture.invalid`**. This probe patches `urllib.request.urlopen`, which the transport no longer calls (it uses `channels._open`). **On this code, run it only under the guard** (`python -B 70_LOGS\s4br_probe_guard.py 70_LOGS\codex_s4fix_timeout.py`), or it would ask the real DNS resolver. Every other probe made 0 real network attempts.
  - Not rerun (audit infrastructure, not probes): `codex_s4b_compare.py`, `codex_s4b_tree.py`, `codex_s4b_snapshot.ps1`, `codex_s4b_runs.ps1`, `codex_s4fix_compare.py`, `codex_s4fix_tree.py`, `codex_s4fix_snapshot.ps1`, `codex_s4fix_suites.ps1`. `codex_s4fix_switch.ps1` runs inside `codex_s4fix_edges.py`. `codex_s4b_extra.ps1`'s commands were run with builder log names (`s4br_venv_*`, `s4br_e2e`, `s4br_golive_sim`) so Codex's logs are not overwritten.

## 3. D31 Bounded outbound workers

Recorded in `10_DOCS/OPENJARVIS_PARITY_MAP.md` (D31) and `10_DOCS/STEP4_DESIGN.md` section 16. Each point:

1. Global cap, default 4, configurable: `outbound.max_workers`. Built.
2. An abandoned worker counts until its thread exits. Built.
3. Cap full: no new worker, the send stays queued and is retried, due and escalation unchanged, nothing dropped or duplicated. Built and tested (queue test).
4. Stuck past 5 minutes: one event and one WARN with the waiting count, deduped, shown at once in the action log and health tile. Built and tested.
5. Daemon workers; sockets closed on abandon wherever possible: sockets are now registered before connect. Built.
6. Pause on the first tick: tested.
7. DNS resolved once with its own deadline inside the capped worker, `dns_timeout` vs `send_timeout`, no new dependency. Built for email, push and heartbeat. Provider calls (all off in v1) share the cap but have no separate DNS phase (recorded in D31's Default).

## 4. Test results and proofs (final code `b4bf62c`; this handoff changes only documents)

| Log in 70_LOGS | Result | Exit |
|---|---|---|
| s4br_nonlive_1.txt | `Ran 717 tests in 307.655s` / `OK (skipped=16)` | `exit=0` |
| s4br_nonlive_2.txt | `Ran 717 tests in 307.544s` / `OK (skipped=16)` | `exit=0` |
| s4br_live_1.txt (JARVIS_GUI_LIVE=1) | `Ran 717 tests in 330.796s` / `OK (skipped=7)` | `exit=0` |
| s4br_live_2.txt (JARVIS_GUI_LIVE=1) | `Ran 717 tests in 328.533s` / `OK (skipped=7)` | `exit=0` |

- PowerShell in each suite, both Windows PowerShell 5.1 and PowerShell 7: backup 30, deploy 40, deploy recovery 26, alert secrets 43, task definitions 20 checks, all `RESULT: PASS`. Venv guard: `RESULT: PASS (39 checks)`, exit 0, in both (`s4br_venv_powershell.txt`, `s4br_venv_pwsh.txt`).
- Legacy subset 3x: `Ran 22 tests`, `OK (skipped=5)`, isolation `RESULT: IDENTICAL`, exit 0 each (`s4br_legacy_x3.txt`).
- CLI stress: `RESULT: NO FAILURE IN 200 ROUNDS`, exit 0 (`s4br_stress.txt`).
- 30-minute soak (21:37-22:07): 109,513 files and 14 repos compared, changed none; non-loopback network attempts core 0, watcher 0; `RESULT: IDENTICAL, NO NETWORK`, exit 0 (`s4br_soak.txt`).
- End-to-end `Ran 2 tests ... OK` exit 0 (`s4br_e2e.txt`); go-live simulation `RESULT: ALL SIMULATED STEPS PASS` exit 0 (`s4br_golive_sim.txt`).
- Proofs (`s4br_proof.txt`, exit 0): the other 13 repos are identical to Codex's audit snapshot `codex_s4b_postlive.json` (HEAD, status, index time) and unchanged across before, prelive, postlive and aftersoak (14/14 each). This project's 238 files (names, sizes, write times; .git and 70_LOGS excluded) are unchanged through the whole test window. `C:\Jarvis`, `C:\JarvisDev`, `C:\JarvisBackup` absent; no Jarvis scheduled task (`schtasks JarvisEngine: not installed`); no python process; no new jx-* folder. `jx-demo-kggdj8i5` pre-dates this session (Codex's `codex_s4b_baseline_temp.txt`) and was left untouched. `PROOF RESULT: IDENTICAL AND NO LEFTOVERS`.
- Zero real network: the soak's audit hook and TCP table (0 non-loopback), the probe guard (0 attempts except the one refused lookup above), and the tests use only 127.0.0.1 and a fake DNS. Git fetch/pull/push were the only network use.
- Session record (standing rule): all runs were on this PC from `T:\010_AITOOLS\JARVIS-ENGINE`, writing to `70_LOGS` and `%TEMP%\jx-*` fixtures (removed by the tests). A full run I stopped early, after editing `channels.py` mid-run, left `jx-deploy-pefbv6q8` and `jx-repo-o9104h2b`. I removed only those two, with the suite's own `remove_fixture` (`s4br_cleanup_stopped.py`, `s4br_stopped_run_cleanup.txt`), before any proof snapshot.

## 5. CONFIRMED vs UNVERIFIED

- **CONFIRMED** (run and seen): everything in sections 2 and 4.
- **UNVERIFIED:**
  - A real DNS outage or a real resolver stall on DRABSNARGS-PC, and how long Windows' resolver actually blocks. The tests inject the stall; the cap does not depend on its length. Settle: nothing short of a real outage; the injected tests are the evidence.
  - The DNS-phase connect against the real Gmail/ntfy/Healthchecks servers with TLS. HTTPS goes through `_ResolvedHTTPSConnection` + the abortable TLS context; SMTP_SSL wraps the socket `_connect` made (class order checked: `GuardedSMTPSSL, _AbortableSMTP, SMTP_SSL, _ResolvedSMTP, SMTP`). Tested only on loopback without TLS. Settle: go-live step 6 (`send-test-alert.ps1`, all three `sent`).
  - Whether closing a socket from another thread interrupts a connect already in progress on Windows. It is registered and closed; whether the blocked call returns at once is the platform's business. Either way the cap bounds it.
  - The health tile's amber text as seen in a browser. Settle: the demo in Chrome.
  - Everything listed UNVERIFIED in the S4B handoff (real channels, Credential Manager, deploy, task, unplug, fixture, rollback): unchanged, settled by the checklist.

## 6. Known issues and limitations

- **Python still cannot stop the stuck call itself.** An abandoned worker lives until its lookup or socket call returns. The cap bounds how many there are (4 threads, a few KB each), not how long one lives.
- **While the cap is full nothing goes out**, including urgent alerts and the heartbeat. That is D31's choice; the outside watchdog then reports Jarvis DOWN after its grace period, which is the right signal for a PC whose network is stuck.
- **A refused heartbeat is not queued** (its next scheduled ping is the retry); a refused digest is tried again every 2 minutes until it goes out or the day ends.
- **Provider calls** (off in v1) count against the same cap and are refused as `network_error` when it is full; they have no separate DNS phase.
- **HTTP no longer calls `urllib.request.urlopen`** (it uses its own opener with the same certificate context and the environment's proxy handling). A probe or test that patches `urlopen` no longer intercepts it; see the `codex_s4fix_timeout.py` note above.
- The S4B handoff's "a TCP connect or TLS handshake in progress at the deadline is not shut" is narrowed: the raw socket is now registered before it connects and is shut at the deadline.
- `deliver stopped_busy` is logged once while it lasts; heartbeat `busy` rows are written every 5 minutes, digest `busy` rows every 2 minutes on a digest day.
- A `timeout` can still have been delivered (inherent, unchanged): a send that completes on the server just before the deadline is retried.
- Open issues in RESUME are otherwise unchanged.

## 7. GO-LIVE CHECKLIST FOR CJ (checks (a)-(g))

Do these in order, only after Codex says **READY** for this round. Each step gives the exact command, what you should see, and what to do if you see something else. Steps marked *(simulated)* were run here with fakes and throwaway folders (`python -B 40_TESTS\golive_simulation.py`, output `70_LOGS/s4br_golive_sim.txt`: every simulated step PASS). **A simulated PASS is not physical acceptance**: nothing in this list has been run for real. Commands that start with `powershell` are typed in a normal (not administrator) PowerShell window; `jarvis` below stands for the deployed command line:

`python -B C:\Jarvis\current\20_SRC\jarvis_engine\run_jarvis.py --home C:\Jarvis\home`

(2026-10-28, UI round: these steps used to say `R ...`, a shortcut that PowerShell's built-in alias `R` broke. The installer now adds a real `jarvis` command, `C:\Jarvis\bin\jarvis.cmd`, which runs exactly that command line, so `jarvis doctor` works in any new window. The checks still to do, for v1.0.5, are in `10_DOCS/GOLIVE_CHECKLIST.md`.)

**Planned downtime.** From step 6 on, Healthchecks expects a ping every 5 minutes (plus 10 minutes' grace) and emails you when one is missing. Between step 6 and step 10 Jarvis is not running yet, and checks (b), (c), (e) and (g) stop it on purpose. Either do steps 6-10 within about 15 minutes, or press **Pause** on the check in Healthchecks after step 6 and **Resume** after step 10. Do the same around (c), (e) and (g): each stops Jarvis for a minute or several (during the 30 minutes of (e) Jarvis runs and pings normally). Do NOT pause Healthchecks for (b): (b) tests that it emails you.

**If the internet drops during a check (new, D31).** Jarvis keeps at most 4 connections out at a time. If they all stay stuck for 5 minutes, the dashboard's health tile turns amber with "Jarvis can't send anything right now ... N messages are waiting" and one WARN "Jarvis can't send anything right now" is queued; it and every waiting alert go out, in order, once the connection works again. If that happens during (a), (b) or (f), redo that check after the connection is back.

**v1 is LIVE only when checks (a), (b), (c), (d), (e), (f) and (g) have ALL passed on this PC.** Tell me (or Codex) which passed, and paste any line that looked wrong.

### A. Accounts (real-world only)

1. **Gmail app password.** Google Account -> Security -> turn on **2-Step Verification** -> then **App passwords** -> create one named "Jarvis".
   - Expect: a 16-letter password, shown once. Keep that page open for step 4.
   - If "App passwords" is missing: 2-Step Verification is not on yet (or the account does not allow app passwords); turn it on and look again.
2. **ntfy topic.** Install the ntfy app on your phone. Make up a topic name of 16-64 letters, digits, `-` or `_` (your password manager's generator is ideal; anyone who knows it can read your alerts). In the app: Subscribe -> server ntfy.sh -> that topic.
   - Expect: the topic listed in the app. Nothing else to subscribe to (Jarvis itself reads the acknowledgement topic).
3. **Healthchecks.** Create a free account at healthchecks.io -> Add Check -> name "Jarvis", **Period 5 minutes, Grace 10 minutes**. Integrations -> Email -> your own address (confirm it if asked) and make sure it is ticked for this check. Copy the ping URL (`https://hc-ping.com/...`).
   - Expect: the check listed as "new"; the email integration listed as active.
   - If the email integration says unconfirmed: click the link in the confirmation email first.

### B. Secrets and the backup key

4. **Store the alert secrets** *(simulated)*:
   `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\set-alert-secrets.ps1`
   Type your address, the app password, the ntfy topic from step 2 and the ping URL (nothing shows while you type).
   - Expect four lines: `email: stored`, `gmail_app_password: stored`, `ntfy_topic: stored`, `healthchecks_url: stored`. The script never shows any of them.
   - If `ntfy_topic: not stored: too short (16 or more characters)` or `empty`: rerun with `-Only ntfy_topic`. If `not stored: Windows error <n>`: send me that line.
5. **Make the backup key** *(simulated)*:
   `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\set-backup-key.ps1`
   - Expect `backup key: stored`, then **YOUR RECOVERY KEY** (44 characters). Save it in your password manager NOW; it is never shown again. Close the window after.
   - If `not stored: a backup key already exists`: a key is already there; keep it if you saved its recovery key. Only if you did not, rerun with `-Replace` (backups made with the old key then need the old recovery key).
6. **Test the three channels** *(simulated)*:
   `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\send-test-alert.ps1`
   - Expect `email:    sent`, `push:     sent`, `heartbeat: sent`, `Result: all three sent`; then the test email in your inbox, the test push on your phone, and a ping on the Healthchecks check. Now see "Planned downtime" above.
   - If `email: auth_error`: the app password is wrong; rerun step 4 with `-Only gmail_app_password`. `push: http_error` or no push: check the topic in the app equals what you typed (`-Only ntfy_topic`). `heartbeat: no_secret`: the URL must start with `https://` (`-Only healthchecks_url`). `timeout` on any line: the service did not answer within 30 seconds; try again in a few minutes. Anything else: send me the lines.

### C. Release, install, start

7. **Tag the release** *(simulated on a fixture repo)*, once Codex's READY audit file is committed and pushed:
   `git -C T:\010_AITOOLS\JARVIS-ENGINE tag -a v1.0.0 -m "Jarvis v1" -m "Audit: 60_AUDIT/<the READY audit file>.md" -m "Tests: 717"`
   then `git -C T:\010_AITOOLS\JARVIS-ENGINE push origin v1.0.0`.
   - Expect: the tag on GitHub. **717** is the test count measured in this handoff (`Ran 717 tests`); if Codex's READY audit reports a different count for the audited code, use Codex's number.
   - If the push is refused: send me the message. Never move a tag that is already on GitHub (the deploy refuses a moved tag); make the next number instead.
8. **Deploy** *(simulated on throwaway roots)*:
   `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\deploy-jarvis.ps1 -Tag v1.0.0`
   - It takes about 6 minutes (it runs the release's own tests). Expect the line `The JarvisEngine task is not installed yet, so nothing was started` and `DEPLOYED v1.0.0 (previous: ; started: False)`; `C:\Jarvis\releases\v1.0.0` and `C:\Jarvis\current` exist.
   - If `DEPLOY FAILED (<step>): <why>`: send me the line. From D6 on it ends with `current is <release>`, read back from `C:\Jarvis\current` (`none` on a first deploy). `REFUSED ... redirected` or `aitools_volume` means a folder on the way to C:\Jarvis is a link; do not work around it.
9. **Install the logon task** *(simulated with an injected register)*, in a normal (not administrator) window:
   `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis-task.ps1`
   - Expect `INSTALLED JarvisEngine: ...pythonw.exe -I -B "C:\Jarvis\current\20_SRC\jarvis_engine\run_jarvis.py" --home "C:\Jarvis\home" core`.
   - If access is denied: you are in an administrator window or another account; use your own normal window.
10. **Start and check** *(doctor simulated)*: `Start-ScheduledTask -TaskName JarvisEngine`, wait 6 minutes, then `jarvis doctor`.
    - Expect every line `[ok]` (including the four alert secrets, "the backup key is stored" and "the last watchdog heartbeat went out (sent_ok)"), `[info] this code runs from release v1.0.0`, `[info] logon task JarvisEngine: Running`, `Result: nothing wrong`; on Healthchecks the check turns green with a ping every 5 minutes. Resume the Healthchecks check if you paused it.
    - If a secret shows PROBLEM: the task cannot read Credential Manager as you (the open assumption); send me the doctor output. If the task is not Running: `Get-ScheduledTaskInfo -TaskName JarvisEngine` and send me LastTaskResult.

### D. The go-live checks (D30 #3 and D24; v1 is LIVE only when (a)-(g) all pass)

11. **Check (a): a real urgent alert and the phone Acknowledge** *(simulated with fakes)*: `jarvis test-critical`
    - Expect `Recorded TEST urgent alert <n>.` and, within a minute, a push "Jarvis CRITICAL: TEST: urgent alert test" with an **Acknowledge** button, plus an email. About 15 minutes later the push comes again. Tap **Acknowledge** on the phone; within a minute `jarvis status` shows `Open alerts: 0`, and no more pushes come in the next 30 minutes.
    - If no push: check the app's subscription (step 2). If Acknowledge does nothing after 2 minutes: stop it with `jarvis ack --id <n>` and send me what happened (the phone path then fails this check).
12. **Check (b): a missed watchdog ping, then recovery** (real-world only; the "failing check withholds the heartbeat" logic is simulated): `Stop-ScheduledTask -TaskName JarvisEngine`, wait 20 minutes.
    - Expect an email from Healthchecks that the "Jarvis" check is DOWN. Then `Start-ScheduledTask -TaskName JarvisEngine`; within 6 minutes a second email that it is UP again, and `jarvis doctor` says `nothing wrong`.
    - If no DOWN email after 20 minutes: in Healthchecks, check the email integration is ticked for this check and confirmed.
13. **Check (c): backup and restore on the live install** *(simulated on throwaway roots)*:
    - `jarvis backup-now` -> expect `Backup written: jarvis-backup-<date>-<time>.jvbk (<n> bytes) in C:\JarvisBackup.` and `Offsite copy: off (not set up).`
    - Restore that file with the recovery key you saved (this proves the key works):
      `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\restore-jarvis.ps1 -File C:\JarvisBackup\<that file> -UseRecoveryKey`
      -> expect `RESTORED into release v1.0.0: RESTORED ok <n> (failed set kept in C:\Jarvis\backups\rolled-back_v1.0.0_<time>) (started: True)`, then `Jarvis's records now say: restored from=<that file> at <time>.`
    - Wait 6 minutes, then `jarvis doctor`. Expect `Result: nothing wrong`, `[info] last restore: from <that file>, at <time> UTC (...)`, and `[info] last good backup:` showing the newest backup recorded BEFORE that copy was made, or `none yet` if `backup-now` was the first one. It never shows the file you restored: a copy cannot contain its own success record (it is taken first). Jarvis's records go back to the moment of that backup, a few minutes.
    - If `RESTORE FAILED (X1 check): ... nothing was changed`: the key does not match; try without `-UseRecoveryKey` (the stored key) and tell me which one worked. Any other `RESTORE FAILED`: send me the line; the old database is kept in `C:\Jarvis\backups`. If `Jarvis's records now say: the restore could not be noted ...`: the restore itself worked; send me that line.
14. **Check (d): unplug and replug AITOOLS with Jarvis running** *(simulated with injected volumes)*: unplug the drive, wait 1 minute, `jarvis status`; plug it back, wait 1 minute, `jarvis status`.
    - Expect in the line `Since Jarvis started (...)`: after the unplug `AITOOLS drive events: ... not_mounted_here at <time>` and after the replug `..., mounted at <time>`, each within a minute; `Alerts raised:` unchanged (no alert); `jarvis doctor` still `nothing wrong`.
    - If nothing changes after 2 minutes: send me the `jarvis status` output.
15. **Check (e): start Jarvis with AITOOLS UNPLUGGED** *(simulated with injected volumes)*:
    - `Stop-ScheduledTask -TaskName JarvisEngine`; unplug the AITOOLS drive; `Start-ScheduledTask -TaskName JarvisEngine`; wait 1 minute; `jarvis status`.
    - Expect: `Since Jarvis started (<now>, release v1.0.0): AITOOLS drive events: 1: not_mounted_here at <time>. Alerts raised: 0.`
    - Wait 30 minutes with the drive still unplugged; `jarvis status` again. Expect exactly the same line: still **1** drive event and **0** alerts raised; no alert email or push arrived. `jarvis doctor` says `nothing wrong` (Healthchecks stays green: Jarvis is running and healthy, it only cannot see the drive).
    - Then plug the drive back in, wait 1 minute, `jarvis status`: expect `AITOOLS drive events: 2: not_mounted_here at ..., mounted at <time>` and still `Alerts raised: 0`.
    - If there are 2 or more events while unplugged, or any alert: send me the `jarvis status` output. Recovery: just plug the drive back in; nothing else changes.
16. **Check (f): kill the acceptance fixture until Jarvis gives up** *(simulated with a fixture service and fake email)*. Do it outside quiet hours (07:00-22:00), with the drive plugged in.
    - `jarvis acceptance start-fixture` -> expect `Asked Jarvis to start the acceptance fixture...`; after 5 seconds `jarvis status` lists `acceptance-fixture` as `running` with `restarts 0`.
    - `jarvis acceptance kill-fixture` -> expect `Asked Jarvis to kill the acceptance fixture as if it had crashed...`. Within a minute `jarvis status` shows it `running` again with `restarts 1` (detection and restart), and ONE email "[Jarvis WARN] The helper "acceptance-fixture" stopped unexpectedly and was restarted" arrives.
    - Repeat `jarvis acceptance kill-fixture` and wait for `running` each time (restarts 2, 3, 4, 5; the waits grow to about 16 seconds). These restarts send no more emails (they count up on the same alert; only if more than 15 minutes pass between two kills does another such email come, which is normal).
    - The 6th kill (after 5 restarts within the hour): expect `jarvis status` to show it `failed` (`[failed]`), and exactly ONE email plus one push "Jarvis CRITICAL: The helper "acceptance-fixture" stopped and Jarvis gave up restarting it" (the push repeats every 15 minutes until acknowledged). A suggested fix appears in the dashboard's Needs-you inbox.
    - Acknowledge it: tap **Acknowledge** on the push, or `jarvis ack --id <the alert number in the email>`. Expect `jarvis status` -> `Open alerts: 0` and no more pushes.
    - Clean up: `jarvis resume --service acceptance-fixture` (Jarvis starts it again), wait 5 seconds, `jarvis acceptance stop-fixture`; `jarvis status` shows it `stopped`.
    - If a kill is not followed by a restart within 2 minutes, or more than one CRITICAL email comes: send me the `jarvis status` output. Recovery: `jarvis acceptance stop-fixture` (or `jarvis pause`) stops it.
17. **Check (g): a real rollback** *(simulated on throwaway roots and a fixture repo)*:
    - Make the second release v1.0.1 exactly as `10_DOCS/RELEASES.md` says (a release note only; the same READY audit and test count).
    - Pause the Healthchecks check. `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\deploy-jarvis.ps1 -Tag v1.0.1` -> expect `DEPLOYED v1.0.1 (previous: v1.0.0; started: True)`; `jarvis status` -> `Since Jarvis started (..., release v1.0.1)`.
    - `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\rollback-jarvis.ps1` -> expect `ROLLED BACK from v1.0.1 to v1.0.0 (started: True)`.
    - Then: `jarvis doctor` -> `[info] this code runs from release v1.0.0`, `[info] the core is running`, `Result: nothing wrong`; `jarvis status` -> `Since Jarvis started (<time>, release v1.0.0)` (the action log's core_start for v1.0.0). Resume the Healthchecks check.
    - If `ROLLBACK FAILED (<step>): ...`: the message ends with where `current` really points and whether Jarvis runs; send me the line. If Jarvis is stopped and current is v1.0.0: `Start-ScheduledTask -TaskName JarvisEngine`. If current is v1.0.1: `Start-ScheduledTask -TaskName JarvisEngine` runs v1.0.1 (it works; it is the same code).
18. **v1 is LIVE** when checks (a)-(g) all passed. Tell me (or Codex) which passed, and paste any line that looked wrong.

### E. Rolling back, stopping, uninstalling

- **Stop everything at once:** `jarvis pause` (the kill switch: nothing runs or sends; heartbeats say PAUSED so Healthchecks does not alarm). `jarvis resume` undoes it.
- **Go back to the previous release:** pause the Healthchecks check, then `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\rollback-jarvis.ps1` -> expect `ROLLED BACK from <new> to <old> (started: True)`. Any `ROLLBACK FAILED (...)` says where `current` really points (read back, not assumed) and whether Jarvis runs; send me that line.
- **Put a backup back:** check (c)'s restore command with any file from `C:\JarvisBackup`.
- **Uninstall:** `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\uninstall-jarvis-task.ps1` -> expect `REMOVED JarvisEngine`. The script stops the task at once (Jarvis stops now) and then removes it, so Jarvis no longer starts at logon. Pause or delete the Healthchecks check first, or it will email you that Jarvis is down. `C:\Jarvis` (data and releases) and `C:\JarvisBackup` stay until you remove them by hand; keep the backups and the recovery key if you may want the data back. The Credential Manager entries (`Jarvis/alert/*`, `Jarvis/backup/key`) can be removed in Windows' Credential Manager.

## 8. Needs CJ decision

1. **Dispatch Codex** for the scoped re-audit below.
2. **D31 defaults as built** (confirm or change): 4 workers, WARN after 5 minutes, DNS deadline 10 s inside the 30 s send deadline, a busy digest retried every 2 minutes, a refused heartbeat not queued.
3. Still open from the S4B handoff (section 7, items 2-6): v1.0.1 as a release-note-only release, the fixture kill by the core, offsite failures as `failed`, the two small extras, and the older default numbers.

## 9. Files touched (9e5d146..HEAD)

- `20_SRC/jarvis_engine/`: `outbound.py` (cap, `OutboundBusy`, `DnsTimeout`, `resolving()`, `pressure()`, `configure()`), `channels.py` (`_connect`, the resolving HTTP/SMTP classes, `_open`, `Outcome`, `busy`), `alerts.py` (busy handling, `record` detail, `waiting`, stuck state, `network_stuck` template), `core.py` (`configure` at start, `_watch_outbound`), `digest.py`, `heartbeat.py`, `openai_compat.py`, `config.py` + `default_config.json` (`outbound` section), `registry.json` (re-pinned).
- `20_SRC/jarvis_gui/runtime.py` (health tile `network`).
- `40_TESTS/`: new `test_outbound_cap.py`; `test_outbound_deadlines.py` (`Trickle(nbytes)`, `to_loopback(port, host)` now redirects `channels._open`, heartbeat code `send_timeout`).
- `10_DOCS/OPENJARVIS_PARITY_MAP.md` (D31), `10_DOCS/STEP4_DESIGN.md` (section 16).
- `50_HANDOFF/` this file; `RESUME.md`.
- Not touched: `CLAUDE.md`, `AGENTS.md`, `10_DOCS/LEGACY_CLAUDE_20260525.md`, `10_DOCS/ENGINE_NOTES.md`, `10_DOCS/PHASE0_GROUND_TRUTH_20261017.md`, 30_SCRIPTS, the legacy code.

## AUDIT SCOPE FOR CODEX

- **Range:** `9e5d146..HEAD`.
- **Scoped check of S4BR-01 and S4B-03:**
  - `outbound.bounded` admission and `_prune` (does a place free only when the thread has ended?), `_overdue` (DNS vs send deadline, wake races), `resolving()` (abandoned lookups never connect), `on_abort`.
  - `channels._connect` and the HTTP/SMTP connection classes (TLS still wraps with certificate and host checks; SMTP class order), `_category`/`Outcome`.
  - The dispatcher's `busy` path (nothing recorded, tokens restored, `stopped_busy` once), the digest and heartbeat `busy` paths, the provider mapping.
  - The core's `_watch_outbound` (threshold, one event and WARN, `network_ok`, stale-state clear), the health tile.
  - D31 points 1-7 against section 3. `40_TESTS/test_outbound_cap.py` and the reruns, especially `codex_s4b_dns_workers.py`.
- **Quick regression:** the full suite in both modes, the PowerShell tests in both shells, and the earlier saved probes, run under `70_LOGS/s4br_probe_guard.py` (required for `codex_s4fix_timeout.py`, see section 2).
- **Suggested commands:**
  - `python -B -m unittest discover -s 40_TESTS -t 40_TESTS` (canonical long TEMP/TMP), again with `JARVIS_GUI_LIVE=1`.
  - `python -B -m unittest -v test_outbound_cap` from `40_TESTS`.
  - `python -B 70_LOGS\s4br_probe_guard.py 70_LOGS\codex_s4b_dns_workers.py`.
  - `python -B 70_LOGS\s4br_probe_guard.py 70_LOGS\s4br_dns_workers.py`.
  - `python -B 40_TESTS\soak_step4.py --minutes 30`.
