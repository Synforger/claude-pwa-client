"""The hand `run-task`: ask the operator, in the window, to run the task of this name. The window runs it only when the
operator presses the button of its confirmation."""
from __future__ import annotations

from typing import Annotated

from pydantic import Field

from backend.ide.hands._hand import Hand
from backend.ide.hands.shared_args import HandArgs

#: The longest name of a task the hand takes.
TASK_NAME_CHARS = 200


class RunTaskArgs(HandArgs):
    name: Annotated[str, Field(min_length=1, max_length=TASK_NAME_CHARS)]


HAND = Hand(kind="run-task", flow="action", args=RunTaskArgs)
