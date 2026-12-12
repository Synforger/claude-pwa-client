"""One hand a tab can reach a window with: its kind, the shape of its args and how they become what the window gets.
Made by the file of each hand in this folder and listed in `hand_table.py`."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ValidationError

#: How long a query waits for the window's answer unless its hand says otherwise.
DEFAULT_WAIT_SEC = 10.0


class BadArgs(Exception):
    """The args of a hand do not have the shape its row names; `message` says which field."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


@dataclass(frozen=True)
class Hand:
    """`flow` is `action` (the window is told and nothing comes back) or `query` (the window answers, and the answer
    goes back to the tab). `args` is the model the tab's args must fit; what the window gets are the args as the model
    holds them, defaults filled. `wait_sec` is how long a query waits for its answer. `flat` is set only for the three
    hands of the first protocol: it gives the flat frame an extension of that protocol reads. `adds_tab` is set for a
    hand whose args carry the tab that sent it as `tab`, so that the window can answer that tab: the tab does not write
    it, the backend adds it (`tell_window.py`). `min_gap_sec` is the least time between two of this hand to one window
    (an action only); what comes sooner is dropped and counted."""

    kind: str
    flow: Literal["action", "query"]
    args: type[BaseModel]
    wait_sec: float = DEFAULT_WAIT_SEC
    flat: Callable[[dict], dict] | None = None
    adds_tab: bool = False
    min_gap_sec: float = 0.0

    def check(self, args: object) -> dict:
        """The args the window gets for the tab's `args`. Raises `BadArgs`."""
        try:
            return self.args.model_validate(args).model_dump()
        except ValidationError as refused:
            first = refused.errors(include_url=False)[0]
            where = ".".join(str(part) for part in ("args", *first["loc"]))
            raise BadArgs(f"{where}: {first['msg']}") from None
