"""Tests of the heading `tabs rollover` takes as a closed journal's handover (`cli/tabs.hands_over`): the current
`## 今の状態と次の 1 手`, also with `(= …)` after it, and the older `## 入れ替えの時点`, at the start of a line only."""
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
