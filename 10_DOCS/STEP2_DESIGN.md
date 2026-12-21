# Step 2 design: restructure, provider wrapper, call log, data root, key store (JARVIS-ENGINE)

First written 2026-10-18 (overnight run, HEAD `298c965`). **Revised 2026-10-19** for Codex's audit `60_AUDIT/AUDIT_20261019_step1-fixpass-step2-prep.md` (findings O1, O2, O5) and CJ's decisions of 2026-10-19 (D25 in `10_DOCS/OPENJARVIS_PARITY_MAP.md`).
Author: Claude Code (Opus 5.5), builder, on machine `CJ`.
**Status: DESIGN, built in the same session that revised it (see that session's handoff for what was built and tested).** A behaviour in this document is CONFIRMED only where the handoff says a test ran and passed.
Evidence labels: **CONFIRMED** = read in this repo or run (source given). **UNVERIFIED** = not checked. **HYPOTHESIS** = my inference.

Inputs: the parity map (D2, D3, D8, D9, D10, D16, D18, D21-D25), `10_DOCS/PHASE0_GROUND_TRUTH_20261017.md` (e.1-e.3, f.2, f.5, h, h.1; read, not edited), the legacy code, and `40_TESTS/legacy/test_legacy_characterization.py` (`a81cf02`).

D22 Step 2 is: Phase 1 characterization tests, the restructure, and the provider wrapper with the call log and caps. Its gate is a READY Codex audit plus the D24 Step 2 acceptance tests (section 8).

**What changed in this revision**

| Finding / decision | Where |
|---|---|
| O1: effective data class = most restrictive of the lane, the caller's trusted ancestry and any carried retrieval/delegation results | 2.3 step 4, 2.4, 8 (cases 8a-8c) |
| O2: data-root guard, fixed base on C:, volume identity, junction refusal, fail closed, no override | section 3, 8 (case 5) |
| O5 / D25 #1: dev venv at `C:\JarvisDev\venv`, exact pins | 1.4 |
| O5 / D25 #2: chain Groq -> Cerebras -> OpenRouter (free) -> Claude; max 4; disabled entries skipped and not counted; overlong refused | 2.2, 2.3, 2.8 |
| O5 / D25 #3: free cloud only for `public` lanes; AITOOLS, work and memory lanes Claude-only | 2.3 step 4 |
| O5 / D25 #4: $0 spend policy, refused at load and at call time | 2.5 |
| O5 / D25 #5-6: PowerShell no-echo key entry; `JarvisTest:<random>` probe; fake backend in tests | section 5 |
| Package path: `20_SRC/jarvis_engine/` (CJ's Step 2 brief) instead of `core/providers/` | 2.1 |
| Fixed, validated purpose and caller labels | 2.6 |

---

## 1. Restructure: one reversible commit

### 1.1 Precondition
- The characterization tests pass on the current layout. CONFIRMED 2026-10-18: `Ran 21 tests`, `OK (skipped=5)`, exit 0, isolation proof IDENTICAL, three times (`70_LOGS/overnight_B1_legacy_x3.txt`).
- Deviation from Phase 0 e.2 S1 (kept, audited as acceptable in `AUDIT_20261019`): the characterization set lives in `40_TESTS/legacy/`, each test in an isolated child Python.
- Real `.xlsx` cells are asserted only once openpyxl exists (the venv, 1.4). `Scripts.test_make_test_tracker` is completed (D25 #1): a double-based test runs now, and the real-workbook test skips until openpyxl is present.

### 1.2 The move commit
At this commit, `git grep` must find **no** `claude` spawn site in `20_SRC` (D24 C1). No provider code exists before it.

```powershell
Set-Location T:\010_AITOOLS\JARVIS-ENGINE
git mv main.py 20_SRC/main.py
git mv core 20_SRC/core
git mv skills 20_SRC/skills
git mv scripts/make_test_tracker.py scripts/download_piper_voice.py scripts/test_stt.py scripts/test_tts.py 30_SCRIPTS/
```
After it: `20_SRC/{main.py, core/, skills/, jarvis_gui/}`, `30_SCRIPTS/{run-gui-alpha.ps1, make_test_tracker.py, download_piper_voice.py, test_stt.py, test_tts.py}`.

**Import changes: none.** `core` and `skills` stay top-level packages, now under `20_SRC`.

Path edits in the same commit:

| File after the move | Line | Change |
|---|---|---|
| `20_SRC/core/config.py` | 5 | `ROOT = Path(__file__).parent.parent` -> `ROOT = Path(__file__).resolve().parents[2]`, so `.env` and `data/` stay at the repo root |
| `20_SRC/skills/tracker/skill.py` | 45 | `Run scripts/make_test_tracker.py first.` -> `Run 30_SCRIPTS/make_test_tracker.py first.` |
| `30_SCRIPTS/make_test_tracker.py` | 3, 9 | docstring path; `sys.path.insert(0, str(Path(__file__).parent.parent))` -> `sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20_SRC"))` |
| `30_SCRIPTS/download_piper_voice.py` | 3 | docstring path. Line 15 (`_DEST`) still resolves to the repo root's `data/` |
| `30_SCRIPTS/test_tts.py` | 4, 5, 6, 39 | the four `scripts/` usage strings -> `30_SCRIPTS/` |
| `30_SCRIPTS/test_stt.py` | 3 | docstring path |
| `40_TESTS/legacy/test_legacy_characterization.py` | PRELUDE `sys.path.insert(0, REPO)` | -> `sys.path.insert(0, os.path.join(REPO, "20_SRC"))`; the missing-tracker message, the `Scripts` skip reasons and the generator path -> `30_SCRIPTS/` |

The skill's user-facing message changes from `scripts/` to `30_SCRIPTS/`; the matching assertion changes with it. No other behaviour changes.

**Pre-commit checks:** `git grep` for `scripts/` in `20_SRC 30_SCRIPTS 40_TESTS` finds only the new `30_SCRIPTS/` strings; `git status --short` shows only renames plus the files in the table; `git grep -n -I -e Popen -e subprocess -- 20_SRC/core 20_SRC/skills 20_SRC/main.py` finds nothing; no `claude` spawn site anywhere in `20_SRC` (section 8 case 2).

**Proof, before and after.** The full suite and the legacy subset run on the commit before the move and on the move commit, saved to `70_LOGS`. Same `Ran N` and skip count, `OK`, exit 0, isolation proof IDENTICAL. `git log --follow --oneline 20_SRC/core/router.py` still reaches `4eb2096`.

### 1.3 Rollback
`git revert --no-edit <move commit>`. No history rewrite.

### 1.4 Dev venv (D25 #1)
- Location `C:\JarvisDev\venv`, never on T:. Created by `30_SCRIPTS\setup-dev-venv.ps1`, which CJ runs; Claude Code does not.
- Destination enforcement (audit S2-4): the script takes no folder parameter; only `C:\JarvisDev\venv` is accepted. Every existing part of it from `C:\` down must be a plain folder (no reparse point) whose final path is itself; its volume must be `C:\`'s own volume by GUID and serial and must not match an AITOOLS volume; an unknown volume, an unreadable (null) label or an incomplete volume list stops it (fail closed). The check runs again right before `python -m venv`, and the venv's `python.exe` must be a plain file at exactly `C:\JarvisDev\venv\Scripts\python.exe` before it is run. Tested by `40_TESTS\test_setup_dev_venv.ps1` (plain `powershell.exe`, disposable `%TEMP%` paths, fake AITOOLS answers), wired into `test_step2_gates.py`.
- Exact pins in `30_SCRIPTS\requirements-dev-venv.txt`: `openpyxl==3.1.5`, `et-xmlfile==1.1.0` (openpyxl's one dependency), `python-dotenv==1.0.1`. Installed with `--no-deps --no-cache-dir`, so nothing unpinned arrives. UNVERIFIED: that these exact versions install cleanly on Python 3.12.10 (no network was used to check). Hashes are not pinned (they could not be fetched offline); see Needs CJ decision.
- Settling command after CJ runs it: `C:\JarvisDev\venv\Scripts\python.exe -B -m unittest discover -s 40_TESTS/legacy -t 40_TESTS -v`. The real-workbook and generator tests must then run, not skip.

---

## 2. Provider wrapper

### 2.1 Place
New package `20_SRC/jarvis_engine/`, created after the move commit. It imports nothing from `core`, `skills` or `jarvis_gui`.
- `dataroot.py`: the data-root guard (section 3).
- `config.py`: providers, lanes, agents, purposes; chain length; spend policy; load-time refusals.
- `lanes.py`: data classes, trusted agent ancestry, effective class (O1), tagged context.
- `db.py`: the SQLite contract (WAL, `synchronous=FULL`, integrity check, schema version, migrations), opened only through the guard.
- `caps.py`: per-agent (with every ancestor's ceiling), per-lane and per-provider caps, atomic reservation, in-flight accounting.
- `pause.py`: the persistent pause/kill state.
- `trace.py`: the call log writer and a GUI-ready summary (section 4).
- `keystore.py`: D9 (section 5).
- `openai_compat.py`: the shared urllib client with an injected transport.
- `providers.py`: the Groq, Cerebras and OpenRouter adapter definitions on it.
- `claude_cli.py`: the Claude lane, the only spawn site, disabled with cap 0.
- `wrapper.py`: `call()`, the one entry point.
- `production.py`: the one place the real HTTPS transport and the real `claude` runner are wired into an `Engine` (audit S2-5); no test imports it.
- `credprobe.py`: the real Credential Manager probe, run only by CJ through `30_SCRIPTS\probe-credential-store.ps1`.
- Tests' fakes (fake provider, fake transport, fake runner, fake key backend, fake volume resolver) live in `40_TESTS`, never in `20_SRC`.

### 2.2 One entry point
```python
def call(lane: str, prompt: str, *, agent: str, purpose: str, context: Sequence[Tagged] = (),
         system: str | None = None, max_tokens: int = 1024, engine: "Engine") -> CallResult

@dataclass(frozen=True)
class Tagged:            # a retrieval result or a delegation payload, with its data class
    text: str
    data_class: str      # "public" | "sensitive"

@dataclass(frozen=True)
class CallResult:
    ok: bool
    text: str | None     # the reply on success, else None
    provider: str | None
    model: str | None
    reason: str          # "ok" or a refusal / failure category (never provider error text)
    attempts: int        # real provider attempts (disabled or refused entries are not attempts)
    call_id: str
```
`engine` bundles the loaded config, the guarded DB, the pause switch, the key store and the provider adapters. Tests build one from fakes and a temp data root. The caller label is not a parameter: it is derived (2.6).

### 2.3 Order of checks
Every refusal writes call-log rows and returns `ok=False`; no refusal ever reaches a provider.
1. **Labels** (2.6): `purpose` must be in the config's purpose list; otherwise `refused_config`, logged with purpose `invalid`, never the raw value.
2. **Paused** (D15, D21): the persistent pause switch (`pause.py`) -> `refused_paused`.
3. **Known and enabled:** the lane must exist and be enabled; the agent must exist in the trusted agent tree loaded from config -> otherwise `refused_config`. The caller never supplies ancestors.
4. **Effective data class (D8, D21 inheritance, O1, D25 #3).** Classes, from least to most restrictive: `public` < `sensitive`. The effective class is the **most restrictive** of: the lane's class, the calling agent's class, **every ancestor's** class (from the trusted tree, never from the caller), and the class of every `Tagged` item in `context` (retrieval results, delegation payloads). A child can never widen it.
   - `public` may use `free_cloud` and `claude` providers.
   - `sensitive` may use `claude` only. D8 also allows `local`, but D16 forbids local models on this host, so an enabled `local` provider is refused at load.
   - Lanes default to `sensitive`; only CJ marks a lane `public`. AITOOLS, work and memory lanes are `sensitive` (Claude-only).
   - Providers outside the effective class are dropped from this call's chain, in order, never reordered; each drop writes a `refused_class` row (attempt 0). If none is left -> `refused_class`, **zero provider attempts**.
   - **Delegation:** `lanes.delegate(from_agent, payload)` returns a `Tagged` whose class is the most restrictive of the payload's and the delegating agent's effective class. A child that includes it in `context` inherits that class.
   - **Retrieval:** a retrieval function returns `Tagged` results with their source's class; including one in `context` carries its class.
5. **Chain (D3, D25 #2).** `MAX_CHAIN = 4`, counting every configured entry, enabled or not. A longer chain makes the whole config **refused at load** (fail closed); it is never truncated. (D24's wording "cut at the max length" is deliberately implemented as refusal, as the audit accepted.)
6. For each provider left, in order, **one attempt each, no retries anywhere**:
   1. provider disabled -> skipped, a `refused_disabled` row, **not counted as an attempt** and not charged to any cap;
   2. spend policy re-checked at call time (2.5) -> else `refused_spend` row, skipped;
   3. key present if needed (section 5) -> else `refused_no_key`. A key-store failure is fail closed: every keyed provider is refused for this call;
   4. **admission: pause and cap reservation** (2.7), one transaction -> the persisted pause/kill state is read again first (audit S2-2): anything but `running` (or unreadable) -> `refused_paused` row, logged, and the chain stops; else a full cap -> `refused_cap`, and the chain stops (a cap is not a provider fault). This runs for every attempt, fallbacks included. An attempt already reserved and sent is not cancelled by a later pause; nothing after it starts;
   5. the attempt -> `ok`, or `timeout`, `network_error`, `auth_error`, `rate_limited`, `http_error`, `bad_response`, `spawn_error`, `nonzero_exit`. A failure moves on; a 429 moves on too and never sleeps or retries.
7. Nothing succeeded -> `ok=False`, `reason="all_failed"` (or the last refusal's reason when no attempt was made).

**Demotion (D10).** Thresholds are open (6.10). `demoted(provider)` returns False until CJ sets them.

### 2.4 Agent tree (D18, D21, O1)
- Config `agents`: `{id: {"parent": id | null, "data_class": ..., "cap_per_day": int}}`. Exactly one root (`jarvis`). A cycle, an unknown parent or a second root refuses the config at load.
- A child declaring a less restrictive class than its parent's effective class, or a cap above its parent's, refuses the config at load ("a child can never widen"; D21 acceptance case 2). At call time inheritance is enforced again by computing the effective class over the whole ancestry, so a widened value could not take effect even if load let it through.
- **Root default `sensitive`.** With D21 inheritance a sensitive root makes every agent sensitive, so free providers stay unused until CJ marks the root `public` (Needs CJ decision). Safe by default.

### 2.5 Spend policy (D25 #4)
- Config `spend_policy`: `{"max_usd": 0, "until": "v1"}`. Any other `max_usd` refuses the config at load.
- Each provider declares `price_in_per_mtok` and `price_out_per_mtok`. Both must be exactly `0`; missing or non-zero refuses the config at load. `kind: "paid_cloud"` refuses the config at load.
- OpenRouter: only model ids ending in `:free` are accepted, in addition to the 0 price (HYPOTHESIS: `:free` is OpenRouter's free-model suffix; UNVERIFIED, no network used).
- Claude: price 0 because `claude -p` on the plan draws subscription limits, not per-call charges (CONFIRMED from the help center, 2026-10-17). It stays disabled with cap 0.
- **At call time**, before every attempt, the same rules are checked again against the live provider object (`refused_spend` if any fails), so a config changed after load cannot route to a paid model.

### 2.6 Labels: fixed, validated metadata
- `purpose` must be one of the config's `purposes` (each matching `^[a-z][a-z0-9_]{0,39}$`). An unknown purpose is refused and logged as `invalid`.
- `caller` is derived by the wrapper from the calling frame (`module.function`), never passed in, and must match `^[A-Za-z_][A-Za-z0-9_.]{0,119}$`, else it is logged as `invalid`.
- `agent` and `lane` are logged only after they are found in config; unknown values are logged as `unknown`.
- So no caller-supplied free text reaches a call-log row.

### 2.7 Caps (D3, D18, D21 grant (c))
- **Unit:** provider attempts per local day. A refusal before an attempt does not count. Every attempt counts, whatever its outcome.
- **Scopes:** the calling agent, **every ancestor** (a child's attempts count against each ancestor's ceiling and never add to it), the lane, and the provider (Claude's provider cap is 0).
- **Default 0**, so nothing spends until CJ sets a number.
- **Atomic reservation:** one `BEGIN IMMEDIATE` transaction reads the persisted pause state (not `running` -> nothing admitted; audit S2-2), counts today's `in_flight` and finished attempt rows per scope, compares with each cap, and inserts this attempt's row as `in_flight`, then commits. Only then is the provider called; afterwards the row is updated with the outcome. Each thread uses its own connection.
- **Recovery:** at startup, `in_flight` rows older than the longest timeout become `abandoned`. They still count.

### 2.8 Adapters: Groq, Cerebras, OpenRouter (urllib only)
- `openai_compat.Client(provider_id, base_url, transport=None)`: `POST {base_url}/chat/completions`, JSON body `{"model", "messages", "max_tokens"}`, headers `Authorization: Bearer <key>`, `Content-Type: application/json`, `User-Agent: jarvis-engine`. `https://` only; TLS via `ssl.create_default_context()`.
- Reply: `choices[0].message.content`, `usage.prompt_tokens`, `usage.completion_tokens`.
- Error map: 401/403 `auth_error`; 429 `rate_limited`; other HTTP `http_error` (status kept); URL errors `network_error`; timeouts `timeout`; bad JSON or a missing field `bad_response`. Exceptions are reduced to a category and status: no body, no message, no header ever leaves the adapter.
- Base URLs, **UNVERIFIED** (from memory; no network used): Groq `https://api.groq.com/openai/v1`, Cerebras `https://api.cerebras.ai/v1`, OpenRouter `https://openrouter.ai/api/v1`. Settle them, the model names and each provider's data terms (6.3) before a lane is enabled.
- **Transport injection, explicit and required (audit S2-5, 2026-10-19 fix pass):** `transport(url, headers, body, timeout) -> (status, body_bytes)`. There is **no default transport**: `HttpProvider(cfg, transport)`, `providers.build`/`build_all` and `Engine` (unless finished `adapters` are passed) raise `InjectionRequired` when the transport is missing, so a test or caller that forgets it fails loudly instead of reaching the network. The same rule applies to the Claude runner (2.9). The real `openai_compat.urllib_transport` and `claude_cli.subprocess_runner` are wired at exactly one deliberate production composition point, `jarvis_engine/production.py` (`real_engine(...)`), which no test imports; `test_engine_injection.py` fails if any test module imports it, and checks that the two real functions are defined once and used only there. Tests pass fakes that assert the URL, headers and body and return canned bytes. An audit hook fails any socket while those tests run (the negative socket tests are kept).

### 2.9 The Claude lane (`claude -p`), DISABLED with cap 0
- `claude_cli.ClaudeCli(cfg, runner)`: the runner is required, with no default (audit S2-5; the real `subprocess_runner` is wired only in `production.py`); config `enabled: false`, cap 0. Either one refuses before any process starts (`refused_disabled` or `refused_cap`; `spawned=0`).
- Contract (Phase 0 h.1): one attempt row per invocation; `spawned` 0/1; no retries; an absolute executable path from config, never a `PATH` lookup; the child environment without `ANTHROPIC_API_KEY`, and `key_present_blocked` if the engine's own environment has it; the prompt on stdin (HYPOTHESIS: `claude -p` reads stdin when given no positional prompt; check `claude --help` when CJ enables the lane).
- Tests never spawn `claude`: the runner is injected, and an audit hook fails any real `subprocess.Popen` while the tests run.

---

## 3. Data-root guard (O2, constraint 10)

**The permitted runtime data root is a fixed base on C:: `C:\Jarvis`** (P0 f.2's host layout). `JARVIS_HOME` must name that base or a folder under it. The DB is `<JARVIS_HOME>\data\jarvis.db`.

Before **any** `mkdir` or SQLite open, `dataroot.check(home)` runs, and the DB layer calls it again right before each of them. It refuses (raises `DataRootRefused` with a category) when:
1. `JARVIS_HOME` is unset or empty (no default).
2. The path is not absolute, is UNC (`\\server\...`), a device or `\\?\` path, or contains `..` after normalisation.
3. It is not the allowed base or under it (case-insensitive, after `realpath`).
4. Any **existing** component of the path, from the drive root down, is a reparse point (junction, symlink, mount point), or its `realpath` differs from its normalised path. A redirect anywhere refuses.
5. **Volume identity.** For the deepest existing component, the resolver returns the volume GUID path (`GetVolumePathNameW` + `GetVolumeNameForVolumeMountPointW`) and the serial and label (`GetVolumeInformationW`). The resolver also enumerates every volume (`FindFirstVolumeW`/`FindNextVolumeW`) and returns those labelled `AITOOLS`. Refused when the data root's GUID **or** serial matches an AITOOLS volume, when its own label is `AITOOLS`, when the volume cannot be identified (unknown), when the enumeration fails (audit S2-3: only `FindNextVolumeW` ending with `ERROR_NO_MORE_FILES` counts as a complete list; any other error, or any volume whose `GetVolumeInformationW` fails, refuses with the reason and never yields a partial list), or when the answers disagree (for example a GUID match without a serial match, or two volumes sharing a serial): **ambiguous fails closed**. Drive letters are never used for this decision.
6. The allowed base's own volume must resolve the same way and must not be AITOOLS.

No approval, flag or config value can override a refusal (constraint 10). The guard never creates anything; creation happens only after it passes, and directories created are re-checked for reparse points.

**The database file and its sidecars (audit S2-1, 2026-10-19 fix pass).** Before `sqlite3.connect`, `dataroot.pin_file` checks `jarvis.db` and every existing `-wal`, `-shm` and `-journal`: each must be absent or a plain regular file with one name (no reparse point, no hard link), whose real path is itself inside the data folder, on the data folder's volume, and not the AITOOLS volume by GUID or serial. It then opens `jarvis.db` itself (creating it empty with create-new if absent, so never through a link) and holds that handle while SQLite opens the file: Windows refuses to rename or delete an entry held without `FILE_SHARE_DELETE`, so SQLite's open by name reaches the checked file. After connecting, the held handle's real path (`GetFinalPathNameByHandleW`, as the GUI guard uses) and the file identity are checked again; after the pragmas and migrations, the sidecars SQLite has made are checked. Any failure closes the connection and refuses.

**Scope of this guarantee (D27, CJ 2026-10-19).** It covers misconfiguration, `JARVIS_HOME` and parent-folder redirects, links or reparse points that already exist on the database file or a sidecar before the open, and the AITOOLS volume under any letter. It does **not** cover a hostile process already running as CJ's Windows user that plants a sidecar link during the milliseconds of an open (audit R7-1, **ACCEPTED RISK (D27)**): for a late `-wal` or `-shm` link SQLite may already have written through it before the post-check refuses and closes; for a late `-journal` link the journal can be gone again before the post-check, so the open **can succeed** after SQLite wrote through the link. CJ accepts this because such a process could already read the keys, NTFS hard links cannot cross volumes (so cannot reach T:), and file symlinks need admin rights or Developer Mode.

**Tests** inject the resolver (GUID, serial, label, reparse answers) and an allowed base inside a disposable temp folder; they never write to real T:. One read-only test asks the real resolver about real T: and a temp folder on C: and checks the refusal happens before any creation. Real junctions are created only inside temp folders.

---

## 4. Call / trace log (D10)

**Location:** `<JARVIS_HOME>\data\jarvis.db`, opened only through the guard. Tests use temp roots. Rules (P0 f.5): WAL, `synchronous=FULL`, `integrity_check` at startup (a failure refuses to open), a `schema_version` table, ordered migrations, connections closed.

```sql
CREATE TABLE call_log (
  id             INTEGER PRIMARY KEY,
  call_id        TEXT    NOT NULL,
  attempt_no     INTEGER NOT NULL,              -- 0 = no attempt (a refusal or a skip)
  ts_start       TEXT    NOT NULL,              -- UTC ISO 8601
  ts_end         TEXT,                          -- NULL while in_flight
  day            TEXT    NOT NULL,              -- local date, the cap window
  agent          TEXT    NOT NULL,              -- validated id, or 'unknown'
  ancestors      TEXT    NOT NULL DEFAULT '',   -- '/'-joined trusted ancestry, for ceiling counts
  lane           TEXT    NOT NULL,              -- validated id, or 'unknown'
  data_class     TEXT    NOT NULL CHECK (data_class IN ('public', 'sensitive')),  -- effective class
  purpose        TEXT    NOT NULL,              -- from the config's list, or 'invalid'
  caller         TEXT    NOT NULL,              -- derived module.function, or 'invalid'
  provider       TEXT,
  provider_kind  TEXT,
  model          TEXT,
  outcome        TEXT    NOT NULL CHECK (outcome IN (
                   'in_flight', 'ok', 'timeout', 'network_error', 'auth_error', 'rate_limited',
                   'http_error', 'bad_response', 'spawn_error', 'nonzero_exit', 'abandoned',
                   'refused_paused', 'refused_config', 'refused_class', 'refused_disabled',
                   'refused_spend', 'refused_no_key', 'refused_cap', 'key_present_blocked')),
  spawned        INTEGER NOT NULL DEFAULT 0 CHECK (spawned IN (0, 1)),
  http_status    INTEGER,
  latency_ms     INTEGER,
  tokens_in      INTEGER,
  tokens_out     INTEGER,
  cost_usd       REAL,
  prompt_chars   INTEGER,                       -- NULL unless the effective class is public
  prompt_sha256  TEXT                           -- NULL unless the effective class is public
);
CREATE INDEX call_log_cap ON call_log (day, agent, lane);
CREATE INDEX call_log_call ON call_log (call_id);
CREATE TABLE engine_state (key TEXT PRIMARY KEY, value TEXT NOT NULL, ts TEXT NOT NULL);  -- pause/kill
```

**Never stored, for any lane:** keys, prompt text, response text, provider error bodies, request headers. **Sensitive calls:** not even the prompt length or hash.

**Key-sink tests (D21 acceptance case 5, audit O5):** with a marker key and a marker prompt, across success, every failure category, a provider exception whose message contains the key, a key-store error, and a refusal: the markers must be absent from the DB file, its non-empty `-wal` and its `-shm` (raw bytes, scanned while a connection is still open, before any checkpoint or close; audit T2-1), console output (stdout and stderr), a file log (the `jarvis_engine` logger with a file handler in a temp folder), every `CallResult` field and `repr`, every exception text, and the JSON the GUI will read (`trace.summary()`). Setting `GROQ_API_KEY` and similar variables in the environment never supplies a key (no env fallback).

---

## 5. Key store (D9, D25 #5-6): Windows Credential Manager via stdlib `ctypes`

- **API** (`advapi32.dll`): `CredWriteW`, `CredReadW` (`CRED_TYPE_GENERIC=1`), `CredFree`, `CredDeleteW`, with a `CREDENTIALW` `ctypes.Structure`. **UNVERIFIED** until CJ runs the probe.
- **Target names:** `Jarvis/provider/<id>` (for example `Jarvis/provider/groq`). The blob is the key's UTF-8 bytes; at most 2560 bytes (UNVERIFIED limit; the code refuses longer before calling the API).
- **Interface:** `KeyStore(backend)` with `present(id) -> bool` and `read(id)` (used only by the wrapper; a test proves no other module calls it). `present()` never returns the value. Jarvis itself never writes keys: the write path is CJ's PowerShell script.
- **Entry (D25 #5):** `30_SCRIPTS\set-provider-key.ps1 -Provider groq|cerebras|openrouter`. It reads the key with `Read-Host -AsSecureString` (no echo), converts it to UTF-8 bytes inside a small compiled helper without making a managed string, calls `CredWriteW` directly, zeroes the buffers and prints only `stored` or `not stored: <Win32 error number>`. Keys are never in environment variables, files, the DB or logs. CJ runs it; Claude Code does not.
- **Probe (D25 #6):** `30_SCRIPTS\probe-credential-store.ps1` runs `python -B -m jarvis_engine.credprobe`, which writes one dummy credential named `JarvisTest:<random>` with a random dummy value, checks `present()` and a read-back, deletes it and confirms it is gone, printing each step. CJ runs it; automated tests use a fake backend only.
- **Fail closed:** no `ctypes.windll` -> `KeyStoreUnavailable`; `ERROR_NOT_FOUND` (1168) -> no key -> `refused_no_key`; any other error -> `KeyStoreUnavailable` -> every keyed provider refused for that call. No fallback to environment variables, `.env` or files.
- **Account:** credentials are per Windows user; the engine's task must run as the user who stored them (UNVERIFIED for a non-interactive task; matters by Step 4).
- **Memory:** a Python `str` cannot be wiped; the key lives in the wrapper for one request. The ctypes buffer is zeroed before `CredFree`.

---

## 6. What Step 2 does not do
- No real provider call, network or `claude` process in any test.
- No real call until CJ creates accounts, stores keys, sets caps above 0, marks lanes `public` and (for Claude) enables the lane.
- No GUI key field (a later step; the script does not satisfy the GUI key-entry gate, map O3).
- No GUI pause control (Step 3); only the engine-side persistent switch.
- No D21 approval queue, no demotion thresholds, no local providers (D16).

---

## 7. Default shipped config (`20_SRC/jarvis_engine/default_config.json`)
- Chain for the one example lane: `groq` -> `cerebras` -> `openrouter` -> `claude` (4 entries).
- Every provider disabled; caps 0; Claude disabled with cap 0; the example lane `sensitive`; root agent `jarvis` `sensitive`; `spend_policy` `{"max_usd": 0, "until": "v1"}`.
- So with the shipped config, every call is refused before any provider is reached.

---

## 8. Step 2 acceptance tests (D24, extended for O1, O2, O5)

| # | Item | Test (module in `40_TESTS`) |
|---|---|---|
| 1 | Legacy characterization passes before and after the restructure | `legacy/test_legacy_characterization.py`, both commits, isolation IDENTICAL |
| 2 | No `claude` spawn site in `20_SRC` at the restructure commit | `test_step2_gates.py` (`git grep` on that commit's tree, read-only) |
| 3 | After it, the only Claude spawn site is `jarvis_engine/claude_cli.py` | `test_step2_gates.py` (the GUI's read-only `git` calls and D17 launcher are the other `subprocess` users) |
| 4 | Claude DISABLED, cap 0: refused, recorded, nothing spawned | `test_engine_wrapper.py` (fake runner, Popen audit hook) |
| 5 | Data root from `JARVIS_HOME`, guarded (O2): AITOOLS by GUID or serial under any letter, a junction, unknown and ambiguous volumes, outside the base, unset; nothing created on refusal | `test_engine_dataroot.py` |
| 6 | SQLite contract | `test_engine_db.py` |
| 7 | One attempt per provider; a 4-entry chain loads; disabled entries skipped and not counted; overlong refused | `test_engine_config.py`, `test_engine_wrapper.py` |
| 8 | Data class per call: a public-only lane never reaches free cloud when the class is sensitive | `test_engine_wrapper.py` |
| 8a | O1: sensitive parent, public child lane, free provider -> refused, denial logged, zero attempts | `test_engine_wrapper.py` |
| 8b | O1: a sensitive delegation payload carried into a public lane -> refused, zero attempts | `test_engine_wrapper.py` |
| 8c | O1: a sensitive retrieval result carried into a public lane -> refused, zero attempts | `test_engine_wrapper.py` |
| 9 | Caps per agent (with ancestors), per lane, per provider; two threads for the last slot; in-flight recovery | `test_engine_caps.py` |
| 10 | One trace row per attempt or refusal; no keys or prompts; fixed labels | `test_engine_trace.py` |
| 11 | Key store fails closed; key absent from every sink (DB/WAL, console, file log, errors, results, GUI JSON) | `test_engine_keys.py` |
| 12 | Groq, Cerebras and OpenRouter against a fake transport; no socket | `test_engine_http.py` |
| 13 | $0 spend policy refused at load and at call time | `test_engine_config.py`, `test_engine_wrapper.py` |
| 14 | Pause persists across a restart and blocks calls | `test_engine_pause.py` |
| 15 | T: snapshot unchanged by the suite | the legacy snapshot plus the GUI's 14-repo proof (`JARVIS_GUI_LIVE=1`) |

---

## 9. Open questions (Needs CJ decision)
Settled by D25 (2026-10-19): the venv, providers and order, max chain 4, lanes for free cloud, $0 spend, key entry, the credential probe. Still open:
1. **Root agent class.** The shipped root is `sensitive`, so no free provider is reachable until CJ marks it (and a lane) `public`.
2. **Cap numbers** per agent, lane and provider (all 0 now). Demotion thresholds (6.10).
3. **Provider facts** before enabling: base URLs, model names, OpenRouter's `:free` suffix, each provider's data terms (6.3).
4. **Pinned hashes** for the venv packages (not fetched offline).
5. **Scheduled-task account vs Credential Manager** (section 5).
6. **Enabling the Claude lane:** when, what cap, and whether h.1's fake-`claude.cmd` process tests may then run.
