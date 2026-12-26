"""Makes the line a closed ticket gets from the client: how long it took from open to close, and what the conversations of
the tabs that held it cost meanwhile. Reads each holder's records and the price table; a tab of the other machine is named
and not counted. `ticket_service.add_tally` writes what this returns.
"""
from __future__ import annotations

from pathlib import Path

from backend._common import config as _config
from backend._common.state import sessions_meta
from backend.jsonl import history, tab_records
from backend.terminal.runner import jsonl_path_for_session
from backend.tickets import ticket_entry, ticket_tally
from backend.tickets.ticket_tally import Cost, Span
from backend.tickets.ticket_view import parse_time
from backend.usage import record_cost


def _records(tab: str) -> list[Path]:
    """The records of a tab: those noted for it, its ended conversations and the one it runs now."""
    now = jsonl_path_for_session(tab)
    found = [*tab_records.of(tab), *(path for path, _base in history.ended(tab) if path is not None),
             *([now] if now is not None else [])]
    return list({str(path): path for path in found if path.is_file()}.values())


def _account_of(tab: str, record: Path) -> str:
    """The tab's account; for a closed tab, the account whose folder of records holds `record` ("" when none does)."""
    meta = sessions_meta.get(tab)
    if meta is not None and meta.account_id:
        return meta.account_id
    return next((account for account in _config.ACCOUNTS
                 if record.is_relative_to(_config.projects_dir_for_account(account))), "")


def _cost_of(holder: str, spans: list[Span], prices: dict | None) -> Cost:
    if ticket_tally.is_elsewhere(holder):
        return Cost(None, note="別の機械")
    if prices is None:
        return Cost(None, note="単価の表が未設定")
    records = _records(holder)
    if not records:
        return Cost(None, note="会話の記録なし")
    spent = record_cost.spent(records, [(span.start, span.end) for span in spans], prices)
    usd = spent.usd
    measure = record_cost.load_usd_per_percent(_config.USAGE_YARDSTICK_PATH, _account_of(holder, records[-1]))
    notes = [f"単価の無い応答 {spent.unpriced} 件を除く"] if spent.unpriced else []
    notes += [f"{model} は {stood_in} の単価で数えた" for model, stood_in in sorted(spent.substituted.items())]
    return Cost(usd, usd / measure if measure else None, "、".join(notes))


def line_of(entries: list[dict], at: str) -> dict | None:
    """The tally line, written at `at`, of a ticket whose lines are `entries`. None when it has no `closed` line."""
    closed = next((entry for entry in reversed(entries) if entry.get("kind") == ticket_entry.CLOSED), None)
    closed_at = parse_time(closed.get("at")) if closed else None
    opened_at = parse_time(entries[0].get("at")) if entries else None
    if closed_at is None or opened_at is None:
        return None
    spans = ticket_tally.holder_spans(entries, closed_at)
    prices = record_cost.load_prices(_config.MODEL_PRICES_PATH)
    costs = {holder: _cost_of(holder, held, prices) for holder, held in ticket_tally.by_holder(spans).items()}
    return ticket_entry.make_entry(ticket_entry.TALLY, ticket_entry.CLIENT_WRITER,
                                   ticket_tally.tally_text(opened_at, closed_at, spans, costs), at=at)
