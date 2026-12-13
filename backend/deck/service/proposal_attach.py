"""Put a row a tab made provisional into the proposal of that tab: the one it names, else the tab's of the day. The one place that finds or
makes a proposal, so a tab's rows of a day come to one bundle. A bundle a tab makes with a command has to come with its three texts (what it
does, why, the conversation it came out of); the second row put into it needs none. Used by `service/item_service.py` and
`service/proposal_service.py`.
"""
from __future__ import annotations

import sqlite3

from backend.deck.proposal import EntryKind, Proposal, ProposalWords
from backend.deck.refused import Refused
from backend.deck.rules.proposal_rules import default_name, missing_words, one_line
from backend.deck.store import proposal_rows
from backend.deck.writer import Writer


def proposal_of(connection: sqlite3.Connection, now: str, writer: Writer, name: str | None, words: ProposalWords | None = None, *,
                require: bool = False) -> Proposal:
    """The open bundle of the tab `writer` named `name` (the day of `now` when no name is given), made when it is not there, with the tier
    of the writer. A text given replaces the one the bundle held. With `require`, a bundle that is not there yet is not made without all
    three texts (`Refused` with the code of each that is missing)."""
    chosen = (name or "").strip() or default_name(now)
    given = words or ProposalWords()
    reason, summary, context = one_line(given.reason), one_line(given.summary), (given.context or "").strip()
    found = proposal_rows.find_proposal(connection, writer.id, chosen)
    if found is None:
        if require and (problems := missing_words(summary, reason, context)):
            raise Refused(problems)
        return proposal_rows.add_proposal(connection, writer.id, chosen, now, reason=reason, summary=summary, context=context, tier=writer.tier or "")
    kept = {"reason": reason or found.reason, "summary": summary or found.summary, "context": context or found.context}
    if kept == {"reason": found.reason, "summary": found.summary, "context": found.context}:
        return found
    proposal_rows.set_words(connection, found.id, **kept)
    return Proposal(found.id, found.name, found.tab, kept["reason"], found.created_at, kept["summary"], kept["context"], found.tier)


def attach_row(connection: sqlite3.Connection, now: str, writer: Writer, item_id: int, name: str | None, words: ProposalWords | None = None, *,
               require: bool = False) -> Proposal:
    """Put the provisional row `item_id` into the proposal of the tab `writer` (an entry that is there already is left as it is)."""
    proposal = proposal_of(connection, now, writer, name, words, require=require)
    if proposal_rows.find_entry(connection, proposal.id, EntryKind.ADD, item_id) is None:
        proposal_rows.add_entry(connection, proposal.id, EntryKind.ADD, item_id, {}, now)
    return proposal
