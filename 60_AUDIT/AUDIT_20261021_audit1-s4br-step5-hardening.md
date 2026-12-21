# Audit 1: S4BR, Step 5 and hardening

Date: 2026-10-21. Auditor: Codex. Builder: Claude Code.
Audited HEAD: 02e409411a92b9440de1aa620155867b19f6f1c6
Range reviewed: 9e5d146..02e409411a92b9440de1aa620155867b19f6f1c6

## 1. Verdict

**NEEDS CORRECTIONS.** The bounded alert transports pass the failure-injection checks, but the claimed all-provider cap has an exception beyond the approved local lane. The disabled team also produces inaccurate drafts and gives an ineffective recovery instruction in one job-failure state.

| Part | Verdict | Confidence and reason |
|---|---|---|
| A: S4BR-01 / D31 | NEEDS CORRECTIONS | CONFIRMED: the original abandoned-DNS-worker defect is repaired for the pooled transports. Claude CLI bypasses admission to that pool (A1-01). |
| B: Step 5 | NEEDS CORRECTIONS | CONFIRMED: approval does not send anything, but draft honesty and recovery behavior need correction (A1-02/03). |
| C: H1-H4, P10, inventory | READY WITH MINOR FIXES | CONFIRMED: H1-H4 and P10 have independently reproduced before/after evidence. The inventory test misses ordinary direct imports from os (A1-04). |

**v1 is NOT CLEARED for go-live, even with the team and everything new switched off.** CONFIRMED: this report does not satisfy the combined plain-READY gate in D32/the handoffs, and the release qualifier accepts only READY. This is a gate decision: the new reproductions do **not** establish a failure in the shipped, active v1 alert path with all providers/new features off. Physical checks (a)-(g) remain required after a corrected READY build; simulation does not make v1 LIVE. Audit 2's D33 feature review is not granted by this report.

CONFIRMED finding counts: **0 CRITICAL, 0 HIGH, 3 MEDIUM, 1 LOW**. The four findings concern the specified code/fixtures, not demonstrated production damage.

## 2. Findings

### A1-01 — MEDIUM — Claude provider calls do not share the outbound admission cap

- **Files:** `20_SRC/jarvis_engine/claude_cli.py:23`, `:57`; `20_SRC/jarvis_engine/wrapper.py:177`; compare `20_SRC/jarvis_engine/openai_compat.py:87`.
- **What happens:** the wrapper calls Claude's adapter, which calls its injected runner directly. The real runner calls subprocess.run; neither path enters outbound.bounded. Four occupied outbound slots therefore do not prevent an additional Claude operation. The handoff/default-config claim that every provider call shares the pool is too broad.
- **Expected:** non-local outbound provider operations must obey the claimed D31 admission limit. D34 explicitly exempts the local lane; no equivalent Claude exception is recorded.
- **Evidence / confidence: CONFIRMED for admission, not real Claude networking.** `70_LOGS/codex_a1_claude_cap.py/.txt`: four event-blocked, abandoned outbound workers; normal wrapper call with an enabled fixture Claude configuration; fake runner called once, result OK, pressure still `(4, 4)`. All four workers exit after release. No Claude executable was started and no provider request was made.
- **Impact:** dormant with Claude disabled/cap 0 as shipped. The all-provider guarantee is not established when Claude is enabled. The pool itself is process-local, not an interprocess/system-wide connection semaphore; future service-process adapter wiring must account for that too.
- **Recommended fix:** put Claude operations behind the shared non-local admission gate, retaining their slot until the operation/child actually ends; add a full-pool wrapper regression with a fake runner. Preserve D34's explicit local exception and correct the inventory's coverage description.

### A1-02 — MEDIUM — Ready drafts promise capabilities their sample does not have

- **Files:** `20_SRC/jarvis_services/prospecting/pitch.py:11`, `:15`, `:31`; `20_SRC/jarvis_services/prospecting/sample.py:75`.
- **What happens:** a missing-contact reason generates “Your phone number and how to reach you are right at the top.” The fixture has neither phone nor email, and the resulting sample has neither. A no-HTTPS reason generates “It uses a secure (https) connection, so browsers no longer warn your visitors.” The pipeline only writes local HTML; it has not provisioned or verified HTTPS. The draft still reaches ready_for_review.
- **Expected:** drafts describe verified changes, with missing details left for CJ; they must not claim that a missing contact detail or unprovided deployment capability already exists.
- **Evidence / confidence: CONFIRMED.** `codex_a1_independent.py/.txt` runs the real fixture finder and sample builder with AI off and NoRenderer. It saves the generated draft, sample HTML, empty contact facts and ready_for_review state. These are template claims, not a model hallucination. The concept notice and postal-address/opt-out placeholders are present.
- **Impact:** inaccurate content offered for approval; nothing is sent, including after approval. “I am a local web designer” is also fixed template text, not independently verified identity information about CJ; this audit does not assert that it is false.
- **Recommended fix:** derive improvement sentences from the built sample's verified features. Omit unproved HTTPS/current-details claims and missing-contact promises; keep unknown identity/contact information as explicit blanks. Add a draft-versus-sample regression.

### A1-03 — MEDIUM — The recommended resume does not close a running worker's failure task

- **Files:** `20_SRC/jarvis_engine/core.py:283`, `:286`, `:289`; `20_SRC/jarvis_services/prospecting/manager.py:160`, `:185`.
- **What happens:** repeated work-order failures can leave a worker process running and produce a proposed-fix task that tells CJ to resume that worker. Resume writes/logs the request, but the core closes tasks only on a paused-to-running or failed-to-cleared state edge. An already-running, non-failed worker has neither edge, so the suggested fix remains open. The handoff's unconditional “resume closes” claim is incorrect.
- **Expected:** the explicit CJ action recommended by that task should close it once and log that closure, including when the process itself is healthy/running, without restarting a healthy worker merely to dismiss the task.
- **Evidence / confidence: CONFIRMED.** `codex_a1_resume.py/.txt`: real team under the real core/fixed launcher, fixture failed order escalated by Manager.escalate, site-finder running, one proposed-fix task. CJ resume is logged; after the next tick task count remains 1 and there is no task/closed row. Disposable fixture/processes are cleaned up; probe exit 0.
- **Impact:** stale Needs-you item and an ineffective documented recovery action. A CRITICAL alert's acknowledgement is a separate operation; resume is not an implicit phone acknowledgement.
- **Recommended fix:** consume/log an explicit resume request for task closure independently of those two state edges. Add this running-worker case alongside paused/failed-node cases; verify no extra restart or outbound operation.

### A1-04 — LOW — The outbound allowlist test misses direct os imports

- **File:** `40_TESTS/test_outbound_inventory.py:62`, `:68`, `:73`.
- **What happens:** sites() recognizes attributes spelled os.system/os.startfile/etc., but not `from os import system` followed by `system(...)`. An unlisted Python file with that launch site passes the exact inventory assertion.
- **Expected:** an ordinary unlisted process-start site should fail the gate regardless of those import spellings.
- **Evidence / confidence: CONFIRMED.** `codex_a1_independent.py/.txt` copies the source tree to a disposable C: fixture and runs the actual Inventory test against it. Adding `import socket` fails with the unlisted filename, proving the gate is active. Removing that file and adding a parsed-only direct-os-import launch site passes; sites() returns an empty set. Neither fixture is executed; both files and the fixture tree are removed.
- **Impact:** weaker future-change detection, not evidence of a hidden active launch in current 20_SRC. The current source search found no such additional site.
- **Recommended fix:** track direct imports and aliases of the watched os functions and add negative mutation cases. Do not describe an import-spelling scanner as a complete Python capability/security boundary.

## 3. Outbound inventory review

CONFIRMED: own text search is saved in `codex_a1_outbound_search.txt`; current AST allowlist tests pass. The following is the complete current file/site inventory for the requested network, mail, process and native-call families. Imports with no send/start are distinguished from actual calls. Native-call files are included even when they cannot send.

| File under 20_SRC | Sites and gate | Prospecting content reachability |
|---|---|---|
| jarvis_engine/channels.py | DNS/socket/connect (:257/:260 and following), urllib opener/open, SMTP_SSL session/login/sendmail; own configured channels, injected production wiring, pooled deadlines | Operational alert/digest channels. No approval/draft consumer calls these. |
| jarvis_engine/openai_compat.py | urlopen (:67), through bounded (:87); wrapper class/pause/spend/budget/key gates | Free-cloud providers off/cap 0. Team process wires no adapter. |
| jarvis_engine/ollama.py | Proxy-free opener.open (:89), exact loopback endpoint, wrapper and DB switch | Local switch absent/off; deliberately outside D31 (D34). |
| jarvis_engine/outbound.py | socket shutdown/close, TLS context/wrap; no connection opened by this helper | Admission/deadline support only. |
| jarvis_gui/server.py | HTTPServer/TCPServer bind (:137), loopback only; POST token, exact Host/Origin and JSON checks | Displays/reviews local queue; approving changes state only. |
| jarvis_engine/launcher.py | injected Popen at :137 and :179: pinned backup tool and registered services, Job Object, pause/pin/approval checks | Starts fixed team workers, not a mailer/browser/renderer or approved-item executor. |
| jarvis_engine/supervisor.py | subprocess exception/process wait/stop handling; no new start site | Uses the fixed launcher. |
| jarvis_engine/claude_cli.py | subprocess.run (:25), absolute configured executable and wrapper gates | Disabled/cap 0; team adapters empty. Pool gap A1-01. |
| jarvis_engine/cli.py | subprocess.run (:70), absolute schtasks /Query for doctor | Read-only query; approvals command has no delivery/launch branch. |
| jarvis_gui/collect.py | subprocess.run (:401) for read-only git; ctypes volume label | Approved watcher reads, no prospect draft send. |
| jarvis_gui/terminal.py | injected Popen (:105), CJ click, token/Host/Origin/project checks | Empty terminal; approval decisions do not call it. |
| jarvis_engine/dataroot.py | ctypes volume identity/final-path handles | Data-root guard, no network/send/start. |
| jarvis_engine/jobobject.py | ctypes job/process containment, terminate/resume | Manages children of fixed launcher, no separate process creation. |
| jarvis_engine/keystore.py | ctypes CredReadW | Reads only here; no Credential Manager write site in 20_SRC. |
| jarvis_gui/guard.py | ctypes final handle path | File containment, no outbound/start. |
| jarvis_services/mount.py | ctypes volume enumeration | Read-only mount state. |

CONFIRMED: no extra smtplib/urllib.request/http.client/socket/ssl/subprocess/webbrowser/os.system/os.startfile/ShellExecute/CreateProcess send/start site was found in the current team, queue or legacy source. A1-04 limits the future-change allowlist guarantee. The inventory is a review aid, not a sandbox against arbitrary dynamic Python imports or same-user hostile programs.

CONFIRMED: `approval_queue.decide` updates state/history/action log in a transaction. The approved-state readers are the queue/schema, CLI/report and GUI projections, not a delivery executor. ApprovedGoesNowhere tests and the fake end-to-end counters pass. `production.py` was read, never imported: prospecting_search(), site_fetch() and screenshot_renderer() unconditionally raise NotEnabled; calendar/mail stubs refuse too. Thus this shipped Step 5 pipeline sends no prospecting content to a business, a provider or a renderer; approval does not add an outbound path. Team failure alerts are operational alerts to CJ, not outreach drafts.

## 4. S4BR-01 / D31 status

| Requirement | Confidence and result |
|---|---|
| One default pool of 4 | CONFIRMED for email, push, ack poll, heartbeat, digest and free-cloud HTTP transports within one interpreter. Not all providers: A1-01. The local lane does not share it, intentionally under D34. No host-wide/interprocess cap is claimed. |
| Abandoned workers retain admission | CONFIRMED: _live is pruned only after thread exit; full admission starts nothing. |
| 20 DNS stalls | CONFIRMED independent saved probe: 4 dns_timeout, 16 immediate busy refusals, peak 4 threads; after release live/abandoned/aborters/outbound threads all 0. |
| 100 mixed stalls | CONFIRMED focused run and four suites: 40 dns_timeout, 50 send_timeout, 10 busy; peak 4 threads, 1 tracked socket, 0 OS connections at return-time samples; final 0/0/0. These are sampled fixture counts, not packet capture. |
| Queued sends retained/order/no duplicate in cap-pressure case | CONFIRMED: eight queued messages drain in order once after release; full-cap passes leave alert/delivery/attempt/token state unchanged. Busy digest stays pending without incrementing failures. Heartbeat is intentionally retried at its next schedule, not queued. |
| Stuck warning | CONFIRMED: none at 299 seconds; one event and one WARN at 300, no repeat through another 30 simulated minutes; state/amber health data available on the same tick's next graph GET. A free slot clears it. Actual browser paint timing is not claimed. |
| Pause on first tick | CONFIRMED with cap full, including parent pause stopping team workers; no new outbound worker starts. |
| Separate DNS and send timeouts | CONFIRMED for channel transports: own DNS phase/deadline, late lookup cannot connect; labels dns_timeout versus send_timeout. Cloud provider HTTP shares admission but has no separate DNS phase (already disclosed). |
| 30-second trickle cutoff | CONFIRMED independent loopback HTTP 30.000 s, SMTP 30.015 s; focused cap regression passes too. No residual outbound workers/sockets after cleanup. Real TLS/host DNS behavior remains a future host check. |

CONFIRMED limitation: these queue tests establish no duplicates for busy/unsent work. A server may accept a message before a lost reply/timeout; transport retries cannot prove universal exactly-once SMTP delivery. The handoff discloses that separate ambiguity. No real outage or ambiguous-delivery experiment was performed.

## 5. Step 5 acceptance and safety

| D24 Step 5 item | Confidence and independently exercised evidence |
|---|---|
| 1: pitch queued; kill alerts; builder unaffected | CONFIRMED: focused test_step5_e2e and full-suite test_team_runtime use fixture search -> 3 flagged -> 3 ready samples, real supervised worker kill/restart/WARN, unchanged other service/code snapshot. |
| 2: GUI approve/reject works and is logged | CONFIRMED: real loopback GUI routes, authenticated decisions/history/action-log actors cj_gui; CLI decisions cj_cli. Foreign Host/Origin, null Origin, missing token, wrong content type/methods refused. Missing Origin is allowed by design only with valid Host/token. |
| 3: exact binding, expiry, replay, fail closed | CONFIRMED: canonical action/destination/payload hash and file hashes rechecked; independent post-ready sample tamper -> refused changed, held. Double/racing decisions yield exactly one winner; expiry after 7 days -> held; no phone approval or automatic approval. |
| 4: no third-party action without approval | CONFIRMED: no outreach sending path exists even after approval; no delivery rows or non-loopback calls in fake happy-path run; production hookups refuse. |

CONFIRMED additional checks:

- Queue history rejects UPDATE, DELETE, REPLACE/id reuse and service upserts into decisions. Migration 7 protects item deletion; migration 11 recreates the item guards after its rebuild. Store enables recursive triggers. This is application/guarded-connection protection under D27, not protection from a hostile same-user program replacing the database or dropping its schema.
- `approvals.js` sets iframe sandbox to the empty string, without allow-scripts. The sample response CSP is sandbox plus default-src 'none', with inline styles/data images narrowly allowed. All business/draft text uses escaping/textContent; the fixed sample CSS is structurally checked.
- The ten hostile fixtures (script, event handlers, javascript/data URLs, meta refresh, CSS url/@import, external image/iframe, SVG script and text payloads) went through the finder/builder. All produced static escaped samples with no active resource/script structure. No browser was launched; this is structural/HTTP evidence.
- Concept, sender, postal-address and opt-out placeholders remain present; H4 cleans line breaks/control characters/length. These checks do not establish truthful improvement claims: A1-02.
- Committed team pins match current package trees; changing nested code changes the pin. Team autostart is false, absent team setting means off, enable/disable is logged, resume cannot start a disabled team. Inheritance takes restrictive class, minimum caps and narrowed file permissions; a sensitive/unknown node/root cannot send to the public cloud lane (hardening probe's negative cases, public fake control succeeds).
- Real worker kill/hang request/restart limits reach alert/proposed-fix paths. Parent pause stops workers on the first tick. Task closure works on the existing pause/failure transition paths but misses the running-worker case A1-03. Resume itself does not decide queue items or send drafts; urgent alert acknowledgement remains explicit.
- H3 tests simulate three days: budget 0 gives no retries, at most two extra log rows and no alert; with a budget, retry intervals double and cap at a day, with bounded tries and no alert spam.

## 6. Hardening provenance and reproducibility

| Fix | Confidence and reproduced before/after result |
|---|---|
| H1: rehash stored approval content | CONFIRMED: historical code from 2eb260a^ accepts changed content under unchanged hash; current decide recomputes it and holds. Together H1/H2: 2 tests, 5 failing subtests before, 0 after. |
| H2: no item delete; immutable history | CONFIRMED: historical DB lacks item delete guard; current migration/triggers refuse deletion. Current raw SQL probe also refuses history replacement/deletion/update and service decision upsert. |
| H3: AI retry growth | CONFIRMED: manager from 1cd0b83^ fails both Growth tests (429 orders); current manager passes both with zero-budget suppression and doubling backoff. |
| H4: draft name cleaning | CONFIRMED: pitch from e5ffaa3^ fails 4 subtests in the one Draft test; current pitch passes. |
| Structural sample check (S1, separate from H3 retry fix) | CONFIRMED: current parser allowlists template tags/attributes/exact CSS; all ten saved hostile pipeline fixtures hold. |
| P10: compile-warning test | CONFIRMED: compiling bench.py from 7bad738^ emits the line-104 invalid-escape warning; 7bad738 emits none. The real SourceWarnings test compiles every .py under 20_SRC/30_SCRIPTS/40_TESTS, records warnings, checks >100 files and requires an empty warning list. It passes in the focused/full runs. It compiles source without executing production.py or scripts. |

CONFIRMED: `codex_a1_history.py/.txt` retrieves historical source with read-only git show and executes the selected historical module against disposable C: fixtures/current regression cases; no checkout/worktree/source edit. H1/H2 use the pre-fix DB and queue; H3 the pre-fix manager; H4 the pre-fix draft module. Every current counterpart passes. The three saved hardening probes were read and independently rerun through s4br_probe_guard.py; each reports ALL HOLD, exit 0.

STRONGLY INDICATED, not independently authenticated historical provenance: the original `70_LOGS/hardening/regression.txt` was produced through the guard. Its saved runner passes the guard script explicitly for each probe; individual saved outputs contain GUARD records matching the summary, including the one refused fixture.invalid lookup. This session independently reproduced that refusal with codex_s4fix_timeout.py (expected exit 1), as well as current DNS/deadline/six-kill probes. Artifact inspection cannot retroactively attest how an old log was created. The unmodified historical glob runner now also matches new audit infrastructure files and should not be used blindly.

CONFIRMED isolation limit: the saved guard is a Python-process audit hook, not an OS network firewall and not inherited by child processes. Existing engine_support isolation is thread-local. Team children were reviewed as fixture-only/no adapter wiring and launcher tests constrain spawn shape; this report does not convert those hooks into a packet-capture or every-child-network proof.

## 7. Step 4, previous fixes, defaults and checklist

| D24 Step 4 item | Confidence and current result |
|---|---|
| 1: absent/plug/unplug timing and no alert | CONFIRMED fixture tests test_digest.MountTiming/test_runtime_watcher; physical drive checks still required. |
| 2: kill -> logged restart -> one email | CONFIRMED focused step4 E2E, independent six-kill probe and acceptance tests with fake channels. |
| 3: template alert, dedupe/rate/ack, critical push | CONFIRMED current alerts policy/escalation/ack tests and end-to-end kill -> restart limit -> CRITICAL -> push+email -> ack -> log. |
| 4: fail closed heartbeat | CONFIRMED self-check exception/degraded/future/stale/newest-row tests; failed self-check produces no OK ping, withhold/recovery verified in E2E/simulation. |
| 5: accurate node summary/digest | CONFIRMED node/digest tests and disconnected Today text; visual acceptance remains outside this run. |
| 6: qualification/deploy/recovery/rollback | CONFIRMED disposable release/deploy tests and both-shell recovery tests; actual v1.0.0 qualification currently refuses absent annotated tag. No real install/rollback performed. |
| 7: encrypted backup/restore | CONFIRMED disposable real-cipher round trips, changed-byte and wrong-key rejection before restore writes, retention/offsite/guard/failure tests. No real key or backup directory used. |

CONFIRMED regression spot-check mapping (passing current suites, plus the named independent reruns; prior PASS reports alone are not adopted):

| Previous IDs | Current evidence |
|---|---|
| S3-1 | test_runtime_pin/registry: closure, import provenance, pins and held changed launch; team pin probe. |
| S3-2 | test_runtime_inherited/killswitch and team runtime: ancestor pause/resume, independently paused/failed children retained. |
| S3-3 | test_runtime_actionlog and queue SQL probes: append-only replacement/upsert/id-reuse refusals. |
| S3-4 | test_runtime_selfcheck and step4 E2E: check exception/degraded health withholds heartbeat. |
| S3-5 | test_runtime_watcher/mount identity cases: missing/ambiguous/reused-letter behavior. |
| S4-01 | test_deploy_containment and backup guards: redirected destinations, links/sidecars refused before write. |
| S4-02 | dispatch pause tests, outbound-cap first-tick regression; heartbeat/digest off tick. |
| S4-03 | test_deploy_recovery_ps: schema recovery, thrown/failed startup and truthful failure reports in both shells. |
| S4-04 | escalation tests: successful push repeats independently of failing email; acknowledgement stops it. |
| S4-05 | test_health_age: future/malformed/stale/newest-degraded health fails closed. |
| S4-06 | test_digest_pending: held/failed morning digest retained, due-time backoff and restart/day dedupe. |
| S4-07 | secrets PowerShell tests: topic entry no echo, status-only output, 43 checks in each shell. |
| S4-08 | rendered deployed C: entry-point/command tests; ordinary module invocation is not the deployed path. |
| S4-09 | test_gui_health_tile: stopped-core tile is unhealthy; server-derived state. |
| S4-10 | supervisor restart timestamps/window and dedupe tests; six-kill shipped-policy probe. |
| S4B-01 | test_backup_snapshot_guard: source/destination DB and all sidecars checked/pinned. |
| S4B-02 | test_deploy_switch/recovery: history preflight, put-back and actual-current reporting. |
| S4B-03 | independent HTTP/SMTP default-30 probes, DNS/mixed-stall cap tests; A1-01 narrows all-provider claim. |
| S4B-04 | test_backup_failures: retention/offsite/worker failure yields one definitive failed record/WARN, retained ciphertext. |
| S4B-05 | test_acceptance plus six-kill probe: registered/pinned fixture, five restarts then failure, fake critical channels/ack. |
| S4B-06 | test_backup: truthful restored-from history; task uninstall tests stop before unregistering. |

CONFIRMED D27 wording remains explicit: known-volume identity/redirect/link protections apply; a hostile same-user program racing the instant of DB open is accepted risk, not claimed eliminated. Tests do not prove resistance to a fully hostile same-user OS process.

CONFIRMED go-live defaults/impact check: profile home; free-cloud and Claude providers disabled/cap 0; general/prospecting/research lanes disabled; team switch absent/off and all three autostarts false; local DB switch absent/off (the local provider's enabled=true is permission to use that switch, not an active call); connector switches absent/off with no production OAuth transport; research request absent and service autostart false; training absent/off/budget 0; imported skills start quarantined and no skill execution path is wired. D33 adds inert checks/DB schema and UI to the v1 path, not an automatic provider/team/research start. The default digest adds “Calendar/Email: not connected.” About writes require an explicit action and refuse the deployed release layout. This is default/isolation review, not Audit 2's full feature signoff.

CONFIRMED checklist review: S4BR handoff steps 1-18/checks (a)-(g) still describe the simulated v1 flow, with fullrun's count correction to **904**, all new switches off and profile home. Planned Healthchecks pause/resume around intentional downtime is necessary; do not pause it during the missed-ping check. Acknowledge before resuming the acceptance fixture; resume alone is not acknowledgement. Physical checks remain outstanding. The host-permission simulation reports every simulatable step PASS (accounts intentionally real-world only), exit 0; no production action was performed.

CONFIRMED timing qualification: this session's complete suites took roughly 10-11 minutes, so the checklist's old “about 6 minutes” deployment estimate should not be relied upon. Its existing planned-downtime pause/resume instruction is the appropriate protection; completing setup/deploy/start inside the 15-minute watchdog window is not guaranteed.

CONFIRMED release qualifier: real repo has no tags. Read-only qualify against actual HEAD/v1.0.0 returns “v1.0.0 is not an annotated tag.” The parser requires an annotated tag naming a committed READY audit and Tests count, audited ancestry, no later code changes and optional remote tag agreement. No tag was created/moved for this audit. Once a corrected READY report exists, use its measured count; a Tests:904 label alone is not proof of tests passing.

## 8. Independent runs, PowerShell and proofs

CONFIRMED preconditions: file reading and local command execution were available; network access was restricted, with required Git fetch completed through approved host execution. RESUME.md was read first, followed by the newest handoff and the scoped handoffs/design/parity/inventory/previous audit/probe review. Cwd was `T:\010_AITOOLS\JARVIS-ENGINE`; approved Get-Volume returned exactly `AITOOLS`. Initial post-fetch tree was clean, HEAD equaled origin/main at 02e409411a92b9440de1aa620155867b19f6f1c6, the required commit was in history, and the requested range log was listed. Initial sandbox volume/FETCH_HEAD restrictions were resolved before audit execution.

CONFIRMED: exact required order, no bytecode, canonical C: TEMP/TMP, GIT_OPTIONAL_LOCKS=0. JARVIS_GUI_LIVE absent for both non-live runs and 1 for both live runs. The runner and outputs are saved under 70_LOGS/codex_a1_*.

| Log in 70_LOGS | Exact summary | Exact result | Exit |
|---|---|---|---|
| codex_a1_nonlive_1.txt | `Ran 904 tests in 589.503s` | `OK (skipped=16)` | `exit=0` |
| codex_a1_nonlive_2.txt | `Ran 904 tests in 581.824s` | `OK (skipped=16)` | `exit=0` |
| codex_a1_live_1.txt | `Ran 904 tests in 658.277s` | `OK (skipped=7)` | `exit=0` |
| codex_a1_live_2.txt | `Ran 904 tests in 653.647s` | `OK (skipped=7)` | `exit=0` |

codex_a1_nonlive_1.txt — literal final four lines:

```text
Ran 904 tests in 589.503s

OK (skipped=16)
exit=0
```

codex_a1_nonlive_2.txt — literal final four lines:

```text
Ran 904 tests in 581.824s

OK (skipped=16)
exit=0
```

codex_a1_live_1.txt — literal final four lines:

```text
Ran 904 tests in 658.277s

OK (skipped=7)
exit=0
```

codex_a1_live_2.txt — literal final four lines:

```text
Ran 904 tests in 653.647s

OK (skipped=7)
exit=0
```

CONFIRMED: each full run contains both shells' PASS results for backup **30**, deploy **40**, deploy recovery **26**, secrets **43**, task definitions **20** checks. Separate venv-guard runs: **39 checks**, exit 0, in both shells. Focused guarded run: **81 tests in 103.260s**, OK, exit 0. Independent shipped-policy six-kill run: **1 test in 1.125s**, OK, exit 0. Host-permission go-live simulation: **ALL SIMULATED STEPS PASS**, exit 0.

CONFIRMED: the earlier sandbox go-live attempt is retained as codex_a1_golive.txt (6 simulation steps failed, exit 1); host-permission rerun is codex_a1_golive_host.txt (exit 0). PowerShell 7 could not launch in the sandbox; its venv guard passed after host execution. These environment failures are not silently reported as product PASS results. Logs contain expected negative-test argparse/HTTP errors and a runtime unclosed-file ResourceWarning; no general warning-free-suite claim is made. The source-compilation warning check is separate.

CONFIRMED: `codex_a1_compare.txt` compares all **14 repositories**: HEAD, porcelain status, index SHA-256 and index timestamp unchanged. The **109,582-file** metadata list is identical before/after both live runs. This scan covers the 14 repositories under T:\010_AITOOLS; it excludes .git, node_modules, 70_LOGS and 999_PCARCHIVE. It is not a content-hash proof of the entire T: volume. All three production C: folders remain absent; matching Jarvis task list remains empty.

CONFIRMED: no new jx-* fixture directories after the window (new=[]); retained baseline: `['C:\\Users\\Drabsnarg\\AppData\\Local\\Temp\\jx-demo-kggdj8i5']`. Removed baseline directories: `['C:\\Users\\Drabsnarg\\AppData\\Local\\Temp\\jx-bk-5_hn4m2n', 'C:\\Users\\Drabsnarg\\AppData\\Local\\Temp\\jx-bk-ln6_e1_e', 'C:\\Users\\Drabsnarg\\AppData\\Local\\Temp\\jx-engine-s046tz0p']`. These were active disposable go-live-simulation fixtures in the pre-live capture; the simulation overlapped that capture and cleaned them before its exit. They are not unexpected repository or production-folder changes.

CONFIRMED: pre/post process counts: Python 1 -> 0, Edge 14 -> 14, Ollama 0 -> 0. The pre-live Python process was this audit's guarded go-live simulation (its saved command line identifies it); it exited. Existing Edge processes were recorded, not launched by this audit. Full process additions/removals are printed in the comparison log. There is no claim that the pre-live process/temporary-directory snapshot was idle or byte-identical: the expected simulation cleanup is disclosed.

CONFIRMED: commands/tests/probes used only disposable C: fixtures and 70_LOGS outputs. No production C:\Jarvis/C:\JarvisDev/C:\JarvisBackup creation, scheduled-task change, real message/provider/OAuth/web request, browser launch, Claude spawn, Credential Manager write or production.py import was performed by this audit. Authorized Git fetch/push are separate from prohibited application network calls. No archive was traversed; no fixture link targeted T:. Final report/commit/index changes occur after the comparison window.

CONFIRMED saved evidence/probes (all under gitignored 70_LOGS):

- codex_a1_runs.ps1, codex_a1_runner.txt, codex_a1_progress.txt; codex_a1_nonlive_1/2.txt and codex_a1_live_1/2.txt.
- codex_a1_snapshot.ps1, codex_a1_tree.py, codex_a1_prelive/postlive.json and codex_a1_tree_prelive/tree_postlive.json; codex_a1_compare.py/.txt.
- codex_a1_independent.py/.txt: allowlist socket rejection, direct-import bypass, generated dishonest draft/page, post-ready file tamper refusal and fixture deletion.
- codex_a1_resume.py/.txt and codex_a1_claude_cap.py/.txt: new recovery/admission reproductions.
- codex_a1_history.py/.txt: H1-H4 historical before/after and P10 compile warning.
- codex_a1_focused.py/.txt: capped DNS/mixed stalls, queue/order/warning/pause/deadlines, fake Step 4/5 E2E and hardening tests.
- codex_a1_probe_queue.txt, codex_a1_probe_sample.txt, codex_a1_probe_misc.txt: reruns of the retained hardening probe sources.
- codex_a1_s4br_dns_workers.txt, codex_a1_codex_s4b_deadlines.txt, codex_a1_codex_s4b_sixkills.txt, codex_a1_codex_s4fix_timeout.txt: guarded retained probe reruns (last is expected refused DNS/exit 1).
- codex_a1_golive.txt, codex_a1_golive_host.txt; codex_a1_venv_powershell.exe.txt, codex_a1_venv_pwsh.exe.txt; codex_a1_qualification.py/.txt.
- codex_a1_core_diff.txt, codex_a1_changed_code.txt, codex_a1_outbound_search.txt, codex_a1_test_safety.txt, codex_a1_parity_read.txt and codex_a1_preconditions.txt: static review/search/precondition evidence.

## 9. What works and what remains outside this verification

CONFIRMED: current pooled channel admission/abandoned-worker accounting, bounded DNS/trickle calls, queued unsent work, immediate server-visible stuck state, pause responsiveness, no-send approvals, content/file binding and expiry, immutable guarded history, escaped static samples, conservative team class/caps, zero-budget backoff, pinned real fixture supervision, fake critical alert/ack/fail-closed heartbeat, real cipher tamper/wrong-key refusal, and H1-H4/P10 corrections work in the exercised cases. Passing suites do not cover A1-01/02/03/04 until those regressions are added.

UNVERIFIED real-host/visual checks were prohibited by this audit. Exact future settling tests, **only after corrected READY and prerequisite setup**, are:

| Unverified behavior | Exact settling command/test |
|---|---|
| Real email/push/watchdog TLS and receipt | `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\send-test-alert.ps1`; require all three sent and actual receipt. |
| CJ's task identity/Credential Manager access and deployed doctor | After handoff installation/setup: `python -B C:\Jarvis\current\20_SRC\jarvis_engine\run_jarvis.py --home C:\Jarvis\home doctor`; require the task running as CJ and healthy secret/heartbeat checks. |
| Real critical phone acknowledgement (a) | Same deployed entry point with `test-critical`, tap phone Acknowledge, then `status`; observe no repeat for 30 minutes (handoff step 11). |
| Watchdog DOWN/UP email (b) | `Stop-ScheduledTask -TaskName JarvisEngine`, wait 20 minutes for DOWN; `Start-ScheduledTask -TaskName JarvisEngine`, verify UP/doctor within 6 minutes. |
| Actual encrypted restore/recovery key (c) | Deployed entry point with `backup-now`; then `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\restore-jarvis.ps1 -File C:\JarvisBackup\<emitted filename> -UseRecoveryKey`; deployed doctor after 6 minutes. The filename is necessarily supplied by that future backup. |
| Physical drive events/start absent (d/e) | Handoff steps 14/15: physically unplug/replug; use the deployed entry point with `status` after each minute. For start absent: stop task, unplug, start task, verify one absent event/no alerts for 30 minutes. No shell command substitutes for the physical unplug. |
| Deployed fixture/real channels (f) | Deployed entry point with `acceptance start-fixture`, then `acceptance kill-fixture` six times, waiting for each restart; require one critical email/push, explicit ack, then resume/stop as handoff step 16. |
| Real release/rollback (g) | After the corrected READY tag process and RELEASES.md's docs-only v1.0.1: `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\deploy-jarvis.ps1 -Tag v1.0.1`, then `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\rollback-jarvis.ps1`; doctor/status must show v1.0.0. |
| Browser appearance/sandbox behavior as rendered | `python -B 40_TESTS\demo_fullrun.py`, then manually inspect http://127.0.0.1:8799/ in Chrome, including Approvals, its sandboxed sample, health tile, narrow viewport and reduced motion; stop with Ctrl+C. Not run here. |
| Fresh long-duration soak/real DNS-outage duration | No new 30-minute soak or real outage induced here. Fixture soak command: `python -B 40_TESTS\soak_step5.py --minutes 30`. Deterministic bounded-DNS test: `python -B 70_LOGS\s4br_probe_guard.py 70_LOGS\s4br_dns_workers.py`. Neither measures a real Windows resolver outage duration. A future actual-outage measurement would require that outage and `Measure-Command { [System.Net.Dns]::GetHostAddresses('smtp.gmail.com') }`; not run or induced here. |

CONFIRMED next owner action: return this report to the builder for the four scoped corrections and regression cases, then audit the resulting commit. No go-live action is cleared by this verdict.
