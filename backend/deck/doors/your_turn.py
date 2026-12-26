"""The picture of "your turn" for the operator: what waits for the operator in every book: the questions (a task that waits on them, and a request
made for them with a recommendation, the form a question had before it moved to the task) and the dos (a request made for them with none: what they do with
their own hands) and the reviews (a task or a request in review whose reviewer is the operator: they pass it or send it back), each with its `kind` and its way from the goal, when it began to wait for the operator (`waiting_since`, from its record) and the milestones its project works toward (`milestones`), and in the one order of what to do
(`rules/priority_order.py`, put together over the books by `order_key`); the answered ones of the last week, which stay with their answer and the dos made under them (`dos`); the rows they asked for that were done by someone else and that they have not marked seen (`news`); and the rows that
are put forward by the tabs for the operator to decide (`proposals`, see `doors/proposal_view.py`). The count on the band holds only what is left to do (the open rows and the
bundles); what is only to be looked at, the news and the sittings of the changes a tab made on its own that the operator has not seen (`changed_count`, `rules/review_lines.py`), is not in it. Reads only. Used by `routes/deck_operator.py` and by the `deck` channel (the count on the band).
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Sequence

from backend.deck.doors.book_reader import path_of
from backend.deck.doors.place_view import milestone_ids_of
from backend.deck.doors.proposal_view import proposals_json
from backend.deck.doors.row_view import row_json, why_json
from backend.deck.event import Event
from backend.deck.item import Item
from backend.deck.rules.answered_window import is_shown
from backend.deck.rules.dates import parse_time
from backend.deck.rules.last_touch import last_touch
from backend.deck.rules.operator_do import holds_question_words, is_open_do, is_operator_request
from backend.deck.rules.priority_order import order_heads, priority_order
from backend.deck.rules.question_rules import answer_is_shown, is_open_question
from backend.deck.rules.request_recheck import is_open_request, recheck_is_open
from backend.deck.rules.required_fields import is_blank
from backend.deck.rules.submission_rules import is_review_for_operator
from backend.deck.rules.waiting_since import waiting_since
from backend.deck.rules.review_lines import sitting_count
from backend.deck.service import read_service, review_service
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import CLOSED_STATES, Level, State

FAR_DAY = "9999-12-31"
# What a row of `open` asks of the operator: answer it, do it, or look at it and pass it or send it back.
QUESTION = "question"
DO = "do"
REVIEW = "review"
# A row with no place in its book's order (put away for someday) goes after every row that has one: it is judged as blocked
# and as no deadline near, and its place is past any rank.
NO_PLACE_HEAD = (1, 1)
NO_PLACE_RANK = 2**31 - 1


def order_key(head: tuple[int, int], rank: int | None, item: dict[str, Any]) -> list[Any]:
    """The key that puts the open rows of every book in the one order of what to do, to be compared part by part:
    `[blocked (0/1), no deadline within 3 days (0/1), rank in its own book, due day (`FAR_DAY` when none), book, id]`.
    The first two parts are `rules/priority_order.py`'s, so a blocked row of one book is below an unblocked row of another. The due day of a
    task that asks is the day its question is due (`question_due`), not the task's own."""
    return [*head, NO_PLACE_RANK if rank is None else rank, item.get("question_due") or item["due"] or FAR_DAY, item["book"], item["id"]]


def _events_by_row(database: DeckDatabase) -> dict[int, list]:
    """The record of every row of the book, by the row's id, each oldest first."""
    found: dict[int, list] = {}
    for event in read_service.events_of(database):
        found.setdefault(event.item_id, []).append(event)
    return found


def _entry(book: str, item: Item, labels: dict[int, Any], by_id: dict[int | None, Item], ranks: dict[int | None, int], *, company_book: bool) -> dict[str, Any]:
    """The row as the screen reads it, with its way from the goal and its why (its origin, purpose and whom it is for, from the row above when it holds none)."""
    return {"item": {**row_json(book, item, labels.get(item.id or 0, ()), rank=ranks.get(item.id)), "why": why_json(item, by_id, company_book=company_book)},
            "path": path_of(item, by_id)}


def _milestones_of(path: Sequence[dict[str, Any]], by_id: dict[int | None, Item], toward: dict[int, list[int]]) -> list[dict[str, Any]]:
    """The milestones not yet closed that the project above a row works toward (the nearest project in its `path`), by their day: `[{id, title, due}]`. The screen groups the questions by them."""
    project = next((step for step in reversed(path) if step.get("level") == Level.PROJECT.value), None)
    found = [by_id[milestone] for milestone in toward.get(project["id"], ()) if milestone in by_id and by_id[milestone].state not in CLOSED_STATES] if project else []
    return [{"id": row.id, "title": row.title, "due": row.due} for row in sorted(found, key=lambda row: (row.due or FAR_DAY, row.id or 0))]


def _is_waiting_for_operator(item: Item) -> bool:
    """Whether the row waits for the operator now, as a question, a do or a review."""
    return is_review_for_operator(item) or is_open_question(item) or is_open_do(item)


def _kind_of(item: Item) -> str:
    """What the row asks of the operator: `review` for a row they are to look at, `do` for a request with no recommendation, else `question`."""
    if is_review_for_operator(item):
        return REVIEW
    return DO if is_open_do(item) else QUESTION


def _is_answered_candidate(item: Item) -> bool:
    """Whether the row may stand in the answered group: a request made for the operator in the old form of a question that is done, or a task that holds an answer
    (the time of the answer decides, `_answer_is_shown`); a row that still waits for them is not, and a do that was done is not an answer."""
    if item.state is State.PROVISIONAL or _is_waiting_for_operator(item):
        return False
    if item.level is Level.SUBTASK:
        return is_operator_request(item) and holds_question_words(item) and item.state is State.DONE
    return item.level is Level.TASK and not is_blank(item.answer)


def _dos_under(items: Sequence[Item]) -> dict[int, list[dict[str, Any]]]:
    """The dos still open under each task, as `{id, title, state}` in the order they were made."""
    found: dict[int, list[dict[str, Any]]] = {}
    for item in sorted(items, key=lambda row: row.id or 0):
        if is_open_do(item) and item.parent_id is not None:
            found.setdefault(item.parent_id, []).append({"id": item.id, "title": item.title, "state": item.state.value})
    return found


def _news_of(name: str, database: DeckDatabase, by_id: dict[int | None, Item], labels: dict[int, Any]) -> list[dict[str, Any]]:
    """The rows the operator asked for that were done by someone else and not marked seen, as `{event_id, at, writer_id, item}`, newest first."""
    return [{"event_id": line.id, "at": line.at, "writer_id": line.writer_id, "item": row_json(name, by_id[line.item_id], labels.get(line.item_id, ()))}
            for line in review_service.unseen_done(database) if line.item_id in by_id]


def _answer_is_shown(item: Item, events: Sequence[Event], now: datetime) -> bool:
    """Whether the answered row `item` (a request done, or a task whose question was answered) is still in its group at `now`."""
    return is_shown(item, events, now) if item.level is Level.SUBTASK else answer_is_shown(item, events, now)


def _bundle_touch(bundle: dict[str, Any], by_id: dict[int | None, Item], records: dict[int, list]) -> dict[str, Any] | None:
    """What the operator last said about the rows a bundle holds or the rows above them: `{at, words}`, None when they said nothing."""
    numbers = {entry["item"]["id"] for entry in bundle["entries"]}
    numbers |= {by_id[number].parent_id for number in numbers if number in by_id and by_id[number].parent_id is not None}
    return last_touch(*(records.get(number, ()) for number in numbers))


def read_your_turn(books: Sequence[tuple[str, DeckDatabase]]) -> dict[str, Any]:
    """`{open, answered, proposals, news, changed_count, count}` over the books (each row of `open` says `recheck` when the tab that made the request is checking whether it is still needed: it is open past its due day and was asked about, `rules/request_recheck.py`); `count` is what waits for the operator to act: the open rows (questions and dos) and the bundles of proposals (a bundle that holds an entry the rules would refuse now, `blocked`, waits for its tab to mend it and is not counted). The sittings of unseen changes (`changed_count`) and the news of rows done are only looked at and are not counted. `open` is in the one order of what to do, each row with its
    `order_key` (the screen puts the rows of books it read at different times together by the same key). `answered` is the rows answered
    within the last `ANSWERED_KEEP_DAYS` days (`rules/answered_window.py`), newest first."""
    open_rows: list[dict[str, Any]] = []
    answered: list[dict[str, Any]] = []
    proposals: list[dict[str, Any]] = []
    news: list[dict[str, Any]] = []
    changed_count = 0
    for name, database in books:
        changed_count += sitting_count(review_service.unseen_changes(database))
        items = read_service.list_items(database)
        by_id = {item.id: item for item in items}
        labels = read_service.labels_by_item(database)
        links = read_service.list_links(database)
        today = database.today()
        ranks = {item.id: place for place, item in enumerate(priority_order(items, links, today))}
        heads = order_heads(items, links, today)
        now = parse_time(database.now())
        answered_ids = {item.id for item in items if _is_answered_candidate(item)}
        opened_ids = {item.id for item in items if item.state is not State.PROVISIONAL and _is_waiting_for_operator(item)}
        dos_under = _dos_under(items)
        news += _news_of(name, database, by_id, labels)
        asked_ids = {item.id for item in items if is_open_request(item)}
        shown_proposals = proposals_json(name, database, items, labels)
        records = _events_by_row(database) if (now is not None and answered_ids) or opened_ids or asked_ids or shown_proposals else {}
        toward = {item.id: milestone_ids_of(item, by_id, links) for item in items if item.level is Level.PROJECT and item.id is not None}
        for item in items:
            if item.state is State.PROVISIONAL:
                continue
            if _is_waiting_for_operator(item):
                asked = _entry(name, item, labels, by_id, ranks, company_book=database.is_company)
                asked["kind"] = _kind_of(item)
                asked["order_key"] = order_key(heads.get(item.id, NO_PLACE_HEAD), ranks.get(item.id), asked["item"])
                asked["waiting_since"] = waiting_since(records.get(item.id or 0, ()), asked["item"]["created_at"])
                asked["milestones"] = _milestones_of(asked["path"], by_id, toward)
                asked["recheck"] = recheck_is_open(item, records.get(item.id or 0, ()))
                asked["last_touch"] = last_touch(records.get(item.id or 0, ()), records.get(item.parent_id or 0, ()))
                open_rows.append(asked)
            elif item.id in answered_ids and (now is None or _answer_is_shown(item, records.get(item.id or 0, ()), now)):
                answered.append({**_entry(name, item, labels, by_id, ranks, company_book=database.is_company), "dos": dos_under.get(item.id or 0, [])})
        proposals.extend({**bundle, "last_touch": _bundle_touch(bundle, by_id, records)} for bundle in shown_proposals)
    open_rows.sort(key=lambda row: row["order_key"])
    answered.sort(key=lambda row: row["item"]["updated_at"], reverse=True)
    news.sort(key=lambda line: (line["at"], line["event_id"]), reverse=True)
    return {"ok": True, "open": open_rows, "answered": answered, "proposals": proposals, "news": news, "changed_count": changed_count,
            "count": len(open_rows) + sum(1 for bundle in proposals if not bundle.get("blocked"))}
