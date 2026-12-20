"""The changes of Deck that every tab is told once (`backend/deck/changes/deck_changes.json`): what a note is, how the declaration file is read, and the message a
tab gets. Pure. A note has an `id` (the key of "told once": a note is never sent again under the same id), a `title`, `what` changed and what the tab does (`do`).
Used by `doors/change_notice.py`.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Mapping

NOTE_FIELDS = ("id", "title", "what", "do")


@dataclass(frozen=True, slots=True)
class ChangeNote:
    """One change of Deck for the tabs: its `id`, a one-line `title`, `what` changed and what the tab does (`do`)."""

    id: str
    title: str
    what: str
    do: str

    def as_json(self) -> dict[str, str]:
        return {"id": self.id, "title": self.title, "what": self.what, "do": self.do}


def note_of(found: Mapping[str, Any]) -> ChangeNote:
    """A note from its JSON. `ValueError` when a field is not a text that holds something."""
    for name in NOTE_FIELDS:
        value = found.get(name)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"a change of Deck needs a text for `{name}`")
    return ChangeNote(*(found[name].strip() for name in NOTE_FIELDS))


def parse_changes(text: str) -> list[ChangeNote]:
    """The notes of a declaration file (`{"changes": [...]}`), in the order written. `ValueError` for a file that is not that, or two notes of one id."""
    body = json.loads(text)
    found = body.get("changes") if isinstance(body, dict) else None
    if not isinstance(found, list):
        raise ValueError("the declaration of the changes of Deck is a JSON object with a list `changes`")
    notes = [note_of(one) for one in found]
    ids = [note.id for note in notes]
    if len(set(ids)) != len(ids):
        raise ValueError("two changes of Deck carry the same id")
    return notes


def change_text(note: ChangeNote, opening: str) -> str:
    """The message a tab gets for `note`: the client's `opening` line, then a block that names the change, says what changed and what the tab does."""
    return (f'{opening}\n<deck-notice kind="changed" change="{note.id}">\n'
            f"Deck が変わりました: {note.title}\n何が変わったか: {note.what}\nあなたがする事: {note.do}\n</deck-notice>")
