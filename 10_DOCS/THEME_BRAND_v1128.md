# Jarvis theme: CJ's Drabsnarg brand (v1.1.28, D137)

Supersedes `10_DOCS/THEME_FROM_SITE.md` (the v1.1.x tokens taken from CJ's website). Source: CJ's brand pack
`drabsnarg-brand-identity-v1.2` (README.txt: colours, type, the mark). The tokens below are `theme.css`, word for word;
`40_TESTS/test_gui_ui_round.py` checks that every dark token in the block equals `theme.css`.

## Colour roles

| Role | Dark theme | Light theme | Notes |
|---|---|---|---|
| Background | Deep Water `#0B1A18` | Cream `#ECE5D2` | |
| Surfaces | Murk `#163B35` | `#F7F3E8` | glass panels are translucent Murk (dark) / cream (light) |
| Text | Cream `#ECE5D2` | ink `#0B1A18` | |
| Secondary text / idle | Sea Glass `#A8D8C0` | `#2F5F52` (text), `#4F8574` (idle dot) | Sea Glass on Cream is under 2:1 |
| Running / healthy, sphere core | Live Green `#3DF0A0` | core `#0E9F62`; text `#0A6E44`; dot `#0B8A55` | `#0E9F62` is the mark's core on light |
| Paused / warning | Lamp `#F5B040` | text `#8A5A00`; dot `#B87A0A` | Lamp on Cream is 1.5:1 |
| Failed / alert | Tally `#FF4A2E` fills; text `#FF7A62` | text `#B8321C`; fill `#D83A20` / Tally | Tally text on Murk is 3.6:1 |
| Send and every confirming button | Tally `#FF4A2E`, Deep Water text | Tally, ink text | 5.3:1 |

Contrast for every text pair, both themes: `70_LOGS/v1128_contrast.md` (`30_SCRIPTS/v1128_contrast.py`).

## Type

Inter 400/600 (reading text, 15 px or more, line-height 1.5); IBM Plex Mono 500 (digests, IDs, hashes, logs, model
names); Big Shoulders Display 700/900 (page and panel titles only); Big Shoulders Stencil Display 800 (small status
labels and tags only). All vendored in `static/fonts` with their OFL licences (`10_DOCS/THIRD_PARTY.md`).

## Tokens (dark)

```css
--deep-water: #0B1A18;
--murk: #163B35;
--cream: #ECE5D2;
--sea-glass: #A8D8C0;
--live-green: #3DF0A0;
--lamp: #F5B040;
--tally: #FF4A2E;
--core-light: #0E9F62;
--ink: #0B1A18;
--ring-1: #A8D8C0;
--ring-2: #6FA894;
--ring-3: #477C6C;
--ring-1-light: #0B1A18;
--ring-2-light: #1F4D45;
--ring-3-light: #4F8574;
--bg: var(--deep-water);
--bg-grid: #10241F;
--surface: var(--murk);
--surface-2: #1B4740;
--border: #2C5A50;
--border-hover: #5E9C86;
--border-accent: #3E7A68;
--text: var(--cream);
--muted: var(--sea-glass);
--faint: #8FBFA8;
--accent: var(--live-green);
--accent-bg: rgba(61, 240, 160, 0.12);
--on-accent: var(--deep-water);
--warm: var(--lamp);
--info: var(--sea-glass);
--green: var(--live-green);
--amber: var(--lamp);
--red: #FF7A62;
--st-running: var(--live-green);
--st-idle: var(--sea-glass);
--st-paused: var(--lamp);
--st-failed: var(--tally);
--send: var(--tally);
--on-send: var(--deep-water);
--core: var(--live-green);
--grey: #5E7F74;
--grid-line: rgba(168, 216, 192, 0.04);
--dot-grid: rgba(168, 216, 192, 0.16);
--radius: 8px;
--green-bg: rgba(61, 240, 160, 0.12);
--amber-bg: rgba(245, 176, 64, 0.14);
--red-bg: rgba(255, 74, 46, 0.14);
--shadow: 0 15px 70px rgba(0, 0, 0, 0.18);
--code-bg: #08130F;
--font: "Inter", "Segoe UI Variable Text", "Segoe UI", system-ui, sans-serif;
--mono: "IBM Plex Mono", "Cascadia Mono", Consolas, monospace;
--display: "Big Shoulders Display", "Inter", "Segoe UI", sans-serif;
--stencil: "Big Shoulders Stencil Display", "Big Shoulders Display", "Inter", sans-serif;
--top-h: 64px;
--rail-w: 132px;
--drawer-w: min(600px, calc(100vw - 152px));
--ui-text: 1rem;
--ui-support: 0.9375rem;
--ui-control: 0.9375rem;
--ui-hit: 2.75rem;
--s1: 4px;
--s2: 8px;
--s3: 12px;
--s4: 16px;
--s5: 24px;
--r-sm: 6px;
--r-md: 10px;
--r-lg: 14px;
--edge: #7FB09C;
--ev-alert: var(--tally);
--ev-heartbeat: var(--live-green);
--ev-data: var(--sea-glass);
--ev-ai: var(--lamp);
--plate: rgba(11, 26, 24, 0.84);
--plate-border: rgba(168, 216, 192, 0.20);
--mark-ring-1: var(--ring-1);
--mark-ring-2: var(--ring-2);
--mark-ring-3: var(--ring-3);
--mark-core: var(--live-green);
--mark-dot: var(--cream);
```

## Tokens (light)

```css
--bg: var(--cream);
--bg-grid: #E3DBC5;
--surface: #F7F3E8;
--surface-2: #F1EBDB;
--border: #CFC6AE;
--border-hover: #4F8574;
--border-accent: #7FA898;
--text: var(--ink);
--muted: #2F5F52;
--faint: #46695C;
--accent: #0A6E44;
--accent-bg: rgba(14, 159, 98, 0.12);
--on-accent: var(--cream);
--warm: #8A5A00;
--info: #2F5F52;
--green: #0A6E44;
--amber: #8A5A00;
--red: #B8321C;
--grey: #7A8A80;
--grid-line: rgba(11, 26, 24, 0.05);
--st-running: #0B8A55;
--st-idle: #4F8574;
--st-paused: #B87A0A;
--st-failed: #D83A20;
--send: var(--tally);
--on-send: var(--ink);
--core: var(--core-light);
--dot-grid: rgba(11, 26, 24, 0.13);
--code-bg: #EFE8D6;
--shadow: 0 15px 60px rgba(11, 26, 24, 0.10);
--green-bg: rgba(14, 159, 98, 0.10);
--amber-bg: rgba(138, 90, 0, 0.10);
--red-bg: rgba(184, 50, 28, 0.10);
--edge: #4F8574;
--ev-alert: #D83A20;
--ev-heartbeat: var(--core-light);
--ev-data: #2F5F52;
--ev-ai: #B87A0A;
--plate: rgba(247, 243, 232, 0.92);
--plate-border: rgba(11, 26, 24, 0.18);
--mark-ring-1: var(--ring-1-light);
--mark-ring-2: var(--ring-2-light);
--mark-ring-3: var(--ring-3-light);
--mark-core: var(--core-light);
--mark-dot: var(--cream);
```
