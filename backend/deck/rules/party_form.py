"""The form a tier id is written in a book that has a boundary, and the form it is read in. The guard stops a word that names a boundary
the reader of the place does not know, and a tier id holds the words of its folder path (`agent_a:tiers/Co/tiers/Acme`). So in such a book
the words of the path whose folder the guard gives an outward name (`peers.py --roles`: name -> folder) are written as that name
(`agent_a:tiers/Co/tiers/<outward name>`), and read back as the folder's own word, so that every rule that compares a row's tier with a
tab's tier still meets a plain tier id. A tier id with no such folder in its path, `operator`, `me` and any text that is not a tier id are
left as they are. A book with no boundary has no names, so it keeps what was always written (`IDENTITY`). Pure: the folder of an agent is
given by the caller. Used by `store/item_rows.py` and `store/event_log.py` (through the connection of the book), `rules/judged_text.py`
and `doors/book_parties.py` (which builds it).
"""
from __future__ import annotations

import os
from enum import Enum
from pathlib import Path
from typing import Callable, Mapping


#: What stands between the agent and the tier in a tier id, the tier of an agent's own folder, and the folder that holds the tiers below (the same words as
#: `terminal/tier.py` and `doors/tier_id.py`; a rule cannot import them)
SEPARATOR = ":"
DEFAULT_TIER = "normal"
TIERS_FOLDER = "tiers"
#: A name that holds one of these cannot stand in one segment of a tier id.
_NOT_IN_A_SEGMENT = ("/", SEPARATOR)

TierFolder = Callable[[str, str], Path | None]


class _Direction(Enum):
    WRITE = "write"
    READ = "read"


class PartyForm:
    """`names` is what the guard answers (outward name -> the real folder it stands for); `tier_folder_of(agent id, tier)` is the folder of a
    tier of an agent on this machine (None for an agent that is not here)."""

    def __init__(self, names: Mapping[str, str], tier_folder_of: TierFolder) -> None:
        self._tier_folder_of = tier_folder_of
        self._folder_of_name = {name: os.path.realpath(folder) for name, folder in names.items()
                                if name.strip() and not any(mark in name for mark in _NOT_IN_A_SEGMENT)}
        self._turned_texts: dict[tuple[_Direction, str], str] = {}
        self._name_of_folder: dict[str, str] = {}
        for name, folder in self._folder_of_name.items():
            self._name_of_folder.setdefault(folder, name)

    @property
    def is_plain(self) -> bool:
        """Whether no word is changed (a book with no boundary, or a guard that names no folder)."""
        return not self._folder_of_name

    def written(self, text: str | None) -> str | None:
        """`text` as a tier id written in the book: each word of its path that stands for a folder the guard names, as that name."""
        return self._turned(text, _Direction.WRITE)

    def read(self, text: str | None) -> str | None:
        """`text` as read from the book: each outward name in the path of a tier id back to the word of the folder it stands for."""
        return self._turned(text, _Direction.READ)

    def _turned(self, text: str | None, direction: _Direction) -> str | None:
        if text is None or self.is_plain:
            return text
        known = self._turned_texts.get((direction, text))
        if known is None:
            known = self._turned_texts[(direction, text)] = self._turn_tier_id(text, direction)
        return known

    def _turn_tier_id(self, text: str, direction: _Direction) -> str:
        agent_id, separator, tier = text.partition(SEPARATOR)
        if not separator or not agent_id or not tier or tier == DEFAULT_TIER:
            return text
        source = tier.split("/")
        if self._tier_folder_of(agent_id, DEFAULT_TIER) is None or source[0] != TIERS_FOLDER or len(source) % 2 != 0:
            return text
        turned = list(source)
        for index in range(1, len(source), 2):
            turned[index] = self._turn_segment(direction, agent_id, source, turned, index)
        return f"{agent_id}{SEPARATOR}{'/'.join(turned)}"

    def _turn_segment(self, direction: _Direction, agent_id: str, source: list[str], turned: list[str], index: int) -> str:
        """The word at `index` of the tier as it is after the turn: a word whose folder the guard names becomes its name when written,
        an outward name becomes its folder's word when read; any other word stays."""
        if direction is _Direction.WRITE:
            return self._name_of_folder.get(self._real_folder(agent_id, "/".join(source[:index + 1]))) or source[index]
        folder = self._folder_of_name.get(source[index])
        if folder is None:
            return source[index]
        word = os.path.basename(folder)
        own = "/".join([*turned[:index], word])
        return word if self._real_folder(agent_id, own) == folder else source[index]

    def _real_folder(self, agent_id: str, tier: str) -> str:
        folder = self._tier_folder_of(agent_id, tier)
        return os.path.realpath(folder) if folder is not None else ""


IDENTITY = PartyForm({}, lambda _agent_id, _tier: None)
