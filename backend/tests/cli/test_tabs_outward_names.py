"""`tabs list` and `tabs send` with the outward names a guard gives to hidden tabs."""
import importlib.util
import json
import os
import re

import pytest

from backend.tests.cli.tabs_harness import HIDDEN_TABS, Tabs, backend, tabs  # noqa: F401 (= the fixtures)


# --- 外向きの名前 (= 番人が見せてよいと答えた、 伏せたタブの階層の名前) ---------------------------------------------

FAKE_GUARD = '''
import json
import sys
import time
from pathlib import Path

here = Path(__file__).parent
with (here / "calls.log").open("a", encoding="utf-8") as log:
    log.write(json.dumps(sys.argv[1:]) + "\\n")
if "--roles" not in sys.argv:
    sys.exit(2)
config = json.loads((here / "roles.json").read_text(encoding="utf-8"))
time.sleep(config.get("sleep_sec", 0))
if config.get("exit_code"):
    sys.exit(config["exit_code"])
for name, folder in config["roles"].items():
    print(f"{name}\\t{folder}")
if config.get("junk"):
    print("a line without a tab")
'''

# 番人の境界の照合の作り物: 秘密の境界の中で働くタブを、 このタブの知らない境界のタブにする
FAKE_SCAN = '''
from pathlib import Path


def load_areas():
    return {"secret": [Path(root) for root in %r]}


def unknown_areas(read, areas):
    return ["secret"]
'''


class OutwardNamesWorld:
    """外向きの名前の試験の舞台: 見る側のタブ (= 動いている claude 付き) と、 秘密の境界の folder 2 つ、 見える folder 2 つ。"""

    def __init__(self, tabs: Tabs):
        self.tabs = tabs
        self.folder = {name: tabs.agent / "tiers" / name for name in ("B", "C", "D", "Open")}
        for folder in self.folder.values():
            folder.mkdir(parents=True)
        sessions = tabs.home / ".claude/sessions"
        sessions.mkdir(parents=True)
        (sessions / "1.json").write_text(json.dumps({
            "tmux": "pwa-ses_parent:0", "sessionId": "viewer-conv", "pid": os.getpid(), "cwd": str(tabs.agent), "status": "idle"}),
            encoding="utf-8")
        self.guard = tabs.home / ".git-hooks/agent-hooks/claude-code"
        scanners = tabs.home / ".git-hooks/scanners"
        scanners.mkdir(parents=True)
        (scanners / "corpus-scan.py").write_text(FAKE_SCAN % [str(self.folder["B"]), str(self.folder["C"])], encoding="utf-8")
        self.put()

    def put(self, *rows: dict) -> None:
        """backend の一覧に、 見る側のタブと `rows` を並べる。 row は {"id", "title", "tier_tab" か "tier"}。"""
        base = {"child": False, "parent_id": None, "agent_id": "agent_a"}
        self.tabs.backend.tabs = [{**base, "id": "ses_parent", "title": "main"}, *({**base, **row} for row in rows)]
        self.tabs.backend.local_tabs = [{"id": row["id"], "reachable": True, "conversation": None} for row in rows]

    def install_guard(self, roles: dict[str, str], **config: object) -> None:
        """作り物の番人を置く。 `roles` は外向きの名前 → folder (= 番人の `--roles` の答え)。 `config` は sleep_sec・exit_code・junk。"""
        self.guard.mkdir(parents=True, exist_ok=True)
        (self.guard / "peers.py").write_text(FAKE_GUARD, encoding="utf-8")
        (self.guard / "roles.json").write_text(json.dumps({"roles": roles, **config}), encoding="utf-8")

    def asked(self) -> list[list[str]]:
        log = self.guard / "calls.log"
        return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()] if log.is_file() else []

    def roles_asked(self) -> list[list[str]]:
        return [call for call in self.asked() if "--roles" in call]


@pytest.fixture
def world(tabs):
    return OutwardNamesWorld(tabs)


def listed(tabs: Tabs) -> dict[str, list[str]]:
    assert tabs.run("list") == 0, tabs.err
    return {line.split("  ")[0]: line.split("  ") for line in tabs.out.splitlines() if line.strip()}


def test_the_listing_names_a_hidden_tab_by_its_outward_name_only_when_its_folder_is_that_name_s(world):
    world.put({"id": "ses_b", "title": "client B", "tier_tab": "tiers/B"},
              {"id": "ses_c", "title": "client C", "tier_tab": "tiers/C"},
              {"id": "ses_open", "title": "Open", "tier_tab": "tiers/Open"})
    world.install_guard({"role-b": str(world.folder["B"]), "role-open": str(world.folder["Open"])})
    lines = listed(world.tabs)
    # a hidden tab keeps the hidden tier; its name cell is the outward name itself
    assert lines["ses_b"][1:] == ["別の境界", "口座=personal", "未起動", "境界=なし", "role-b"]
    # another folder: the name does not apply
    assert lines["ses_c"][1:] == ["別の境界", "口座=personal", "未起動", "境界=なし", "(別の境界のタブ)"]
    # a tab that is not hidden shows its own name, even in the folder of an outward name
    assert lines["ses_open"][1:] == ["tiers/Open", "口座=personal", "未起動", "境界=なし", "Open"]
    # the guard is asked once, with the viewer's folder and claude session
    assert world.roles_asked() == [["--roles", "--folder", str(world.tabs.agent), "--session", "viewer-conv"]]


def test_the_listing_keeps_a_running_tab_in_the_folder_the_backend_remembers_when_its_conversation_names_a_gone_one(world):
    """A folder renamed after a conversation began (= `cpc retier`) leaves the old name in the conversation's first
    message, which is never rewritten: the backend's tier is the one that moved."""
    tabs = world.tabs
    for number, (tab, handed) in enumerate((("ses_renamed", "tiers/old/tiers/Open"), ("ses_kept", "tiers/D")), start=2):
        conversation = f"conv-{tab}"
        (tabs.home / f".claude/sessions/{number}.json").write_text(json.dumps({
            "tmux": f"pwa-{tab}:0", "sessionId": conversation, "pid": os.getpid(), "cwd": str(tabs.agent),
            "status": "idle"}), encoding="utf-8")
        first = {"type": "user", "message": {"content": f"<child-start>\ntier={handed}\n</child-start>"}}
        (tabs.home / f".claude/projects/-agent/{conversation}.jsonl").write_text(json.dumps(first) + "\n", encoding="utf-8")
    world.put({"id": "ses_renamed", "title": "R", "tier": "tiers/Open"}, {"id": "ses_kept", "title": "K", "tier": "tiers/Open"})
    lines = listed(tabs)
    assert lines["ses_renamed"][1:] == ["tiers/Open", "口座=personal", "idle", "境界=なし", "R"]
    # a conversation whose folder is still there keeps what it names, even when the backend remembers another
    assert lines["ses_kept"][1] == "tiers/D"
    assert "引き継いだ階層が見つかりません" not in tabs.err


def test_capacity_hides_the_heavy_bundles_of_the_tabs_the_listing_hides_with_the_same_cells(world):
    world.put({"id": "ses_b", "title": "client B", "tier_tab": "tiers/B"},
              {"id": "ses_c", "title": "client C", "tier_tab": "tiers/C"},
              {"id": "ses_open", "title": "Open", "tier_tab": "tiers/Open"})
    world.install_guard({"role-b": str(world.folder["B"])})
    busy = [{"pid": 500 + index, "parent_pid": 1, "group_id": 500 + index, "cpu_percent": 90.0 - index,
             "rss_kb": 1024, "elapsed_seconds": 600, "name": "python3", "command": f"python3 {tab}-secret-run.py",
             "tab": tab, "parent_tab": None} for index, tab in enumerate(("ses_b", "ses_c", "ses_open"))]
    sample = world.tabs.work / "sample.json"
    sample.write_text(json.dumps({"load": [1.0, 1.0, 1.0], "cores": 8, "processes": busy,
                                  "cwds": {"500": str(world.folder["B"]), "501": str(world.folder["C"]),
                                           "502": str(world.folder["Open"])}}), encoding="utf-8")
    lines = listed(world.tabs)
    assert world.tabs.run("capacity", "--json", CPC_LOAD_SAMPLE_FILE=str(sample),
                          CPC_DATA_DIR=str(world.tabs.work)) == 0, world.tabs.err
    top = {entry["tab"]: entry for entry in json.loads(world.tabs.out)["machine_load"]["top"]}
    for tab in ("ses_b", "ses_c"):
        assert [top[tab]["tier"], top[tab]["name"]] == [lines[tab][1], lines[tab][-1]]
        assert top[tab]["cwd"] is None and top[tab]["command"] is None
    assert top["ses_b"]["name"] == "role-b" and top["ses_c"]["name"] == "(別の境界のタブ)"
    assert top["ses_open"]["command"] == "python3 ses_open-secret-run.py" and top["ses_open"]["tier"] != "別の境界"


def test_the_listing_compares_the_outward_name_folder_by_its_real_path(world):
    world.put({"id": "ses_b", "title": "client B", "tier_tab": "tiers/B"})
    (world.tabs.work / "link").symlink_to(world.folder["B"])
    world.install_guard({"role-b": str(world.tabs.work / "link")})
    assert listed(world.tabs)["ses_b"][-1] == "role-b"


@pytest.mark.parametrize("guard", ["missing", "old", "failing", "junk"])
def test_without_an_answer_from_the_guard_the_listing_stays_as_it_was(world, guard):
    world.put({"id": "ses_b", "title": "client B", "tier_tab": "tiers/B"})
    if guard == "old":
        world.install_guard({}, exit_code=2)
    elif guard == "failing":
        world.install_guard({"role-b": str(world.folder["B"])}, exit_code=1)
    elif guard == "junk":
        world.install_guard({}, junk=True)
    lines = listed(world.tabs)
    assert lines["ses_b"][1:] == ["別の境界", "口座=personal", "未起動", "境界=なし", "(別の境界のタブ)"]


def load_hidden_tabs_module():
    spec = importlib.util.spec_from_file_location("hidden_tabs_outward_names", HIDDEN_TABS)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_a_guard_that_does_not_answer_in_time_gives_no_outward_names(world, monkeypatch):
    world.install_guard({"role-b": str(world.folder["B"])}, sleep_sec=30)
    monkeypatch.setenv("HOME", str(world.tabs.home))
    module = load_hidden_tabs_module()
    monkeypatch.setattr(module, "OUTWARD_NAMES_TIMEOUT_SEC", 1)
    assert module.ask_outward_names(world.tabs.agent, "viewer-conv") == {}


def test_the_outward_names_come_back_by_name_with_real_folders_and_without_a_session_when_it_is_unknown(world, monkeypatch):
    world.install_guard({"role-b": str(world.folder["B"])}, junk=True)
    monkeypatch.setenv("HOME", str(world.tabs.home))
    module = load_hidden_tabs_module()
    assert module.ask_outward_names(world.tabs.agent, None) == {"role-b": str(world.folder["B"])}
    assert world.roles_asked() == [["--roles", "--folder", str(world.tabs.agent)]]
    assert module.ask_outward_names(None, "viewer-conv") == {}


def sent_to(tabs: Tabs) -> list[str]:
    return [call["form"]["to"] for call in tabs.backend.called("POST", "/agent-messages")]


def send(tabs: Tabs, to: str) -> int:
    body = tabs.work / "body.md"
    body.write_text("hello", encoding="utf-8")
    return tabs.run("send", to, str(body))


def test_a_tab_id_is_sent_as_it_is_without_asking_the_guard(world):
    world.put({"id": "ses_b", "title": "role-b", "tier_tab": "tiers/B"})
    world.install_guard({"role-b": str(world.folder["B"])})
    assert send(world.tabs, "ses_b") == 0
    assert sent_to(world.tabs) == ["ses_b"]
    assert world.roles_asked() == []


def test_a_message_kept_for_a_stopped_tab_says_so_instead_of_delivered(world):
    world.put({"id": "ses_b", "title": "role-b", "tier_tab": "tiers/B"})
    world.tabs.backend.answers["send-body"] = {"kept": True}
    assert send(world.tabs, "ses_b") == 0
    assert "預かりました: ses_b" in world.tabs.out and "届きました" not in world.tabs.out


def test_a_message_put_behind_the_kept_ones_of_a_tab_that_may_run_does_not_blame_the_account_line(world):
    world.put({"id": "ses_b", "title": "role-b", "tier_tab": "tiers/B"})
    world.tabs.backend.answers["send-body"] = {"queued": True}
    assert send(world.tabs, "ses_b") == 0
    assert "預かりました: ses_b" in world.tabs.out and "その後ろに付けました" in world.tabs.out
    assert "口座の線" not in world.tabs.out and "届きました" not in world.tabs.out


def test_a_message_kept_while_a_window_is_open_says_so_instead_of_delivered(world):
    world.put({"id": "ses_b", "title": "role-b", "tier_tab": "tiers/B"})
    world.tabs.backend.answers["send-body"] = {"held": "window"}
    assert send(world.tabs, "ses_b") == 0
    assert "預かりました: ses_b" in world.tabs.out and "窓が閉じたら届けます" in world.tabs.out
    assert "届きました" not in world.tabs.out


def test_a_message_kept_for_a_machine_that_does_not_answer_says_so_with_the_reason(world):
    world.put({"id": "ses_b", "title": "role-b", "tier_tab": "tiers/B"})
    world.tabs.backend.answers["send-body"] = {
        "outbox": True, "reason": "peer_offline", "message": "home の機械は tailnet に出ていません。 眠っているか、 電源か網が落ちています"}
    assert send(world.tabs, "ses_b") == 0
    assert "預かりました: ses_b" in world.tabs.out
    assert "相手の機械が戻ったら届けます: home の機械は tailnet に出ていません" in world.tabs.out
    assert "届きました" not in world.tabs.out and "口座の線" not in world.tabs.out


def test_a_message_the_other_machine_had_already_says_it_was_not_typed_again(world):
    world.put({"id": "ses_b", "title": "role-b", "tier_tab": "tiers/B"})
    world.tabs.backend.answers["send-body"] = {"duplicate": True}
    assert send(world.tabs, "ses_b") == 0
    assert "届きました: ses_b" in world.tabs.out and "既に届いていた" in world.tabs.out


def test_each_run_of_send_gives_the_message_a_new_id_of_32_hex_digits(world):
    world.put({"id": "ses_b", "title": "role-b", "tier_tab": "tiers/B"})
    ids = []
    for _ in range(2):
        assert send(world.tabs, "ses_b") == 0
        [call] = world.tabs.backend.called("POST", "/agent-messages")   # the log is emptied at each run
        ids.append(call["form"]["message_id"])
    first, second = ids
    assert re.fullmatch(r"[0-9a-f]{32}", first) and first != second


def test_an_outward_name_goes_to_the_only_tab_working_in_its_folder(world):
    world.put({"id": "ses_b", "title": "client B", "tier_tab": "tiers/B"}, {"id": "ses_c", "title": "client C", "tier_tab": "tiers/C"})
    world.install_guard({"role-b": str(world.folder["B"])})
    assert send(world.tabs, "role-b") == 0
    assert sent_to(world.tabs) == ["ses_b"]
    assert "届きました: ses_b" in world.tabs.out
    assert len(world.roles_asked()) == 1


def test_an_outward_name_with_several_tabs_goes_to_the_tab_placed_for_its_tier(world):
    world.put({"id": "ses_hand", "title": "hand", "tier": "tiers/B"},
              {"id": "ses_placed", "title": "placed", "tier_tab": "tiers/B"},
              {"id": "ses_child", "title": "child", "tier": "tiers/B", "child": True, "parent_id": "ses_placed"})
    world.install_guard({"role-b": str(world.folder["B"])})
    assert send(world.tabs, "role-b") == 0
    assert sent_to(world.tabs) == ["ses_placed"]


@pytest.mark.parametrize("rows", [
    [{"id": "ses_x", "title": "x", "tier": "tiers/B"}, {"id": "ses_y", "title": "y", "tier": "tiers/B"}],
    [{"id": "ses_x", "title": "x", "tier_tab": "tiers/B"}, {"id": "ses_y", "title": "y", "tier_tab": "tiers/B"}],
], ids=["no placed tab", "two placed tabs"])
def test_an_outward_name_with_several_tabs_and_no_single_placed_one_asks_for_an_id(world, rows):
    world.put(*rows)
    world.install_guard({"role-b": str(world.folder["B"])})
    assert send(world.tabs, "role-b") == 1
    assert "agent_message_ambiguous_receiver" in world.tabs.err
    assert "id で指定してください: ses_x, ses_y" in world.tabs.err
    assert sent_to(world.tabs) == []


def test_an_outward_name_without_a_placed_tab_goes_to_the_only_tab_that_is_not_a_child(world):
    world.put({"id": "ses_hand", "title": "hand", "tier": "tiers/B"},
              {"id": "ses_child", "title": "child", "tier": "tiers/B", "child": True, "parent_id": "ses_hand"})
    world.install_guard({"role-b": str(world.folder["B"])})
    assert send(world.tabs, "role-b") == 0
    assert sent_to(world.tabs) == ["ses_hand"]


def test_two_tabs_that_are_not_children_and_no_placed_tab_say_why_and_leave_out_the_children(world):
    world.put({"id": "ses_x", "title": "x", "tier": "tiers/B"}, {"id": "ses_y", "title": "y", "tier": "tiers/B"},
              {"id": "ses_child", "title": "child", "tier": "tiers/B", "child": True, "parent_id": "ses_x"})
    world.install_guard({"role-b": str(world.folder["B"])})
    assert send(world.tabs, "role-b") == 1
    assert "その階層に置かれたタブがありません" in world.tabs.err
    assert "id で指定してください: ses_x, ses_y" in world.tabs.err
    assert sent_to(world.tabs) == []


def test_an_outward_name_without_a_tab_is_refused_without_the_hint_to_open_one(world):
    world.put({"id": "ses_b", "title": "client B", "tier_tab": "tiers/B"})
    world.install_guard({"role-d": str(world.folder["D"])})
    assert send(world.tabs, "role-d") == 1
    assert "その名前のタブが見つかりません" in world.tabs.err
    assert "tabs open" not in world.tabs.err
    assert sent_to(world.tabs) == []


def test_an_outward_name_that_is_also_the_name_of_a_visible_tab_goes_to_neither(world):
    world.put({"id": "ses_b", "title": "client B", "tier_tab": "tiers/B"},
              {"id": "ses_open", "title": "role-b", "tier_tab": "tiers/Open"})
    world.install_guard({"role-b": str(world.folder["B"])})
    assert send(world.tabs, "role-b") == 1
    assert "agent_message_ambiguous_receiver" in world.tabs.err
    assert "ses_b" in world.tabs.err and "ses_open" in world.tabs.err
    assert sent_to(world.tabs) == []


def test_the_name_of_a_hidden_tab_does_not_stand_in_the_way_of_an_outward_name(world):
    world.put({"id": "ses_b", "title": "client B", "tier_tab": "tiers/B"},
              {"id": "ses_c", "title": "role-b", "tier_tab": "tiers/C"})
    world.install_guard({"role-b": str(world.folder["B"])})
    assert send(world.tabs, "role-b") == 0
    assert sent_to(world.tabs) == ["ses_b"]


def test_a_name_that_is_not_an_outward_name_is_left_to_the_backend(world):
    world.put({"id": "ses_open", "title": "Open", "tier_tab": "tiers/Open"})
    world.install_guard({"role-b": str(world.folder["B"])})
    assert send(world.tabs, "Open") == 0
    assert sent_to(world.tabs) == ["Open"]


def test_without_a_guard_that_knows_outward_names_a_name_is_left_to_the_backend(world):
    world.put({"id": "ses_b", "title": "client B", "tier_tab": "tiers/B"})
    assert send(world.tabs, "role-b") == 0
    assert sent_to(world.tabs) == ["role-b"]
    world.install_guard({}, exit_code=2)
    assert send(world.tabs, "role-b") == 0
    assert sent_to(world.tabs) == ["role-b"]
