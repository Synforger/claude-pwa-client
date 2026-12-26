"""How many digests of what stands still each recipient would get from a book, and how many rows each would hold, before anything is sent:

    python -m backend.cli.deck_digest_preview <copy of a book file>

It reads the file and writes nothing; it prints no title and no row number. Run it on a copy of a book: the first day of the digest is what a book
no look was at yet would tell (every row past its due, nothing that was done before).
"""
from __future__ import annotations

import sqlite3
import sys
import urllib.parse
from collections.abc import Collection
from datetime import date, datetime, time
from pathlib import Path

from backend._common import config as _config
from backend.deck.doors.notice_relay import notice_route
from backend.deck.service import stall_digest_service
from backend.deck.store.deck_database import BookConnection


def preview_lines(path: Path, *, today: date, machines: Collection[str]) -> list[str]:
    """One line for each recipient of the book file `path` on `today`: who, how many messages, how many rows."""

    def machine_of(writer: str) -> str | None:
        found = notice_route.remote_tab_of(writer, machines)
        return found[0] if found is not None else None

    connection = sqlite3.connect(f"file:{urllib.parse.quote(str(path.resolve()))}?mode=ro", uri=True, factory=BookConnection)
    connection.row_factory = sqlite3.Row
    try:
        digests = stall_digest_service.digests_now(connection, today, datetime.combine(today, time.max).astimezone(), machine_of)
    finally:
        connection.close()
    return [f"{digest.to}  通数 1  行数 {digest.row_count}" for digest in digests]


def main(argv: list[str]) -> int:
    if len(argv) != 1 or not Path(argv[0]).is_file():
        print("usage: python -m backend.cli.deck_digest_preview <copy of a book file>", file=sys.stderr)
        return 2
    lines = preview_lines(Path(argv[0]), today=date.today(), machines=_config.AGENT_MESSAGE_PEERS)
    print("\n".join(lines) if lines else "no digest")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
