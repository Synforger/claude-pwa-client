"""The form tiers are written in a book that has a boundary: the guard's outward names (`peers.py --roles --folder <place of the book>`: the
names a reader of that place may be shown, each with the folder it stands for) give a `PartyForm` (`rules/party_form.py`), so that a tier whose
folder path holds a word the guard keeps out of the book is written there under its outward name, and read back as the tier. A book with no
boundary is written as it always was. The names are asked again after `NAMES_TTL_SEC` (in a thread of its own,
while the form the book had is used: the event loop never waits for the guard); a guard that cannot answer leaves the form the book had (none, for a
book not yet asked), and is asked again after `FAILED_TTL_SEC`. Used by `doors/open_books.py` and `main.py` (`warm_declared`).
"""
from __future__ import annotations

import asyncio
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
from backend.deck.store.book_declarations import read_declarations
from backend.terminal.tier import tier_path
from backend.tickets.guard_command import argv_for

logger = logging.getLogger(__name__)

NAMES_TTL_SEC = 60.0
FAILED_TTL_SEC = 15.0
ROLES_TIMEOUT_SEC = 30

_lock = threading.Lock()
_asked: dict[Path, tuple[float, PartyForm]] = {}
_asking: set[Path] = set()
#: Raised by `forget_all`, so that an answer asked before it is not kept after it.
_generation = 0


def form_of_book(declaration: BookDeclaration) -> PartyForm:
    """The form tiers are written in the book `declaration`: the plain one for a book with no boundary. It reads what was answered and does
    not wait for the guard when that would stop the event loop: an answer gone stale is asked again in a thread of its own, and the form the book
    had is used until it lands. A book never asked is asked here when the caller is a thread (a door's `to_thread`), and by that thread of its
    own when the caller is on the event loop (the plain form is used until it lands; `warm_declared` asks at the backend's start, so that
    this is rare)."""
    if declaration.boundary is None:
        return IDENTITY
    with _lock:
        found = _asked.get(declaration.database_file)
    if found is not None and time.monotonic() < found[0]:
        return found[1]
    if found is None and not _on_event_loop():
        return _ask(declaration)
    _ask_behind(declaration)
    return found[1] if found is not None else IDENTITY


def _on_event_loop() -> bool:
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return False
    return True


def _ask(declaration: BookDeclaration) -> PartyForm:
    """Ask the guard now and keep the answer (the form the book had when the guard does not answer). → the form."""
    with _lock:
        generation = _generation
        found = _asked.get(declaration.database_file)
    names = outward_names(declaration.place)
    if names is None:
        form, until = (found[1] if found is not None else IDENTITY), time.monotonic() + FAILED_TTL_SEC
    else:
        form, until = PartyForm(names, tier_folder_of), time.monotonic() + NAMES_TTL_SEC
    with _lock:
        if generation == _generation:
            _asked[declaration.database_file] = (until, form)
    return form


def _ask_behind(declaration: BookDeclaration) -> None:
    """Ask the guard in a thread of its own, one at a time for a book, and keep the answer."""
    with _lock:
        if declaration.database_file in _asking:
            return
        _asking.add(declaration.database_file)

    def work() -> None:
        try:
            _ask(declaration)
        finally:
            with _lock:
                _asking.discard(declaration.database_file)

    threading.Thread(target=work, name="deck-book-parties", daemon=True).start()


async def warm_declared() -> None:
    """Ask the guard for every declared book with a boundary once, at the backend's start, away from the event loop."""
    books = [book for book in read_declarations().books if book.boundary is not None]
    await asyncio.gather(*(asyncio.to_thread(_ask, book) for book in books))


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
    global _generation
    with _lock:
        _generation += 1
        _asked.clear()
        _asking.clear()
