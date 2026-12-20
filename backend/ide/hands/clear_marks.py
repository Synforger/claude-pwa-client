"""The hand `clear`: take every colour off a file in the window."""
from __future__ import annotations

from backend.ide.hands._hand import Hand
from backend.ide.hands.shared_args import AbsoluteFile, HandArgs


class ClearArgs(HandArgs):
    file: AbsoluteFile


def _flat(args: dict) -> dict:
    return {"kind": "clear", **args, "start": None, "end": None, "color": None}


HAND = Hand(kind="clear", flow="action", args=ClearArgs, flat=_flat)
