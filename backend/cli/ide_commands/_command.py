"""One command of `tabs ide`: the word that names it, how its words become what the backend is asked, and what is
printed when the backend answers. Made by the file of each command in this folder and listed in `backend/cli/ide.py`."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class Command:
    """`door` is the door of the tab it asks: `place` (read where the operator is), `actions` (a hand that asks nothing
    back) or `queries` (a hand the window answers). `parse` turns the words after the command's word into the body of
    the request, `{kind, args}` (`{}` for `place`), or None when the words are not a form of this command. `show` is
    the text printed for the backend's answer. `wait_sec` is how long the backend waits for the window's answer (the
    row of the hand's kind in `backend/ide/hand_limits.py`); only a `queries` command has one. `door_of` is set by a word
    whose forms reach both doors (`tasks` lists, `tasks --run` asks nothing back): it gives the door of the request
    `parse` made, and `door` is then the door of the form that has no other."""

    word: str
    usage: str
    door: Literal["place", "actions", "queries"]
    parse: Callable[[list[str]], dict | None]
    show: Callable[[dict, dict], str]
    wait_sec: float | None = None
    door_of: Callable[[dict], Literal["actions", "queries"]] | None = None
