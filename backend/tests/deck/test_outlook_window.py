"""What a 7-day window of an account holds: the leaves due in it, by the account of the tier that holds them, with the head's
dollars and the hours going to the head account and the children's dollars to the child account."""
from __future__ import annotations

from datetime import date

from backend.deck.doors.outlook import read_outlook
from backend.deck.item import Item
from backend.deck.rules.outlook_window import Window, figures_by_account
from backend.deck.rules.totals import Amounts
from backend.deck.vocabulary import Level, State
from backend.tests.deck.builders import goal, project, task

WINDOWS = {"personal": Window(date(2026, 12, 5), date(2026, 12, 12)), "work": Window(date(2026, 12, 7), date(2026, 12, 14))}


def accounts_of(tier: str) -> tuple[str | None, str | None]:
    return {"alpha": ("personal", "personal"), "beta": ("work", "personal")}.get(tier, (None, None))


def tree(*leaves: Item) -> list[Item]:
    return [goal().with_changes(id=1), project().with_changes(id=2, owner="alpha"),
            *(leaf.with_changes(id=3 + number, parent_id=2) for number, leaf in enumerate(leaves))]


def test_a_leaf_is_counted_in_the_window_its_due_falls_in_for_the_account_of_its_holder() -> None:
    items = tree(task(due="2026-12-08", estimate_head_usd=2.0, estimate_children_usd=5.0, estimate_hours=3.0))
    found = figures_by_account(items, WINDOWS, accounts_of)
    assert found["personal"].planned == Amounts(2.0, 5.0, 3.0) and found["personal"].rows == 1
    assert found["work"].rows == 0


def test_the_head_goes_to_the_head_account_and_the_children_to_the_child_account() -> None:
    items = tree(task(assignee="beta", due="2026-12-08", estimate_head_usd=2.0, estimate_children_usd=5.0, estimate_hours=3.0))
    found = figures_by_account(items, WINDOWS, accounts_of)
    assert found["work"].planned == Amounts(2.0, 0.0, 3.0)
    assert found["personal"].planned == Amounts(0.0, 5.0, 0.0)


def test_a_window_is_half_open_so_the_day_it_resets_belongs_to_the_next_one() -> None:
    items = tree(task(due="2026-12-12", estimate_hours=1.0), task(due="2026-12-05", estimate_hours=2.0), task(due="2026-12-04", estimate_hours=4.0))
    assert figures_by_account(items, WINDOWS, accounts_of)["personal"].planned.hours == 2.0


def test_a_leaf_with_no_due_takes_the_due_of_the_row_above_and_a_row_with_subtasks_counts_as_them() -> None:
    parent = task(due="2026-12-08", estimate_hours=10.0)
    items = [*tree(parent), Item(id=10, level=Level.SUBTASK, parent_id=3, title="a", assignee="alpha", estimate_hours=1.0),
             Item(id=11, level=Level.SUBTASK, parent_id=3, title="b", assignee="alpha", estimate_hours=2.0)]
    found = figures_by_account(items, WINDOWS, accounts_of)["personal"]
    assert found.planned.hours == 3.0 and found.rows == 2


def test_what_is_done_is_planned_and_spent_but_not_still_to_spend_and_a_cancelled_row_counts_for_nothing() -> None:
    items = tree(task(due="2026-12-08", estimate_hours=4.0, actual_hours=3.0, state=State.DONE),
                 task(due="2026-12-09", estimate_hours=2.0),
                 task(due="2026-12-09", estimate_hours=8.0, state=State.CANCELLED))
    found = figures_by_account(items, WINDOWS, accounts_of)["personal"]
    assert (found.planned.hours, found.planned_open.hours, found.actual.hours) == (6.0, 2.0, 3.0)


def test_a_leaf_of_a_tier_with_no_account_or_with_no_holder_counts_in_no_window() -> None:
    items = tree(task(assignee="nobody", due="2026-12-08", estimate_hours=1.0),
                 task(assignee="operator", due="2026-12-08", estimate_hours=1.0))
    assert all(part.rows == 0 for part in figures_by_account(items, WINDOWS, accounts_of).values())


def test_the_outlook_gives_each_accounts_window_what_is_left_and_whether_the_plan_is_over_it(monkeypatch) -> None:
    from backend.accounts.tier_account_settings import TierAccounts, TierTable
    from backend.deck.doors import outlook
    from backend.deck.sample.sample_deck import open_sample

    monkeypatch.setattr(outlook, "read_table", lambda: TierTable(TierAccounts("personal", "personal")))
    end = 1_797_000_000
    monkeypatch.setattr(outlook, "read_all_rate_limits_tail", lambda: [
        {"account_id": "personal", "seven_day_pct": 60, "seven_day_resets_at": end}])
    monkeypatch.setattr(outlook, "load_usd_per_percent", lambda path, account: 10.0)
    database, rows = open_sample()
    database.close()
    # an empty book still answers: the account, its window and what is left
    from backend.deck.store.deck_database import MEMORY_PATH, DeckDatabase
    with DeckDatabase.open(MEMORY_PATH) as empty:
        answer = read_outlook([("personal", empty)], date(2026, 12, 12))
    (entry,) = answer["accounts"]
    assert entry["account"] == "personal" and entry["used_pct"] == 60 and entry["remaining_pct"] == 40
    assert entry["usd_per_pct"] == 10.0 and entry["window_end"].startswith("2026-")
    assert entry["planned"] == {"head_usd": 0.0, "children_usd": 0.0, "hours": 0.0, "pct": 0.0} and entry["over"] is False
    assert rows.goal


def test_the_outlook_names_the_accounts_the_table_gives_with_only_applied_and_not_the_values_it_hides(monkeypatch) -> None:
    from backend.accounts.tier_account_settings import OnlyAccounts, TierAccounts, TierTable
    from backend.deck.doors import outlook

    table = TierTable(TierAccounts("personal", "personal"),
                      {"a" * 12: TierAccounts("work", "personal", "L", only=OnlyAccounts(parent="personal", child="work"))})
    assert outlook._accounts_of(table) == ["personal", "work"]
    only_work = TierTable(TierAccounts("personal", "personal"),
                          {"a" * 12: TierAccounts("personal", "personal", "L", only=OnlyAccounts("work", "work"))})
    assert outlook._accounts_of(only_work) == ["personal", "work"]
    hidden = TierTable(TierAccounts("work", "work", only=OnlyAccounts("personal", "personal")))
    assert outlook._accounts_of(hidden) == ["personal"]                              # work is given to no tab
    monkeypatch.setattr(outlook, "split_tier_id", lambda tier_id: ("book", "tiers/X"))
    assert outlook._accounts_of_tier(only_work, "x") == ("personal", "personal")
