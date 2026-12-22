# Go-live checklist: what is left (reconciled 2026-10-30)

v1 counts as LIVE only when all seven checks (a)-(g) have passed on DRABSNARGS-PC (D30 #3, D24).
The full wording of each check, with what to do when something looks wrong, is in section 7 of
`50_HANDOFF/HANDOFF_20261020_s4br.md` (steps 14-17). This page says which are done and what is
left, with the new `jarvis` command.

## Done (PASSED on v1.0.3)

- (a) a real urgent alert and the phone Acknowledge;
- (b) a missed watchdog ping, then recovery;
- (c) a backup and a restore on the live install. (Your first restore attempt stopped with
  "PermissionError; Jarvis is stopped" and the second one worked: that was A108-02, fixed in the
  UI round. The restore now waits for, or stops, every Jarvis program that still holds the
  database, and if anything fails it puts the old database back and starts Jarvis again.)

## Before the remaining checks

The former audit/tag requests are complete: A109E has a scoped READY and v1.0.6 is published (see [RESUME](../RESUME.md), the single current status/decision list). Installed release and enabled settings are unverified here. The record below retains (a)-(c) passed on v1.0.3; no later completion evidence for (d)-(g) was found. Do not infer installation from a tag or rerun old upgrade steps based only on this page.

Before later host checks, establish the installed baseline with authorized doctor/status evidence and follow the [A109 handoff's CJ STEPS AFTER READY](../50_HANDOFF/HANDOFF_20261029_a109.md) and [release guide](RELEASES.md). The A109 plan uses v1.0.6 for (d)-(f) and proposes a same-code v1.0.7 for (g). The original D40 docs-only-v1.0.6 plan is superseded by the actual A109 tag. New release work/installation is outside the documentation session.

`jarvis` is `C:\Jarvis\bin\jarvis.cmd`, which runs
`python -I -B C:\Jarvis\current\20_SRC\jarvis_engine\run_jarvis.py --home C:\Jarvis\home ...`.
If a window says `jarvis` is not recognized, it was opened before the install: open a new one.

## Remaining physical checks, after verifying the installed baseline

### (d) Unplug and replug AITOOLS with Jarvis running

Unplug the drive, wait 1 minute, `jarvis status`; plug it back in, wait 1 minute, `jarvis status`.

- Expect in the line `Since Jarvis started (...)`: after the unplug `AITOOLS drive events: ...
  not_mounted_here at <time>`, after the replug `..., mounted at <time>`, each within a minute;
  `Alerts raised:` unchanged; `jarvis doctor` still `nothing wrong`. The dashboard keeps working
  and shows "not mounted here" while the drive is out.
- If nothing changes after 2 minutes: send the `jarvis status` output.

### (e) Start Jarvis with AITOOLS UNPLUGGED

Run the commands from `C:\` (not from T:, which is about to go away).

1. `jarvis stop` (from the release that has it, D176; on v1.1.42 and older, or if it does not say
   `Jarvis has stopped`: `Stop-ScheduledTask -TaskName JarvisEngine`); unplug the AITOOLS drive;
   `Start-ScheduledTask -TaskName JarvisEngine`; wait 1 minute; `jarvis status`.
   Expect `Since Jarvis started (<now>, release v1.0.5): AITOOLS drive events: 1: not_mounted_here at <time>. Alerts raised: 0.`
2. Wait 30 minutes, drive still out; `jarvis status` again: exactly the same line (1 event,
   0 alerts), no alert email or push. `jarvis doctor` says `nothing wrong`.
3. Plug the drive back in, wait 1 minute, `jarvis status`: `AITOOLS drive events: 2:
   not_mounted_here at ..., mounted at <time>` and still `Alerts raised: 0`.

If there are 2 or more events while unplugged, or any alert: send the `jarvis status` output.

### (f) Kill the acceptance fixture until Jarvis gives up

Outside quiet hours (07:00-22:00), drive plugged in. Same steps as s4br step 16, with `jarvis`:

1. `jarvis acceptance start-fixture`; after 5 seconds `jarvis status` lists `acceptance-fixture`
   `running` with `restarts 0`.
2. `jarvis acceptance kill-fixture`: within a minute it is `running` again with `restarts 1`, and
   ONE WARN email "The helper "acceptance-fixture" stopped unexpectedly and was restarted" arrives.
3. Repeat the kill, waiting for `running` each time (restarts 2, 3, 4, 5; no more emails).
4. The 6th kill: `jarvis status` shows it `failed`; exactly ONE CRITICAL email and push "Jarvis
   gave up restarting it"; a suggested fix in the dashboard's Notifications tab, under "Needs you" (sphere round: the side tabs replaced the old inbox strip).
5. Acknowledge it (the push button, or `jarvis ack --id <n>`): `Open alerts: 0`.
6. Clean up: `jarvis resume --service acceptance-fixture`, wait 5 seconds,
   `jarvis acceptance stop-fixture`; `jarvis status` shows it `stopped`.

### (g) A real rollback, using two qualified releases

The later A109 plan proposes upgrading a verified v1.0.6 baseline to a docs-only v1.0.7 with identical audited code, then rolling back to v1.0.6. See [RELEASES](RELEASES.md) for the qualification limits. This is a pending verification plan, not an approval or a claim either release is installed. Never move existing tags or use v1.0.1/v1.0.4.

In a later authorized acceptance session, record both qualified release identities and test counts, the upgrade result, the rollback result, and final doctor/status. Pause Healthchecks around planned downtime and resume afterward, as the historical S4BR checklist directs. Expected final state: the selected earlier release is running and doctor reports nothing wrong. No rollback or new tag is authorized by this documentation edit.

If `ROLLBACK FAILED (<step>): ...`: the message ends with where `current` really points and whether
Jarvis runs; send that line.

**v1 is LIVE** when (d), (e), (f) and (g) have also passed. Tell Claude Code or Codex which passed,
and paste any line that looked wrong.
