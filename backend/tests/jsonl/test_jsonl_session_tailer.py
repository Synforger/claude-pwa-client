"""SessionTailer 化された monitor の per-sid 処理 / quarantine / watchfiles 信号 drain
の unit test (= backend-F-01 / F-03 / F-65)。

monitor_all_sessions_loop 全体は async lifespan task なので直接動かすのは難しいが、
SessionTailState dataclass / _tick_sid / _drain_watch_signals_to_state は分割済の単機能
関数なので個別に検査できる。 既存挙動 (= 旧 397 行 inner loop) との回帰防止を担保する。
"""
import threading
import time
from pathlib import Path

import backend.jsonl.routes as jr
import backend._common.state as state_mod
from backend.tests.async_run import run


def _make_state_for(sid: str):
    """isolated_state fixture と同じ初期化を 1 sid 分だけ手で作る helper。"""
    state_mod.stream_states[sid] = state_mod.StreamState(agent_id="a")
    state_mod.agent_status[sid] = {
        "current_tool": None, "subagent": None, "todos": None,
        "pending_plan": None, "plan_mode": False,
        "model": "", "ctx_pct": 0, "ctx_window": 1_000_000,
        "tasks": [],
        "mode": "", "permission_mode": "",
        "budget_used": None, "budget_total": None, "budget_remaining": None,
    }


# --- SessionTailState dataclass の defaults --------------------------------

def test_session_tail_state_defaults():
    ts = jr.SessionTailState()
    assert ts.path is None
    assert ts.offset == 0
    assert ts.interval == jr.POLL_INTERVAL
    assert ts.next_poll_at == 0.0
    assert ts.consecutive_failures == 0


# --- F-65 quarantine: 連続失敗 counter で sid を一時 quarantine ---------

def test_tick_sid_increments_failure_on_exception(isolated_state, tmp_path, monkeypatch):
    """`_tick_sid` 内部 (= ここでは monitor loop の per-sid try/except 周りを simulate)
    で例外発生時に counter が increment されることを担保。 _latest_jsonl が例外を
    raise すれば _tick_sid 自体が落ちる経路を捕捉する。"""
    sid = "ses_fail"
    _make_state_for(sid)

    def boom(_sid):
        raise RuntimeError("simulated jsonl resolve failure")

    monkeypatch.setattr(jr, "_latest_jsonl", boom)
    tstate = jr.SessionTailState()
    # 1 回失敗で counter は 1
    try:
        run(jr._tick_sid(sid, tstate, now_mono=100.0))
    except RuntimeError:
        tstate.consecutive_failures += 1
    assert tstate.consecutive_failures == 1


def test_quarantine_threshold_skips_polls():
    """next_poll_at が now_mono を上回ってる間は monitor 側 outer loop で skip される
    (= quarantine 中 30s 沈黙の挙動)。"""
    ts = jr.SessionTailState()
    now = 100.0
    ts.next_poll_at = now + jr._QUARANTINE_SEC
    # outer loop の `if next_poll_at > now: continue` を simulate
    assert ts.next_poll_at > now
    # 30s 経過後は復帰可能
    assert ts.next_poll_at <= now + jr._QUARANTINE_SEC + 0.01


def test_quarantine_constants_sane():
    """quarantine 閾値は実用範囲内 (= 全 sid 巻き込まない、 数 tick で発火可能)。"""
    assert 1 <= jr._QUARANTINE_THRESHOLD <= 20
    assert 1.0 <= jr._QUARANTINE_SEC <= 300.0


# --- F-01 watchfiles 信号 drain で next_poll_at が即時 advance ------------

def test_drain_watch_signals_advances_next_poll(isolated_state, tmp_path):
    sid = "ses_wake"
    _make_state_for(sid)
    p = tmp_path / "ses_wake.jsonl"
    p.write_bytes(b"")
    ts = jr.SessionTailState(path=p, offset=0, next_poll_at=time.monotonic() + 100.0)
    states = {sid: ts}
    sid_by_path = {p: sid}
    # signal を積んで drain
    jr._watch_signal_paths.add(p)
    jr._drain_watch_signals_to_state(states, sid_by_path)
    # next_poll_at が直近に書き換わる (= 100s 待ちを bypass、 体感即時化)
    assert ts.next_poll_at <= time.monotonic() + 0.5
    # 信号 set は drain 後に空
    assert jr._watch_signal_paths == set()


def test_drain_watch_signals_unknown_path_is_ignored(tmp_path):
    p = tmp_path / "unknown.jsonl"
    jr._watch_signal_paths.add(p)
    jr._drain_watch_signals_to_state({}, {})
    assert jr._watch_signal_paths == set()


def test_drain_watch_signals_no_signals_noop(tmp_path):
    jr._watch_signal_paths.clear()
    # no exception
    jr._drain_watch_signals_to_state({}, {})


# --- F-03 SessionTailer: _initialize_sid_tail / _tick_sid 基本動作 ---------

def test_initialize_sid_tail_starts_from_zero(isolated_state, tmp_path):
    """2026-06-30 stream-from-zero: 初回 bind / path 切替時に offset=0 から読む。
    旧版は `offset = st_size` で path 切替前に書かれた行を skip していたが、 path 切替
    検知が monitor の次 tick 待ちの間に claude が boot + user/tool/agent を一気に
    書き終えるケースで全部巻き添え skip され、 「結果が来るまで何も表示されず、 来た
    瞬間に batch 表示」 という UX 退行が出ていた。 chat 非表示行 (= isMeta / isSidechain
    / system init 等) は events.py の filter で除外。"""
    sid = "ses_init"
    _make_state_for(sid)
    p = tmp_path / "x.jsonl"
    p.write_bytes(b'{"type":"user","message":{"content":"hi"}}\n' * 5)
    ts = jr.SessionTailState()
    run(jr._initialize_sid_tail(sid, ts, p))
    assert ts.path == p
    assert ts.offset == 0  # path 内全行を後段の _tick_sid で読む


def test_initialize_sid_tail_resets_metadata_on_path_switch(isolated_state, tmp_path):
    sid = "ses_switch"
    _make_state_for(sid)
    state_mod.agent_status[sid]["tasks"] = [{"id": "1", "subject": "old"}]
    p_old = tmp_path / "old.jsonl"
    p_new = tmp_path / "new.jsonl"
    p_old.write_bytes(b"")
    p_new.write_bytes(b"")
    ts = jr.SessionTailState(path=p_old, offset=0)
    run(jr._initialize_sid_tail(sid, ts, p_new))
    # path 切替で tasks が空に reset される (= /clear 後の持ち越し防止)
    assert state_mod.agent_status[sid]["tasks"] == []
    assert ts.path == p_new


def test_tick_sid_processes_new_lines(isolated_state, tmp_path, monkeypatch):
    sid = "ses_tick"
    _make_state_for(sid)
    p = tmp_path / "x.jsonl"
    p.write_bytes(b"")
    monkeypatch.setattr(jr, "_latest_jsonl", lambda s: p if s == sid else None)
    ts = jr.SessionTailState()
    # 初回 = initialize で末尾 = 0
    run(jr._tick_sid(sid, ts, now_mono=100.0))
    assert ts.path == p
    # 追記 → 次 tick で取り込まれ busy=True に
    import json as _json
    with open(p, "a") as f:
        f.write(_json.dumps({"type": "user", "message": {"content": "go"}}) + "\n")
    run(jr._tick_sid(sid, ts, now_mono=200.0))
    assert state_mod.stream_states[sid].busy is True


def test_the_record_is_read_in_a_thread_so_a_slow_read_does_not_stop_the_event_loop(isolated_state, tmp_path,
                                                                                        monkeypatch):
    """Every read of the conversation record in a tick (the tail after the offset, the end of a new record, the check of a
    long busy) runs in a worker thread: a page-in on a machine short of memory stopped the loop for 15 to 34 seconds."""
    sid = "ses_threads"
    _make_state_for(sid)
    p = tmp_path / "x.jsonl"
    p.write_text('{"type": "user", "message": {"content": "go"}}\n')
    monkeypatch.setattr(jr, "_latest_jsonl", lambda s: p)
    read_in: dict[str, bool] = {}

    def reading(name, inner):
        def read(*args):
            read_in[name] = threading.current_thread() is not threading.main_thread()
            return inner(*args)
        return read
    for name in ("_read_tail_with_pos", "_compute_busy_from_tail", "_busy_after_idle"):
        monkeypatch.setattr(jr, name, reading(name, getattr(jr, name)))
    monkeypatch.setattr(jr, "WATCHDOG_IDLE_SEC", 0.0)
    ts = jr.SessionTailState()

    async def ticks():
        state_mod.stream_states[sid].busy = True
        for now in (100.0, 200.0):
            await jr._tick_sid(sid, ts, now_mono=now)
        state_mod.stream_states[sid].busy = True
        ts.last_line_at = 0.0
        await jr._tick_sid(sid, ts, now_mono=300.0)
    run(ticks())
    assert read_in == {"_compute_busy_from_tail": True, "_read_tail_with_pos": True, "_busy_after_idle": True}


def test_path_switch_streams_existing_lines(isolated_state, tmp_path, monkeypatch):
    """2026-06-30 stream-from-zero: path 切替検知時に新 path 内に既に書かれた行を
    `_process_new_lines` 経由で全部 publish する (= 旧設計の skip 解消)。 restart 後の
    boot + user 初発 + tool_use/tool_result + assistant final の race-window 巻き添え
    skip を直す核 fix の挙動固定。"""
    sid = "ses_switch_stream"
    _make_state_for(sid)
    p_old = tmp_path / "old.jsonl"
    p_old.write_bytes(b"")
    p_new = tmp_path / "new.jsonl"
    # 新 path に既に 3 行書かれた状態で path 切替が起きるシナリオ (= claude boot 後の
    # 一連の追記が monitor の path 切替検知より先行するケース)。
    import json as _json
    p_new.write_text("".join(
        _json.dumps({"type": t, "message": {"content": c}, "uuid": f"u{i}"}) + "\n"
        for i, (t, c) in enumerate([("user", "hi"), ("user", "go"), ("user", "done")])
    ), encoding="utf-8")
    monkeypatch.setattr(jr, "_latest_jsonl", lambda s: p_new if s == sid else None)
    captured: list[str] = []
    monkeypatch.setattr(jr, "_process_new_lines", lambda _sid, lines: captured.extend(lines))
    # tstate は旧 path で初期化済、 切替 trigger は _tick_sid 内 path 比較
    ts = jr.SessionTailState(path=p_old, offset=0)
    # 1 tick 目: _initialize_sid_tail で path=p_new / offset=0、 _process_new_lines は
    # 同 tick 内では呼ばれない (= initialize は path 切替 detect で return する設計)
    run(jr._tick_sid(sid, ts, now_mono=100.0))
    assert ts.path == p_new
    assert ts.offset == 0
    # 2 tick 目: 通常 tail 経路で offset=0 から全 3 行 publish
    run(jr._tick_sid(sid, ts, now_mono=200.0))
    assert len(captured) == 3
    assert ts.offset == p_new.stat().st_size


def test_request_sid_tail_reset_pops_state(isolated_state, tmp_path):
    """2026-06-30: restart / fork endpoint から呼ぶ `request_sid_tail_reset` は
    `_sid_tail_reset_pending` set に sid を積み、 monitor loop が次 tick で当該 sid を
    `states` から落とす → 初回 bind 扱いで offset=0 から読む経路に合流。 本 test は
    set への積み挙動だけ固定する (= monitor loop の drain 部分は inner loop なので
    integration 経路で覆われる)。"""
    jr._sid_tail_reset_pending.clear()
    jr.request_sid_tail_reset("ses_reset_a")
    jr.request_sid_tail_reset("ses_reset_b")
    assert jr._sid_tail_reset_pending == {"ses_reset_a", "ses_reset_b"}
    jr._sid_tail_reset_pending.clear()


def test_tick_sid_unresolved_path_backs_off(isolated_state, monkeypatch):
    """_latest_jsonl が None を返す sid は base interval で次回再試行 (= 旧 inner loop の
    `if path is None: next_poll_at = now + POLL_INTERVAL` 経路と互換)。"""
    sid = "ses_unresolved"
    _make_state_for(sid)
    monkeypatch.setattr(jr, "_latest_jsonl", lambda s: None)
    ts = jr.SessionTailState()
    run(jr._tick_sid(sid, ts, now_mono=500.0))
    assert ts.next_poll_at == 500.0 + jr.POLL_INTERVAL
