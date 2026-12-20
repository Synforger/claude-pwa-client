"""chat_routes.py の require_session 依存の unit test。

各 session 系 endpoint が共有する 404 ガードを 1 箇所に集約したもの。 存在すれば
session_id をそのまま返し、 無ければ HTTPException(404) を投げる。
"""
import asyncio

import pytest
from fastapi import HTTPException


def _meta(sid):
    """A tab's record as the overview reads it (= it looks at the tier a tier tab was placed for)."""
    from backend._common.state import SessionDef
    return SessionDef(id=sid, agent_id="agent_a", title=sid, created_at=0)


def _setup_session(state, sid="ses_cfg"):
    from backend._common.state import StreamState
    state.sessions_meta[sid] = object()
    state.stream_states[sid] = StreamState()
    return sid


def test_build_sessions_overview_reflects_busy(isolated_state, monkeypatch):
    """全session overview payload が各 session の busy を反映する (= 案B)。 2 本とも会話の記録を持つ (= 動いたタブ。
    記録の無いタブは一覧が最初に起動する口座を出す)。"""
    from pathlib import Path

    import backend.jsonl.resolver as jsonl_resolver
    import backend.routes.chat as chat_routes
    from backend._common.state import StreamState
    monkeypatch.setattr(jsonl_resolver, "resolve_jsonl", lambda session_id, **_prefer: Path(f"/tmp/{session_id}.jsonl"))
    state = isolated_state
    state.sessions_meta.clear()
    state.stream_states.clear()
    state.agent_status.clear()
    # busy=True の session と busy=False の session
    state.sessions_meta["ses_a"] = _meta("ses_a")
    state.sessions_meta["ses_b"] = _meta("ses_b")
    state.stream_states["ses_a"] = StreamState(busy=True)
    state.stream_states["ses_b"] = StreamState(busy=False)
    state.agent_status["ses_a"] = {}
    state.agent_status["ses_b"] = {}

    ov = chat_routes._build_sessions_overview()
    account = {"account_id": None, "fallback_from": None, "account_pinned": False, "child_account": None,
               "parent_home": None, "account_on_wake": None,
               "list_in_other": None, "landed_at": None, "pin": None, "pin_folder": None}
    assert ov["ses_a"] == {"busy": True, "last_seen_at": None, "waiting_input": False, "tier": None, "asleep": False, "wake": None, "title": "ses_a", **account}
    assert ov["ses_b"] == {"busy": False, "last_seen_at": None, "waiting_input": False, "tier": None, "asleep": False, "wake": None, "title": "ses_b", **account}


def test_require_session_passes_for_known_id(isolated_state):
    import backend.routes.chat as chat_routes
    from backend._common import state

    sid = "ses_known"
    # require_session は membership だけ見る (= 値は何でもよい)
    state.sessions_meta[sid] = object()
    assert chat_routes.require_session(sid) == sid


def test_require_session_raises_404_for_unknown(isolated_state):
    import backend.routes.chat as chat_routes

    with pytest.raises(HTTPException) as exc:
        chat_routes.require_session("ses_does_not_exist")
    assert exc.value.status_code == 404


def test_mark_user_stopped_sets_flag_and_clears_busy(isolated_state):
    """/views/ws の stop メッセージで呼ばれる _mark_user_stopped が user_stopped=True を
    立て busy を False に強制する。"""
    import backend.routes.chat as chat_routes
    state = isolated_state
    sid = _setup_session(state)
    state.stream_states[sid].busy = True
    state.stream_states[sid].user_stopped = False

    assert chat_routes._mark_user_stopped(sid) is True
    assert state.stream_states[sid].user_stopped is True
    assert state.stream_states[sid].busy is False


def test_mark_user_stopped_returns_false_for_unknown_sid(isolated_state):
    """state が無い sid は False を返すだけで例外を出さない (= 多重 stop 耐性)。"""
    import backend.routes.chat as chat_routes
    state = isolated_state
    state.stream_states.pop("ses_orphan", None)
    assert chat_routes._mark_user_stopped("ses_orphan") is False


def test_is_session_viewed_via_views_by_conn(isolated_state):
    """views_by_conn に sid を持つ接続があれば is_session_viewed が True を返す。"""
    from backend._common.state import is_session_viewed, views_by_conn
    views_by_conn.clear()
    assert is_session_viewed("ses_x") is False
    views_by_conn["conn-uuid-1"] = "ses_x"
    try:
        assert is_session_viewed("ses_x") is True
        assert is_session_viewed("ses_other") is False
        # 別接続が消えれば false に戻る (= 切断で自動失効)
        del views_by_conn["conn-uuid-1"]
        assert is_session_viewed("ses_x") is False
    finally:
        views_by_conn.clear()


# --- backend-F-28 / crosscut-F-04: 3 分割後の互換 ---
def test_chat_router_includes_all_three_subrouters(isolated_state):
    """旧 chat.router 経由で list_sessions / status SSE / list_agents が全部到達できる
    (= 3 分割後も main.py の include は単一でよい互換)。

    fastapi 0.138+ では `include_router` の結果が `_IncludedRouter` wrapper になり
    `path` を直接持たないため、 1 段下の sub-router まで再帰して paths を集める
    (= 2026-06-29 fastapi 0.135 → 0.138 bump 時の test 互換修正)。
    """
    import backend.routes.chat as chat_routes
    paths: set[str] = set()
    for r in chat_routes.router.routes:
        path = getattr(r, "path", None)
        if path:
            paths.add(path)
        # fastapi 0.138+ では include_router の結果が `_IncludedRouter` wrapper、
        # 元の APIRouter を `.original_router` で公開する。 routes はそっち経由で展開。
        original = getattr(r, "original_router", None)
        sub_routes = getattr(original, "routes", None) if original is not None else None
        if sub_routes:
            for sub in sub_routes:
                sp = getattr(sub, "path", None)
                if sp:
                    paths.add(sp)
    assert "/sessions" in paths  # sessions.py
    assert "/sessions/{session_id}/seen" in paths  # overview.py (= 旧 status/stream は 2026-07-27 退役)
    assert "/agents" in paths  # accounts.py
    assert "/accounts" in paths


# --- 既定 account の解決 (= account_id を持たない古い session の所属) ---

def _write_accounts_config(tmp_path, monkeypatch, accounts):
    """conftest の autouse fixture と同じ作法で config を差し替える (= CONFIG_PATH +
    cache_clear)。 get_config 自体を lambda に置くと fixture の teardown が呼ぶ
    cache_clear で落ちる。"""
    import json  # noqa: PLC0415
    import backend._common.config as config_mod  # noqa: PLC0415
    cfg = tmp_path / "accounts-config.json"
    cfg.write_text(json.dumps({"accounts": accounts}), encoding="utf-8")
    monkeypatch.setattr(config_mod, "CONFIG_PATH", cfg)
    config_mod.get_config.cache_clear()
    return config_mod


def test_default_account_is_the_one_without_a_config_dir(tmp_path, monkeypatch):
    """account_id 未設定の session は既定 config dir を読む。 それと同じ場所を指す account
    (= env に CLAUDE_CONFIG_DIR を持たないもの) が「未設定と等価」。"""
    config_mod = _write_accounts_config(tmp_path, monkeypatch, {
        "work": {"display_name": "Work", "env": {"CLAUDE_CONFIG_DIR": "/somewhere"}},
        "personal": {"display_name": "Personal", "env": {}},
    })
    assert config_mod.default_account_id() == "personal"


def test_default_account_is_the_built_in_one_when_no_accounts_are_configured(tmp_path, monkeypatch):
    """`accounts` を書いていない設定では、 口座の一覧は既定の 1 つ (= personal)。 account_id 未設定の
    session が属するのもそれ (= 一覧と既定が同じ物を指す)。"""
    config_mod = _write_accounts_config(tmp_path, monkeypatch, None)
    assert list(config_mod.ACCOUNTS) == ["personal"]
    assert config_mod.default_account_id() == "personal"


def test_default_account_is_none_when_every_account_is_scoped(tmp_path, monkeypatch):
    config_mod = _write_accounts_config(tmp_path, monkeypatch, {
        "a": {"env": {"CLAUDE_CONFIG_DIR": "/a"}},
        "b": {"env": {"CLAUDE_CONFIG_DIR": "/b"}},
    })
    assert config_mod.default_account_id() is None


def test_accounts_endpoint_marks_the_default(tmp_path, monkeypatch):
    """/accounts は既定 account に印を付ける (= frontend が「所属なし」 を解決できるように)。"""
    import backend.routes.accounts as accounts_mod  # noqa: PLC0415
    _write_accounts_config(tmp_path, monkeypatch, {
        "personal": {"display_name": "Personal", "env": {}},
        "work": {"display_name": "Work", "env": {"CLAUDE_CONFIG_DIR": "/w"}},
    })
    out = accounts_mod.list_accounts()
    assert [(a["id"], a["is_default"]) for a in out] == [("personal", True), ("work", False)]


def test_agents_endpoint_carries_the_list_folder_only_where_one_is_written(tmp_path, monkeypatch):
    """/agents は、 一覧でタブを並べる folder (`list_folder`) を、 書いてあるエージェントにだけ付ける。 空や文字列で
    ない値は付けない (= 画面は自分の folder に並べる)。"""
    import json  # noqa: PLC0415
    import backend._common.config as config_mod  # noqa: PLC0415
    import backend.routes.accounts as accounts_mod  # noqa: PLC0415
    cfg = tmp_path / "agents-config.json"
    cfg.write_text(json.dumps({"agents": {
        "main": {"display_name": "Main"},
        "head": {"display_name": "Head", "list_folder": " main/Game/Heads "},
        "blank": {"list_folder": "  "},
        "odd": {"list_folder": ["main", "Game"]},
    }}), encoding="utf-8")
    monkeypatch.setattr(config_mod, "CONFIG_PATH", cfg)
    config_mod.get_config.cache_clear()
    assert accounts_mod.list_agents() == [
        {"id": "main", "display_name": "Main"},
        {"id": "head", "display_name": "Head", "list_folder": "main/Game/Heads"},
        {"id": "blank", "display_name": "BLANK"},
        {"id": "odd", "display_name": "ODD"},
    ]


def test_agents_endpoint_marks_the_agents_no_person_starts_a_conversation_with(tmp_path, monkeypatch):
    """/agents は、 子用 (= ほかのエージェントの child_agent) と program が聞く用 (= ask: true) に印を付け、 削らない。
    自分を child_agent に書いたエージェントには付けない。 `asked_by_program` は聞く用のうち子用でない物にだけ付く。"""
    import json  # noqa: PLC0415
    import backend._common.config as config_mod  # noqa: PLC0415
    import backend.routes.accounts as accounts_mod  # noqa: PLC0415
    cfg = tmp_path / "agents-config.json"
    cfg.write_text(json.dumps({"agents": {
        "main": {"child_agent": "main_sub"},
        "main_sub": {},
        "head": {"ask": True},
        "alone": {"child_agent": "alone", "ask": False},
        "lead": {"child_agent": "lead_sub"},
        "lead_sub": {"ask": True},
    }}), encoding="utf-8")
    monkeypatch.setattr(config_mod, "CONFIG_PATH", cfg)
    config_mod.get_config.cache_clear()
    assert accounts_mod.list_agents() == [
        {"id": "main", "display_name": "MAIN"},
        {"id": "main_sub", "display_name": "MAIN_SUB", "offered_for_new_tab": False},
        {"id": "head", "display_name": "HEAD", "offered_for_new_tab": False, "asked_by_program": True},
        {"id": "alone", "display_name": "ALONE"},
        {"id": "lead", "display_name": "LEAD"},
        {"id": "lead_sub", "display_name": "LEAD_SUB", "offered_for_new_tab": False},
    ]


# --- backend-F-44: demote_fork_to_normal helper ---
def test_demote_fork_to_normal_clears_resume_id_and_keeps_record(tmp_path, monkeypatch, isolated_state):
    """fork タブの resume_session_id を落とし、 会話の記録は残す。"""
    import backend._common.config as config_mod
    state = isolated_state
    monkeypatch.setattr(state, "save_sessions_meta", lambda: None)
    # 記録の在処を tmp_path に向ける (= 向けないと、 消す実装でも別の folder を見て試験が素通りする)
    monkeypatch.setattr(config_mod, "cwd_to_project_dir", lambda cwd, account_id=None: tmp_path)
    from backend._common.config import AGENTS
    aid = next(iter(AGENTS))
    parent = state.register_session(aid, title="P")
    fork = state.register_session(
        aid, title="P fork", parent_id=parent.id, resume_session_id="fake-claude-uuid",
    )
    fork_jsonl = tmp_path / "fake-claude-uuid.jsonl"
    fork_jsonl.write_text("{}\n", encoding="utf-8")
    out = state.demote_fork_to_normal(fork.id)
    assert out == "fake-claude-uuid"
    assert state.sessions_meta[fork.id].resume_session_id is None
    assert fork_jsonl.exists()


def test_demote_fork_to_normal_noop_for_regular_tab(monkeypatch, isolated_state):
    """通常タブ (= resume_session_id 無し) には何もしない (= None を返す)。"""
    state = isolated_state
    monkeypatch.setattr(state, "save_sessions_meta", lambda: None)
    from backend._common.config import AGENTS
    aid = next(iter(AGENTS))
    normal = state.register_session(aid, title="N")
    assert state.demote_fork_to_normal(normal.id) is None
    assert state.sessions_meta[normal.id].resume_session_id is None


def test_demote_fork_to_normal_unknown_sid_returns_none(isolated_state):
    """unknown sid は静かに None。 例外を出さない (= restart の defensive 経路保護)。"""
    state = isolated_state
    assert state.demote_fork_to_normal("ses_nonexistent") is None


# --- backend-F-27 / crosscut-F-27: jsonl resolver ---
def test_resolve_jsonl_live_delegates_to_runner(monkeypatch, isolated_state):
    """prefer="live" は pty_runner.jsonl_path_for_session に丸投げ。"""
    from pathlib import Path
    import backend.terminal.runner as pty_runner
    from backend.jsonl import resolver
    expected = Path("/tmp/fake.jsonl")
    monkeypatch.setattr(pty_runner, "jsonl_path_for_session", lambda sid: expected)
    assert resolver.resolve_jsonl("ses_x", prefer="live") is expected


def test_resolve_jsonl_project_dir_uses_account_aware_lookup(tmp_path, monkeypatch, isolated_state):
    """prefer="project_dir" は SessionDef.account_id を _cwd_to_project_dir に渡す。"""
    import backend.jsonl.jsonl_watcher as jsonl_watcher
    from backend.jsonl import resolver
    from backend._common.config import AGENTS
    state = isolated_state
    monkeypatch.setattr(state, "save_sessions_meta", lambda: None)
    aid = next(iter(AGENTS))
    sess = state.register_session(aid, title="S", account_id="personal")
    captured: dict = {}
    def _fake(cwd, account_id=None):
        captured["cwd"] = cwd
        captured["account_id"] = account_id
        return tmp_path
    monkeypatch.setattr(jsonl_watcher, "_cwd_to_project_dir", _fake)
    out = resolver.resolve_jsonl(sess.id, prefer="project_dir")
    assert out == tmp_path
    assert captured["account_id"] == "personal"


def test_resolve_jsonl_scan_returns_mtime_desc(tmp_path, monkeypatch, isolated_state):
    """prefer="scan" は project_dir 配下の jsonl を mtime desc で返す。"""
    import backend.jsonl.jsonl_watcher as jsonl_watcher
    from backend.jsonl import resolver
    from backend._common.config import AGENTS
    state = isolated_state
    monkeypatch.setattr(state, "save_sessions_meta", lambda: None)
    aid = next(iter(AGENTS))
    sess = state.register_session(aid, title="S")
    monkeypatch.setattr(jsonl_watcher, "_cwd_to_project_dir", lambda cwd, account_id=None: tmp_path)
    import os, time as _t
    a = tmp_path / "a.jsonl"; a.write_text("a"); os.utime(a, (1, 1))
    b = tmp_path / "b.jsonl"; b.write_text("b"); os.utime(b, (2, 2))
    c = tmp_path / "c.jsonl"; c.write_text("c"); os.utime(c, (3, 3))
    out = resolver.resolve_jsonl(sess.id, prefer="scan")
    assert [p.name for p in out] == ["c.jsonl", "b.jsonl", "a.jsonl"]


def test_resolve_jsonl_scan_empty_when_project_dir_missing(monkeypatch, isolated_state):
    """project_dir 解決不能 (= cwd 無設定 + live binding 無し) なら空 list。"""
    import backend.terminal.runner as pty_runner
    from backend.jsonl import resolver
    from backend._common.config import AGENTS
    state = isolated_state
    monkeypatch.setattr(state, "save_sessions_meta", lambda: None)
    aid = next(iter(AGENTS))
    sess = state.register_session(aid, title="S")
    monkeypatch.setattr(pty_runner, "jsonl_path_for_session", lambda sid: None)
    # AGENTS[aid].cwd は test conftest で home dir (= 実在) が入ってるので
    # 実在 dir に何も jsonl が無いケース = []
    import backend.jsonl.jsonl_watcher as jsonl_watcher
    monkeypatch.setattr(jsonl_watcher, "_cwd_to_project_dir",
                        lambda cwd, account_id=None: __import__("pathlib").Path("/no/such/dir/ever"))
    out = resolver.resolve_jsonl(sess.id, prefer="scan")
    assert out == []


def test_resolve_jsonl_unknown_prefer_raises(isolated_state):
    """typo 検出のため未知 prefer は ValueError。"""
    from backend.jsonl import resolver
    import pytest as _pytest
    with _pytest.raises(ValueError):
        resolver.resolve_jsonl("ses_x", prefer="bogus")  # type: ignore[arg-type]


# --- backend-F-09 / F-10: SSE diff + keep-alive comment ---
def test_build_sessions_overview_includes_last_seen_at(isolated_state):
    """last_seen_at が overview snapshot に乗る (= 既存仕様の構造的回帰防止)。"""
    import backend.routes.chat as chat_routes
    from backend._common.state import StreamState
    state = isolated_state
    state.sessions_meta.clear(); state.stream_states.clear(); state.agent_status.clear()
    state.session_last_seen_at.clear()
    state.sessions_meta["ses_a"] = _meta("ses_a")
    state.stream_states["ses_a"] = StreamState(busy=False)
    state.agent_status["ses_a"] = {}
    state.session_last_seen_at["ses_a"] = 1234.5
    ov = chat_routes._build_sessions_overview()
    assert ov["ses_a"]["last_seen_at"] == 1234.5


def test_rate_limits_tail_memoize_caches_within_ttl(monkeypatch, isolated_state):
    """F-56: 1 秒以内の 2 回目は file I/O を呼ばず cache を返す。"""
    import backend.routes.overview as overview_mod
    calls = {"n": 0}
    def _fake_tail():
        calls["n"] += 1
        return [{"account_id": "personal", "five_hour_pct": 10}]
    monkeypatch.setattr(overview_mod, "read_all_rate_limits_tail", _fake_tail)
    # cache を invalidate
    overview_mod._RATE_TAIL_CACHE = (0.0, [])
    a = overview_mod._read_rate_limits_tail_cached()
    b = overview_mod._read_rate_limits_tail_cached()
    assert a == b
    assert calls["n"] == 1  # 1 秒以内なら 1 回だけ I/O


def test_build_sessions_overview_ors_pane_working(isolated_state):
    """busy は JSONL 由来と画面スピナー (pane_working) の OR。 user_stopped は両者に優先。"""
    import backend.routes.chat as chat_routes
    from backend._common.state import StreamState
    state = isolated_state
    state.sessions_meta.clear()
    state.stream_states.clear()
    state.agent_status.clear()
    state.sessions_meta["ses_sp"] = _meta("ses_sp")
    state.sessions_meta["ses_stop"] = _meta("ses_stop")
    # JSONL 上は turn 終了済 (busy=False) でも、 スピナーが回っていれば busy=True
    state.stream_states["ses_sp"] = StreamState(busy=False, pane_working=True)
    # Stop 押下は スピナー観測より優先して False
    state.stream_states["ses_stop"] = StreamState(busy=True, pane_working=True, user_stopped=True)
    state.agent_status["ses_sp"] = {}
    state.agent_status["ses_stop"] = {}

    ov = chat_routes._build_sessions_overview()
    assert ov["ses_sp"]["busy"] is True
    assert ov["ses_stop"]["busy"] is False
