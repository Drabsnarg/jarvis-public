# Handoff YYYY-MM-DD: topic in a few words

<!-- Save as 50_HANDOFF/HANDOFF_<YYYYMMDD>_<topic>.md. At most 80 lines and 6,000 bytes; 40_TESTS/test_handoff_format.py
checks it. Keep every heading and its exact words. Long evidence goes to 70_LOGS or the audit file: link it.
Under "Needs CJ's decision" write None. or one list line per question: the dashboard shows those. Delete this note. -->

## Outcome
- What: one or two sentences.
- Base: `abc1234`. Head: `def5678` on branch `name`.
- Verdict wanted: for example "READY for the full suite and merge".

## Changes
- `path/of/file.py`: what changed and why, one line per file or group.
- Protected file `path`: allowed by D000.

## How to test
```powershell
python -B -m unittest test_name
```

## Proof
| Check | Answer | Label | Evidence, or the test that would settle it |
|---|---|---|---|
| Each "Done means" check of the plan | Yes | CONFIRMED | command, count, log file |

## One-way doors
No. (Or: Yes, and CJ's decision that allows it, by its D-number.)

## Needs CJ's decision
None.

## Open
- Known issue or limit.
- Next single action: who does what.

## Audit findings fixed
Only in a fix round, else delete this part. One line per finding: its number, what changed, the test.
