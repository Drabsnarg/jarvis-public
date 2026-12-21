# Handoff: Audit 1 fixes A1-01..A1-04, plus A1-05 (found by the builder)

Date: 2026-10-22. Builder: Claude Code (Opus 5.5), machine `CJ`. Audit fixed: `60_AUDIT/AUDIT_20261021_audit1-s4br-step5-hardening.md` (committed `b84319c`). Range `b84319c..HEAD`. Work on `main`.

## 1. In plain words

All four things Codex found are fixed, each with a test that failed first and passes now. A fifth (A1-05) was found by the builder and is fixed the same way.
- **A1-01 (Claude shares the 4-connection limit).** A Claude call now needs one of the 4 outbound places, like email, push and the free AI services. When all 4 are taken it is refused at once and nothing starts. Its place stays taken until the Claude program has really finished. Local AI (Ollama) stays outside the limit, as you decided (D34). New note: the limit counts inside one program only. Two commands you run by hand (`test-alert` and `bench`) have their own 4.
- **A1-02 (honest drafts).** The draft email now describes only what the sample page really has, read back from the page itself: the phone layout, "one small page with no scripts", and the business's phone or email only if the page shows them. It no longer promises https (Jarvis hosts nothing), speed, or contact details it never found. What Jarvis doesn't know is left as a blank for you: `[YOUR NAME / WHAT YOU DO]` (replacing "I am a local web designer"), `[YOUR CONTACT DETAILS ...]`, and `[THEIR PHONE / EMAIL - not found on their website ...]`. The sample page's footer no longer says "by an independent web designer" either.
- **A1-03 (resume closes the to-do).** When you resume a helper, its "suggested fix" to-do now closes once and is logged, even if the helper is running fine. A healthy helper is not restarted and nothing is sent.
- **A1-04 (the code check sees more spellings).** The test that lists every place that can reach the network or start a program now also catches `from os import system`, `import os as x`, `getattr(os, ...)`, `__import__(...)` and every `ShellExecute`/`CreateProcess`/`WinExec`/`shell32` spelling. It is described as a change-detection check for reviewers, not a security wall.
- **A1-05 (email no longer asks for this PC's name).** When Jarvis greets the mail server it used to let Python look up this PC's own name first. That lookup sits outside Jarvis's time limits, so it could hold up an alert, and it told the mail server the PC's name. Every mail session now introduces itself as the fixed name `jarvis.local`. The one test that failed under the auditor's network guard (section 6) now passes there, with nothing refused.

Test results: on the A1-05 code the full suite has **922 tests** and passed twice in each mode, exit 0 every time; the PowerShell tests passed in both shells. On the A1-04 code (918 tests) the 30-minute soak used no network, and T: and the other 13 projects did not change. Nothing new was switched on.

## 2. Each finding: commit, test, probe re-run

| Finding | Commit | Test that failed first (before log) -> passes (after log) | Codex's probe re-run through the no-network guard |
|---|---|---|---|
| A1-01 MEDIUM | `ae38d52` | `test_engine_claude.SharedOutboundCap` (3: full pool refuses and starts nothing; the place is held while the child runs; an overdue child keeps its place until it ends) and `test_engine_wrapper.ClaudeLane.test_full_outbound_pool_refuses_claude_and_runs_nothing` (the probe's shape: 4 blocked workers, normal `wrapper.call`). `70_LOGS/a1fix_01_before.txt` (3 failures, 1 error) -> `a1fix_01_after.txt` (94 tests OK) | `a1fix_probe_codex_a1_claude_cap.txt`: `POOL (4, 4) CLAUDE FAKE RUNNER CALLS [] RESULT OK False`, call recorded `network_error`; `AFTER workers 0`; the probe's reproduction assert now fails (exit 1, expected); guard refused 0 |
| A1-02 MEDIUM | `9479667` | `test_sample_maker.DraftMatchesSample` (3: every "What the concept has" line maps to a feature the TEST'S OWN parser finds in the stored page; the no-contact/http fixtures make no contact or https claim and carry the blanks; contact is claimed only as the page shows it; a page without the viewport gets no phone-layout sentence) and the footer check in `Page`. `a1fix_02_before.txt` (4 failures, 4 errors) -> `a1fix_02_after.txt` (105 tests OK) | Codex's `codex_a1_independent.py` stops at its first (allowlist) assert, now failing as expected, before its draft section. `a1fix_probe_draft.py` runs that draft section unchanged (real fixture finder and builder, AI off, NoRenderer) and prints the new draft and page: `a1fix_probe_a1fix_probe_draft.txt`, 11 checks HOLD, guard refused 0. Draft text in section 3 |
| A1-03 MEDIUM | `07aef9d` | `test_team_runtime.Failures.test_resume_closes_a_running_workers_failure_task_once_without_a_restart` (the probe's shape; also: same pid, no start/stop/restart rows, no new alert or delivery row) and `test_tasks.ResumeClosesTheTaskOnce` (running, paused, second-resume) plus `ProposedFix` (failed) now checking one close and one `after_resume` start. `a1fix_03_before.txt` (3 failures: the running and second-resume cases; paused and failed already passed) -> `a1fix_03_after.txt` (376 tests OK, skipped 10) | `a1fix_probe_codex_a1_resume.txt`: `AFTER resume task count 0`, `RESUME LOG [('task', 'proposed_fix'), ('resume', 'requested'), ('task', 'closed')]`; the reproduction assert ("expected reproduction disappeared") now fails, exit 1, expected; guard refused 0 |
| A1-04 LOW | `f476fd2` | `test_outbound_inventory`: `SPELLINGS` (20 spellings checked at `sites()` level), `NegativeMutations` (runs the two unchanged gate tests on a copy of 20_SRC with one parsed-only extra file per spelling; each must fail, the clean copy must pass), `test_ordinary_os_use_is_not_a_site`. `a1fix_04_before.txt` (28 failures; 12 spellings passed the gate) -> `a1fix_04_after.txt` (10 tests OK) | `a1fix_probe_codex_a1_independent.txt`: `ALLOWLIST DIRECT-IMPORT BYPASS test passes= False sites= {'os.system'}` (before: `True`, `set()`); the socket mutation still fails the gate; guard refused 0 |
| A1-05 MEDIUM (builder) | `7e50aff` | `test_outbound_cap.EhloName` (3: `socket.getfqdn`/`gethostbyaddr`/`gethostname` patched to raise -> a real `EmailChannel` + `smtp_transport` send to the loopback SMTP sink still answers `sent`, none of them called, the sink saw `EHLO jarvis.local`; `getfqdn` patched to hang 3 s -> the send returns in under 2 s and never calls it; both SMTP classes and the real `GuardedSMTPSSL` factory use `EHLO_NAME`) and `test_outbound_inventory.NegativeMutations.test_an_own_name_lookup_in_a_file_that_imports_socket_fails_the_gate` (plus 4 lookup spellings in `SPELLINGS`). `a1fix2_05_before.txt` (2 failures, 1 error: `'network_error' != 'sent'`, `('sent', [1]) != ('sent', [])`, no `EHLO_NAME`) -> `a1fix2_05_after.txt` (72 tests OK in the 7 affected modules) | Email modules under the guard (`70_LOGS/a1fix2_email_guarded.py`: test_outbound_cap, test_outbound_deadlines, test_channels_email, test_alert_sinks, test_profiles): before `a1fix2_05_guard_before.txt` 46 tests, 1 failure (`test_queued_sends_are_kept_and_drain_in_order_once`), guard refused 8 `gethostbyname('CJ')`, exit 1; after `a1fix2_guard_a1fix2_email_guarded.txt` 49 tests OK, refused 0, exit 0. `codex_a1_focused.py` under the guard: `a1fix2_guard_codex_a1_focused.txt` 91 tests OK, refused 0, exit 0 |

### How each fix works
- **A1-01.** `claude_cli.ClaudeCli.attempt` runs its runner (real or fake) inside `outbound.bounded(run, deadline_s=timeout_s + CHILD_GRACE_S)`, `CHILD_GRACE_S` = 10 s. `OutboundBusy` (pool full, or offline-only) -> `ProviderError("network_error")`, `last_spawned` false, so the call-log row says `network_error`, `spawned` 0, as the free-cloud HTTP transport already did. The runner's own timeout ends the child first; the pool deadline is a backstop. Past it the attempt is `timeout` but the worker keeps its place until the runner returns, that is until the child has ended. Docs: `OUTBOUND_INVENTORY.md` gains a "D31 pool coverage" section and corrected Claude/HTTP rows; `STEP4_DESIGN.md` section 16 gains "Claude in the pool" and "Per-process, not machine-wide" (with a Needs CJ decision for any future adapter in a separate service process); the default config's D31 note is corrected.
- **A1-02.** `sample.features(page)` parses the built page bytes: phone/email from the header bar, `mobile` = device-width viewport plus the template's `@media`, `static` = `active_content()` empty, `kb` = rounded size. `pitch.draft(prospect, shots, features)` writes "What the concept has" only from that (`pitch.concept_lines`). Never written: https, hosting, speed, "details up to date". Blanks: `IDENTITY_PLACEHOLDER`, `CONTACT_PLACEHOLDER`, `THEIR_CONTACT_PLACEHOLDER` (only when the page shows neither phone nor email). The CAN-SPAM checks (`pitch_problems`) are unchanged. `STEP5_DESIGN.md` sections 3 and 5 updated.
- **A1-03.** `control.resume(<node>)` also writes `engine_state` `resume_request:<node>` = `"<newest task id for that node then>:<uuid>"` in the same transaction. Each `_apply` the core takes those requests (`control.resume_requests`), closes that node's open tasks up to that id (`tasks.close_for(..., up_to=)`, one `task closed` row each), then removes the request only if it is unchanged (`resume_request_done`, compare-and-delete, so a newer resume made meanwhile is not lost). The paused->running and failed->cleared edges still do the restart, and no longer close tasks. A task written after the resume is not closed by it.
- **A1-04.** `sites()` tracks names bound to `os`/`nt`/`posix`; reports `from os import <watched>` (with `as`, and `*`), `<alias>.<watched>`, `getattr(<alias>, "<watched>")`, `__import__`/`importlib.import_module` with a constant watched name, imports of `_winapi`/`_posixsubprocess`/`nt`/`posix`, and any name, attribute or string naming `ShellExecute*`, `CreateProcess*`, `WinExec` or `shell32`. The current 20_SRC still matches `ALLOWED` exactly. The module doc and `OUTBOUND_INVENTORY.md` call it a change-detection gate and list what it does not catch (run-time-built names, `exec`, computed `importlib` names, modules loaded from elsewhere).
- **A1-05.** Without `local_hostname`, `smtplib.SMTP.__init__` calls `socket.getfqdn()` (a reverse lookup), and for a dotless answer such as this PC's `CJ` also `gethostbyname(gethostname())`. That happens inside the bounded worker but outside the D31 resolve-then-connect step and its `dns_timeout`, so a slow name service holds a worker place until the full send deadline, and the EHLO line carries the PC's name. `channels.EHLO_NAME = "jarvis.local"`; a `_NamedSMTP` mixin, first in both `GuardedSMTPSSL` and `GuardedSMTP`, fills in `local_hostname=EHLO_NAME` when none is given (so the test factories get it too), and the real factory passes it explicitly. 20_SRC has no other SMTP construction and no `email.utils.make_msgid` (which also calls `getfqdn`). Inventory: `getfqdn` and `gethostbyaddr` are now watched spellings (`socket.<f>`, an alias of socket, `getattr`, `from socket import`). No 20_SRC code calls either (`getfqdn` appears only in a `server.py` comment), so `ALLOWED` is unchanged. `OUTBOUND_INVENTORY.md` explains why they are watched and that a call made inside the standard library is not visible to the scan, which is why the behaviour tests exist. Registry re-pinned.

## 3. The new draft (fixture Rosa's Bakery: http only, no phone, no email)

```text
Hello Rosa's Bakery team,

I am [YOUR NAME / WHAT YOU DO]. I came across your website (http://rosas-bakery.example/) and put together a free one-page concept of how a refreshed site could look.

This is a concept I built from the public information on your website. It is not affiliated with Rosa's Bakery and nothing has been changed on your site.

What I noticed on your current site:
- The site does not use a secure (https) connection, so browsers mark it "Not secure".
- The site is not set up for phones (it has no mobile layout).
- Its copyright notice says 2014, so the site looks unchanged for 12 years.
- The page took 4.2 seconds to load in Jarvis's check.
- There is no phone number, email address or contact link on the page.

What the concept has:
- It is laid out for phones as well as computers.
- It is one small page (about 1 KB) with no scripts and nothing loaded from other sites.

[THEIR PHONE / EMAIL - not found on their website; CJ adds it to the concept and here, or deletes this line]

You can see the concept here: [LINK TO THE SAMPLE - CJ adds this before sending]

If you would like to talk about it, just reply to this email. If not, no problem at all.

Best regards,
[YOUR NAME]
[YOUR CONTACT DETAILS - CJ fills this in before sending]
[YOUR PHYSICAL POSTAL ADDRESS - CJ fills this in before sending]

[OPT-OUT LINE - for example: Reply "no thanks" and I will not contact you again - CJ fills this in before sending]
```

## 4. Test results and proofs

### 4a. On `7e50aff` (A1-05; runner `70_LOGS/a1fix2_after.ps1`, summary `a1fix2_summary.txt`)

| Log in 70_LOGS | Summary | Result | Exit |
|---|---|---|---|
| a1fix2_nonlive_1.txt | `Ran 922 tests in 534.737s` | `OK (skipped=16)` | `exit=0` |
| a1fix2_nonlive_2.txt | `Ran 922 tests in 559.860s` | `OK (skipped=16)` | `exit=0` |
| a1fix2_live_1.txt (JARVIS_GUI_LIVE=1) | `Ran 922 tests in 612.208s` | `OK (skipped=7)` | `exit=0` |
| a1fix2_live_2.txt (JARVIS_GUI_LIVE=1) | `Ran 922 tests in 516.360s` | `OK (skipped=7)` | `exit=0` |

- **PowerShell tests, both shells** (inside each of the four runs): backup 30, deploy 40, deploy recovery 26, secrets 43, task 20, `RESULT: PASS` in `powershell.exe` and `pwsh.exe` every time; legacy isolation proof `IDENTICAL` in each run; GUI read-only proof `IDENTICAL` in both live runs. venv guard `RESULT: PASS (39 checks)`, exit 0, in both shells (`a1fix2_venv_powershell.txt`, `a1fix2_venv_pwsh.txt`).
- **Email tests under the no-network guard:** 49 OK, refused 0, exit 0; `codex_a1_focused.py` 91 OK, refused 0, exit 0 (section 2).
- Not re-run for A1-05 (the change is confined to the SMTP greeting name): the 30-minute soak, legacy x3, CLI stress and the snapshot proofs. Their 4b results on `f476fd2` stand. Settle if wanted: `70_LOGS/a1fix_after.ps1` on HEAD.

### 4b. On `f476fd2` (the four audit fixes)

All on HEAD `f476fd2` (the four fixes), sequential, canonical C: TEMP, no bytecode, `GIT_OPTIONAL_LOCKS=0`; runner `70_LOGS/a1fix_after.ps1`.

| Log in 70_LOGS | Summary | Result | Exit |
|---|---|---|---|
| a1fix_nonlive_1.txt | `Ran 918 tests in 387.199s` | `OK (skipped=16)` | `exit=0` |
| a1fix_nonlive_2.txt | `Ran 918 tests in 384.500s` | `OK (skipped=16)` | `exit=0` |
| a1fix_live_1.txt (JARVIS_GUI_LIVE=1) | `Ran 918 tests in 414.118s` | `OK (skipped=7)` | `exit=0` |
| a1fix_live_2.txt (JARVIS_GUI_LIVE=1) | `Ran 918 tests in 413.981s` | `OK (skipped=7)` | `exit=0` |

- **PowerShell tests, both shells** (inside every full run, 5.1 then 7): backup 30, deploy 40, deploy recovery 26, secrets 43, task 20: `RESULT: PASS` in all four runs, 0 FAIL. venv guard: `RESULT: PASS (39 checks)`, exit 0, in `powershell.exe` and `pwsh.exe` (`a1fix_venv_powershell.txt`, `a1fix_venv_pwsh.txt`).
- **Legacy subset x3** (`a1fix_legacy_x3.txt`, UTF-16 as before): each `Ran 22 tests`, `OK (skipped=5)`, isolation proof `IDENTICAL`, exit 0.
- **CLI stress** (`a1fix_stress.txt`): `rounds: 200`, `200 ok`, `RESULT: NO FAILURE IN 200 ROUNDS`, exit 0.
- **30-minute soak** (`a1fix_soak.txt`, 10:57-11:27, team ON with test data, memory, skills, research agent, fake local lane): `non-loopback network attempts: core process 0 []; services 0 []`, delivery rows 0, `repositories compared: 14; changed: none`, `files compared: 109583; changed: none`, `RESULT: IDENTICAL, NO NETWORK`, exit 0.
- **Proofs** (`a1fix_proof.txt`, snapshots before / prelive / postlive / aftersoak): all 14 repos (HEAD, status, index time) identical through the window; the other 13 identical to the end of the previous builder round; this project's 308 files unchanged; HEAD `f476fd2` throughout; `C:\Jarvis`, `C:\JarvisDev`, `C:\JarvisBackup` absent; 0 Jarvis scheduled tasks; no new `jx-*` folder; 0 python processes at the end: `PROOF RESULT: IDENTICAL AND NO LEFTOVERS`, exit 0.
- **Probe re-runs through `s4br_probe_guard.py`** (`a1fix_probes_summary.txt`, HEAD `f476fd2`):

| Probe | Exit | Guard refused | Meaning |
|---|---|---|---|
| codex_a1_claude_cap | 1 | 0 | expected: its reproduction assert fails (runner not called, `network_error`, pool (4, 4), workers 0 after) |
| codex_a1_resume | 1 | 0 | expected: "expected reproduction disappeared" (task count 0, `task closed` logged) |
| codex_a1_independent | 1 | 0 | expected: the direct-import bypass now fails the gate (`sites= {'os.system'}`); the socket mutation still fails it |
| a1fix_probe_draft | 0 | 0 | A1-02 re-check: 11 checks HOLD (first run exit 1 from an over-strict check in this new probe that also banned the true observation about their http site; corrected and re-run) |
| codex_a1_focused | 1 | 8 | environmental, see section 6: 86 of 87 pass; `test_queued_sends_are_kept_and_drain_in_order_once` fails only under the guard (`gethostbyname('CJ')`); `b84319c` fails identically |
| codex_a1_history | 0 | 0 | H1-H4/P10 before/after unchanged |
| codex_a1_qualification | 0 | 0 | still refuses: no annotated v1.0.0 tag |
| probe_queue, probe_sample, probe_misc | 0 | 0 | hardening probes hold |
| s4br_dns_workers, codex_s4b_deadlines, codex_s4b_sixkills | 0 | 0 | hold |
| codex_s4fix_timeout | 1 | 1 (`fixture.invalid`) | expected, as in the audit |

- Self-found in this session's tooling (not product): my `tail -f` monitor on `a1fix_after_progress.txt` kept the chain from appending its stage stamps (only the first two lines are there; HYPOTHESIS: a Windows file lock). Every stage's own log and exit line is intact and read directly above.

## 5. CONFIRMED vs UNVERIFIED

**CONFIRMED** (ran and saw it):
- A1-01: with the pool full, a Claude attempt (fake runner) is refused as `network_error`, `spawned` 0, the runner never called, both at adapter level and through `wrapper.call`; a running runner holds one place; an overdue runner keeps its place until it returns. Codex's probe now fails its reproduction.
- A1-02: drafts built by the real finder and builder claim only features the stored page has (checked by an independent parser); no https, speed or "up to date" claim; no contact claim without contact; identity, CJ-contact and their-contact blanks present; the CAN-SPAM blanks unchanged; the sample footer has no designer claim.
- A1-03: resume closes the node's task exactly once, logged, for a running worker (team runtime and a plain service), a paused one and a failed one; the running worker keeps its pid with no start/stop/restart rows and no new alert or delivery; a second resume closes nothing more; a task written after a resume waits for the next resume.
- A1-04: each of 20 spellings fails the unchanged gate on a copy of 20_SRC; the clean copy passes; ordinary os use is not a site; the real 20_SRC matches ALLOWED.
- Full suite 918 OK twice in each mode; PowerShell both shells; venv guard; legacy x3; stress 200; 30-minute soak; proofs (section 4b).
- A1-05: an SMTP send never calls `getfqdn`, `gethostbyaddr` or `gethostname`: it succeeds when they raise and does not wait when `getfqdn` hangs; the server sees `EHLO jarvis.local`; the real factory passes `local_hostname=jarvis.local`; under the guard the email tests and `codex_a1_focused.py` pass with 0 refused. Full suite 922 OK twice in each mode; PowerShell both shells; venv guard (section 4a).

**UNVERIFIED:**
- A1-05: that Gmail's SMTP server accepts `EHLO jarvis.local` on port 465 (only the loopback sink was used). Submission servers normally accept any EHLO name from an authenticated client (HYPOTHESIS). Settle: go-live step 6 (the first real test email).
- A real `claude -p` child inside the pool (no Claude start is allowed). Settle when CJ enables the lane: a call with the pool full is refused, and with a free place `outbound.pressure()` shows the place taken until the child ends.
- A resume made while the core is stopped (section 6, with its settling test).
- Whether Windows resolves its own host name without a DNS query (section 6). Since A1-05 no send asks, so this no longer affects Jarvis.
- Unchanged from the audit: everything real-world in its section 9 table (real email/push/watchdog, deployed doctor, phone ack, backup/restore, physical drive, release/rollback, browser look).

## 6. Known issues and limitations

- **FIXED by A1-05 (`7e50aff`); kept for the record.** Environment change seen in this session (not caused by these fixes). This PC's `socket.getfqdn()` now returns the bare name `CJ`. Python's `smtplib.SMTP()` then calls `gethostbyname("CJ")` to name itself. Under the no-network guard that lookup is refused, so `codex_a1_focused.py` has one failure: `test_outbound_cap.Queue.test_queued_sends_are_kept_and_drain_in_order_once`, `0 != 8`, guard refused 8 (`gethostbyname('CJ')`). The audited commit `b84319c`, exported to a disposable folder and run the same way, fails identically (`70_LOGS/a1fix_env_smtp_fqdn_at_b84319c.txt`). Codex's own run had 0 refusals, so the name resolution on this PC changed in between. In the unguarded full suite the lookup succeeds. HYPOTHESIS: Windows answers its own host name locally without a DNS query (not proven here). It means the SMTP fixtures' "no name is ever looked up for real" docstring does not hold for the PC's own name. The fix was made in the product, not only in the tests (A1-05, section 2): every SMTP session gives `local_hostname`. `python -B 70_LOGS\s4br_probe_guard.py 70_LOGS\codex_a1_focused.py` now shows 91 OK, 0 refused.
- **A1-05.** The EHLO name is fixed, not configurable (CJ's brief allowed either). A caller can still pass its own `local_hostname`, but nothing in 20_SRC does. The inventory scan cannot see a `getfqdn` call made inside the standard library; the `EhloName` behaviour tests cover smtplib's.
- **A1-01 per-process pool.** The cap is per Python process. The core has one; `test-alert` and `bench` (run by CJ by hand) have their own. A Claude child that leaves a grandchild holding its output pipes keeps its place until the pipes close (correct accounting; the cap still bounds it). The busy refusal is recorded as `network_error` (the database's fixed outcome list), as for the HTTP transport, and counts as one attempt against the day's cap.
- **A1-02.** The features are what the template builds, read back from it; any future template change must keep `sample.features` in step (the regression's own parser checks every sentence). The "What I noticed on your current site" lines are the finder's observations of the fetched page (for example "does not use a secure (https) connection"); they are about their site and unchanged.
- **A1-03.** A resume request is durable in the DB; one made while the core is stopped should be handled at the core's first tick after start (UNVERIFIED: no test resumes before the core starts; settle with a `test_tasks` case that writes a task, calls `control.resume` with no core running, then starts a core and ticks once). A resume refused for `parent_paused` writes no request and closes nothing.
- **A1-04.** A change-detection gate, not a boundary (see section 2).
- Unchanged from the audit: physical go-live checks (a)-(g) are still required after READY; the release qualifier refuses until an annotated v1.0.0 tag names a READY audit.

## 7. Needs CJ decision

1. **Per-process outbound limit (A1-01, only when relevant).** Today all automatic outbound work runs in the core. If an AI adapter is ever wired into a separate service process (for example the team's AI step), decide then: its own limit there, or a shared mechanism (a cross-process slot, or asking the core to make the call). Nothing to decide now.
2. Earlier open decisions are unchanged (fullrun handoff "Needs CJ decision" 1-12; s4b handoff 2-6).

## 8. Current test count for tagging v1.0.0

**922 tests** (904 at Audit 1, plus 18 new: A1-01 4, A1-02 3, A1-03 4, A1-04 3, A1-05 4). Measured on `7e50aff`: `Ran 922 tests`, `OK (skipped=16)` non-live and `OK (skipped=7)` with `JARVIS_GUI_LIVE=1`, twice each, exit 0. The handoff commits after it change only docs. Use Codex's number if its re-audit measures differently; per the audit, the label alone is not proof.

## 9. AUDIT SCOPE FOR CODEX

Range `b84319c..HEAD`, including A1-05.
- **Scoped re-check of A1-01..A1-05:** `ae38d52` (A1-01), `9479667` (A1-02), `07aef9d` (A1-03), `f476fd2` (A1-04), `7e50aff` (A1-05, builder-found: fixed EHLO name, `getfqdn`/`gethostbyaddr` watched), and the handoff commits `a0ce8b3` and "Handoff: A1-05" (docs only). For A1-05, run `test_outbound_cap.EhloName` and `70_LOGS/a1fix2_email_guarded.py` through the guard (expect 0 refused). Re-run `codex_a1_claude_cap.py`, `codex_a1_resume.py`, `codex_a1_independent.py` (each should now fail its reproduction assert) and `70_LOGS/a1fix_probe_draft.py`, all through `70_LOGS/s4br_probe_guard.py`.
- **Quick go-live regression:** the full suite in both modes, the PowerShell tests in both shells, the go-live simulation, defaults still all off (Claude disabled/cap 0, team off, local switch off, profile home), and that registry pins match (`registry.json` re-pinned in each code commit).
- A guarded `codex_a1_focused.py` should now pass with 0 refused (section 6's environment item is fixed by A1-05).
- A plain **READY** clears v1 go-live (Steps 1-4 and S4BR), with Step 5 and everything from D33 shipped **OFF**.

## 10. Session record (standing rule)

All runs on this PC from `T:\010_AITOOLS\JARVIS-ENGINE`, writing to `70_LOGS` (git-ignored) and `%TEMP%\jx-*` fixtures removed by the tests and scripts; one disposable export of `b84319c` (`%TEMP%\jx-a1fix-b84319c-1d50e0f4`, `git archive` of 20_SRC and 40_TESTS) used for the environment check and removed (`removed=True`). New scripts, all in `70_LOGS`: `a1fix_probes.ps1`, `a1fix_probe_draft.py`, `a1fix_run.ps1`, `a1fix_after.ps1`, `a1fix_snapshot.ps1`, `a1fix_proof.py` (adapted from the fullrun ones). Network: git fetch/pull/push only; tests used 127.0.0.1 only. No browser, no real web request, no provider call (cloud or local), no `claude` start, no key, no Credential Manager write, no scheduled-task change, no `30_SCRIPTS` file run for real, no `production.py` import in tests, no `C:\Jarvis`, `C:\JarvisDev` or `C:\JarvisBackup`. Not touched: CLAUDE.md, AGENTS.md, 60_AUDIT, the protected 10_DOCS files, the other AITOOLS repos.
A1-05 session (same PC and folder): new scripts in `70_LOGS`: `a1fix2_email_guarded.py` and `a1fix2_after.ps1`; registry re-pinned with the existing `70_LOGS/step5_repin.py`. Logs `70_LOGS/a1fix2_*.txt` plus legacy/GUI proofs written by the suite. Network: git fetch/pull/push only; tests used 127.0.0.1 only; no real send, no install. Not touched: the same list as above.
