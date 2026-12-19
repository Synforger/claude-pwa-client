"""Filling the actuals of a row that is being done from the cost records of the conversations it was worked in: the head's %
is what the conversations of the tab that took the row up cost in the stretch (`rules/actual_span.py`), the children's % what the child
tabs it opened in the stretch (and theirs) cost, the hours the time that tab answered in it. The cost in dollars is divided by the dollars that
make 1% of the window of the account that pays it (`doors/yardstick.py`, the tier that holds the row), so what is written is a % and never dollars. Only the values the done
was given none for are filled, so a value that was given wins, and each is a line of the record that says it was filled in by
itself. When a value cannot be counted (no record, no price table, no yardstick for the account, an answer with no price, a record in the stretch whose parent is
not known) nothing is written for it and the reason is a code (`actuals_not_filled:<reason>`) that is added to the refusal that
follows. Reads the conversation records and the price table; called by `routes/deck.py` and `routes/deck_operator.py`.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Iterable, NamedTuple

from backend._common import config as _config
from backend.deck.doors.yardstick import Yardstick
from backend.deck.item import ACTUAL_FIELDS
from backend.deck.refused import Refused
from backend.deck.rules import actual_span
from backend.deck.rules.actual_span import WorkSpan
from backend.deck.rules.dates import parse_time
from backend.deck.rules.outlook_window import holder_of
from backend.deck.rules.required_fields import entry_value_problems
from backend.deck.service import item_service, read_service
from backend.deck.service.change_result import ChangeResult
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.store.scale import Scale
from backend.deck.vocabulary import State
from backend.deck.writer import Writer
from backend.jsonl import history, jsonl_watcher, tab_records
from backend.usage import record_cost

logger = logging.getLogger(__name__)

CODE = "actuals_not_filled"
PCT_DECIMALS = 4
HOURS_DECIMALS = 4


@dataclass
class _Counted:
    """What the stretches of one done add up to. A value is None when it could not be counted, and `why` says why (by field)."""

    head_cost: float | None = 0.0
    children_cost: float | None = 0.0
    hours: float | None = 0.0
    why: dict[str, str] = field(default_factory=dict)


class Fill(NamedTuple):
    """What the cost records give for a done: `values` (`{actual field: value}`) for the actuals it was given none for that
    could be counted, and `reasons` (`actuals_not_filled:<why>`) for those that could not."""

    values: dict[str, float]
    reasons: list[str]


def done_with_fill(database: DeckDatabase, writer: Writer, item_id: int, *, evidence: str | None = None, at: str | None = None) -> ChangeResult:
    """Move the row to done, the actuals it was given none for counted first from the records (outside the transaction, so that the
    file is held only for the write) and written in the same transaction as the move: a done that is refused for any reason leaves
    no value and no line of the record behind. A refusal for a missing actual says in its codes why the value could not be
    filled."""
    stamped = database.stamp(at)
    fill = fill_values(database, item_id, at=stamped)
    try:
        return item_service.move_state(database, writer, item_id, State.DONE, evidence=evidence, filled=fill.values, at=stamped)
    except Refused as error:
        if fill.reasons and any(code.startswith("missing_field:actual_") for code in error.codes):
            raise Refused([*error.codes, *fill.reasons]) from error
        raise


def fill_values(database: DeckDatabase, item_id: int, *, at: str | None = None) -> Fill:
    """Count the actuals the done of the row `item_id` at `at` was given none for. Reads only; nothing is written."""
    item = read_service.get_item(database, item_id)
    if item is None:
        return Fill({}, [])
    missing = [code.split(":", 1)[1] for code in entry_value_problems(item.with_changes(state=State.DONE))
               if code.startswith("missing_field:actual_")]
    if not missing:
        return Fill({}, [])
    starts = actual_span.start_points(read_service.events_of(database))
    done_at = parse_time(database.stamp(at))
    spans = actual_span.work_spans(starts, item_id, done_at) if done_at is not None else []
    if not spans:
        return Fill({}, [f"{CODE}:no_stretch"])
    prices = record_cost.load_prices(_config.MODEL_PRICES_PATH)
    if prices is None:
        return Fill({}, [f"{CODE}:no_price_table"])
    counted = _count(spans, prices)
    items = read_service.list_items(database)
    scales = Yardstick.read().scales_of(holder_of(item, {row.id: row for row in items}))
    head_pct = _pct_of(counted, "actual_head_pct", counted.head_cost, scales.head)
    children_pct = _pct_of(counted, "actual_children_pct", counted.children_cost, scales.children)
    values = {"actual_head_pct": head_pct, "actual_children_pct": children_pct, "actual_hours": counted.hours}
    found = {name: round(value, PCT_DECIMALS if name.endswith("_pct") else HOURS_DECIMALS)
             for name, value in values.items() if name in missing and value is not None}
    return Fill(found, [f"{CODE}:{counted.why[name]}" for name in ACTUAL_FIELDS if name in missing and name not in found and name in counted.why])


def _pct_of(counted: _Counted, name: str, cost: float | None, scale: Scale) -> float | None:
    """`cost` as a % of the window of `scale`; `None` when it was not counted (its reason is in `counted.why` already) or when the
    yardstick does not give the scale, which is then the reason of the field `name`."""
    if cost is None:
        return None
    pct = scale.pct_of(cost)
    if pct is None:
        counted.why[name] = "no_yardstick"
    return pct


def _count(spans: list[WorkSpan], prices: dict) -> _Counted:
    counted = _Counted()
    for span in spans:
        head = _head_records(span.tab)
        if not head:
            counted.head_cost = counted.hours = None
            counted.why.update(actual_head_pct="no_record", actual_hours="no_record")
        else:
            cost, unpriced = record_cost.spent(head, [(span.start, span.end)], prices)
            if unpriced:
                counted.head_cost = None
                counted.why["actual_head_pct"] = f"unpriced_answers:{unpriced}"
            elif counted.head_cost is not None:
                counted.head_cost += cost
            if counted.hours is not None:
                counted.hours += actual_span.worked_hours(_answer_times(head), span)
        _count_children(counted, span, prices)
    return counted


def _count_children(counted: _Counted, span: WorkSpan, prices: dict) -> None:
    family = tab_records.descendants_of(span.tab)
    known = {row.tab for row in family}
    unplaced = {row.path for row in tab_records.unplaced()
                if row.tab != span.tab and row.tab not in known and _created_in(row.path, span)}
    if unplaced:
        counted.children_cost = None
        counted.why["actual_children_pct"] = f"unplaced_records:{len(unplaced)}"
        return
    by_tab: dict[str, list[Path]] = {}
    for row in family:
        by_tab.setdefault(row.tab, []).append(row.path)
    included = [path for paths in by_tab.values() if any(_created_in(path, span) for path in paths) for path in paths]
    cost, unpriced = record_cost.spent([path for path in included if path.is_file()], [(span.start, span.end)], prices)
    if unpriced:
        counted.children_cost = None
        counted.why["actual_children_pct"] = f"unpriced_answers:{unpriced}"
    elif counted.children_cost is not None:
        counted.children_cost += cost


def _head_records(tab: str) -> list[Path]:
    """The records of every conversation of `tab`: those noted for the tab, its ended conversations and the one it runs (a tab
    changes its conversation at a rollover, so the stretch of a row may run through several)."""
    now = jsonl_watcher.get_jsonl_for(tab)
    found = [*tab_records.of(tab), *(path for path, _base in history.ended(tab) if path is not None), *([now] if now is not None else [])]
    return list({str(path): path for path in found if path.is_file()}.values())


def _created_in(record: Path, span: WorkSpan) -> bool:
    """Whether the first line of `record` that has a time falls in the stretch: the tab was opened in it."""
    try:
        if record.stat().st_mtime < span.start.timestamp():
            return False
    except OSError:
        return False
    first = _first_time(record)
    return first is not None and span.start <= first < span.end


def _first_time(record: Path) -> datetime | None:
    try:
        with record.open(encoding="utf-8") as handle:
            for line in handle:
                try:
                    stamp = json.loads(line).get("timestamp")
                except (ValueError, AttributeError):
                    continue
                if (moment := parse_time(stamp if isinstance(stamp, str) else None)) is not None:
                    return moment
    except OSError:
        logger.info("record not read for its first time: %s", record, exc_info=True)
    return None


def _answer_times(records: Iterable[Path]) -> list[datetime]:
    """The times of the answers the records hold, each answer once (a resumed conversation copies lines)."""
    seen: set[str] = set()
    found: list[datetime] = []
    for record in records:
        try:
            with record.open(encoding="utf-8") as handle:
                for line in handle:
                    if '"assistant"' not in line:
                        continue
                    try:
                        row = json.loads(line)
                    except ValueError:
                        continue
                    message = row.get("message")
                    if row.get("type") != "assistant" or not isinstance(message, dict) or message.get("id") in seen:
                        continue
                    moment = parse_time(row.get("timestamp") if isinstance(row.get("timestamp"), str) else None)
                    if moment is not None:
                        seen.add(message.get("id"))
                        found.append(moment)
        except OSError:
            logger.info("record not read for its answers: %s", record, exc_info=True)
    return found
