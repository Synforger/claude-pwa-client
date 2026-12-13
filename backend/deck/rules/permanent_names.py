"""The standing rows every tab gets: the goal for the one-off errands ("単発の用事"), a project "one-off errands and decisions
waiting" for each tab (its title does not hold the tab name: the owner is shown by the tier label of the row), and a task
"waiting on a decision" under it, with the keys that find them again and the text they are made with. The keys never change
with the words, so a row is found by `permanent_key`, never by its title. Pure. Used by `service/permanent_service.py`,
`service/standing_words_service.py` and by the order of `rules/priority_order.py` (the one-off goal is last).
"""
from __future__ import annotations

DAILY_GOAL_KEY = "goal:daily"
DAILY_GOAL_TITLE = "単発の用事"
TAB_PROJECT_TITLE = "単発の用事と判断待ち"
# The same words for every tab: the tab it belongs to is the project's owner, shown by the label of its tier.
TAB_PROJECT_DELIVERABLE = f"{TAB_PROJECT_TITLE}の記録 (Deck)"
WAITING_TASK_TITLE = "判断待ち"
# What a standing row says it is done by: it never is.
STANDING_DONE_CONDITION = "常設 (閉じない)"
STANDING_PURPOSE = "どの目標にも入らない用事を受ける"
GOAL_ACHIEVED_STATE = "常設 (期日を持たない)"


def tab_project_key(tab_name: str) -> str:
    return f"project:daily:{tab_name}"


def waiting_task_key(tab_name: str) -> str:
    return f"task:waiting:{tab_name}"


def words_of(permanent_key: str) -> tuple[str, str | None] | None:
    """The title and the deliverable (none for a goal) the standing row of this key is made with now; `None` for a key that is
    not a goal or a project of the standing rows (the waiting task keeps its words)."""
    if permanent_key == DAILY_GOAL_KEY:
        return DAILY_GOAL_TITLE, None
    if permanent_key.startswith(tab_project_key("")):
        return TAB_PROJECT_TITLE, TAB_PROJECT_DELIVERABLE
    return None
