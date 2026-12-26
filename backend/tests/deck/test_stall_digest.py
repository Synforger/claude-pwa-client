"""The once-a-day digest of what stands still: who is told of what, how often, and from when."""
from __future__ import annotations

import asyncio
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterator

import pytest

from backend.cli import deck_digest_preview
from backend.deck import loops
from backend.deck.service import item_service, pending_notice_service, stall_digest_service
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import OPERATOR, NoticeKind, State
from backend.tests.deck.builders import ACTUALS, ESTIMATES, HUMAN, emptied, goal, project, subtask, tab, task
from backend.tests.deck.deck_env import deck_env, make_tree  # noqa: F401

ASKER = "a:tiers/Asker"
DOER = "a:tiers/Doer"
ASKING = tab(ASKER, "ses_asker")
DOING = tab(DOER, "ses_doer")


class SetClock:
    """A clock a test sets to a time of this machine; it passes one second each time it is read."""

    def __init__(self) -> None:
        self.moment = _local(1, 10)

    def set(self, day: int, hour: int) -> None:
        self.moment = _local(day, hour)

    def __call__(self) -> datetime:
        self.moment += timedelta(seconds=1)
        return self.moment


def _local(day: int, hour: int) -> datetime:
    return datetime(2026, 12, day, hour, 0).astimezone().astimezone(timezone.utc)


@pytest.fixture
def clock() -> SetClock:
    return SetClock()


@pytest.fixture
def database(clock: SetClock) -> Iterator[DeckDatabase]:
    with DeckDatabase.open(":memory:", clock=clock) as opened:
        yield opened


def _tree(database: DeckDatabase) -> int:
    """A goal and a project of the asker. -> the project's id."""
    goal_id = item_service.create_item(database, HUMAN, goal(owner=ASKER)).id
    return item_service.create_item(database, HUMAN, project(parent_id=goal_id, owner=ASKER)).id


def _task(database: DeckDatabase, project_id: int, **changes) -> int:
    """A task the asker made for the doer."""
    values = {"parent_id": project_id, "assignee": DOER, "due": "2026-12-10", **ESTIMATES, **changes}
    return item_service.create_item(database, ASKING, task(**values)).id


def _done(database: DeckDatabase, item_id: int, writer=DOING) -> None:
    item_service.update_item(database, writer, item_id, dict(ACTUALS))
    item_service.move_state(database, writer, item_id, State.DONE, evidence="https://example.test/proof")


def _look(database: DeckDatabase, machines: dict[str, str] | None = None) -> dict[str, str]:
    """One look of the patrol. -> the text of each digest made, by whom it goes to."""
    kept = stall_digest_service.make_digests(database, "personal", machine_of=(machines or {}).get)
    assert all(pending.notice.kind is NoticeKind.DIGEST for pending in kept)
    for pending in kept:
        pending_notice_service.mark_delivered(database, pending.id)
    return {pending.notice.to: pending.notice.detail for pending in kept}


def _numbers(text: str, heading: str) -> list[int]:
    """The row numbers listed under the heading that holds `heading`."""
    found: list[int] = []
    inside = False
    for line in text.splitlines():
        if line.startswith("## "):
            inside = heading in line
        elif inside and line.startswith("#"):
            found.append(int(line[1:].split()[0]))
    return found


OVERDUE = "期日を過ぎた"
LATE = "期日から 2 日以上"
DONE = "済になった"
READY = "下が全部済んだ"
GIVEN_UP = "届かなかった"


def test_an_overdue_row_goes_to_its_holder_every_day_and_to_the_asker_once_for_each_due_day(database, clock) -> None:
    row = _task(database, _tree(database))
    clock.set(10, 10)
    assert _look(database) == {}
    clock.set(11, 10)
    first = _look(database)
    assert set(first) == {DOER} and _numbers(first[DOER], OVERDUE) == [row] and f"#{row} 期日 12-10" in first[DOER]
    clock.set(12, 10)
    second = _look(database)
    assert _numbers(second[DOER], OVERDUE) == [row] and _numbers(second[ASKER], LATE) == [row]
    clock.set(13, 10)
    assert set(_look(database)) == {DOER}
    item_service.update_item(database, ASKING, row, {"due": "2026-12-14"})
    clock.set(16, 10)
    assert _numbers(_look(database)[ASKER], LATE) == [row]


def test_one_digest_a_day_from_nine_oclock_also_across_a_restart(tmp_path: Path, clock) -> None:
    path = tmp_path / "book.sqlite"
    with DeckDatabase.open(path, clock=clock) as database:
        _task(database, _tree(database))
        clock.set(11, 8)
        assert _look(database) == {}
        clock.set(11, 9)
        assert set(_look(database)) == {DOER}
    with DeckDatabase.open(path, clock=clock) as database:
        clock.set(11, 15)
        assert _look(database) == {}
        clock.set(12, 9)
        assert DOER in _look(database)


def test_done_rows_are_told_once_to_the_asker_and_only_those_done_after_the_first_look(database, clock) -> None:
    project_id = _tree(database)
    before, after = _task(database, project_id, due="2026-12-30"), _task(database, project_id, due="2026-12-30", title="second")
    _task(database, project_id, due="2026-12-30", title="third")
    _done(database, before)
    clock.set(2, 8)
    assert _look(database) == {}
    _done(database, after)
    clock.set(2, 10)
    told = _look(database)
    assert set(told) == {ASKER} and _numbers(told[ASKER], DONE) == [after]
    clock.set(3, 10)
    assert _look(database) == {}


@pytest.mark.parametrize("changes", [
    {"assignee": OPERATOR}, {"assignee": "a person"}, {"assignee": None}, {"state": State.PROVISIONAL},
    {"state": State.WAITING, "waiting_on": "a release", "next_check": "2026-12-23"},
])
def test_rows_of_nobody_the_operator_a_person_a_proposal_and_waits_are_left_out(database, clock, changes) -> None:
    project_id = _tree(database)
    if changes == {"assignee": None}:
        emptied(database, _task(database, project_id), "assignee")
    else:
        _task(database, project_id, **changes)
    clock.set(20, 10)
    assert _look(database) == {}


def test_a_row_the_asker_holds_itself_is_not_told_back_to_it(database, clock) -> None:
    row = _task(database, _tree(database), assignee=ASKER)
    clock.set(20, 10)
    told = _look(database)
    assert set(told) == {ASKER} and _numbers(told[ASKER], OVERDUE) == [row] and _numbers(told[ASKER], LATE) == []


def test_a_request_is_a_row_like_a_task(database, clock) -> None:
    project_id = _tree(database)
    parent = _task(database, project_id, due="2026-12-30", assignee=ASKER)
    request = item_service.create_item(database, ASKING, subtask(parent_id=parent, assignee=DOER, due="2026-12-05")).id
    clock.set(6, 10)
    assert _numbers(_look(database)[DOER], OVERDUE) == [request]


def test_a_project_with_everything_under_it_done_is_told_to_its_owner_once_each_time_it_gets_there(database, clock) -> None:
    project_id = _tree(database)
    row = _task(database, project_id, assignee=ASKER, due="2026-12-30")
    clock.set(2, 10)
    assert _look(database) == {}
    _done(database, row, ASKING)
    clock.set(3, 10)
    assert _numbers(_look(database)[ASKER], READY) == [project_id]
    clock.set(4, 10)
    assert _look(database) == {}
    again = _task(database, project_id, assignee=ASKER, due="2026-12-30", title="more")
    clock.set(4, 11)
    assert _look(database) == {}
    _done(database, again, ASKING)
    clock.set(5, 10)
    assert _numbers(_look(database)[ASKER], READY) == [project_id]


def test_an_assigned_notice_given_up_is_told_once_to_the_tier_that_gave_the_row(database, clock) -> None:
    row = _task(database, _tree(database), due="2026-12-30")
    pending_notice_service.keep_notices(database, [_assigned(row)])
    clock.set(1, 12)
    assert _look(database) == {}
    clock.set(9, 10)
    pending_notice_service.give_up_old(database)
    told = _look(database)
    assert set(told) == {ASKER} and _numbers(told[ASKER], GIVEN_UP) == [row]
    clock.set(10, 10)
    assert _look(database) == {}


def _assigned(row: int):
    from backend.deck.notice import Notice

    return Notice(NoticeKind.ASSIGNED, DOER, row, "task")


def test_the_other_machines_tab_of_a_tier_is_addressed_by_its_machine(database, clock) -> None:
    goal_id = item_service.create_item(database, HUMAN, goal(owner=ASKER)).id
    project_id = item_service.create_item(database, HUMAN, project(parent_id=goal_id, owner=ASKER)).id
    asking = tab(ASKER, "company:ses_asker")
    row = item_service.create_item(database, asking, task(parent_id=project_id, assignee=DOER, due="2026-12-10", **ESTIMATES)).id
    item_service.move_state(database, tab(DOER, "company:ses_doer"), row, State.DOING, session_id="conv")
    clock.set(20, 10)
    told = _look(database, {"company:ses_asker": "company", "company:ses_doer": "company"})
    assert set(told) == {f"company:{ASKER}", f"company:{DOER}"}


def test_an_owed_digest_is_not_joined_by_a_second_one(database, clock) -> None:
    _task(database, _tree(database))
    clock.set(11, 10)
    assert len(stall_digest_service.make_digests(database, "personal", machine_of={}.get)) == 1
    clock.set(12, 10)
    later = stall_digest_service.make_digests(database, "personal", machine_of={}.get)
    assert [pending.notice.to for pending in later] == [ASKER]


def test_a_kind_lists_at_most_25_rows_and_counts_the_rest(database, clock) -> None:
    project_id = _tree(database)
    rows = [_task(database, project_id, title=f"task {number}") for number in range(27)]
    clock.set(11, 10)
    text = _look(database)[DOER]
    assert len(_numbers(text, OVERDUE)) == 25 and "ほか 2 件" in text
    assert text.startswith("Deck の止まっている物のまとめ (帳面 personal、2026-12-11)")
    assert "task 1" not in text and set(_numbers(text, OVERDUE)) <= set(rows)


def test_the_preview_counts_each_recipient_and_leaves_the_file_as_it_was(tmp_path: Path, clock) -> None:
    path = tmp_path / "copy.sqlite"
    with DeckDatabase.open(path, clock=clock) as database:
        project_id = _tree(database)
        _task(database, project_id, title="secret title")
        _done(database, _task(database, project_id, due="2026-12-30"))
    before = _dump(path)
    lines = deck_digest_preview.preview_lines(path, today=datetime(2026, 12, 20).date(), machines=())
    assert lines == [f"{ASKER}  通数 1  行数 1", f"{DOER}  通数 1  行数 1"]
    assert _dump(path) == before


def test_the_preview_command_takes_one_file_and_prints_the_counts(tmp_path: Path, clock, capsys) -> None:
    path = tmp_path / "copy.sqlite"
    with DeckDatabase.open(path, clock=clock) as database:
        _task(database, _tree(database))
    assert deck_digest_preview.main([str(path)]) == 0
    assert f"{DOER}  通数 1  行数 1" in capsys.readouterr().out
    assert deck_digest_preview.main([]) == 2
    assert deck_digest_preview.main([str(tmp_path / "missing.sqlite")]) == 2


def _dump(path: Path) -> list[str]:
    connection = sqlite3.connect(path)
    try:
        return list(connection.iterdump())
    finally:
        connection.close()


def test_the_patrol_makes_the_digests_of_the_declared_books_and_sends_them(deck_env, monkeypatch) -> None:
    ids = make_tree(deck_env)
    with sqlite3.connect(deck_env.root / "state" / "personal.sqlite") as connection:  # a due day long past: the doors keep it inside the dates above
        connection.execute("UPDATE items SET due = '2000-01-02' WHERE id = ?", (ids["task"],))
    monkeypatch.setattr(stall_digest_service, "DIGEST_HOUR", 0)
    deck_env.typed.clear()
    asyncio.run(loops.resend_owed_notices())
    (tab_id, text), = [sent for sent in deck_env.typed if 'kind="digest"' in sent[1]]
    assert tab_id == "ses_deck" and f"#{ids['task']} 期日 01-02" in text and "tabs deck show <番号> --book personal" in text
    deck_env.typed.clear()
    asyncio.run(loops.resend_owed_notices())
    assert deck_env.typed == []
