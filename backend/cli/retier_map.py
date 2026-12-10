"""The map `cpc retier` moves tiers by, as pure functions: read from its text, and applied to a tier, to a path below the
agent's folder, and backwards (= from where something is now to where it was). Called by `retier.py` and the files that
work out the changes.

The file has one pair a line, `<old head> <new head>` split by blanks; a line that starts with `#` and an empty line are
not read. A value moves when it is an old head or starts with `<old head>/`; the longest old head that fits is taken, and
a value no head fits stays. No new head may fit an old head, so moving twice changes nothing.
"""

from __future__ import annotations

from pathlib import Path, PurePosixPath


class RetierMapError(ValueError):
    """A map file that cannot be used. The message names the line by its number and never repeats it."""


class RetierMap:
    """The pairs of heads of one map file, longest old head first."""

    def __init__(self, pairs: list[tuple[str, str]]) -> None:
        self.pairs = sorted(pairs, key=lambda pair: len(pair[0]), reverse=True)
        self._backwards = sorted(((new, old) for old, new in pairs), key=lambda pair: len(pair[0]), reverse=True)

    @staticmethod
    def parse(text: str) -> RetierMap:
        """The map a file's text writes. Raises `RetierMapError` for a line that is not two relative heads, an old head
        written twice, or a new head that would move again."""
        pairs: list[tuple[str, str]] = []
        numbers: list[int] = []
        for number, line in enumerate(text.splitlines(), start=1):
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            heads = stripped.split()
            if len(heads) != 2 or not all(_is_head(head) for head in heads):
                raise RetierMapError(f"{number} 行目が `<古い頭> <新しい頭>` ではありません")
            if any(heads[0] == old for old, _ in pairs):
                raise RetierMapError(f"{number} 行目の古い頭は、 前の行にもあります")
            pairs.append((heads[0], heads[1]))
            numbers.append(number)
        retier_map = RetierMap(pairs)
        for number, (_, new) in zip(numbers, pairs):
            if retier_map.moved(new) is not None:
                raise RetierMapError(f"{number} 行目の新しい頭が古い頭に当たります (= 打つたびに動き続けます)")
        return retier_map

    @property
    def old_heads(self) -> list[str]:
        return [old for old, _ in self.pairs]

    def moved(self, tier: str) -> str | None:
        """The tier `tier` moves to, or None when no old head fits it."""
        return _swapped(tier, self.pairs)

    def tier_before(self, tier: str) -> str | None:
        """The tier that moved to `tier`, or None when no new head fits it."""
        return _swapped(tier, self._backwards)

    def moved_path(self, path: Path, agent_folder: Path) -> Path | None:
        """The path `path` moves to when it is below `agent_folder` and its part there moves, else None."""
        return _swapped_below(path, agent_folder, self.pairs)

    def move_of(self, path: Path, agent_folder: Path) -> tuple[Path, Path] | None:
        """(where it was, where it goes) for a path found below `agent_folder` that the map moves, whether its folder
        has been moved yet or not; None for a path the map has nothing to do with."""
        after = self.moved_path(path, agent_folder)
        if after is not None:
            return path, after
        before = _swapped_below(path, agent_folder, self._backwards)
        return None if before is None else (before, path)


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
