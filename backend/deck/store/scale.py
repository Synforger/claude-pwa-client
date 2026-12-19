"""The scale a % of an account's 7-day window is counted with: which account pays a side of a row and how much cost makes 1% of that
account's window, as the steps of the tables and the doors that fill a value ask for it. Values only. Used by
`store/migration_steps/step_010_pct.py`, `doors/yardstick.py` and `doors/actual_fill.py`.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Protocol


@dataclass(frozen=True, slots=True)
class Scale:
    """One account and the cost (dollars) that makes 1% of its window (`None` when the yardstick does not give it)."""

    account: str | None
    cost_per_pct: float | None
    source: str = ""

    def pct_of(self, cost: float) -> float | None:
        """`cost` as a % of the window, `None` when the scale is not known."""
        return None if self.cost_per_pct is None else cost / self.cost_per_pct

    def lacks(self) -> str:
        """Why the scale is not known, in a few words for a refusal."""
        return f"no yardstick for the account {self.account!r} in {self.source or '(usage_yardstick is not set)'}"


@dataclass(frozen=True, slots=True)
class RowScales:
    """The scales of the head side and the children side of a row."""

    head: Scale
    children: Scale


class ScaleSource(Protocol):
    """What gives the scales of the tier that holds a row (a holder that names no tier gets the default's)."""

    def scales_of(self, holder: str | None) -> RowScales: ...


# What a step that needs the yardstick is given: a function that reads it when the step asks (a file with no amount asks for none).
ScaleSourceReader = Callable[[], ScaleSource]
