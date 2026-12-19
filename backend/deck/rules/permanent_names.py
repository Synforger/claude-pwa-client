"""The keys of the standing rows that books made before still hold: the goal for the one-off errands, the project of each tab and its
waiting task. Deck no longer makes them (a row is made with a real parent, or with none), so a row is found by its key only to leave it
as it is: it sorts last among the goals (`rules/hand_position.py`), asks for no dates and no estimates, and follows a renamed tier
(`cli/retier_deck_standing.py`). The keys never change with the words. Pure.
"""
from __future__ import annotations

DAILY_GOAL_KEY = "goal:daily"


def tab_project_key(tab_name: str) -> str:
    return f"project:daily:{tab_name}"


def waiting_task_key(tab_name: str) -> str:
    return f"task:waiting:{tab_name}"
