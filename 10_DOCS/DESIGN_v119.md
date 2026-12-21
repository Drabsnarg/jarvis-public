# Design: v1.1.9, items 5 to 8, and M1 (moved to v1.1.11)

**Design only. Nothing here is built or authorized. D66 stays. Building starts only on CJ's explicit go, naming the items.**

Written 2026-11-06 by Claude Code (builder), under CJ's decision 4 of 2026-11-06. No code changed to write it. Every code anchor below was read at the v1.1.8 build, so line numbers are as of that commit and will drift.

"v1.1.9" is a working name for the candidate after v1.1.8. It assumes v1.1.8 is installed, or CJ has ruled it abandoned.

**Sources, later overriding earlier:** Session B sections 2.9 and 8 Phase F; Session C sections 7 and 8; addendum 1 RC-02 and ruling 1; addendum 2 sections 1 and 2; CJ's sign-off on RB-16; `10_DOCS/NEXT_CANDIDATE_PLAN_v118.md` items 5 to 8. Where this file proposes a value the plans leave open, it says PROPOSED. CJ decides.

## 1. What this release is

| # | Item | Plan name | Schema | Adds capability? |
|---|---|---|---|---|
| 5 | Per-file read log | F-3 (K16) | Migration 23 | No. Audit only. |
| 6 | Two-way delegation provenance | F-1 (K17-B) | Migration 24 | No. Narrows. |
| 7 | `aitools_content` taint | F-2 (K17-A, D77) | None beyond 24 | No. Narrows. |
| 8 | Resident brain | F-6 (D86) | Migration 25, PROPOSED | **Yes.** New native code, a new launcher form, a new start-up path. |

F-1 and F-2 together are hard gates before any free-cloud or Claude enablement for any agent (Session C line 357). Neither enables anything.

### 1.1 M1, the browser page that does not finish loading (moved to v1.1.11)

**D90 (CJ, 2026-11-06 20:26 EST):** M1 must not block installs until it is fixed in v1.1.11. CJ moved its target from v1.1.9 to v1.1.11, and v1.1.9 keeps items 5 to 8. D90 is scoped to M1 only. The six tests M1 has hit (`M1_TESTS` in `40_TESTS/browser_support.py`) get a bounded retry: up to 3 attempts, only when an attempt ends in M1's own signature, an Edge timeout or scripts the server never answered. A test passes only if one whole attempt passes every assertion. A failure on a page that loaded fails at once. No assertion is removed or loosened. Every retry is logged, with its diagnostics. **D90 expires when v1.1.11's M1 fix ships: remove the retries then,** with `m1_retry`, `M1Stall`, `M1_TESTS` and their tests. The text below stands as the investigation plan, for v1.1.11.

**CJ's ruling, 2026-11-06 16:28 EST:** M1 is reopened as a confirmed finding under the standing rule, and it is v1.1.9's item #1. It does not block v1.1.8 if v1.1.8's full run is clean. This item is investigation first: no fix is designed here, because the cause is not known.

**What the diagnostics captured, CONFIRMED.** Full run at `ea7fc56`, `70_LOGS/v118_confirm2_suite.txt`. Files and hashes: `50_HANDOFF/HANDOFF_20261106_v118_confirm_fixes.md` section 5.

| Test | Edge | Server's view | Console |
|---|---|---|---|
| `test_everything_expanded` | Exit 0 after 2.75 s, 51,095-byte DOM | `/shell.js` in the DOM, never answered | `sphere.js:132`: `Cannot read properties of undefined (reading 'get')` |
| `test_hover_and_keyboard_reveal_labels` | Exit 0 after 1.94 s, 31,868-byte DOM | Ten scripts never answered, `/controls.js` to `/sphere.js` | No page error line |
| Private browser, monitor, worker tests | Exit 1, timed out at about 181 s, empty DOM | Not recorded by these tests | None |

All five passed alone, 3 of 3, then once more under `/min`. `test_everything_expanded` has now failed in two full runs. The next full run, at `62a774d`, hung the same monitor and worker tests at the 180-second bound and had no early-exit failure. Those two have now failed in two full runs as well. That run kept net logs for both hangs, cut off where Edge was ended: `70_LOGS/v118_confirm2_suite_diag`.

**Two shapes, which may have different causes.** The first two end early with scripts missing, the signature in the older logs. The last three hang to the bound with nothing dumped. HYPOTHESIS: the `sphere.js:132` error follows from `/shell.js` not loading, because `api` is undefined at that line.

**What "pre-existing" rests on.** CONFIRMED: `git diff v1.1.7 HEAD -- 20_SRC/jarvis_gui` changes only `README.md`. The early-exit signature is in logs older than v1.1.8's harness. **Not established:** the browser test files and `browser_support.py` did change in v1.1.8, which now starts Edge suspended inside a Job Object. So the three hangs could be new, or caused by the harness. Nobody has seen M1 on the installed v1.1.7.

**What CJ's A/B of 2026-11-06 added, CONFIRMED.** Launch (v1.1.7 pipes or the v1.1.8 Job Object runner) by priority (Normal or BelowNormal), the four browser modules together, five runs per cell: 20 of 20 clean across 340 Edge launches, and the medians match to within 0.02 s. So no cell reproduced the failure, and the experiment could not separate the factors inside a full run. The next full run at `a938d64` was clean too. Tables: `50_HANDOFF/HANDOFF_20261106_v118_gate_ab.md`.

**The hangs are a stalled server request, CONFIRMED from run 4's net logs.** Edge loaded the page and sent about 90 requests, then waited on one: `GET /api/runtime` for 65.9 s and `GET /api/workers/detail?node=site-finder` for 147.5 s, against medians of 0.004 s and 0.031 s. The stall is in the Python fixture server. Why is unknown. HYPOTHESIS: per-request DB opening (WAL switch, `integrity_check`, `BEGIN IMMEDIATE`, 30 s busy waits), though no DB phase reached 1 s in the A/B; or something left running by earlier tests, because the server shares the test process. Also HYPOTHESIS: `/api/workspaces`, the only request over 1 s in the A/B, is the lead for CJ's one-minute load.

**To investigate, in this order:**

0. Run a full suite with the A/B's timing probe (`70_LOGS/v118_m1_ab_probe.py.txt`) in a disposable clone, repeated until a stall is caught. It names the layer that stalls.

1. Read the captures. Does a script fail to load because the browser never sent the request, or sent it and the fixture server never accepted it? A net log settles this. The ten-script case suggests a page ended early, which is HYPOTHESIS.
2. Done for the four browser modules alone, which did not reproduce it. Still open inside a full run: whether the hangs come from the harness, and what earlier tests they need to run after. Include `test_p08_gate_module_path.py`, whose addition coincided with the hangs, though a clean run later included it.
3. CJ's observation: the sphere often takes about a minute to load. CJ-reported, not measured by the builder. Time it on the installed app with a browser's network timing, then say whether it shares a cause with M1.
4. **HYPOTHESIS: BelowNormal priority under CJ's normal desktop load contributes.** The failing run was at BelowNormal, but so were the runs where the same tests passed, so priority alone does not explain it. The A/B found no effect in five runs per cell, where nothing failed at all. Python stays at BelowNormal while Edge raises some of its own processes, so the server is the lowest-priority party. Settling test: repeat in full runs at BelowNormal and at Normal, at least 30 runs each, and compare the failure counts. Use no stress workload. Earlier load and accept-stall trials did not reproduce M1, so load alone is not assumed.

**Done means:** the cause is named with a reproduction, or the item goes back to CJ with what was ruled out. No test assertion is weakened to reach it.

**Follow-up for v1.1.11, with M1: the dashboard stall (CJ, accepted 2026-11-06 21:47 EST).** A failed dashboard should recover automatically, or alert clearly, once the stall clears. On 2026-11-06 a long engine stall used up the dashboard's restart budget and left it marked failed from 12:49 EST until CJ resumed it at about 21:47 EST. The stall coincided with the builder's M1 load test: timing CONFIRMED, causation HYPOTHESIS. v1.1.8 does not change this. Evidence: the 12:28 to 12:49 EST timeline in `70_LOGS/v118_dash_read.txt` and `70_LOGS/v118_dash_read2.txt`. Also to explain, both UNEXPLAINED: the 7 degraded checks up to 16:43 EST, and the `private_listener` row marked `invalid` at startup on 2026-11-06 07:42 EST.

## 2. Two constraints that shape every item

Both were found by reading `db.py` for this design, and neither is in the plans.

**2.1 Expand-only forbids new values in the checked columns.** These columns carry a `CHECK (... IN ...)` list, on tables with append-only triggers:

| Column | Where | Adding a value needs |
|---|---|---|
| `data_class` on the AI call log | `db.py:88` | A full table rebuild, like migrations 12 and 16 |
| `outcome` on the AI call log | `db.py:94` | The same |
| `action_log.kind` | `ACTION_KINDS`, `db.py:34` | The same, like migration 6 |

A rebuild of an append-only table is not expand-only. So this design adds **no new class, no new outcome and no new action kind.**

- A taint refusal uses the existing outcome `refused_class`. That is what F-2's acceptance asks for, and F1-T1 allows it.
- `Tagged.data_class` stays `public` or `sensitive`. Taints travel in a separate field (section 4).
- Structured evidence goes in new tables, not in `action_log`.

**2.2 Expand-only protects the data, not the downgrade.** `migrate` refuses any database newer than the engine (`db.py:439-440`), however harmless the addition. An older engine therefore cannot open a v1.1.9 database at all. Section 8 follows from this.

## 3. Item 5: F-3, the per-file read log

**Problem (K16, CONFIRMED by reading).** The tool log records agent, tool and reason only (`grants.py:234-238`). `agent_tool_use` has no path column (`db.py:324`). The path survives only in the run transcript, which is not an audit record.

**Migration 23, expand-only.**

```sql
CREATE TABLE read_event (
  id INTEGER PRIMARY KEY, ts TEXT NOT NULL, tool_use_id INTEGER NOT NULL REFERENCES agent_tool_use(id),
  agent TEXT NOT NULL, task_id INTEGER, grant_id INTEGER, project_id TEXT,
  action TEXT NOT NULL CHECK (action IN ('read', 'list')),
  path TEXT NOT NULL, volume TEXT, file_dev TEXT, file_ino TEXT, size INTEGER, content_sha256 TEXT,
  outcome TEXT NOT NULL CHECK (outcome IN ('ok', 'refused', 'too_large_to_hash')),
  code TEXT NOT NULL DEFAULT '', bytes_returned INTEGER, entries INTEGER, taint TEXT NOT NULL DEFAULT '[]'
);
```

Then `_append_only('read_event')` and an index on `(agent, ts)`. This follows the `ReadEvent` contract in Session B section 2.9. `tool_use_id` is the link the plans imply and do not name: one read gives one `agent_tool_use` row and one `read_event` row.

**Writing.** `grants.use` already writes `agent_tool_use` in `done()`. A read needs its event in the **same transaction**, so `done()` gains an optional `read_event` argument. `read_folders` fills a small record on `ctx`, and `done()` writes both rows.

**Hashing.** The plan left a size limit for design. PROPOSED: hash what was actually read, and only that. `project_guard.MAX_FILE_BYTES` is 512 KB, and a read above the limit is already refused, so no extra bound is needed on that path. For the non-AITOOLS read path, the same limit applies. A read that is refused as too large logs `too_large_to_hash`, with the size and no hash.

**Refusals.** Every refusal after the path is known logs a row with the sanitized requested path. A path that fails `bad_path` logs the first 400 characters with control characters removed.

**Never logged:** content, including a preview or an excerpt.

**Retention.** Protected audit evidence (ADR-084). `read_event` is append-only by trigger, and nothing in the release prunes it. Growth is one row per read.

**Tests.** The plan's acceptance: every read and every refusal in fixture tests gives exactly one row, with path and hash matching a measurement made outside the code, and no content. Also:

| Test | PASS |
|---|---|
| Migration from a populated schema-22 fixture | Every old row kept, `read_event` empty and usable, `schema_version` 23 |
| Failed `read_event` insert | The tool call fails and neither row is kept (same transaction) |
| Update or delete on `read_event` | Refused by the trigger |
| A sentinel string inside a read file | Absent from every column of `read_event` |
| `list` action | Folder and entry count logged, one row |

**Acceptance also needs** a check that A7's per-file logging claim can now be made.

## 4. Item 6: F-1, two-way delegation provenance

**Problem (K17-B, OPEN, MEDIUM, CONFIRMED by reading).** `delegate` queues plain text (`agent_management.py:156-181`). The child is tagged only with the parent's **declared** class (`agent_work.py:100`, `agents.py:711`), not with what the parent run actually read. Coming back, `job_result` tags the parent with the child's declared class (`agent_tools.py:309-311`). Content can lose its marking in either direction.

**The provenance set P.** `{classes, taints, source_projects, version}`, as Session C section 7 defines it.

```python
@dataclass(frozen=True)
class Provenance:
    classes: frozenset       # subset of {"public", "sensitive"}
    taints: frozenset        # subset of {"aitools_content", "unknown_provenance"}
    source_projects: frozenset
    version: int = 1
    def union(self, other): ...      # the only way to combine; it never shrinks
    def to_json(self): ...           # sorted, canonical
    @staticmethod
    def from_json(raw): ...          # None or anything unreadable -> {"unknown_provenance"}
```

New module `provenance.py`. It holds no I/O, so it can be tested alone. **Unreadable means `unknown_provenance`, never empty and never `sensitive`.**

**Migration 24, expand-only.**

```sql
ALTER TABLE agent_delegation ADD COLUMN provenance TEXT;
ALTER TABLE agent_job_checkpoint ADD COLUMN provenance TEXT;
CREATE TABLE task_provenance (
  task_id INTEGER PRIMARY KEY REFERENCES agent_task(id), ts TEXT NOT NULL, provenance TEXT NOT NULL
);
```

Then `_append_only('task_provenance')`. A NULL `provenance` on an old row loads as `unknown_provenance`, which is change 6.

**The six changes.**

| # | Change | Where |
|---|---|---|
| 1 | `delegate` stores the parent run's current P in `agent_delegation` | `agent_management.py:156-181`. `delegate` needs the run's P, so `agent_tools` passes `ctx.provenance`. |
| 2 | The child starts with that P plus the parent's declared class | `agent_work.py:93-100`, `agents.py:701-711` |
| 3 | Each finished run saves its P in `task_provenance` | `agents.py`, where the task ends, in the same transaction as the state change |
| 4 | `job_result` adds the child's saved P, unioned with its declared class | `agent_tools.py:309-313` |
| 5 | Checkpoints save P | `job_checkpoint.put/load` |
| 6 | Legacy rows load as `unknown_provenance` | `Provenance.from_json` |

`ctx.tagged` stays, and P sits alongside it. Removing `tagged` would be a wider change than a fix needs.

**Effect on running work at upgrade.** A task resumed from a checkpoint written by v1.1.8 has no P, so it becomes `unknown_provenance`: local only, no free cloud, no Claude, no non-exact fetch. That is the intended fail-closed result. On this PC today every lane is local, so nothing visible changes (1-6 read, 2026-11-04; UNVERIFIED after that date).

**Tests.** F1-T1 to F1-T6 exactly as Session C section 7 gives them. F1-T7 waits for Phase 5-D. Added here:

| Test | PASS |
|---|---|
| Migration from schema 22 with delegations and checkpoints present | Rows kept, NULL `provenance`, load as `unknown_provenance` |
| `Provenance.union` property test over random sets | Never smaller than either side |
| A corrupted `provenance` value | Loads as `unknown_provenance`, not an error and not empty |

## 5. Item 7: F-2, the `aitools_content` taint

**Problem (K17-A, D77).** A Claude call carrying AITOOLS content counts as off-machine, so that content must stay local unless the project holds project-scoped authority. `read_folders` tags reads `sensitive` only (`agent_tools.py:112`), and `ALLOWED_KINDS["sensitive"]` includes Claude (`lanes.py:20`).

**Change.**

- `read_folders`: when `_aitools` returns a path on the AITOOLS volume, add `aitools_content` and the project ID to P (`agent_tools.py:112-115`).
- `lanes.Tagged` gains a `taints` field, default empty. Its `data_class` is unchanged (section 2.1).
- New `lanes.allowed_for(kind, cls, taints, source_projects)`, used by `wrapper.call` at the `lanes.allowed` site (`wrapper.py:166`). If `aitools_content` or `unknown_provenance` is present, the allowed kinds are `{local}`. No project holds D77 authority yet, so this phase has no exception path.
- `brain.apply` takes the same check through its `allowed` argument (`wrapper.py`, `brain.py:335-345`).
- The refusal is the existing outcome `refused_class`.
- `fetch_public_url`: its gate (`agent_tools.py:253`) already refuses a non-exact URL unless the job and tags are all `public`. Add: any taint also refuses a non-exact URL. An exact URL in the grant stays allowed, which F1-T2 requires.

**Tests.** Session C's F-2 acceptance. Claude enabled on a fake runner and an agent that read AITOOLS content: zero Claude attempts, refusal `refused_class`. A non-AITOOLS sensitive read still allows Claude, so D8 is otherwise unchanged.

## 6. Item 8: F-6, the resident brain

**One work package: autoload, bounded reply check, no fallback and the honest unavailable state. No "F-6a only" completion claim may be made** (addendum 1 ruling 1). The full binding object and the evaluation gate stay in Phase 2.

**Blocked until both are done, and neither can be done by the builder alone:**

1. An authorized read of the items the plans left to the 1-6 read: the Ollama executable path and version, whether a tray or autostart instance already runs, `GET /api/version`, and that the file carries CJ's reported subject. If `ollama.exe` were not signed, D86 could never reach ready.
2. CJ confirms the bound digest. Interim value from the 1-6 read: `500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41`, which is what Ollama reports. The model files were not verified against it.

### 6.1 Start-up sequence

Session C section 8.1 as amended, in the core, after the DB opens and before Chat accepts questions. It runs on its own worker, so a slow Ollama never holds the tick.

| Step | Does | Fails with |
|---|---|---|
| 1 Rule | CJ-written `resident:autostart=off` wins. Global pause or kill blocks. | `autostart_off_by_cj`, `paused` |
| 2 Switch | If off, write `local:switch=on` through a dedicated writer that accepts only `rule='D86'`. `local.switch` stays CJ-only (`local.py:20-28`). Logged as the existing `setting local` row with `actor=core`. | |
| 3 Service | Listener present: find the owner, require the pinned path, run section 6.3 on that image, re-read the owner. No listener: run section 6.3, then start through section 6.2. | `port_owner_unknown`, the section 6.3 codes, `ollama_start_failed`, `ollama_unreachable` |
| 4 Model | `GET /api/tags` lists exactly `qwen3:8b`. JARVIS never pulls a model. | `model_missing` |
| 5 Digest | The live digest equals the bound digest | `digest_mismatch` |
| 6 Warm | Load with `keep_alive` | `warm_failed` |
| 7 Reply | One fixed probe through the real `wrapper.call` Chat path, small `max_tokens`, a deadline. Non-empty means ready. Never written to Chat history. | `probe_failed` |
| 8 Ready | Chat accepts questions. Steps 3 to 5 repeat every 5 minutes and after any provider error. | |

### 6.2 The fourth fixed launcher form

`launcher.start_ollama()`: `[pinned_exe, "serve"]` only, minimal environment plus `OLLAMA_HOST=127.0.0.1:11434`, no shell, no PATH lookup, its own Job Object created suspended with KILL_ON_JOB_CLOSE, following `launcher.run_tool` (`launcher.py:115-151`). If JARVIS exits, the Ollama it started exits. An external instance it did not start is left alone.

### 6.3 Publisher signature contract

Addendum 2 section 1 is the contract, and this design does not restate its refusal tables. In short:

- New module `authenticode.py`, `WinVerifyTrust` through ctypes. **One handle** for the lock, the hash, both checks and the launch.
- `ok` and `offline_warn` proceed. Everything else refuses with no spawn and zero requests.
- **No approved binary hash is pinned, and CJ never re-pins one.**
- The publisher record is in a new `ollama` section of `registry.json`, with the exact full subject DN from addendum 2 section 2 and `policy_version` 1. `registry.py:54` rejects unknown top-level keys, so `_TOP_KEYS` and the registry format change. `repin_services.py` must leave the new section alone: only `sha256` values under `services` move.

### 6.4 Exact-file offline cache

Addendum 2 section 8.5.1 is the contract.

- Key: raw file SHA-256, size, full subject DN, `verification_policy_id`, all exact.
- HMAC-SHA-256 over the whole file, with a random key held as a DPAPI CurrentUser blob. **DPAPI use is new to this repo.**
- One file in a new `ollama_verification` folder under the data root, replaced atomically, outside `backup_state.ROOTS` so a restore cannot bring back a removed entry. Bounded at 32 entries (PROPOSED, HYPOTHESIS in the addendum). Entries do not expire.
- It is a cache identity, not an approved hash.

### 6.5 No fallback, and the honest unavailable state

- Chat uses only the resident. `brain.apply`'s `auto` branch (`brain.py:341-342`) is not used for lane `chat`, in any mode. The change is at `chat.py:443` and `wrapper.py:170-175`.
- Unavailable: *"My resident model (qwen3:8b) isn't available: <plain reason>. I won't use another model."* with **Retry now**.
- Reason codes: Session C section 8.2, with `ollama_binary_changed` removed and the RC-02 and addendum 2 codes added.
- Specialist lanes still follow D38 (RB-12).

### 6.6 Schema and config

**PROPOSED migration 25, expand-only.** The plan said "check when designing". The answer is yes, because of section 2.1: `ollama_identity` has about a dozen fields, and `action_log` cannot hold them.

```sql
CREATE TABLE resident_event (
  id INTEGER PRIMARY KEY, ts TEXT NOT NULL,
  event TEXT NOT NULL CHECK (event IN ('ollama_identity', 'ollama_updated', 'resident_ready', 'resident_unavailable',
                                       'ollama_revocation_unverified', 'ollama_cache_reset', 'ollama_cache_write_failed')),
  detail TEXT NOT NULL DEFAULT '{}'
);
```

Then `_append_only('resident_event')`. `detail` is canonical JSON and holds no prompt or reply text. The current state ("Chat ready or why not") lives in an `engine_state` row, which needs no schema.

`default_config.json:12` changes from the `llama3.1:8b` placeholder to `qwen3:8b`, with its note citing D86. That is a shipped-default change, delivered only through ADR-114.

### 6.7 Tests

RB-01 to RB-06, RB-08 to RB-12; RB-07a to RB-07e, RB-07c-DN and its control arm, through both launch and listener paths; RB-13 to RB-15; RB-16a to RB-16s; T-B1 (= RB-08) and T-B5 (= RB-12). T-B2 to T-B4 and the evaluation gate belong to Phase 2.

**Refusal rule, as CJ's sign-off rules it:** for RB-16o, start-up, version and tag checks may run before refusal, with zero chat or generate requests. Every other refusal case keeps zero spawn and zero requests.

Fixtures are real binaries, and no test certificate is added to any trust store (addendum 1 line 194). A separately authorized installed-state check plus a bounded real Chat acceptance settles live readiness.

**Known limits to carry forward:** the listener path proves the file, not the memory image. It covers the executable, not its libraries. Same-user code could forge the cache. Cache entries do not expire.

## 7. Migration order and tests

One release, three versions: 22 to 23 to 24 to 25. Each applies in the one `BEGIN IMMEDIATE` transaction `migrate` already uses, so a failure leaves schema 22 whole.

| Test | PASS |
|---|---|
| Fresh database | Reaches 25 |
| Populated schema-22 fixture built from v1.1.8's own migrations | Reaches 25 with every row kept |
| Failure injected in each migration | Stays at 22, no partial table |
| v1.1.8's engine opens a schema-25 database | Refused: `the database is newer` |
| A schema-22 backup restored by the v1.1.9 tools | `safe_database` works and v1.1.8 opens it (section 8.2) |

The migration fixture needs rows in every table the migrations touch, and this design proposes generating it from v1.1.8's own `MIGRATIONS`, not from a hand-written schema.

## 8. What a schema-changing release does to rollback

This is the main reason items 5 to 8 were cut from v1.1.8.

**8.1 The data-restored path becomes the normal path.** After v1.1.9 starts once, the live DB reads `ok 25` and the pre-install backup reads `ok 22`. `Invoke-JarvisDbRestoreIfNeeded` compares those two strings and restores (`jarvis-deploy-lib.ps1:216-219`). It has no other choice, because v1.1.8 would refuse the database (section 2.2). So every rollback from v1.1.9 that has run:

- moves the whole database and the `agents` and `accounts` trees aside;
- brings back the backup's grants, settings, schedules and delivery records;
- applies `safe_database`'s rewrites;
- comes back **paused**, and stays paused until CJ decides.

Everything written since install leaves the live system, and that includes the new `read_event` audit rows.

**8.2 Code risks to test.**

- `deployment-restore` runs from the **v1.1.9** tools, so v1.1.9's `safe_database` runs on a schema-22 database. It checks `version <= db.SCHEMA_VERSION`, which passes, and it tolerates absent tables by its `if '<table>' in tables` pattern. Any line added to it for a new table must keep that pattern. Section 7's last test settles it.
- `P03_RESTORED_STATE_REPORT.py` compares tables by count, so it needs `read_event`, `task_provenance` and `resident_event` added, and its `comparison` must treat them as absent on the restored side. A new P-09 helper is needed, because the P-03 helpers are pinned.
- The `ollama_verification` folder is outside `backup_state.ROOTS`, so it stays in place across a restore. v1.1.8 ignores it. P-09 must say so.

**8.3 What P-09 must say.** P-09 is the proposed ID, for v1.1.9 to v1.1.8. It starts from P-08's structure.

1. **Plainly, at the top:** a rollback after v1.1.9 has started is a data restore. CJ loses, from the live system, everything since install, and Jarvis ends paused. CJ reads this before deciding.
2. **Trigger:** higher bar than P-08, since the cost is higher. Proposed: the same triggers, plus CJ's written acceptance of the data consequence.
3. **Which path:** the success line now says. `database: restored` is the expected result. `database: unchanged` is expected in one case only: v1.1.9 never started, as in a D8 failure. Then the live DB still reads `ok 22`.
4. **Evidence kept:** the `rolled-back_v1.1.9_*` folder holds the `read_event` rows. They are protected audit evidence (ADR-084), so P-09 never deletes them, and CJ needs a stated retention rule.
5. **Provenance after restore:** the restored data predates the release, so its checkpoints and delegations have no P. v1.1.8 does not read P, so K17-A and K17-B return in full (R-std). Resume stays a separate CJ decision with this stated.
6. **What comes back:** F-6's rollback brings back the fallback exposure and the `llama3.1:8b` placeholder default. An Ollama that JARVIS started ends with its Job Object.
7. **Drill:** P-09's scenario D uses a real migration, not a damaged database. The P-03 drill noted that gap.
8. **Encrypted backups:** nightly backups taken after install are schema 25, so v1.1.8 cannot use them. The last usable one predates install. P-04 is still not drafted.

**8.4 A cost to weigh.** Because a rollback from v1.1.9 is expensive, the install deserves more soak time on v1.1.8 first. It also argues for a longer stable period before the release, not a shorter one.

## 9. Gates

As v1.1.8, from `10_DOCS/NEXT_CANDIDATE_PLAN_v118.md`, plus:

| Gate | Evidence |
|---|---|
| Migration gates | Section 7, named as expand stage 22 to 25 |
| Free-cloud and Claude guards | F-1 and F-2 in the candidate with tests passed |
| The 1-6 read for F-6 | Section 6's two blockers, done before F-6 starts |
| P-09 | Written, drilled with a real migration, different-model reviewed, signed |
| Protected tests | The three file-symlink tests need Developer Mode, as before |

## 10. Open questions for CJ

1. **One release or two?** F-6 is the only item that adds capability, and it is the largest. Items 5 to 7 are narrowing fixes. Splitting means two schema-changing releases and two data-restore rollback windows, each with its own full gates. Keeping one means a bigger audit and a bigger risk in one step. The builder recommends **two releases, with F-6 second**, because it can be blocked by the 1-6 read for reasons unrelated to items 5 to 7.
2. **The F-6 blockers.** Authorize the extended 1-6 read, and confirm or replace the bound digest.
3. **Read-event retention.** Keep forever, or a stated limit? `read_event` grows by one row per read. ADR-084 treats it as protected evidence, so the design prunes nothing.
4. **Hash limit.** Accept "hash what was read", with the existing 512 KB read limit as the bound?
5. **`unknown_provenance` at upgrade.** Accept that tasks resumed across the upgrade become local-only? On today's all-local lanes this changes nothing visible.
6. **New table for resident events.** Accept migration 25 (section 6.6), or log less and avoid it?
7. **P-09's trigger.** Accept the higher bar in section 8.3 item 2?
8. **Offline cache bound.** Accept 32 entries?
9. **Soak period.** How long should v1.1.8 run before a schema-changing release?
10. **Failed-Apply cover.** P-07 was only for v1.1.7. v1.1.8 and v1.1.9 each need a successor, or CJ's acceptance that the case is uncovered. The handoff asks this for v1.1.8.

## 11. What was checked for this design

**CONFIRMED by reading at the build:** the `db.py` CHECK lists and append-only triggers, `migrate`'s refusal of a newer DB, the tool-log and delegation anchors, `safe_database`'s table guards, `_TOP_KEYS`, and `launcher.run_tool`'s form.

**UNVERIFIED:** everything about behaviour. No line of this design has been built or run. The WinVerifyTrust result mapping is UNVERIFIED until RB-07 and RB-16, as addendum 2 says. Ollama's path, version and signature on this PC are UNVERIFIED by the builder.

**HYPOTHESIS:** that one `BEGIN IMMEDIATE` covering three migrations stays fast on the real database. Only a run on a real-size copy would settle it.
