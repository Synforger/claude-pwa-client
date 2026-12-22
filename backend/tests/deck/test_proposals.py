"""Proposals: a provisional row a tab makes goes into the bundle of that tab (the one it names, else its day) with a one-line reason,
a change to a row is recorded and written only when the operator confirms it, the operator decides a whole bundle in one transaction or
one entry at a time, the tab takes a bundle back, and a row decided or taken back leaves the bundle."""
from __future__ import annotations

import time

import pytest

from backend.deck.item import Item
from backend.deck.proposal import EntryKind, ProposalWords
from backend.deck.refused import Refused
from backend.deck.rules.dates import local_day
from backend.deck.rules.proposal_rules import default_name
from backend.deck.store import proposal_rows
from backend.deck.store.migration_list import MIGRATIONS
from backend.deck.service import item_service, proposal_service, read_service
from backend.deck.sample import legacy_standing
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import NoticeKind, State
from backend.tests.deck.builders import ESTIMATES, HUMAN, build_tree, emptied, tab, task

ALPHA = tab("alpha", "tab-alpha")
BETA = tab("beta", "tab-beta")


def words_of(reason: str = "why") -> ProposalWords:
    """The three texts a new bundle comes with."""
    return ProposalWords(reason, "moves the rows under the project", "the operator asked for it", "last", "now", "then")


def put(database: DeckDatabase, ids: dict, title: str, *, proposal: str | None = None, reason: str | None = None, writer=ALPHA,
        words: ProposalWords | None = None) -> int:
    """Put a provisional row forward; with a `proposal` name the bundle is made with texts (`reason` for its reason) unless `words` says other."""
    given = words or (words_of(reason or "why") if proposal is not None else None)
    made = item_service.make_item(database, writer, task(parent_id=ids["project"], title=title, state=State.PROVISIONAL, due="2026-12-10"),
                                  proposal=proposal, words=given)
    return made.item.id or 0


def live(database: DeckDatabase) -> dict[str, list[int]]:
    return {f"{bundle.tab}/{bundle.name}": [item.id for _, item in entries] for bundle, entries in proposal_service.live_proposals(database)}


def test_provisional_rows_of_one_tab_and_day_come_to_one_bundle_and_another_tab_has_its_own(database: DeckDatabase) -> None:
    ids = build_tree(database)
    first, second = put(database, ids, "first"), put(database, ids, "second")
    other = put(database, ids, "other", writer=BETA)
    found = live(database)
    assert sorted(found.values()) == sorted([[first, second], [other]])
    assert {key.split("/")[0] for key in found} == {"tab-alpha", "tab-beta"}


def test_a_named_bundle_keeps_the_reason_and_a_later_reason_replaces_it(database: DeckDatabase) -> None:
    ids = build_tree(database)
    put(database, ids, "a", proposal="map", reason="the operator asked\nfor a map")
    put(database, ids, "b", proposal="map", words=ProposalWords())
    (bundle, entries), = proposal_service.live_proposals(database)
    assert (bundle.name, bundle.reason, len(entries)) == ("map", "the operator asked for a map", 2)
    put(database, ids, "c", proposal="map", reason="and a legend")
    (bundle, entries), = proposal_service.live_proposals(database)
    assert (bundle.reason, len(entries)) == ("and a legend", 3)


def test_a_proposal_with_a_row_that_is_not_provisional_is_refused_and_a_row_the_operator_makes_is_in_no_bundle(database: DeckDatabase) -> None:
    ids = build_tree(database)
    with pytest.raises(Refused) as refused:
        item_service.make_item(database, ALPHA, task(parent_id=ids["project"], title="x"), proposal="map")
    assert refused.value.codes == ["proposal_row_not_provisional"]
    item_service.make_item(database, HUMAN, task(parent_id=ids["project"], title="mine", state=State.PROVISIONAL, due="2026-12-10"))
    assert live(database) == {}
    assert [item.title for item in proposal_service.unbundled_provisional(database)] == ["mine"]
    legacy_standing.ensure_standing_rows(database, ALPHA, tab_name="deck", tier_id="alpha")
    assert [item.title for item in proposal_service.unbundled_provisional(database)] == ["mine"]


def test_a_change_is_recorded_and_writes_nothing_until_the_operator_confirms_it(database: DeckDatabase) -> None:
    ids = build_tree(database)
    bundle, entry = proposal_service.propose_change(database, ALPHA, ids["task"], {"title": "Renamed", "deadline": "2026-12-20", "deadline_with": "the client"},
                                                    proposal="rename", words=words_of("clearer name"))
    assert (bundle.name, bundle.reason, entry.changes["title"]) == ("rename", "clearer name", "Renamed")
    row = read_service.get_item(database, ids["task"])
    assert row.title == "task" and row.deadline is None
    proposal_service.propose_change(database, ALPHA, ids["task"], {"done_condition": "it ships"}, proposal="rename")
    (bundle, entries), = proposal_service.live_proposals(database)
    assert len(entries) == 1 and set(entries[0][0].changes) == {"title", "deadline", "deadline_with", "done_condition"}
    decision = proposal_service.decide(database, HUMAN, bundle.id)
    row = read_service.get_item(database, ids["task"])
    assert (row.title, row.deadline, row.done_condition) == ("Renamed", "2026-12-20", "it ships")
    assert (decision.settled, decision.left) == (1, 0)
    assert [(n.kind, n.to) for n in decision.notices] == [(NoticeKind.DECIDED, "tab-alpha")]
    assert live(database) == {}


def test_a_cancel_and_a_new_parent_are_written_by_the_decision(database: DeckDatabase) -> None:
    ids = build_tree(database)
    other_project = item_service.create_item(database, HUMAN, task(level=item_service.Level.PROJECT, parent_id=ids["goal"], title="Other project",
                                                                   owner="alpha", deliverable="d", done_condition="c", purpose="p", origin="https://example.test/talk")).id
    moved = item_service.create_item(database, ALPHA, task(parent_id=ids["project"], title="moves")).id
    gone = item_service.create_item(database, ALPHA, task(parent_id=ids["project"], title="goes")).id
    bundle, _ = proposal_service.propose_change(database, ALPHA, moved, {"parent_id": other_project}, proposal="tidy", words=words_of("belongs there"))
    proposal_service.propose_change(database, ALPHA, gone, {"cancel": "not needed"}, proposal="tidy")
    proposal_service.decide(database, HUMAN, bundle.id)
    assert read_service.get_item(database, moved).parent_id == other_project
    cancelled = read_service.get_item(database, gone)
    assert (cancelled.state, cancelled.cancel_reason) == (State.CANCELLED, "not needed")


def test_the_overview_of_a_theme_is_put_forward_and_written_when_the_operator_decides_it(database: DeckDatabase) -> None:
    ids = build_tree(database)
    bundle, _ = proposal_service.propose_change(database, ALPHA, ids["goal"], {"overview": "what is under it and what it aims at"}, proposal="themes",
                                                words=words_of("the theme has no overview"))
    assert read_service.get_item(database, ids["goal"]).overview is None
    proposal_service.decide(database, HUMAN, bundle.id)
    assert read_service.get_item(database, ids["goal"]).overview == "what is under it and what it aims at"


def test_a_change_that_cannot_be_recorded_is_refused_with_its_code(database: DeckDatabase) -> None:
    ids = build_tree(database)

    def code(changes: dict) -> list[str]:
        with pytest.raises(Refused) as refused:
            proposal_service.propose_change(database, ALPHA, ids["task"], changes)
        return refused.value.codes

    assert code({}) == ["proposal_change_empty"]
    assert code({"title": " "}) == ["empty_title"]
    assert code({"title": "task"}) == ["proposal_no_change"]
    assert code({"due": "2099-01-01"}) == ["proposal_field_not_allowed:due"]
    assert code({"deadline": "tomorrow"}) == ["invalid_date:deadline"]
    assert code({"cancel": " "}) == ["cancel_reason_required"]
    assert code({"parent_id": 9999}) == ["not_found:parent"]
    assert code({"parent_id": None}) == ["missing_field:parent"]
    other_task = item_service.create_item(database, ALPHA, task(parent_id=ids["project"], title="other task", **ESTIMATES)).id or 0
    assert code({"parent_id": other_task}) == ["parent_must_be:project_or_goal_or_milestone"]
    with pytest.raises(Refused) as refused:
        proposal_service.propose_change(database, ALPHA, 9999, {"title": "x"})
    assert refused.value.codes == ["not_found"]
    assert live(database) == {}


def test_deciding_a_whole_proposal_is_one_transaction_and_one_refused_entry_writes_none(database: DeckDatabase) -> None:
    ids = build_tree(database)
    fine = put(database, ids, "fine")
    bare = put(database, ids, "bare")
    emptied(database, bare, "assignee")
    (bundle, _), = proposal_service.live_proposals(database)
    with pytest.raises(Refused) as refused:
        proposal_service.decide(database, HUMAN, bundle.id)
    assert any(code.startswith("missing_field") for code in refused.value.codes)
    assert read_service.get_item(database, fine).state is State.PROVISIONAL
    assert read_service.get_item(database, bare).state is State.PROVISIONAL


def test_a_refused_decision_names_every_row_and_entry_that_was_refused_and_writes_none(database: DeckDatabase) -> None:
    ids = build_tree(database)
    fine = put(database, ids, "fine")
    bare = [put(database, ids, title) for title in ("bare one", "bare two")]
    for row in bare:
        emptied(database, row, "assignee")
    (bundle, entries), = proposal_service.live_proposals(database)
    entry_of = {item.id: entry.id for entry, item in entries}
    with pytest.raises(Refused) as refused:
        proposal_service.decide(database, HUMAN, bundle.id, book="personal")
    code = next(code for code in refused.value.codes if code.startswith("missing_field"))
    assert refused.value.rows[code] == [f"personal#{row} 項目 {entry_of[row]}" for row in bare]
    assert f"{code} (personal#{bare[0]} 項目 {entry_of[bare[0]]}, personal#{bare[1]} 項目 {entry_of[bare[1]]})" in refused.value.said()
    assert fine not in {row for rows in refused.value.rows.values() for row in rows}
    for row in (fine, *bare):
        assert read_service.get_item(database, row).state is State.PROVISIONAL


def test_a_standing_row_that_cannot_be_cancelled_is_named_with_its_entry_and_the_entries_that_pass_can_still_be_decided_one_by_one(database: DeckDatabase) -> None:
    ids = build_tree(database)
    rows = legacy_standing.ensure_standing_rows(database, ALPHA, tab_name="deck", tier_id="alpha")
    item_service.move_state(database, HUMAN, rows.goal_id, State.TODO)
    question = Item(title="Spend?", counterpart_tab="tab-alpha", needs_human=True, due="2026-12-15", recommendation="yes",
                    candidates=("yes", "no"), done_condition="decided")
    legacy_standing.add_decision_without_parent(database, ALPHA, tab_name="deck", tier_id="alpha", item=question)
    fine = item_service.create_item(database, ALPHA, task(parent_id=ids["project"], title="fine")).id
    bundle, _ = proposal_service.propose_change(database, ALPHA, rows.waiting_task_id, {"cancel": "not needed"}, proposal="tidy", words=words_of("standing goes"))
    proposal_service.propose_change(database, ALPHA, fine, {"title": "fine renamed"}, proposal="tidy")
    (_, entries), = proposal_service.live_proposals(database)
    entry_of = {item.id: entry.id for entry, item in entries}
    with pytest.raises(Refused) as refused:
        proposal_service.decide(database, HUMAN, bundle.id, book="personal")
    assert refused.value.codes == ["permanent_cannot_close"]
    assert refused.value.said() == [f"permanent_cannot_close (personal#{rows.waiting_task_id} 項目 {entry_of[rows.waiting_task_id]})"]
    assert read_service.get_item(database, fine).title == "fine"
    proposal_service.decide_entry(database, HUMAN, bundle.id, entry_of[fine])
    assert read_service.get_item(database, fine).title == "fine renamed"
    assert read_service.get_item(database, rows.waiting_task_id).state is State.DOING


def test_one_entry_at_a_time_leaves_the_rest_and_the_last_one_tells_the_tab(database: DeckDatabase) -> None:
    ids = build_tree(database)
    first, second = put(database, ids, "first"), put(database, ids, "second")
    (bundle, entries), = proposal_service.live_proposals(database)
    by_item = {item.id: entry for entry, item in entries}
    one = proposal_service.decide_entry(database, HUMAN, bundle.id, by_item[first].id)
    assert (one.settled, one.left, one.notices) == (1, 1, ())
    assert read_service.get_item(database, first).state is State.TODO and read_service.get_item(database, second).state is State.PROVISIONAL
    last = proposal_service.decide_entry(database, HUMAN, bundle.id, by_item[second].id)
    assert (last.settled, last.left, len(last.notices)) == (1, 0, 1)
    with pytest.raises(Refused) as refused:
        proposal_service.decide_entry(database, HUMAN, bundle.id, 9999)
    assert refused.value.codes == ["not_found:proposal_entry"]


def test_a_row_confirmed_on_its_own_leaves_its_bundle_and_a_new_row_the_same_day_makes_it_live_again(database: DeckDatabase) -> None:
    ids = build_tree(database)
    first = put(database, ids, "first")
    item_service.move_state(database, HUMAN, first, State.TODO)
    assert live(database) == {}
    second = put(database, ids, "second")
    assert list(live(database).values()) == [[second]]


def test_the_tab_takes_its_proposal_back_and_no_other_tab_may(database: DeckDatabase) -> None:
    ids = build_tree(database)
    row = put(database, ids, "row", proposal="map")
    proposal_service.propose_change(database, ALPHA, ids["task"], {"title": "Renamed"}, proposal="map")
    (bundle, _), = proposal_service.live_proposals(database)
    with pytest.raises(Refused) as refused:
        proposal_service.withdraw(database, BETA, bundle.id)
    assert refused.value.codes == ["not_the_proposer"]
    assert proposal_service.withdraw(database, ALPHA, bundle.id) == 2
    taken = read_service.get_item(database, row)
    assert (taken.state, taken.cancel_reason) == (State.CANCELLED, "withdrawn: map")
    assert read_service.get_item(database, ids["task"]).title == "task" and live(database) == {}


ALPHA_TWO = tab("alpha", "tab-alpha-two")


def test_the_tabs_of_one_tier_put_rows_into_one_bundle_of_a_name_and_the_last_tab_is_the_bundles_tab(database: DeckDatabase) -> None:
    ids = build_tree(database)
    first = put(database, ids, "first", proposal="map")
    second = put(database, ids, "second", proposal="map", writer=ALPHA_TWO, words=ProposalWords())
    (bundle, entries), = proposal_service.live_proposals(database)
    assert [item.id for _, item in entries] == [first, second]
    assert (bundle.tab, bundle.tier, bundle.summary, bundle.reason) == ("tab-alpha-two", "alpha", words_of().summary, "why")
    proposal_service.propose_change(database, ALPHA, ids["task"], {"title": "Renamed"}, proposal="map")
    (bundle, entries), = proposal_service.live_proposals(database)
    assert (bundle.tab, len(entries)) == ("tab-alpha", 3)


def test_a_bundle_named_alike_in_another_tier_is_another_bundle_and_so_is_one_of_another_name(database: DeckDatabase) -> None:
    ids = build_tree(database)
    put(database, ids, "a", proposal="map")
    put(database, ids, "b", proposal="map", writer=BETA)
    put(database, ids, "c", proposal="other", writer=ALPHA_TWO)
    assert sorted(live(database)) == ["tab-alpha-two/other", "tab-alpha/map", "tab-beta/map"]


def test_rows_put_forward_with_no_name_by_two_tabs_of_a_tier_on_one_day_come_to_the_bundle_of_the_day(database: DeckDatabase) -> None:
    ids = build_tree(database)
    first, second = put(database, ids, "first"), put(database, ids, "second", writer=ALPHA_TWO)
    (bundle, entries), = proposal_service.live_proposals(database)
    assert ([item.id for _, item in entries], bundle.tab) == ([first, second], "tab-alpha-two")


def test_any_tab_of_the_tier_takes_the_bundle_back_and_a_tab_of_another_tier_may_not(database: DeckDatabase) -> None:
    ids = build_tree(database)
    row = put(database, ids, "row", proposal="map")
    (bundle, _), = proposal_service.live_proposals(database)
    with pytest.raises(Refused) as refused:
        proposal_service.withdraw(database, BETA, bundle.id)
    assert refused.value.codes == ["not_the_proposer"]
    assert proposal_service.withdraw(database, ALPHA_TWO, bundle.id) == 1
    assert read_service.get_item(database, row).state is State.CANCELLED


def test_a_bundle_made_before_the_tier_was_kept_is_the_one_of_its_tab_and_name_until_a_tab_of_the_tier_writes_to_it(database: DeckDatabase) -> None:
    ids = build_tree(database)
    row = item_service.make_item(database, HUMAN, task(parent_id=ids["project"], title="old", state=State.PROVISIONAL, due="2026-12-10")).item.id
    with database.transaction() as connection:
        old = proposal_rows.add_proposal(connection, "tab-alpha", "map", "2026-12-01T09:00:00+09:00", reason="old reason")
        proposal_rows.add_entry(connection, old.id, EntryKind.ADD, row, {}, "2026-12-01T09:00:00+09:00")
        # a bundle of the same name that another tab of the tier made before the tier was kept
        other_old = proposal_rows.add_proposal(connection, "tab-alpha-two", "map", "2026-12-01T09:00:00+09:00")
    put(database, ids, "new", proposal="map", writer=ALPHA_TWO, words=ProposalWords())
    with database.reading() as connection:
        bundles = {bundle.id: bundle for bundle in proposal_rows.list_proposals(connection)}
    assert (bundles[other_old.id].tab, bundles[other_old.id].tier) == ("tab-alpha-two", "alpha")
    assert bundles[old.id].tier == "" and bundles[old.id].name == "map"
    assert len(bundles) == 2


def test_a_tab_that_has_a_bundle_made_before_the_tier_was_kept_can_still_take_the_bundle_of_its_tier_of_that_name(database: DeckDatabase) -> None:
    ids = build_tree(database)
    put(database, ids, "first", proposal="map")
    with database.transaction() as connection:
        proposal_rows.add_proposal(connection, "tab-alpha-two", "map", "2026-12-01T09:00:00+09:00")
    put(database, ids, "second", proposal="map", writer=ALPHA_TWO, words=ProposalWords())
    with database.reading() as connection:
        names = sorted((bundle.tab, bundle.name) for bundle in proposal_rows.list_proposals(connection))
    assert names == [("tab-alpha-two", "map"), ("tab-alpha-two", "map (before)")]
    assert [bundle.tab for bundle, _ in proposal_service.live_proposals(database)] == ["tab-alpha-two"]


@pytest.fixture
def tokyo(monkeypatch: pytest.MonkeyPatch):
    """The machine in Japan (UTC+9), whatever zone the test runs in."""
    monkeypatch.setenv("TZ", "Asia/Tokyo")
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


def test_a_day_is_the_day_on_this_machine_of_a_time_and_the_name_of_a_bundle_follows_it(tokyo) -> None:
    assert local_day("2026-12-13T17:00:00+00:00") == "2026-12-14"          # 02:00 in Japan: the next day
    assert local_day("2026-12-13T14:59:00+00:00") == "2026-12-13"
    assert local_day("2026-12-14T02:00:00+09:00") == "2026-12-14"
    assert local_day("not a time") is None and local_day(None) is None
    assert default_name("2026-12-13T17:00:00+00:00") == "2026-12-14"


def test_the_bundles_a_file_is_taken_up_with_are_named_by_the_day_on_this_machine_and_leave_out_a_hidden_row(tmp_path, tokyo) -> None:
    path = tmp_path / "old.sqlite"
    with DeckDatabase.open(path, migrations_to_take=MIGRATIONS[:6]) as old:    # the steps before the one of the proposals (the sixth makes `hidden_at`)
        with old.transaction() as connection:
            for number, hidden in ((1, None), (2, "2026-12-13T18:00:00+00:00")):
                connection.execute("INSERT INTO items (id, level, title, state, position, created_at, updated_at, hidden_at) VALUES (?, 'task', 'Maybe', 'provisional', 0, "
                                   "'2026-12-13T17:00:00+00:00', '2026-12-13T17:00:00+00:00', ?)", (number, hidden))
                connection.execute("INSERT INTO events (item_id, at, writer_kind, writer_id, kind) VALUES (?, '2026-12-13T17:00:00+00:00', 'tab', 'tab-a', 'created')", (number,))
    with DeckDatabase.open(path) as taken:
        (bundle, live), = proposal_service.live_proposals(taken)
        with taken.reading() as connection:
            kept = [entry.item_id for entry in proposal_rows.all_entries(connection)]
    assert (bundle.name, bundle.tab, [entry.item_id for entry, _ in live]) == ("2026-12-14", "tab-a", [1])
    assert kept == [1]      # the step left the hidden row out of the table, not only the list


def test_a_task_is_not_moved_to_no_parent_or_a_task_when_a_decision_writes_it(database: DeckDatabase) -> None:
    ids = build_tree(database)
    with pytest.raises(Refused) as bare:
        _reparent(database, ids["task"], None)
    assert bare.value.codes == ["missing_field:parent"]
    other_task = item_service.create_item(database, ALPHA, task(parent_id=ids["project"], title="other task", **ESTIMATES)).id or 0
    with pytest.raises(Refused) as under_task:
        _reparent(database, ids["task"], other_task)
    assert under_task.value.codes == ["parent_must_be:project_or_goal_or_milestone"]
    _reparent(database, ids["task"], ids["goal"])
    assert read_service.get_item(database, ids["task"]).parent_id == ids["goal"]


def _reparent(database: DeckDatabase, item_id: int, parent_id: int | None) -> None:
    with database.transaction() as connection:
        item_service.reparent_within(connection, database.stamp(), HUMAN, item_id, parent_id)
