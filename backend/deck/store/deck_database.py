"""One open Deck file: the SQLite connection, the clock the writes take their time from, and the lock that lets one write
at a time through (the backend calls from several threads). A file is one notebook: the path is given when it is opened,
and the tables are made or brought up to date at that moment. Used by every function of `service/`.
"""
from __future__ import annotations

import sqlite3
import threading
from contextlib import contextmanager
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Callable, Iterator, Sequence

from backend.deck.refused import Refused
from backend.deck.rules.party_form import IDENTITY, PartyForm
from backend.deck.rules.dates import format_time, parse_time
from backend.deck.store import migrations
from backend.deck.store.before_step_copy import take_before_step_copy
from backend.deck.store.migration_list import MIGRATIONS
from backend.deck.store.scale import ScaleSourceReader

Clock = Callable[[], datetime]
# How long a connection waits for a lock held by another process (the day's copy reads the file too).
BUSY_TIMEOUT_SEC = 5.0
MEMORY_PATH = ":memory:"


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class BookConnection(sqlite3.Connection):
    """The connection of a book: it carries the form tiers are written in that book (`parties`), which the readers and writers of rows
    (`store/item_rows.py`, `store/event_log.py`) turn tier ids with."""

    parties: PartyForm = IDENTITY
    company: bool = False
    book: str = ""


def company_of(connection: sqlite3.Connection) -> bool:
    """Whether the book `connection` is of is a book of a company (it declares a boundary); false for the operator's own book and for a connection that is not a book's."""
    return bool(getattr(connection, "company", False))


def book_name_of(connection: sqlite3.Connection) -> str:
    """The name the book `connection` is of is declared under, empty for a connection that was not opened by a declaration."""
    return str(getattr(connection, "book", ""))


def parties_of(connection: sqlite3.Connection) -> PartyForm:
    """The form tiers are written in the book `connection` is of (no word changed for a connection that is not a book's)."""
    return getattr(connection, "parties", IDENTITY)


class DeckDatabase:
    """Open one with `DeckDatabase.open(path)`; close it with `close()` or use it in a `with`."""

    def __init__(self, connection: sqlite3.Connection, path: str, clock: Clock) -> None:
        self._connection: BookConnection = connection  # type: ignore[assignment]
        self._path = path
        self._clock = clock
        self._lock = threading.RLock()

    @classmethod
    def open(cls, path: Path | str, *, clock: Clock = utc_now,
             migrations_to_take: Sequence[migrations.Migration] = MIGRATIONS, scale_source: ScaleSourceReader | None = None) -> DeckDatabase:
        """Open (and make, with its folder) the file at `path`, and take the steps of the tables it has not taken.
        `":memory:"` opens a file that lives only as long as the connection. `migrations_to_take` is for a test that
        brings a file up in steps. A file that has taken steps and has more to take is copied first (`store/before_step_copy.py`). `scale_source` gives the yardstick to the step that turns dollars into % (see `store/scale.py`)."""
        text = str(path)
        if text != MEMORY_PATH:
            Path(text).parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(text, timeout=BUSY_TIMEOUT_SEC, isolation_level=None, check_same_thread=False, factory=BookConnection)
        connection.row_factory = sqlite3.Row
        try:
            connection.execute("PRAGMA foreign_keys = ON")
            if text != MEMORY_PATH:
                connection.execute("PRAGMA journal_mode = WAL")
                taken = migrations.current_version(connection)
                if 0 < taken < len(migrations_to_take):
                    take_before_step_copy(Path(text), taken + 1)
            migrations.apply_migrations(connection, migrations_to_take, format_time(clock()), migrations.MigrationInputs(scale_source))
        except BaseException:
            connection.close()
            raise
        return cls(connection, text, clock)

    @property
    def path(self) -> str:
        return self._path

    @property
    def parties(self) -> PartyForm:
        """The form tiers are written in this book (no word changed for a book with no boundary)."""
        return self._connection.parties

    def use_parties(self, form: PartyForm) -> None:
        """Write and read tier ids in `form` from now on (`doors/book_parties.py` gives the form of a book with a boundary)."""
        with self._lock:
            self._connection.parties = form

    @property
    def is_company(self) -> bool:
        """Whether this book is a company's (it declares a boundary): a project made there says whom it is for."""
        return company_of(self._connection)

    def use_company(self, company: bool) -> None:
        """Say whether this book is a company's (`doors/open_books.py` gives it from the declaration of the book)."""
        with self._lock:
            self._connection.company = company

    def use_book_name(self, name: str) -> None:
        """Say under which name the book is declared (`store/open_book.py`): how a row of it is written `<name>#<number>`."""
        with self._lock:
            self._connection.book = name

    def now(self) -> str:
        """The time a write is stamped with, as the text Deck stores."""
        return format_time(self._clock())

    def stamp(self, at: str | None = None) -> str:
        """The time a write is stamped with: `at` (ISO 8601, for a record kept at the time it was really written, as when rows
        are moved from another list), else the time now. Raises `Refused(["invalid_time"])` for an `at` that does not
        parse."""
        if at is None:
            return self.now()
        moment = parse_time(at)
        if moment is None:
            raise Refused(["invalid_time"])
        return format_time(moment)

    def today(self) -> date:
        """The calendar day on this machine now."""
        return self._clock().astimezone().date()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Hold the file for one write: everything done inside is kept together, or none of it is when it raises."""
        with self._lock:
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                yield self._connection
            except BaseException:
                self._connection.execute("ROLLBACK")
                raise
            self._connection.execute("COMMIT")

    @contextmanager
    def reading(self) -> Iterator[sqlite3.Connection]:
        """The connection for a read, held so that no write runs in between two of its queries."""
        with self._lock:
            yield self._connection

    def close(self) -> None:
        with self._lock:
            self._connection.close()

    def __enter__(self) -> DeckDatabase:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()
