"""The file that keeps the closed tiers (`closed_tiers.json` beside the tab records), so that a closed tier can be reopened
after a restart of the backend. Called by `close_sequence` and `reopen_sequence`, and by the list of closed tiers.

A missing or unreadable file is an empty list. Every change reads the file again first, so two callers do not lose each other's entry.
"""
from __future__ import annotations

import json
import logging

from backend._common.paths import DATA_DIR
from backend._common.state import atomic_write_text
from backend.tier_close.closed_tier import ClosedTier

logger = logging.getLogger(__name__)

CLOSED_TIERS_PATH = DATA_DIR / "closed_tiers.json"


def load() -> list[ClosedTier]:
    """The closed tiers, oldest first (empty when the file is missing or unreadable)."""
    if not CLOSED_TIERS_PATH.is_file():
        return []
    try:
        raw = json.loads(CLOSED_TIERS_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        logger.warning("closed_tiers.json could not be read, starting from an empty list", exc_info=True)
        return []
    entries = raw if isinstance(raw, list) else []
    return [tier for tier in (ClosedTier.from_dict(entry) for entry in entries) if tier is not None]


def find(mark: str) -> ClosedTier | None:
    """The closed tier with this mark, None when there is none."""
    return next((tier for tier in load() if tier.mark == mark), None)


def save(tier: ClosedTier) -> None:
    """Keep `tier`: replace the entry with its mark, or add it at the end."""
    tiers = load()
    kept = [tier if known.mark == tier.mark else known for known in tiers]
    if all(known.mark != tier.mark for known in tiers):
        kept.append(tier)
    _write(kept)


def remove(mark: str) -> None:
    """Forget the closed tier with this mark."""
    _write([tier for tier in load() if tier.mark != mark])


def _write(tiers: list[ClosedTier]) -> None:
    CLOSED_TIERS_PATH.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(CLOSED_TIERS_PATH, json.dumps([tier.to_dict() for tier in tiers], ensure_ascii=False, indent=2))
