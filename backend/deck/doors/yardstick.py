"""The yardstick of the accounts as Deck reads it: how much of the usage records' cost (dollars) makes 1% of an account's 7-day window (the
file `usage_yardstick` names), for the two accounts of the tier that holds a row, the one its head runs on and the one its children run on.
The tier is looked up in the table of accounts by tier as `doors/outlook.py` looks it up (a holder that is no tier id, the operator and a
row nobody holds take the table's default), and a side the table leaves open runs on the default account. A scale that cannot be read is
`None`, never a guess. Reads the configuration and the yardstick file. Given to the files that are opened (`doors/open_books.py`,
`loops.py`) for the step that turns dollars into % and used by `doors/actual_fill.py`.
"""
from __future__ import annotations

from backend._common import config as _config
from backend.accounts.tier_account_settings import TierTable, read_table
from backend.deck.doors.tier_id import split_tier_id
from backend.deck.store.scale import RowScales, Scale
from backend.usage.record_cost import load_usd_per_percent as load_cost_per_pct


class Yardstick:
    """The table of accounts by tier and the yardstick file, read once; `scales_of(holder)` gives the two scales of a holder."""

    def __init__(self, table: TierTable, path: str, default_account: str | None) -> None:
        self._table = table
        self._path = path
        self._default_account = default_account

    @classmethod
    def read(cls) -> Yardstick:
        return cls(read_table(), _config.USAGE_YARDSTICK_PATH, _config.default_account_id())

    def scales_of(self, holder: str | None) -> RowScales:
        """The scales of the tier id `holder`; a holder that names no tier (the operator, a person, nobody) takes the default."""
        parts = split_tier_id(holder) if holder else None
        accounts = self._table.for_tier(parts[1] if parts is not None else None)
        return RowScales(self._scale(accounts.parent), self._scale(accounts.child))

    def _scale(self, account: str | None) -> Scale:
        named = account or self._default_account
        return Scale(named, load_cost_per_pct(self._path, named) if named else None, self._path)
