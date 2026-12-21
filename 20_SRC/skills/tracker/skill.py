from datetime import date

import openpyxl

from core.config import DEFAULT_PROJECT, TEST_TRACKER_PATH
from core.memory import log_event
from skills.base import BaseSkill, SkillInput, SkillResult

_SHEET = "Work Items"
_COLUMNS = (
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
)


class TrackerSkill(BaseSkill):
    name = "tracker"
    description = "Adds a task row to the .xlsx project tracker."

    def can_handle(self, inp: SkillInput) -> bool:
        return "add" in inp.tokens and "tracker" in inp.tokens

    def handle(self, inp: SkillInput) -> SkillResult:
        idx = inp.raw_text.lower().find("tracker")
        title = inp.raw_text[idx + len("tracker"):].lstrip(": ").strip()
        if not title:
            return SkillResult(
                success=False,
                response="What should I add? Try: add tracker: <title>",
            )

        try:
            wb = openpyxl.load_workbook(TEST_TRACKER_PATH)
        except FileNotFoundError:
            return SkillResult(
                success=False,
                response="Test tracker not found. Run 30_SCRIPTS/make_test_tracker.py first.",
            )
        except PermissionError:
            return SkillResult(
                success=False,
                response="The tracker file is open — close it and try again.",
            )

        ws = wb[_SHEET]

        max_num = 0
        for row in ws.iter_rows(min_row=2, values_only=True):
            item_id = row[0]
            if isinstance(item_id, str) and item_id.startswith("T-"):
                try:
                    max_num = max(max_num, int(item_id[2:]))
                except ValueError:
                    pass

        new_id = f"T-{max_num + 1:04d}"

        row_data = {
            "Item ID": new_id,
            "Project": DEFAULT_PROJECT,
            "Type": "Task",
            "Parent Item": None,
            "Title / What needs doing": title,
            "Status": "To Do",
            "Priority": "Medium",
            "Date Added": date.today(),
            "Due Date": None,
            "Notes": None,
        }

        ws.append([row_data[col] for col in _COLUMNS])

        try:
            wb.save(TEST_TRACKER_PATH)
        except PermissionError:
            return SkillResult(
                success=False,
                response="The tracker file is open — close it and try again.",
            )

        log_event("tracker_add", f"{new_id}: {title}")

        return SkillResult(
            success=True,
            response=f"Added {new_id} to the tracker: {title}",
            data=row_data,
        )
