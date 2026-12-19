"""Reopening a closed tier through `POST /tiers/reopen` and listing the closed ones: the reverse order, what a refusal leaves, and a
reopening that stopped half way and is run again."""
from backend._common.state import SessionDef
from backend.tests.tier_close.conftest import guard_words
from backend.tier_close import closed_store

IN_THE_TIER = {"ses_t", "ses_c", "ses_f", "ses_b"}


def close(world) -> str:
    return world.client.post("/tiers/close", data={"tab": "ses_t", "evidence": "operator-said"}).json()["mark"]


def reopen(world, mark, evidence="operator-said", sender=None):
    form = {"mark": mark, "evidence": evidence, **({"sender": sender} if sender else {})}
    return world.client.post("/tiers/reopen", data=form)


def test_the_steps_run_in_the_reverse_order_and_the_tabs_come_back_with_no_claude(world):
    mark = close(world)
    world.calls.clear()
    answer = reopen(world, mark)
    assert answer.status_code == 200 and answer.json() == {"mark": mark, "tabs": 4, "rows": 3, "folder_put_back": True, "still_closed_below": 0}
    assert world.calls == ["deck.reopen"] and guard_words(world)[-1] == "--restore agents/a/tiers/AP/_archive/Deck --evidence operator-said"
    assert IN_THE_TIER <= set(world.sessions) and world.stopped == ["ses_t", "ses_c", "ses_f", "ses_b"]
    assert world.sessions["ses_t"].tier_tab == "tiers/AP/tiers/Deck" and world.sessions["ses_c"].child is True
    assert world.sessions["ses_f"].parent_id == "ses_c" and world.client.get("/tiers/closed").json() == {"closed": []}


def test_the_closed_tiers_are_listed_with_a_mark_and_a_count_until_they_are_reopened(world):
    mark = close(world)
    listed = world.client.get("/tiers/closed").json()["closed"]
    assert [(row["mark"], row["title"], row["tabs"]) for row in listed] == [(mark, "Deck", 4)]
    reopen(world, mark)
    assert world.client.get("/tiers/closed").json()["closed"] == []


def test_a_closed_tab_is_not_in_the_list_and_its_conversation_record_is_not_touched(world, tmp_path):
    record = tmp_path / "conversation.jsonl"
    record.write_text("{}\n")
    close(world)
    assert not IN_THE_TIER & set(world.sessions) and record.read_text() == "{}\n"


def test_the_guard_refusing_the_move_back_changes_nothing(world, monkeypatch):
    mark = close(world)
    world.calls.clear()
    monkeypatch.setenv("GUARD_MODE", "refuse_restore")
    answer = reopen(world, mark)
    assert answer.status_code == 409 and answer.json()["detail"]["params"]["reason"] == "the origin is taken"
    assert world.calls == [] and not IN_THE_TIER & set(world.sessions)
    assert closed_store.find(mark) is not None and not closed_store.find(mark).folder_restored


def test_a_reopening_stopped_at_the_rows_goes_on_from_there_without_moving_the_folder_twice(world):
    mark = close(world)
    world.deck.fail_reopen = "the book is locked"
    assert reopen(world, mark).status_code == 409
    assert closed_store.find(mark).folder_restored and not IN_THE_TIER & set(world.sessions)
    world.deck.fail_reopen = None
    assert reopen(world, mark).status_code == 200
    assert [line for line in guard_words(world) if "--restore" in line] == ["--restore agents/a/tiers/AP/_archive/Deck --evidence operator-said"]
    assert IN_THE_TIER <= set(world.sessions)


def test_an_unknown_mark_and_a_child_caller_are_refused(world):
    mark = close(world)
    assert reopen(world, "nope").json()["detail"]["code"] == "tier_close_unknown_mark"
    world.sessions["ses_k"] = SessionDef(id="ses_k", agent_id="agent_a", title="k", created_at=9, child=True)
    refused = reopen(world, mark, sender="ses_k")
    assert refused.status_code == 403 and refused.json()["detail"]["code"] == "tier_close_child_refused"
    assert closed_store.find(mark) is not None


def test_a_tier_closed_earlier_below_stays_closed_and_is_counted_in_the_card_and_the_reopening(world):
    below = SessionDef(id="ses_l", agent_id="agent_a", title="Lower", created_at=8, tier_tab="tiers/AP/tiers/Deck/tiers/Lower",
                       tier="tiers/AP/tiers/Deck/tiers/Lower")
    world.sessions["ses_l"] = below
    lower = world.client.post("/tiers/close", data={"tab": "ses_l", "evidence": "operator-said"}).json()["mark"]
    card = world.client.post("/tiers/close", data={"tab": "ses_t", "evidence": "operator-said", "dry_run": "true"}).json()
    assert card["closed_below"] == 1
    mark = close(world)
    answer = reopen(world, mark).json()
    assert answer["still_closed_below"] == 1 and closed_store.find(lower) is not None
    assert "ses_l" not in world.sessions
