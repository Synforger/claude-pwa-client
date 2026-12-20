"""The form tiers are written in a book that has a boundary: the guard's outward names (`peers.py --roles --folder <place of the book>`: the
names a reader of that place may be shown, each with the folder it stands for) give a `PartyForm` (`rules/party_form.py`), so that a tier whose
folder path holds a word the guard keeps out of the book is written there under its outward name, and read back as the tier. A book with no
boundary is written as it always was. The names are asked again after `NAMES_TTL_SEC`; a guard that cannot answer leaves the form the book had
(none, for a book not yet asked), and is asked again after `FAILED_TTL_SEC`. Used by `doors/open_books.py`.
"""
from __future__ import annotations

import logging
import os
import subprocess
import threading
import time
from pathlib import Path

from backend.deck.book_declaration import BookDeclaration
from backend.deck.doors.guard_commands import roles_command
from backend.deck.doors.tier_folders import agent_folder_of
from backend.deck.rules.party_form import IDENTITY, PartyForm
from backend.terminal.tier import tier_path
from backend.tickets.guard_command import argv_for

logger = logging.getLogger(__name__)

NAMES_TTL_SEC = 60.0
FAILED_TTL_SEC = 15.0
ROLES_TIMEOUT_SEC = 30

_lock = threading.Lock()
_asked: dict[Path, tuple[float, PartyForm]] = {}


def form_of_book(declaration: BookDeclaration) -> PartyForm:
    """The form tiers are written in the book `declaration`: the plain one for a book with no boundary."""
    if declaration.boundary is None:
        return IDENTITY
    with _lock:
        found = _asked.get(declaration.database_file)
    now = time.monotonic()
    if found is not None and now < found[0]:
        return found[1]
    names = outward_names(declaration.place)
    if names is None:
        form, until = (found[1] if found is not None else IDENTITY), now + FAILED_TTL_SEC
    else:
        form, until = PartyForm(names, tier_folder_of), now + NAMES_TTL_SEC
    with _lock:
        _asked[declaration.database_file] = (until, form)
    return form


def tier_folder_of(agent_id: str, tier: str) -> Path | None:
    """The folder of the tier `tier` of the agent `agent_id`, None for an agent that is not on this machine."""
    agent_folder = agent_folder_of(agent_id)
    return tier_path(agent_folder, tier) if agent_folder is not None else None


def outward_names(place: Path) -> dict[str, str] | None:
    """The outward names (name -> the folder it stands for) a reader of `place` may be shown, as the guard answers; None when the guard
    cannot be asked or does not answer (no command, a command that fails or does not finish)."""
    try:
        command = roles_command()
    except Exception:  # noqa: BLE001 - a machine whose guard command is missing is told so by the doors that need it
        return None
    if command is None:
        return None
    try:
        done = subprocess.run(argv_for(command, {"folder": str(place)}), capture_output=True, text=True, errors="replace",
                              timeout=ROLES_TIMEOUT_SEC)
    except (OSError, subprocess.TimeoutExpired):
        logger.warning("deck roles: the guard did not answer for %s", place)
        return None
    if done.returncode != 0:
        return None
    names: dict[str, str] = {}
    for line in done.stdout.splitlines():
        name, tab, where = line.partition("\t")
        if tab and name.strip() and where.strip():
            names.setdefault(name.strip(), os.path.realpath(os.path.expanduser(where.strip())))
    return names


def forget_all() -> None:
    """Forget every answer (between tests, and when the backend's books are closed)."""
    with _lock:
        _asked.clear()
