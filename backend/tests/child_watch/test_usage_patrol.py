"""The consumption watch tells a parent once for each doubling of the line its child passes (`child_watch/watch_patrol.py`,
`usage_sensors.py`). The records, the table of prices and the yardstick are real files; the message sent is replaced.

With the prices of the tests 100 000 output tokens cost 1 dollar, and the yardstick makes 1 dollar 1% of the window, so
the tokens of the answers are the % of the child in hundred-thousands: 60 000 tokens are 0.6%, a little over the line 0.5."""
from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

import backend._common.config as config
import backend.child_watch.usage_sensors as usage_sensors
import backend.child_watch.watch_patrol as patrol
from backend._common import state as state_mod
from backend._common.state import register_session
from backend.child_watch.watch_envelope import child_stopped_envelope, child_usage_envelope
from backend.child_watch.watch_judgement import IDLE
from backend.jsonl import head_records, tab_records
from backend.tests.async_run import run
from backend.tests.limit_samples import iso
from backend.usage import record_cost

PRICES = '[cache_write]\nephemeral_1h = 2.0\n[models.model-x]\ninput = 2.0\noutput = 10.0\ncache_read = 0.1\n'
YARDSTICK = {"personal:main": 1.0, "work:main": 2.0}
LINE = 0.5
THOUSAND = 1_000


def _answer(n: int, tokens: int, at: float, *, model: str = "model-x", message_id: str | None = None) -> dict:
    """An assistant row of `tokens` output tokens."""
    return {"type": "assistant", "uuid": f"x{n}", "timestamp": iso(at),
            "message": {"id": message_id or f"m{n}", "model": model, "usage": {"output_tokens": tokens}}}


def _append(path: Path, *rows: dict) -> None:
    with path.open("a") as handle:
        for row in rows:
            handle.write(json.dumps(row) + "\n")


def _usage_texts(env) -> list[str]:
    return [text for _, text in env.sent if "<child-usage " in text]


@pytest.fixture
def usage(env, agent_folder, tmp_path, monkeypatch):
    """The child of `env` with its conversation priced, the line at 0.5% and the stop watch kept quiet (its memo says it
    reported; `usage.watch_stops()` makes it a working child at a break again). `usage.records` says which record each tab
    has; `usage.configure` writes the settings again."""
    (tmp_path / "prices.toml").write_text(PRICES)
    (tmp_path / "yardstick.json").write_text(json.dumps(YARDSTICK))
    holder = SimpleNamespace(env=env, records={env.child.id: env.record}, next_n=0, tmp=tmp_path)

    def configure(drop: tuple[str, ...] = (), **values) -> None:
        cfg = {"agents": {"agent_a": {"cwd": str(agent_folder), "model": "Opus", "display_name": "Agent A",
                                      "launch_alias": "agent_a"}},
               "accounts": {"personal": {"display_name": "個人", "env": {}}},
               "model_prices": str(tmp_path / "prices.toml"), "usage_yardstick": str(tmp_path / "yardstick.json"),
               "child_usage_line_pct": LINE, **values}
        path = tmp_path / "usage-config.json"
        path.write_text(json.dumps({key: value for key, value in cfg.items() if key not in drop}))
        monkeypatch.setattr(config, "CONFIG_PATH", path)
        config.get_config.cache_clear()
    holder.configure = configure
    configure()
    monkeypatch.setattr(usage_sensors, "_scans", {})
    monkeypatch.setattr(usage_sensors, "_paths_of", {})
    monkeypatch.setattr(usage_sensors, "_logged", set())
    monkeypatch.setattr(tab_records, "TAB_RECORDS_PATH", tmp_path / "tab_records.jsonl")
    monkeypatch.setattr(head_records, "history", SimpleNamespace(ended=lambda tab: []))
    monkeypatch.setattr(head_records.jsonl_watcher, "get_jsonl_for", lambda sid: holder.records.get(sid))
    memo_text = env.memo.read_text(encoding="utf-8")
    env.memo.write_text(memo_text.replace("作業中", "完了"), encoding="utf-8")
    holder.watch_stops = lambda: env.memo.write_text(memo_text, encoding="utf-8")

    def answer(path: Path, tokens: int, **kwargs) -> None:
        holder.next_n += 1
        _append(path, _answer(holder.next_n, tokens, env.now - 100, **kwargs))
    holder.answer = answer

    def other_child(title: str, tokens: int | None = None, *, name: str | None = None) -> state_mod.SessionDef:
        """A second child of the same parent with a record of its own."""
        child = register_session("agent_a", title=title, child=True, parent_id=env.parent.id)
        record = tmp_path / f"{name or title}.jsonl"
        record.write_text("")
        holder.records[child.id] = record
        if tokens is not None:
            answer(record, tokens)
        return child
    holder.other_child = other_child
    return holder


def test_a_child_past_the_line_tells_its_parent_once(usage):
    env = usage.env
    usage.answer(env.record, 60 * THOUSAND)
    assert run(patrol.tick()) == [env.child.id]
    assert env.sent == [(env.parent.id, child_usage_envelope(env.child.id, "Build the parser", 0.6, LINE, 1))]
    assert [run(patrol.tick()) for _ in range(3)] == [[], [], []] and len(env.sent) == 1
    assert env.child.usage_told_step == 1


def test_a_child_short_of_the_line_is_not_told_and_keeps_no_mark(usage):
    usage.answer(usage.env.record, 40 * THOUSAND)
    assert [run(patrol.tick()) for _ in range(3)] == [[], [], []]
    assert usage.env.sent == [] and usage.env.child.usage_told_step == 0


def test_a_step_is_told_once_across_a_restart_of_the_backend(usage, monkeypatch):
    env = usage.env
    usage.answer(env.record, 60 * THOUSAND)
    run(patrol.tick())
    assert state_mod.SESSION_META_PATH.is_file()
    state_mod.sessions_meta.clear()
    state_mod.sessions_meta.update(state_mod._load_sessions_meta())           # what a restart reads back
    monkeypatch.setattr(usage_sensors, "_scans", {})                          # and what it forgets
    monkeypatch.setattr(usage_sensors, "_paths_of", {})
    assert state_mod.sessions_meta[env.child.id].usage_told_step == 1
    assert [run(patrol.tick()) for _ in range(3)] == [[], [], []] and len(env.sent) == 1


def test_the_next_step_is_told_as_a_second_message(usage):
    env = usage.env
    usage.answer(env.record, 60 * THOUSAND)
    run(patrol.tick())
    usage.answer(env.record, 50 * THOUSAND)                                    # 1.1% in all: past 1%
    assert run(patrol.tick()) == [env.child.id]
    assert [text for _, text in env.sent] == [child_usage_envelope(env.child.id, "Build the parser", 0.6, LINE, 1),
                                               child_usage_envelope(env.child.id, "Build the parser", 1.1, LINE, 2)]
    assert env.child.usage_told_step == 2


def test_a_child_that_passed_two_steps_at_once_is_told_once_for_the_second(usage):
    env = usage.env
    usage.answer(env.record, 130 * THOUSAND)                                   # 1.3%: steps 1 and 2 at once
    assert run(patrol.tick()) == [env.child.id]
    assert env.sent == [(env.parent.id, child_usage_envelope(env.child.id, "Build the parser", 1.3, LINE, 2))]


def test_a_message_that_did_not_arrive_is_tried_again_at_the_next_look(usage):
    env = usage.env
    usage.answer(env.record, 60 * THOUSAND)
    env.deliver = False
    assert run(patrol.tick()) == [] and env.child.usage_told_step == 0
    env.deliver = True
    assert run(patrol.tick()) == [env.child.id] and env.child.usage_told_step == 1


def test_a_parent_the_other_features_are_working_on_is_left_for_the_next_look(usage):
    from backend.accounts.tab_claim import claimed  # noqa: PLC0415
    env = usage.env
    usage.answer(env.record, 60 * THOUSAND)
    with claimed(env.parent.id):
        assert run(patrol.tick()) == [] and env.sent == [] and env.child.usage_told_step == 0
    assert run(patrol.tick()) == [env.child.id]


def test_a_child_with_no_yardstick_for_its_account_is_told_nothing_and_that_is_logged_once(usage, caplog):
    env = usage.env
    env.child.account_id = "ghost"
    usage.answer(env.record, 900 * THOUSAND)
    with caplog.at_level(logging.INFO, logger=usage_sensors.logger.name):
        assert [run(patrol.tick()) for _ in range(3)] == [[], [], []]
    assert env.sent == [] and env.child.usage_told_step == 0
    assert [r.getMessage() for r in caplog.records if "no_yardstick" in r.getMessage()] == [
        f"child usage: session={env.child.id} not counted (no_yardstick): no yardstick for the account 'ghost' in "
        f"{usage.tmp / 'yardstick.json'}"]


def test_no_yardstick_file_at_all_is_told_nothing(usage):
    usage.configure(usage_yardstick="")
    usage.answer(usage.env.record, 900 * THOUSAND)
    assert [run(patrol.tick()) for _ in range(2)] == [[], []] and usage.env.sent == []


def test_no_table_of_prices_is_told_nothing_and_that_is_logged_once(usage, caplog):
    usage.configure(model_prices=str(usage.tmp / "missing.toml"))
    usage.answer(usage.env.record, 900 * THOUSAND)
    with caplog.at_level(logging.INFO, logger=usage_sensors.logger.name):
        assert [run(patrol.tick()) for _ in range(3)] == [[], [], []]
    assert usage.env.sent == [] and sum("no_price_table" in r.getMessage() for r in caplog.records) == 1


def test_a_child_with_no_record_is_told_nothing_and_that_is_logged_once(usage, caplog):
    usage.records.clear()
    with caplog.at_level(logging.INFO, logger=usage_sensors.logger.name):
        assert [run(patrol.tick()) for _ in range(3)] == [[], [], []]
    assert usage.env.sent == [] and sum("no_record" in r.getMessage() for r in caplog.records) == 1


def test_answers_with_no_price_are_left_out_and_their_number_is_logged(usage, caplog):
    env = usage.env
    usage.answer(env.record, 60 * THOUSAND)
    usage.answer(env.record, 900 * THOUSAND, model="model-without-a-price")
    with caplog.at_level(logging.INFO, logger=patrol.logger.name):
        assert run(patrol.tick()) == [env.child.id]
    assert env.sent == [(env.parent.id, child_usage_envelope(env.child.id, "Build the parser", 0.6, LINE, 1))]
    assert any("unpriced=1" in r.getMessage() and "sent=True" in r.getMessage() for r in caplog.records)


def test_answers_counted_at_a_substitute_price_are_named_to_the_parent(usage):
    env = usage.env
    (usage.tmp / "prices.toml").write_text(PRICES + "[models.claude-opus-5-6]\ninput = 2.0\noutput = 10.0\ncache_read = 0.1\n")
    usage.answer(env.record, 60 * THOUSAND, model="claude-opus-9-0")
    assert run(patrol.tick()) == [env.child.id]
    assert "claude-opus-9-0 at the price of claude-opus-5-6" in env.sent[0][1]


def test_a_line_of_zero_looks_at_no_child_and_opens_no_record(usage):
    usage.configure(child_usage_line_pct=0)
    usage.answer(usage.env.record, 900 * THOUSAND)
    assert [run(patrol.tick()) for _ in range(2)] == [[], []]
    assert usage.env.sent == [] and usage_sensors._scans == {}


def test_a_line_that_is_not_a_number_is_the_default_line(usage, caplog):
    usage.configure(child_usage_line_pct="often")
    usage.answer(usage.env.record, 60 * THOUSAND)
    assert run(patrol.tick()) == []                                            # 0.6% is under the default line, 1
    usage.answer(usage.env.record, 50 * THOUSAND)
    assert run(patrol.tick()) == [usage.env.child.id]                          # 1.1% is past it
    with caplog.at_level(logging.WARNING):
        config.validate_runtime_paths()
    assert any("child_usage_line_pct must be a number of 0 or more" in r.getMessage() for r in caplog.records)


@pytest.mark.parametrize("value, line", [(0.25, 0.25), (0, 0), (3, 3.0), (-1, 1.0), (True, 1.0), ("1", 1.0), (None, 1.0),
                                         (float("nan"), 1.0)])
def test_the_line_is_the_one_the_settings_give_and_anything_else_is_the_default(usage, value, line):
    usage.configure(child_usage_line_pct=value)
    assert config.CHILD_USAGE_LINE_PCT == line


def test_no_line_in_the_settings_is_the_default_line(usage):
    usage.configure(drop=("child_usage_line_pct",))
    assert config.CHILD_USAGE_LINE_PCT == config.CHILD_USAGE_LINE_PCT_DEFAULT == 1.0


def test_a_fork_is_not_counted(usage):
    env = usage.env
    env.child.child = False                                                    # a fork copies its original's rows
    usage.answer(env.record, 900 * THOUSAND)
    assert [run(patrol.tick()) for _ in range(2)] == [[], []]
    assert env.sent == [] and env.child.usage_told_step == 0 and usage_sensors._scans == {}


def test_a_child_whose_parent_is_gone_is_not_counted_and_keeps_no_mark(usage):
    env = usage.env
    usage.answer(env.record, 900 * THOUSAND)
    state_mod.sessions_meta.pop(env.parent.id)
    assert [run(patrol.tick()) for _ in range(2)] == [[], []]
    assert env.sent == [] and env.child.usage_told_step == 0


def test_a_child_with_no_account_is_counted_with_the_scale_of_the_default_account(usage):
    env = usage.env
    assert env.child.account_id is None and config.default_account_id() == "personal"
    usage.answer(env.record, 60 * THOUSAND)                                    # $0.6 at $1 for 1%
    assert run(patrol.tick()) == [env.child.id]
    assert _usage_texts(env) == [child_usage_envelope(env.child.id, "Build the parser", 0.6, LINE, 1)]


def test_the_scale_is_the_one_of_the_childs_account_and_a_fallback_keeps_the_home_one(usage):
    env = usage.env
    env.child.account_id = "work"                                              # $2 make 1% there
    usage.answer(env.record, 120 * THOUSAND)                                   # $1.2: 0.6% of the window of `work`
    assert run(patrol.tick()) == [env.child.id]
    assert _usage_texts(env) == [child_usage_envelope(env.child.id, "Build the parser", 0.6, LINE, 1)]
    env.child.usage_told_step = 0
    env.child.fallback_from, env.child.account_id = "personal", "work"         # moved to `work` while it runs there
    assert run(patrol.tick()) == [env.child.id]
    assert _usage_texts(env)[-1] == child_usage_envelope(env.child.id, "Build the parser", 1.2, LINE, 2)


def test_two_children_of_one_parent_that_passed_the_line_are_told_one_message_each(usage):
    env = usage.env
    second = usage.other_child("Write the docs", 70 * THOUSAND)
    usage.answer(env.record, 60 * THOUSAND)
    assert run(patrol.tick()) == [env.child.id, second.id]
    assert sorted(_usage_texts(env)) == sorted([child_usage_envelope(env.child.id, "Build the parser", 0.6, LINE, 1),
                                                child_usage_envelope(second.id, "Write the docs", 0.7, LINE, 1)])
    assert {session for session, _ in env.sent} == {env.parent.id}


def test_a_record_with_bytes_that_are_not_text_is_counted_and_the_stop_watch_of_the_others_goes_on(usage):
    env = usage.env
    usage.watch_stops()                                                        # the child of `env` is at a break
    broken = usage.other_child("Write the docs")
    with usage.records[broken.id].open("ab") as handle:
        handle.write(b'{"type": "user", "message": "\xff\xfe\x80"}\n')
        handle.write((json.dumps(_answer(900, 60 * THOUSAND, env.now - 100)) + "\n").encode())
    assert run(patrol.tick()) == [broken.id]                                   # first look at the stop of `env`: not yet
    assert run(patrol.tick()) == [env.child.id]
    assert _usage_texts(env) == [child_usage_envelope(broken.id, "Write the docs", 0.6, LINE, 1)]
    assert child_stopped_envelope(env.child.id, "Build the parser", IDLE) in [text for _, text in env.sent]


def test_a_record_that_cannot_be_read_costs_only_that_record(usage, monkeypatch):
    env = usage.env
    broken = usage.other_child("Write the docs", 90 * THOUSAND)
    usage.answer(env.record, 60 * THOUSAND)
    real_open = Path.open

    def _open(self, *args, **kwargs):
        if self == usage.records[broken.id]:
            raise PermissionError("no")
        return real_open(self, *args, **kwargs)
    monkeypatch.setattr(Path, "open", _open)
    assert run(patrol.tick()) == [env.child.id]


def test_a_failing_look_at_one_child_leaves_the_other_children_and_the_stop_watch_alone(usage, monkeypatch, caplog):
    env = usage.env
    usage.watch_stops()
    second = usage.other_child("Write the docs", 70 * THOUSAND)
    real = usage_sensors.look_at_usage

    def _look(meta, tick):
        if meta.id == env.child.id:
            raise RuntimeError("boom")
        return real(meta, tick)
    monkeypatch.setattr(usage_sensors, "look_at_usage", _look)
    with caplog.at_level(logging.ERROR, logger=patrol.logger.name):
        assert run(patrol.tick()) == [second.id]
        assert run(patrol.tick()) == [env.child.id]                            # the stop of `env`, told on the 2nd look
    assert _usage_texts(env) == [child_usage_envelope(second.id, "Write the docs", 0.7, LINE, 1)]
    assert any(f"child usage: look at {env.child.id} failed" in r.getMessage() for r in caplog.records)


def test_a_failing_round_leaves_the_stop_watch_alone(usage, monkeypatch, caplog):
    env = usage.env
    usage.watch_stops()

    def _boom():
        raise RuntimeError("boom")
    monkeypatch.setattr(usage_sensors, "begin_tick", _boom)
    with caplog.at_level(logging.ERROR, logger=patrol.logger.name):
        assert run(patrol.tick()) == []
        assert run(patrol.tick()) == [env.child.id]
    assert env.sent == [(env.parent.id, child_stopped_envelope(env.child.id, "Build the parser", IDLE))]
    assert any("child usage: the round failed" in r.getMessage() for r in caplog.records)


# --- what is read ---------------------------------------------------------------------------------------------

class Opened:
    """The records opened, and the rows of the answers parsed, since it was made."""

    def __init__(self, monkeypatch) -> None:
        self.paths: list[Path] = []
        self.rows = 0
        real_open, real_answer = Path.open, record_cost.answer_of

        def _open(path, *args, **kwargs):
            self.paths.append(path)
            return real_open(path, *args, **kwargs)

        def _answer(line, prices):
            self.rows += 1
            return real_answer(line, prices)
        monkeypatch.setattr(Path, "open", _open)
        monkeypatch.setattr(record_cost, "answer_of", _answer)


def test_a_record_that_did_not_change_is_not_opened(usage, monkeypatch):
    usage.answer(usage.env.record, 10 * THOUSAND)
    run(patrol.tick())
    opened = Opened(monkeypatch)
    run(patrol.tick())
    assert usage.env.record not in opened.paths and opened.rows == 0


def test_a_record_that_grew_is_read_from_where_it_was_read_to(usage, monkeypatch):
    env = usage.env
    for _ in range(5):
        usage.answer(env.record, 10 * THOUSAND)                                # 0.5% in all: told at the first look
    run(patrol.tick())
    usage.answer(env.record, 60 * THOUSAND)                                    # 1.1%
    opened = Opened(monkeypatch)
    assert run(patrol.tick()) == [env.child.id]
    assert opened.rows == 1 and opened.paths.count(env.record) == 1
    assert _usage_texts(env)[-1] == child_usage_envelope(env.child.id, "Build the parser", 1.1, LINE, 2)


def test_a_row_still_being_written_is_read_once_it_has_its_newline(usage):
    env = usage.env
    half = json.dumps(_answer(1, 60 * THOUSAND, env.now - 100))
    with env.record.open("a") as handle:
        handle.write(half)
    assert run(patrol.tick()) == []
    with env.record.open("a") as handle:
        handle.write("\n")
    assert run(patrol.tick()) == [env.child.id]


def test_a_record_that_got_smaller_is_read_again_from_its_start(usage):
    env = usage.env
    usage.answer(env.record, 60 * THOUSAND)
    usage.answer(env.record, 50 * THOUSAND)
    run(patrol.tick())
    assert env.child.usage_told_step == 2
    env.record.write_text(json.dumps(_answer(77, 30 * THOUSAND, env.now - 100)) + "\n")   # rewritten, smaller
    usage.answer(env.record, 150 * THOUSAND)                                   # 1.8% if the old answers are gone, 2.9% if kept
    assert run(patrol.tick()) == [] and env.child.usage_told_step == 2


def test_the_count_is_what_the_cost_of_the_records_adds_up_to_with_an_answer_two_records_hold_counted_once(usage):
    env = usage.env
    older = usage.tmp / "older.jsonl"
    older.write_text("")
    _append(older, _answer(1, 30 * THOUSAND, env.now - 500, message_id="same"), _answer(2, 20 * THOUSAND, env.now - 400))
    _append(env.record, _answer(3, 30 * THOUSAND, env.now - 300, message_id="same"),
            _answer(4, 10 * THOUSAND, env.now - 200, model="no-price"))
    tab_records.add(env.child.id, older)
    tick = usage_sensors.begin_tick()
    look = usage_sensors.look_at_usage(env.child, tick)
    records = head_records.head_records(env.child.id, tick.noted[env.child.id])
    assert records == [older, env.record]
    spent = record_cost.spent(records, [(datetime(1970, 1, 1, tzinfo=timezone.utc),
                                         datetime.now(timezone.utc) + timedelta(days=1))], tick.prices)
    counted = spent.usd
    assert spent.unpriced == look.unpriced == 1
    assert counted == pytest.approx(0.5) and look.pct == pytest.approx(counted)


def test_the_tab_records_are_read_once_a_round_and_not_once_a_child(usage, monkeypatch):
    for index in range(3):
        usage.other_child(f"child {index}", 1 * THOUSAND)
    calls = []
    real = tab_records.of_every_tab
    monkeypatch.setattr(tab_records, "of_every_tab", lambda: calls.append(1) or real())
    monkeypatch.setattr(tab_records, "of", lambda tab: calls.append(tab) or [])
    run(patrol.tick())
    assert calls == [1]


def test_the_memory_of_a_child_that_left_the_list_is_dropped(usage):
    env = usage.env
    usage.answer(env.record, 10 * THOUSAND)
    run(patrol.tick())
    assert usage_sensors._scans and usage_sensors._paths_of
    state_mod.sessions_meta.pop(env.child.id)
    run(patrol.tick())
    assert usage_sensors._scans == {} and usage_sensors._paths_of == {}
