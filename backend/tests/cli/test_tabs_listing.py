"""`tabs list` hides a tab of a boundary this tab does not know, and shows the tier tabs and the other machines' tabs."""
import importlib.util
from pathlib import Path

import pytest

from backend.tests.cli.tabs_harness import HIDDEN_TABS, backend, tabs  # noqa: F401 (= the fixtures)


# --- 一覧の伏せ方 -----------------------------------------------------------------------

GUARD_SCAN = Path.home() / ".git-hooks/scanners/corpus-scan.py"


@pytest.mark.skipif(not GUARD_SCAN.is_file(), reason="番人の corpus-scan.py が無い機械")
def test_the_listing_hides_a_tab_working_in_a_boundary_this_tab_does_not_know(tmp_path, monkeypatch):
    home = tmp_path / "home"
    (home / ".git-hooks/scanners").mkdir(parents=True)
    guard, marks = tmp_path / "guard", tmp_path / "marks"
    for folder in (guard, marks, tmp_path / "company/client-a/work", tmp_path / "company/hub", tmp_path / "agent"):
        folder.mkdir(parents=True, exist_ok=True)
    # 照合は自分の実体の在処から部品 (= 置き場の表) を辿るので、 写さずに本物への link を張る (= この機械の
    # `~/.git-hooks/scanners/` と同じ形)。
    (home / ".git-hooks/scanners" / GUARD_SCAN.name).symlink_to(GUARD_SCAN.resolve())
    (guard / "areas.txt").write_text(f"company {tmp_path}/company\nclient-a {tmp_path}/company/client-a\n", encoding="utf-8")
    (marks / "s-client.json").write_text('{"areas": ["client-a"]}', encoding="utf-8")
    (marks / "s-normal.json").write_text('{"areas": []}', encoding="utf-8")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("GUARD_CONFIG_DIR", str(guard))
    monkeypatch.setenv("AREA_GUARD_STATE", str(marks))

    spec = importlib.util.spec_from_file_location("hidden_tabs_listing", HIDDEN_TABS)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    work = tmp_path
    assert module.works_unknown("s-normal", work / "company/client-a/work") is True
    assert module.works_unknown("s-normal", work / "agent") is False
    assert module.works_unknown("s-client", work / "company/client-a/work") is False
    assert module.works_unknown("s-client", work / "company/hub") is False
    assert module.works_unknown(None, work / "agent") is True
    assert module.works_unknown("s-normal", None) is False


# --- 階層のタブ -----------------------------------------------------------------------------------------

def test_open_asks_the_backend_for_the_tier_s_tab_of_this_agent(tabs):
    assert tabs.run("open", "tiers/B") == 0
    [call] = tabs.backend.called("POST", "/tier-tabs")
    assert call["form"] == {"agent_dir": str(tabs.agent), "tier": "tiers/B"}
    assert "置きました: ses_tier (B)" in tabs.out


def test_open_names_the_backend_s_refusal(tabs):
    tabs.backend.answers["tier-tabs"] = 409
    assert tabs.run("open", "tiers/B") == 1
    assert "tier_tab_exists" in tabs.err


def test_the_listing_shows_a_placed_tier_tab_before_its_claude_starts(tabs):
    tabs.backend.tabs = [
        {"id": "ses_parent", "title": "main", "agent_id": "agent_a", "child": False, "parent_id": None},
        {"id": "ses_placed", "title": "P", "agent_id": "agent_a", "child": False, "parent_id": None,
         "tier_tab": "tiers/P"},
        {"id": "ses_theirs", "title": "Q", "agent_id": "agent_b", "child": False, "parent_id": None,
         "tier_tab": "normal"},
        {"id": "ses_hand", "title": "hand", "agent_id": "agent_a", "child": False, "parent_id": None,
         "tier": "tiers/P"},
        {"id": "ses_fresh", "title": "desk", "agent_id": "agent_a", "child": False, "parent_id": None},
    ]
    tabs.backend.local_tabs = [
        {"id": "ses_placed", "reachable": True, "conversation": None},
        {"id": "ses_theirs", "reachable": True, "conversation": None},
        {"id": "ses_hand", "reachable": True, "conversation": "conv-hand"},
        {"id": "ses_fresh", "reachable": False, "conversation": None},
    ]
    assert tabs.run("list") == 0
    lines = {line.split()[0]: line for line in tabs.out.splitlines() if line.strip()}
    assert lines["ses_placed"].split("  ") == ["ses_placed", "tiers/P", "口座=personal", "未起動", "境界=なし", "P"]
    assert lines["ses_theirs"].split("  ")[1] == "別の agent"
    # a tab the operator opened, with no claude right now, is told apart from a tab that does not exist
    assert lines["ses_hand"].split("  ") == ["ses_hand", "tiers/P", "口座=personal", "未起動", "境界=なし", "hand"]
    # no tier: where it works cannot be checked, so its name stays hidden
    assert lines["ses_fresh"].split("  ") == ["ses_fresh", "別の境界", "口座=personal", "起こせない", "境界=なし", "(別の境界のタブ)"]


def test_the_listing_tells_a_tab_put_to_sleep_from_one_that_never_started(tabs):
    tabs.backend.tabs = [
        {"id": "ses_parent", "title": "main", "agent_id": "agent_a", "child": False, "parent_id": None},
        {"id": "ses_nap", "title": "nap", "agent_id": "agent_a", "child": False, "parent_id": None, "tier": "tiers/P"},
        {"id": "ses_new", "title": "new", "agent_id": "agent_a", "child": False, "parent_id": None, "tier": "tiers/P"},
    ]
    tabs.backend.local_tabs = [
        {"id": "ses_nap", "reachable": True, "conversation": "conv-nap", "asleep": True},
        {"id": "ses_new", "reachable": True, "conversation": None, "asleep": False},
    ]
    assert tabs.run("list") == 0
    lines = {line.split()[0]: line for line in tabs.out.splitlines() if line.strip()}
    assert lines["ses_nap"].split("  ")[3] == "眠り"
    assert lines["ses_new"].split("  ")[3] == "未起動"


def test_the_listing_shows_the_tabs_of_another_machine_with_their_state_whether_or_not_claude_runs(tabs):
    tabs.backend.tabs = [{"id": "ses_parent", "title": "main", "agent_id": "agent_a", "child": False, "parent_id": None}]
    tabs.backend.peers = [{"name": "company", "error": None, "tabs": [
        {"id": "ses_busy", "title": "builder", "running": True, "status": "busy", "asleep": False},
        {"id": "ses_nap", "title": "番人", "running": True, "status": None, "asleep": True},
        {"id": "ses_new", "title": "fresh", "running": True, "status": None, "asleep": False},
        {"id": "ses_dead", "title": "stuck", "running": False, "status": None, "asleep": False}]}]
    assert tabs.run("list") == 0
    other = [line.split("  ") for line in tabs.out.splitlines() if line.startswith("company:")]
    assert other == [["company:ses_busy", "別の機械", "busy", "builder"], ["company:ses_nap", "別の機械", "眠り", "番人"],
                     ["company:ses_new", "別の機械", "未起動", "fresh"], ["company:ses_dead", "別の機械", "起こせない", "stuck"]]


def test_the_listing_puts_the_reason_ahead_of_a_machine_this_tab_may_not_message(tabs):
    tabs.backend.tabs = [{"id": "ses_parent", "title": "main", "agent_id": "agent_a", "child": False, "parent_id": None}]
    tabs.backend.peers = [{"name": "home", "error": None, "refusal": "why", "tabs": [
        {"id": "ses_far", "title": "notes", "running": True, "status": "busy", "asleep": False}]}]
    assert tabs.run("list") == 0
    other = [line for line in tabs.out.splitlines() if line.startswith("home:")]
    assert other == ["home:  別の機械  why", "home:ses_far  別の機械  busy  notes"]


def test_the_listing_shows_an_api_tab_with_the_state_api_no_tier_and_its_name_as_it_is(tabs):
    tabs.backend.tabs = [
        {"id": "ses_parent", "title": "main", "agent_id": "agent_a", "child": False, "parent_id": None},
        {"id": "api_support-bot", "title": "Support bot", "agent_id": "agent_a", "kind": "api", "account_id": "api",
         "child": False, "parent_id": None, "tier": None, "asleep": False, "context_tokens": 12300},
    ]
    assert tabs.run("list") == 0
    lines = {line.split()[0]: line for line in tabs.out.splitlines() if line.strip()}
    # no tier means no hiding of its name, and no "cannot be woken": it has no Claude to wake
    assert lines["api_support-bot"].split("  ") == ["api_support-bot", "-", "口座=api", "API", "境界=なし", "Support bot"]
    assert tabs.backend.called("GET", "/agent-messages/local-tabs")          # the list of the other tabs is read as before


def test_the_listing_shows_only_the_account_a_sleeping_tab_wakes_on(tabs):
    asleep = {"agent_id": "agent_a", "child": False, "parent_id": None, "tier": "tiers/P"}
    tabs.backend.tabs = [
        {"id": "ses_parent", "title": "main", "agent_id": "agent_a", "child": False, "parent_id": None},
        {**asleep, "id": "ses_back", "title": "back", "account_id": "personal", "account_on_wake": "work"},
        {**asleep, "id": "ses_same", "title": "same", "account_id": "work", "account_on_wake": "work"},
        {**asleep, "id": "ses_awake", "title": "awake", "account_id": "personal", "account_on_wake": None},
        {**asleep, "id": "ses_old", "title": "old", "account_id": "personal"},
    ]
    assert tabs.run("list") == 0
    cells = {line.split()[0]: line.split("  ")[2] for line in tabs.out.splitlines() if line.strip()}
    assert cells["ses_back"] == "口座=work"                 # not the account it last ran on
    assert cells["ses_same"] == "口座=work"
    assert cells["ses_awake"] == "口座=personal"
    assert cells["ses_old"] == "口座=personal"              # a backend that does not say: as before
