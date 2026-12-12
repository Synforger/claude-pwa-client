"""Reading the declaration files of the books from their folder: every `*.txt` there, by name. The folder is the `deck_books_dir`
of the client's configuration, else `config/deck/books` under the platform root (`~/agent-platform` where there is no
root). A folder that is not there declares no book. Used by `store/open_book.py` and `loops.py`.
"""
from __future__ import annotations

from pathlib import Path

from backend._common import config as _config
from backend._common import paths
from backend.deck.book_declaration import BookDeclarations
from backend.deck.rules.book_declarations import parse_declarations

DECLARATION_PATTERN = "*.txt"
DEFAULT_ROOT_FOLDER = "agent-platform"


def platform_root() -> Path:
    """The platform root: `AGENT_PLATFORM_ROOT`, else `~/agent-platform` where there is no root."""
    return paths.PLATFORM_ROOT if paths.PLATFORM_ROOT is not None else Path.home() / DEFAULT_ROOT_FOLDER


def declaration_folder() -> Path:
    """Where the declaration files are: the configuration's `deck_books_dir`, else the default."""
    configured = _config.get_config().get("deck_books_dir")
    if isinstance(configured, str) and configured.strip():
        return Path(configured).expanduser()
    return platform_root() / "config" / "deck" / "books"


def read_declarations(folder: Path | None = None, *, home: Path | None = None) -> BookDeclarations:
    """The books declared in `folder` (the declaration folder when not given). A file that cannot be read is reported, not
    raised."""
    where = folder if folder is not None else declaration_folder()
    files: list[tuple[str, str]] = []
    problems: list[str] = []
    for path in sorted(where.glob(DECLARATION_PATTERN)) if where.is_dir() else []:
        try:
            files.append((path.name, path.read_text(encoding="utf-8")))
        except (OSError, UnicodeDecodeError) as error:
            problems.append(f"{path.name}: unreadable ({type(error).__name__})")
    parsed = parse_declarations(files, home if home is not None else Path.home())
    return BookDeclarations(parsed.books, (*problems, *parsed.problems))
