"""The map `cpc retier` moves tiers by, as pure functions: read from its file, and applied to a tier, to a path below the
agent's folder, and backwards (= from where a folder is now to where it was). Called by `retier_stores.py`.

The file has one pair a line, `<old head> <new head>` split by blanks; a line that starts with `#` and an empty line are
not read. A value moves when it is an old head or starts with `<old head>/`; the longest old head that fits is taken, and
a value no head fits stays. A value already in the new form starts with no old head, so moving twice changes nothing.
"""

from __future__ import annotations

from pathlib import Path, PurePosixPath


class RetierMapError(ValueError):
    """A line of the map file that is not a pair of heads."""


class RetierMap:
    """The pairs of heads of one map file, longest old head first."""

    def __init__(self, pairs: list[tuple[str, str]]) -> None:
        self.pairs = sorted(pairs, key=lambda pair: len(pair[0]), reverse=True)
        self._backwards = sorted(((new, old) for old, new in pairs), key=lambda pair: len(pair[0]), reverse=True)

    @staticmethod
    def parse(text: str) -> RetierMap:
        """The map a file's text writes. Raises `RetierMapError` naming the first line that is not two relative heads."""
        pairs = []
        for number, line in enumerate(text.splitlines(), start=1):
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            heads = stripped.split()
            if len(heads) != 2 or not all(_is_head(head) for head in heads):
                raise RetierMapError(f"{number} 行目が `<古い頭> <新しい頭>` ではありません: {line}")
            pairs.append((heads[0], heads[1]))
        return RetierMap(pairs)

    def moved(self, tier: str) -> str | None:
        """The tier `tier` moves to, or None when no old head fits it."""
        return _swapped(tier, self.pairs)

    def moved_path(self, path: Path, agent_folder: Path) -> Path | None:
        """The path `path` moves to when it is below `agent_folder` and its part there moves, else None."""
        return _swapped_below(path, agent_folder, self.pairs)

    def path_before(self, path: Path, agent_folder: Path) -> Path | None:
        """Where `path` (= below `agent_folder`, in the new form) was before the move, or None when no new head fits."""
        return _swapped_below(path, agent_folder, self._backwards)


def _is_head(head: str) -> bool:
    parts = PurePosixPath(head).parts
    return bool(parts) and not head.startswith("/") and ".." not in parts and "/".join(parts) == head


def _swapped(value: str, pairs: list[tuple[str, str]]) -> str | None:
    for head, into in pairs:
        if value == head:
            return into
        if value.startswith(f"{head}/"):
            return into + value[len(head):]
    return None


def _swapped_below(path: Path, agent_folder: Path, pairs: list[tuple[str, str]]) -> Path | None:
    try:
        inside = path.relative_to(agent_folder).as_posix()
    except ValueError:
        return None
    swapped = _swapped(inside, pairs)
    return None if swapped is None else agent_folder / swapped
