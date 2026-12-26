"""The words Deck's tables and rules share: the five levels, the states, the kinds of a link, of a writer and of an event.
They are stored as these strings. Used by every file of `backend/deck/`.
"""
from __future__ import annotations

from enum import StrEnum

# The assignee that stands for the operator (the person who uses Deck), next to a tier's id or another person's name.
OPERATOR = "operator"


class Level(StrEnum):
    """The levels of a row: a goal (a theme) holds themes, milestones, projects and tasks, a project tasks, a task subtasks. A milestone is on an axis of its own: a day by which something is to be done,
    that lower milestones are tied to by a line (`LinkKind.MILESTONE`) and a project by its `parent_id` (the first milestone) or by a line (the later ones). A project sits under a theme or a milestone."""

    MILESTONE = "milestone"
    GOAL = "goal"
    PROJECT = "project"
    TASK = "task"
    SUBTASK = "subtask"


class State(StrEnum):
    """Where a row stands. `PROVISIONAL` is a row that only the operator can confirm; `SOMEDAY` is one with no date and no
    condition, kept so that it is not lost; `REVIEW` is a task or request whose holder put it out for its reviewer to look at."""

    PROVISIONAL = "provisional"
    TODO = "todo"
    DOING = "doing"
    WAITING = "waiting"
    REVIEW = "review"
    SOMEDAY = "someday"
    DONE = "done"
    CANCELLED = "cancelled"


class Health(StrEnum):
    """How a goal or a project is going, set by its owner."""

    ON_TRACK = "on_track"
    AT_RISK = "at_risk"
    LATE = "late"


class LinkKind(StrEnum):
    """`DEPENDS`: the row needs the other one done first. `MILESTONE`: the project or the milestone (`item_id`) works toward the milestone above (`other_id`; a project's first milestone may be its `parent_id` instead); a project may be tied to
    several milestones and a milestone has several projects and lower milestones. `THEME`: the theme, project or milestone (`item_id`) sits under the theme `other_id`, as a second
    or later parent (the first is its `parent_id`)."""

    DEPENDS = "depends"
    RELATED = "related"
    DUPLICATE = "duplicate"
    MILESTONE = "milestone"
    THEME = "theme"


class WriterKind(StrEnum):
    """Who wrote: the operator on the screen, or a tab through its command."""

    HUMAN = "human"
    TAB = "tab"


class EventKind(StrEnum):
    """What a line of the record says happened."""

    CREATED = "created"
    FIELDS_CHANGED = "fields_changed"
    STATE_CHANGED = "state_changed"
    ASSIGNEE_CHANGED = "assignee_changed"
    ESTIMATE_CHANGED = "estimate_changed"
    ACTUAL_CHANGED = "actual_changed"
    DATES_CHANGED = "dates_changed"
    EVIDENCE_CHANGED = "evidence_changed"
    STARTED = "started"
    ANSWERED = "answered"
    REORDERED = "reordered"
    LINK_ADDED = "link_added"
    LINK_REMOVED = "link_removed"
    DEPENDENCY_RESOLVED = "dependency_resolved"
    LABEL_ADDED = "label_added"
    LABEL_REMOVED = "label_removed"
    REVIEWED = "reviewed"
    NOTED = "noted"
    LOGGED = "logged"
    PATROLLED = "patrolled"


class Mark(StrEnum):
    """A warning on a row, the review's among them (`OVERDUE`, `DEADLINE_SOON`, `DATE_SOON`, `WAIT_HAS_CONDITION`, `WAIT_STALE`,
    `SOMEDAY_STALE`) and the weaker `DUE_PASSED` (a due past, with no deadline past). `DEADLINE_SOON` is a deadline within
    3 days, `DATE_SOON` a due within 3 days. A mark is only returned; it never refuses a write."""

    LATE_START = "late_start"
    OVERDUE = "overdue"
    DUE_PASSED = "due_passed"
    DEADLINE_SOON = "deadline_soon"
    DATE_SOON = "date_soon"
    DUE_AFTER_DEADLINE = "due_after_deadline"
    DUE_AFTER_PARENT_DUE = "due_after_parent_due"
    DUE_SLIPPING = "due_slipping"
    TOO_MANY_GOALS = "too_many_goals"
    OPEN_TOO_LONG = "open_too_long"
    SIZE_OFF_GUIDE = "size_off_guide"
    WAIT_HAS_CONDITION = "wait_has_condition"
    WAIT_STALE = "wait_stale"
    SOMEDAY_STALE = "someday_stale"
    NEXT_CHECK_PASSED = "next_check_passed"
    WAITS_ON_OPERATOR = "waits_on_operator"


class Holding(StrEnum):
    """How a row comes to be a tab's in `mine`: it is assigned to the tab's tier, it is a task under a project the tier owns, or it is in
    review and the tier is its reviewer."""

    ASSIGNEE = "assignee"
    OWNER = "owner"
    REVIEWER = "reviewer"


class NoticeKind(StrEnum):
    """Why a tab is told something: its row was blocked and no longer is, the operator's row got an answer, it was given a
    row, or the operator decided a proposal of its or took it back, or rows of its no longer fit the rules (`off_rule`, told once when Deck is deployed), or the operator saw the changes it wrote on its own (with a sentence)
    or put them back, or the machine closed a request it made for the operator because its `done_check` held (`checked`), or a request it made is still open the day after its due (`recheck`: is it still needed), or the operator pressed "did it" on a thing it made for them (`did`), or a row it holds waits and the day it was to be looked at has passed (`next_check`), or what a due day of a row it holds was fitted to has moved (`due_follow`),
    or a row was put out for it to review (`review_asked`), or the reviewer of a row it holds passed it (`review_passed`) or sent it back (`review_fix`)."""

    UNBLOCKED = "unblocked"
    ANSWERED = "answered"
    ASSIGNED = "assigned"
    DECIDED = "decided"
    WITHDRAWN = "withdrawn"
    OFF_RULE = "off_rule"
    SEEN = "seen"
    REVERTED = "reverted"
    CHECKED = "checked"
    RECHECK = "recheck"
    DID = "did"
    NEXT_CHECK = "next_check"
    DUE_FOLLOW = "due_follow"
    DIGEST = "digest"
    REVIEW_ASKED = "review_asked"
    REVIEW_PASSED = "review_passed"
    REVIEW_FIX = "review_fix"


# The states a row leaves its work behind in.
CLOSED_STATES = frozenset({State.DONE, State.CANCELLED})
