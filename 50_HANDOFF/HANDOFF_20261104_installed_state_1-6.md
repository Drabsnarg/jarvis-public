# Handoff: roadmap 1-6 installed-state read — 2026-11-04

Builder: Claude Code (Opus). Read-only run, authorized by CJ, per `10_DOCS/INSTALLED_STATE_CHECKS_1-6.md`.

**Result: no STOP row. All 11 pass-or-stop rows passed.** The installed PC is on v1.1.6 as expected, and its manifest hash matches the value computed from git. This confirms the state at the moment of the read only.

## What changed and why

Nothing on the installed PC changed. The repository changes record the results:

| File | Change |
|---|---|
| `10_DOCS/RECOVERY_PLAYBOOK_P03_ROLLBACK_v116.md` | Section 2 UNVERIFIED rows filled in, K17 row and approval-record row updated. Still DRAFT. |
| `10_DOCS/INSTALLED_STATE_CHECKS_1-6.md` | Status line only: it said NOT RUN, which is no longer true. |
| `RESUME.md` | Status block updated, as the end-of-session rule requires. |
| `50_HANDOFF/HANDOFF_20261104_installed_state_1-6.md` | New |

## CJ's precondition: import side effects

**CONFIRMED before running, so the `core` import stayed.** Importing `jarvis_engine.core` and `jarvis_engine.registry` from `C:\Jarvis\current\20_SRC` opens no DB, starts no thread, makes no network call and sets up no logging.

- The installed source was parsed without being run. The import closure is 40 modules, and all of them were checked.
- Every call that runs at import time is setup only: `re.compile`, dataclass and field setup, path string building, `frozenset`, `set`, `dict`, `getattr`, `ctypes.c_void_p`, one `threading.Lock` object (not a thread), and three `db.py` helpers that only build SQL text.
- `logging` is not imported at module level anywhere in the closure. `kernel32` is loaded only inside a function (`jobobject.py:64`).
- `socket`, `ssl`, `urllib` and `sqlite3` are imported but not used at import time.
- `jarvis_release.py` from T: has constants and regexes only at module level.
- `registry.verify` only hashes files.
- Installed `core.py`, `registry.py`, `db.py` and `__init__.py` are byte-identical to the `v1.1.6` tag.

## How it was run

The script was extracted unchanged from the doc to `70_LOGS\installed_state_1-6.py`, then run with exactly the documented command. It ran from 2026-11-04T09:00:03 to 09:00:09 and exited 0.

| File in `70_LOGS` (gitignored, stays on this PC) | SHA-256 |
|---|---|
| `installed_state_1-6.py` | `024a4a7ac2c0ab0bfd9296679735ee8a61711f23fbd5541cc926dd7657cffcef` |
| `installed_state_1-6.txt` | `1b88b5f0b26cbec2da3d260c6350a719029d02b612969008cd13dd07e9a6a857` |
| `installed_state_1-6_import_review.txt` | `0b253812bc79e932353f9ffed5a404b57deecfe2332e0b73a0eb69bcccc6ad6a` |

After the run, no `.pyc` newer than the run existed under `C:\Jarvis\current\20_SRC`, and `git status` showed no change.

## Full results

### Pass-or-stop rows

| # | Check | Result | Outcome |
|---|---|---|---|
| 1 | Current release | `v1.1.6` | PASS |
| 2 | Release identity | tag `v1.1.6`, commit `4e1a2d78e8c6036f81fb8ac24373e1ca76f34cf5`, audited `f7c96bd8a555ead28238f2b2aa0e7fe6aef01325`, tests 1443 | PASS |
| 3 | Installed manifest | no problems | PASS |
| 4 | Manifest hash | `3dbaff735ab27056523f779504934e849464afa8e6c1f83d23428f3b4f413e0f` | PASS, exact match |
| 5 | Service pins | 7 of 7 true: acceptance-fixture, aitools-watcher, dashboard, prospecting-manager, research-agent, sample-maker, site-finder | PASS |
| 6 | Schema version | 22 | PASS |
| 7 | DB integrity | `ok` | PASS |
| 8 | Running version | `release=v1.1.6`, core started 2026-11-02T04:58:55.933+00:00 | PASS |
| 9 | Engine task | `\JarvisEngine`, Running | PASS |
| 10 | Local health | 200 | PASS |
| 11 | Restore marker | not present | PASS |

### RECORD rows

| # | Check | Value |
|---|---|---|
| 12 | Rollback target today | `v1.1.5`, as expected. After v1.1.7 installs it must be `v1.1.6`. |
| 13 | Retained v1.1.5 manifest | no problems |
| 14 | Local switch | `on` |
| 15 | Brain settings | See below |
| 16 | Providers and lanes | See below |
| 17 | Ollama models | One model: `qwen3:8b`, digest `500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41` |

**Row 15, brain settings:**

| Key | Value |
|---|---|
| `brain:mode` | `auto` |
| `brain:mode:agents` | `local` |
| `brain:mode:agents_public` | `local` |
| `brain:mode:chat` | `local` |
| `brain:mode:general` | `local` |
| `brain:mode:prospecting` | `local` |
| `brain:mode:research` | `local` |
| `brain:local_model` | `qwen3:8b` |
| `brain:routine_model` | `qwen3:8b` |
| `brain:models` | `{"ok": true, "models": ["qwen3:8b"], "why": "", "at": "2026-11-04T13:59:49+00:00"}` |
| `brain:claude_cap` | not stored, so the config's value applies |
| `brain:keep_alive` | not stored, so the default applies |

**Row 16, providers:**

| Provider | Kind | Model | Enabled | Cap per day |
|---|---|---|---|---|
| ollama | local | `llama3.1:8b` | true | 0 |
| claude | claude | `claude-cli-subscription` | false | 20 |
| groq | free_cloud | `llama-3.1-8b-instant` | false | 0 |
| cerebras | free_cloud | `llama3.1-8b` | false | 0 |
| openrouter | free_cloud | `meta-llama/llama-3.1-8b-instruct:free` | false | 0 |

**Row 16, lanes:**

| Lane | Data class | Enabled | Chain | Cap per day |
|---|---|---|---|---|
| agents | sensitive | true | ollama, claude | 0 |
| agents_public | public | true | ollama, groq, cerebras, openrouter, claude | 0 |
| chat | sensitive | true | ollama, claude | 0 |
| general | sensitive | false | ollama, claude | 0 |
| prospecting | public | false | groq, cerebras, openrouter, ollama, claude | 0 |
| research | public | false | ollama, groq, cerebras, openrouter, claude | 0 |

## What the RECORD values mean

- **The local AI is on, using `qwen3:8b`.** That is the model D71 and D86 name, reached through CJ's stored choice rather than the config. This settles the "local model is on" question in item 1-6 and D80(a).
- **The config still names `llama3.1:8b`, which is not installed.** It is unused while `brain:local_model` is set. If that stored choice were cleared, the lane would ask for a model Ollama does not have. CONFIRMED mismatch; D86 already plans the replacement of that config line. Not a v1.1.7 issue: v1.1.7 does not change it.
- **No cloud provider can serve a call through the wrapper.** `wrapper.py:193` skips any provider with `enabled` false, whatever the mode, and all six lanes are also in `local` mode. CONFIRMED by reading that path. Other routes off the machine were not traced. The global `auto` mode does not matter while every lane has its own `local` mode.
- **K17-A and K17-B stay open in the code**, but they are not reachable through the wrapper with these settings. F-1 and F-2 are not a v1.1.7 gate.
- **The core has been running since 2026-11-02.** That matches a stable install. It also means v1.1.6's unbounded `recorded` list has been growing for that long. No memory figure was read.
- **`qwen3:8b` digest.** This is the first recorded baseline. It is the digest Ollama reports in `/api/tags`, and nothing here verified the model's files against it. The repository pinned no earlier value to compare.

## CONFIRMED vs UNVERIFIED

**CONFIRMED:** everything in the results tables, at the moment of the read; the import-safety review; no bytecode written; the wrapper reading above.

**UNVERIFIED:**

- That the database's `-shm` file was untouched. SQLite may map it with `mode=ro`, as the doc says.
- Rollback itself (K11, roadmap 1-2).
- That any backup can be restored, and that the recovery key is available (step 7).
- Private access and Serve state, which were outside this read.
- Whether the state stays this way. Section 4 of P-03 and step 7 re-check it.

## Known issues and limits

- The script only reports. Checks were compared with the table by reading the output.
- One limit of the row 16 reading: config values come from the installed release's shipped `default_config.json`, which the manifest check covers.

## Remaining steps

Step 1 is done. Next is step 2 of the governing sequence in `10_DOCS/RELEASE_PLAN_20261102_maintenance.md`: CJ decides playbook section 1, a different-model review follows, and CJ signs.

**Next single action:** CJ decides the four points in section 1 of `10_DOCS/RECOVERY_PLAYBOOK_P03_ROLLBACK_v116.md`.
