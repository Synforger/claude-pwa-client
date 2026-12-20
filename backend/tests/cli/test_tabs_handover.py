"""Tests of the heading `tabs rollover` takes as a closed journal's handover (`cli/tabs.hands_over`): the current
`## 今の状態と次の 1 手`, also with `(= …)` after it, and the older `## 入れ替えの時点`, at the start of a line only; and the
entry of a tier's log.md (`cli/tabs.log_hands_over`): headed with today, holding both `- 回:` and `- 次の 1 手:`."""
from __future__ import annotations

import pytest

from backend.cli import tabs


@pytest.mark.parametrize("journal", [
    "# s\n\n## 今の状態と次の 1 手\n\n- 次: 配備\n",
    "# s\n\n## 今の状態と次の 1 手 (= 次の会話が最初に読む)\n\n- 次: 配備\n",
    "# s\n\n## 入れ替えの時点\n\n- 引き金: 50%\n",
])
def test_the_current_and_the_older_handover_headings_pass(journal):
    assert tabs.hands_over(journal)


@pytest.mark.parametrize("journal", ["# s\n\n## やった事\n\n- 直した\n", "本文に ## 今の状態と次の 1 手 と書いただけ\n"])
def test_a_journal_without_the_heading_at_the_start_of_a_line_does_not(journal):
    assert not tabs.hands_over(journal)


TODAY = "2026-12-20"


@pytest.mark.parametrize("log", [
    "# log\n\n## 2026-12-20 05:10\n\n- 回: 02\n- 次の 1 手: 配備\n",
    "## 2026-12-19 23:00\n\n- 回: 05\n- 次の 1 手: 前の日\n\n## 2026-12-20 05:10\n\n    - 回: 02\n    - 次の 1 手: 配備\n",
])
def test_a_tier_log_with_todays_entry_holding_its_turn_and_next_step_hands_over(log):
    assert tabs.log_hands_over(log, TODAY)


@pytest.mark.parametrize("log", [
    "## 2026-12-19 23:00\n\n- 回: 05\n- 次の 1 手: 前の日だけ\n",
    "## 2026-12-20 05:10\n\n- 回: 02\n- やった事: 次の 1 手が無い\n",
    "## 2026-12-20 05:10\n\n- 次の 1 手: 回が無い\n",
    "## 2026-12-20 05:10\n\n- 回: 02\n\n## 2026-12-19 23:00\n\n- 次の 1 手: 別の件の行\n",
    "本文に ## 2026-12-20 05:10 と書いただけ\n- 回: 02\n- 次の 1 手: x\n",
])
def test_a_tier_log_without_such_an_entry_does_not(log):
    assert not tabs.log_hands_over(log, TODAY)
