"""`cpc retier` (= `backend/cli/retier.py`), what moves: every place the client keeps a tier follows the map, only the
rows of the agent being moved, a second run changes nothing, each file is copied before it is written, and the output
names no tier. The sample is `retier_sample.py`; the backend is taken as stopped (`--stopped`)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from backend._common import paths
from backend.accounts.tier_account_settings import tier_mark
from backend.cli import retier_service, retier_stores
from backend.cli.retier_map import RetierMap, RetierMapError
from backend.tests.cli import retier_sample
from backend.tests.cli.retier_sample import (
    MAP, NEW_BOUND, NEW_SUB, NEW_TOP, OLD_BOUND, OLD_SUB, OLD_TOP, UNKNOWN_MARKS, Sample, account_row,
)


@pytest.fixture
def sample(tmp_path, monkeypatch) -> Sample:
    return retier_sample.make_sample(tmp_path, monkeypatch)


@pytest.fixture
def moved(sample) -> Sample:
    """The sample after its folders were renamed and the command run."""
    sample.move_folders()
    assert sample.run("--stopped") == 0
    return sample


# --- the map -----------------------------------------------------------------------------------------------------

def test_the_longest_old_head_moves_a_value_and_a_value_no_head_fits_stays():
    retier_map = RetierMap.parse(MAP)
    assert retier_map.moved(OLD_TOP) == NEW_TOP
    assert retier_map.moved(OLD_BOUND) == NEW_BOUND
    assert retier_map.moved(f"{OLD_TOP}/research") == f"{NEW_TOP}/research"
    assert retier_map.moved("projects/org-ab") is None
    assert retier_map.moved(NEW_SUB) is None
    assert retier_map.moved("normal") is None


@pytest.mark.parametrize("text", ["projects/a", "projects/a b c", "/abs b", "a/../b c", "a//b c",
                                  "a b\na c", "a a/b", "a b\nb c"])
def test_a_map_that_cannot_be_used_is_refused_by_its_line_number_without_repeating_it(text):
    with pytest.raises(RetierMapError, match="行目") as refused:
        RetierMap.parse(text)
    assert "projects" not in str(refused.value)


# --- what moves ---------------------------------------------------------------------------------------------------

def test_the_tabs_and_the_record_of_the_agent_move_and_another_agent_s_stay(moved):
    meta = {row["id"]: row for row in moved.read(paths.SESSION_META_PATH)}
    assert (meta["ses_a"]["tier"], meta["ses_a"]["tier_tab"]) == (NEW_SUB, NEW_SUB)
    assert meta["ses_kid"]["tier"] == NEW_TOP               # the child agent shares the folder
    assert meta["ses_n"]["tier"] == "normal"
    assert (meta["ses_o"]["tier"], meta["ses_o"]["tier_tab"]) == (OLD_TOP, OLD_TOP)
    assert moved.read(paths.TIER_TABS_PATH) == {"main": ["normal", NEW_TOP, NEW_SUB, NEW_BOUND],
                                                "other": ["normal", OLD_TOP]}


def test_the_tickets_move_with_their_place_and_the_words_in_them_stay(moved):
    outside = paths.TICKETS_DIR / "t-out.jsonl"
    # the line of a tab this machine does not know moves too; the other agent's does not
    assert moved.ticket_tiers(outside) == [NEW_SUB, OLD_TOP, NEW_TOP, ""]
    assert "about projects/org-a" in outside.read_text(encoding="utf-8")
    bound = moved.agent / NEW_BOUND / "tickets"
    assert moved.ticket_tiers(bound / "t-in.jsonl") == [NEW_BOUND]
    index = moved.read(paths.TICKETS_DIR / "index.json")
    assert index["t-in"]["place_key"] == retier_stores.place_key(bound)
    assert index["t-out"]["place_key"] == retier_stores.place_key(paths.TICKETS_DIR)


def test_the_box_of_a_moved_page_and_a_favorite_follow_their_folders(moved):
    page = moved.agent / f"{NEW_SUB}/pages/p.html"
    assert retier_stores.page_box(page).read_text(encoding="utf-8") == '{"kept": 1}'
    assert not retier_stores.page_box(moved.agent / f"{OLD_SUB}/pages/p.html").exists()
    assert paths.FAVORITES_PATH.read_text(encoding="utf-8").splitlines() == [
        str(page), f"{moved.other}/{OLD_TOP}/note.md", "~/elsewhere.md"]


def test_the_rows_of_the_configuration_get_the_new_marks_and_paths(moved):
    config = moved.config()
    rows = config["tier_accounts"]["tiers"]
    # the tier only this agent has moves; the one the other agent has too is kept and copied; the unknown one stays
    assert list(rows) == [tier_mark(NEW_SUB), tier_mark(OLD_TOP), tier_mark(NEW_TOP), UNKNOWN_MARKS[0]]
    assert rows[tier_mark(NEW_SUB)] == account_row("sub")
    assert rows[tier_mark(NEW_TOP)] == rows[tier_mark(OLD_TOP)]
    assert config["extensions"][1]["urls"] == {"default": "http://board.example/", "tiers": {
        tier_mark(NEW_BOUND): "http://board.example/walled", UNKNOWN_MARKS[1]: "http://board.example/unknown"}}
    assert config["extensions"][0] == {"id": "plain"}
    assert config["agents"]["main"]["tiers"] == {NEW_TOP: {"sleep": None}, "normal": {}}
    assert config["agents"]["other"]["tiers"] == {OLD_TOP: {"sleep": None}}
    assert config["page_origin"]["folders"] == ["*/pages", f"main/{NEW_TOP}/research", "*/projects/**/pages"]


def test_the_rows_of_the_calendar_get_the_new_marks_as_those_of_the_extensions_do(moved):
    top = {"credentials_file": "/keys/top.json"}
    assert moved.config()["calendar"] == {"default": {"credentials_file": "/keys/own.json"}, "tiers": {
        tier_mark(NEW_BOUND): {"credentials_file": "/keys/walled.json"},
        # the other agent has this tier too: its row is kept and copied
        tier_mark(OLD_TOP): top, tier_mark(NEW_TOP): top}}


def test_the_configuration_keeps_its_indent_and_its_mode(moved):
    assert paths.CONFIG_PATH.read_text(encoding="utf-8").startswith('{\n    "agents"')
    assert paths.CONFIG_PATH.stat().st_mode & 0o777 == 0o600


def test_a_mark_is_found_when_only_a_folder_or_only_the_tier_below_names_it(sample):
    """No tab and no record names the tier: its mark is made from the folder, as it is and as it was."""
    paths.SESSION_META_PATH.write_text("[]", encoding="utf-8")
    paths.TIER_TABS_PATH.write_text("{}", encoding="utf-8")
    sample.map.write_text("projects tiers\n", encoding="utf-8")
    (sample.agent / "projects").rename(sample.agent / "tiers")
    assert sample.run("--stopped") == 0
    rows = sample.config()["tier_accounts"]["tiers"]
    assert tier_mark("tiers/org-a/subprojects/unit-b") in rows and tier_mark(OLD_SUB) not in rows


def test_a_second_run_changes_nothing(moved, capsys):
    after = moved.written_files()
    capsys.readouterr()
    assert moved.run("--stopped") == 0
    assert "計: 0 件・file 0 本" in capsys.readouterr().out
    assert moved.written_files() == after


# --- what it says --------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("folders_moved", [False, True])
def test_a_dry_run_counts_the_same_before_and_after_the_folders_move_and_writes_nothing(sample, capsys, folders_moved):
    if folders_moved:
        sample.move_folders()
    before = sample.written_files()
    assert sample.run("--dry-run") == 0
    out = capsys.readouterr().out
    for line in ["タブの階層 (session_meta.json): 3 件", "階層のタブの記録 (tier_tabs.json): 3 件",
                 "票の行の階層: 3 件 (うち持ち主のタブを知らない行 1)", "票の索引の置き場の鍵: 1 件",
                 "ページの保存箱: 1 件", "設定: 階層ごとのアカウントの行: 2 件", "設定: 拡張の階層ごとの宛先の行: 1 件", "設定: 暦の階層ごとの行: 2 件",
                 "設定: エージェントの階層ごとの値の行: 1 件", "設定: ページを配る folder の行: 1 件", "お気に入りの行: 1 件",
                 "段の分からない印 2 本 (そのまま)", "移した後に配られなくなるページ: 1 本"]:
        assert line in out
    assert sample.written_files() == before
    assert not list(paths.BACKUPS_DIR.iterdir())


def test_the_output_names_no_tier_path_or_mark(sample, capsys):
    sample.move_folders()
    assert sample.run("--dry-run") == 0
    assert sample.run("--stopped") == 0
    said = "".join(capsys.readouterr())
    marks = [tier_mark(tier) for tier in (OLD_TOP, OLD_SUB, OLD_BOUND, NEW_TOP, NEW_SUB, NEW_BOUND)]
    for word in ["org-a", "unit-b", "walled", str(sample.root), *marks, *UNKNOWN_MARKS]:
        assert word not in said


def test_a_new_key_that_already_holds_something_else_is_left_and_counted(sample, capsys):
    config = sample.config()
    config["tier_accounts"]["tiers"][tier_mark(NEW_SUB)] = account_row("already set by hand")
    paths.CONFIG_PATH.write_text(json.dumps(config), encoding="utf-8")
    sample.move_folders()
    assert sample.run("--stopped") == 0
    rows = sample.config()["tier_accounts"]["tiers"]
    assert rows[tier_mark(OLD_SUB)] == account_row("sub")
    assert rows[tier_mark(NEW_SUB)] == account_row("already set by hand")
    assert "変えなかった行: 1 件" in capsys.readouterr().out


def test_a_row_inside_a_hierarchy_keeps_the_marks_of_the_tiers_above_it_after_the_move(sample):
    config = sample.config()
    config["tier_accounts"]["tiers"][tier_mark(OLD_SUB)]["above"] = [tier_mark(OLD_TOP)]
    config["tier_accounts"]["tiers"]["0123456789ab"] = {**account_row("not known"), "above": [tier_mark(OLD_TOP)]}
    paths.CONFIG_PATH.write_text(json.dumps(config), encoding="utf-8")
    sample.move_folders()
    assert sample.run("--stopped") == 0
    rows = sample.config()["tier_accounts"]["tiers"]
    assert rows[tier_mark(NEW_SUB)]["above"] == [tier_mark(NEW_TOP)]          # made again from the moved tier
    assert rows["0123456789ab"]["above"] == [tier_mark(NEW_TOP)]              # a tier not known: the old mark replaced


# --- the copies and the refusals ------------------------------------------------------------------------------------

def test_each_file_is_copied_before_it_is_written_and_a_boundary_s_copy_stays_in_the_boundary(sample):
    sample.move_folders()
    originals = {path: path.read_bytes() for path in [
        paths.SESSION_META_PATH, paths.TIER_TABS_PATH, paths.CONFIG_PATH, paths.FAVORITES_PATH,
        paths.TICKETS_DIR / "index.json", paths.TICKETS_DIR / "t-out.jsonl",
        sample.agent / NEW_BOUND / "tickets/t-in.jsonl"]}
    assert sample.run("--stopped") == 0
    [copies] = list(paths.BACKUPS_DIR.glob("retier-*"))
    [inside] = list((sample.agent / NEW_BOUND / "tickets/_backups").glob("retier-*/t-in.jsonl"))
    names = ["data/session_meta.json", "data/tier_tabs.json", "config/config.json", "config/favorites.txt",
             "tickets/index.json", "tickets/t-out.jsonl"]
    assert [(copies / name).read_bytes() for name in names] + [inside.read_bytes()] == list(originals.values())
    assert not list(copies.rglob("t-in.jsonl"))
    assert len(list((copies / "page-store").iterdir())) == 1


def test_a_running_backend_stops_it_before_anything_is_written(sample, monkeypatch, capsys):
    before = sample.written_files()
    monkeypatch.setattr(retier_service, "answers", lambda port: port == 1)
    assert sample.run("--stopped", "--", *sample.move_command) == 2
    assert "backend が port 1 で動いています" in capsys.readouterr().err
    assert sample.written_files() == before and (sample.agent / OLD_TOP).is_dir()


def test_a_state_file_that_cannot_be_read_stops_it_before_anything_is_written(sample, capsys):
    paths.TIER_TABS_PATH.write_text("{", encoding="utf-8")
    before = sample.written_files()
    assert sample.run("--stopped") == 2
    assert "状態を読めません" in capsys.readouterr().err
    assert sample.written_files() == before


def test_a_folder_no_agent_has_is_refused(sample, tmp_path, capsys):
    assert sample.run("--stopped", "--agent-dir", str(tmp_path / "nowhere")) == 2
    assert "エージェントがありません" in capsys.readouterr().err


# --- as the client reads it ------------------------------------------------------------------------------------------

def test_the_place_key_and_the_page_box_are_the_ones_the_client_uses(sample, monkeypatch, isolated_state):
    from backend.routes import files as files_mod  # noqa: PLC0415
    from backend.tickets import ticket_places  # noqa: PLC0415
    folder = sample.agent / OLD_BOUND / "tickets"
    assert retier_stores.place_key(folder) == ticket_places.key_of(folder)
    page = sample.agent / f"{OLD_SUB}/pages/p.html"
    monkeypatch.setattr(files_mod, "PAGE_STORE_DIR", paths.PAGE_STORE_DIR)
    monkeypatch.setattr(files_mod, "_in_folder", lambda _: page)
    assert retier_stores.page_box(page) == files_mod._store_file("main/x.html")


def test_loading_the_command_writes_no_tab_list(tmp_path):
    """Importing the backend's state would write `session_meta.json` over the one the command is about to move."""
    environment = {"PATH": os.environ["PATH"], "HOME": str(tmp_path), "AGENT_PLATFORM_ROOT": str(tmp_path),
                   "PYTHONPATH": str(Path(__file__).resolve().parents[3])}
    subprocess.run([sys.executable, "-c", "import backend.cli.retier"], env=environment, check=True)
    assert not list(tmp_path.rglob("session_meta.json"))
