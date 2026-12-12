"""The hand `notify`: show the operator a short message in the editor. A window shows one in `NOTIFY_GAP_SEC`; what
comes between is dropped, so that a tab in a loop cannot fill the screen."""
from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field

from backend.ide.hands._hand import Hand
from backend.ide.hands.shared_args import HandArgs

NOTIFY_GAP_SEC = 2.0


class NotifyArgs(HandArgs):
    text: Annotated[str, Field(min_length=1)]
    level: Literal["info", "warn", "error"] = "info"


HAND = Hand(kind="notify", flow="action", args=NotifyArgs, min_gap_sec=NOTIFY_GAP_SEC)
