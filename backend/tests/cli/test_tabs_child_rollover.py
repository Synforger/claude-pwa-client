"""`tabs rollover` of a child: it waits for what the next conversation continues from, and for the journal to be committed."""
import os
import subprocess
import sys
from pathlib import Path

from backend.tests.cli.tabs_harness import backend, family, tabs  # noqa: F401 (= the fixtures)


# --- 起動し直し -------------------------------------------------------------------------

def test_a_child_rolls_over_only_after_writing_what_the_next_conversation_continues_from(family):
    note = family.note("ses_c", "# C\n\n- 状態: 作業中\n\n## 渡された仕事\n\nx\n\n## 引き継ぎ\n\n(まだ無し)\n")
    roll = lambda: family.run("rollover", "continue", PWA_SID="ses_c", AGENT_CHILD="1", PWA_NOTE=str(note))  # noqa: E731
    family.record.write_text("", encoding="utf-8")

    assert roll() == 1 and "タブのメモ" in family.err
    family.used("Edit", note)
    assert roll() == 1 and "が空です" in family.err
    assert not family.backend.called("POST", "/sessions/ses_c/rollover")

    note.write_text("# C\n\n- 状態: 作業中\n\n## 渡された仕事\n\nx\n\n## 引き継ぎ\n\n- test を 3 本足した所まで\n", encoding="utf-8")
    roll()
    [call] = family.backend.called("POST", "/sessions/ses_c/rollover")
    assert "tier=normal" in call["form"]["text"]


# claude の代わりの process: 道具の shell の形 (= Claude Code の shell の snapshot を読む) の子を 1 つ持つ
FAKE_CLAUDE = """
import subprocess, sys, time
shell = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)",
                          "/h/.claude/shell-snapshots/snapshot-zsh-1.sh", "eval 'bash r94-full.sh' < /dev/null"])
print(shell.pid, flush=True)
time.sleep(60)
"""


def test_a_conversation_whose_tools_still_run_commands_is_not_rolled_over(family):
    """会話が終わると Claude Code が道具の裏の命令を止めるので、 走っている間は頼まない。"""
    note = family.note("ses_c", "# C\n\n- 状態: 作業中\n\n## 渡された仕事\n\nx\n\n## 引き継ぎ\n\n- ここまで\n")
    family.record.write_text("", encoding="utf-8")
    family.used("Edit", note)
    claude = subprocess.Popen([sys.executable, "-c", FAKE_CLAUDE], stdout=subprocess.PIPE, text=True)
    try:
        shell = int(claude.stdout.readline())
        roll = lambda pid: family.run("rollover", "continue", PWA_SID="ses_c", AGENT_CHILD="1",  # noqa: E731
                                      PWA_NOTE=str(note), CLAUDE_PID=str(pid))
        assert roll(claude.pid) == 1
        assert not family.backend.called("POST", "/sessions/ses_c/rollover")
        assert "受け付けました" not in family.out
        assert f"pid {shell} (" in family.err and "bash r94-full.sh" in family.err
        assert "nohup <命令> > <log> 2>&1 &" in family.err and "KillShell" in family.err
        # 道具の shell を持たない claude (= 裏の命令が終わった) なら頼む
        roll(shell)
        assert family.backend.called("POST", "/sessions/ses_c/rollover"), family.err
    finally:
        subprocess.run(["pkill", "-P", str(claude.pid)], check=False)
        claude.kill()
        claude.wait()


def test_a_child_started_before_memos_moved_rolls_over_from_the_moved_memo(family):
    note = family.note("ses_c", "# C\n\n- 状態: 作業中\n\n## 渡された仕事\n\nx\n\n## 引き継ぎ\n\n- ここまで\n")
    stale = family.agent / "notes/ses_c.md"
    family.record.write_text("", encoding="utf-8")
    family.used("Edit", note)
    family.run("rollover", "continue", PWA_SID="ses_c", AGENT_CHILD="1", PWA_NOTE=str(stale))
    assert family.backend.called("POST", "/sessions/ses_c/rollover"), family.err


def git(folder: Path, *args: str) -> None:
    # この機械の git の設定 (= 全体の hook の入口) を読まない
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com",
           "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}
    subprocess.run(["git", "-C", str(folder), *args], check=True, capture_output=True, env=env)


def test_a_conversation_rolls_over_once_its_journal_is_written_and_committed(tabs):
    tabs.backend.answers.clear()
    # 繋がらない port の backend: 締めが済んだ時は、 頼みに行く所まで進んで接続で止まる
    run = lambda: tabs.run("rollover", "continue", "--tier", "normal", PWA_PORT="1")  # noqa: E731
    git(tabs.agent.parent, "init", "-q", "--bare", "remote.git")
    git(tabs.agent, "init", "-q", "-b", "master")
    git(tabs.agent, "remote", "add", "origin", str(tabs.agent.parent / "remote.git"))
    journals = tabs.agent / "journal/2026-01-01"
    journals.mkdir(parents=True)
    old, new = journals / "session-01.md", journals / "session-02.md"
    old.write_text("# 前の会話\n\n## 入れ替えの時点\n\n- 前の会話の物\n", encoding="utf-8")
    git(tabs.agent, "add", "-A")
    git(tabs.agent, "commit", "-qm", "init")
    tabs.record.write_text("", encoding="utf-8")

    assert run() == 1 and "まだ起動し直せません" in tabs.err and "journal も段の log.md もまだ書いていない" in tabs.err
    tabs.used("Read", old)
    assert run() == 1 and "journal も段の log.md もまだ書いていない" in tabs.err

    new.write_text("# この会話\n\n## やったこと\n", encoding="utf-8")
    tabs.used("Write", new)
    assert run() == 1 and "## 今の状態と次の 1 手" in tabs.err and "session-02.md" in tabs.err

    new.write_text(new.read_text(encoding="utf-8") + "\n## 入れ替えの時点\n\n- 引き金: 60%\n", encoding="utf-8")
    tabs.used("Edit", new)
    assert run() == 1 and "commit していません" in tabs.err

    git(tabs.agent, "add", str(new))
    git(tabs.agent, "commit", "-qm", "journal")
    # push していなくても、 commit 済みなら backend へ頼みに行く (= push は次の会話の締めが運ぶ)
    assert run() == 1 and "まだ起動し直せません" not in tabs.err and "起動し直せません" in tabs.err

    # 別のタブの書きかけには止められない
    (journals / "session-03.md").write_text("another tab is writing this\n", encoding="utf-8")
    assert run() == 1 and "まだ起動し直せません" not in tabs.err and "起動し直せません" in tabs.err


def test_a_journal_in_a_repo_without_a_remote_needs_only_the_commit(tabs):
    local = tabs.agent / "tiers/local-tier"
    (local / "journal/2026-01-01").mkdir(parents=True)
    git(local, "init", "-q", "-b", "master")
    journal = local / "journal/2026-01-01/session-01.md"
    journal.write_text("# この会話\n\n## 入れ替えの時点\n\n- 引き金: 60%\n", encoding="utf-8")
    tabs.record.write_text("", encoding="utf-8")
    tabs.used("Write", journal)
    run = lambda: tabs.run("rollover", "continue", "--tier", "normal", PWA_PORT="1")  # noqa: E731
    assert run() == 1 and "commit していません" in tabs.err
    git(local, "add", "-A")
    git(local, "commit", "-qm", "journal")
    assert run() == 1 and "まだ起動し直せません" not in tabs.err and "起動し直せません" in tabs.err
    git(local, "remote", "add", "origin", str(tabs.work / "remote.git"))
    assert run() == 1 and "まだ起動し直せません" not in tabs.err and "起動し直せません" in tabs.err


def test_a_conversation_rolls_over_once_its_tier_log_has_todays_entry_committed(tabs):
    """段の log.md の今日の 1 件 (`- 回:` と `- 次の 1 手:`) も、 journal と同じく引き継ぎに数える。"""
    from datetime import date
    tier = tabs.agent / "tiers/some-tier"
    (tier / "journal").mkdir(parents=True)
    git(tier, "init", "-q", "-b", "master")
    log = tier / "log.md"
    today = date.today().isoformat()
    log.write_text("# log\n\n## 2000-01-01 09:00\n\n- 回: 01\n- 次の 1 手: 古い日\n", encoding="utf-8")
    git(tier, "add", "-A")
    git(tier, "commit", "-qm", "init")
    tabs.record.write_text("", encoding="utf-8")
    tabs.used("Edit", log)
    run = lambda: tabs.run("rollover", "continue", "--tier", "normal", PWA_PORT="1")  # noqa: E731
    assert run() == 1 and "段の log.md に今日の" in tabs.err

    log.write_text(log.read_text(encoding="utf-8") + f"\n## {today} 05:10\n\n- 回: 02\n- 次の 1 手: 子の報告を受ける\n",
                   encoding="utf-8")
    assert run() == 1 and "commit していません" in tabs.err and "log.md" in tabs.err
    git(tier, "add", "-A")
    git(tier, "commit", "-qm", "log")
    assert run() == 1 and "まだ起動し直せません" not in tabs.err and "起動し直せません" in tabs.err


def test_a_task_log_is_not_a_tiers_log(tabs):
    """タスクの work/<id>/log.md (= 隣に journal/ が無い) は引き継ぎに数えない。"""
    from datetime import date
    work = tabs.agent / "work/12"
    work.mkdir(parents=True)
    log = work / "log.md"
    log.write_text(f"## {date.today().isoformat()} 05:10\n\n- 回: 02\n- 次の 1 手: x\n", encoding="utf-8")
    tabs.record.write_text("", encoding="utf-8")
    tabs.used("Write", log)
    assert tabs.run("rollover", "continue", "--tier", "normal", PWA_PORT="1") == 1 and "まだ起動し直せません" in tabs.err
