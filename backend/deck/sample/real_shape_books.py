"""The sample notebooks in the shape of a real one, for the screens' checks (`open_real_shape`). `sample_deck.py` has every kind of row
once; a real notebook is different: every working row sits under the standing project of the tab that works on it, the names of the
tiers are long and three levels deep, the operator has many questions open (some answered, some that only a human answers), a
stock-taking left a provisional goal and project, rows depend on each other across tabs, and some are overdue. Those are the shapes
that overflowed, hid a question or ordered a provisional row first, and the one-of-each sample never showed them. The names are made up.
Built through the same mouths as real writes. The dates are around `SAMPLE_TODAY`. Used by the tests and the e2e helpers.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path

from backend.deck.item import Item
from backend.deck.sample.sample_deck import OPERATOR_WRITER, SAMPLE_TODAY
from backend.deck.sample.ticking_clock import TickingClock
from backend.deck.service import item_service, label_service, link_service, read_service
from backend.deck.sample import legacy_standing
from backend.deck.store.deck_database import MEMORY_PATH, DeckDatabase
from backend.deck.vocabulary import OPERATOR, Level, LinkKind, State, WriterKind
from backend.deck.writer import Writer

PERSONAL_AGENT = "agent_a"
WORK_AGENT = "agent_b"
# (tier path, short name) of the tabs of each notebook. The names are long and in Japanese on purpose: they are what overflowed.
PERSONAL_TIERS = (
    ("tiers/Core", "Core"),
    ("tiers/Core/tiers/ボードの見た目", "Core/ボードの見た目"),
    ("tiers/Core/tiers/配備と署名", "Core/配備と署名"),
    ("tiers/Guard", "Guard"),
    ("tiers/Core/tiers/配備と署名/tiers/実機の確かめと入れ直しの長い名前の段", "Core/配備と署名/実機の確かめと入れ直しの長い名前の段"),
    ("tiers/スライド", "スライド"),
    ("tiers/資料作りの道具と見本とテンプレートの置き場", "資料作りの道具と見本とテンプレートの置き場"),
    ("normal", "normal"),
)
WORK_TIERS = (
    ("tiers/チーム", "チーム"),
    ("tiers/チーム/tiers/まとめ", "チーム/まとめ"),
    ("tiers/チーム/tiers/単発の仕事を受ける段", "チーム/単発の仕事を受ける段"),
)
TASKS_PER_TAB = 5
# The due days of a tab's tasks: the first is overdue (two days ago), the rest follow every four days.
OVERDUE_FIRST_DAY = -6
DAYS_BETWEEN_DUES = 4
QUESTIONS_PER_TAB = 3
SUBTASKS_PER_TASK = 3
# The tasks of a tab that have subtasks, that are taken up, that wait, and that carry a label (by their number among the tab's tasks).
TASKS_WITH_SUBTASKS = (1, 3)
TASK_TAKEN_UP = 1
TASK_WAITING = 2
# How many days from the day the notebook is made the waiting task is looked at next.
NEXT_CHECK_DAYS_AHEAD = 3
TASK_LABELLED = 3
PROVISIONAL_TASKS = 3
# Of the dependency chain over the tasks: how many tasks it ties (each to the one before).
CHAIN_LENGTH = 6


@dataclass(frozen=True, slots=True)
class RealShapeRows:
    """What a real-shape notebook holds that a check names: the standing goal, the standing project and waiting task of each tab (by its short
    name), the questions of the operator, and, when the notebook has them, the provisional goal and project of a stock-taking."""

    standing_goal: int
    standing_projects: dict[str, int]
    standing_waiting_tasks: dict[str, int]
    questions: tuple[int, ...]
    provisional_goal: int | None
    provisional_project: int | None


def open_real_shape(path: Path | str = MEMORY_PATH, *, personal: bool = True) -> tuple[DeckDatabase, RealShapeRows]:
    """Open a new file at `path` (in memory by default) and fill it with the personal notebook (`personal`) or the work one.
    → the file and the ids."""
    database = DeckDatabase.open(path, clock=TickingClock())
    return database, build_personal_book(database) if personal else build_work_book(database)


def build_personal_book(database: DeckDatabase) -> RealShapeRows:
    """Fill an empty file with the personal notebook: eight tabs, a goal with a project the operator made, and the provisional goal and
    project of a stock-taking with provisional tasks under them. → the ids."""
    return _build(database, PERSONAL_AGENT, PERSONAL_TIERS, with_goals=True)


def build_work_book(database: DeckDatabase) -> RealShapeRows:
    """Fill an empty file with the work notebook: three tabs, and nothing above their standing rows. → the ids."""
    return _build(database, WORK_AGENT, WORK_TIERS, with_goals=False)


def _day(offset: int) -> str:
    return (SAMPLE_TODAY + timedelta(days=offset)).isoformat()


def _tab(tier: str) -> Writer:
    return Writer(WriterKind.TAB, "tab-" + tier.rsplit("/", 1)[-1], tier=tier)


def _make(database: DeckDatabase, writer: Writer, **fields: object) -> int:
    return item_service.create_item(database, writer, Item(**fields)).id or 0  # type: ignore[arg-type]


def _build(database: DeckDatabase, agent: str, tiers: tuple[tuple[str, str], ...], *, with_goals: bool) -> RealShapeRows:
    projects: dict[str, int] = {}
    waiting_tasks: dict[str, int] = {}
    questions: list[int] = []
    standing_goal = 0
    task_count = 0
    for path, short in tiers:
        tier = f"{agent}:{path}"
        writer = _tab(tier)
        standing = legacy_standing.ensure_standing_rows(database, writer, tab_name=f"{agent} {short}", tier_id=tier)
        standing_goal = standing.goal_id
        projects[short], waiting_tasks[short] = standing.project_id, standing.waiting_task_id
        task_count = _make_tasks(database, writer, standing.project_id, short, task_count)
        questions += _make_questions(database, writer, agent, short)
    _tie_tasks(database, _tab(f"{agent}:{tiers[0][0]}"))
    stock = _make_stock_taking(database, agent, tiers) if with_goals else (None, None)
    return RealShapeRows(standing_goal, projects, waiting_tasks, tuple(questions), *stock)


def _make_tasks(database: DeckDatabase, writer: Writer, project: int, short: str, task_count: int) -> int:
    """The working tasks of a tab under its standing project, in several states, some overdue, some with subtasks. → the count so far."""
    name = short.rsplit("/", 1)[-1]
    tier = writer.tier
    for number in range(1, TASKS_PER_TAB + 1):
        task_count += 1
        due = _day(OVERDUE_FIRST_DAY + number * DAYS_BETWEEN_DUES)
        task = _make(database, writer, level=Level.TASK, parent_id=project, assignee=tier, due=due,
                     title=f"{name}の用事 {number}: 長い題の例として画面の幅を試す作業 {task_count}",
                     done_condition="確認の記録が残っている", estimate_hours=2.0, estimate_head_pct=0.04, estimate_children_pct=0.1)
        if number == TASK_TAKEN_UP:
            item_service.start_item(database, writer, task, f"session-{task_count}")
        if number == TASK_WAITING:
            item_service.update_item(database, writer, task, {"next_check": _day(NEXT_CHECK_DAYS_AHEAD)})
            item_service.move_state(database, writer, task, State.WAITING)
            item_service.update_item(database, writer, task, {"wait_condition": "相手の返事が来たら"})
        if number in TASKS_WITH_SUBTASKS:
            for step in range(1, SUBTASKS_PER_TASK + 1):
                _make(database, writer, level=Level.SUBTASK, parent_id=task, assignee=tier, start_planned=due, due=due,
                      title=f"依頼 {step}: 手順の細かい 1 つ ({name})", done_condition="手順が済んでいる")
        if number == TASK_LABELLED:
            label_service.add_to_list(database, writer, "backend", "work on the backend")
            label_service.add_label(database, writer, task, "backend")
    return task_count


def _make_questions(database: DeckDatabase, writer: Writer, agent: str, short: str) -> list[int]:
    """The questions a tab put to the operator, under its waiting task: the first answered, the last one only a human answers."""
    name = short.rsplit("/", 1)[-1]
    made: list[int] = []
    for number in range(1, QUESTIONS_PER_TAB + 1):
        question = Item(title=f"{name}: 方針の選択 {number} をどうしますか", counterpart_tab=writer.id, needs_human=number == QUESTIONS_PER_TAB,
                        due=_day(number), conclusion=f"案 {number} で進めてよいか", recommendation="案 A",
                        candidates=("案 A", "案 B", "どちらでもない"), done_condition="答えが書かれている")
        row = legacy_standing.add_decision_without_parent(database, writer, tab_name=f"{agent} {short}", tier_id=writer.tier or "", item=question)
        if number == 1:
            item_service.answer_item(database, OPERATOR_WRITER, row.id or 0, "案 A")
        made.append(row.id or 0)
    return made


def _tie_tasks(database: DeckDatabase, writer: Writer) -> None:
    """A chain of dependencies over the first working tasks, each on the one before, across tabs."""
    ids = [item.id or 0 for item in read_service.list_items(database) if item.level is Level.TASK and item.permanent_key is None]
    for later, earlier in zip(ids[1:CHAIN_LENGTH], ids[:CHAIN_LENGTH - 1]):
        link_service.add_link(database, writer, later, LinkKind.DEPENDS, earlier)


def _make_stock_taking(database: DeckDatabase, agent: str, tiers: tuple[tuple[str, str], ...]) -> tuple[int, int]:
    """A goal with a project the operator made, and the provisional goal and project of a stock-taking (with provisional tasks, none
    confirmed). → the provisional goal and project."""
    first, second = f"{agent}:{tiers[0][0]}", f"{agent}:{tiers[1][0]}"
    goal = _make(database, OPERATOR_WRITER, level=Level.GOAL, title="器を公開の製品にする", owner=OPERATOR, deadline=_day(60), deadline_with="自分",
                 due=_day(45), done_condition="器が公開され使われている")
    project = _make(database, OPERATOR_WRITER, level=Level.PROJECT, parent_id=goal, title="計画と配備", owner=first, deliverable="計画書",
                    done_condition="配備済", purpose="公開", origin="https://example.test/talks/plan", start_planned=_day(0), due=_day(30))
    _make(database, _tab(first), level=Level.TASK, parent_id=project, title="器の README を書く", assignee=first,
          done_condition="README が在る", start_planned=_day(1), due=_day(5), estimate_hours=3.0, estimate_head_pct=0.04, estimate_children_pct=0.07)
    proposer = _tab(second)
    provisional_goal = _make(database, proposer, level=Level.GOAL, title="Deck で目標から依頼まで 1 か所で回す", owner=second, done_condition="目標から依頼までが Deck で回っている",
                             due=_day(50), state=State.PROVISIONAL)
    provisional_project = _make(database, proposer, level=Level.PROJECT, parent_id=provisional_goal, title="Deck を作る", owner=second,
                                deliverable="Deck の画面と口", done_condition="Deck が使える", purpose="仕事の置き場を 1 か所にする", origin="https://example.test/talks/deck",
                                start_planned=_day(1), due=_day(40), state=State.PROVISIONAL)
    for number in range(PROVISIONAL_TASKS):
        _make(database, proposer, level=Level.TASK, parent_id=provisional_project, title=f"仮のタスク {number}", assignee=second,
              done_condition="動いている", start_planned=_day(2), due=_day(10), state=State.PROVISIONAL)
    return provisional_goal, provisional_project
