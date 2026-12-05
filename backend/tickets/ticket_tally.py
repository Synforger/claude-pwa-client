"""The judgements behind the line a closed ticket gets: which tab held the ticket from when to when (read from its lines),
and the words that say how long it took and what each holder's conversation cost. Pure: no file and no clock. Called by
`ticket_tally_write.py`.
"""
from __future__ import annotations

from datetime import datetime
from typing import NamedTuple

from backend.tickets import ticket_entry
from backend.tickets.ticket_view import parse_time

#: Between a machine's name and a tab's id in the holder of a tab of the other machine
MACHINE_MARK = ":"
MINUTE_SEC = 60
HOUR_MIN = 60
DAY_MIN = 24 * HOUR_MIN


class Span(NamedTuple):
    """A tab held the ticket from `start` to `end`."""

    holder: str
    start: datetime
    end: datetime


class Cost(NamedTuple):
    """What one holder's conversations used while it held the ticket. `usd` is None when it was not counted, and `note`
    says why; `percent` is None when there is no measure for the account."""

    usd: float | None
    percent: float | None = None
    note: str = ""


def holder_spans(entries: list[dict], closed_at: datetime) -> list[Span]:
    """Who held the ticket when: the opener from the first line, then the receiver of every `passed` and `returned` line,
    until `closed_at`. A time no tab held it is left out."""
    if not entries or (start := parse_time(entries[0].get("at"))) is None:
        return []
    holder, spans = str(entries[0].get("tab", "")), []
    for entry in entries[1:]:
        if entry.get("kind") not in (ticket_entry.PASSED, ticket_entry.RETURNED):
            continue
        moved = parse_time(entry.get("at"))
        if moved is None:
            continue
        if holder:
            spans.append(Span(holder, start, moved))
        holder, start = str(entry.get("to", "")), moved
    if holder:
        spans.append(Span(holder, start, closed_at))
    return spans


def is_elsewhere(holder: str) -> bool:
    """Whether the holder is a tab of the other machine."""
    return MACHINE_MARK in holder


def by_holder(spans: list[Span]) -> dict[str, list[Span]]:
    """The spans of each holder, in the order the holders first held the ticket."""
    held: dict[str, list[Span]] = {}
    for span in spans:
        held.setdefault(span.holder, []).append(span)
    return held


def duration_text(seconds: float) -> str:
    minutes = int(max(seconds, 0) // MINUTE_SEC)
    days, minutes = divmod(minutes, DAY_MIN)
    hours, minutes = divmod(minutes, HOUR_MIN)
    if days:
        return f"{days} 日 {hours} 時間"
    return f"{hours} 時間 {minutes} 分" if hours else f"{minutes} 分"


def _money(usd: float, percent: float | None) -> str:
    return f"${usd:.2f}" + (f" (7 日枠の約 {percent:.1f}%)" if percent is not None else "")


def tally_text(opened: datetime, closed: datetime, spans: list[Span], costs: dict[str, Cost]) -> str:
    """The first paragraph is the whole: the time from open to close and the cost counted. Then one line per holder."""
    counted = [cost for cost in costs.values() if cost.usd is not None]
    head = f"かかった時間 {duration_text((closed - opened).total_seconds())}"
    if counted:
        percents = [cost.percent for cost in counted]
        percent = sum(percents) if all(value is not None for value in percents) else None
        head += f" ・ 費用 {_money(sum(cost.usd for cost in counted), percent)}"
        if len(counted) < len(costs):
            head += f" ・ 数えていないタブ {len(costs) - len(counted)}"
    else:
        head += " ・ 費用は数えていません"
    lines = []
    for holder, held in by_holder(spans).items():
        cost = costs.get(holder, Cost(None, note="記録なし"))
        time = duration_text(sum((span.end - span.start).total_seconds() for span in held))
        value = _money(cost.usd, cost.percent) if cost.usd is not None else "数えていません"
        lines.append(f"- {holder} ・ {time} ・ {value}" + (f" ({cost.note})" if cost.note else ""))
    foot = "費用は持っていた間のタブの会話全体で、 同じ間の別の仕事も含みます"
    return "\n\n".join([head, "\n".join(lines), *([foot] if counted else [])])
