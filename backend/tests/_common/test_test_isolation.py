"""test が動いている backend の file を書かないことと、 前の test の設定を引きずらないことの確認。

test は backend.main を import するだけで log handler を付ける。 その先が repo の logs/ だと、
test がわざと起こす例外が本番の backend.error.log に混ざる (= conftest.py が CPC_LOGS_DIR を
使い捨ての folder に向けている)。 tmux も同じで、 本番の socket に session を作らない (= 試験の run ごとの socket)。
xdist で並べた run では、 worker ごとに決める (= 同じ tmux server や folder を分け合わない)。
"""
import logging
import pathlib

from backend._common import paths

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent.parent


def test_logs_go_to_a_throwaway_folder_not_the_repository():
    assert paths.LOGS_DIR != REPO_ROOT / "logs"
    assert REPO_ROOT not in paths.LOGS_DIR.parents


def test_tmux_is_called_on_a_socket_of_the_run_and_not_the_default_one():
    from backend.terminal import runner
    assert runner.TMUX_SOCKET_NAME and runner.tmux_base_argv()[-2:] == ["-L", runner.TMUX_SOCKET_NAME]


def test_no_log_handler_writes_into_the_repository():
    import backend.main  # noqa: F401  (= handler を付けるのは import した時)
    files = [pathlib.Path(h.baseFilename) for lg in (logging.getLogger(), logging.getLogger("uvicorn.access"))
             for h in lg.handlers if isinstance(h, logging.FileHandler)]
    assert files, "backend.main attached no file handler"
    assert all(REPO_ROOT not in f.parents for f in files), files


def test_a_config_name_left_behind_as_a_real_attribute_is_dropped():
    """monkeypatch の後始末が残す形 (= 設定から配られる名前に、 実体の属性が被さる) を作って、 取り除かれるのを見る。"""
    import backend._common.config as config
    from backend.tests.conftest import drop_shadowed_config_names
    config.AGENTS = {"left_behind": {}}
    assert drop_shadowed_config_names() == ["AGENTS"]
    assert "left_behind" not in config.AGENTS
    assert drop_shadowed_config_names() == []


def test_a_patched_config_name_does_not_reach_the_next_test_1_of_2(monkeypatch):
    import backend._common.config as config
    monkeypatch.setattr(config, "AGENTS", {"patched": {}})
    assert "patched" in config.AGENTS


def test_a_patched_config_name_does_not_reach_the_next_test_2_of_2():
    import backend._common.config as config
    assert "patched" not in config.AGENTS
    assert "AGENTS" not in vars(config)


def test_a_parallel_worker_decides_its_own_what_the_controller_decided_and_keeps_what_the_person_gave(monkeypatch):
    """pytest-xdist の worker は controller の環境変数を継ぐ。 controller が決めた tmux の socket・folder を worker が分け合わず、
    run を起こした人が渡した物だけを継ぐ。"""
    from backend.tests import conftest

    monkeypatch.setenv("CPC_TMUX_SOCKET", "controllers")
    monkeypatch.setenv("CPC_USER_DIR", "given")
    monkeypatch.setenv(conftest._MADE_BY_RUN, "CPC_TMUX_SOCKET,CPC_LOGS_DIR")
    monkeypatch.setenv("PYTEST_XDIST_WORKER", "gw0")
    assert not conftest._is_given_from_outside("CPC_TMUX_SOCKET")   # controller's: the worker decides its own
    assert conftest._is_given_from_outside("CPC_USER_DIR")          # the person's: kept
    monkeypatch.delenv("PYTEST_XDIST_WORKER")
    assert conftest._is_given_from_outside("CPC_TMUX_SOCKET")       # a run in one process has no controller to share with
    monkeypatch.setenv("PYTEST_XDIST_WORKER", "gw0")
    monkeypatch.delenv("CPC_USER_DIR")
    assert not conftest._is_given_from_outside("CPC_USER_DIR")      # nothing set: the worker decides
