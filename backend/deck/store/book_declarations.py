"""Reading the declaration files of the books from their folder: every `*.txt` there, by name. The folder is the `deck_books_dir`
of the client's configuration, else `config/deck/books` under the platform root, and that else only for a backend that runs as
the platform's own (`runs_at_platform_root`): a test, a sample or a backend started for a picture keeps its configuration and
its data folder somewhere else, so with no `deck_books_dir` of its own it declares no book and cannot open the real books.
There is no guess at where a root might be (a `~/agent-platform` of the home folder was one, and the tests of a developer's
machine wrote their rows into the real book through it). A folder that is not there declares no book. Used by
`store/open_book.py` and `loops.py`.
"""
from __future__ import annotations

from pathlib import Path

from backend._common import config as _config
from backend._common import paths
from backend.deck.book_declaration import BookDeclarations
from backend.deck.rules.book_declarations import parse_declarations

DECLARATION_PATTERN = "*.txt"


def platform_root() -> Path | None:
    """The platform root (`AGENT_PLATFORM_ROOT`), or `None` where this backend has none."""
    return paths.PLATFORM_ROOT


def runs_at_platform_root() -> bool:
    """Whether this backend is the platform's own: it has a root, and its configuration file and its data folder are the ones
    the root gives. A backend that is moved off them (`CPC_CONFIG_PATH`, `CPC_DATA_DIR`, a test's configuration) is isolated."""
    root = platform_root()
    if root is None:
        return False
    return (_config.CONFIG_PATH == root.joinpath("config", paths.TOOL_NAME, "config.json")
            and paths.DATA_DIR == root.joinpath("state", paths.TOOL_NAME, "data"))


def default_declaration_folder() -> Path | None:
    """`config/deck/books` under the platform root, for a backend that runs as the platform's own; `None` for any other."""
    root = platform_root()
    return root.joinpath("config", "deck", "books") if root is not None and runs_at_platform_root() else None


def declaration_folder() -> Path | None:
    """Where the declaration files are: the configuration's `deck_books_dir`, else the default; `None` where there is neither."""
    configured = _config.get_config().get("deck_books_dir")
    if isinstance(configured, str) and configured.strip():
        return Path(configured).expanduser()
    return default_declaration_folder()


def read_declarations(folder: Path | None = None, *, home: Path | None = None) -> BookDeclarations:
    """The books declared in `folder` (the declaration folder when not given; no book where there is none). A file that cannot
    be read is reported, not raised."""
    where = folder if folder is not None else declaration_folder()
    files: list[tuple[str, str]] = []
    problems: list[str] = []
    for path in sorted(where.glob(DECLARATION_PATTERN)) if where is not None and where.is_dir() else []:
        try:
            files.append((path.name, path.read_text(encoding="utf-8")))
        except (OSError, UnicodeDecodeError) as error:
            problems.append(f"{path.name}: unreadable ({type(error).__name__})")
    parsed = parse_declarations(files, home if home is not None else Path.home())
    return BookDeclarations(parsed.books, (*problems, *parsed.problems), parsed.remote)
