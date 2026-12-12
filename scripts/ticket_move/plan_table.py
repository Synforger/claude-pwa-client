"""The table a dry run prints: one line for each open ticket, with what would be made and what would be closed. Pure.
Used by `tickets_to_deck.py`.
"""
from __future__ import annotations

import unicodedata
from collections.abc import Sequence

from scripts.ticket_move.move_plan import ATTACH, CREATE, SKIP, MoveOutcome, MovePlan

HEADER = ("票", "題", "状態", "持ち主のタブ", "段", "帳面", "行", "Deck", "票")
TITLE_CHARS = 28
_DOING = {CREATE: ("作る", "閉じる"), ATTACH: ("ある", "閉じる")}


def plan_table(plans: Sequence[MovePlan]) -> str:
    """The plans as an aligned table, then one line that counts them."""
    if not plans:
        return "閉じていない票はありません"
    rows = [HEADER] + [_row(plan) for plan in plans]
    text = _aligned(rows)
    created = sum(plan.action == CREATE for plan in plans)
    attached = sum(plan.action == ATTACH for plan in plans)
    skipped = sum(plan.action == SKIP for plan in plans)
    why = "".join(f"\n  {plan.ticket}: {plan.reason}" for plan in plans if plan.action == SKIP)
    counts = f"票 {len(plans)} 枚: 行を作る {created}・行はある {attached}・移せない {skipped}"
    return f"{text}\n\n{counts}" + (f"\n移せない理由:{why}" if why else "")


def outcome_lines(outcomes: Sequence[MoveOutcome]) -> str:
    """One line for each outcome of `--apply`, then the count of the moved ones."""
    if not outcomes:
        return "移す票はありませんでした"
    lines = [f"{outcome.ticket}  {outcome.result}  " + (f"Deck #{outcome.book}#{outcome.row} へ移した" if outcome.row else outcome.reason)
             for outcome in outcomes]
    moved = sum(outcome.row is not None and outcome.result == "moved" for outcome in outcomes)
    return "\n".join([*lines, "", f"票 {len(outcomes)} 枚: 移した {moved}・残った {len(outcomes) - moved}"])


def _row(plan: MovePlan) -> tuple[str, ...]:
    if plan.action == SKIP:
        return (plan.ticket, _short(plan.title), plan.status, plan.owner_tab or "-", "-", "-", "-", "移せない", "開いたまま")
    row, ticket = _DOING[plan.action]
    deck = f"{row} #{plan.book}#{plan.row}" if plan.row else row
    return (plan.ticket, _short(plan.title), plan.status, plan.owner_tab, plan.tier_id, plan.book, plan.kind, deck, ticket)


def _short(title: str) -> str:
    return title if len(title) <= TITLE_CHARS else title[:TITLE_CHARS - 1] + "…"


def _aligned(rows: Sequence[Sequence[str]]) -> str:
    widths = [max(_width(row[column]) for row in rows) for column in range(len(rows[0]))]
    return "\n".join("  ".join(cell + " " * (width - _width(cell)) for cell, width in zip(row, widths)).rstrip() for row in rows)


def _width(text: str) -> int:
    return sum(2 if unicodedata.east_asian_width(char) in "WF" else 1 for char in text)
