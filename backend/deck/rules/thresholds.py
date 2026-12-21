"""The numbers of days and hours that the order of what to do, the marks and the review share, in one place. Used by `rules/priority_order.py`, `rules/marks.py`, `rules/health_advice.py` and `rules/actual_span.py`.
"""
from __future__ import annotations

# A deadline or due this many days ahead puts a row above the others (the order) and marks it (`DEADLINE_SOON` for a
# deadline, `DATE_SOON` for a due).
DATE_SOON_DAYS = 3
# More open goals than this and every open goal is marked (a standing goal is not counted).
OPEN_GOALS_MAX = 7
# A task open longer than this many days is marked.
OPEN_DAYS_MAX = 3
# A waiting row that has not changed for this many days is marked for the review, and a row put away as `someday`
# after this many.
WAIT_STALE_DAYS = 5
SOMEDAY_STALE_DAYS = 14
# Two answers of a conversation more than this many minutes apart are not one stretch of work: the hours of a row counted from
# its conversation (`rules/actual_span.py`) take at most this much for the time between two answers.
ACTIVE_GAP_MAX_MINUTES = 10
# The sizes given as a guide: a task is half a day to two days of work, a project a few days to two weeks, a goal
# two weeks to three months. A row outside its guide is marked so that its content is looked at again (it is not cut).
WORK_HOURS_PER_DAY = 8.0
TASK_HOURS_MIN = WORK_HOURS_PER_DAY / 2
TASK_HOURS_MAX = WORK_HOURS_PER_DAY * 2
PROJECT_DAYS_MIN, PROJECT_DAYS_MAX = 3, 14
GOAL_DAYS_MIN, GOAL_DAYS_MAX = 14, 92
# A due day pushed later this many times, or by more than this many days all together, marks the row as slipping (`DUE_SLIPPING`):
# the pushes are free (a tab moves a due day by itself), so the record is what keeps count.
DUE_SLIP_COUNT = 3
DUE_SLIP_DAYS_MAX = 7
# A project with more open tasks than this, one of which has no label, is told to its owner (`rules/labels_wanted.py`): the labels are what gather the tasks of a project that grew.
LABELS_WANTED_OVER = 10
