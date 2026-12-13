"""Which tiers have had a tab, per agent: the record that keeps a closed tier tab closed. Called by `tier_tabs`.

The backend opens a tab for a tier only when the tier is not in this record yet (= a new folder). A tab the
operator closed stays closed: its tier stays in the record until `tabs open <tier>` opens it again. A tier is
recorded when its tab is placed and when the first look finds a tab there already (= a tab opened by hand), for every
agent whose tabs work in tiers, whether or not the backend places tabs for it. The file is `TIER_TABS_PATH`
(= `{"<agent_id>": ["normal", "tiers/<name>", ...]}`); a missing or unreadable file is an empty record.
"""

from __future__ import annotations

import json
import logging

from backend._common.paths import TIER_TABS_PATH
from backend._common.state import atomic_write_text

logger = logging.getLogger(__name__)


def load() -> dict[str, set[str]]:
    """The tiers each agent has had a tab for (= empty when the file is missing or unreadable)."""
    if not TIER_TABS_PATH.is_file():
        return {}
    try:
        data = json.loads(TIER_TABS_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        logger.warning("tier_tabs.json could not be read, starting from an empty record", exc_info=True)
        return {}
    if not isinstance(data, dict):
        return {}
    return {agent: {tier for tier in tiers if isinstance(tier, str)}
            for agent, tiers in data.items() if isinstance(agent, str) and isinstance(tiers, list)}


def add(agent_id: str, tier: str) -> None:
    """Record that `agent_id` has had a tab for `tier`. The file is read again first, so a tier written by another
    caller in between (= `tabs open`) is not lost."""
    record = load()
    record.setdefault(agent_id, set()).add(tier)
    save(record)


def save(record: dict[str, set[str]]) -> None:
    """Write the record (= tiers sorted, so the file reads the same for the same record)."""
    TIER_TABS_PATH.parent.mkdir(parents=True, exist_ok=True)
    body = {agent: sorted(tiers) for agent, tiers in sorted(record.items())}
    atomic_write_text(TIER_TABS_PATH, json.dumps(body, ensure_ascii=False, indent=2))
# Demonstration of the gates of a small change; not meant to be merged.
