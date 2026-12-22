"""The folder a row writes in (`work`, `log.md`) belongs to the machine of the tab that writes it: a tab of this machine that works a row of a book the other machine keeps gets its folder and its `log.md` here,
and the book (the row's `work_path`, the line of its record) is written there; the keeper's own folders are not touched."""
from __future__ import annotations

from backend.tests.deck.deck_env import DECK_TIER, deck_env, make_tree  # noqa: F401
from backend.tests.deck.relay.two_machines import machines  # noqa: F401

TAB = {"tab": "ses_deck"}


def _at_home(env, work):
    env.machines.use("home")
    try:
        return work()
    finally:
        env.machines.use("company")


def _home_row(env, task: int) -> dict:
    return _at_home(env, lambda: env.client.get(f"/deck/items/personal/{task}", params=TAB).json()["item"])


def test_a_folder_and_its_log_are_made_where_the_tab_is_and_only_the_row_and_its_record_are_written_at_the_keeper(machines):
    task = make_tree(machines)["task"]
    path = f"{DECK_TIER}/work/{task}-task/"
    made = machines.client.post(f"/deck/items/personal/{task}/work", json=TAB)
    assert made.status_code == 200 and (made.json()["made"], made.json()["work_path"]) == (True, path) and "folder_ops" not in made.json()
    here, there = machines.machines.agent_folders["company"], machines.machines.agent_folders["home"]
    assert (here / path / "log.md").is_file() and not (there / path).exists()
    assert _home_row(machines, task)["work_path"] == path

    logged = machines.client.post(f"/deck/items/personal/{task}/log", json={**TAB, "what": "wrote the door", "decided": "carry it", "next": "test it"})
    assert logged.status_code == 200 and logged.json()["work_path"] == path
    text = (here / path / "log.md").read_text()
    assert "wrote the door" in text and "carry it" in text and "test it" in text
    assert not (there / path).exists()
    record = _at_home(machines, lambda: machines.client.get(f"/deck/items/personal/{task}/record", params=TAB).json()["events"])
    assert [event["payload"].get("what") for event in record if event["kind"] == "logged"] == ["wrote the door"]
    assert {event["writer_id"] for event in record if event["kind"] == "logged"} == {"company:ses_deck"}


def test_a_row_made_before_the_folder_has_its_notes_carried_into_the_new_log_and_a_closing_is_written_in_it(machines):
    task = make_tree(machines)["task"]
    assert machines.client.post(f"/deck/items/personal/{task}/log", json={**TAB, "what": "before the folder"}).json()["work_path"] is None
    path = machines.client.post(f"/deck/items/personal/{task}/work", json=TAB).json()["work_path"]
    here = machines.machines.agent_folders["company"]
    assert "before the folder" in (here / path / "log.md").read_text()
    done = machines.client.post(f"/deck/items/personal/{task}/state", json={**TAB, "to": "done", "evidence": "a commit https://example.test/proof"})
    assert done.status_code == 200 and done.json()["log_written"] is True
    assert "済:" in (here / path / "log.md").read_text()
    assert not (machines.machines.agent_folders["home"] / path).exists()


def test_a_folder_that_cannot_be_written_here_is_told_after_the_book_was_written(machines):
    task = make_tree(machines)["task"]
    (machines.machines.agent_folders["company"] / DECK_TIER / "work").write_text("a file where the folder should go")
    made = machines.client.post(f"/deck/items/personal/{task}/work", json=TAB)
    assert made.status_code == 200 and made.json()["folder_error"] == "work_folder_unwritable"
    assert _home_row(machines, task)["work_path"] == made.json()["work_path"]
