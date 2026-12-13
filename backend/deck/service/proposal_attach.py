"""Put a row a tab made provisional into the proposal of that tab: the one it names, else the tab's of the day. The one place that finds or
makes a proposal, so a tab's rows of a day come to one bundle. Used by `service/item_service.py` and `service/proposal_service.py`.
"""
from __future__ import annotations

import sqlite3

from backend.deck.proposal import EntryKind, Proposal
from backend.deck.rules.proposal_rules import default_name, one_line
from backend.deck.store import proposal_rows


def proposal_of(connection: sqlite3.Connection, now: str, tab: str, name: str | None, reason: str | None) -> Proposal:
    """The open bundle of `tab` named `name` (the day of `now` when no name is given), made when it is not there. A reason given
    replaces the one the bundle held."""
    chosen = (name or "").strip() or default_name(now)
    found = proposal_rows.find_proposal(connection, tab, chosen)
    line = one_line(reason)
    if found is None:
        return proposal_rows.add_proposal(connection, tab, chosen, line, now)
    if line and line != found.reason:
        proposal_rows.set_reason(connection, found.id, line)
        return Proposal(found.id, found.name, found.tab, line, found.created_at)
    return found


def attach_row(connection: sqlite3.Connection, now: str, tab: str, item_id: int, name: str | None, reason: str | None) -> Proposal:
    """Put the provisional row `item_id` into the proposal of `tab` (an entry that is there already is left as it is)."""
    proposal = proposal_of(connection, now, tab, name, reason)
    if proposal_rows.find_entry(connection, proposal.id, EntryKind.ADD, item_id) is None:
        proposal_rows.add_entry(connection, proposal.id, EntryKind.ADD, item_id, {}, now)
    return proposal
