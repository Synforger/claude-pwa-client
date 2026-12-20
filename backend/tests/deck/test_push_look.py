"""A look of the push to the operator's device in the books: the first look marks and tells nothing, a new line of "your turn" or a done
row the operator asked for is told once as one message, a restart tells nothing again, a send that failed is tried again, and the
setting that switches the push off. The timer and the migration that makes the marks are here too."""
from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest

from backend._common import config as config_mod
from backend.deck import loops, push_loop
from backend.deck.doors import push_look, push_sender
from backend.deck.proposal import ProposalWords
from backend.deck.rules.push_message import PushMessage
from backend.deck.service import item_service, question_service
from backend.deck.sample.ticking_clock import TickingClock
from backend.deck.store.deck_database import MEMORY_PATH, DeckDatabase
from backend.deck.store.migration_list import MIGRATIONS
from backend.deck.vocabulary import State
from backend.tests.deck.builders import ESTIMATES, HUMAN, asked_form, build_tree, operator_subtask, subtask, tab, tab_project, task

ALPHA = tab("alpha", "tab-alpha")


class Sent:
    """What the look sent, in a list (and what it does when a send is to fail)."""

    def __init__(self, *, fail: bool = False) -> None:
        self.messages: list[PushMessage] = []
        self.fail = fail

    async def __call__(self, message: PushMessage) -> None:
        if self.fail:
            raise RuntimeError("the push service is down")
        self.messages.append(message)

    @property
    def bodies(self) -> list[str]:
        return [message.body for message in self.messages]


def look(database: DeckDatabase, sent: Sent, *, enabled: bool = True, book: str = "personal") -> int:
    return asyncio.run(push_look.look_for_pushes([(book, database)], sent, enabled=enabled))


def ask(database: DeckDatabase, ids: dict, title: str, **changes) -> int:
    return item_service.create_item(database, ALPHA, operator_subtask(parent_id=ids["task"], title=title, **changes)).id or 0


def finish(database: DeckDatabase, item_id: int) -> None:
    item_service.move_state(database, ALPHA, item_id, State.DOING)
    item_service.record_actual(database, ALPHA, item_id, head_pct=1.0, children_pct=2.0, hours=3.0)
    item_service.move_state(database, ALPHA, item_id, State.DONE, evidence="merged https://example.test/proof")


def test_the_first_look_marks_what_the_book_holds_and_tells_nothing_then_or_later(database: DeckDatabase) -> None:
    ids = build_tree(database)
    ask(database, ids, "an old question")
    sent = Sent()
    assert look(database, sent) == 0 and look(database, sent) == 0
    assert sent.messages == []


def test_a_new_question_is_told_once_as_your_turn_with_its_title_only(database: DeckDatabase) -> None:
    ids = build_tree(database)
    sent = Sent()
    look(database, sent)
    ask(database, ids, "Which colour?", recommendation="SECRET-RECOMMENDATION", description="SECRET-BODY")
    assert look(database, sent) == 1
    assert sent.bodies == ["あなたの番 1 件: Which colour?"] and sent.messages[0].title == "Deck"
    assert look(database, sent) == 0 and len(sent.messages) == 1


def test_what_comes_between_two_looks_goes_as_one_message_with_the_count_and_the_first_title(database: DeckDatabase) -> None:
    ids = build_tree(database)
    sent = Sent()
    look(database, sent)
    ask(database, ids, "First", due="2026-12-12")
    ask(database, ids, "Second", due="2026-12-13")
    ask(database, ids, "Third", due="2026-12-14")
    look(database, sent)
    assert len(sent.messages) == 1 and sent.bodies[0].startswith("あなたの番 3 件: ") and sent.bodies[0].endswith("ほか")


def test_a_restart_that_opens_the_file_again_tells_nothing_it_told_before(tmp_path: Path) -> None:
    path = tmp_path / "book.sqlite"
    sent = Sent()
    with DeckDatabase.open(path) as first:
        ids = build_tree(first)
        look(first, sent)
        ask(first, ids, "Which colour?")
        look(first, sent)
    with DeckDatabase.open(path) as again:
        assert look(again, sent) == 0
    assert sent.bodies == ["あなたの番 1 件: Which colour?"]


def test_a_row_the_operator_asked_for_is_told_when_it_is_done_and_one_that_was_not_asked_for_is_not(database: DeckDatabase) -> None:
    ids = build_tree(database)
    asked = item_service.create_item(database, ALPHA, subtask(parent_id=ids["task"], title="the week view", request_text="please make it", **ESTIMATES)).id or 0
    own = item_service.create_item(database, ALPHA, subtask(parent_id=ids["task"], title="own work", **ESTIMATES)).id or 0
    sent = Sent()
    look(database, sent)
    finish(database, own)
    assert look(database, sent) == 0
    finish(database, asked)
    assert look(database, sent) == 1 and sent.bodies == ["済: the week view"]
    assert look(database, sent) == 0


def test_the_message_opens_the_card_of_one_done_row_and_the_your_turn_screen_in_every_other_case(database: DeckDatabase) -> None:
    ids = build_tree(database)
    first, second = (item_service.create_item(database, ALPHA, subtask(parent_id=ids["task"], title=title, request_text="please", **ESTIMATES)).id or 0
                     for title in ("first", "second"))
    sent = Sent()
    look(database, sent)
    finish(database, first)
    look(database, sent)
    ask(database, ids, "a question")
    look(database, sent)
    finish(database, second)
    ask(database, ids, "another question")
    look(database, sent)
    assert [message.url for message in sent.messages] == [f"/?deck=item&book=personal&id={first}", "/?deck=your-turn", "/?deck=your-turn"]


def test_two_done_rows_in_one_look_open_the_your_turn_screen(database: DeckDatabase) -> None:
    ids = build_tree(database)
    rows = [item_service.create_item(database, ALPHA, subtask(parent_id=ids["task"], title=title, request_text="please", **ESTIMATES)).id or 0
            for title in ("first", "second")]
    sent = Sent()
    look(database, sent)
    for row in rows:
        finish(database, row)
    look(database, sent)
    assert sent.bodies == ["済 2 件: firstほか"] and [message.url for message in sent.messages] == ["/?deck=your-turn"]


def test_the_operators_own_answer_closing_a_question_is_not_told_to_them(database: DeckDatabase) -> None:
    ids = build_tree(database)
    question = ask(database, ids, "Which colour?", request_text="decide the colour")
    sent = Sent()
    look(database, sent)
    item_service.answer_item(database, HUMAN, question, "blue")
    assert look(database, sent) == 0 and sent.messages == []


def test_a_bundle_of_proposals_is_told_by_its_summary_and_a_second_row_of_the_same_bundle_is_not_told_again(database: DeckDatabase) -> None:
    ids = build_tree(database)
    sent = Sent()
    look(database, sent)
    words = ProposalWords("why", "Move the rows", "the operator asked", "last", "now", "then")
    for title in ("one", "two"):
        item_service.make_item(database, ALPHA, task(parent_id=ids["project"], title=title, state=State.PROVISIONAL, due="2026-12-10"),
                               proposal="move", words=words if title == "one" else None)
        look(database, sent)
    assert sent.bodies == ["あなたの番 1 件: Move the rows"]


def test_a_sitting_of_changes_a_tab_made_is_told_once_and_a_second_change_of_the_same_sitting_is_not(database: DeckDatabase) -> None:
    ids = build_tree(database)
    made = tab_project(database, ALPHA, parent_id=ids["goal"], title="tab's project")
    sent = Sent()
    look(database, sent)
    item_service.update_item(database, ALPHA, made, {"title": "renamed"})
    look(database, sent)
    item_service.update_item(database, ALPHA, made, {"deliverable": "a new repo"})
    look(database, sent)
    assert sent.bodies == ["あなたの番 1 件: renamed"]


def test_a_send_that_failed_leaves_the_line_unmarked_and_the_next_look_tells_it(database: DeckDatabase) -> None:
    ids = build_tree(database)
    look(database, Sent())
    ask(database, ids, "Which colour?")
    with pytest.raises(RuntimeError):
        look(database, Sent(fail=True))
    sent = Sent()
    assert look(database, sent) == 1 and sent.bodies == ["あなたの番 1 件: Which colour?"]


def test_with_the_push_off_the_lines_are_marked_and_not_sent_so_that_turning_it_on_tells_only_what_comes_after(database: DeckDatabase) -> None:
    ids = build_tree(database)
    sent = Sent()
    look(database, sent)
    ask(database, ids, "While it was off")
    assert look(database, sent, enabled=False) == 0 and sent.messages == []
    assert look(database, sent) == 0
    ask(database, ids, "After")
    look(database, sent)
    assert sent.bodies == ["あなたの番 1 件: After"]


def test_what_comes_in_two_books_goes_as_one_message() -> None:
    sent = Sent()
    with DeckDatabase.open(MEMORY_PATH, clock=TickingClock()) as first, DeckDatabase.open(MEMORY_PATH, clock=TickingClock()) as second:
        books = [("personal", first), ("company", second)]
        firsts = build_tree(first), build_tree(second)
        asyncio.run(push_look.look_for_pushes(books, sent, enabled=True))
        ask(first, firsts[0], "In the first book")
        ask(second, firsts[1], "In the second book")
        asyncio.run(push_look.look_for_pushes(books, sent, enabled=True))
    assert sent.bodies == ["あなたの番 2 件: In the first bookほか"]


@pytest.mark.parametrize(("written", "wanted"), [({}, True), ({"deck_push": True}, True), ({"deck_push": "no"}, True), ({"deck_push": False}, False)],
                         ids=["absent", "true", "not a boolean", "false"])
def test_the_setting_switches_the_push_off_only_when_it_says_false(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, written: dict, wanted: bool) -> None:
    path = tmp_path / "config.json"
    path.write_text(json.dumps(written))
    monkeypatch.setattr(config_mod, "CONFIG_PATH", path)
    config_mod.get_config.cache_clear()
    assert push_sender.is_enabled() is wanted


def test_the_timer_looks_after_the_first_look_and_every_interval_and_one_look_that_fails_stops_nothing() -> None:
    calls: list[int] = []

    async def look_once() -> int:
        calls.append(1)
        if len(calls) == 2:
            raise RuntimeError("one bad look")
        return 0

    async def run() -> None:
        task_ = asyncio.create_task(push_loop.push_loop(look_once, first_look_sec=0.0, interval_sec=0.01))
        for _ in range(100):
            await asyncio.sleep(0.01)
            if len(calls) >= 4:
                break
        task_.cancel()
        await asyncio.gather(task_, return_exceptions=True)
        assert task_.cancelled()

    asyncio.run(run())
    assert len(calls) >= 4


def test_loops_start_the_push_timer_with_the_others(tmp_path: Path) -> None:
    async def nothing() -> int:
        return 0

    async def run() -> int:
        tasks = loops.start_loops(lambda: [], resend=nothing, calendar_books=lambda: [], caldav_books=lambda: [], push_look=nothing)
        count = len(tasks)
        for started in tasks:
            started.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        return count

    assert asyncio.run(run()) == 7


def test_a_file_made_before_the_marks_existed_takes_the_step_and_its_first_look_is_silent(tmp_path: Path) -> None:
    path = tmp_path / "old.sqlite"
    with DeckDatabase.open(path, migrations_to_take=MIGRATIONS[:12]) as old, old.reading() as connection:
        assert not connection.execute("SELECT name FROM sqlite_master WHERE name = 'push_marks'").fetchall()
    sent = Sent()
    with DeckDatabase.open(path) as now:
        ids = build_tree(now)
        ask(now, ids, "old question")
        assert look(now, sent) == 0
        with now.reading() as connection:
            assert connection.execute("SELECT COUNT(*) FROM push_marks WHERE key = 'baseline'").fetchone()[0] == 1


def test_a_second_question_on_the_same_task_is_told_again_after_the_first_is_answered(database: DeckDatabase) -> None:
    ids = build_tree(database)
    sent = Sent()
    look(database, sent)
    asked = {"recommendation": "A", "candidates": ["A", "B"], "due": "2026-12-31", **asked_form(["A", "B"])}
    question_service.ask_item(database, ALPHA, ids["task"], question="Which colour?", **asked)
    look(database, sent)
    question_service.answer_question(database, HUMAN, ids["task"], "A")
    look(database, sent)
    question_service.ask_item(database, ALPHA, ids["task"], question="Which size?", **asked)
    look(database, sent)
    assert sent.bodies == ["あなたの番 1 件: Which colour?", "あなたの番 1 件: Which size?"]
