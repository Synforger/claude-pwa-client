"""What a bundle says about itself: a bundle that is not there yet is made only with the sentence that says what it does, the line that says why
and the gist of the conversation it came out of, and the backend writes the tier of the tab that makes it. A row put into a bundle that is there
needs none of them again, and a bundle made before they were kept reads as empty."""
from __future__ import annotations

import pytest

from backend.deck.doors.proposal_view import proposals_json
from backend.deck.proposal import EntryKind, ProposalWords
from backend.deck.refused import Refused
from backend.deck.rules.proposal_rules import tier_of, word_problems
from backend.deck.service import item_service, proposal_service, read_service
from backend.deck.store import proposal_rows
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.vocabulary import State
from backend.tests.deck.builders import HUMAN, build_tree, tab, task

ALPHA = tab("alpha", "tab-alpha")
FULL = ProposalWords("the map is missing", "puts the map screen under the project", "the operator: we need a map",
                     "The operator asked for a map on Monday.", "The project has no map screen yet.", "A map screen appears under the project.")
TEXTS = {"reason": FULL.reason, "summary": FULL.summary, "context": FULL.context, "since_last": FULL.since_last, "now_state": FULL.now_state,
         "if_passed": FULL.if_passed}


def put(database: DeckDatabase, ids: dict, title: str, words: ProposalWords | None, name: str = "map") -> int:
    return item_service.make_item(database, ALPHA, task(parent_id=ids["project"], title=title, state=State.PROVISIONAL, due="2026-12-10"),
                                  proposal=name, words=words).item.id or 0


@pytest.mark.parametrize("left_out, code", [("summary", "proposal_summary_missing"), ("reason", "proposal_reason_missing"), ("context", "proposal_context_missing"),
                                            ("since_last", "proposal_since_last_missing"), ("now_state", "proposal_now_state_missing"),
                                            ("if_passed", "proposal_if_passed_missing")])
def test_a_new_bundle_is_not_made_without_one_of_its_six_texts_and_nothing_is_written(database: DeckDatabase, left_out: str, code: str) -> None:
    ids = build_tree(database)
    texts = {**TEXTS, left_out: "  "}
    with pytest.raises(Refused) as refused:
        put(database, ids, "row", ProposalWords(**texts))
    assert refused.value.codes == [code]
    assert [item.title for item in read_service.list_items(database) if item.state is State.PROVISIONAL] == []
    assert proposal_service.live_proposals(database) == []


def test_a_new_bundle_with_none_of_the_texts_names_all_six_in_the_order_they_are_asked_for(database: DeckDatabase) -> None:
    ids = build_tree(database)
    with pytest.raises(Refused) as refused:
        put(database, ids, "row", None)
    assert refused.value.codes == ["proposal_summary_missing", "proposal_reason_missing", "proposal_context_missing", "proposal_since_last_missing",
                                   "proposal_now_state_missing", "proposal_if_passed_missing"]
    with pytest.raises(Refused) as changed:
        proposal_service.propose_change(database, ALPHA, ids["task"], {"title": "Renamed"}, proposal="rename")
    assert changed.value.codes == refused.value.codes
    assert word_problems({name: "x" for name in TEXTS}, new_bundle=True) == []


def test_the_second_row_of_a_bundle_needs_no_text_and_a_text_given_again_replaces_the_one_it_held(database: DeckDatabase) -> None:
    ids = build_tree(database)
    put(database, ids, "first", FULL)
    put(database, ids, "second", None)
    (bundle, entries), = proposal_service.live_proposals(database)
    assert (len(entries), bundle.summary, bundle.reason, bundle.context) == (2, FULL.summary, FULL.reason, FULL.context)
    put(database, ids, "third", ProposalWords(summary="puts the map and the legend"))
    (bundle, _), = proposal_service.live_proposals(database)
    assert (bundle.summary, bundle.reason, bundle.context) == ("puts the map and the legend", FULL.reason, FULL.context)


def test_the_reason_of_a_cancel_is_the_bundles_reason_only_when_it_makes_the_bundle(database: DeckDatabase) -> None:
    ids = build_tree(database)
    put(database, ids, "first", FULL)
    proposal_service.propose_change(database, ALPHA, ids["task"], {"cancel": "done elsewhere"}, proposal="map",
                                    words=ProposalWords("done elsewhere"))
    (bundle, entries), = proposal_service.live_proposals(database)
    assert (len(entries), bundle.reason) == (2, FULL.reason)
    proposal_service.propose_change(database, ALPHA, ids["task"], {"cancel": "not needed"}, proposal="drop",
                                    words=ProposalWords("not needed", "drops the task", "the tab saw it was not needed", "It was asked about on Friday.",
                                                        "It is open.", "It is cancelled."))
    assert [bundle.reason for bundle, _ in proposal_service.live_proposals(database)] == [FULL.reason, "not needed"]


def test_the_context_keeps_its_lines_and_the_summary_and_the_reason_are_one_line(database: DeckDatabase) -> None:
    ids = build_tree(database)
    put(database, ids, "row", ProposalWords("why\nnot", "does\n  this", "line one\nline two\n", "asked\nlast week\n", "open", "closed\n  then"))
    (bundle, _), = proposal_service.live_proposals(database)
    assert (bundle.reason, bundle.summary, bundle.context) == ("why not", "does this", "line one\nline two")
    assert (bundle.since_last, bundle.now_state, bundle.if_passed) == ("asked\nlast week", "open", "closed then")


def test_the_backend_writes_the_tier_of_the_tab_that_makes_the_bundle(database: DeckDatabase) -> None:
    ids = build_tree(database)
    put(database, ids, "row", FULL)
    (bundle, _), = proposal_service.live_proposals(database)
    assert bundle.tier == "alpha"


def test_a_bundle_made_before_the_three_texts_were_kept_reads_empty_and_is_told_by_the_owner_of_its_first_row(database: DeckDatabase) -> None:
    ids = build_tree(database)
    row = item_service.make_item(database, HUMAN, task(parent_id=ids["project"], title="old", state=State.PROVISIONAL, owner="alpha:tier", due="2026-12-10")).item
    with database.transaction() as connection:
        # a bundle made before the three texts were kept: they are empty
        old = proposal_rows.add_proposal(connection, "tab-alpha", "old", "2026-12-01T09:00:00+09:00")
        proposal_rows.add_entry(connection, old.id, EntryKind.ADD, row.id or 0, {}, "2026-12-01T09:00:00+09:00")
    items = read_service.list_items(database)
    shown = [bundle for bundle in proposals_json("personal", database, items, {}) if bundle["id"] == old.id]
    assert [(b["summary"], b["context"], b["tier"]) for b in shown] == [("", "", "alpha:tier")]
    assert tier_of(old, None) is None and tier_of(old, "alpha:tier") == "alpha:tier"


def test_the_provisional_rows_of_no_proposal_are_told_by_the_owner_of_their_first_row(database: DeckDatabase) -> None:
    ids = build_tree(database)
    item_service.make_item(database, HUMAN, task(parent_id=ids["project"], title="mine", state=State.PROVISIONAL, owner="alpha:tier", due="2026-12-10"))
    (loose,) = [b for b in proposals_json("personal", database, read_service.list_items(database), {}) if b["id"] is None]
    assert (loose["tab"], loose["tier"], loose["summary"], loose["context"]) == (None, "alpha:tier", "", "")


@pytest.mark.parametrize("field, text, words", [
    ("summary", "Moves personal#87 under the map", "personal#87"),
    ("reason", "see #325", "#325"),
    ("context", "after 89af0a9 landed", "89af0a9"),
    ("since_last", "the stocktaking P3-76 said yes", "P3-76"),
    ("now_state", "slip company-261212-28 is open", "company-261212-28"),
    ("if_passed", "closes #12 and #13", "#12,#13"),
])
def test_a_new_bundle_whose_text_holds_a_word_the_operator_cannot_read_is_refused_with_the_field_and_the_words(database: DeckDatabase, field: str, text: str,
                                                                                                           words: str) -> None:
    ids = build_tree(database)
    with pytest.raises(Refused) as refused:
        put(database, ids, "row", ProposalWords(**{**TEXTS, field: text}))
    assert refused.value.codes == [f"unreadable_words:{field}:{words}"]
    assert proposal_service.live_proposals(database) == []


def test_a_text_given_again_to_a_bundle_that_is_there_is_judged_too(database: DeckDatabase) -> None:
    ids = build_tree(database)
    put(database, ids, "first", FULL)
    with pytest.raises(Refused) as refused:
        put(database, ids, "second", ProposalWords(now_state="still waiting on #7"))
    assert refused.value.codes == ["unreadable_words:now_state:#7"]
    (bundle, entries), = proposal_service.live_proposals(database)
    assert (len(entries), bundle.now_state) == (1, FULL.now_state)
