"""Setting the books against the rules as they are now: the proposals list says, for each entry, what deciding it would be refused for (`problems`, and `blocked` for the bundle), a
bundle with such an entry is not counted for the operator, the rows and entries the rules would refuse are found (`follow_service`) and told once to the tab or tier that
holds them when Deck is deployed (`follow_notice`), `tabs deck mine` lists them until they are mended, and `tabs deck proposals --check` lists the entries that would be refused."""
from __future__ import annotations

import asyncio
import contextlib
import threading
from concurrent.futures import ThreadPoolExecutor

from backend.deck.doors import follow_notice, notice_sender
from backend.deck.doors.open_books import database_of
from backend.deck.notice import Notice
from backend.deck.doors.proposal_view import proposals_json
from backend.deck.doors.your_turn import read_your_turn
from backend.deck.proposal import ProposalWords
from backend.deck.sample import legacy_standing
from backend.deck.store.book_declarations import read_declarations
from backend.deck.service import follow_service, item_service, pending_notice_service, proposal_service, read_service
from backend.deck.vocabulary import NoticeKind, State
from backend.tests.deck.builders import HUMAN, build_tree, emptied, project, tab, task
from backend.tests.deck.deck_env import deck_env, made_before_the_rule, make_tree, wait_for  # noqa: F401

ALPHA = tab("alpha", "tab-alpha")
WORDS = ProposalWords("why", "moves a task", "the operator asked", "last", "now", "then")


def _shown(database) -> list[dict]:
    return proposals_json("personal", database, read_service.list_items(database), read_service.labels_by_item(database))


def _overtaken(database) -> tuple[dict, int, int, int]:
    """A bundle that moves a task under another project, which is cancelled after it was put forward. → the tree, the other project, the task and the entry."""
    ids = build_tree(database)
    other = item_service.create_item(database, HUMAN, project(parent_id=ids["goal"], title="other")).id or 0
    bundle, entry = proposal_service.propose_change(database, ALPHA, ids["task"], {"parent_id": other}, proposal="p", words=WORDS)
    item_service.move_state(database, HUMAN, other, State.CANCELLED, reason="superseded")
    return ids, other, ids["task"], entry.id


def test_the_proposals_list_says_for_each_entry_what_deciding_it_would_be_refused_for_and_counts_the_bundle_blocked(database) -> None:
    ids, other, moved, entry = _overtaken(database)
    fine = item_service.make_item(database, ALPHA, task(parent_id=ids["project"], title="fine", state=State.PROVISIONAL), proposal="p").item.id or 0
    (bundle,) = _shown(database)
    refused = {one["item"]["id"]: one["problems"] for one in bundle["entries"]}
    assert refused == {moved: [f"parent_closed:{other}"], fine: []} and bundle["blocked"] == 1
    assert read_your_turn([("personal", database)])["count"] == 0


def test_a_bundle_whose_entries_all_pass_is_counted_and_a_row_in_no_proposal_is_judged_as_confirmed(database) -> None:
    ids = build_tree(database)
    proposal_service.propose_change(database, ALPHA, ids["task"], {"title": "renamed"}, proposal="p", words=WORDS)
    loose = item_service.create_item(database, HUMAN, task(parent_id=ids["project"], title="loose", state=State.PROVISIONAL, assignee=None)).id or 0
    shown = _shown(database)
    assert [bundle["blocked"] for bundle in shown] == [0, 1]
    assert shown[1]["entries"][0]["problems"] == ["missing_field:assignee"] and shown[1]["entries"][0]["item"]["id"] == loose
    assert read_your_turn([("personal", database)])["count"] == 1


def test_the_rows_and_entries_the_rules_would_refuse_now_are_found_with_who_holds_them(database) -> None:
    ids, other, moved, entry = _overtaken(database)
    legacy = item_service.make_item(database, ALPHA, task(parent_id=ids["project"], title="legacy", state=State.PROVISIONAL), proposal="q", words=WORDS).item.id or 0
    emptied(database, legacy, "assignee")
    found = {(one.item.id, one.where): (one.codes, one.to) for one in follow_service.rows_off_the_rules(database)}
    assert found[(legacy, "")] == (("missing_field:assignee",), "tab-alpha")
    assert found[(moved, f"提案 p の項目 {entry}")] == ((f"parent_closed:{other}",), "tab-alpha")


def test_what_was_told_is_not_told_again_and_a_new_fault_is_told(database) -> None:
    ids, other, moved, entry = _overtaken(database)
    off = follow_service.rows_off_the_rules(database)
    lines = follow_service.untold_lines(off, [])
    assert lines == {"tab-alpha": [f"#{moved} (提案 p の項目 {entry}): parent_closed:{other}"]}
    told = [("tab-alpha", "\n".join(lines["tab-alpha"]))]
    assert follow_service.untold_lines(off, told) == {}


def test_an_open_standing_row_is_off_the_rules_for_its_holder_until_it_is_closed(database) -> None:
    build_tree(database)
    rows = legacy_standing.ensure_standing_rows(database, ALPHA, tab_name="deck", tier_id="alpha")
    off = {one.item.id: one for one in follow_service.rows_off_the_rules(database)}
    assert set(off) == {rows.project_id, rows.waiting_task_id}
    assert all(one.codes == (follow_service.STANDING_OPEN,) and one.to == one.tier and one.to for one in off.values())
    item_service.move_state(database, HUMAN, rows.waiting_task_id, State.CANCELLED, reason="standing rows are no longer made")
    item_service.move_state(database, HUMAN, rows.project_id, State.CANCELLED, reason="standing rows are no longer made")
    assert follow_service.rows_off_the_rules(database) == []


def _legacy_bundle(deck_env) -> int:
    ids = make_tree(deck_env)
    put = deck_env.client.post("/deck/proposals/personal/rows", json={"tab": "ses_deck", "proposal": "map", "reason": "r", "summary": "puts a map forward", "context": "c", "since_last": "last", "now_state": "now", "if_passed": "then", "fields": {
        "level": "task", "parent_id": ids["project"], "title": "Legacy", "assignee": "me", "start_planned": "2099-12-01", "due": "2099-12-10", "done_condition": "it works"}})
    assert put.status_code == 200, put.text
    made_before_the_rule(deck_env, "Legacy", "assignee")
    return put.json()["item"]["id"]


def test_deploying_tells_the_tab_that_put_a_row_forward_once_and_mine_lists_it_until_it_is_mended(deck_env) -> None:
    row = _legacy_bundle(deck_env)
    assert asyncio.run(follow_notice.follow_books()) == 1
    assert wait_for(lambda: len(deck_env.typed) == 1)
    tab_id, text = deck_env.typed[0]
    assert tab_id == "ses_deck" and f"#{row}: missing_field:assignee" in text and 'kind="off_rule"' in text and "tabs deck set" in text
    assert asyncio.run(follow_notice.follow_books()) == 0
    mine = deck_env.client.get("/deck/mine", params={"tab": "ses_deck"}).json()
    assert [(one["id"], one["codes"]) for one in mine["off_rule"]] == [(row, ["missing_field:assignee"])]
    fixed = deck_env.client.patch(f"/deck/items/personal/{row}", json={"tab": "ses_deck", "changes": {"assignee": "me"}})
    assert fixed.status_code == 200, fixed.text
    assert deck_env.client.get("/deck/mine", params={"tab": "ses_deck"}).json()["off_rule"] == []


def test_the_screen_and_the_tab_read_the_entries_that_would_be_refused_before_anyone_presses_anything(deck_env) -> None:
    row = _legacy_bundle(deck_env)
    shown = deck_env.screen.get("/deck/operator/your-turn").json()
    (bundle,) = shown["proposals"]
    assert bundle["blocked"] == 1 and bundle["entries"][0]["problems"] == ["missing_field:assignee"] and shown["count"] == 0
    checked = deck_env.client.get("/deck/proposals", params={"tab": "ses_deck", "check": "true"}).json()
    assert checked["check"] is True and [entry["item"]["id"] for entry in checked["proposals"][0]["entries"]] == [row]
    plain = deck_env.client.get("/deck/proposals", params={"tab": "ses_deck"}).json()
    assert plain["check"] is False


def test_an_entry_decided_alone_with_a_sentence_tells_the_tab_while_others_are_left(deck_env) -> None:
    ids = make_tree(deck_env)
    rows = []
    for title in ("One", "Two"):
        put = deck_env.client.post("/deck/proposals/personal/rows", json={"tab": "ses_deck", "proposal": "map", "reason": "r", "summary": "puts a map forward", "context": "c", "since_last": "last", "now_state": "now", "if_passed": "then", "fields": {
            "level": "task", "parent_id": ids["project"], "title": title, "assignee": "me", "start_planned": "2099-12-01", "due": "2099-12-10", "done_condition": "it works"}})
        rows.append(put.json())
    entry = deck_env.screen.get("/deck/operator/your-turn").json()["proposals"][0]["entries"][0]["id"]
    decided = deck_env.screen.post(f"/deck/operator/proposals/personal/{rows[0]['proposal']}/entries/{entry}/confirm", json={"note": "this one first"})
    assert decided.status_code == 200 and decided.json()["left"] == 1 and decided.json()["told"] == ["ses_deck"]
    assert wait_for(lambda: len(deck_env.typed) == 1) and "this one first" in deck_env.typed[0][1]


def test_the_notice_text_names_the_rows_and_how_each_kind_of_code_is_mended() -> None:
    from backend.deck.notice import Notice
    text = notice_sender.notice_text(Notice(NoticeKind.OFF_RULE, "tab-a", 7, "#7: missing_field:purpose\n#9 (提案 p の項目 3): parent_closed:4"), "personal")
    assert "#7: missing_field:purpose" in text and "#9 (提案 p の項目 3): parent_closed:4" in text and "tabs deck set" in text and "parent_closed:*" in text


def test_a_second_pass_finds_nothing_to_tell_once_the_notices_are_kept(database) -> None:
    ids, other, moved, entry = _overtaken(database)
    notices = follow_notice.owed_notices(database)
    assert len(notices) == 1 and notices[0].kind is NoticeKind.OFF_RULE and notices[0].item_id == moved
    pending_notice_service.keep_notices(database, notices)
    assert follow_notice.owed_notices(database) == []


def test_the_patrol_tells_the_tab_of_an_entry_that_stopped_fitting_the_rules_since_the_last_look_and_says_it_once(deck_env) -> None:
    from backend.deck import loops

    ids = make_tree(deck_env)
    other = deck_env.screen.post("/deck/operator/items", json={"book": "personal", "fields": {
        "level": "project", "for_whom": "the team", "origin": "https://example.test/talk", "parent_id": ids["goal"], "title": "Other", "owner": "me", "deliverable": "d", "done_condition": "x", "purpose": "p", "start_planned": "2099-12-01", "due": "2099-12-20"}})
    assert other.status_code == 200, other.text
    moved = deck_env.client.post(f"/deck/proposals/personal/changes", json={"tab": "ses_deck", "item_id": ids["task"], "changes": {"parent_id": other.json()["item"]["id"]},
                                                                           "proposal": "move", "reason": "r", "summary": "moves a task", "context": "c", "since_last": "last", "now_state": "now", "if_passed": "then"})
    assert moved.status_code == 200, moved.text
    assert asyncio.run(loops.resend_owed_notices()) == 0 and deck_env.typed == []
    closed = deck_env.screen.post(f"/deck/operator/items/personal/{other.json()['item']['id']}/state", json={"to": "cancelled", "reason": "superseded"})
    assert closed.status_code == 200, closed.text
    asyncio.run(loops.resend_owed_notices())
    assert wait_for(lambda: len(deck_env.typed) == 1) and f"parent_closed:{other.json()['item']['id']}" in deck_env.typed[0][1]
    asyncio.run(loops.resend_owed_notices())
    assert len(deck_env.typed) == 1


def test_a_send_cut_off_right_after_the_typing_still_marks_the_notice_delivered_so_the_next_pass_does_not_send_it_again(deck_env) -> None:
    """The loop of a pass may be closed (the end of `asyncio.run`, the stop of the backend) while a send waits for the mark of its delivery: a mark that was only queued must not be lost with it."""
    ids = make_tree(deck_env)
    (declaration,) = [one for one in read_declarations().books if one.name == "personal"]
    database = database_of(declaration)
    (pending,) = pending_notice_service.keep_notices(database, [Notice(NoticeKind.ANSWERED, "ses_deck", ids["task"], "")])
    busy = threading.Event()
    pool = ThreadPoolExecutor(max_workers=1)

    async def cut_off() -> None:
        asyncio.get_running_loop().set_default_executor(pool)
        pool.submit(busy.wait)  # the pool's only worker is held, so whatever the send puts to the pool waits in the queue
        sending = asyncio.create_task(notice_sender.send_one("personal", database, pending))
        await asyncio.sleep(0.05)
        assert deck_env.typed != []
        sending.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await sending
        busy.set()  # the worker is free only after the cut-off took effect: the queued mark is dropped unless the send made sure of it

    asyncio.run(cut_off())
    pool.shutdown(wait=True)
    assert len(deck_env.typed) == 1
    assert pending_notice_service.owed_notices(database) == []
