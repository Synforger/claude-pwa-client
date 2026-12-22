"""The named views of this machine's screen and the one each screen opens with, kept in one JSON file under the platform's root (`state/deck/view-presets.json`),
not in a book: a company Mac and a home Mac keep their own, and the PC and the iPhone that look at one machine share what it keeps. A machine without a root keeps none.
Read and written by the operator's door (`routes/deck_operator.py`) only.

One file holds the keeping and the check of what is kept (the check is a few lines of the same promise: the file only ever holds what the check let through).

The screens a preset is for are words the screen picks: `tasks` for the task seat, and for the page of a row one word per kind of page and view, `page-<theme|project|milestone>-<table|kanban|gantt>` (nine of them).
What an older screen kept under the one word `page` is read as the nine: each preset (and the default) goes to the three kinds of page, under the view the preset itself is of.
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from backend._common import paths
from backend.deck.refused import Refused

#: The sizes a keeping stays inside, so that a write cannot grow the file without end.
PRESETS_MAX = 200
NAME_LENGTH_MAX = 80
SCREEN_LENGTH_MAX = 40
VIEW_BYTES_MAX = 20_000
FILE_NAME = "view-presets.json"

#: The word the page of a row was kept under before there was one per kind of page and view, and the kinds of page and of view that now make its words.
OLDER_PAGE_SCREEN = "page"
PAGE_KINDS = ("theme", "project", "milestone")
VIEW_KINDS = ("table", "kanban", "gantt")


def default_file() -> Path | None:
    """Where this machine keeps them: `<root>/state/deck/view-presets.json`; `None` when the machine has no platform root."""
    return None if paths.PLATFORM_ROOT is None else paths.PLATFORM_ROOT / "state" / "deck" / FILE_NAME


class ViewPresets:
    """The presets and the defaults of one file (`file` is `None` when the machine keeps none)."""

    def __init__(self, file: Path | None) -> None:
        self._file = file

    @property
    def available(self) -> bool:
        """Whether this machine keeps presets at all."""
        return self._file is not None

    def read(self) -> dict[str, Any]:
        """`{presets: [{name, screen, view}], defaults: {screen: name}}`; empty when nothing is kept yet, the file is not there or what is in it is not a keeping."""
        empty: dict[str, Any] = {"presets": [], "defaults": {}}
        if self._file is None or not self._file.is_file():
            return empty
        try:
            return _with_page_screens(_checked(json.loads(self._file.read_text(encoding="utf-8"))))
        except (OSError, ValueError, Refused):
            return empty

    def replace(self, body: Any) -> dict[str, Any]:
        """Keep `body` in place of what was kept before and answer what is kept. Raises `Refused`: `view_presets_not_kept` on a machine with no platform root, `invalid_view_presets:<field>` for what cannot be kept."""
        if self._file is None:
            raise Refused(["view_presets_not_kept"])
        kept = _checked(body)
        self._file.parent.mkdir(parents=True, exist_ok=True)
        # written beside the file and moved over it, so that a stop in the middle leaves the old keeping whole
        handle, temporary = tempfile.mkstemp(dir=self._file.parent, prefix=".view-presets-", suffix=".tmp")
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            json.dump(kept, stream, ensure_ascii=False, indent=2)
        os.replace(temporary, self._file)
        return kept


def _with_page_screens(kept: dict[str, Any]) -> dict[str, Any]:
    """What was kept under the older word `page` read as the screens of today: a preset goes to the three kinds of page under the view it is of (a table, unless its view says another),
    and the default of `page` becomes the default of those screens that have none. A keeping with none under `page` is answered as it is."""
    older = [one for one in kept["presets"] if one["screen"] == OLDER_PAGE_SCREEN]
    if not older and OLDER_PAGE_SCREEN not in kept["defaults"]:
        return kept
    presets = [one for one in kept["presets"] if one["screen"] != OLDER_PAGE_SCREEN]
    defaults = {screen: name for screen, name in kept["defaults"].items() if screen != OLDER_PAGE_SCREEN}
    seen = {(one["screen"], one["name"]) for one in presets}
    older_default = kept["defaults"].get(OLDER_PAGE_SCREEN)
    for one in older:
        view_kind = one["view"].get("kind") if one["view"].get("kind") in VIEW_KINDS else "table"
        for page_kind in PAGE_KINDS:
            screen = f"page-{page_kind}-{view_kind}"
            if (screen, one["name"]) not in seen:
                seen.add((screen, one["name"]))
                presets.append({"name": one["name"], "screen": screen, "view": one["view"]})
            if one["name"] == older_default:
                defaults.setdefault(screen, one["name"])
    return {"presets": presets, "defaults": defaults}


def _word(value: object, longest: int) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > longest:
        raise ValueError(value)
    return value


def _checked(body: object) -> dict[str, Any]:
    """The keeping a body makes, each fault named: a preset has a name, a screen and a view (an object that fits `VIEW_BYTES_MAX`), a name stands once for a screen, a default names a preset of its screen."""
    if not isinstance(body, dict) or set(body) - {"presets", "defaults"}:
        raise Refused(["invalid_view_presets:body"])
    codes: list[str] = []
    presets: list[dict[str, Any]] = []
    given = body.get("presets", [])
    if not isinstance(given, list) or len(given) > PRESETS_MAX:
        codes.append("invalid_view_presets:presets")
        given = []
    seen: set[tuple[str, str]] = set()
    for one in given:
        try:
            if not isinstance(one, dict) or set(one) - {"name", "screen", "view"} or not isinstance(one.get("view"), dict):
                raise ValueError(one)
            name, screen = _word(one.get("name"), NAME_LENGTH_MAX), _word(one.get("screen"), SCREEN_LENGTH_MAX)
            if (screen, name) in seen or len(json.dumps(one["view"], ensure_ascii=False).encode("utf-8")) > VIEW_BYTES_MAX:
                raise ValueError(name)
        except (ValueError, TypeError):
            codes.append("invalid_view_presets:presets")
            break
        seen.add((screen, name))
        presets.append({"name": name, "screen": screen, "view": one["view"]})
    defaults: dict[str, str] = {}
    given_defaults = body.get("defaults", {})
    if not isinstance(given_defaults, dict):
        codes.append("invalid_view_presets:defaults")
        given_defaults = {}
    for screen, name in given_defaults.items():
        if (screen, name) not in seen:
            codes.append("invalid_view_presets:defaults")
            break
        defaults[screen] = name
    if codes:
        raise Refused(list(dict.fromkeys(codes)))
    return {"presets": presets, "defaults": defaults}
