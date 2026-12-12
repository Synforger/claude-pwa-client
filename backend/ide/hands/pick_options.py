"""The hand `pick`: ask the operator to choose among options in the editor, and give the choice back to the tab."""
from __future__ import annotations

from typing import Annotated

from pydantic import Field

from backend.ide.hands._hand import Hand
from backend.ide.hands.shared_args import HandArgs

#: The most options a list holds.
MAX_OPTIONS = 50
#: How long the tab waits for the operator, who may take a while to read: longer than the other queries, and shorter than
#: what `tabs ide` and the tool that runs it wait.
PICK_WAIT_SEC = 100.0


class PickArgs(HandArgs):
    title: str
    options: Annotated[list[Annotated[str, Field(min_length=1)]], Field(min_length=1, max_length=MAX_OPTIONS)]
    multi: bool = False


HAND = Hand(kind="pick", flow="query", args=PickArgs, wait_sec=PICK_WAIT_SEC)
