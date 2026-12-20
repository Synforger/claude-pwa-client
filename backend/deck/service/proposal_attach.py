"""Put a row a tab made provisional into the proposal of its tier: the one it names, else the tier's of the day. The one place that finds or
makes a proposal, so the rows of a tier under one name come to one bundle, whichever of its tabs (a child, a fork, the conversation after a
rollover) put them forward; the bundle's tab is the one that put forward last. A bundle a tab makes with a command has to come with its three texts
(what it does, why, the conversation it came out of); the second row put into it needs none. Used by `service/item_service.py` and
`service/proposal_service.py`.
"""
from __future__ import annotations

import sqlite3

from backend.deck.proposal import EntryKind, Proposal, ProposalWords
from backend.deck.refused import Refused
from backend.deck.rules.proposal_rules import default_name, one_line, word_problems
from backend.deck.store import proposal_rows
from backend.deck.writer import Writer


def words_of(words: ProposalWords | None) -> dict[str, str]:
    """The texts a tab gave, as the bundle keeps them: the sentences of a line as one line, the rest as they were written."""
    given = words or ProposalWords()
    return {"reason": one_line(given.reason), "summary": one_line(given.summary), "context": (given.context or "").strip(),
            "since_last": (given.since_last or "").strip(), "now_state": (given.now_state or "").strip(), "if_passed": one_line(given.if_passed)}


def proposal_of(connection: sqlite3.Connection, now: str, writer: Writer, name: str | None, words: ProposalWords | None = None, *,
                require: bool = False, reason_for_new_only: bool = False) -> Proposal:
    """The open bundle of the tier of `writer` named `name` (the day of `now` when no name is given), made when it is not there, with the tier of the
    writer. Its tab becomes the writer's. A text given replaces the one the bundle held, except a reason with `reason_for_new_only` (the reason of a
    cancel, which is the bundle's reason only when it makes the bundle). With `require`, a bundle that is not there yet is not made without all
    its texts (`Refused` with the code of each that is missing); no text given holds a word the operator cannot read (`Refused` with the code of each)."""
    chosen = (name or "").strip() or default_name(now)
    given = words_of(words)
    tier = writer.tier or ""
    found = proposal_rows.find_proposal(connection, writer.id, tier, chosen)
    if found is not None and reason_for_new_only:
        given["reason"] = ""
    if problems := word_problems(given, new_bundle=require and found is None):
        raise Refused(problems)
    if found is None:
        return proposal_rows.add_proposal(connection, writer.id, chosen, now, tier=tier, **given)
    if (writer.id, tier or found.tier) != (found.tab, found.tier):
        proposal_rows.set_proposer(connection, found.id, writer.id, tier or found.tier)
    held = {name: getattr(found, name) for name in given}
    kept = {name: given[name] or held[name] for name in given}
    if kept != held:
        proposal_rows.set_words(connection, found.id, **kept)
    return Proposal(found.id, found.name, writer.id, kept["reason"], found.created_at, kept["summary"], kept["context"], tier or found.tier,
                    kept["since_last"], kept["now_state"], kept["if_passed"])


def attach_row(connection: sqlite3.Connection, now: str, writer: Writer, item_id: int, name: str | None, words: ProposalWords | None = None, *,
               require: bool = False) -> Proposal:
    """Put the provisional row `item_id` into the proposal of the tab `writer` (an entry that is there already is left as it is)."""
    proposal = proposal_of(connection, now, writer, name, words, require=require)
    if proposal_rows.find_entry(connection, proposal.id, EntryKind.ADD, item_id) is None:
        proposal_rows.add_entry(connection, proposal.id, EntryKind.ADD, item_id, {}, now)
    return proposal
