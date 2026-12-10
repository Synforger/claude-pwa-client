"""拡張 (= 別 repo のアプリ) の一覧 endpoint。

- GET /extensions : config.json の `extensions` を検証済みの形で返す

本体は拡張の中身を知らない。 返すのは名前・アイコン・置き場 (= `/ext/<id>/`) と、 config が `urls` を
持つ拡張ではその URL (= 全部のタブの物と、 段の行が当たるタブの物)。 拡張への経路は Tailscale Serve が
持つ (= backend は proxy しない)。 届くかどうかの判定は frontend が各 path に HEAD を投げて行う
(= URL を持つ拡張は判定せずに出す)。
"""
from __future__ import annotations

from fastapi import APIRouter

from backend._common.config import extensions
from backend._common.state import sessions_meta
from backend.accounts.tier_account_settings import _tiers_holding, tier_mark
from backend.terminal.tab_tier import tab_tier

router = APIRouter()


@router.get("/extensions")
def list_extensions():
    """拡張の一覧を config の順で返す。 未設定なら空配列。"""
    return [_with_tab_urls(extension) for extension in extensions()]


def _with_tab_urls(extension: dict) -> dict:
    """Turn the rows by tier (`tier_urls`) into the address of each tab a row covers (`tab_urls`), so the screen picks
    by tab and the answer names no tier. The nearest tier with a row wins, as in the table of accounts by tier."""
    shown = dict(extension)
    rows = shown.pop("tier_urls", None)
    if rows is None:
        return shown
    tab_urls = {}
    for tab_id in list(sessions_meta):
        marks = (tier_mark(tier) for tier in _tiers_holding(tab_tier(tab_id)))
        if url := next((rows[mark] for mark in marks if mark in rows), None):
            tab_urls[tab_id] = url
    return {**shown, "tab_urls": tab_urls}
