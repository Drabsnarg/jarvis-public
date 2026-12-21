# Handoff 2026-12-15: v1.1.42 design review r1 fixes (D169)

Branch `feat/v1142-design` (from 2889d50). Fixes every MEDIUM (M1-M5) and LOW L1-L8 of
`60_AUDIT/DESIGN_20261215_v1142_r1.md`. L9 skipped as instructed (scope-consistent, no change this release).
Builder: Claude Code subagent. Reuses UI.btn / UI.confirm / UI.chip and existing classes; no new colours or shapes.

## What changed and why

| Finding | Fix | Files |
|---|---|---|
| M1 Stop everything looked ordinary | `g-btn-danger` on Stop everything, `g-btn-primary` on Start again; `window.confirm` replaced by `UI.confirm({..., danger:true})` (red "Stop everything" button). Start again in the Control Center now asks too, with the same words as the Jarvis menu's Start again confirm. | `static/control-center.js` |
| M2 phone banner hidden under rail/sphere | Banner is `g-panel` + `data-phone-bar`, a fixed layer (z-index 40: above rail 25, top bar 30, drawer 24; below dialogs/scrim 60+). PC: under the top bar, right of the rail. Phone (<=760 px): under the rail row. The script writes its height to `--phone-bar-h` (ResizeObserver + resize) and the drawer and sphere bar start below it, so it covers nothing. Lead text on its own line. All five buttons stay visible (no menu). | `private_access.py` (SESSION_SCRIPT), `static/shell.css` |
| M3 table buttons off-screen | `#control-center-panel .calls-table td` wraps (`white-space: normal; overflow-wrap: break-word`); buttons and chips never wrap. Held-email table: Undo is the FIRST column and the table has 4 columns (Undo, State, To, Email = subject + muted start of text + muted created); it may break long addresses anywhere (`.acc-held` hook class, no new look). | `static/control-center.js`, `static/shell.css` |
| M4 Pause/Resume everything | Renamed Stop everything / Start again in the Jarvis menu, Health, root node Controls, Ctrl K (`palette.js`, ids `pause-all`/`resume-all` kept), confirm titles/text/ok. | `static/controls.js`, `static/palette.js` |
| M5 passphrase vs password | "Jarvis password" in the sign-in page (text and label), PC setup labels, status, all errors (`private_access.py` 66/89/91/462, `runtime.py:1041`), and `holosphere-workspaces.js:87`. Code identifiers unchanged. | `private_access.py`, `runtime.py`, `static/settings.js`, `static/holosphere-workspaces.js` |
| L1 false "on this PC" | Confirm text: "Nothing starts again until you press Start again (on the phone it asks for your Jarvis password)." Same text in both confirms. | `control-center.js`, `controls.js` |
| L2 On/Off colour did nothing, opposite directions | `UI.chip` with `g-warn` for the less-safe state in both tables: area Off, freedom On; held "Not sure it was sent" also a warn chip. Chip text stays "On"/"Off". | `control-center.js` |
| L3 Turn on a freedom with no confirm | `UI.confirm({title:"Turn on <name>?", text: s.what, ok:"Turn on"})` for the on direction only; Turn off stays one click. Help says "(it asks first)". | `control-center.js`, `help.js` |
| L4 Undo sometimes asks | One rule: Undo never asks (it only reverses). Gmail Review's three Undo confirms removed - **this replaces the v1.1.28 D137 rule** ("every Undo is a confirm card"). One style `btn g-btn-sm` for chat, Control Center, Gmail (3), Calendar "Undo event", file inbox "Undo move". Help's Chat guide states the rule. | `settings.js`, `chat.js`, `file-inbox.js`, `control-center.js`, `help.js` |
| L5 technical words | Status is a plain sentence ("Phone access is set up/off. ...", shown as written, no Title-Case); labels "Turn on phone access", "Your Tailscale address (starts with https, ends in .ts.net)" (`test_gui_ui_round` forbids `https://` in page files), "Port for phone access (not the dashboard's port)", "Set your Jarvis password (at least 16 characters)"; typos fixed. | `private_access.py`, `settings.js` |
| L6 free-action sentence differs | "Turning things off, Stop, Undo and chat work at once; anything else asks for your Jarvis password." in the status, PC card, banner and Help. The banner drops "Keys, backups and sign-in settings stay at the PC" (Help still says it) to stay shorter. | `private_access.py`, `settings.js`, `help.js` |
| L7 trusted list ambiguity | "adding to the trusted list". | `help.js` |
| L8 Research button location | "open Read one public page, paste a public address and press [Read page text]". | `help.js` |

Tests changed: `test_control_center_browser.py` (now PC 1280 and phone ~496 px; seeds a held trusted-list email with a long
unbroken address and subject; asserts Stop/Start classes, the red UI.confirm is used and window.confirm is not, every button in
the panel is inside the drawer, Undo is the first cell, Turn on asks and Cancel changes nothing), `test_private_access_browser.py`
(after the step-up, at ~496 px through the real PrivateGuiServer: `elementFromPoint` at the centre of Forget now, Send my next chat
message with my password, Help, Sign out, Sign out everywhere hits that button; a rail button is still hittable; drawer top and
bottom bar are below/clear of the banner), `test_v1128_overlays_browser.py` (`gmail_undo_cancels` -> `gmail_undo_acts_at_once`),
`test_system_monitor_browser.py` and `test_worker_management_browser.py` (renamed labels). `registry.json` repinned.

## How to run

From `40_TESTS`, with ANTHROPIC_BASE_URL removed in the same command:
`env -u ANTHROPIC_BASE_URL python -B -m unittest test_v1142_help test_control_center_browser test_private_access_browser test_private_access test_v1141_phone test_v1142_window test_gui_v02 test_gui_ui_round test_gmail_review_browser test_sphere_controls test_v1128_overlays_browser test_system_monitor_browser test_worker_management_browser test_file_inbox_browser test_a109_sphere_core test_private_activation test_v1142_freedoms test_v1142_trusted test_v1142_nocard`

## CONFIRMED
- The test command above: result recorded in the section "Test result" below.
- Negative check: with the M3 CSS rule removed, `test_turn_mail_off_pc` fails with the Turn off buttons listed outside the drawer.
- Screenshots (not committed) in `70_LOGS/v1142/design_after/` of this clone: `cc_*`, `fr_*` (held email seeded), `stop_*` (the red
  confirm), `help_*`, `banner_*`, `bannerdrawer_*` (banner with the Chat drawer open below it), each `_pc` (1280) and `_phone`.
  As in the review, Edge headless will not go below 496 px, so phone shots are a 496 px layout cut to 390 (text cut on the right
  is that crop), and the "Wrong drive" banner is the temp root. Banner shots use GuiServer + SESSION_SCRIPT with `/private-window`
  stubbed to 540 s so Forget now shows; the browser test above uses the real PrivateGuiServer.
- At ~496 px the banner is about 224 px tall (top 92, bottom 316); the drawer starts at 324 px.

## UNVERIFIED
- A real phone (390 px or narrower) over Tailscale: the banner will be taller there (more wrapping), so the drawer is shorter.
  Settle with: CJ opens the phone page and checks all five banner buttons press and the drawer starts under the banner.
- Light theme.
- Gmail Review Undo against a real Gmail account (the browser test uses a fixture API).

## Test result

CONFIRMED 2026-12-15 on commit with the label fix: the command above ran 349 tests in 296 s, **OK**. (A first run failed only
`test_gui_ui_round.test_one_page_same_origin_only` because a label held `https://`; fixed, then the full run above passed.)

Second run, CONFIRMED after the final label change (".ts.net" hint): every other test module that loads a file this change
touched (selected by grep of 40_TESTS for shell.css, chat.js, file-inbox.js, palette.js, controls.js, settings.js,
holosphere-workspaces, registry.json, repin, SESSION_SCRIPT, private_access, control-center, sphere-bar), plus test_gui_ui_round and
test_system_monitor_browser again: 700 tests in 453 s, **OK (skipped=1)**. Tests run with `python -B` (not `-I`, which cannot import
from 40_TESTS). A grep of static/*.js finds no Undo behind a confirm anywhere.

The Private phone access card screenshot (`phonecard_*`) did not render the card in the GuiServer harness (UNVERIFIED visually);
its new label "Turn on phone access" is checked visible by test_system_monitor_browser.

Deviations beyond the review: Start again in the Control Center now asks first (as the Jarvis menu's Start again already did; on
the phone that is a confirm, then the password). `.acc-held` and `data-phone-bar` are new selector hooks with no new look.

## Known issues / limits
- The banner takes roughly a quarter of a phone screen. If CJ finds that too much, the next step would be collapsing Help /
  Sign out / Sign out everywhere / Send-with-password behind one `UI.menu` and keeping Forget now visible (the menu would need the
  banner's `overflow` left visible); not done, because the task asked for all buttons to be hit-tested in place.
- L4 reverses D137 for Undo: Gmail "Undo the whole batch" / "Undo this whole run" now act on one click.

---

# Round 2: design review r2 fixes (D169/D173)

Merged `origin/feat/v1142-looser` (29c8701: review r2, RESUME rows D172/D173) into `feat/v1142-design` first.
Fixes for `60_AUDIT/DESIGN_20261215_v1142_r2.md` (4 MEDIUM, LOWs L-r2-1, -2, -4; -3 and -5 fall out of M-new-2):

| Finding | Fix | Files |
|---|---|---|
| M-new-1 banner covered the System Monitor X | `body.app #dashboard-monitor { top: calc(100px + var(--phone-bar-h, 0px)) }`; also the status `#banner` (`body.app > .banner`) moves below the bar. The drawer and sphere bar already did. | `static/shell.css` |
| M-new-2 banner too tall | One row, 50 px measured (was 224): a short status (`Password: N min`, title "Password remembered for N more minutes."; `Next message: with password` when armed; else `Phone access`; sign-out errors), [Forget now] while the window is open, and one `UI.menu("Phone ▾")` with Help, Send my next chat message with my password (a toggle: reads `Cancel: send my next chat message with my password` when armed), Sign out, Sign out everywhere (`danger`, red). Lead sentence dropped (Help says it). Exact labels kept. Phone top 94 px (L-r2-5). | `private_access.py` SESSION_SCRIPT, `static/shell.css` |
| M-new-3 Control Center at a 362 px drawer | Areas and New freedoms tables have 3 columns: name with "what On allows" as a muted line under it, Now, button. `th` wraps too. | `static/control-center.js`, `static/shell.css` |
| M-new-4 (D173) Help promised free "turning off" | `phone_policy.FREE_ACTIONS`, exact shapes only: `/api/agents` pause `{action,name,paused:true}` (one agent or `name:"*"`), kill `{action,name,on:true}`, `task_cancel {action,id}`; `/api/gmail mail_rules_switch {action,enabled:false,per_run}`; `/api/calendar {action:"undo"}`. Opposites (resume, kill off, rules on) stay STEP_UP; file-inbox stays PC_ONLY. Help: what is free spelled out, file moves undo only at the PC, where the bar's controls are. | `phone_policy.py`, `static/help.js` |
| L-r2-1 | `JarvisHelp.open(area)` opens and scrolls to that guide; the banner opens "Phone access". | `help.js`, SESSION_SCRIPT |
| L-r2-2 | Gmail Review: one operation's Undo buttons are disabled on press and stay disabled after success (a failure turns them back on). | `settings.js` |
| L-r2-4 | `runtime.py:1041` now "Phone access was not saved. Check your Tailscale address (https, ending in .ts.net), the port, and a Jarvis password of 16 to 128 characters; if this page is old, reload it. Nothing else changed."; card: "Phone access is listening on this PC, port N." / "Phone access is stopped."; "In Tailscale, Serve must point at the port below." | `runtime.py`, `settings.js` |

Tests:
- `test_private_access_browser`: now two runs (≈496 px and 1280 px). Sign out goes through the Phone menu. Hit-tests at the centre:
  Forget now and the Phone button in place, then each of the 4 menu items with the menu open; Sign out everywhere has `g-danger`;
  banner height ≤ 64 px; drawer below the banner; then closes the drawer, opens the dashboard System Monitor, hit-tests its X
  (`#dashboard-monitor > .g-x`), clicks it and checks the panel is hidden.
- `test_control_center_browser`: rows looked up by the name line; Now is `children[1]`; the inside-drawer check runs a second time
  with the drawer set to 362 px wide (left 14, right innerWidth-376), and asserts the width is 362.
- `test_v1142_window`: new `DesignR2TakingPowerAwayIsFree` (each D173 action classifies FREE and goes through with no password and
  no window, logged `step_up=no`; the opposites and a wrong shape still get 403 step_up_required; file-inbox undo PC_ONLY). Agent
  pause / kill ON / task cancel moved out of the window-admits list (they no longer use the window).
- `test_v1128_overlays_browser` `gmail_undo_acts_at_once`: a second press of the same Undo posts nothing.

CONFIRMED: banner 50 px at both widths (phone top 94 bottom 144, drawer top 152; PC top 82 bottom 132, drawer top 140).
Screenshots (uncommitted, `70_LOGS/v1142/design_after/`): `banner_*`, `bannermenu_*` (menu open), `bannermonitor_*`,
`bannerhelp_*`, `bannerdrawer_*`, `cc_*`, `fr_*`.
UNVERIFIED: a real 390 px phone (the 362 px drawer is simulated on a 496 px viewport); the menu's long item wraps to 3 lines at
phone width (visible, pressable in the test).

Round 2 test result, CONFIRMED: from 40_TESTS with ANTHROPIC_BASE_URL removed, `python -B -m unittest` over the round-1 required list,
the round-1 grep-selected list, plus test_v1142_withdraw_inventory, test_v1142_migration and test_v1128_centerpiece_browser:
1065 tests in 794 s, 1 failure: `test_v1142_help.Placement.test_reachable_from_the_phone_page` pinned the old `button('Help'`.
It now pins the menu item `{label:'Help',run:openHelp}` and `JarvisHelp.open('Phone access')`. Rerun of test_v1142_help: OK.
No source changed after the full run.
