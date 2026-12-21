# Audit: v1.1.7 release gate, different-model (rule A8)

Auditor: Claude Code, Opus (role swap under D35; Codex built v1.1.7). Date: 2026-11-04.
Scope: candidate code, tests and gate inheritance. This report is not an install approval.

## 1. Verdict

**READY WITH MINOR FIXES**

Audited HEAD: 2b4f0a8f582b17761b3a2c3492403c5068c43117

The code change does what it claims, adds no feature, schema, dependency or network-policy change, and passed both the full clean-copy suite and a staged D4 that I ran myself. It is not a plain READY because three security tests have never run on this host (M1) and §10.2 requires every finding to be closed at the final SHA (L1, L2). None of these needs a code change if CJ accepts L1 and L2 for this release.

**What this verdict does to the tag step.** `jarvis_release.qualify` accepts only the exact verdict `READY` (`30_SCRIPTS/jarvis_release.py:160`). This file therefore cannot be named in a v1.1.7 tag. After M1 is run and L1 and L2 are ruled on, a short different-model confirmation audit must issue READY.

## 2. Session facts

- **Access:** file read and write, command execution and GitHub network access all worked.
- **Location:** `T:\010_AITOOLS\JARVIS-ENGINE`, volume label exactly `AITOOLS`.
- **Repository:** `git pull --ff-only` said already up to date. HEAD and origin/main were both `bbaddc97a7383d66c4f696deb4d68a920e3f6d52`.
- **Tags:** `v1.1.7` does not exist locally or on GitHub. On GitHub, `v1.1.6` is `7e551aa` and peels to `4e1a2d7`.
- **Host:** Windows 11 Home, build 26300.
- **Boundaries kept:** no tag created, moved or deleted anywhere, including inside the disposable fixtures. Installer Apply was not run. No code, docs, RESUME, handoff or config was edited.

## 3. Findings

### M1. MEDIUM: three file-symlink security tests have never run on this host

- **Where:** `40_TESTS/test_engine_db.py:96-103`, `40_TESTS/test_gui_guard.py:192-215`, `40_TESTS/test_project_document_security.py:101-108`.
- **What happens:** each test tries to create a real file symlink and skips when it cannot. This token does not hold `SeCreateSymbolicLinkPrivilege`, and Developer Mode is not on. So refusal of a final-file symlink at the database, RESUME and project-document guards is unproven here.
- **What should happen:** §10.2 says "no applicable protected test skipped". The protection does apply on this host, because an elevated process could plant such a link. The skip is an environment limit, not a sign that the check is irrelevant.
- **Evidence:** the same three skipped in both of my runs. `whoami.exe /priv` does not list the privilege. The `AppModelUnlock` value `AllowDevelopmentWithoutDevLicense` is empty.
- **Mitigating facts:** v1.1.7 does not touch these guards. Sibling junction and hard-link tests ran and passed. `dataroot.py:197` checks both the symlink mode and the reparse attribute. I did not trace the GUI and project-document guard paths to the same level, so the behaviour of those two stays UNVERIFIED.
- **Confidence:** CONFIRMED that the tests did not run. UNVERIFIED whether the guards pass them.
- **Fix:** no code change. See the settling test in section 7.

### L1. LOW: shutdown can still leave the DB open, and services running, on two paths before the new `try`

- **Where:** `20_SRC/jarvis_engine/core.py:385-390`. The new protection covers only `core.py:392-401`.
- **What happens:**
  - If `sup.stop_all` raises, the DB stays open. This is reachable: `supervisor.py:186` logs each stop through `Core.log`, which writes to SQLite, so a locked DB can raise there. That exception also abandons the rest of the stop loop for any remaining services.
  - If `project_dispatcher.close` raises, `stop_all` is never called and the DB stays open. This path is off in production (`release_policy.py:6`, `INTEGRATION_PREVIEWS = False`).
  - If startup fails and the shutdown bookkeeping also fails, the visible error is the bookkeeping error. The startup error survives only as the chained context.
- **What should happen:** one failure-safe path should always close the DB and try to stop every service.
- **Evidence:** injected failures in `70_LOGS/audit_v117_probe.py`, results in `audit_v117_probe.txt`. `stop_all`: `db_still_open: true`. `project_dispatcher.close`: `db_still_open: true`, `stop_all_called: false`. Double failure: `visible_error: bookkeeping error`, `chained_context: original startup error`.
- **Impact:** small. This code predates v1.1.7 and the candidate is strictly better than v1.1.6. The exception ends `cmd_core` (`cli.py:798-801`), and process exit releases the DB handle. The release plan's word "covered" is accurate, but readers should not take it to mean every shutdown failure.
- **Confidence:** CONFIRMED by injection with a mock supervisor. The DB-lock route was read from the code, not reproduced.
- **Fix:** wrap each step in `shutdown()` so the close always runs. Any such fix changes `core.py` and all seven pins, so it voids this candidate. Recommendation: CJ accepts this for v1.1.7 and it goes into the next candidate.

### L2. LOW: `deque` makes a concurrent read of `recorded` raise, which the old list did not

- **Where:** `20_SRC/jarvis_engine/core.py:73`. Readers are tests such as `40_TESTS/test_heartbeat.py:40`. Writers include worker threads through `core.py:118-125`.
- **What happens:** iterating a `deque` while another thread appends raises `RuntimeError`.
- **Evidence:** in the probe, 2,000 reads during constant appends gave 0 errors for a list and 5 for a `deque(maxlen=1024)`. This is a worst-case stress, not a test from the suite.
- **Impact:** production has no reader: `core.py:112,124` only append. No suite failure was seen in my two runs or the two recorded runs. If it ever happened during D4 the deploy would stop, which is the safe direction.
- **What should happen:** tests should read a snapshot taken under a lock. `list(c.recorded)` alone does not solve it.
- **Confidence:** the mechanism is CONFIRMED. A real flake in the suite is POSSIBLE.
- **Fix:** test-side or a small accessor in the next candidate. Recommendation: CJ accepts this for v1.1.7.

### L3. LOW: the release plan's production sequence predates D68/D69

- **Where:** `10_DOCS/RELEASE_PLAN_20261102_maintenance.md:81-114`.
- **What happens:** the sequence does not mention the different-model audit, approval bound to exact hashes and material state, playbook IDs or the journal entry. Its gates table shows same-model review as the independent gate.
- **What should happen:** treat Session B §10.2 as the governing list, as section 6 of this report does.
- **Evidence:** read the plan against `SESSION_B_PLAN_20261103.md:740-775`.
- **Confidence:** CONFIRMED.
- **Fix:** a builder docs edit. `10_DOCS/` is allowlisted, so this does not affect the candidate.

### L4. LOW: approving the K3 wording fix now would void this candidate

- **Where:** `RESUME.md:16` asks CJ about an edit to `20_SRC/jarvis_gui/README.md:150`.
- **What happens:** that file is under `20_SRC`, which is not in the qualifier's documentation allowlist (`jarvis_release.py:54`). Any change there after the audited commit gives "code changed after the audit" (`jarvis_release.py:166-169`). The same applies to the root `README.md`.
- **What should happen:** hold K3 until after v1.1.7, or accept a new candidate and new audit.
- **Confidence:** CONFIRMED from the code. The tag refusal itself was not run, because no tag was created.

## 4. What works

### Change trace, v1.1.6..2b4f0a8

`git diff --name-status v1.1.6 2b4f0a8 -- 20_SRC 30_SCRIPTS 40_TESTS requirements.txt` shows seven paths. All the changes came from commit `9fcfc92`.

| File | Change | Result |
|---|---|---|
| `20_SRC/jarvis_engine/core.py:39,52-53,73` | `recorded` becomes `deque(maxlen=1024)` | CONFIRMED. 3,072 events leave the newest 1,024 in memory and all 3,072 in SQLite. The callback saw every event. |
| `core.py:391-401` | Guarded absent supervisor, `try/finally` around bookkeeping | CONFIRMED. The DB closes on the covered failures, and repeat shutdown is safe. |
| `20_SRC/jarvis_engine/registry.json` | Seven `sha256` values | CONFIRMED hash-only: the two JSON documents are equal once `sha256` fields are removed. All 7 recomputed pins match. |
| `40_TESTS/test_core_cleanup.py`, `test_core_event_retention.py` | Five new tests (3 + 2) | CONFIRMED. All 5 pass on the candidate. All 5 fail on v1.1.6 `core.py`, with the constant injected so the retention tests fail on real growth. |
| `40_TESTS/test_tasks.py:105` | `list(c.recorded)[...]`, because a deque cannot be sliced | CONFIRMED. The behaviour assertion is unchanged. |
| `20_SRC/jarvis_gui/README.md`, `30_SCRIPTS/README.md` | Navigation text only | CONFIRMED by reading the diff. |

The committed `core.py` SHA-256 is `62806fb683761ef5c863647095a739c0a5533fec02d307bbd611e5cfb2741219`, which matches the plan. The test total also adds up: 1,443 at v1.1.6 plus 5 is 1,448.

One small behaviour change, not a defect: a failed startup now clears the core tick key and writes `core_stop` with no matching `core_start`. Before, it crashed on the missing supervisor first.

### The claim "no feature, schema, dependency or network-policy change": TRUE

- **Feature:** the only production logic changed is the two items above.
- **Schema:** `db.py` is unchanged; schema stays 22 (`db.py:419,421`).
- **Dependency:** `requirements.txt` is unchanged. The only new import is standard-library `collections` (`core.py:39`).
- **Network policy:** `lanes.py`, `agent_tools.py`, `outbound.py`, `release_policy.py` and `default_config.json` are unchanged (`git diff --quiet` passed on all of them).

### Release-gate inheritance

Twelve commits follow 2b4f0a8 up to HEAD: `709be47`, `b5c1ee0`, `28cf64c`, `7c308e5`, `2ca113c`, `1106d6e`, `3ee2f5d`, `f0535d2`, `e98e9c1`, `2d88073`, `c5082f8`, `bbaddc9`. Each touches only `10_DOCS/`, `50_HANDOFF/`, `60_AUDIT/`, `70_LOGS/` or `RESUME.md`.

`git diff 2b4f0a8 HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` is empty, and the three tree hashes are identical at both commits (`2a5cceb`, `0442d36`, `1e6f31d`). **The release trees at HEAD are identical to the candidate, so running the suite from HEAD tests the candidate's code.**

### Full regression, CONFIRMED

The runner was read first. With `-CopyName` it clones to `%TEMP%\jarvis-suite-copy`, uses a throwaway `JARVIS_HOME` and turns live tests off. Negative control: with TEMP pointed at T:, it printed `SUITE REFUSED: TEMP is not a plain folder on C:`, exited 1 and wrote nothing.

| Run | Commit | Total | Passed | Skipped | Failed | Duration | Exit | Cleanup |
|---|---|---|---|---|---|---|---|---|
| Clean copy | `bbaddc9` (trees equal candidate) | 1,448 | 1,430 | 18 | 0 | 981.393 s | 0 | Removed |
| Staged D4 | `2b4f0a8` exactly | 1,448 | 1,430 | 18 | 0 | 878.388 s | 0 | Removed, guard and marker checked |

Log paths and SHA-256:

- `70_LOGS/audit_v117_claude_full_clean.txt`: `b42ba299fd36b5abfe5509f19ea833360bdec104d6fe09737ff0ff1a8283e962`
- `70_LOGS/audit_v117_staged_d4.txt`: `336639e91f5e4df40ae53910056a2e3fb27d58142177a547bd051381b2c63539`
- `70_LOGS/audit_v117_probe.txt`: `e3a5fdedbca9a583d678972e940c0c3f544d48de9e8537cb111cba0402fa7fc0`

These logs are gitignored and stay on this machine, so they are not in the pushed commit.

### Staged D4, CONFIRMED with one limit

It could be run without production and without a tag. `jr.stage()` accepts injected `facts`, so `70_LOGS/audit_v117_staged.ps1` used the same guarded base and unchanged `stage`, `verify` and `promote`, and ran the suite the way `jarvis-deploy-lib.ps1:84-93` does.

- The staged checkout was at exactly 2b4f0a8.
- The manifest verified again after the tests, and all 7 pins matched in the promoted fixture.
- The 356-file manifest equals the retained 0262384 manifest.
- `MANIFEST.json` SHA-256 is `978db67d527528365f9974944f0ec51c9deb189a0ef3b9988872062945c0d50c`. The file names the commit, so this hash will differ for a final tagged commit.

**Limit:** `qualify` was deliberately not run, because it needs a tag. Tag qualification remains untested.

### Skips (18), same set in both runs and the same as the recorded run

| Count | Tests | Why | Applies to this host? |
|---|---|---|---|
| 3 | File-symlink refusal | Token lacks the privilege | **Yes. See M1.** |
| 1 | `test_real_dry_runs_change_nothing` | Skips outside the AITOOLS drive | **Yes**, but by design it cannot run in a clone. Covered by the host dry run, section 6. |
| 8 | `test_gui_live` | Opt-in, `JARVIS_GUI_LIVE=1` | Applies to the real T: root, but is excluded from D4 by design (`jarvis-deploy-lib.ps1:88-89`). Not run; this session forbids it. GUI code is unchanged from v1.1.6. |
| 1 | `test_live_watcher_never_writes_to_t` | Same opt-in | Same as above. Watcher code is unchanged. |
| 2 | `test_make_test_tracker`, `test_real_xlsx_in_temp` | `openpyxl` not installed | No. Legacy tracker, not in the manager release path. |
| 2 | `test_stt`, `test_tts` | Audio packages and devices | No. Legacy voice scripts. |
| 1 | `test_download_piper_voice` | Network download | No. Legacy script. |

### Security review of the diff

- **Access:** nothing widens. No route, grant, lane, listener or path rule changed.
- **Secrets:** no new logging. `recorded` holds the same field dicts as before, in memory only, and now far fewer of them. The durable log still passes through `actionlog.py:58-59`.
- **Resource exhaustion:** improved. The old list grew without limit. The new limit counts events rather than bytes, which is adequate here.
- **Half-open paths:** improved for the covered failures. The remainder is L1.

## 5. Pre-install prerequisites for CJ (not part of the candidate verdict)

These do not affect the verdict above, which covers 2b4f0a8's code, tests and gate inheritance only.

- **1-1, recovery playbook register: does not exist yet.** `SESSION_B_PLAN_20261103.md:578` defines it and §10.2 (lines 763, 775) requires applicable playbook IDs and failure handling through them. I found no register or playbook ID in the repository, only planning text.
- **1-6, installed-state read: not done.** Nobody has read the installed Claude and brain settings (`SESSION_B_PLAN_20261103.md:583`). This session was barred from `C:\Jarvis`, so that state stays UNVERIFIED.

**F-1 and F-2 are not a v1.1.7 gate.** They apply only before a cloud lane is enabled (`SESSION_C_PLAN_20261103.md:357`), and v1.1.7 enables none: `default_config.json` and `lanes.py` are unchanged. Neither fix is in the candidate.

## 6. Remaining steps before CJ can approve the install (Session B §10.2)

| §10.2 item | Status |
|---|---|
| Full clean-copy suite | **Done** (this audit) |
| Staged D4 suite | **Done** at 2b4f0a8; the installer's Apply runs its own too |
| Every skip explained | **Done**, except M1 stays open |
| Different-model audit | **Done**, but the verdict is not READY yet |
| Run the symlink tests (M1) | **Required** |
| CJ ruling on L1 and L2: accept, or fix with a new candidate | **Required** |
| Different-model confirmation audit issuing exact READY | **Required**; the qualifier needs it |
| Immutable annotated v1.1.7 tag with `Audit:` and `Tests: 1448` | **Required.** It must point at a commit that contains the READY audit, so not 2b4f0a8 itself. CJ authorizes. |
| `qualify --remote-check` on the real tag | **Required**, untested |
| Package, manifest and pin hashes for the tagged commit | **Required** |
| Host dry run: `install-jarvis.ps1 -Tag v1.1.7`, no Apply, no STOP | **Required**. Also covers the skipped dry-run test. |
| Target verified: installed version, manifest, service health, DB integrity, no interrupted-restore marker | **Required**. Installed v1.1.6 is UNVERIFIED today. |
| Material state: schema 22 to 22, config and switches, OS build | **Required**; needs item 1-6 |
| Playbook IDs | **Required**; needs item 1-1 |
| Rollback target: freshly verified v1.1.6 | **Required** |
| Pre-upgrade backup and recovery key verified | **Required** |
| Plain-English risk statement | **Required** |
| Exact CJ approval, immediately before, bound to hashes, target, material state, evidence bundle hash and recovery plan | **Required last**; any material change voids it |
| Post-release: manifest, pins, DB integrity, health, effects reconciled, journal entry | **Required after install** |

## 7. What could not be checked

- **Symlink tests (M1).** Settling test, after turning Developer Mode on in Windows Settings:
  `powershell -NoProfile -ExecutionPolicy Bypass -File .\30_SCRIPTS\run-test-suite.ps1 -Log 70_LOGS\audit_v117_symlink_rerun.txt -CopyName audit-v117-symlink`
  Pass means 1,448 total, 15 skipped, 0 failed, exit 0, with the three symlink tests shown as ok. That Developer Mode lifts these skips on this host is itself UNVERIFIED.
- **Tag qualification.** Settling test, once a real tag exists: `python -I -B 30_SCRIPTS\jarvis_release.py qualify --repo . --tag v1.1.7 --remote-check`.
- **Installed state, the real host dry run and live tests.** All barred from this session. The first two are settled by the section 6 steps. The live tests are settled by `run-test-suite.ps1 -Log 70_LOGS\<new>.txt -Live` from the checkout, which also runs the host dry run, so it needs CJ's permission.
- **Whether L2 ever fires in the suite.** Settling test: repeated full runs, or a stress test that reads `recorded` during a worker pass.

**Disclosures on method:**

- The probes ran from the T: checkout, not a C: clone. They use in-memory SQLite and wrote no bytecode; they write no project files except their own output in `70_LOGS`. `git status` was unchanged afterwards.
- The staged D4 used my own harness in `70_LOGS`. The retained `maintenance_package` harness could not be used: it creates a tag in its clone, requires HEAD to equal the candidate, and overwrites tracked evidence.
- I took no before-and-after snapshot of `C:\Jarvis`, to avoid touching it. The claim that the suite left it alone rests on reading the tests. `test_bootstrap.py:54-67` does check whether `C:\Jarvis\source` exists, and its `-WhatIf` run reads the current state. Both are read-only.
- Same-model reviews from 2026-11-02 were used as leads only and count as supplemental (D69).
