"""What a saved view may hold, and what a page shows when none is saved. Pure: the page key is cut into its book and row, the default view is made, and the fields the
screen sent are turned into a `View` or refused with the codes of what is wrong (`invalid_view:<field>`). Used by `service/view_service.py` and `doors/view_door.py`.
"""
from __future__ import annotations

from typing import Any, Mapping

from backend.deck.refused import Refused
from backend.deck.view import OPEN_LEVEL_NAMES, ClosedMode, SortKey, View, ViewKind

BOOK_PAGE = "book"
ROW_PAGE = "item"
#: A page's sort holds two columns at most (the screen sorts by one and, to break ties, by a second).
SORT_COLUMNS_MAX = 2
SORT_DIRECTIONS = ("asc", "desc")
#: The sizes a view is kept inside, so that a write cannot grow the table without end.
FILTER_NAMES_MAX = 20
FILTER_VALUES_MAX = 200
HIDDEN_COLUMNS_MAX = 30
WORD_LENGTH_MAX = 200
FIELD_NAMES = ("kind", "filters", "sort", "group", "hidden_columns", "closed_mode", "show_requests", "show_provisional", "show_cancelled", "open_levels", "requests_as_cards")


def split_page_key(page_key: str) -> tuple[str, int | None] | None:
    """The book and the row a page key names: `book:<book>` → (book, None), `item:<book>:<id>` → (book, id). `None` for a key that is neither."""
    kind, _, rest = page_key.partition(":")
    if kind == BOOK_PAGE and rest:
        return rest, None
    if kind == ROW_PAGE:
        book, _, digits = rest.rpartition(":")
        if book and digits.isascii() and digits.isdigit():
            return book, int(digits)
    return None


def default_view(page_key: str) -> View:
    """The view of a page nobody saved: a table, done rows left out, requests shown as rows."""
    return View(page_key=page_key)


def view_from_fields(page_key: str, fields: Mapping[str, Any]) -> View:
    """The view the fields make; a field that is left out takes its default. Raises `Refused` with every fault, never part of a view."""
    codes = [f"invalid_view:{name}" for name in fields if name not in FIELD_NAMES]
    base = default_view(page_key)
    values: dict[str, Any] = {}
    for name, read in _READERS.items():
        if name not in fields:
            continue
        try:
            values[name] = read(fields[name])
        except ValueError:
            codes.append(f"invalid_view:{name}")
    if codes:
        raise Refused(codes)
    return View(page_key=page_key, **{**{"kind": base.kind, "filters": base.filters, "sort": base.sort, "group": base.group, "hidden_columns": base.hidden_columns,
                                         "closed_mode": base.closed_mode, "show_requests": base.show_requests, "show_provisional": base.show_provisional,
                                         "show_cancelled": base.show_cancelled, "open_levels": base.open_levels, "requests_as_cards": base.requests_as_cards}, **values})


def _word(value: object) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > WORD_LENGTH_MAX:
        raise ValueError(value)
    return value


def _kind(value: object) -> ViewKind:
    return ViewKind(value)


def _closed_mode(value: object) -> ClosedMode:
    return ClosedMode(value)


def _flag(value: object) -> bool:
    if not isinstance(value, bool):
        raise ValueError(value)
    return value


def _group(value: object) -> str | None:
    return None if value is None else _word(value)


def _filters(value: object) -> dict[str, tuple[str, ...]]:
    if not isinstance(value, dict) or len(value) > FILTER_NAMES_MAX:
        raise ValueError(value)
    kept: dict[str, tuple[str, ...]] = {}
    for name, chosen in value.items():
        if not isinstance(chosen, (list, tuple)) or len(chosen) > FILTER_VALUES_MAX:
            raise ValueError(name)
        kept[_word(name)] = tuple(dict.fromkeys(_word(one) for one in chosen))
    return kept


def _sort(value: object) -> tuple[SortKey, ...]:
    if not isinstance(value, (list, tuple)) or len(value) > SORT_COLUMNS_MAX:
        raise ValueError(value)
    keys = []
    for one in value:
        if not isinstance(one, dict) or set(one) - {"column", "direction"} or one.get("direction", "asc") not in SORT_DIRECTIONS:
            raise ValueError(one)
        keys.append(SortKey(_word(one.get("column")), one.get("direction", "asc")))
    if len({key.column for key in keys}) != len(keys):
        raise ValueError(value)
    return tuple(keys)


def _columns(value: object) -> tuple[str, ...]:
    if not isinstance(value, (list, tuple)) or len(value) > HIDDEN_COLUMNS_MAX:
        raise ValueError(value)
    return tuple(dict.fromkeys(_word(one) for one in value))


def _open_levels(value: object) -> dict[str, bool]:
    """The kinds of row opened at first: goal, project and task, each true or false; a kind that is left out stays at what the screen opens first."""
    if not isinstance(value, dict) or set(value) - set(OPEN_LEVEL_NAMES):
        raise ValueError(value)
    kept = default_view("").open_levels
    for name, opened in value.items():
        kept[name] = _flag(opened)
    return kept


_READERS = {"kind": _kind, "filters": _filters, "sort": _sort, "group": _group, "hidden_columns": _columns, "closed_mode": _closed_mode,
            "show_requests": _flag, "show_provisional": _flag, "show_cancelled": _flag, "open_levels": _open_levels, "requests_as_cards": _flag}
