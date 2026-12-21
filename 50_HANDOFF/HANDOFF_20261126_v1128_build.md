# HANDOFF 2026-11-26: v1.1.28 build (D137) for Codex

Builder: Claude Code (Opus 5.5). Scope: D137 (RESUME decision table). **No install, no tag.** Live C:\Jarvis is v1.1.27
(ACCEPTED, D135); nothing there was changed. The spam-move switch is as CJ set it (ON for spam-filter, every 30 min).

**Audited HEAD: `7a2aa9a`** (`7a2aa9aa850845fe289d395d55f30764aeb86c27`) (the registry re-pin commit; the Full suite ran on a clean clone of it). Everything
after it is docs and logs only.

## What changed and why

### Part B: blank answers (test-first) and the local queue wait

1. `20_SRC/jarvis_engine/planner.py`: every planner model call (plan, step, answer: so the inbox-watcher too) passes
   `reasoning=PLAN_REASONING` (`"low"`); `ollama.reasoning_level` sends it to gpt-oss only (other models keep
   `think:false`, unchanged v1.1.27 code). `model_call` retries ONCE when the answer is blank (`EMPTY_ANSWER` =
   empty_thinking / thinking_no_answer / empty_reply); the retry runs the stop / daily-budget / `use_ai` grant checks
   again (it is a `use_ai` use of its own). A refusal or a cap is never retried. After two blank answers the reason is
   `no_answer_twice` (plan call: `agent_failed ... why=no_answer_twice,last=<reason>`; step/answer:
   `waiting_provider:no_answer_twice`): no tool runs; the task runner's normal retry rules apply, unchanged.
   `num_predict` is unchanged (the agent's own cap, 1024 for inbox-watcher): the eval used at most 292.
2. Planning eval (`30_SCRIPTS/v1128_planner_eval.py`, built on `v1125_planner_bench.py`; the live agents' own planning
   prompts read from C:\Jarvis's DB read-only, ten fixed PUBLIC task texts, no mail): gpt-oss:20b, 2 rounds x 10 per
   setting, first answer only. **Default reasoning: 11/20 valid plans first try, 5/20 blank (all inbox-watcher /
   spam-filter), tokens median 155 / max 617, median 7.7 s. Low: 15/20 valid, 0/20 blank, median 45 / max 292 tokens,
   median 1.4 s.** Quality did not drop, so low is kept. Both settings also saw `provider:http_error` (3 default, 2 low):
   HYPOTHESIS the live Jarvis used the model at the same moment (the bench bypasses Jarvis's one-at-a-time queue).
   `70_LOGS/v1128_planner_eval.json`, `.txt`.
3. Queue wait: `db.py` migration **47** (`ALTER TABLE call_log ADD COLUMN queue_wait_ms INTEGER`); `wrapper._call`
   writes the time each reserved LOCAL attempt waited for the model (`caps.note_queue_wait`, any lane);
   `trace.queue_wait(conn, day=None)` gives n / min / median / max. Measurement only: `LOCAL_QUEUE_WAIT_S` and the
   queue are unchanged (asserted). Note for the install: a schema change means a P-10 rollback to v1.1.27 needs the
   deploy tool's database restore (`Invoke-JarvisDbRestoreIfNeeded`, R3) from the pre-deploy backup, as for every
   migration.
   - **Queue wait, min / median / max** (live v1.1.27, the same measurement's rolling per-call samples in
     `engine_state perf:stopwatch`, read-only on 2026-11-25 ~22:40 EST): agent calls n=50: **0 / 0 / 16 ms**; chat
     n=9: **0 / 0 / 3,453 ms**; a local call's model-busy time n=50: 1,733 / 2,031 / 4,280 ms. The per-call column fills
     after install.
4. Tests: `40_TESTS/test_v1128_partb.py` (18; red on `3341330`: 5 failures + 9 errors, `70_LOGS/v1128_partb_red.txt`),
   `test_engine_db` pin 46 -> 47.

### Part A: UI, brand, readability (UI only: no action does anything different)

Full overlay-by-overlay table: **`10_DOCS/UI_INVENTORY_v1128.md`**. Summary:

1. **Close-out rules** (`ui.js` layer stack): every overlay has `data-overlay` and a visible X (`.g-x`, top right, a
   `<button>` with an aria-label); one Esc handler (window, capture) closes the top-most only; focus returns to the
   opener and the scroll under it is restored; backdrops are `data-overlay="backdrop"`. Applied to: dialog, confirm,
   palette (new X), dropdown menu (new X), project panel (focus in/out), side drawer (focus back, opaque head), banner
   (new X), both toasts (new X; the six duplicate legacy-toast copies now call one `JarvisToast`: one timer), the
   dashboard System Monitor panel (new X + Esc). Native `prompt()` x4 and `window.confirm` x1 replaced by `UI.ask` /
   `UI.confirm`.
2. **Confirm cards**: send card unchanged semantics (X/Esc/outside already cancelled), now Tally; **spam-move switch**:
   a confirm when it changes, cancel = nothing saved and the tick goes back; **Gmail Undo** (message / batch / run): a
   confirm each. Calendar create: `UI.confirm`.
3. **Brand tokens** in `theme.css` (raw palette + role tokens; status roles running Live Green, idle Sea Glass, paused
   Lamp, failed Tally; Send/confirm Tally). `10_DOCS/THEME_BRAND_v1128.md` (supersedes THEME_FROM_SITE.md). Every
   colour literal outside theme.css became a token except the website-sample frame's white page (`app.css .appr-frame`).
4. **Type**: Inter 400/600 reading text >= 15 px, line-height 1.5; IBM Plex Mono 500 technical; Big Shoulders Display
   700/900 titles only; Big Shoulders Stencil Display 800 status labels / state chips only. `brand.css` (new, loaded
   last). Fonts vendored with OFL (below).
5. **Marks**: `/favicon.ico` + `/favicon.svg` (pack `web/`), `/icon.svg` = app icon, `jarvis.ico` (tray + shortcut)
   drawn from `svg/drabsnarg-app-icon.svg` at 16/24/32/48/64/256 (`30_SCRIPTS/v1128_make_brand_icon.py`); header mark
   colour on dark, light on light. Copied unchanged into `static/brand/` (5 files; CJ's pack not modified).
6. **Copy**: changed strings below. Humour only in six empty/idle lines, fact first.
7. **CJ's bugs**: send cards self-refresh (Agents tab open: on open, then every 15 s while visible); task rows wrap
   (text >= 16rem); the greyed "Prospecting manager ... Open / Close" ghost = the drawer's see-through sticky head
   (opaque now); "agent card accepted" -> "You accepted spam-filter's proposal: "<title>". Nothing else happens.";
   agent tab row wraps (all 14 tabs reachable).
8. **Layout** at 900 / 1280 / 1920 / 2560: `30_SCRIPTS/v1128_layout_probe.js` on every after-shot: 0 sideways scroll,
   0 cut-off text, 0 chrome overlaps (chrome under an open drawer excluded, expected). Fixed on the way (pre-existing):
   top bar overflow at 900 px; rail icons squeezed to dots at 800 px tall; the Busy line on the legend; toasts on the
   legend.
9. **Centerpiece** (Settings -> Appearance): Sphere (default) | Drabsnarg D (3D), saved on this device
   (`jarvis-centerpiece`), `<html data-centerpiece>`, live via a MutationObserver. The D (`sphere.js`): the three D rings
   of `mark-color.svg` extruded at separate depths (lightest outside), a lit core (unlit material) with its cream dot,
   two merged meshes (per-vertex colours), drawn first without depth writes (every node, line and label draws over it),
   `raycast` disabled (never picked), no fog; its slow sway advances only on frames the sphere draws anyway. Light theme:
   the light mark's colours, half see-through.

## Files touched (20_SRC)

`jarvis_engine/`: planner.py, db.py, caps.py, wrapper.py, trace.py, registry.json (8 sha256 only).
`jarvis_gui/`: server.py (routes: brand files, fonts, brand.css, favicon.svg, jarvis.ico); `static/`: ui.js, app.js,
shell.js, palette.js, settings.js, agent-console.js, approvals.js, system-monitor.js, personal-tasks.js, sphere.js,
busy.js, calls.js, useful-now.js, alerts.js, about.js, doctor.js, memory.js, skills.js, index.html, theme.css, ui.css,
app.css, shell.css, sphere.css, system-monitor.css, fonts.css, **brand.css (new)**, jarvis.ico (redrawn), **brand/**
(5 new), **fonts/** (6 new). `.gitattributes` (+ `static/brand/** -text`).

## Font licences and copied marks (`10_DOCS/THIRD_PARTY.md`, checked by `test_sphere_vendor`)

Inter, Big Shoulders Display, Big Shoulders Stencil Display: SIL OFL 1.1, Google Fonts repository at commit
`6ebe737e44fd64ee736bbc6feed6136a6dbfd222`, fetched once 2026-11-25 into an empty scratch folder; each OFL.txt ships
beside its font; SHA-256 recorded. Manrope stays on disk, unreferenced (removable with CJ's OK). Marks: CJ's own.

## Contrast (`70_LOGS/v1128_contrast.md`, `30_SCRIPTS/v1128_contrast.py`, from theme.css + ui.css)

48 required pairs (24 per theme: body, secondary, faint text on page / surface / glass; status text; button labels;
status dots and focus ring as UI graphics at 3:1): **0 failing**. Shades adjusted because the raw brand colour fails as
TEXT: dark failed/alert text `#FF7A62` (raw Tally on Murk 3.66:1); light: running/accent text `#0A6E44` (core `#0E9F62`
on Cream 2.71:1), dot `#0B8A55`; paused text `#8A5A00` (Lamp 1.50:1), dot `#B87A0A`; failed text `#B8321C` (Tally
2.66:1), dot `#D83A20`; secondary text `#2F5F52` (Sea Glass 1.26:1), idle dot `#4F8574`. The raw colours stay for
fills, dots, the sphere and the mark.

## Changed strings (visible text)

- New confirms: "Turn on moving spam to Gmail Spam?" / "Turn off moving spam to Gmail Spam?" with the fact text (0.9
  confidence floor, max per run, Undo in Gmail Review, Gmail deletes Spam after 30 days / what stays); "Undo this
  message?", "Undo the whole batch?", "Undo this whole run?" (+ "Only these messages change; the result shows here
  when Gmail answers."); "Create this exact event?" / "Create event".
- Forms: "New personal task" / "Task title" / "Next"; "Edit task" (three fields) / "Save task".
- X labels: "Close", "Close menu", "Close Jump to", "Close the System Monitor", "Dismiss this message", "Dismiss this
  notice"; drawer and panel X keep their old labels.
- Card decisions: "You accepted / You declined / You marked done <agent>'s proposal|to-do: "<title>". Nothing else
  happens." (Activity); the button toast "Accepted|Declined|Marked done: "<title>" from <agent>. Nothing else happens."
- Appearance: "Centerpiece", "Sphere", "Drabsnarg D (3D)", "The shape behind the network. The parts, lines and labels
  stay the same in both."
- Humour (empty / idle only; none in alerts, errors, mail, send cards, confirms, permissions):
  "No agents yet. Make one, or ask Jarvis Chat to draft one. The bench is empty and the tools are sharp." /
  "Idle: nothing is running. The model is enjoying the quiet. ..." / "Nothing matches. Try another word; Jarvis knows
  plenty, just not that one." / "No tasks in this view. Enjoy it while it lasts." / "No AI calls yet. The meter reads
  zero." / "No overdue or due-today tasks. A rare, quiet day."
- Status labels now render in uppercase stencil (CSS only; the text is unchanged).

## Confirm-card cancel proof

`40_TESTS/test_v1128_overlays_browser.py` (real Edge, the page's API answered in the browser by fixtures that record
every post): for the send card, the spam-move switch and each of the three Gmail undos, Esc, the X and a click outside
each close the confirm with **no post**; only the explicit button posts (`confirm` / `grant` with `move_spam` /
`undo*`). A cancelled spam-move confirm puts the tick back. Saving Gmail safety with the switch unchanged opens no
confirm. On the v1.1.27 UI (`6f3c60f` copy) 19 of the then 23 checks fail (`70_LOGS/v1128_partA_red_on_6f3c60f.txt`);
on this build 23/23 at 1280 px, and the 900 px subset passes.

## Centerpiece: everything still works, and the cost

- `test_v1128_centerpiece_browser.DModeSelfTest`: the A109 self-test unchanged with `#centerpiece=d` (collapsed,
  everything expanded, the densest hover/keyboard reveal): labels on free spots, the particle on the drawn ribbon,
  every part reachable by Tab. `CenterpieceSwitch`: default sphere; the Settings radio switches live (no reload) and is
  saved; with the D drawn every visible part is picked under the pointer (0 misses); Recenter; Edit layout on/off;
  legend; back to the sphere live.
- `test_v1128_centerpiece_perf.py` (real time, GPU, sphere/d/sphere/d; active = a resize every 300 ms, idle = from
  IDLE_MS + 2 s): focused run `70_LOGS/v1128_centerpiece_perf_focused.json` (Quadro RTX 5000, D3D11):
  | | sphere | D |
  |---|---|---|
  | active fps | 60.0 | 59.35 |
  | active frame time (sphere's stats.frameMs) | 0.43 ms | 0.40 ms |
  | draw calls per frame | 39 | 39 |
  | triangles per frame | 14,246 | 15,646 |
  | idle frames in 8 s | 61.5 | 61.5 |
  | Edge CPU active / idle | 18.2 % / 6.9 % | 21.1 % / 4.6 % |
  | GPU utilisation active / idle (whole card) | 33.6 % / 7.6 % | 36.5 % / 16.7 % |
  CONFIRMED equal: frames (busy and idle), draw calls; frame time within noise. HYPOTHESIS: the CPU / GPU differences
  are noise (CJ used the PC; one D idle GPU sample read 24.6 %); the D does draw 1,400 more triangles. The Full suite's
  own measurement (`70_LOGS/v1128_suite_centerpiece_perf.json`, Quadro D3D11): sphere vs D: active 473.5 vs 474 frames,
  frame 0.36 vs 0.39 ms, draw calls 39 = 39, idle frames 61 = 61, Edge CPU active 19.1 vs 16.1 %, idle 3.9 vs 5.5 %,
  GPU active 23.2 vs 24.1 %, idle 2.8 vs 3.3 %.

## How to run and test

- Focused: `python -B -m unittest test_v1128_partb test_v1128_overlays_browser test_v1128_centerpiece_browser
  test_v1128_centerpiece_perf` from `40_TESTS` (set ProgramFiles vars for Edge).
- Screens: `python -B 40_TESTS/demo_fullrun.py --port 8799`, then `python -B 30_SCRIPTS/v1128_ui_shots.py --port 8799
  --spec 30_SCRIPTS/v1128_ui_shots.json --out <dir> --jpeg 85 --probe 30_SCRIPTS/v1128_layout_probe.js`;
  `python -B 30_SCRIPTS/v1128_compare.py` -> `70_LOGS/v1128_ui/compare.html`.

## Results

| Run | Result | Evidence |
|---|---|---|
| Part B red (old code `3341330`) | 18 tests: 5 failures + 9 errors | `70_LOGS/v1128_partb_red.txt` |
| Part B focused | 229 OK | (commit `3396a05`) |
| Part A red (old UI, copy of `6f3c60f`) | overlays 19 of 23 fail; centerpiece switch + D self-test fail | `70_LOGS/v1128_partA_red_on_6f3c60f.txt` |
| Focused run 1 (all browser + GUI + v1128 + Part B modules) | Ran 785: **3 failures, all real regressions of this build**: Calendar preview never shown (a trailing `//` comment swallowed `box.appendChild(preview)`), Large text no longer scaled the body (brand.css pinned 15 px), rail buttons under the 44 px hit size on short windows. Fixed in `893aa71` | `70_LOGS/v1128_focused.txt` |
| Focused run 2 | **Ran 785, OK (skipped=10)**; Edge on the Quadro (D3D11), 0 fallback | `70_LOGS/v1128_focused2.txt` |
| Registry re-pin `7a2aa9a` | 8 sha256 values only (aitools-watcher, dashboard, acceptance-fixture, prospecting-manager, site-finder, sample-maker, research-agent, searxng) | `git show 7a2aa9a` |
| **ONE Full suite, clean clone of `7a2aa9a`**, NORMAL priority, ProgramFiles set, `python -B` | **Ran 2547, OK (skipped=17), EXIT CODE 0**, 1596 s, 02:13:10-02:40:04 EST. 2547 = 2522 + 25 new. Renderer: ANGLE Quadro RTX 5000 D3D11, 48 Edge runs, 0 fallback | `70_LOGS/v1128_full_clean.txt` (SHA-256 `5CD6680B...3C4F082A`), console `v1128_full_clean_console.txt`, runner `v1128_full_clean.ps1` |
| CPU recorder beside it | 145 samples (10 s); peak CPU 52.4 % (02:14:55, MsMpEng top); worst heartbeat age 16.8 s; **missed live healthz 0 of 145** | `70_LOGS/v1128_suite_cpu.csv` (SHA-256 `4D9B87D0...FD5A050F`), `v1128_suite_cpu_summary.txt` |
| Live after (read-only, `python -B -I`, db `mode=ro`) | healthz 200; failed marks: none active (aitools-watcher, acceptance-fixture, dashboard all `cleared`); failed agent tasks 124 -> 125: task 264, inbox-watcher, `empty_thinking`, scheduled, started 21:58:19 EST (the planning eval ended 21:52:07); two more `agent_failed ... empty_thinking` rows 22:36 and 22:41 EST. HYPOTHESIS: not caused by this build's runs; it is the v1.1.27 planner's blank-answer failure that Part B fixes. Spam-filter (move_spam ON) tasks 263, 265, 266, 268: done/ok | this section |
| Screens | before 51 (copy of `6f3c60f`), after 58 (+7 centerpiece); layout probe on every after-shot: 0 sideways, 0 cut-off, 0 chrome overlaps | `70_LOGS/v1128_ui/compare.html` |

## CONFIRMED vs UNVERIFIED

CONFIRMED: everything above marked so, by the named tests and logs.
UNVERIFIED: the planner change on live mail runs (needs install; settle: after install, inbox-watcher scheduled runs
show 0 `empty_thinking` / `no_answer_twice` over a day, and `trace.queue_wait` reports n > 0); the UI in CJ's own app
window and tray icon (needs install; settle: the step-11 live checks plus CJ's look); the D's GPU cost on a quiet PC.

## Known issues and limitations

- The live inbox-watcher keeps failing with `empty_thinking` on v1.1.27 until this build is installed (see Results).
- Schema 47: a rollback to v1.1.27 goes through the deploy tool's database restore (R3), as for any migration.
- Not given a confirm (outside D137's three): "Don't send", Approve / Reject a sample, Accept / Decline a proposal card,
  "Pause every agent".
- The light-theme D is a soft grey-green: the light mark's outer ring is near-black ink; kept faithful rather than
  recoloured.
- Manrope and the old `static/icon.svg` stay on disk unreferenced (no delete without CJ's OK).
- `70_LOGS/v1128_ui/after_probe_pass1/` is a scratch folder of the first layout pass (git-ignored, not committed).
