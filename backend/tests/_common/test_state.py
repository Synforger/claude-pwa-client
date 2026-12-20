"""state.py の pure 関数 + SessionState 集約 + NotifyMode Enum の unit test。"""
import asyncio
import json

import pytest

from backend._common import state


def test_default_title_uses_display_name(monkeypatch):
    # 意図: AGENTS[id].display_name があればそれを base にして "<base>-<n>"
    monkeypatch.setattr(state, "_agents",
                        lambda: {"_test_agent": {"display_name": "Fake"}})
    assert state._default_title("_test_agent", 3) == "Fake-3"


def test_default_title_falls_back_to_upper(monkeypatch):
    # 意図: display_name 未定義は agent_id.upper() を base にする
    monkeypatch.setattr(state, "_agents", lambda: {"_test_tiny": {}})
    assert state._default_title("_test_tiny", 1) == "_TEST_TINY-1"


def test_default_title_unknown_agent_id():
    # 意図: AGENTS に無い id でも upper fallback (= migration 中の保険)
    assert state._default_title("_ghost_agent", 7) == "_GHOST_AGENT-7"


def test_session_def_notify_mode_default_and_serialization():
    sd = state.SessionDef(id="s1", agent_id="a", title="t", created_at=0)
    assert sd.notify_mode == "both"  # 既定
    assert sd.to_dict()["notify_mode"] == "both"


def test_set_notify_mode(monkeypatch):
    monkeypatch.setitem(state.sessions_meta, "s_notif",
                        state.SessionDef(id="s_notif", agent_id="a", title="t", created_at=0))
    monkeypatch.setattr(state, "save_sessions_meta", lambda: None)
    # 有効値は受理して反映
    assert state.set_notify_mode("s_notif", "banner") is True
    assert state.sessions_meta["s_notif"].notify_mode == "banner"
    assert state.set_notify_mode("s_notif", "off") is True
    assert state.sessions_meta["s_notif"].notify_mode == "off"
    # 不正値 / 未知 session は False、 既存値は保たれる
    assert state.set_notify_mode("s_notif", "soundonly") is False
    assert state.sessions_meta["s_notif"].notify_mode == "off"
    assert state.set_notify_mode("nope", "both") is False


# ============================================================================
# AgentStatus dataclass (= backend-F-16 / F-37 / F-38)
# ============================================================================

def test_agent_status_for_agent_picks_up_model(monkeypatch):
    monkeypatch.setattr(state, "_agents", lambda: {"a1": {"model": "Opus"}})
    s = state.AgentStatus.for_agent("a1")
    assert s.model == "Opus"
    # default は dataclass 1 箇所で定義されるので、 後段の to_dict() でも同値
    assert s.to_dict()["plan_mode"] is False
    assert s.to_dict()["tasks"] == []


def test_make_agent_status_returns_dict_with_all_keys(monkeypatch):
    monkeypatch.setattr(state, "_agents", lambda: {"a1": {"model": "Opus"}})
    d = state._make_agent_status("a1")
    # 旧 consumer 互換: plain dict が返って、 既知の key 全部が入っている
    expected_keys = {
        "ctx_pct", "ctx_window", "model", "plan_mode", "current_tool",
        "todos", "subagent", "pending_plan", "pending_permission", "mode",
        "permission_mode", "budget_used", "budget_total", "budget_remaining",
        "tasks",
    }
    assert set(d.keys()) == expected_keys
    assert d["model"] == "Opus"


def test_agent_status_to_dict_shares_list_reference():
    # list / dict field は to_dict() で同 object 共有 (= 旧 dict factory と同挙動)
    s = state.AgentStatus()
    d = s.to_dict()
    d["tasks"].append({"id": "1", "subject": "t"})
    # dataclass 側からも見える
    assert s.tasks == [{"id": "1", "subject": "t"}]


# ============================================================================
# NotifyMode Enum (= crosscut-F-20)
# ============================================================================

def test_notify_mode_enum_values_match_legacy_tuple():
    # 旧 wire format の "both" / "banner" / "off" を Enum value で保持し、
    # 旧 NOTIFY_MODES tuple は Enum value から導出する (= 後方互換)
    assert state.NOTIFY_MODES == ("both", "banner", "off")
    assert state.NotifyMode.BOTH.value == "both"
    assert state.NotifyMode.BANNER.value == "banner"
    assert state.NotifyMode.OFF.value == "off"


def test_set_notify_mode_accepts_enum(monkeypatch):
    monkeypatch.setitem(state.sessions_meta, "s_enum",
                        state.SessionDef(id="s_enum", agent_id="a", title="t", created_at=0))
    monkeypatch.setattr(state, "save_sessions_meta", lambda: None)
    # Enum を渡しても string に正規化して永続化する
    assert state.set_notify_mode("s_enum", state.NotifyMode.BANNER) is True
    assert state.sessions_meta["s_enum"].notify_mode == "banner"


# ============================================================================
# SessionState (= backend-F-07): lock + dict 共有 view
# ============================================================================

def test_register_session_creates_session_state(monkeypatch, tmp_path):
    monkeypatch.setattr(state, "_agents", lambda: {"a1": {"model": "Opus"}})
    monkeypatch.setattr(state, "SESSION_META_PATH", tmp_path / "meta.json")
    # 既存 dict と SessionState の参照共有確認のため、 既存 sid を全部退避
    backup = (
        dict(state.sessions_meta),
        dict(state.stream_states),
        dict(state.agent_status),
        dict(state.session_states),
    )
    try:
        state.sessions_meta.clear()
        state.stream_states.clear()
        state.agent_status.clear()
        state.session_states.clear()
        meta = state.register_session("a1", title="X")
        sid = meta.id
        s = state.get_session(sid)
        assert s is not None
        assert s.meta is state.sessions_meta[sid]            # 同 object
        assert s.stream is state.stream_states[sid]          # 同 object
        assert s.status is state.agent_status[sid]           # 同 object
        # SessionState.status を mutate すれば agent_status[sid] からも見える
        s.status["model"] = "Sonnet"
        assert state.agent_status[sid]["model"] == "Sonnet"
        # tmp_files も同 list 参照
        assert s.tmp_files is state.session_tmp_files[sid]
    finally:
        state.sessions_meta.clear(); state.sessions_meta.update(backup[0])
        state.stream_states.clear(); state.stream_states.update(backup[1])
        state.agent_status.clear(); state.agent_status.update(backup[2])
        state.session_states.clear(); state.session_states.update(backup[3])


def test_unregister_session_removes_session_state(monkeypatch, tmp_path):
    monkeypatch.setattr(state, "_agents", lambda: {"a1": {"model": "Opus"}})
    monkeypatch.setattr(state, "SESSION_META_PATH", tmp_path / "meta.json")
    backup = (
        dict(state.sessions_meta), dict(state.stream_states),
        dict(state.agent_status), dict(state.session_states),
    )
    try:
        state.sessions_meta.clear()
        state.stream_states.clear()
        state.agent_status.clear()
        state.session_states.clear()
        meta = state.register_session("a1")
        sid = meta.id
        assert state.get_session(sid) is not None
        assert state.unregister_session(sid) is True
        assert state.get_session(sid) is None
        assert sid not in state.session_states
    finally:
        state.sessions_meta.clear(); state.sessions_meta.update(backup[0])
        state.stream_states.clear(); state.stream_states.update(backup[1])
        state.agent_status.clear(); state.agent_status.update(backup[2])
        state.session_states.clear(); state.session_states.update(backup[3])


def test_session_state_lock_serializes_modifications(monkeypatch, tmp_path):
    """SessionState.lock 配下なら read-modify-write が atomic。 旧設計の
    `agent_status[sid]["tasks"]` の read-modify-write race を消す入口を担保する。

    pytest-asyncio が未導入なので、 asyncio.run で event loop を内側に閉じて
    同期 test として実装する (= dependency 追加を避ける)。"""
    monkeypatch.setattr(state, "_agents", lambda: {"a1": {"model": "Opus"}})
    monkeypatch.setattr(state, "SESSION_META_PATH", tmp_path / "meta.json")
    backup = (
        dict(state.sessions_meta), dict(state.stream_states),
        dict(state.agent_status), dict(state.session_states),
    )
    try:
        state.sessions_meta.clear()
        state.stream_states.clear()
        state.agent_status.clear()
        state.session_states.clear()
        meta = state.register_session("a1")
        sid = meta.id

        async def runner():
            s = state.get_session(sid)

            async def bump(n):
                async with s.lock:
                    cur = list(s.status["tasks"])
                    # わざと await を挟んで context switch を強制する (= race を露わにする)
                    await asyncio.sleep(0)
                    cur.append(n)
                    s.status["tasks"] = cur

            await asyncio.gather(*(bump(i) for i in range(50)))
            return list(s.status["tasks"])

        result = asyncio.run(runner())
        assert sorted(result) == list(range(50))
    finally:
        state.sessions_meta.clear(); state.sessions_meta.update(backup[0])
        state.stream_states.clear(); state.stream_states.update(backup[1])
        state.agent_status.clear(); state.agent_status.update(backup[2])
        state.session_states.clear(); state.session_states.update(backup[3])


def test_get_or_create_lock_for_unknown_sid_returns_lock():
    lk = state.get_or_create_lock("nope")
    assert isinstance(lk, asyncio.Lock)


def test_session_language_reads_the_settings_of_the_tab_account(monkeypatch, tmp_path):
    """タブの口座の設定の場所 (= projects の 1 つ上) から `language` を読む。"""
    from backend._common import prose_language
    monkeypatch.setattr(prose_language, "_cache", {})
    (tmp_path / "work" / "projects").mkdir(parents=True)
    (tmp_path / "work" / "settings.json").write_text('{"language": "日本語"}', encoding="utf-8")
    dirs = {"work": tmp_path / "work" / "projects", None: tmp_path / "personal" / "projects"}
    monkeypatch.setattr(state._config, "projects_dir_for_account", lambda account_id: dirs[account_id])
    monkeypatch.setitem(state.sessions_meta, "s_lang",
                        state.SessionDef(id="s_lang", agent_id="a", title="t", created_at=0, account_id="work"))
    assert state.session_language("s_lang") == "日本語"
    assert state.session_language("s_unknown") == ""


@pytest.mark.parametrize("agent_id, language", [("talks", "日本語"), ("asked", ""), ("asked_child", "日本語")])
def test_a_tab_a_program_asks_has_no_language_so_its_prose_is_never_folded(monkeypatch, tmp_path, agent_id, language):
    """program が聞くタブ (= `ask`、 子のタブ用でない agent) は、 口座の設定が日本語でも空。"""
    from backend._common import prose_language
    monkeypatch.setattr(prose_language, "_cache", {})
    (tmp_path / "settings.json").write_text('{"language": "日本語"}', encoding="utf-8")
    monkeypatch.setattr(state._config, "projects_dir_for_account", lambda account_id: tmp_path / "projects")
    agents = {"talks": {"child_agent": "asked_child"}, "asked": {"ask": True}, "asked_child": {"ask": True}}
    monkeypatch.setattr(state, "_agents", lambda: agents)
    monkeypatch.setitem(state.sessions_meta, "s_ask",
                        state.SessionDef(id="s_ask", agent_id=agent_id, title="t", created_at=0))
    assert state.session_language("s_ask") == language


def test_a_sleep_mark_is_stored_with_the_tab_and_shown_as_a_flag():
    mark = state.SleepMark(claude_sid="abc", record="/records/abc.jsonl", slept_at=9)
    sleeping = state.SessionDef(id="s1", agent_id="a", title="t", created_at=0, sleep=mark)
    awake = state.SessionDef(id="s2", agent_id="a", title="t", created_at=0)
    assert sleeping.to_dict()["sleep"] == mark.to_dict() and sleeping.to_dict()["asleep"] is True
    assert awake.to_dict()["sleep"] is None and awake.to_dict()["asleep"] is False


def test_a_sleep_mark_survives_a_restart_of_the_backend(monkeypatch, tmp_path):
    path = tmp_path / "session_meta.json"
    monkeypatch.setattr(state, "SESSION_META_PATH", path)
    monkeypatch.setattr(state, "_agents", lambda: {"a": {}})
    mark = state.SleepMark(claude_sid="abc", record="/records/abc.jsonl", slept_at=9, account_id="work")
    sleeping = state.SessionDef(id="s1", agent_id="a", title="t", created_at=0, account_id="work", sleep=mark)
    path.write_text(json.dumps([sleeping.to_dict()]))
    assert state._load_sessions_meta()["s1"].sleep == mark


def test_a_tab_reopens_a_sleeping_conversation_only_under_the_account_it_slept_in():
    mark = state.SleepMark(claude_sid="abc", record="/r/abc.jsonl", slept_at=9, account_id="work")
    tab = state.SessionDef(id="s1", agent_id="a", title="t", created_at=0, account_id="work", sleep=mark)
    assert tab.sleeping_claude_sid() == "abc"
    tab.account_id = "personal"
    assert tab.sleeping_claude_sid() is None
    assert state.SessionDef(id="s2", agent_id="a", title="t", created_at=0).sleeping_claude_sid() is None


def test_the_fingerprint_of_a_childs_top_page_survives_a_restart_of_the_backend(monkeypatch, tmp_path):
    path = tmp_path / "meta.json"
    monkeypatch.setattr(state, "SESSION_META_PATH", path)
    monkeypatch.setattr(state, "_agents", lambda: {"agent_a": {}})
    child = state.SessionDef(id="s1", agent_id="agent_a", title="kid", created_at=1, child=True, top_page_sha="ab" * 32)
    plain = state.SessionDef(id="s2", agent_id="agent_a", title="plain", created_at=1)
    assert child.to_dict()["top_page_sha"] == "ab" * 32 and plain.to_dict()["top_page_sha"] is None
    path.write_text(json.dumps([child.to_dict(), plain.to_dict()]))
    loaded = state._load_sessions_meta()
    assert loaded["s1"].top_page_sha == "ab" * 32 and loaded["s2"].top_page_sha is None


def test_the_kept_messages_with_their_senders_and_the_mark_of_the_typing_survive_a_restart_of_the_backend(monkeypatch, tmp_path):
    from backend._common.kept_head_mark import KeptHeadMark
    path = tmp_path / "meta.json"
    monkeypatch.setattr(state, "SESSION_META_PATH", path)
    monkeypatch.setattr(state, "_agents", lambda: {"agent_a": {}})
    mark = KeptHeadMark(text_sha="ab" * 32, path="/records/c.jsonl", pos=40, at=7.5)
    tab = state.SessionDef(id="s1", agent_id="agent_a", title="t", created_at=1, kept_messages=["one", "two"],
                           kept_senders=["s9", None], kept_times=[3.0, 4.0], kept_head_typed=mark)
    path.write_text(json.dumps([tab.to_dict()]))
    loaded = state._load_sessions_meta()["s1"]
    assert (loaded.kept_messages, loaded.kept_senders, loaded.kept_times, loaded.kept_head_typed) == (
        ["one", "two"], ["s9", None], [3.0, 4.0], mark)


def test_a_queue_that_an_older_version_wrote_is_read_with_no_senders_and_no_mark(monkeypatch, tmp_path):
    path = tmp_path / "meta.json"
    monkeypatch.setattr(state, "SESSION_META_PATH", path)
    monkeypatch.setattr(state, "_agents", lambda: {"agent_a": {}})
    old = {key: value for key, value in state.SessionDef(id="s1", agent_id="agent_a", title="t", created_at=1,
                                                       kept_messages=["one", "two"]).to_dict().items()
           if key not in ("kept_senders", "kept_times", "kept_head_typed")}
    path.write_text(json.dumps([old]))
    loaded = state._load_sessions_meta()["s1"]
    assert loaded.kept_messages == ["one", "two"] and loaded.kept_senders == [None, None]
    assert len(loaded.kept_times) == 2 and loaded.kept_head_typed is None


def test_a_record_that_an_older_version_marked_with_deck_fork_is_read_and_the_mark_is_not_written_again(monkeypatch, tmp_path):
    path = tmp_path / "meta.json"
    monkeypatch.setattr(state, "SESSION_META_PATH", path)
    monkeypatch.setattr(state, "_agents", lambda: {"agent_a": {}})
    old = {**state.SessionDef(id="s1", agent_id="agent_a", title="t", created_at=1).to_dict(), "deck_fork": "personal:7"}
    path.write_text(json.dumps([old]))
    loaded = state._load_sessions_meta()["s1"]
    assert loaded.title == "t" and "deck_fork" not in loaded.to_dict()


def test_holding_a_tab_on_its_account_tells_the_open_lists(isolated_state, monkeypatch):
    # 意図: 別の端末で口座への固定の印を変えた時、 開いている一覧の札が次の通知を待たずに変わる (= overview)
    state.sessions_meta["s1"] = state.SessionDef(id="s1", agent_id="a", title="t", created_at=0)
    told = []
    monkeypatch.setattr(state.sessions_overview, "notify", lambda: told.append(1))
    assert state.set_account_pinned("s1", True) is True
    assert state.sessions_meta["s1"].account_pinned is True
    assert told == [1]
    assert state.set_account_pinned("ses_unknown", True) is False
    assert told == [1]


# --- atomic_write_text ---------------------------------------------------------------------------------------


def test_atomic_write_text_replaces_the_file_and_leaves_no_temporary_file(tmp_path):
    target = tmp_path / "data.json"
    state.atomic_write_text(target, "one")
    state.atomic_write_text(target, "two")
    assert target.read_text() == "two" and [p.name for p in tmp_path.iterdir()] == ["data.json"]


def test_two_writers_of_one_path_do_not_share_a_temporary_file(tmp_path):
    """Each write has a temporary file of its own name (pid and uuid): a second write that starts while the first is
    between its write and its rename must not overwrite or take away the first one's file."""
    import threading

    target = tmp_path / "data.json"
    names: list[str] = []
    real_replace = state.os.replace

    def watching_replace(source, destination):
        names.append(source.name)
        real_replace(source, destination)

    results = []

    def write(content: str) -> None:
        try:
            state.atomic_write_text(target, content * 200_000)
            results.append(None)
        except BaseException as error:  # noqa: BLE001 (= the test reports what a writer raised)
            results.append(error)

    state.os.replace = watching_replace
    try:
        threads = [threading.Thread(target=write, args=(letter,)) for letter in "abcdefgh"]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
    finally:
        state.os.replace = real_replace
    assert results == [None] * 8 and len(set(names)) == 8
    assert len(set(target.read_text())) == 1             # one writer's whole content, never a mixture
    assert [p.name for p in tmp_path.iterdir()] == ["data.json"]


def test_a_write_that_fails_leaves_no_temporary_file_and_the_old_content(tmp_path, monkeypatch):
    target = tmp_path / "data.json"
    target.write_text("kept")

    def broken(source, destination):
        raise OSError("disk full")

    monkeypatch.setattr(state.os, "replace", broken)
    try:
        state.atomic_write_text(target, "new")
    except OSError:
        pass
    else:
        raise AssertionError("the failure must reach the caller")
    assert target.read_text() == "kept" and [p.name for p in tmp_path.iterdir()] == ["data.json"]
