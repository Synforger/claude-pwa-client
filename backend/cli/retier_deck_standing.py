"""What `cpc retier` does to the standing rows of Deck (the project "daily errands (<tab name>)" and the task "waiting on a
decision" of each tab, `deck/rules/permanent_names.py`) when a tier gets a new name. Pure: it takes the rows as read and gives
the statements to run; called by `retier_deck.py`.

The keys and the text of a standing row are made from the tab name (`standing_name` of the tier id), so a renamed tier
leaves them under the old name. A row whose key names an old tab name gets the key made from the new name, and its title and
deliverable too when they are still the text the client made. When the new key is already a row's (= the new tier's tab woke
up first and made its own pair), the old row is folded into it instead: its child rows go under that row after the ones it has,
in their order, its links, labels and owed notices follow, and it is removed. A standing project is folded with the waiting task
under it. Rows that are not standing rows are not touched here.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from backend.deck.rules import permanent_names as names

PROJECT_PREFIX = names.tab_project_key("")
TASK_PREFIX = names.waiting_task_key("")


@dataclass(frozen=True)
class StandingRow:
    """The columns of a row of `items` that the folding reads."""

    id: int
    parent_id: int | None
    position: int
    permanent_key: str | None
    title: str
    deliverable: str | None


@dataclass
class StandingChanges:
    """The statements (run in this order), the rows given a new key, and the folded rows as (old id, id it went into)."""

    statements: list[tuple[str, tuple[object, ...]]] = field(default_factory=list)
    rekeyed: set[int] = field(default_factory=set)
    folds: list[tuple[int, int]] = field(default_factory=list)

    @property
    def removed(self) -> set[int]:
        return {old for old, _ in self.folds}


def standing_changes(rows: list[StandingRow], renames: dict[str, str]) -> StandingChanges:
    """The changes of the standing `rows` when the tab names in `renames` (old name → new name) change."""
    changes = StandingChanges()
    by_key = {row.permanent_key: row for row in rows if row.permanent_key}
    new_keys: dict[int, str] = {}
    twins: dict[int, int] = {}
    for row in sorted(rows, key=lambda each: each.id):
        found = _renamed_key(row.permanent_key, renames)
        if found is None:
            continue
        new_key = found[0]
        twin = by_key.get(new_key)
        if twin is not None and twin.id != row.id:
            twins[row.id] = twin.id
        else:
            new_keys[row.id] = new_key
            by_key[new_key] = row
    children: dict[int | None, list[StandingRow]] = defaultdict(list)
    for row in sorted(rows, key=lambda each: (each.position, each.id)):
        children[row.parent_id].append(row)
    next_position: dict[int, int] = {}
    # a task goes before the project it is under, so that the project is folded with what is left of it
    by_id = {row.id: row for row in rows}
    for old_id in sorted(twins, key=lambda each: _is_project(by_id[each])):
        twin_id = twins[old_id]
        for child in children[old_id]:
            if child.id in twins:
                continue
            position = next_position.setdefault(twin_id, _end_of(children[twin_id]))
            next_position[twin_id] = position + 1
            changes.statements.append(("UPDATE items SET parent_id = ?, position = ? WHERE id = ?", (twin_id, position, child.id)))
        changes.statements.extend(_followed(old_id, twin_id))
        changes.folds.append((old_id, twin_id))
    for row in rows:
        if row.id not in new_keys:
            continue
        old_name, new_name = _names_of(row.permanent_key, renames)
        title = names.tab_project_title(new_name) if row.title == names.tab_project_title(old_name) else row.title
        deliverable = (names.tab_project_deliverable(new_name)
                       if row.deliverable == names.tab_project_deliverable(old_name) else row.deliverable)
        changes.statements.append(("UPDATE items SET permanent_key = ?, title = ?, deliverable = ? WHERE id = ?",
                                   (new_keys[row.id], title, deliverable, row.id)))
        changes.rekeyed.add(row.id)
    return changes


def _is_project(row: StandingRow) -> bool:
    return bool(row.permanent_key) and row.permanent_key.startswith(PROJECT_PREFIX)


def _renamed_key(key: str | None, renames: dict[str, str]) -> tuple[str, str] | None:
    """(the key made from the new name, the old name) for a standing key whose name is renamed, else None."""
    for prefix in (PROJECT_PREFIX, TASK_PREFIX):
        if key is not None and key.startswith(prefix):
            old = key[len(prefix):]
            new = renames.get(old)
            return (prefix + new, old) if new is not None else None
    return None


def _names_of(key: str | None, renames: dict[str, str]) -> tuple[str, str]:
    found = _renamed_key(key, renames)
    assert found is not None and key is not None
    return found[1], renames[found[1]]


def _end_of(rows: list[StandingRow]) -> int:
    return max((row.position for row in rows), default=-1) + 1


def _followed(old_id: int, twin_id: int) -> list[tuple[str, tuple[object, ...]]]:
    """What refers to the folded row follows it to the row it goes into, and the row is removed."""
    return [
        ("UPDATE links SET item_id = ? WHERE item_id = ?", (twin_id, old_id)),
        ("UPDATE links SET other_id = ? WHERE other_id = ?", (twin_id, old_id)),
        ("UPDATE OR IGNORE item_labels SET item_id = ? WHERE item_id = ?", (twin_id, old_id)),
        ("DELETE FROM item_labels WHERE item_id = ?", (old_id,)),
        ("UPDATE pending_notices SET item_id = ? WHERE item_id = ?", (twin_id, old_id)),
        ("DELETE FROM items WHERE id = ?", (old_id,)),
    ]
