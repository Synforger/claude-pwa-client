"""The rows of an answer that name a file, for the commands of `tabs ide` whose answer carries paths of files the tab
did not name: the rows this tab may not read are left out (the guard's judgement, `guard.py`), and what is printed for
a row and for the rows left out. Imported by the files of those commands in this folder."""
from __future__ import annotations

from backend.cli.ide_commands import guard


def readable_rows(rows: list[dict]) -> tuple[list[dict], int]:
    """The rows of `rows` whose `file` this tab may read, in their order, and how many rows were left out."""
    kept_files, _ = guard.readable([row["file"] for row in rows])
    allowed = set(kept_files)
    kept = [row for row in rows if row["file"] in allowed]
    return kept, len(rows) - len(kept)


def span(row: dict) -> str:
    """`<file>:<start>` for one line, `<file>:<start>-<end>` for more."""
    lines = str(row["start"]) if row["start"] == row["end"] else f"{row['start']}-{row['end']}"
    return f"{row['file']}:{lines}"


def dropped_line(dropped: int) -> list[str]:
    """The line that says how many rows the answer leaves out, none when it leaves out none."""
    note = "more than the answer holds, not a file on disk, or a file this tab may not read"
    return [f"dropped: {dropped} ({note})"] if dropped else []
