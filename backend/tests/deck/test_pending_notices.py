"""The notices a write owes to tabs: they are kept as owed right after the write, stay owed until marked delivered, are counted
when a try fails, and are given up (not removed) once they are a week old. A file made before the table existed takes it."""
from __future__ import annotations

from datetime import timedelta

from backend.deck.notice import Notice
from backend.deck.service import pending_notice_service
from backend.deck.store.deck_database import DeckDatabase
from backend.deck.store.migration_list import MIGRATIONS
from backend.deck.vocabulary import NoticeKind
from backend.tests.deck.builders import HUMAN, build_tree, goal  # noqa: F401
from backend.deck.service import item_service


def made_row(database: DeckDatabase) -> int:
    return build_tree(database)["task"]


def test_a_notice_is_kept_as_owed_and_a_delivered_one_is_owed_no_more(database) -> None:
    row = made_row(database)
    kept = pending_notice_service.keep_notices(database, [Notice(NoticeKind.UNBLOCKED, "agent_a:tiers/AP", row, "x"),
                                                         Notice(NoticeKind.ANSWERED, "ses_a", row, "y")])
    assert [pending.notice.to for pending in kept] == ["agent_a:tiers/AP", "ses_a"]
    assert [pending.id for pending in pending_notice_service.owed_notices(database)] == [pending.id for pending in kept]
    pending_notice_service.mark_delivered(database, kept[0].id)
    assert [pending.id for pending in pending_notice_service.owed_notices(database)] == [kept[1].id]
    assert pending_notice_service.keep_notices(database, []) == []


def test_a_failed_try_is_counted_and_the_notice_stays_owed(database) -> None:
    row = made_row(database)
    (kept,) = pending_notice_service.keep_notices(database, [Notice(NoticeKind.ANSWERED, "ses_a", row)])
    pending_notice_service.count_failed_try(database, kept.id)
    pending_notice_service.count_failed_try(database, kept.id)
    (owed,) = pending_notice_service.owed_notices(database)
    assert owed.attempts == 2 and owed.notice == kept.notice


def test_a_notice_older_than_a_week_is_given_up_and_the_line_stays(database) -> None:
    row = made_row(database)
    (old,) = pending_notice_service.keep_notices(database, [Notice(NoticeKind.ANSWERED, "ses_a", row)],
                                                 at=(database.today() - timedelta(days=8)).isoformat() + "T00:00:00+00:00")
    (fresh,) = pending_notice_service.keep_notices(database, [Notice(NoticeKind.ANSWERED, "ses_b", row)])
    assert [pending.id for pending in pending_notice_service.give_up_old(database)] == [old.id]
    assert [pending.id for pending in pending_notice_service.owed_notices(database)] == [fresh.id]
    with database.reading() as connection:
        assert connection.execute("SELECT COUNT(*), COUNT(gave_up_at) FROM pending_notices").fetchone()[:] == (2, 1)


def test_a_file_made_before_the_table_existed_takes_the_step_and_keeps_its_rows(tmp_path) -> None:
    path = tmp_path / "old.sqlite"
    with DeckDatabase.open(path, migrations_to_take=MIGRATIONS[:1]) as old:
        with old.transaction() as connection:
            connection.execute("INSERT INTO items (level, title, state, created_at, updated_at) VALUES ('goal', 'old goal', 'todo', 'x', 'x')")
        with old.reading() as connection:
            assert not connection.execute("SELECT name FROM sqlite_master WHERE name = 'pending_notices'").fetchall()
    with DeckDatabase.open(path) as now, now.reading() as connection:
        assert connection.execute("SELECT COUNT(*) FROM items").fetchone()[0] == 1
        assert connection.execute("SELECT request_text FROM items").fetchone()[0] is None
        assert connection.execute("SELECT COUNT(*) FROM pending_notices").fetchone()[0] == 0
        assert [row[0] for row in connection.execute("SELECT version FROM schema_version ORDER BY version")] == list(range(1, len(MIGRATIONS) + 1))


def test_a_notice_of_a_kind_deck_no_longer_sends_is_not_owed(database) -> None:
    row = made_row(database)
    with database.transaction() as connection:
        connection.execute("INSERT INTO pending_notices (kind, to_party, item_id, detail, created_at) VALUES ('forked', 'ses_fork', ?, '', '2026-12-19T00:00:00+09:00')", (row,))
        connection.execute("INSERT INTO pending_notices (kind, to_party, item_id, detail, created_at) VALUES ('asking', 'ses_gone', ?, '', '2026-12-20T00:00:00+09:00')", (row,))
        connection.execute("INSERT INTO pending_notices (kind, to_party, item_id, detail, created_at) VALUES ('proposal_asking', 'ses_gone', ?, 'p', '2026-12-20T00:00:00+09:00')", (row,))
    (kept,) = pending_notice_service.keep_notices(database, [Notice(NoticeKind.ANSWERED, "ses_a", row)])
    assert [pending.id for pending in pending_notice_service.owed_notices(database)] == [kept.id]
