# UI inventory, v1.1.28 (D137 Part A item 1)

Every overlay-type element of the dashboard (`20_SRC/jarvis_gui/static`): where it is built, how it opened and closed in
v1.1.27, and what v1.1.28 changed. Scan made read-only by a Sonnet subagent at `f0d76bc` (the v1.1.27 UI), checked and
completed by the builder. Before-screenshots: `70_LOGS/v1128_ui/before/` (51 shots, an exact copy of `6f3c60f`, which
has no UI change). After: `70_LOGS/v1128_ui/after/`. Side by side: `70_LOGS/v1128_ui/compare.html`.

## The close-out rules (item 2) and how they are enforced

One layer stack in `ui.js` (`layerOpen` / `layerClosed` / `xButton`): every overlay carries `data-overlay`, a visible X
(`.g-x`, top right, a real `<button>` with an `aria-label`); ONE Esc handler (window, capture phase) closes the TOP-MOST
layer only; closing returns focus to the element that opened it and restores the scroll position of the scrolling
boxes around that element; backdrops carry `data-overlay="backdrop"` and are removed with their overlay. Toasts and the
banner are passive layers: they never take focus, have their own X, and close on Esc only when nothing else is open.

`40_TESTS/test_v1128_overlays_browser.py` (real Edge) opens each overlay from a focused opener and checks: declared,
X visible / a button / labelled / reachable / top right, Esc closes it, focus returns, no backdrop left; then again
with the X. It also SCANS the page after each overlay opens: any visible fixed/absolute element above the chrome
(z-index > 30) that is not inside a declared overlay fails, and so does any declared overlay without its X.

## Overlays

| # | Overlay | Built in | v1.1.27 (before) | v1.1.28 (after) |
|---|---|---|---|---|
| 1 | Dialog `UI.dialog` (`.g-dialog` + `.g-scrim`) | `ui.js` | "Close" text button (aria-label Close); Esc on document closed the top dialog; scrim click; focus trap; focus back to opener; no scroll restore | X (`.g-x`) top right; layer (Esc from the one handler); scrim = backdrop; focus back AND scroll restored |
| 2 | Confirm `UI.confirm` (small dialog) | `ui.js` | X / Esc / scrim resolved **false** (cancel); OK only on its button | same cancel semantics (tested), OK button now `g-btn-confirm` (Tally) |
| 3 | Command palette (`.pal` + `.pal-scrim`) | `palette.js` | **no X**; Esc in its input; scrim; Tab closed it; focus back | X in its head; layer; scrim = backdrop; focus back unless an item ran |
| 4 | Dropdown menu (`.g-menu`) | `ui.js` (`UI.menu`) | **no X**; Esc only with focus inside; outside click; focus back only on Esc | X top right; layer; focus back to its button on every close |
| 5 | Project panel (`#panel` + `#scrim`) | `index.html`, `app.js` | "Close" text button; Esc; scrim; **no focus in or back** | X; layer; focus moves in and back; `JarvisPanel.open/close` for non-project content |
| 6 | Legacy toast `#toast` | `app.js` + **6 copies** (`alerts`, `about`, `approvals`, `doctor`, `memory`, `skills`) | timer only, **not dismissible**; the copies never cleared the old timer (a newer message could vanish early) | one `JarvisToast` (the copies call it): text + X, passive layer, one timer |
| 7 | Glass toast `#g-toast` | `ui.js` (`UI.toast`) | timer only, **not dismissible** | text + X, passive layer (error 8 s, note 4.5 s) |
| 8 | Side drawer `#drawer` | `index.html`, `shell.js` | "Close" text (aria-label Close the side tab); Esc when nothing else open; **no focus back**; sticky head see-through | X; layer; Esc only when top-most; focus back to the rail button; opaque head |
| 9 | Banner `#banner` | `app.js` | status text, **no close** | text + X (hidden until the text changes), passive layer |
| 10 | Sphere tooltip `#sphere-tip` | `sphere.js` | pointer-driven, `pointer-events: none`, z 3 | unchanged: not an overlay (it follows the pointer and takes no input); below the scan threshold |
| 11 | Sphere bar / note / legend | `index.html`, `sphere.css` | always visible, z 4 | unchanged (page chrome); the Busy line no longer sits on the legend |
| 12 | Dashboard System Monitor panel `#dashboard-monitor` | `system-monitor.js` | toggled by its tab, **no X, no Esc**, no focus handling | X (sticky top right); layer; focus back to its tab |
| 13 | Sphere keyboard ring `.s-kfocus` | `sphere.js` | Esc lets go | unchanged (not an overlay) |
| 14 | Busy / Speed line `.busy-bar` | `busy.js` | fixed bottom right, **z 50, on top of the colour legend** | page chrome: bottom left, z 20 (under drawers), hidden under an open drawer |
| N1 | `window.prompt("Task title")` | `palette.js` | browser dialog: no X, blocks the page | `UI.ask` form dialog (X / Esc / outside = cancel) |
| N2 | 3 x `prompt()` (edit a task) | `personal-tasks.js` | browser dialogs | one `UI.ask` with three fields |
| N3 | `window.confirm` (create a Calendar event) | `settings.js` | browser dialog | `UI.confirm` (X / Esc / outside = cancel) |

## Confirm cards (X, Esc, a click outside = CANCEL; the action needs its own button)

| Action | v1.1.27 | v1.1.28 | Test (`test_v1128_overlays_browser.py`) |
|---|---|---|---|
| Send a send card ("Send this exact message") | `UI.confirm` (cancel-safe) | unchanged semantics; the button and the confirm wear Tally | `send_card_cancels`: Esc, X, outside post nothing; only "Send it" posts `confirm` |
| Spam-move switch (spam-filter, "Save Gmail safety") | **no confirm**: tick + Save applied the grant | a confirm when the switch changes (on or off); cancel = nothing saved and the tick goes back; saving other fields with the switch unchanged needs no confirm | `spam_move_switch_cancels`, `spam_safety_save_without_switch_change_needs_no_confirm` |
| Gmail Review: Undo this message / the whole batch / this whole run | **no confirm**: posted at once | a confirm for each | `gmail_undo_cancels` (all three, three ways each) |
| Calendar event create | native `window.confirm` | `UI.confirm` | (code review; the Calendar browser test drives it) |

Still without a confirm (unchanged, outside the named three; listed for CJ): "Don't send" on a send card (it only
declines), Approve / Reject a website sample, Accept / Decline an agent proposal card, "Pause every agent".

## CJ's 2026-11-25 live-test bugs (item 7)

| Bug | Cause (CONFIRMED in code / screenshots) | Fix | Test |
|---|---|---|---|
| Send-cards list doesn't refresh after a task finishes | `approvals.js` rendered at page load and after a click on a card only | refresh when the Agents tab opens, then every 15 s while it is open and the window is visible; repaint only on change | `send_cards_refresh_by_themselves` |
| Task text and Waiting / Done lists one word per line | `.g-list > li` had no wrap and `.g-grow { min-width: 0 }` let the text shrink to nothing beside fixed buttons | rows wrap; the text keeps at least 16rem; buttons move to the next line (right-aligned) | `long_task_text_is_not_one_word_a_line` (900 px) |
| Stale greyed "Prospecting manager ... Open / Close" over the Agents list | the drawer's sticky head was transparent with a blur, so the list scrolled under it showed through | opaque head with a soft edge | `drawer_head_is_opaque`; screenshot `70_LOGS/v1128_ui/after/drawer_agents.jpg` |
| "agent card accepted" unclear | the Activity list printed the log code `agent_card_accepted` and `name=..,card=N` | "You accepted spam-filter's proposal: <title>. Nothing else happens." (and the button's toast says the same) | `card_decision_says_what_was_accepted` |
| Agent tab row cut off (tab after Schedule hard to reach) | 14 tabs in a sideways-scrolling row with a hidden scrollbar | the row wraps; every tab visible | `every_agent_tab_reachable` (900 and 1280 px) |

## Layout found on the way (item 8; `30_SCRIPTS/v1128_layout_probe.js` on every after-shot)

- Pre-existing: at 900 px the top bar overflowed (status pill on four lines, "Updated" and buttons over the drawer
  title). Below 1100 px "Updated" and the Ctrl K hint hide, Jump to keeps its icon (aria-label), the pill may take two
  short lines.
- Pre-existing: on windows 800 px tall the rail's icons were squeezed to dots. Buttons no longer shrink; they tighten
  under 920 px tall and the rail scrolls if needed.
- The Busy line on the legend (above).

## z-index stack after v1.1.28

sphere stage 1, tip 3, sphere bar / note / legend 4, System Monitor panel 15, footer and Busy line 20, drawer 24, rail
25, top bar 30, banner 35, project scrim 40 / panel 41, toasts 60 (legacy) and 90 (glass), dialog scrim 60 / dialog 61,
palette scrim 70 / palette 71, menu 80 (inside its dialog's stacking context when in one).
