"""Deck's door that hides the rows of a closing tier's books and brings them back (`backend/deck/doors/tier_close.py`:
`close_tier_book` and `reopen_tier_book`). Called by `close_sequence` and `reopen_sequence`.

Deck's module is looked for when it is used, so a client without it answers `tier_close_unavailable` instead of failing to
start. A refusal or a failure of Deck's door is raised as `DeckRefused`, with Deck's own words.
"""
from __future__ import annotations

import asyncio
import importlib
import logging
from dataclasses import dataclass, field
from types import ModuleType

logger = logging.getLogger(__name__)

MODULE = "backend.deck.doors.tier_close"


class DeckRefused(Exception):
    """Deck's door refused, or failed; the text is the reason to give back."""


@dataclass(frozen=True)
class DeckAnswer:
    """What closing a tier's books hides (`hidden`), what stays because it is permanent (`permanent`) and the rows kept
    that are assigned elsewhere (`assigned_elsewhere`, `<book>#<number>`)."""

    hidden: int
    permanent: int
    assigned_elsewhere: list[str] = field(default_factory=list)


def _module() -> ModuleType | None:
    try:
        return importlib.import_module(MODULE)
    except ModuleNotFoundError as error:
        if error.name != MODULE:
            raise
        return None


def is_available() -> bool:
    """Whether this client has Deck's door."""
    return _module() is not None


async def close_books(tier_id: str, *, dry_run: bool) -> DeckAnswer:
    """Hide the rows of the tier and the tiers below it (or count them with `dry_run`)."""
    answer = await _call("close_tier_book", tier_id, dry_run)
    rows = answer.get("assigned_elsewhere")
    return DeckAnswer(hidden=int(answer.get("hidden") or 0), permanent=int(answer.get("permanent") or 0),
                      assigned_elsewhere=[str(row) for row in rows] if isinstance(rows, list) else [])


async def reopen_books(tier_id: str, *, dry_run: bool = False) -> int:
    """Show the rows `close_books` hid. → how many came back."""
    answer = await _call("reopen_tier_book", tier_id, dry_run)
    return int(answer.get("restored") or 0)


async def _call(function: str, tier_id: str, dry_run: bool) -> dict:
    module = _module()
    if module is None:
        raise DeckRefused("Deck's door for closing a tier is not in this client")
    try:
        answer = await asyncio.to_thread(getattr(module, function), tier_id, dry_run=dry_run)
    except Exception as error:  # noqa: BLE001 - Deck's own refusals have types this file does not know; the words go back as they are
        logger.warning("deck %s refused: %s", function, type(error).__name__, exc_info=True)
        raise DeckRefused(str(error) or type(error).__name__) from error
    if not isinstance(answer, dict):
        raise DeckRefused(f"Deck's {function} gave no answer")
    return answer
