# HANDOFF 2026-12-02 — v1.1.34 BUILD (D150 fix-up release); audited HEAD 1f3ffad

Builder: Claude Code (Opus 5.5), under **D150** (CJ, chat 2026-12-02 ~10:20 EST, plus CJ's mid-run additions). For the
auditor (a fresh Codex run). Labels: CONFIRMED (ran and saw) / UNVERIFIED / HYPOTHESIS.

## Phase A — diagnosis (read-only on C:\Jarvis; reports in 70_LOGS)
| Item | Finding | Label | Report |
|---|---|---|---|
| inbox-watcher task 600 (12-02 06:30 EST) `step_check_failed` | NEW shape, not 325/346/396's op:null. Claude planned step 2 as a deferred gmail step (args null) with `has_field subject` (the planning prompt's own example); at the step Claude chose a valid op, `search`; the tool succeeded (count 25), but a search result has no top-level `subject`, so a good call was scored failed. The v1.1.30 op-check worked as designed (nothing lacked an op). 80 inbox-watcher tasks since 11-28: 77 done, 2 step_check_failed (396 old shape, 600 new), 1 cap refusal. | CONFIRMED | `v1134_A_tasks_report.md` |
| research-helper task 554 (12-01) failed | `no_answer:ai_rate_cap_hour`: the use_ai grant's 30 calls per rolling hour were used by tasks 552 + 553 (a Deep run) minutes earlier; not the daily cap (D148), not a bad_response | CONFIRMED | same |
| search engines | wikipedia never loads (its setup needs `general.contact_url`, ours is false); mojeek and startpage are `inactive` upstream (our `disabled: false` override does nothing); an engine name that is not loaded is silently ignored, so those requests fell back to bing + google cse; duckduckgo is suspended behind a CAPTCHA; brave answers alone (26 results) and is suspended 180 s after bursts (Brave's real limit: HYPOTHESIS); qwant access denied | CONFIRMED (code + 11-request live probe) | `v1134_A_searxng_report.md` |
| task 609's 11 removed claims | 6 judged "does not support" were CORRECT removals (each claim joined a second fact its quote did not state); 5 were never checked: the run's AI calls passed the use_ai grant (30/h; Deep's own cap is 40) and checks run last; 1 of those 5 was fully supported. 0 quote-not-found | CONFIRMED (stored report) | `v1134_A_claims_report.md` |
| send-card-check paused; prospecting-manager, site-finder, sample-maker, research-agent, acceptance-fixture stopped | All INTENDED: send-card-check is CJ's test agent, paused 2026-11-25 21:27 EST right after the live send-card test (RESUME line 311; practice of lines 834-837); the five services ship `autostart: false` (D60 / D32 follow-up rows; research-agent on demand; acceptance-fixture only for the go-live check). Observation for CJ: send-card-check's last gmail grant (id 20) is still active (agent paused) | CONFIRMED | `v1134_A_agents_report.md` |

## Phase B — what changed (each test-first)
| Commit | D150 item | Change | Files |
|---|---|---|---|
| bb9e91f | — | D150 recorded | RESUME.md |
| 0b821a4 | 6 | `30_SCRIPTS/ntfy.ps1 -Title -Message [-DryRun]`; topic from `-Topic`, `JARVIS_NTFY_TOPIC` or git-ignored `30_SCRIPTS/ntfy-topic.local.txt` (never in git); refuses an email address or token-like text (exit 2) | `30_SCRIPTS/ntfy.ps1`, `.gitignore`, `40_TESTS/test_v1134_ntfy_script.py` |
| 33bad3b | 5 | `HANDOFF_20261115_v1120_s3.md` lines 197-208: real senders / subjects replaced by counts and rule names (normal commit, no history rewrite, CJ's choice) | that handoff |
| 2cbfba7 | 1 | `task_record.step_check`: a gmail `has_field` check keeps its meaning for the planned op and for read / thread; a list or status op chosen at the step (search, scan, status, classify) is judged `tool_ok`; the evidence names the planned check (`check_planned`) | `task_record.py`, `planner.py` |
| 2cbfba7 | 3 | built-in SearXNG asked for `google cse,yahoo,brave` only; `SEARCH_GAP_S` 3.0 s between consecutive built-in searches (process-wide lock, cancel-aware 0.5 s slices; CJ's own endpoint untouched); each search returns `engines` (counts) and `unresponsive` (names). settings.yml NOT changed (a change makes `verify()` report settings_changed until a re-provision with a new secret) | `research_desk.py` |
| 2cbfba7 | 7 | activity: `counts.failed_24h` / `failed_7d` (finish time, else created time) next to the lifetime total | `runtime.py`, `system-monitor.js` |
| 70b3d19 | 2 | a `#drawer=` link opens its tab only after DOMContentLoaded (+ a 0 ms timer), so every tab's `jarvis:drawer` listener exists | `shell.js`, `40_TESTS/test_v1134_drawer_link_browser.py` |
| 2ee1841 | 4 | a research run is sized to the AI calls left (use_ai grant hour / day, the agent's own daily cap): fewer sub-queries if even one claim per section cannot be checked, then `claims_that_fit`; `sub_queries(n=0)` returns none; the answer prompt asks for ONE fact per claim whose quote states all of it (two parts of one excerpt joined with " ... ", which quote_check already accepts; 6-40 words); `support_checked` counts checks that ran; the markdown names why a claim was not checked. The checker (SUPPORT_SYSTEM / SUPPORT_ASK) is unchanged: it was right | `cited_research.py`, `40_TESTS/test_v1134_claims.py` |
| 1f3ffad | — | re-pin (8 sha256) | `registry.json` |

Older test changed on purpose: `test_system_monitor` expects the two new count keys (0 for its 2026-11-01 row).

## Tests
- RED logs: `70_LOGS/v1134_red_1.txt` (items 1/3/7: 12 of 15 failed on 33bad3b; the 3 "check not weakened" tests passed
  by design), `v1134_red_2_drawer.txt` (5/5 drawers: opened but never requested their data), `v1134_red_3_claims.txt`
  (item 4: 7 of 10 failed). All GREEN after; drawer test GREEN 3 runs in a row.
- Focused, run from INSIDE 40_TESTS: 969 tests OK (`70_LOGS/v1134_focused.txt`). Note: run as `40_TESTS.<module>` from
  the repo root, 31 lane / wrapper tests refuse every call (`refused_config`, the wrapper's stack-based caller check);
  the same happens on a clean v1.1.33 clone, so it is the invocation, not a regression (CONFIRMED).
- Existing browser modules after the drawer change (search, file inbox, automations, backup, gmail review, overlays,
  sphere controls): 18 OK.
- **ONE Full suite on a clean clone of `1f3ffad`: Ran 2761, OK (skipped=17), EXIT CODE 0**, 2097 s
  (`70_LOGS/v1134_full_clean.txt`, SHA-256 `5CE0D0F5...BBEF`; launcher `v1134_full_clean.ps1`); Edge on the Quadro (D3D11),
  0 fallback; recorder (`v1134_suite_cpu.csv`, SHA-256 `34874607...17D1`): 181 samples, peak CPU 44.9 %, worst heartbeat
  15.0 s, 0 of 181 healthz missed. Live healthz 200 after.

## CONFIRMED vs UNVERIFIED
- CONFIRMED: Phase A findings; every fix by its tests (fakes only; no network, no live model, D149).
- UNVERIFIED until install: Claude actually following the one-fact prompt (the claims kept vs task 609's 19/30); whether
  the 3 s gap stops Brave's suspension in a real Deep run (the new `engines` / `unresponsive` fields will show it); the
  next live inbox-watcher plans.

## Known issues and limitations (not fixed here)
- research-helper's use_ai grant is 30 calls an hour (CJ-only). A Deep run now fits inside it with 4 claims per section
  instead of 6; 45 an hour would give 6 again. Task 554's shape (a run started right after a Deep run) now gets a smaller
  run instead of failing, unless the hour is fully used.
- wikipedia could load with a non-personal `general.contact_url` (CJ picks the value; changing settings.yml needs a
  SearXNG re-provision). The dead mojeek / startpage overrides stay in settings.yml (harmless; changing the file breaks
  its verify pin until re-provisioned). duckduckgo cannot be fixed from config.
- Kept claims can still carry an added fact (citations 3, 5, 12, 13 of task 609): the checker is inconsistent on
  "read in its excerpt". A stricter checker prompt was not made (CJ's rule: the checker was right; prompts first).
- A claim never checked is still removed ("support could not be checked"); showing it as "unchecked" is CJ's call.
- send-card-check's gmail grant id 20 is active while the agent is paused (CJ's call).

## Fix round 1 (after `60_AUDIT/AUDIT_20261202_v1134_r1.md`, NOT READY at 1f3ffad); new audited HEAD fcbcbaa
- Codex's audit commit `8270d35` (only the audit file, parent 7e4a259, blob `0a08068b...`) was fast-forwarded and pushed
  UNCHANGED by the builder (the Codex sandbox has no network / git credentials).
- **HIGH fixed (`fcbcbaa`, test-first):** `30_SCRIPTS/ntfy.ps1` `Test-NtfyUnsafe` now also refuses JWTs and other dotted
  tokens (three runs of 10+ token characters joined by dots), `Bearer <8+ chars>`, `token= / password= / secret= /
  api_key= / access_key= / client_secret=` values, and any 32+ character run with upper case, lower case and digits (a
  lower-case 40-hex commit sha still passes). RED `70_LOGS/v1134_r1fix_red.txt` (10 failures: 5 shapes x 2 PowerShells);
  GREEN `test_v1134_ntfy_script` 8 + `test_ps_commands` 2 OK. No 20_SRC change, so no re-pin (`repin_services.py`:
  every service pin is current); 30_SCRIPTS changed (the v1.1.34 preflight's 30_SCRIPTS tree pin is taken at the
  audited commit).
- **LOWs logged, not fixed (CJ's severity policy):** (1) `claims_that_fit` keeps a floor of 1 claim when only 1-2 AI
  calls are left, so that claim ends "support could not be checked" (the cap itself holds); (2) `monitor_activity`
  counts a failed row dated in the future in both recent windows.
- Codex's focused run in its sandbox (161 tests, 5 failures, 7 errors) was host-limited: Edge fell back to software
  rendering and `pwsh.exe` launches were refused (WinError 1920). The same focused command ON THE HOST at `fcbcbaa`,
  from inside 40_TESTS with the ProgramFiles variables: **Ran 163, OK (skipped=1), exit 0**, Edge on the Quadro (D3D11,
  no fallback) (`70_LOGS/v1134_r2_host_focused.txt`). The one Full suite (2761 OK at 1f3ffad) is not re-run for a
  30_SCRIPTS-only change; the install's D4 runs the full suite at the tag.

## Fix round 2 (after `60_AUDIT/AUDIT_20261202_v1134_r2.md`, NOT READY at fcbcbaa); new audited HEAD 368ba71
- Codex's audit commit `1bf06b7` (only the audit file, parent 2302427, blob `ed76ca0e...`) pushed UNCHANGED by the builder.
- **HIGH fixed (`368ba71`, test-first):** a `glpat-` token passed the prefix / pattern list. `ntfy.ps1` now also judges
  EVERY WORD by its shape: a known token prefix (glpat-, glsa_, gldt-, glrt-, github_pat_, gh[pousr]_, xox?-, xapp-,
  sk-/sk_, rk_, pk_live_, AKIA, ASIA, ya29., AIza, gsk_, hf_, npm_, pypi-, shpat_/shpss_/shpca_/shppa_, SG., dop_v1_,
  EAA) with 12+ characters, any word of 16+ characters mixing letters and digits, or any 24+ character run of token
  characters is refused; a lower-case hex commit sha (7-64) and an ISO date / time still pass. Also: key=value secrets
  after an underscore (`access_token=`), `signature=` / `sig=`, and card- or account-like runs of 13-19 digits. A PEM
  private-key block was already refused. RED `70_LOGS/v1134_r2fix_red.txt` (20 failures: 10 shapes x 2 PowerShells; then
  2 more cases x 2); GREEN `test_v1134_ntfy_script` 9 + `test_ps_commands` 2 OK; plain phase messages (shas, dates,
  counts, "done/ok") still pass in both PowerShells.
- LOWs from rounds 1 and 2 (unchanged, logged, not fixed): `claims_that_fit` floor with 1-2 calls left; a future-dated
  failed row counted in the recent windows.
- Host focused run at `368ba71`: **Ran 164, OK (skipped=1), exit 0**, hardware D3D11 Edge (`70_LOGS/v1134_r3_host_focused.txt`).
- This was the last fix round D150 allows: if the fresh round-3 audit is NOT READY, the run STOPS before any install.

## Fix round 3 (D151, CJ option B, after `60_AUDIT/AUDIT_20261202_v1134_r3.md`, NOT READY at 368ba71)
- Codex's audit commit `024afd2` (only the audit file) was pushed UNCHANGED by the builder before the stop (`1056901`).
- **D151 recorded first** (`3b58069`): ONE more fix round, option B; no 20_SRC or product-test change; the 2 LOWs stay logged.
- **HIGH fixed by taking the helper out of the release (`1fda4bf`, test-first):**
  - `30_SCRIPTS/ntfy.ps1` -> `70_LOGS/tools/ntfy.ps1` and `40_TESTS/test_v1134_ntfy_script.py` ->
    `70_LOGS/tools/test_ntfy.py` (git renames). The release ships `20_SRC` + `40_TESTS` (`jarvis_release.py` TREES) and
    pins `30_SCRIPTS` (preflight tree pin); none of them holds the helper or its test now. `30_SCRIPTS` at HEAD is the
    SAME tree as at v1.1.33 (`git rev-parse v1.1.33:30_SCRIPTS` = `HEAD:30_SCRIPTS`, CONFIRMED). The git-ignored topic
    file moved with it (`.gitignore` line updated).
  - Builder safeguard (CJ's allow rule): `Test-NtfyUnsafe` is now an ALLOW rule. Every whitespace-separated word must be
    ASCII letters, digits and plain punctuation (`. , : ; ! ? ' " ( ) / % + & - > <`) and shorter than 16 characters
    unless it is an ISO date / time; a hex-like id of 8+ characters (hyphens ignored) with both a digit and a letter is
    refused, so commit ids only pass as 7-character short shas; a few token prefixes (`sk-`, `glpat-`, `xox?-`, `AKIA`,
    `eyJ`, ...) and card-like digit groups are refused at any length. The round 1-3 shapes (JWT, `glpat-`, bare 32-hex),
    a full 40-hex sha, `step_check_failed` (underscore), backslash paths, `=`, `$`, `#`, braces are all refused.
  - RED `70_LOGS/v1134_r4fix_red.txt` (24 failures: the new allow-rule cases in both PowerShells), GREEN
    `70_LOGS/v1134_r4fix_green.txt` (Ran 7, OK; the no-topic case now runs on a copy of the script in an empty folder
    instead of skipping). Run: `python -B -m unittest discover -s 70_LOGS/tools -p test_ntfy.py -v`.
  - `70_LOGS/v1134_make_docs.py` now STOPs unless `30_SCRIPTS` is unchanged since v1.1.33's audited `9da10df` and no ntfy
    helper / test is in `30_SCRIPTS` or `40_TESTS`; only the 20_SRC preflight tree pin changes. Dry run in a scratch clone
    at `1fda4bf`: all 7 docs written, 30_SCRIPTS pin = the v1.1.33 one (CONFIRMED; clone discarded).
- **No 20_SRC change since `1f3ffad`; the only 40_TESTS change since `1f3ffad` is the removed ntfy test** (CONFIRMED by
  `git diff --stat 1f3ffad..HEAD -- 20_SRC 40_TESTS`). The Full suite at 1f3ffad (2761 OK) therefore covers every
  release test except the removed one; the install's D4 runs the full suite again at the tag.
- Host focused run at `1fda4bf` (the r3 command without the moved ntfy test): **Ran 155, OK, exit 0** (164 at 368ba71 minus the 9 moved ntfy tests), Edge on the Quadro (D3D11, fallback=no) (`70_LOGS/v1134_r4_host_focused.txt`).
- LOWs from rounds 1-3 (unchanged, logged, not fixed by D151): `claims_that_fit` floor with 1-2 calls left; a
  future-dated failed row counted in the recent windows.
