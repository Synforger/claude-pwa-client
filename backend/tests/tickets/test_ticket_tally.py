"""The line a closed ticket gets: the time from open to close and the cost of each holder's conversations meanwhile."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from backend._common.state import sessions_meta
from backend.jsonl import tab_records
from backend.tests.tickets.samples import close_line, make_ticket, ticket_env, write_config  # noqa: F401
from backend.tickets import ticket_file, ticket_service, ticket_tally

OPENED_AT = datetime(2026, 11, 19, 9, 0, tzinfo=timezone.utc)
PRICES = '[cache_write]\nephemeral_1h = 2.0\n[models.model-x]\ninput = 2.0\noutput = 10.0\ncache_read = 0.1\n'


def _at(minutes: int) -> str:
    return (OPENED_AT + timedelta(minutes=minutes)).isoformat()


def _answer(ident: str, at: str, output_tokens: int, model: str = "model-x") -> str:
    return json.dumps({"type": "assistant", "timestamp": at,
                       "message": {"id": ident, "model": model, "usage": {"output_tokens": output_tokens}}}) + "\n"


def test_each_holder_is_counted_from_the_line_that_gave_it_the_ticket():
    entries = [{"kind": "opened", "at": _at(0), "tab": "ses_a"}, {"kind": "passed", "at": _at(10), "to": "ses_b"},
               {"kind": "returned", "at": _at(30), "to": ""}, {"kind": "passed", "at": _at(40), "to": "office:ses_x"}]
    spans = ticket_tally.holder_spans(entries, OPENED_AT + timedelta(minutes=90))
    assert [(span.holder, (span.end - span.start).seconds // 60) for span in spans] == [
        ("ses_a", 10), ("ses_b", 20), ("office:ses_x", 50)]


def test_a_closed_ticket_says_how_long_it_took_and_what_its_holder_cost(ticket_env, monkeypatch, tmp_path):
    ticket = make_ticket()
    opened = datetime.fromisoformat(ticket_file.read(ticket_env.tickets, ticket)[0]["at"])
    record = tmp_path / "record.jsonl"
    inside = opened.isoformat()
    # before the ticket opened, inside it (twice, as a record repeats an answer), and a model with no price
    record.write_text(_answer("m0", (opened - timedelta(hours=1)).isoformat(), 1_000_000) + _answer("m1", inside, 100_000)
                      + _answer("m1", inside, 100_000) + _answer("m2", inside, 5, model="unknown"))
    (tmp_path / "prices.toml").write_text(PRICES)
    (tmp_path / "yardstick.json").write_text(json.dumps({"personal:1:2:50:usd": 4.0}))
    write_config(monkeypatch, tmp_path, **ticket_env.guard.base, model_prices=str(tmp_path / "prices.toml"),
                 usage_yardstick=str(tmp_path / "yardstick.json"))
    monkeypatch.setattr(sessions_meta["ses_a"], "account_id", "personal")
    tab_records.add("ses_a", record)
    # the close a second later: on a fast machine it can fall in the millisecond of the open, leaving no span to count
    closed_at = (opened + timedelta(seconds=1)).isoformat(timespec="milliseconds")
    monkeypatch.setattr(ticket_service, "now", lambda: closed_at)
    close_line(ticket, "ses_a", "All done")
    closed, tally = ticket_file.read(ticket_env.tickets, ticket)[-2:]
    assert (closed["kind"], tally["kind"], tally["tab"]) == ("closed", "tally", "")
    assert tally["text"].startswith("かかった時間 0 分 ・ 費用 $1.00 (7 日枠の約 0.2%)\n\n- ses_a ・ 0 分 ・ $1.00")
    assert "単価の無い応答 1 件を除く" in tally["text"]


def test_the_tally_names_a_model_it_counted_at_a_substitute_price(ticket_env, monkeypatch, tmp_path):
    ticket = make_ticket()
    opened = datetime.fromisoformat(ticket_file.read(ticket_env.tickets, ticket)[0]["at"])
    record = tmp_path / "record.jsonl"
    record.write_text(_answer("m1", opened.isoformat(), 100_000, model="claude-opus-9-0"))
    (tmp_path / "prices.toml").write_text(PRICES + "[models.claude-opus-5-6]\ninput = 2.0\noutput = 10.0\ncache_read = 0.1\n")
    write_config(monkeypatch, tmp_path, **ticket_env.guard.base, model_prices=str(tmp_path / "prices.toml"))
    tab_records.add("ses_a", record)
    closed_at = (opened + timedelta(seconds=1)).isoformat(timespec="milliseconds")
    monkeypatch.setattr(ticket_service, "now", lambda: closed_at)
    close_line(ticket, "ses_a", "All done")
    assert "claude-opus-9-0 は claude-opus-5-6 の単価で数えた" in ticket_file.read(ticket_env.tickets, ticket)[-1]["text"]


def test_without_a_price_table_the_time_is_written_and_no_cost_is_made_up(ticket_env):
    ticket = make_ticket()
    close_line(ticket, "ses_a", "")
    text = ticket_file.read(ticket_env.tickets, ticket)[-1]["text"]
    assert text.startswith("かかった時間 0 分 ・ 費用は数えていません") and "単価の表が未設定" in text and "$" not in text
