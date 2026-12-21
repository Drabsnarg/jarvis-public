# November 12 daytime candidate — independent bounded review

Audited HEAD: `04ecd3d1a9dd8cc3d2d19dc2742ddc9084ff36f0`

Scope: source and tests committed at that SHA, compared with the installed
v1.1.18 baseline. Two read-only GPT-6 Luna agents reviewed correctness and
security independently of the primary GPT-6.1 Sol implementer. The primary
agent transcribed their findings here after correcting and rerunning the
affected checks. This is a code-review verdict; the complete D92 Full suite,
qualified tag, installer gates, and installed acceptance are separate gates.

## 1. Verdict

**READY.** No critical, high, or medium finding remains in the reviewed source
after the corrections below. Full clean-candidate qualification and live
installation are not claimed by this audit.

## 2. Findings

### HIGH — web provenance was lost on an agent checkpoint retry — corrected

- **Location:** `20_SRC/jarvis_engine/agents.py:751-754`,
  `20_SRC/jarvis_engine/job_checkpoint.py:5-29`,
  `20_SRC/jarvis_engine/grants.py:268-269`.
- **What happened:** a saved web-derived transcript retained a public tag, but
  a resumed `Context` defaulted `untrusted_web=False`; an already granted
  action tool could run on a page-supplied command after a safe retry.
- **Expected:** external content must never authorize an action, including
  after process interruption or retry.
- **Evidence/confidence:** **CONFIRMED.** The Luna security reviewer reproduced
  `create_task` being allowed with restored `tagged=['public']` before the fix.
  The correction persists/restores a web marker and refuses actions whenever
  public-web provenance is present. The focused checkpoint regression in
  `40_TESTS/test_job_checkpoints.py:20-36` passed; the security follow-up ran
  35 tests with zero failures and the primary correction gate ran 67 with zero.
- **Recommended fix:** implemented and verified. Preserve the checkpoint
  provenance invariant in future agent changes.

### MEDIUM — fragmented HTML incurred quadratic extraction work — corrected

- **Location:** `20_SRC/jarvis_engine/research_desk.py:157-176`.
- **What happened:** each HTML data fragment summed the lengths of all prior
  fragments. Adversarial input within the allowed response size could consume
  disproportionate CPU.
- **Expected:** parsing work should be linear within the response cap.
- **Evidence/confidence:** **CONFIRMED.** The Luna security reviewer measured
  1.635 seconds for a synthetic 128 KiB fragmented page before correction.
  The new emitted-character counter parsed a synthetic 512 KiB page in about
  0.2 seconds in follow-up. `test_research_desk.py` covers bounded output.
- **Recommended fix:** implemented and verified.

### LOW — report and watch-run history can grow indefinitely

- **Location:** `20_SRC/jarvis_engine/research_desk.py:218-229,275-309`.
- **What happens:** saved reports and run rows are append-only; the 20/50-row
  display limits do not prune storage.
- **Expected:** a future retention decision should bound long-term database
  growth without silently deleting CJ's research history.
- **Evidence/confidence:** **POSSIBLE** operational concern from code trace;
  no size projection or retention policy was measured. A year-long simulated
  daily watchlist with database size measurements would settle priority.
- **Recommended fix:** define a reviewed retention/export policy in a later
  scoped change; do not delete history during this build.

## 3. What works

- The Luna security review traced public HTTPS validation, public-address DNS
  checks, the pinned TLS socket, per-hop redirect and agent-domain checks,
  bounded GETs, text-only UI rendering, secret scanning, disabled-by-default
  watchlists, quiet/offline holds, and bounded backoff. Its 35 focused tests
  passed after correction.
- The Luna correctness reviewer ran 9 Research Desk tests and found no remaining
  medium/high correctness issue in its reviewed scope.
- The primary combined affected-area gate passed 84 tests with one skip; the
  focused security correction gate passed 67 tests. A private-access browser
  test failed once with a synthetic `Failed to fetch` in a broader 87-test run,
  then passed alone with the complete login/logout checks. Complete logs are
  retained in `70_LOGS/daytime_20261112_*.txt`.
- Browser tests verified plain-language labels, keyboard focus, Appearance
  persistence after reload, Research Desk degraded and successful paths,
  clickable citations, and untrusted HTML rendered as text. Disposable 1280,
  1600, and 150%-scale screenshots are linked in the candidate handoff.
- The source review found no enabling assignment for Gmail or Calendar mutation
  gates. No real account mutation, camera/microphone test, or live public search
  was performed.

## 4. What could not be checked

- Live DNS/TLS behavior and a real SearXNG instance were not exercised because
  no reviewed public provider is configured. Synthetic transports verify the
  code path but cannot establish external provider availability.
- A real Gmail or Calendar account, browser consent, remote phone, and physical
  hardware were outside the daytime build's authorized acceptance scope.
- The D86 immutable resident-model pin remains explicitly deferred by CJ.
- Full-suite totals, packaging qualification, installation, live schema and
  rollback evidence must be recorded after this audit; none is inferred here.
