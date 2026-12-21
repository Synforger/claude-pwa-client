"""How the screen shows the rows of one page, as a value: the kind of view (table, tree, kanban or gantt), the filters, the sort (two columns at most), the
grouping, the columns left out, how a done row is shown, and whether requests, provisional rows and cancelled rows are shown. Saved by the operator's screen for a
page of a book or of a row (`store/view_rows.py`), read back with the default when none is saved (`rules/view_rules.py`). Used by `rules/`, `store/` and `service/`.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


class ViewKind(StrEnum):
    """The four ways the rows of a page are drawn."""

    TABLE = "table"
    TREE = "tree"
    KANBAN = "kanban"
    GANTT = "gantt"


class ClosedMode(StrEnum):
    """How a done row is shown: left out, gathered at the bottom of the row above it, or left in the flow of the rows by the day it was done."""

    HIDE = "hide"
    BOTTOM = "bottom"
    FLOW = "flow"


@dataclass(frozen=True, slots=True)
class SortKey:
    """One column the rows are sorted by, and whether it runs up (`asc`) or down (`desc`)."""

    column: str
    direction: str = "asc"


@dataclass(frozen=True, slots=True)
class View:
    """`filters` maps the name of a filter (`agent`, `machine`, `book`, `tier` ...) to the values let through, in the order they were chosen; a filter that is not there lets
    everything through. `group` is the column the rows are gathered by (`None` for no grouping). `hidden_columns` are the columns of a table left out."""

    page_key: str
    kind: ViewKind = ViewKind.TABLE
    filters: dict[str, tuple[str, ...]] = field(default_factory=dict)
    sort: tuple[SortKey, ...] = ()
    group: str | None = None
    hidden_columns: tuple[str, ...] = ()
    closed_mode: ClosedMode = ClosedMode.HIDE
    show_requests: bool = True
    show_provisional: bool = False
    show_cancelled: bool = False
