"""config.json の `extensions` の読み取りと GET /extensions の shape。

拡張の path は `/ext/<id>/` に固定で、 config は id / title / icon / view / https_port / urls を持つ。 不正な
1 件はその 1 件だけ捨て、 理由は起動時の warn に出る。 `https_port` は client と別の origin で配る port、
`urls` は枠に出す URL (= 全部のタブの分、 段ごとの分、 loopback で開いた画面の分)。
"""
from __future__ import annotations

import json
import logging

import pytest

import backend._common.config as config_mod
from backend._common.state import SessionDef, sessions_meta
from backend._generated import http_endpoints as http
from backend.accounts.tier_account_settings import tier_mark
from backend.routes.extensions import list_extensions

PERSONAL_URL = "https://host.example:3456/"
COMPANY_URL = "https://host.example:3457/"


def _write_config(tmp_path, monkeypatch, cfg):
    """conftest の autouse fixture と同じ作法で config を差し替える (= CONFIG_PATH + cache_clear)。"""
    path = tmp_path / "extensions-config.json"
    path.write_text(json.dumps(cfg), encoding="utf-8")
    monkeypatch.setattr(config_mod, "CONFIG_PATH", path)
    config_mod.get_config.cache_clear()


def test_no_extensions_key_means_empty(tmp_path, monkeypatch):
    _write_config(tmp_path, monkeypatch, {"agents": {}})
    assert list_extensions() == []


def test_empty_list_means_empty(tmp_path, monkeypatch):
    _write_config(tmp_path, monkeypatch, {"extensions": []})
    assert list_extensions() == []


def test_valid_entries_keep_config_order_and_derive_path(tmp_path, monkeypatch):
    _write_config(tmp_path, monkeypatch, {"extensions": [
        {"id": "notes", "title": "Notes", "icon": "📝"},
        {"id": "budget-2"},
    ]})
    assert list_extensions() == [
        {"id": "notes", "title": "Notes", "icon": "📝", "path": "/ext/notes/", "view": "band"},
        {"id": "budget-2", "title": "budget-2", "icon": "🧩", "path": "/ext/budget-2/", "view": "band"},
    ]


def test_an_extension_says_how_it_opens_and_a_band_is_the_default(tmp_path, monkeypatch, caplog):
    """`view` は band (= 既定) か page。 書き損じは拡張ごと捨てずに band で採用し、 指摘を warn に出す。"""
    _write_config(tmp_path, monkeypatch, {"agents": {"a": {}}, "extensions": [
        {"id": "reader", "view": "page"},
        {"id": "player", "view": "band"},
        {"id": "plain"},
        {"id": "typo", "view": "pgae"},
        {"id": "wrong-type", "view": 1},
    ]})
    assert [(e["id"], e["view"]) for e in list_extensions()] == [
        ("reader", "page"), ("player", "band"), ("plain", "band"), ("typo", "band"), ("wrong-type", "band"),
    ]
    with caplog.at_level(logging.WARNING):
        config_mod.validate_runtime_paths()
    said = [r.getMessage() for r in caplog.records if "config.extensions" in r.getMessage()]
    assert len(said) == 2
    assert "config.extensions[3]" in said[0] and "'pgae'" in said[0] and "band, page" in said[0]
    assert "config.extensions[4]" in said[1]


def test_invalid_entries_are_dropped_one_by_one(tmp_path, monkeypatch):
    """1 件の書き損じで他の拡張が消えない。 path を config に書いても無視される。"""
    _write_config(tmp_path, monkeypatch, {"extensions": [
        {"id": "Notes"},              # 大文字
        {"id": "../escape"},           # path を抜ける
        {"id": "-leading"},            # 先頭ハイフン
        {"id": "a" * 33},              # 33 文字
        {"title": "no id"},            # id 無し
        "notes",                       # dict でない
        {"id": "ok", "path": "/elsewhere/"},
        {"id": "ok", "title": "dup"},  # 重複
    ]})
    assert list_extensions() == [
        {"id": "ok", "title": "ok", "icon": "🧩", "path": "/ext/ok/", "view": "band"},
    ]


def test_non_list_value_is_ignored(tmp_path, monkeypatch):
    _write_config(tmp_path, monkeypatch, {"extensions": {"id": "notes"}})
    assert list_extensions() == []


def test_runtime_check_warns_each_dropped_entry(tmp_path, monkeypatch, caplog):
    _write_config(tmp_path, monkeypatch, {
        "agents": {"a": {}},
        "extensions": [{"id": "Bad"}, {"id": "good"}, {"id": "good"}],
    })
    with caplog.at_level(logging.WARNING, logger="backend._common.config"):
        config_mod.validate_runtime_paths()
    messages = [r.getMessage() for r in caplog.records]
    assert any("config.extensions[0] dropped: id must match" in m for m in messages)
    assert any("config.extensions[2] dropped: duplicate id 'good'" in m for m in messages)
    assert not any("extensions[1]" in m for m in messages)


def test_response_matches_the_contract(tmp_path, monkeypatch):
    _write_config(tmp_path, monkeypatch, {"extensions": [{"id": "notes", "title": "Notes", "icon": "📝"}]})
    for item in list_extensions():
        http.GetExtensionsResponseItem.model_validate(item)


def test_route_is_served_by_the_app(tmp_path, monkeypatch):
    """app に router が載っていて、 SPA の静的配信より先に当たる (= "/" mount に食われない)。"""
    from fastapi.testclient import TestClient  # noqa: PLC0415
    from backend.main import app  # noqa: PLC0415
    _write_config(tmp_path, monkeypatch, {"extensions": [{"id": "notes"}]})
    res = TestClient(app).get("/extensions")
    assert res.status_code == 200
    assert res.json() == [{"id": "notes", "title": "notes", "icon": "🧩", "path": "/ext/notes/", "view": "band"}]


def _tabs_in(monkeypatch, tiers: dict[str, str | None]):
    """The client's tabs, by id, each in the tier its claude was started in (None = not seen yet)."""
    for tab_id in list(sessions_meta):
        monkeypatch.delitem(sessions_meta, tab_id)
    for tab_id, tier in tiers.items():
        monkeypatch.setitem(sessions_meta, tab_id, SessionDef(id=tab_id, agent_id="a", title=tab_id, created_at=0, tier=tier))


def _board(urls):
    return {"extensions": [{"id": "board", "title": "Tasks", "view": "page", "urls": urls}]}


def test_a_tab_gets_the_url_of_its_tier_and_the_others_get_the_default(tmp_path, monkeypatch):
    _write_config(tmp_path, monkeypatch, _board(
        {"default": PERSONAL_URL, "tiers": {tier_mark("tiers/co"): COMPANY_URL}}))
    _tabs_in(monkeypatch, {"company": "tiers/co", "home": "tiers/own", "normal": "normal", "new": None})
    [board] = list_extensions()
    assert board["url"] == PERSONAL_URL
    assert board["tab_urls"] == {"company": COMPANY_URL}


def test_a_row_covers_the_tiers_in_its_folder_and_the_nearest_row_wins(tmp_path, monkeypatch):
    near = "https://host.example:3458/"
    _write_config(tmp_path, monkeypatch, _board({"default": PERSONAL_URL, "tiers": {
        tier_mark("tiers/co"): COMPANY_URL,
        tier_mark("tiers/co/tiers/lab"): near,
    }}))
    _tabs_in(monkeypatch, {
        "under": "tiers/co/tiers/app",
        "own-row": "tiers/co/tiers/lab",
        "deeper": "tiers/co/tiers/lab/tiers/x",
        "beside": "tiers/company",
    })
    [board] = list_extensions()
    assert board["tab_urls"] == {"under": COMPANY_URL, "own-row": near, "deeper": near}


def test_the_answer_names_no_tier(tmp_path, monkeypatch):
    mark = tier_mark("tiers/co")
    _write_config(tmp_path, monkeypatch, _board({"tiers": {mark: COMPANY_URL}}))
    _tabs_in(monkeypatch, {"t": "tiers/co"})
    said = json.dumps(list_extensions())
    assert "tiers/co" not in said and mark not in said
    for item in list_extensions():
        http.GetExtensionsResponseItem.model_validate(item)


def test_without_a_default_the_other_tabs_keep_the_extensions_own_page(tmp_path, monkeypatch):
    _write_config(tmp_path, monkeypatch, _board({"tiers": {tier_mark("tiers/co"): COMPANY_URL}}))
    _tabs_in(monkeypatch, {"company": "tiers/co", "home": "normal"})
    [board] = list_extensions()
    assert "url" not in board
    assert board["tab_urls"] == {"company": COMPANY_URL}


def test_taking_the_urls_line_out_gives_the_extensions_own_page_back(tmp_path, monkeypatch):
    _write_config(tmp_path, monkeypatch, {"extensions": [{"id": "board", "title": "Tasks", "view": "page"}]})
    _tabs_in(monkeypatch, {"company": "tiers/co"})
    assert list_extensions() == [
        {"id": "board", "title": "Tasks", "icon": "🧩", "path": "/ext/board/", "view": "page"},
    ]


def test_a_url_that_cannot_be_used_is_left_out_and_the_extension_stays(tmp_path, monkeypatch, caplog):
    good = tier_mark("tiers/co")
    bad = tier_mark("tiers/own")
    _write_config(tmp_path, monkeypatch, {"agents": {"a": {}}, "extensions": [
        {"id": "one", "urls": {"default": "javascript:alert(1)", "tiers": {
            good: COMPANY_URL, bad: "/ext/other/", "tiers/secret": PERSONAL_URL}}},
        {"id": "two", "urls": PERSONAL_URL},
        {"id": "three", "urls": {"default": "http://[", "tiers": []}},
    ]})
    _tabs_in(monkeypatch, {"company": "tiers/co", "own": "tiers/own", "secret": "tiers/secret"})
    one, two, three = list_extensions()
    assert "url" not in one and one["tab_urls"] == {"company": COMPANY_URL}
    assert "url" not in two and "tab_urls" not in two
    assert "url" not in three and "tab_urls" not in three
    with caplog.at_level(logging.WARNING):
        config_mod.validate_runtime_paths()
    said = [r.getMessage() for r in caplog.records if "config.extensions" in r.getMessage()]
    assert len(said) == 6
    assert not any("tiers/secret" in line for line in said)


def test_an_extension_with_its_own_port_says_the_port_and_its_local_address(tmp_path, monkeypatch):
    _write_config(tmp_path, monkeypatch, {"extensions": [
        {"id": "daw", "https_port": 8444, "urls": {"local": "http://127.0.0.1:8090/"}},
        {"id": "plain", "https_port": 8445},
    ]})
    daw, plain = list_extensions()
    assert (daw["path"], daw["https_port"], daw["local_url"]) == ("/ext/daw/", 8444, "http://127.0.0.1:8090/")
    assert plain["https_port"] == 8445 and "local_url" not in plain
    for item in (daw, plain):
        http.GetExtensionsResponseItem.model_validate(item)


@pytest.mark.parametrize("port", [443, 0, 65536, "8444", True, None, 8444.0])
def test_an_unusable_port_drops_the_extension_so_it_never_lands_on_the_clients_origin(
        tmp_path, monkeypatch, caplog, port):
    _write_config(tmp_path, monkeypatch, {"agents": {"a": {}}, "extensions": [
        {"id": "daw", "https_port": port}, {"id": "other"},
    ]})
    assert [e["id"] for e in list_extensions()] == ["other"]
    with caplog.at_level(logging.WARNING):
        config_mod.validate_runtime_paths()
    assert any("config.extensions[0] dropped: https_port" in r.getMessage() for r in caplog.records)


def test_a_local_address_that_cannot_be_used_or_has_no_port_is_left_out(tmp_path, monkeypatch, caplog):
    _write_config(tmp_path, monkeypatch, {"agents": {"a": {}}, "extensions": [
        {"id": "daw", "https_port": 8444, "urls": {"local": "/ext/daw/"}},
        {"id": "plain", "urls": {"local": "http://127.0.0.1:8090/"}},
    ]})
    daw, plain = list_extensions()
    assert daw["https_port"] == 8444 and "local_url" not in daw
    assert "local_url" not in plain
    with caplog.at_level(logging.WARNING):
        config_mod.validate_runtime_paths()
    said = [r.getMessage() for r in caplog.records if "config.extensions" in r.getMessage()]
    assert any("config.extensions[0].urls.local: it must be an http(s) address" in m for m in said)
    assert any("config.extensions[1].urls.local: only an extension with https_port" in m for m in said)
