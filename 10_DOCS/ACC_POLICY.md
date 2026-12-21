# Autonomy Control Center: policy and threats, before any code

Status: **SUPERSEDED 2026-12-11 by D166 (CJ found it too tight) and `ACC_PLAN.md`.** Kept as the record of the first draft. It becomes a decision when CJ says yes. The same page is the
auditor's checklist. Sources: the permission layer (`permissions.py`, `grants.py`, `caps.py`, `control.py`, v1.1.39), D155, D161, the 2026-11-01 roadmap.

## What it is
One page that shows what Jarvis may do by himself and lets CJ turn it down. Today this is spread over Gmail settings, agent pages, AI
brains, and alerts. It adds no new power: every switch on it already exists, or only makes Jarvis do less.

## Policy
| | Policy | Why |
|---|---|---|
| 1 | **Alone:** read, research, sort mail in ways that can be undone, write drafts and reports, remind CJ, email CJ's own address. Only where CJ has already turned it on | Same as today |
| 2 | **Always asks:** sending to anyone else, spending, deleting for good, posting publicly, new agents, new grants, new mail rules | Hard lines; the page shows them locked, with no switch |
| 3 | **Never:** running code by itself, reading passwords or keys, changing its own limits | Same |
| 4 | **Each area** (mail, research, agents, AI use) is Off, Ask me, or On. "On" never goes past rows 1 to 3 | One idea to learn |
| 5 | **Turning down works at once. Turning up needs CJ, signed in, and a confirm.** Built for full remote control: at the PC first, and from CJ's phone when phone access ships, with the password asked for again each time | CJ wants full remote access in time (project chat, 2026-12-11). A lost or borrowed phone must not be enough to turn Jarvis up |
| 6 | **A limit reached stops that area and tells CJ once.** It never raises itself or switches to a paid service. Limits start where they are today (100 Claude calls a day, Codex 0) | $0 spend |
| 7 | **Nights are the same as days;** quiet hours only hold back notifications | CJ's schedules already run at night and everything allowed can be undone |
| 8 | **One Stop button** stops everything now and stays stopped across a restart until CJ starts it again | |

## What could go wrong, and the test that must exist
| Threat | Required proof |
|---|---|
| An email or web page talks Jarvis into raising a limit | No chat tool, agent tool, MCP tool or grant can reach a Control Center setting (test every path) |
| The page says Off but something still runs | Every switch is read by the code that acts, at the moment it acts; each has a test that flips it mid-run |
| Stop misses a running job, a sub-agent or a timer | Stop during each kind of job: nothing new starts and no mail changes after it |
| Damaged or missing settings | Read as Off |
| An update or rollback turns things back on | An upgrade keeps CJ's values; a rollback comes back paused, as now |
| Someone else's device, or a lost phone, turns something up | The server refuses without CJ's sign-in and a fresh password; until phone access ships it refuses every remote change |
| A hard line gets a switch by accident | Test: no setting changes `ALWAYS_GATED` or `NOT_GRANTABLE` |
| The log shows something other than what happened | Every change and refusal is in the action log: who, when, old value, new value |

## First release
The page, the area switches, Stop, the limits CJ can lower, and the history. Not in it: limits per project, working on project files overnight,
control from a phone (the next release after it, so nothing here may assume CJ is at the PC). Full audit, because it touches protected files (`PROTECTED_FILES.md`).
