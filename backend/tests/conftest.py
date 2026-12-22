"""pytest 共通 setup。

- repo root を sys.path に注入することで、 test ファイル側で
  `from backend.usage.usage import _parse_reset` のように backend package
  経由で import できるようにする。
- `isolated_state` fixture: state.py の module-level dict を test 内で安全に
  mutate するための snapshot / restore 仕組み。 第一弾の pure 関数 test では
  実質出番ないが、 register_session 等 global state を触る test 群で必須になる。
"""
import copy
import json
import os
import pathlib
import sys
import tempfile

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT))

# 次の 3 つ (= log の folder・利用者の置き場・tmux の socket) は run ごとの使い捨てにする。 pytest-xdist で並べた run では、
# worker は controller が決めた値を環境変数として継ぐので、 そのままだと全 worker が 1 つの tmux server・folder を分け合い、
# 同じ名前の session や file を触る試験どうしがぶつかる。 そこで controller が決めた物は worker が自分の物に決め直し、
# 外から渡された名前 (= 渡した人の物) だけを継ぐ。 controller が決めた名前は `_MADE_BY_RUN` に控える。
_MADE_BY_RUN = "CPC_TEST_MADE_BY_RUN"


def _is_given_from_outside(name: str) -> bool:
    """`name` を、 この run を起こした人が渡したか (= controller が決めた物を worker が継いだだけの時は渡されていない)。"""
    made_by_controller = "PYTEST_XDIST_WORKER" in os.environ and name in os.environ.get(_MADE_BY_RUN, "").split(",")
    return name in os.environ and not made_by_controller


def _decide_own(name: str, value: str) -> bool:
    """`name` が外から渡されていなければ、 この process 自身の `value` に決めて控える。 決めたら True。"""
    if _is_given_from_outside(name):
        return False
    os.environ[name] = value
    made = set(filter(None, os.environ.get(_MADE_BY_RUN, "").split(",")))
    os.environ[_MADE_BY_RUN] = ",".join(sorted(made | {name}))
    return True


# test の log は使い捨ての folder に出す。 backend.main は import した時点で repo の logs/ に
# rotating handler を付けるので、 これが無いと test がわざと起こす例外 (= "pump boom" 等) が
# 動いている backend の backend.error.log に混ざる。 backend を import する前に決める。
_decide_own("CPC_LOGS_DIR", tempfile.mkdtemp(prefix="cpc-test-logs-"))
# 利用者の置き場 (= 既定は HOME の下) も使い捨てにする。 これが無いと、 test を回した人の HOME に
# folder が出来て、 お気に入りの test が本物の一覧を書き換える。 これも backend を import する前に決める。
_decide_own("CPC_USER_DIR", tempfile.mkdtemp(prefix="cpc-test-user-"))
# 器の根も外す。 根の下の置き場は上の 2 つより強いので、 器の中の機械で回すと test が本物の置き場を読む。
# 根の振る舞いを確かめる test は、 自分で根を渡す。
os.environ.pop("AGENT_PLATFORM_ROOT", None)
# tmux の socket も使い捨てにする。 `CPC_TMUX_SOCKET` が無いと、 backend は `-L` を付けずに tmux を呼び、 タブの中で流せば `$TMUX` の
# 指す本番の socket を掴む。 そこへタブを起こす経路に届いた試験が session を作る (= 本番の tmux に
# `pwa-` の session が残る)。 これも backend を import する前に決める。 外から渡された名前は、 渡した人の物なので片付けない。
_TMUX_SOCKET_NAME = f"cpc-test-{os.getpid()}"
_OWN_TMUX_SOCKET = _TMUX_SOCKET_NAME if _decide_own("CPC_TMUX_SOCKET", _TMUX_SOCKET_NAME) else None

import backend._common.config as _config_mod  # noqa: E402  (= 上の 3 つを決めた後で読む)

# `backend._common.config` が自分で定義している名前。 これ以外 (= AGENTS 等) は、 読むたびに設定から作って配られる。
_CONFIG_OWN_NAMES = frozenset(vars(_config_mod))


def drop_shadowed_config_names() -> list[str]:
    """設定から配られる名前に被さった実体の属性を取り除き、 取り除いた名前を返す。

    `monkeypatch.setattr(backend._common.config, "AGENTS", ...)` は、 後始末で「元の値」 を実体の属性として書き戻す
    (= 元は属性ではなく、 読んだ時に設定から作られた値)。 残ると、 以後の test は設定を差し替えても
    その古い値を読む (= 1 本で回すと通り、 全体で回すと落ちる)。"""
    shadowed = sorted(set(vars(_config_mod)) - _CONFIG_OWN_NAMES)
    for name in shadowed:
        delattr(_config_mod, name)
    return shadowed


# --- minimum config fixture (= test では本物の backend/config.json を使わない) ---
# 2026-06-21 (finding backend-F-36): config.py の遅延化に伴い、 test では
# CONFIG_PATH を仮 file に向けて `get_config()` の lru_cache を毎 test 初期化する。
# これで個人 worktree / CI / sub-agent worktree でも本物の設定無しに collection
# が通る (= 旧版は import 時 open で全 test が落ちていた)。
_TEST_CONFIG = {
    "agents": {
        "agent_a": {
            "cwd": str(pathlib.Path.home()),
            "model": "Opus",
            "display_name": "Agent A",
            "launch_alias": "agent_a",
        },
    },
    "accounts": {"personal": {"display_name": "個人", "env": {}}},
    "claude_path": "/usr/bin/true",
    "cors_allow_origins": [],
    # a folder that is not there declares no book, so a tab placed in a test makes no row in the developer's books
    "deck_books_dir": "/nonexistent/deck-books",
}


@pytest.fixture(autouse=True)
def _stub_config(monkeypatch, tmp_path_factory):
    """全 test に minimum config を注入する。 個別 test が独自値を必要とする
    場合は `monkeypatch.setattr(backend._common.config, "get_config", lambda: {...})` で
    上書きする (= autouse 後に local fixture が走るので問題なし)。"""
    cfg_dir = tmp_path_factory.mktemp("backend_config")
    cfg_path = cfg_dir / "config.json"
    cfg_path.write_text(json.dumps(_TEST_CONFIG))
    import backend._common.config as config_mod

    # 前の test が残した物を、 この test が読む前に取り除く (= monkeypatch の後始末はこの fixture の後に走る)。
    drop_shadowed_config_names()
    monkeypatch.setattr(config_mod, "CONFIG_PATH", cfg_path)
    config_mod.get_config.cache_clear()
    yield
    config_mod.get_config.cache_clear()


def assembled_page_app():
    """The page app (`backend.routes.files.page_app`) as the backend serves it, with the middleware `backend/main.py` adds.

    Importing `backend.main` adds operator_door and request_origin to the page app, and Starlette fixes an app's
    middleware at its first request and refuses one added later. A test that sent a request to the page app before
    anything imported main made the next test of the same process that imports main fail with `Cannot add middleware
    after an application has started`, so the run was red or green by the order of its tests (pytest-xdist's split and
    the files a change selects both move that order). A test that sends a request to the page app takes it from here,
    not from `files.page_app`."""
    import backend.main  # noqa: F401, PLC0415  (the import is what adds the page app's middleware)
    from backend.routes import files  # noqa: PLC0415

    return files.page_app


@pytest.fixture(autouse=True)
def _page_app_is_not_started_before_main():
    """Fail the test that sent the first request to the page app before anything imported `backend.main`.

    Without this the failure shows only in the next test that imports main, and only when the run puts them in that
    order; here it shows in the test that started the page app, every time. See `assembled_page_app`."""
    yield
    files = sys.modules.get("backend.routes.files")
    page_app = getattr(files, "page_app", None)
    if page_app is not None and page_app.middleware_stack is not None and "backend.main" not in sys.modules:
        pytest.fail("this test sent a request to the page app before anything imported backend.main; "
                    "take the app from assembled_page_app() so that main adds its middleware first", pytrace=False)


@pytest.fixture(autouse=True)
def _isolated_sent_keys(monkeypatch, tmp_path_factory):
    """The backend's dedup keeps typed send keys in a file under the data folder: point it at a folder of the test."""
    from backend.terminal import send_dedup as send_dedup_mod
    from backend.terminal import sent_keys_store

    monkeypatch.setattr(sent_keys_store, "SENT_KEYS_PATH", tmp_path_factory.mktemp("sent_keys") / "sent_keys.txt")
    send_dedup_mod.send_dedup.reset()
    yield
    send_dedup_mod.send_dedup.reset()


@pytest.fixture(autouse=True)
def _isolated_list_pins(monkeypatch, tmp_path_factory):
    """The pins of the conversation list are kept in a file under the data folder: point it at a folder of the test, with
    no pins to start from."""
    from backend._common import list_pins

    monkeypatch.setattr(list_pins, "LIST_PINS_PATH", tmp_path_factory.mktemp("list_pins") / "list_pins.json")
    monkeypatch.setattr(list_pins, "_pins", {})


@pytest.fixture(autouse=True)
def _no_queued_operator_send(monkeypatch):
    """The person's send door remembers, per tab id and for the backend's life, when it last queued the operator's words
    into a turn (`terminal/routes.py`), and the rollover door refuses while they are on their way: start every test with
    none, so that a test's send never reaches another test's door."""
    from backend.terminal import routes as terminal_routes

    monkeypatch.setattr(terminal_routes, "_person_queued_at", {})


@pytest.fixture
def agent_folder(monkeypatch, tmp_path):
    """The folder of `agent_a` (= the agent every test tab runs), under the test's own tmp folder."""
    import backend._common.config as config_mod

    folder = tmp_path / "agent"
    folder.mkdir()
    cfg_path = tmp_path / "agent-config.json"
    cfg_path.write_text(json.dumps({**_TEST_CONFIG, "agents": {"agent_a": {**_TEST_CONFIG["agents"]["agent_a"], "cwd": str(folder)}}}))
    monkeypatch.setattr(config_mod, "CONFIG_PATH", cfg_path)
    config_mod.get_config.cache_clear()
    yield folder
    config_mod.get_config.cache_clear()


@pytest.fixture
def a_tab(isolated_state, agent_folder, monkeypatch):
    """One tab of the test agent (= the tab a backend-issued id belongs to)."""
    monkeypatch.setattr(isolated_state, "save_sessions_meta", lambda: None)
    return isolated_state.register_session("agent_a", title="A")


@pytest.fixture
def api_env(tmp_path, monkeypatch):
    """A configuration that declares one API tab (`support-bot`, its record under the test's folder) and one wallet (`api`,
    its spend file under it), read by the backend, with a stream that has looked at nothing yet. → the paths and the id."""
    from types import SimpleNamespace  # noqa: PLC0415

    from backend.api_tabs import api_tab_table, sources, stream  # noqa: PLC0415
    from backend.tests.api_tabs.samples import TAB_ID, write_config  # noqa: PLC0415

    record = tmp_path / "conversations" / "support-bot.jsonl"
    record.parent.mkdir()
    spend = tmp_path / "spend.json"
    config_path = tmp_path / "api-config.json"
    monkeypatch.setattr(_config_mod, "CONFIG_PATH", config_path)
    env = SimpleNamespace(record=record, spend=spend, config_path=config_path, tab_id=TAB_ID)
    write_config(env,
                 api_accounts={"api": {"display_name": "API", "spend": str(spend)}},
                 api_tabs={"support-bot": {"title": "Support bot", "agent_id": "agent_a", "account": "api",
                                         "record": str(record)}})
    stream.__init__()                                   # a stream that has looked at nothing yet
    sources.__init__()                                  # and no source file read yet
    api_tab_table._loaded = (None, -1, api_tab_table.ApiTabTable([], [], []))
    yield env
    _config_mod.get_config.cache_clear()
    stream.__init__()
    sources.__init__()
    api_tab_table._loaded = (None, -1, api_tab_table.ApiTabTable([], [], []))


# state.py の module-level に存在する dict 群。
_STATE_GLOBALS = (
    "agent_status",
    "sessions_meta",
    "stream_states",
    "calls_by_conn",
)


@pytest.fixture(autouse=True)
def isolated_peer_files(monkeypatch, tmp_path):
    """The records about other machines (`backend/peers/`) go to a folder of the test's own: a test that sends to a peer
    must not leave a kept message or an id in the developer's data folder, nor ask the developer's tailnet."""
    from types import SimpleNamespace

    from backend.peers import decided_store, outbox_store, peer_health, peer_health_store, said_store, seen_message_ids

    # the tailnet is not asked: a test that wants an answer from it sets `peer_health.tailnet_peers` itself
    monkeypatch.setattr(peer_health, "tailnet_peers",
                        SimpleNamespace(peer_status=lambda address: {"online": None, "last_seen": None}))
    monkeypatch.setattr(peer_health_store, "PEER_HEALTH_PATH", tmp_path / "peer_health.json")
    monkeypatch.setattr(outbox_store, "PEER_OUTBOX_DIR", tmp_path / "peer_outbox")
    monkeypatch.setattr(seen_message_ids, "SEEN_MESSAGE_IDS_PATH", tmp_path / "seen_message_ids.json")
    monkeypatch.setattr(said_store, "PEER_SAID_DIR", tmp_path / "peer_said")
    monkeypatch.setattr(decided_store, "PEER_DECIDED_DIR", tmp_path / "peer_decided")


@pytest.fixture(autouse=True)
def isolated_session_history(monkeypatch, tmp_path):
    """終わった会話の控え (= backend/jsonl/history.py) を test ごとの tmp に向ける。

    画面へ流す会話の並び (= backend/jsonl/chain.py) がこれを読むので、 実機の控えが混ざると流し直しの
    中身が開発者の機械に依存する。 セッション終了を通る test が実機の控えへ書く事も、 ここで止まる。"""
    from backend.jsonl import history

    monkeypatch.setattr(history, "SESSION_HISTORY_PATH", tmp_path / "session_history.json")


@pytest.fixture
def isolated_state(monkeypatch, tmp_path):
    """state.py の global dict を deepcopy で snapshot → test 退場時に復元。
    test 間で global state が漏れて偽の pass/fail を起こさないための保険。

    あわせて永続化先 SESSION_META_PATH を tmp_path に飛ばす。 個別 test の
    monkeypatch では救えないケース (= chat_routes 側が `from backend._common.state import
    save_sessions_meta` で bind した参照を呼ぶと state 属性差し替えを素通りする)
    があり、 実機 backend/session_meta.json に test 用の "Chat" / "Chat fork" が
    書き込まれて UI ドロワーにゴーストタブが残る事故が起きた (2026-06-04 観測)。
    永続化先そのものを tmp に向けることで bind 経路に関係なく実機を汚さない。"""
    from backend._common import paths, state

    monkeypatch.setattr(state, "SESSION_META_PATH", tmp_path / "session_meta.json")
    # Deck keeps what it told the tabs in a file of the data folder (`doors/change_notice.py`, read through `paths.DATA_DIR` when it is used): a test that reads `mine` must not write the real one.
    monkeypatch.setattr(paths, "DATA_DIR", tmp_path / "data")
    snapshots = {name: copy.deepcopy(getattr(state, name)) for name in _STATE_GLOBALS}
    # sessions_meta は import 時に実 session_meta.json から読み込まれる唯一の disk 由来
    # global。 snapshot 復元だけだと test 中は実機の prod セッションが居座り、 全 sid を
    # 走査する経路 (= /jsonl/stream/all の接続時 prompt_state snapshot) が開発者ごとの
    # 実セッション数に依存して pass/fail する (= 環境依存 flake)。 clean slate を渡す
    # ために snapshot 後にクリアする (= 退場時は上の restore で実データに戻る)。
    state.sessions_meta.clear()
    yield state
    for name, snap in snapshots.items():
        live = getattr(state, name)
        live.clear()
        live.update(snap)


@pytest.fixture(scope="session", autouse=True)
def own_tmux_socket_is_removed():
    """この run が決めた tmux の socket (= 上の `_OWN_TMUX_SOCKET`) の server を、 run の終わりに止めて socket の file を消す
    (`kill-server` は file を残す)。 server が起きていない時は何もしない。"""
    yield
    if _OWN_TMUX_SOCKET is None:
        return
    import subprocess  # noqa: PLC0415
    tmux = ["tmux", "-L", _OWN_TMUX_SOCKET]
    try:
        asked = subprocess.run([*tmux, "display-message", "-p", "#{socket_path}"], capture_output=True, timeout=30)
        if asked.returncode != 0:
            return
        subprocess.run([*tmux, "kill-server"], capture_output=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return
    socket_path = asked.stdout.decode().strip()
    if socket_path:
        pathlib.Path(socket_path).unlink(missing_ok=True)


def pytest_sessionfinish(session, exitstatus):
    """後始末されていない non-daemon スレッドを名前で報告する。

    残ると **pytest 本体が終わってもプロセスが exit できない**。 2026-08-03 に全 759 件が
    8 秒で緑なのにプロセスが 2 時間終わらず、 CI が固まったように見えた実害がある
    (= 真因は test_unified_stream の event loop を 1 tick 回さずに閉じていたこと、
    anyio の worker を止める done callback が call_soon 止まりで実行されなかった)。
    fail はさせない (= 生成経路が増えるたびに赤くなると本題の失敗が埋もれる)。 数が増えたら
    この行を手掛かりに、 その worker を起こした loop の閉じ方を疑う。
    """
    import threading
    leaked = [
        t for t in threading.enumerate()
        if t is not threading.main_thread() and not t.daemon and t.is_alive()
    ]
    if leaked:
        names = ", ".join(sorted({t.name for t in leaked}))
        print(f"\n[threads] {len(leaked)} non-daemon thread(s) still alive: {names}")
