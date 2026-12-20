"""The hand `calls`: who calls the function at a place, or what it calls."""
from __future__ import annotations

from typing import Literal

from backend.ide.hands._hand import Hand
from backend.ide.hands.locate import PlaceArgs


class CallsArgs(PlaceArgs):
    direction: Literal["in", "out"]


HAND = Hand(kind="calls", flow="query", args=CallsArgs)
