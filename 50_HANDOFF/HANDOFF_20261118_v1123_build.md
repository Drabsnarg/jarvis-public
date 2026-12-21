# HANDOFF 2026-11-18 — v1.1.23 build (D121): subscription AI lanes + small fixes; Codex audit next

Builder: Claude Code (Opus 5.5), fresh session, under D121 (D117 terms carried to v1.1.23). Not tagged, not installed
(this session's scope). Labels: CONFIRMED (run and seen), UNVERIFIED (code exists, not run), HYPOTHESIS.

Code commits: `c206f97` (items 1-2) and `c6a77b1` (+ item 3) and **`6dd3392edfd61f77491f405c682bf46d4274521a` (final code: the cap-0 fix after Full run 1)**. Every
later commit is docs/logs only (`git diff 6dd3392 HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` empty). Audit scope: `e3ca75b..HEAD`.
CJ changed the scope mid-session (D121-A1: item 3 added; D121-A2: works check instead of a bench for the new models).

## Decisions recorded first (docs-only, `73e29d6`)
- **D120**: OpenClaw Option B (native patterns, no fork/dependency, never ClawHub or third-party skills/plugins).
- **D121**: D117's standing approval carries to v1.1.23 with the same hard lines; scope as below.
- The prompt names `claude/NEXT_RUNS_QUEUE_20261118.md` as approved scope. That file does not exist on T: or in the user
  profile (searched). The scope list in the prompt (recorded in D121) was used. CJ: confirm, or point to the file.

## What changed and why

### Item 1: subscription AI lanes (D121 1a-1d)
| Rule | Where | Label |
|---|---|---|
| `claude -p` adapter: prompt on stdin; `--output-format json`; `--tools ""`, `--strict-mcp-config --mcp-config {"mcpServers":{}}`, `--safe-mode` (no hooks/plugins/CLAUDE.md, auth unchanged), `--disable-slash-commands`, `--permission-prompts none`, `--permission-mode dontAsk`, `--disallowedTools advisor`, `--no-session-persistence`, `--no-chrome`, fixed short `--system-prompt`. `--bare` NOT used (it forces API-key auth). Flags recorded from `claude --help` (`70_LOGS/v1123_claude_help.txt`, claude 2.1.327) | `claude_cli.py` `ARGV` | CONFIRMED (real calls) |
| `codex exec` adapter: native `codex.exe` only (the npm `.cmd`/`.ps1` shim is refused); `--sandbox read-only --skip-git-repo-check --ephemeral --ignore-user-config --ignore-rules --color never --json -C <empty folder>`, `--disable` shell_tool, unified_exec, code_mode_host, apps, plugins, hooks, browser_use, computer_use, in_app_browser, image_generation, view_image, multi_agent, goals, skill_search, tool_suggest, sleep_tool, memories; `-c web_search="disabled"`; prompt on stdin (`-`). Recorded from `codex exec --help` / `codex features list` (`70_LOGS/v1123_cli_help.txt`, codex-cli 0.169.0) | `codex_cli.py` `argv` | CONFIRMED (real calls) |
| Subscription only: refuse if `ANTHROPIC_API_KEY`, `ANTHROPIC_AUTH_TOKEN`, `ANTHROPIC_BASE_URL` or a Bedrock/Vertex/Foundry switch is in the environment, or `OPENAI_API_KEY`/`CODEX_API_KEY`/`OPENAI_BASE_URL` (`key_present_blocked`, nothing started). Before each call the CLI's own auth status must show `loggedIn`, `authMethod claude.ai`, `apiProvider firstParty` / "Logged in using ChatGPT" (stderr), else `not_subscription` and the model is never started | `claude_cli`, `codex_cli` | CONFIRMED (tests + real) |
| Empty temporary working folder per call, removed afterwards | `subscription_lanes.empty_workdir` | CONFIRMED (tests) |
| Tripwire: an answer after a tool was used is rejected (claude `num_turns > 1` or `permission_denials`; codex command/file/MCP/web events) | `parse_result`, `parse_events` | CONFIRMED (tests) |
| One process start for both lanes: the child starts suspended, joins a kill-on-close Job Object, then runs; timeout and CJ's cancel terminate the whole tree | `subscription_lanes.run_cli` | CONFIRMED (`RealRunner`: a grandchild dies on timeout and on cancel) |
| Behind the central permission check: path `model_lane`, actions `subscription:claude`, `subscription:codex` | `permissions.py`, `subscription_lanes.admit` | CONFIRMED (tests) |
| Runtime caps default 0, CJ only: `brain:sub_cap:<id>` (0-500); the config's `cap_per_day` and the old `brain:claude_cap` key no longer switch Claude on. Set by `jarvis brain claude-cap N` / `codex-cap N`, or the dashboard AI brain settings (new Codex field). Program path: `jarvis brain lane-exe claude|codex --path <full path>` (absolute, existing, named claude.exe / codex.exe) | `subscription_lanes`, `brain.py`, `jarvis_gui/runtime.py`, `settings.js` | CONFIRMED (tests); GUI field UNVERIFIED in a browser |
| Never mail-tainted content: the caller states `mail_tainted`; anything but an explicit False (None = unknown) is refused. Chat passes `chat_web.taint(conn)["mail"]`; agents and planner pass `tools.untrusted_mail`; the spam judge passes True; the fixed send-card workflow passes nothing (refused) | `wrapper.call`, callers | CONFIRMED (tests) |
| Query privacy by origin (D100r1): CJ-typed (chat without web text) blocks only accidental secrets; AI-authored (`ai_chat` once web text is in the chat, `agent`) gets the full tiers, CONFIRM refused; unknown origin refused | `subscription_lanes.admit` | CONFIRMED (tests) |
| Fallback: a refused, capped, failed or timed-out lane falls back along the lane's chain; once a lane was considered in a call, no runtime (API-key) provider and no paid kind is tried after it (`refused_spend`) | `wrapper._call` (`sub_seen`) | CONFIRMED (tests) |
| Shipped config: `claude` and new `codex` providers enabled with config cap 0 (CJ's runtime cap is the only switch); `codex` added after `claude` in the chat, agents, agents_public, general and research chains; `MAX_CHAIN` 5 -> 6 | `default_config.json`, `config.py` | CONFIRMED |
| Display: the dashboard provider nodes and `jarvis report` show a lane "on" only while its cap is above 0; bench never counts the lanes | `runtime.py`, `report.py`, `bench.py` | CONFIRMED (tests) |

**Pre-install real calls (1d helper), CONFIRMED** (`70_LOGS/v1123_lane_smoke.txt`): through the real adapters and the
real job-object runner, from the repo source. No API-key variable in the environment. Claude: auth status `claude.ai`,
`firstParty`, `subscriptionType pro`; answered READY and said it could not run `whoami`, read `win.ini` or write the
marker. Codex: "Logged in using ChatGPT"; answered READY, "the tool host was disabled... the filesystem is read-only".
Marker file not created by either. The earlier raw CLI probes saw claude's init with `apiKeySource none`, `tools []`,
`mcp_servers []`. The formal "one real call per lane after install" (D121 1d) is runbook step 11b row 1.
Billing evidence: the CLIs' own auth status (above). The claude JSON result also carries `credential_expires_at` (an OAuth
credential) and `modelUsage.*.costBasis "list"`; its `total_cost_usd` is a notional list price, not a charge
(HYPOTHESIS that nothing is billed beyond the subscription; consistent with `authMethod claude.ai`).
Residual: claude still lists the server-side `advisor` review tool (no arguments; cannot run commands or read files);
codex still exposes `wait` and `request_user_input` (no system access).

### Item 2: small fixes
| # | Fix | Label |
|---|---|---|
| 2a | keep_alive: new default `host`: Jarvis sends no `keep_alive`, so Ollama's `OLLAMA_KEEP_ALIVE` (24h on this PC) applies; CJ's explicit choice still wins | CONFIRMED (tests); live expiry UNVERIFIED (step 11b row 3) |
| 2b | Audit LOW 4: a planned draft update/delete naming a different draft is refused `draft_not_from_this_run`; an empty/placeholder id is still bound by code; propose_send unchanged | CONFIRMED (tests) |
| 2c | Audit LOW 1: the fixed sweep skips messages already labelled `JARVIS/Spam` (no judge call, never flagged again); the spam-filter card states the real limits (one AI call per judged message; 60/hour, 600/day = about 2 full runs an hour). The live agent's limits are CJ's (120/h, 1,500/d) | CONFIRMED (tests); live UNVERIFIED (row 5) |
| 2d | inbox-watcher (live caps 24 runs/day, hourly): the applied run cap is max(runs_per_day, the schedule's own runs + 4), never above the Settings ceiling (`agents.runs_cap`) | CONFIRMED (tests); live UNVERIFIED (row 6). HYPOTHESIS: its `ai_calls_per_day` 60 may also bind an hourly schedule (each run makes several AI calls); not changed (not in scope) |
| 2e | Search quality: CONFIRMED cause: SearXNG's `bing` returns news front pages for "latest ... downloads" queries (Fox, CNN, AP, ABC), and swamps results when brave/duckduckgo are rate-limited or CAPTCHA-blocked; `mojeek`/`startpage` in the generated settings do not exist in this SearXNG version. Fix: Research Desk asks Jarvis's built-in SearXNG with `engines=google cse,yahoo,brave,duckduckgo,wikipedia` (`research_desk.BUILTIN_ENGINES`; `engines` added to `searxng_local.QUERY_KEYS`); CJ's other instances untouched. The installed `settings.yml` is NOT changed (`searxng_builtin.verify` would refuse a changed file until re-provisioned). Probe, 3 fixed public questions + the failing query: Jarvis's old request 2 of 4 on topic; every set without bing 4 of 4 (`70_LOGS/v1123_search_probe_1.txt`) | CONFIRMED |
| 2f | Stray cpython-310 cache under 30_SCRIPTS: no writer found. No Python 3.10 on this PC (`py -0p`: 3.12, 3.11 Store only; no python310.dll in Program Files/AppData; aider runs 3.12.10; the Codex runtime bundles 3.12.14); no repo script or test writes a 3.10 cache; no scheduled task near 13:21. 13:21:22 matches a git fetch (`.git/FETCH_HEAD`). The file was cleared at step 8a (`70_LOGS/v1122_tools_clone.txt`: "CLEARED: 1 .pyc"), so its name and owner cannot be re-read. Not ours as far as can be shown; no code change. The install's clear step and step 11's `.pyc` check keep it harmless | UNVERIFIED (writer unknown) |
| 2g | r1 LOW 3: a Spam proposal (`propose` with `mark_spam`) now checks read ids first (`not_read_in_this_run`), it failed on the tag; r1 LOW 1 (snippet) and LOW 2 (unreadable spec) were already fixed in v1.1.22: pinned by tests that pass on the tag | CONFIRMED |

### Item 3: local model manager + switch (D122, changes D71; added by CJ's updated prompt, D121-A1)
| Rule | Where | Label |
|---|---|---|
| Switch list in `engine_state` `local_models:list`, each entry digest-pinned at add (`approved_digest`); state `ok` / `changed` / `missing` against the core's last `/api/tags` look (`brain.installed`, recorded by `models_job` with digests) | `local_models.py`, `brain.py` | CONFIRMED (tests) |
| Add (CJ only): free-space check (25 GB where Ollama keeps models), `ollama pull` through the loopback API, digest recorded; a failed pull adds nothing | `local_models.add`, `ollama.LocalApi` | CONFIRMED (tests) |
| Remove (CJ only): off the list; Ollama's files deleted only with `delete_files` (CJ's explicit "Remove and delete files"); qwen3:8b and the selected model cannot be removed | `local_models.remove` | CONFIRMED (tests) |
| A changed digest cannot be selected (switch, `set_local_model`, routine model) until CJ re-approves it | `local_models`, `brain._selectable_check` | CONFIRMED (tests) |
| Switch (CJ only): load the new model and confirm it answers, then set it for chat AND the agents' local lane (routine cleared), unload the old one, log `old=,od=,new=,nd=` (names + digests); on a failed load/answer nothing changes and the reason says which model stays | `local_models.switch` | CONFIRMED (tests) |
| Fallback: a local call whose chosen model is missing or changed uses qwen3:8b; the model's measured context is sent as `num_ctx` | `wrapper._call` (`effective`, `context`), `ollama.OllamaProvider` | CONFIRMED (tests) |
| Fit indicator + Test (CJ only): from `/api/ps` "100% GPU" or "x% CPU overflow" with a plain warning; the test checks an answer and one valid Jarvis PLAN line (`planner.plan_system` + `task_record.parse_plan`); informational only | `local_models.gpu_fit`, `test` | CONFIRMED (tests); real run in the bench |
| Per-model context: "re-check fit" measures the largest of 2048-32768 that stays 100% on the GPU (Ollama one request at a time) and stores it | `local_models.recheck_fit` | CONFIRMED (tests); real numbers in the bench |
| Entry points: CLI `jarvis brain models | model-add NAME | model-remove NAME [--delete-files] | model-reapprove NAME | model-switch NAME | model-test NAME | model-fit NAME` (cj_cli); dashboard Settings "Local models" card via `/api/brain` `local_model_op` (cj_gui; add/test/fit run on a background thread so the page never waits for a download or a load) | `brain.py`, `jarvis_gui/runtime.py`, `settings.js` | CONFIRMED (tests for the CJ-only rule); dashboard card UNVERIFIED in a browser |
| No agent, plan, tool or chat path: the writers are called only from `brain.py` (CLI) and `jarvis_gui/runtime.py`; no grant or chat tool names a model op | test `ModelManager.test_no_agent_plan_tool_or_chat_path...` | CONFIRMED |
| Seed: on the first `models_job` that sees digests, the seed models present (qwen3:8b, qwen3:14b, gpt-oss:20b) are listed at their digest then; never re-seeded | `local_models.seed` | CONFIRMED (tests) |
| Bench drivers: `v1122_spam_precision.py` (env `JARVIS_BENCH_MODEL`, `JARVIS_BENCH_NUM_CTX`), `v1121_planner_capture.py` (`--model`, `--num-ctx`), `v1123_model_bench.py` | `30_SCRIPTS` | see Bench |

**Models and bench (D121-A2: CJ asked mid-session for a works check, not a bench; GPU swap pending).** Pulled
qwen3:14b (`bdbd181c33f2`, 9.3 GB) and gpt-oss:20b (`f38aa0c53da5`, 13 GB), CONFIRMED. Results on the RTX 3060
(`70_LOGS/model_bench_20261118/RESULTS.md`, force-added):
- qwen3:8b: 100% GPU up to 32768; first token 62 ms; 60.1 tok/s; first-try plans 14/20; spam 1.00/1.00, 0 real mail;
  send card 5/5. CONFIRMED.
- qwen3:14b (full bench finished before the stop): 100% GPU up to 8192 (12288 = 91%); 78 ms; 35.4 tok/s; plans 20/20;
  spam 1.00/1.00; send card 5/5; works check yes/yes. CONFIRMED.
- gpt-oss:20b (works check only): answers; 25% CPU overflow on the 3060; **fails the PLAN check**: it replies to the
  planning prompt with a native `web_search` tool call and empty text (CONFIRMED by a raw `/api/chat` probe). Not usable
  for Jarvis agents' planning as built; selectable by CJ (informational). Adapting the planner = v1.1.24 work.
- Default NOT changed (D121-A2): qwen3:14b meets the stated rule on the 3060, but CJ defers the choice to a bench on the
  16 GB card. Live stays on qwen3:8b.
- Fixed while checking: the Test button's answer check used 16 tokens (a reasoning model spends them before answering);
  now 512 / 1536 for the plan check.

## Tests
- `40_TESTS/test_v1123.py`: 46 tests (36 for items 1-2, 10 for item 3). On a clean worktree of the v1.1.22 tag commit
  e3ca75b: **43 fail** (23 failures, 31 errors incl. subtests; all 10 item 3 tests fail), 3 pass by design: `OlderDraft.test_an_unknown_id_is_still_bound_by_code` (behaviour kept),
  `SpamFixes.test_2g_low1...`, `test_2g_low2...` (already fixed in v1.1.22). `70_LOGS/v1123_red.txt`. CONFIRMED.
- On the final code: 46/46 OK. Focused set (26 modules, 465 tests, `70_LOGS/v1123_focused3.txt`) OK except the
  searxng service pin (re-pinned after) and two keep_alive expectations (updated, 2a); re-runs OK. CONFIRMED.
- **Old tests changed on purpose (D121 policy flips)**, each keeps its safety intent:
  - `test_engine_claude`: runner gets the auth check first; argv is `claude_cli.ARGV`; shipped claude enabled with
    config cap 0 and no program path (nothing can start); a disabled entry still refuses; one attempt, no retry (2 calls
    = auth + model).
  - `test_engine_wrapper.ClaudeLane`: callers state `origin`/`mail_tainted`; CJ sets the cap; a cap of 0 still refuses
    before any start.
  - `test_brain`: Claude cap default 0 (was 20); non-CJ actor refused; "Claude's daily limit is 0".
  - `test_engine_config`, `test_local_lane`: `MAX_CHAIN` 6; chains end `claude, codex`; every non-local cap is 0.
  - `test_step2_gates`: the one model-CLI spawn site is `subscription_lanes.py` (moved from `claude_cli.py`).
  - `test_outbound_inventory` + `10_DOCS/OUTBOUND_INVENTORY.md`: `codex_cli.py`, `subscription_lanes.py` listed.
  - `test_gui_runtime`: the graph has `provider:codex`.
  - `test_a109_local_ai` (2 tests): the default request has no `keep_alive` (was "30m"; item 2a).
  - `test_v1122_r2.Fix1DraftBinding...update...`, `test_v1122_d118_send...discard`: naming the older draft is now refused
    (audit LOW 4); the older draft is still unchanged.
- **Full suite**: see "Qualification" below.

## Qualification
- **Full run 1** (clean clone of c6a77b1, Normal priority): Ran 2375, **FAILED (failures=4, skipped=17)**, exit 1
  (`70_LOGS/v1123_full_clean_run1_c6a77b1.txt`, SHA-256 CAA400E1F94FFB4AE46B92A8A7EA9FA3A8A59B6F61FA426DF1D81E7324A361A1). Findings:
  1. REAL regression, fixed in 6dd3392: with local AI off, chat said "The AI's daily limit is used up" instead of
     "AI is switched off" (`test_sphere_chat`): the shipped lanes (cap 0) were refused as `refused_cap`. A lane whose
     CJ cap is 0 is now skipped as `refused_disabled` (off).
  2. `test_profiles` (and `test_a106_release_names...staging_named_copy`, which runs it in a copy): asserted no
     non-local provider is enabled; updated to the D121 contract (lanes enabled with cap 0; no profile sets a cap).
  3. `test_engine_keys.test_sensitive_prompt_has_no_length_or_hash`: an old-contract Claude call (no taint/origin/cap);
     updated; its check (no prompt length or hash logged) is unchanged.
  Each failed test re-run alone 3/3 OK after the fix and the re-pin (CJ's rule), then the Full suite once.
- **Full run 2** (clean clone of **6dd3392**, Normal priority, ProgramFiles set): **Ran 2375 tests in 1509.739s, OK
  (skipped=17), EXIT CODE 0** (`70_LOGS/v1123_full_clean.txt`, SHA-256 6C522EE58D329E3902BC6558E08B969D47ABB188BA999F9A3D43E478C672C117). Live health poll during the run:
  51/51 healthz 200, heartbeat age max 15.2 s (`70_LOGS/v1123_full_clean_healthz_poll.txt`). CONFIRMED.

## Audit
Codex CLI, launched once by the builder with its sandbox ON (`codex exec --sandbox workspace-write`; log
`70_LOGS/v1123_codex_cli_try.txt`): `60_AUDIT/AUDIT_20261118_v1123.md`, **READY**, audited HEAD 1aac7f5. One LOW
NON-BLOCKING: a changed local-model digest is honoured until the next `models_job` snapshot (Codex: refresh before a call
or state the interval) -> v1.1.24 list. Codex could not write the main checkout's `.git`, so it committed (c084917) and
pushed from a clean clone under 70_LOGS; the main checkout's untracked copy was byte-identical (same blob) and was
replaced by the fast-forward. `jarvis_release.audit_facts` = ('READY', '1aac7f51722660e312a98134fde219fc364253dc').
CONFIRMED.

## Release docs (v1.1.23, rollback target v1.1.22)
Derived by `70_LOGS/v1123_release_docs.py` from the v1.1.22 docs at the audited pre-install commit b43643b, pins only,
then corrected by hand: `RELEASE_v1123_INSTALL_RUNBOOK.md` (with a new step 11b: v1.1.23 live checks),
`RELEASE_v1123_STEP10.ps1`, `RECOVERY_TOOLS_PREFLIGHT_v1123.ps1`, `RECOVERY_PLAYBOOK_P10_ROLLBACK_v1123.md`,
`RECOVERY_PLAYBOOK_P11_FAILED_APPLY_v1123.md`, `BACKUP_TESTRESTORE_v1123_AUTO.ps1` (+ `_SELFTEST`), `RELEASES.md`.
Pins: code 6dd3392; trees 20_SRC `748fb14bf89f18bbd03c74dab1f2c58864e3d4bf`, 30_SCRIPTS
`92046d7cd3fa04bd289e03c5c01e210a4bc9f392`; preflight blob `59bf8b19d65e9119a1e0ead438977884734195f2` (= STEP10
`$preBlob`); install after the GPU swap: step 8b records `nvidia-smi` + `ollama list`, step 11b row 8 re-checks fit; rollback target v1.1.22 / e3ca75b / manifest `5B8C637E...4E2D` (`$targetMan`, from
`70_LOGS/v1122_identity.txt`); tag object a1ecdd1f; matched backup regex `pre-v1\.1\.23`. Tool blobs (release tool,
installer, deploy lib, rollback, manager-recovery, clear-caches, post-checks, psutil pyd) and `db.py` unchanged since
v1.1.22 (the generator stops if any differ). All four PowerShell files parse (0 errors). Not executed: STEP10 10a and
the preflight Clone/Check are install-session steps. Two pins the token mapping could not reach were fixed by hand
(`$targetMan`, the escaped backup regex); the auditor should re-check every pin.

## How to run and test
- `cd 40_TESTS; python -B -m unittest test_v1123` (set the ProgramFiles variables first for the suite).
- `python -B 30_SCRIPTS\v1123_lane_smoke.py <claude.exe> <codex.exe>`: one real call per lane (uses CJ's subscription).
- `python -B 30_SCRIPTS\v1123_search_probe.py default "<engine list>"`: the built-in SearXNG probe (loopback GETs).
- `jarvis brain show | claude-cap N | codex-cap N | lane-exe claude|codex --path <full path>` (CJ only).

## Known issues and limitations
- The lanes serve nothing until CJ sets a cap AND a program path (`lane-exe`); the shipped config has no path.
- A long agent prompt is classified with the query-privacy tiers, which were built for short queries: many AI-authored
  agent prompts may read as CONFIRM and fall back to local (safe direction; HYPOTHESIS on how often).
- The chat lane decides "CJ-typed" for the whole transcript (CJ's text plus Jarvis's replies) until web text enters;
  a builder reading of D100r1, CJ to confirm.
- After a lane is considered, the API-key Groq runtime provider is also skipped (it is an API-key provider), even
  though it is free-tier; only the static free providers and local remain as fallback after a lane.
- The `--tools ""` empty argument and the job object are CONFIRMED on this PC only (Windows 11, claude 2.1.327,
  codex-cli 0.169.0); a CLI update can change flags: the auth probe and tripwire fail closed, and the post-install
  smoke call re-checks.
- The built-in SearXNG still enables bing for anyone using its own web page; only Research Desk's request leaves it out.
- WATCH LIST 8 (dashboard hang) and WATCH LIST items unchanged.
