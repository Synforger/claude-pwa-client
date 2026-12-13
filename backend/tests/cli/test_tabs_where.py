"""`tabs` finds the agent folder and the marks' place from the options, the variables and the root, and its shim hands over to the script."""
import json
import os
import subprocess
import sys
from pathlib import Path

from backend.tests.cli.tabs_harness import LAUNCHER, REPO_ROOT, SHIM, backend, tabs  # noqa: F401 (= the fixtures)


# --- エージェントの folder の場所 -------------------------------------------------------

def where(env: dict[str, str], *argv: str, cwd: Path = REPO_ROOT) -> subprocess.CompletedProcess:
    """新しい process で、 tabs が決めたエージェントの folder と印の置き場を JSON で出させる (= 器の根と HOME は import の時に読まれる)。"""
    script = ("import json, sys; from backend.cli import tabs; tabs.main(sys.argv[1:]); "
              "print(json.dumps({'agent': str(tabs.agent_dir()), 'marks': str(tabs.MARKS)}))")
    return subprocess.run([sys.executable, "-c", script, *argv], cwd=cwd, capture_output=True, text=True, timeout=60,
                          env={"PATH": os.environ["PATH"], "PYTHONPATH": str(REPO_ROOT), "PYTHONDONTWRITEBYTECODE": "1", **env})


def placed(done: subprocess.CompletedProcess) -> dict[str, str]:
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.strip().splitlines()[-1])


def add_launcher(root: Path, name: str) -> Path:
    """器の根の `agents/<name>/` に、 起動 script を持つエージェントの folder を作る。"""
    folder = root / "agents" / name
    (folder / ".tooling/lib").mkdir(parents=True)
    (folder / ".tooling/lib/claude-launch.py").write_text(LAUNCHER, encoding="utf-8")
    return folder


def test_without_a_root_the_marks_keep_their_old_place_and_the_agent_must_be_named(tmp_path):
    done = where({"HOME": str(tmp_path)})
    assert done.returncode == 1 and "エージェントの folder が分かりません" in done.stderr
    done = where({"HOME": str(tmp_path)}, "--agent-dir", str(tmp_path / "agent"), "nothing")
    assert placed(done) == {"agent": str(tmp_path / "agent"), "marks": str(tmp_path / ".cache/area-guard")}


def test_a_root_gives_the_only_agent_and_the_marks_place(tmp_path):
    root = tmp_path / "platform"
    agent = add_launcher(root, "main")
    done = where({"HOME": str(tmp_path), "AGENT_PLATFORM_ROOT": str(root)})
    assert placed(done) == {"agent": str(agent), "marks": str(root / "state/guard/marks")}


def test_a_root_with_several_agents_asks_for_one_outside_them(tmp_path):
    root = tmp_path / "platform"
    add_launcher(root, "one")
    add_launcher(root, "two")
    done = where({"HOME": str(tmp_path), "AGENT_PLATFORM_ROOT": str(root)})
    assert done.returncode == 1 and "2個あります" in done.stderr and "--agent-dir" in done.stderr
    (root / "agents/three").mkdir()
    done = where({"HOME": str(tmp_path), "AGENT_PLATFORM_ROOT": str(root)}, "nothing", cwd=root / "agents/three")
    assert done.returncode == 1 and "2個あります" in done.stderr


def test_a_root_with_several_agents_gives_the_one_the_tab_works_in(tmp_path):
    root = tmp_path / "platform"
    add_launcher(root, "one")
    two = add_launcher(root, "two")
    env = {"HOME": str(tmp_path), "AGENT_PLATFORM_ROOT": str(root)}
    assert placed(where(env, "nothing", cwd=two))["agent"] == str(two)
    tier = two / "tiers/P/tiers/S"
    tier.mkdir(parents=True)
    assert placed(where(env, "nothing", cwd=tier))["agent"] == str(two)


def test_a_root_with_several_agents_finds_the_tab_s_one_through_a_link(tmp_path):
    root = tmp_path / "platform"
    add_launcher(root, "one")
    two = add_launcher(root, "two")
    link = tmp_path / "linked-platform"
    link.symlink_to(root)
    done = where({"HOME": str(tmp_path), "AGENT_PLATFORM_ROOT": str(link)}, "nothing", cwd=two)
    assert placed(done)["agent"] == str(link / "agents/two")


def test_the_agent_comes_from_the_strongest_of_the_option_the_variable_and_the_root(tmp_path):
    root = tmp_path / "platform"
    add_launcher(root, "main")
    env = {"HOME": str(tmp_path), "AGENT_PLATFORM_ROOT": str(root),
           "AGENT_ROOT": str(tmp_path / "from-variable"), "AREA_GUARD_STATE": str(tmp_path / "marks")}
    assert placed(where(env))["agent"] == str(tmp_path / "from-variable")
    assert placed(where(env, "--agent-dir", str(tmp_path / "from-option"), "nothing"))["agent"] == str(tmp_path / "from-option")
    assert placed(where(env))["marks"] == str(tmp_path / "marks")


def test_a_missing_launcher_is_named_with_the_places_to_pass_it(tabs):
    assert tabs.run("new", "x", str(tabs.work / "none"), AGENT_ROOT=str(tabs.work / "nowhere")) != 0
    assert "エージェントの起動 script が見つかりません" in tabs.err and "--agent-dir" in tabs.err


def test_the_shim_hands_everything_to_the_script(tabs):
    done = subprocess.run([str(SHIM), "--agent-dir", str(tabs.agent), "children", "--summary"], capture_output=True, text=True,
                          timeout=60, env=tabs.env(PWA_SID=""))
    assert done.returncode == 0 and "children: UNKNOWN" in done.stdout


def test_the_shim_through_a_link_still_finds_the_script(tabs, tmp_path):
    link = tmp_path / "tabs"
    link.symlink_to(SHIM)
    done = subprocess.run([str(link)], capture_output=True, text=True, timeout=60, env=tabs.env())
    assert done.returncode == 2 and "tabs [--agent-dir" in done.stderr
