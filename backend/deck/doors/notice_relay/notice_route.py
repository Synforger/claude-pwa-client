"""Where a notice goes when a row of this machine's book may be held by a tab of the other machine: the judgement only, no tab and no network.

A tab of the other machine that wrote a row is recorded as `<machine>:<tab id>` (the machine's name in `agent_message_peers`). A notice owed to such a tab (`to` is that form) goes to
that machine. A notice owed to a tier goes to the machine of the tab that wrote the row last (a tab, not the operator and not Deck's own look), and to this machine when
that tab was one of this machine's or nobody is known. A tier written `<machine>:<tier id>` (how a digest names the tier of the other machine) goes to that
machine whoever wrote last. Used by `doors/notice_sender.py`.
"""
from __future__ import annotations

from collections.abc import Collection, Sequence
from dataclasses import dataclass

from backend.deck.doors.tier_id import split_tier_id
from backend.deck.event import Event
from backend.deck.rules.submission_rules import VERDICT_KEY
from backend.deck.vocabulary import EventKind, WriterKind
from backend.deck.writer import CHECK_WRITER_ID
from backend.terminal.tier import DEFAULT_TIER, TIERS_FOLDER

MACHINE_SEPARATOR = ":"


@dataclass(frozen=True, slots=True)
class NoticeRoute:
    """Where one notice goes: `machine` is the other machine it is carried to (None: this machine sends it itself). Then `tab` is that machine's tab, or `tier` the tier it picks its own tab for."""

    machine: str | None = None
    tab: str | None = None
    tier: str | None = None


def remote_tab_of(text: str, machines: Collection[str]) -> tuple[str, str] | None:
    """`(machine, tab id)` of a tab of the other machine written as `<machine>:<tab id>`, None for anything else (a tab of this machine, a tier id: `agent:tiers/..` and `agent:normal` are tiers even when the agent is named like a machine)."""
    machine, separator, tab = text.partition(MACHINE_SEPARATOR)
    if not separator or machine not in machines or not tab or tab == DEFAULT_TIER or tab.startswith(f"{TIERS_FOLDER}/") or split_tier_id(tab) is not None:
        return None
    return machine, tab


def remote_tier_of(text: str, machines: Collection[str]) -> tuple[str, str] | None:
    """`(machine, tier id)` of a tier of the other machine written as `<machine>:<tier id>`, None for anything else (a tier id of its own, a tab)."""
    machine, separator, tier = text.partition(MACHINE_SEPARATOR)
    if not separator or machine not in machines or split_tier_id(tier) is None or tier.startswith(f"{TIERS_FOLDER}/"):
        return None
    return machine, tier


def last_tab_writer(events: Sequence[Event]) -> str | None:
    """The id the last tab that wrote the row put in the record (`events` oldest first); None when only the operator and Deck's own look wrote. The line that says a wait ended is
    written onto the row by the tab that finished what it waited on, and a reviewer's verdict by the reviewer's tab, so neither says who holds the row and both
    are passed over."""
    for event in reversed(events):
        if (event.writer_kind is WriterKind.TAB and event.writer_id != CHECK_WRITER_ID and event.kind is not EventKind.DEPENDENCY_RESOLVED
                and VERDICT_KEY not in event.payload):
            return event.writer_id
    return None


def route_of(to: str, last_writer: str | None, machines: Collection[str]) -> NoticeRoute:
    """The route of a notice owed to `to`, `last_writer` being what `last_tab_writer` found for its row."""
    if (named := remote_tier_of(to, machines)) is not None:
        return NoticeRoute(named[0], tier=named[1])
    if (found := remote_tab_of(to, machines)) is not None:
        return NoticeRoute(found[0], tab=found[1])
    if split_tier_id(to) is not None and last_writer is not None and (found := remote_tab_of(last_writer, machines)) is not None:
        return NoticeRoute(found[0], tier=to)
    return NoticeRoute()
