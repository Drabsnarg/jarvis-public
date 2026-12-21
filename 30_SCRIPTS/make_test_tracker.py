"""
One-time script — generates data/test_tracker.xlsx with seed rows.
Run from the project root: python 30_SCRIPTS/make_test_tracker.py
This is a throwaway test copy. Never point this at the live tracker.
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20_SRC"))

from datetime import date
from openpyxl import Workbook
from core.config import TEST_TRACKER_PATH

SHEET_NAME = "Work Items"
COLUMNS = [
    "Item ID",
    "Project",
    "Type",
    "Parent Item",
    "Title / What needs doing",
    "Status",
    "Priority",
    "Date Added",
    "Due Date",
    "Notes",
]
SEED_ROWS = [
    ("T-0001", "Jarvis", "Task", None, "Set up project repository and initial skeleton",       "Done",        "High",   date(2026, 5,  1), None, None),
    ("T-0002", "Jarvis", "Task", None, "Implement core routing loop and I/O interfaces",        "Done",        "High",   date(2026, 5, 10), None, None),
    ("T-0003", "Jarvis", "Task", None, "Build test tracker file and verify skill end-to-end",  "In Progress", "Medium", date(2026, 5, 25), None, None),
]


def main() -> None:
    TEST_TRACKER_PATH.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    ws = wb.active
    ws.title = SHEET_NAME
    ws.append(COLUMNS)
    for row in SEED_ROWS:
        ws.append(list(row))
    wb.save(TEST_TRACKER_PATH)

    print(f"Created: {TEST_TRACKER_PATH}")
    print(f"Sheet:   '{SHEET_NAME}'")
    print(f"Columns: {COLUMNS}")
    print(f"Seed rows: {len(SEED_ROWS)}")


if __name__ == "__main__":
    main()
