"""Closing a tier through `POST /tiers/close`: the order of the steps, what each refusal leaves untouched, the failure of the
move, and the notice to the summary tier."""
import json

import pytest

from backend.tests.tier_close.conftest import guard_words
from backend.tier_close import closed_store

IN_THE_TIER = {"ses_t", "ses_c", "ses_f", "ses_b"}


def close(world, *, tab="ses_t", dry_run=False, evidence="operator-door", sender=None):
    form = {"tab": tab, "evidence": evidence, "dry_run": str(dry_run).lower()}
    if sender:
        form["sender"] = sender
    return world.client.post("/tiers/close", data=form)


def code_of(answer) -> str:
    return answer.json()["detail"]["code"]


def test_the_steps_run_in_the_order_and_the_tabs_of_the_tier_and_below_go(world):
    answer = close(world)
    assert answer.status_code == 200
    body = answer.json()
    assert world.calls[:2] == ["deck.close.dry", "deck.close"] or world.calls[0] == "deck.close.dry"
    assert world.calls.index("deck.close") < min(world.calls.index(f"stop.{tab}") for tab in IN_THE_TIER)
    assert set(world.stopped) == IN_THE_TIER
    assert set(world.sessions) == {"ses_x", "ses_n", "ses_s"}
    assert (body["tabs"], body["hidden"], body["permanent"], body["assigned_elsewhere"]) == (4, 3, 1, ["work#12"])
    assert body["mark"] and body["destination"] == "agents/a/tiers/AP/_archive/Deck"
    assert guard_words(world) == ["--tier agents/a/tiers/AP/tiers/Deck --evidence operator-door --dry-run",
                                  "--tier agents/a/tiers/AP/tiers/Deck --evidence operator-door"]


def test_a_command_gives_its_own_evidence_to_the_guard(world):
    assert close(world, evidence="operator-said").status_code == 200
    assert all("--evidence operator-said" in line for line in guard_words(world))


def test_dry_run_changes_nothing_and_answers_what_the_card_shows(world, monkeypatch):
    monkeypatch.setenv("GUARD_LINES", "2")
    body = close(world, dry_run=True).json()
    assert world.calls == ["deck.close.dry"] and world.stopped == [] and len(world.sessions) == 7
    assert (body["dry_run"], body["tabs"], body["lines_naming_old_path"], body["mark"]) == (True, 4, 2, None)
    assert body["destination"] == "agents/a/tiers/AP/_archive/Deck"
    assert guard_words(world) == ["--tier agents/a/tiers/AP/tiers/Deck --evidence operator-door --dry-run"]
    assert closed_store.load() == [] and world.delivered == []


def test_the_guard_refusing_the_look_stops_everything_with_its_reason(world, monkeypatch):
    monkeypatch.setenv("GUARD_MODE", "refuse")
    answer = close(world)
    assert answer.status_code == 409 and code_of(answer) == "tier_close_refused"
    assert answer.json()["detail"]["params"] == {"source": "guard", "reason": "uncommitted work in the folder"}
    assert world.calls == ["deck.close.dry"] and world.stopped == [] and len(world.sessions) == 7


def test_deck_refusing_the_look_stops_everything_with_its_reason(world):
    world.deck.fail_close = "a row is being written"
    answer = close(world)
    assert code_of(answer) == "tier_close_refused" and answer.json()["detail"]["params"]["source"] == "deck"
    assert guard_words(world) == [] and world.stopped == [] and len(world.sessions) == 7


@pytest.mark.parametrize("missing", ["deck", "guard", "deck,guard"])
def test_a_door_that_is_not_here_refuses_by_name_before_anything_is_called(world, monkeypatch, missing):
    from backend.tier_close import deck_door, guard_door
    if "deck" in missing:
        monkeypatch.setattr(deck_door, "_module", lambda: None)
    if "guard" in missing:
        monkeypatch.setattr(guard_door, "script_path", lambda: None)
    answer = close(world)
    assert answer.status_code == 409 and code_of(answer) == "tier_close_unavailable"
    assert answer.json()["detail"]["params"]["missing"] == missing
    assert world.calls == [] and world.stopped == []


def test_a_move_that_fails_brings_the_rows_back_and_lists_the_tabs_again_with_no_claude(world, monkeypatch):
    monkeypatch.setenv("GUARD_MODE", "fail_real")
    answer = close(world)
    assert answer.status_code == 409 and answer.json()["detail"]["params"]["reason"] == "the destination exists"
    assert world.calls.count("deck.close") == 1 and world.calls[-1] == "deck.reopen"
    assert set(world.stopped) == IN_THE_TIER
    assert IN_THE_TIER <= set(world.sessions) and len(world.sessions) == 7
    assert closed_store.load() == [] and world.delivered == []


def test_no_notice_when_no_line_names_the_old_path(world):
    body = close(world).json()
    assert body["lines_naming_old_path"] == 0 and body["notice"] == "none_needed" and world.delivered == []


def test_one_notice_without_a_path_goes_to_the_summary_tier_when_lines_name_it(world, monkeypatch):
    monkeypatch.setenv("GUARD_LINES", "3")
    body = close(world).json()
    assert body["notice"] == "sent" and len(world.delivered) == 1
    receiver, text = world.delivered[0]
    assert receiver == "ses_s" and 'lines="3"' in text
    assert "Deck" not in text and "tiers/" not in text and "agents/" not in text


def test_a_notice_with_no_tab_to_receive_it_is_said_in_the_answer_and_the_close_stands(world, monkeypatch):
    monkeypatch.setenv("GUARD_LINES", "1")
    monkeypatch.setattr("backend.tier_close.summary_notice.ask_outward_names", lambda folder, session: {})
    body = close(world).json()
    assert body["notice"] == "no_receiver" and body["mark"] and set(world.stopped) == IN_THE_TIER


def test_the_closed_tier_keeps_the_records_of_its_tabs_for_a_reopening(world):
    mark = close(world).json()["mark"]
    kept = closed_store.find(mark)
    assert kept is not None and kept.destination == "agents/a/tiers/AP/_archive/Deck" and not kept.folder_restored
    assert {tab["id"] for tab in kept.tabs} == IN_THE_TIER
    assert next(tab for tab in kept.tabs if tab["id"] == "ses_c")["child"] is True
    assert "agents/" not in json.dumps(world.client.get("/tiers/closed").json())


def test_a_child_tab_cannot_close_a_tier(world):
    answer = close(world, sender="ses_c")
    assert answer.status_code == 403 and code_of(answer) == "tier_close_child_refused" and world.calls == []


@pytest.mark.parametrize("tab, code", [("ses_c", "tier_close_not_tier_tab"), ("ses_n", "tier_close_not_a_tier"),
                                       ("nobody", "agent_message_unknown_receiver")])
def test_only_the_tab_placed_for_a_closable_tier_names_a_tier(world, tab, code):
    answer = close(world, tab=tab)
    assert code_of(answer) == code and world.calls == []


def test_evidence_must_be_one_the_guard_takes(world):
    answer = close(world, evidence="i-said-so")
    assert answer.status_code == 400 and code_of(answer) == "tier_close_bad_evidence" and world.calls == []


def test_a_tab_inside_the_tier_cannot_close_it_for_it_would_stop_its_own_command(world):
    answer = close(world, sender="ses_t")
    assert answer.status_code == 409 and code_of(answer) == "tier_close_caller_inside"
    assert world.stopped == [] and len(world.sessions) == 7


def test_the_real_decks_door_is_the_one_called_and_takes_what_the_sequence_gives_it():
    import inspect
    from backend.tier_close import deck_door
    module = deck_door.importlib.import_module(deck_door.MODULE)
    for name in ("close_tier_book", "reopen_tier_book"):
        parameters = inspect.signature(getattr(module, name)).parameters
        assert list(parameters)[0] == "tier_id" and parameters["dry_run"].kind is inspect.Parameter.KEYWORD_ONLY


def test_the_summary_tier_is_looked_up_at_the_look_and_before_the_folder_moves(world, monkeypatch):
    monkeypatch.setenv("GUARD_LINES", "1")
    close(world)
    assert world.calls.index("deck.close.dry") < world.calls.index("roles") < world.calls.index("deck.close")
    assert world.calls.count("roles") == 1


def test_a_look_does_not_ask_for_the_summary_tier(world):
    assert close(world, dry_run=True).status_code == 200 and "roles" not in world.calls


def test_the_look_reports_the_claudes_running_under_the_folder_and_does_not_refuse_for_them(world, monkeypatch):
    monkeypatch.setenv("GUARD_RUNNING", "3")
    body = close(world, dry_run=True).json()
    assert body["stops_first"] == 3 and world.stopped == []
    assert close(world).json()["stops_first"] == 3


def test_a_childs_memo_stays_when_its_tier_closes(world, monkeypatch):
    from backend.terminal import tab_closing
    cleared = []
    monkeypatch.setattr(tab_closing, "clear_child_folder", cleared.append)
    close(world)
    assert cleared == []
