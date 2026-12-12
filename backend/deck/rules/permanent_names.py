"""The standing rows every tab gets: the goal for the daily errands, a project "daily errands (<tab name>)" for
each tab, and a task "waiting on a decision" under it, with the keys that find them again and the text they are made with.
Pure. Used by `service/permanent_service.py` and by the order of `rules/priority_order.py` (the daily goal is last).
"""
from __future__ import annotations

DAILY_GOAL_KEY = "goal:daily"
DAILY_GOAL_TITLE = "日々の用事"
WAITING_TASK_TITLE = "判断待ち"
# What a standing row says it is done by: it never is.
STANDING_DONE_CONDITION = "常設 (閉じない)"
STANDING_PURPOSE = "どの目標にも入らない用事を受ける"
GOAL_ACHIEVED_STATE = "常設 (期日を持たない)"


def tab_project_key(tab_name: str) -> str:
    return f"project:daily:{tab_name}"


def waiting_task_key(tab_name: str) -> str:
    return f"task:waiting:{tab_name}"


def tab_project_title(tab_name: str) -> str:
    return f"{DAILY_GOAL_TITLE} ({tab_name})"


def tab_project_deliverable(tab_name: str) -> str:
    return f"{tab_name} の日々の用事の記録 (Deck)"
