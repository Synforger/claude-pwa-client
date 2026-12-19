"""`tabs` opens a child tab, lists the children, reports, closes, sleeps and renames them."""
import importlib.util

import pytest

from backend.tests.cli.tabs_harness import TABS, backend, family, lines_by_tab, running_claude, tabs  # noqa: F401 (= the fixtures)


# --- 子のタブを立てる -------------------------------------------------------------------

def test_new_opens_a_child_and_keeps_the_task_in_its_note(tabs, tmp_path):
    task = tmp_path / "task.txt"
    task.write_text("parser を直して\n\n終わったら report done\n", encoding="utf-8")
    assert tabs.run("new", "SUB: parser", str(task)) == 0
    assert "立てました: ses_new (SUB: parser)" in tabs.out
    [call] = tabs.backend.called("POST", "/sessions/ses_parent/children")
    assert call["form"]["text"].startswith("<child-start>\ntier=normal\n</child-start>\n\nparser を直して")
    assert call["form"]["title"] == "SUB: parser"
    note = (tabs.agent / "pages/ses_new/memo.md").read_text(encoding="utf-8")
    assert "- 状態: 作業中" in note and "- 親のタブ: ses_parent" in note and "parser を直して" in note and "\n## 引き継ぎ" in note


def test_new_writes_the_model_and_the_effort_the_parent_chose(tabs, tmp_path):
    task = tmp_path / "task.txt"
    task.write_text("read the design\n", encoding="utf-8")
    assert tabs.run("new", "SUB: reader", str(task), "--model", "haiku", "--effort", "low") == 0
    [call] = tabs.backend.called("POST", "/sessions/ses_parent/children")
    assert call["form"]["text"].startswith("<child-start>\ntier=normal\nmodel=haiku\neffort=low\n</child-start>\n\nread the design")


def test_new_sends_the_named_account_with_the_request(tabs, tmp_path):
    task = tmp_path / "task.txt"
    task.write_text("use the tool\n", encoding="utf-8")
    assert tabs.run("new", "SUB: tool", str(task), "--account", "work") == 0
    [named] = tabs.backend.called("POST", "/sessions/ses_parent/children")
    assert named["form"]["account"] == "work" and "account" not in named["form"]["text"].split("</child-start>")[0]
    assert tabs.run("new", "SUB: plain", str(task)) == 0
    [plain] = tabs.backend.called("POST", "/sessions/ses_parent/children")
    assert "account" not in plain["form"] and "口座=" in tabs.out


def test_new_refuses_a_value_that_could_break_the_block(tabs, tmp_path):
    task = tmp_path / "task.txt"
    task.write_text("x\n", encoding="utf-8")
    assert tabs.run("new", "SUB", str(task), "--model", "a b") == 1
    assert "--model" in tabs.err and tabs.backend.called("POST", "/sessions/ses_parent/children") == []


def test_a_child_does_not_open_a_child(tabs, tmp_path):
    task = tmp_path / "task.txt"
    task.write_text("x", encoding="utf-8")
    assert tabs.run("new", "x", str(task), AGENT_CHILD="1") == 1
    assert "子のタブからは" in tabs.err and tabs.backend.calls == []


def test_a_refused_new_says_why_and_leaves_no_note(tabs, tmp_path):
    task = tmp_path / "task.txt"
    task.write_text("x", encoding="utf-8")
    tabs.backend.answers["children"] = 409
    assert tabs.run("new", "x", str(task)) == 1
    assert "child_session_limit" in tabs.err and not (tabs.agent / "pages/ses_new/memo.md").exists()


# --- 子の一覧・報告・閉じる -------------------------------------------------------------

def test_children_counts_only_my_children_by_state(family):
    running_claude(family, "ses_a", "idle")
    assert family.run("children", "--summary") == 0
    assert "children: 2 (作業中 1 / 完了 1 / 詰まり 0 / 静か 1)" in family.out
    family.run("children")
    assert "ses_a  作業中" in family.out and "ses_b  完了" in family.out and "ses_other" not in family.out


def test_the_claude_column_says_answering_waiting_asleep_or_no_claude(family):
    family.backend.tabs.insert(3, {"id": "ses_c", "title": "C", "child": True, "parent_id": "ses_parent"})
    family.backend.tabs.insert(4, {"id": "ses_d", "title": "D", "child": True, "parent_id": "ses_parent", "asleep": True})
    for tab in ("ses_c", "ses_d"):
        family.note(tab, f"# {tab}\n\n- 状態: 作業中\n")
    running_claude(family, "ses_a", "busy", 1)
    running_claude(family, "ses_c", "idle", 2)
    lines = lines_by_tab(family)
    assert lines["ses_a"].split("  ")[2] == "作業中"
    assert lines["ses_c"].split("  ")[2] == "入力待ち"
    assert lines["ses_d"].split("  ")[2] == "眠り"
    assert lines["ses_b"].split("  ")[2] == "Claude なし"


def test_a_working_child_whose_claude_waits_is_marked_as_stopped_without_a_report(family):
    running_claude(family, "ses_a", "idle")
    lines = lines_by_tab(family)
    assert "入力待ち" in lines["ses_a"] and "← 報告なしで止まっている" in lines["ses_a"]
    assert "静か" not in family.out


def test_a_child_waiting_for_its_background_command_is_not_marked_as_stopped(family):
    """Claude Code wakes a child itself when a command it started in the background ends: such a child holds work."""
    running_claude(family, "ses_a", "idle")
    family.backend.holds["ses_a"] = ["processes_running"]
    lines = lines_by_tab(family)
    assert lines["ses_a"].split("  ")[2] == "裏の仕事待ち" and "報告なしで" not in lines["ses_a"]
    family.run("children", "--summary")
    assert "静か 0" in family.out


def test_the_judgement_saying_a_turn_is_open_reads_as_answering(family):
    running_claude(family, "ses_a", "idle")
    family.backend.holds["ses_a"] = ["turn_open"]
    assert lines_by_tab(family)["ses_a"].split("  ")[2] == "作業中"


def test_without_the_backends_judgement_a_quiet_claude_is_not_called_stopped(family):
    running_claude(family, "ses_a", "idle")
    family.backend.answers["holds"] = 500
    lines = lines_by_tab(family)
    assert lines["ses_a"].split("  ")[2] == "裏の仕事待ち" and "報告なしで" not in lines["ses_a"]


def test_only_a_waiting_claude_of_a_working_memo_is_marked(family):
    """Asleep, no claude, answering, and a child that has reported are not stopped without a report."""
    family.backend.tabs[1]["asleep"] = True
    assert "報告なしで" not in lines_by_tab(family)["ses_a"]                  # asleep, memo working
    family.backend.tabs[1]["asleep"] = False
    assert "報告なしで" not in lines_by_tab(family)["ses_a"]                  # no claude, memo working
    running_claude(family, "ses_a", "busy")
    assert "報告なしで" not in lines_by_tab(family)["ses_a"]                  # answering
    running_claude(family, "ses_b", "idle", 2)
    assert "報告なしで" not in lines_by_tab(family)["ses_b"]                  # waiting, but its memo says done


def test_a_working_child_with_claude_answering_is_not_counted_as_quiet(family):
    running_claude(family, "ses_a", "busy")
    family.run("children", "--summary")
    assert "children: 2 (作業中 1 / 完了 1 / 詰まり 0 / 静か 0)" in family.out


def test_a_working_child_without_claude_is_not_counted_as_quiet(family):
    family.run("children", "--summary")
    assert "children: 2 (作業中 1 / 完了 1 / 詰まり 0 / 静か 0)" in family.out


def test_outside_a_pwa_tab_children_says_unknown(family):
    assert family.run("children", "--summary", PWA_SID="") == 0
    assert "children: UNKNOWN" in family.out


def test_report_is_only_for_children_and_changes_the_note_only_when_it_arrives(family, tmp_path):
    result = tmp_path / "result.txt"
    result.write_text("直しました。 branch は feature/parser\n", encoding="utf-8")
    note = family.agent / "pages/ses_a/memo.md"
    assert family.run("report", "done", str(result)) == 1 and "子のタブ" in family.err

    family.backend.answers["send"] = 403
    assert family.run("report", "done", str(result), PWA_SID="ses_a", AGENT_CHILD="1", PWA_NOTE=str(note)) == 1
    assert "- 状態: 作業中" in note.read_text(encoding="utf-8")

    family.backend.answers.clear()
    assert family.run("report", "done", str(result), PWA_SID="ses_a", AGENT_CHILD="1", PWA_NOTE=str(note)) == 0
    [call] = family.backend.called("POST", "/agent-messages")
    assert call["form"]["to"] == "ses_parent" and call["form"]["from"] == "ses_a"
    assert "(完了)" in call["form"]["text"] and "feature/parser" in call["form"]["text"]
    assert "- 状態: 完了" in note.read_text(encoding="utf-8")


def test_a_report_marks_the_memo_before_it_is_sent_so_the_parent_s_next_work_is_not_overwritten(family, tmp_path):
    result = tmp_path / "result.txt"
    result.write_text("done\n", encoding="utf-8")
    note = family.agent / "pages/ses_a/memo.md"
    seen: list[str] = []

    def parent_answers_at_once() -> None:
        seen.append(note.read_text(encoding="utf-8"))
        note.write_text(seen[0].replace("- 状態: 完了", "- 状態: 作業中"), encoding="utf-8")    # what the backend does
    family.backend.on_send = parent_answers_at_once
    assert family.run("report", "done", str(result), PWA_SID="ses_a", AGENT_CHILD="1", PWA_NOTE=str(note)) == 0
    assert "- 状態: 完了" in seen[0]
    assert "- 状態: 作業中" in note.read_text(encoding="utf-8")


def test_a_report_that_was_not_sent_puts_the_state_back_unless_it_was_set_meanwhile(family, tmp_path):
    result = tmp_path / "result.txt"
    result.write_text("done\n", encoding="utf-8")
    note = family.agent / "pages/ses_a/memo.md"
    before = note.read_text(encoding="utf-8")
    family.backend.answers["send"] = 403
    assert family.run("report", "stuck", str(result), PWA_SID="ses_a", AGENT_CHILD="1", PWA_NOTE=str(note)) == 1
    assert note.read_text(encoding="utf-8") == before

    # a state set by someone else meanwhile is left alone
    family.backend.on_send = lambda: note.write_text(before + "\n- 追記\n", encoding="utf-8")
    assert family.run("report", "stuck", str(result), PWA_SID="ses_a", AGENT_CHILD="1", PWA_NOTE=str(note)) == 1
    assert note.read_text(encoding="utf-8") == before + "\n- 追記\n"

    # a line added to the memo meanwhile is kept when the state is put back
    note.write_text(before, encoding="utf-8")
    family.backend.on_send = lambda: note.write_text(note.read_text(encoding="utf-8") + "\n- 追記\n", encoding="utf-8")
    assert family.run("report", "stuck", str(result), PWA_SID="ses_a", AGENT_CHILD="1", PWA_NOTE=str(note)) == 1
    assert note.read_text(encoding="utf-8") == before + "\n- 追記\n"


def test_a_child_started_before_memos_moved_reports_into_the_memo_children_reads(family, tmp_path):
    """A child started with the old `PWA_NOTE` (whose memo has since moved to `pages/`) still marks the memo that
    `children` and `close` read."""
    result = tmp_path / "result.txt"
    result.write_text("done\n", encoding="utf-8")
    stale = family.agent / "notes/ses_a.md"
    assert family.run("report", "done", str(result), PWA_SID="ses_a", AGENT_CHILD="1", PWA_NOTE=str(stale)) == 0
    assert "- 状態: 完了" in (family.agent / "pages/ses_a/memo.md").read_text(encoding="utf-8")
    assert not stale.exists()
    family.run("children")
    assert "完了" in family.out


def test_close_closes_only_my_finished_children_unless_forced(family):
    assert family.run("close", "ses_other") == 1 and "このタブが立てた子ではありません" in family.err
    assert family.backend.called("DELETE", "/sessions/ses_other") == []
    assert family.run("close", "ses_a") == 1 and "まだ作業中" in family.err
    assert family.backend.called("DELETE", "/sessions/ses_a") == []
    assert family.run("close", "ses_b") == 0
    # the backend clears the memo when it closes a child (= `terminal/child_folder.py`); the command only asks it to
    assert family.backend.called("DELETE", "/sessions/ses_b")
    assert family.run("close", "ses_a", "--force") == 0 and family.backend.called("DELETE", "/sessions/ses_a")


def test_a_deck_fork_mark_is_split_as_the_backend_splits_it():
    from backend.deck.doors import fork_patrol, refusal
    from backend.deck.vocabulary import CLOSED_STATES
    spec = importlib.util.spec_from_file_location("tabs_cli", TABS)
    tabs_cli = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tabs_cli)
    for mark in ("personal:116", "a:b:7", "personal:", ":7", "personal", "personal:x", "book:3"):
        assert tabs_cli.split_fork_mark(mark) == fork_patrol.split_fork_mark(mark), mark
    assert set(tabs_cli.CLOSED_ROW_STATES) == {state.value for state in CLOSED_STATES}
    assert tabs_cli.ROW_GONE_CODE == refusal._NOT_FOUND["not_found"]


@pytest.fixture
def forks(family):
    """Forks of this tab, each holding one row of the book `personal`: 11 done, 12 cancelled, 13 doing, 14 gone from the book.
    `ses_fork` has no mark (= not made by Deck); `ses_other_fork` is another tab's."""
    family.backend.tabs += [
        {"id": f"ses_fork_{row}", "title": "fork", "child": False, "parent_id": "ses_parent", "deck_fork": f"personal:{row}"}
        for row in (11, 12, 13, 14)]
    family.backend.tabs.append({"id": "ses_other_fork", "title": "fork", "child": False, "parent_id": "ses_someone",
                                "deck_fork": "personal:11"})
    family.backend.tabs.append({"id": "ses_fork", "title": "fork", "child": False, "parent_id": "ses_parent"})
    family.backend.deck_rows = {("personal", 11): "done", ("personal", 12): "cancelled", ("personal", 13): "doing"}
    return family


def test_close_closes_a_deck_fork_whose_row_is_closed_or_gone(forks):
    for fork in ("ses_fork_11", "ses_fork_12", "ses_fork_14"):
        assert forks.run("close", fork) == 0 and forks.backend.called("DELETE", f"/sessions/{fork}"), fork
    assert forks.run("close", "ses_fork_11") == 0 and "(fork: 行 personal#11 done)" in forks.out


def test_close_refuses_a_deck_fork_whose_row_is_open_unless_forced(forks):
    assert forks.run("close", "ses_fork_13") == 1
    assert "personal#13" in forks.err and "答えを受け取ってから閉じるか、 --force" in forks.err
    assert forks.backend.called("DELETE", "/sessions/ses_fork_13") == []
    assert forks.run("close", "ses_fork_13", "--force") == 0 and forks.backend.called("DELETE", "/sessions/ses_fork_13")


def test_close_keeps_a_deck_fork_whose_row_cannot_be_read_unless_forced(forks):
    forks.backend.answers["deck"] = 403
    assert forks.run("close", "ses_fork_11") == 1 and "personal#11" in forks.err and "--force" in forks.err
    assert forks.backend.called("DELETE", "/sessions/ses_fork_11") == []
    assert forks.run("close", "ses_fork_11", "--force") == 0 and forks.backend.called("DELETE", "/sessions/ses_fork_11")


def test_close_refuses_the_fork_of_another_tab_and_a_tab_that_is_neither_a_child_nor_a_deck_fork(forks):
    for tab in ("ses_other_fork", "ses_fork"):
        assert forks.run("close", tab, "--force") == 1 and "このタブが立てた子ではありません" in forks.err, tab
        assert forks.backend.called("DELETE", f"/sessions/{tab}") == []


def test_close_still_holds_a_working_child_when_the_tab_also_has_forks(forks):
    assert forks.run("close", "ses_a") == 1 and "まだ作業中" in forks.err
    assert forks.run("close", "ses_b") == 0 and "(完了)" in forks.out


def test_sleep_puts_only_my_own_children_to_sleep(family):
    assert family.run("sleep", "ses_other") == 1 and "このタブが立てた子ではありません" in family.err
    assert not [c for c in family.backend.calls if c["path"].endswith("/sleep")]
    assert family.run("sleep", "ses_b") == 0 and "眠らせました: ses_b" in family.out
    assert family.backend.called("POST", "/sessions/ses_parent/children/ses_b/sleep")


def test_sleep_names_why_a_child_was_left_awake(family):
    family.backend.answers["sleep"] = 409
    assert family.run("sleep", "ses_b") == 1
    assert "ses_b を眠らせられません: 声の通話の最中です / 起こす予約があります" in family.err


def test_rename_asks_the_parents_own_door(family):
    assert family.run("rename", "ses_b", "Index the people") == 0 and "renamed: ses_b  Index the people" in family.out
    assert family.backend.called("POST", "/sessions/ses_parent/children/ses_b/title")


def test_a_refused_rename_says_why(family):
    family.backend.answers["title"] = 404
    assert family.run("rename", "ses_other", "mine") == 1 and "child_session_not_a_child" in family.err


def test_children_shows_a_sleeping_child_as_asleep(family):
    family.backend.tabs[2]["asleep"] = True
    family.run("children")
    lines = {line.split()[0]: line for line in family.out.splitlines()}
    assert "眠り" in lines["ses_b"] and "Claude なし" in lines["ses_a"]
