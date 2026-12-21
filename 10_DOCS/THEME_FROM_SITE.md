# Theme from CJ's website (D42)

Source: one read-only fetch on 2026-10-28 of `https://drabsnarg-v05.pages.dev/` (27,461 bytes), its one
stylesheet `/_astro/about.iCul_v5m.css` (39,975 bytes) and `/favicon.svg` (259 bytes). Design
reference only: nothing from the site is loaded at runtime, and no site file is copied into the
release. Values below are read from that stylesheet's `:root` and component rules.

## Palette (the site's `:root`, dark only: `color-scheme: dark`)

| Site token | Value | Jarvis token (`static/theme.css`) | Use |
|---|---|---|---|
| `--bg` | `#101516` | `--bg` | page background |
| `--surface` | `#161c1d` | `--surface` | cards, panels |
| `--surface-raised` | `#1b2324` | `--surface-2` | raised panels, inputs |
| `--border` | `#2b3435` | `--border` | every 1px rule |
| `--text` | `#eff2ef` | `--text` | headings, values |
| `--muted` | `#a1adab` | `--muted` | body text |
| `--faint` | `#82928e` | `--faint` | labels, section numbers |
| `--accent` | `#b5e8c4` | `--accent` | mint: active, links, focus ring |
| `--accent-dark` | `#1c3228` | `--accent-bg` | active chip and hover fill |
| `--warm` | `#d9c59a` | `--warm` | "planned" ring; Jarvis uses it for paused (amber) |
| (status-completed) | `#b8d6f3` | `--info` | completed / info |
| (button-primary text) | `#13221a` | `--on-accent` | text on the mint button |
| (card hover border) | `#6a8474` | `--border-hover` | hover border |
| (launch-link border) | `#4b6056` | `--border-accent` | outlined accent button |
| (grid lines) | `#a8c9bc04` | `--grid-line` | the hero's 60 px grid (D42's holoscape grid; the D45 sphere uses the dot grid behind it) |
| (diagram dots) | `#647e6d36` | `--dot-grid` | the diagram canvas's 16 px dot grid |

Not on the site, added for Jarvis states and kept in the same family: `--red: #f08c84`
(failed), `--amber: #d9c59a` (= warm, paused), `--green: #b5e8c4` (= accent, running),
`--grey: #5d6a67` (stopped / off).

## Typography

- Site: `--font: "Manrope Variable", sans-serif` (body 15px, line-height 1.75; headings weight 600,
  letter-spacing -0.045em) and `--mono: "IBM Plex Mono", monospace` (labels 9-11px, letter-spacing
  0.04-0.13em, uppercase eyebrows).
- **D46 (2026-10-29): Jarvis uses the site's own fonts, vendored.** Manrope (variable, 200-800) and IBM
  Plex Mono (400, 500) are under the SIL Open Font License 1.1, so the font files ship in the release
  with their OFL.txt beside them (`static/fonts/`, declared in `static/fonts.css`); the source, commit
  and SHA-256 of each file are in `10_DOCS/THIRD_PARTY.md`. The system stacks stay as fallbacks:
  `--font: "Manrope", "Segoe UI Variable Text", ...`; `--mono: "IBM Plex Mono", "Cascadia Mono", ...`.
- (Superseded, D42, 2026-10-28: system stacks only, because the OFL text could not be fetched within
  that round's one allowed fetch.)

## Spacing, radius, shape

- `--radius: 8px` (cards, panels); buttons and chips 5px (`.button`), tags 3px.
- Section padding 85px, section heads 35px below; cards 25px padding, 19px grid gap.
- 1px borders everywhere; hover lifts cards by -3px with `--border-hover`.
- Focus: `outline: 2px solid var(--accent); outline-offset: 5px`.
- Transitions 0.18-0.2s on color, background, border, transform; `prefers-reduced-motion` honoured.

## Components mapped

- **Status** (`.status`): 9px mono, a 5px dot. Active = accent dot and text; planned = warm ring;
  completed = `#b8d6f3`. Jarvis node states: running = accent (filled, live glow); scheduled / idle
  = accent ring (calm); stopped / off = grey, dim; paused = warm (amber); failed = red; not mounted
  = dashed ring.
- **Chips / tags** (`.tags > span`): 9px mono, 1px border, 4px 7px padding, 3px radius; active subnav
  chip = `--accent-bg` fill, `#607d67` border, accent text.
- **Buttons**: primary = accent fill with `#13221a` text; secondary = 1px border, `--surface` on hover;
  outlined accent = `#4b6056` border, accent text (`.launch-link`).
- **Cards** (`.project-card`): `--surface`, 1px border, 8px radius, mono category line, 20px title.
- **Info panel** (`.info-panel`): `--surface`, 25px padding, `dt` 9px mono uppercase `--faint`.
- **Note** (`.note`): `#1b2820` fill, `#425347` border, `#bdcdbf` text.

## Navigation and the numbered-section pattern

- Header: 92px, 1px bottom border; brand = a mint-outlined hexagon mark + bold name, letter-spacing
  0.055em; nav links 12px `--muted`, the active one `--text` with a 15x2px accent underline.
- Sections open with an **eyebrow**: `<span class="section-number">01 /</span> TITLE`: 10px mono,
  letter-spacing 0.13em, uppercase, accent; the number in `--faint`. Sections are numbered 01, 02,
  03, 04 down the page; Jarvis numbers its drawer sections the same way (01 / NOTIFICATIONS ...).
- The brand mark (favicon): a hexagon-like outline `M12 9h12l12 8v14l-12 8H12V9Z` in accent with a
  filled inner shape. Jarvis draws its own mark in the same style (not a copy of CJ's logo).

## CSS custom properties (as shipped in `20_SRC/jarvis_gui/static/theme.css`)

```css
:root, :root[data-theme="dark"] {
  --bg: #101516; --surface: #161c1d; --surface-2: #1b2324; --border: #2b3435;
  --border-hover: #6a8474; --border-accent: #4b6056; --text: #eff2ef; --muted: #a1adab;
  --faint: #82928e; --accent: #b5e8c4; --accent-bg: #1c3228; --on-accent: #13221a;
  --warm: #d9c59a; --info: #b8d6f3; --green: #b5e8c4; --amber: #d9c59a; --red: #f08c84;
  --grey: #5d6a67; --grid-line: #a8c9bc0a; --dot-grid: #647e6d36; --radius: 8px;
  --font: "Manrope", "Segoe UI Variable Text", "Segoe UI", system-ui, sans-serif;
  --mono: "IBM Plex Mono", "Cascadia Mono", Consolas, monospace;
}
```

## Embeddable later (not built now)

The frontend is static files plus same-origin JSON calls, themed only through these tokens. The
new modules read an API base from `<meta name="jarvis-api-base">` (empty = same origin), and the page
holds no secrets beyond the per-start write token the local server injects. Showing it inside CJ's
website would need a separate, audited decision on remote access; nothing for that is built here.
