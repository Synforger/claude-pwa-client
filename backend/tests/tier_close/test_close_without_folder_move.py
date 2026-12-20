"""Closing and reopening a tier whose folder is in its place, set aside in the parent's `_archive/` already, or nowhere: only the
first is moved by the guard; the other two close the tab and the rows without asking the guard, say so on the card and in the
answer, and are reopened without a folder to put back."""
import pytest

from backend.tests.tier_close.conftest import guard_words, put_folder
from backend.tier_close import closed_store

IN_THE_TIER = {"ses_t", "ses_c", "ses_f", "ses_b"}
SKIPPED = ["archived", "missing"]


def close(world, *, dry_run=False):
    return world.client.post("/tiers/close", data={"tab": "ses_t", "evidence": "operator-said", "dry_run": str(dry_run).lower()})


def test_a_folder_in_its_place_is_moved_by_the_guard_and_the_card_says_so(world):
    card = close(world, dry_run=True).json()
    assert (card["folder_state"], card["move_skipped"]) == ("present", False)
    assert card["destination"] == "agents/a/tiers/AP/_archive/Deck"
    done = close(world).json()
    assert (done["folder_state"], done["move_skipped"], done["destination"]) == ("present", False, "agents/a/tiers/AP/_archive/Deck")
    assert [word.endswith("--dry-run") for word in guard_words(world)] == [True, True, False]


@pytest.mark.parametrize("state", SKIPPED)
def test_the_look_says_the_move_is_skipped_and_why_without_calling_the_guard(world, state):
    put_folder(world, state)
    card = close(world, dry_run=True).json()
    assert (card["folder_state"], card["move_skipped"]) == (state, True)
    assert (card["destination"], card["stops_first"], card["lines_naming_old_path"]) == (None, 0, 0)
    assert (card["tabs"], card["hidden"]) == (4, 3)
    assert guard_words(world) == [] and world.stopped == [] and len(world.sessions) == 7


@pytest.mark.parametrize("state", SKIPPED)
def test_the_tab_and_the_rows_close_without_the_guard_and_the_answer_says_why(world, state):
    put_folder(world, state)
    answer = close(world)
    assert answer.status_code == 200
    body = answer.json()
    assert (body["folder_state"], body["move_skipped"], body["destination"], body["notice"]) == (state, True, None, "none_needed")
    assert guard_words(world) == [] and world.delivered == []
    assert world.calls.index("deck.close") < min(world.calls.index(f"stop.{tab}") for tab in IN_THE_TIER)
    assert set(world.stopped) == IN_THE_TIER and set(world.sessions) == {"ses_x", "ses_n", "ses_s"}
    kept = closed_store.find(body["mark"])
    assert kept is not None and kept.move_skipped == state and kept.destination is None


@pytest.mark.parametrize("state", SKIPPED)
def test_a_machine_without_the_guards_script_still_closes_a_tier_that_has_no_folder_to_move(world, monkeypatch, state):
    from backend.tier_close import guard_door
    monkeypatch.setattr(guard_door, "script_path", lambda: None)
    put_folder(world, state)
    assert close(world).status_code == 200 and set(world.stopped) == IN_THE_TIER


@pytest.mark.parametrize("state", SKIPPED)
def test_a_door_deck_does_not_have_still_refuses_before_anything_is_called(world, monkeypatch, state):
    from backend.tier_close import deck_door
    monkeypatch.setattr(deck_door, "_module", lambda: None)
    put_folder(world, state)
    answer = close(world)
    assert answer.json()["detail"]["code"] == "tier_close_unavailable" and world.calls == []


@pytest.mark.parametrize("state", SKIPPED)
def test_deck_refusing_still_stops_the_close_of_a_tier_with_no_folder_to_move(world, state):
    put_folder(world, state)
    world.deck.fail_close = "a row is being written"
    answer = close(world)
    assert answer.json()["detail"]["params"]["source"] == "deck" and world.stopped == [] and len(world.sessions) == 7


@pytest.mark.parametrize("state", SKIPPED)
def test_reopening_brings_back_the_rows_and_the_tabs_and_puts_no_folder_back(world, state):
    put_folder(world, state)
    mark = close(world).json()["mark"]
    world.calls.clear()
    answer = world.client.post("/tiers/reopen", data={"mark": mark, "evidence": "operator-said"})
    assert answer.status_code == 200
    assert answer.json() == {"mark": mark, "tabs": 4, "rows": 3, "folder_put_back": False, "still_closed_below": 0}
    assert world.calls == ["deck.reopen"] and guard_words(world) == []
    assert IN_THE_TIER <= set(world.sessions) and closed_store.find(mark) is None


def test_a_tier_closed_with_its_folder_in_its_place_still_has_its_folder_put_back(world):
    mark = close(world).json()["mark"]
    answer = world.client.post("/tiers/reopen", data={"mark": mark, "evidence": "operator-said"}).json()
    assert answer["folder_put_back"] is True
    assert guard_words(world)[-1] == "--restore agents/a/tiers/AP/_archive/Deck --evidence operator-said"


def test_a_folder_that_is_in_its_place_and_in_the_archive_both_is_left_to_the_guard(world):
    (world.agents_folder / "tiers/AP/_archive/Deck").mkdir(parents=True)
    card = close(world, dry_run=True).json()
    assert (card["folder_state"], card["move_skipped"]) == ("present", False)
    assert len(guard_words(world)) == 1
