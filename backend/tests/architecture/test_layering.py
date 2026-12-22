"""backend の層一方向性を守る機械 gate。

依存方向の真値 (= この test が法律):

    L0: _common / _internal / observability / _generated / documents / push / speech / usage / fork / page_url / message_guards / link_preview / google_calendar / caldav / ide
        + jsonl の共有部品 (jsonl_tail / jsonl_predicates / jsonl_watcher / tab_records)
        + api_tabs の表・額・文脈の量・program が並べるタブの一覧 (api_tab_table / api_spend / context_tokens / log_throttle /
          api_tab_sources / api_tab_source_file)
        + permission_window の窓の表・画面の読み・判定・答えの語・窓の状態・預かり (window_table / window_screen / window_judgement / answer_words / window_state / window_hold)
    (deck の核 = 表・規則・口 (service) は L0。 タブ・番人・連絡に触る口 (deck.doors) と、 それを呼ぶ周期 (deck.loops) と、 もう 1 台に在る帳面へ口を渡す物 (deck.relay) は L3)
    L1: terminal   (= tmux / PTY の入力口。 L0 のみ import 可)
        + permission_window.window_answer (= 画面から選びを読んで打つ。 terminal を読む)
    L2: jsonl      (= JSONL tail → SSE の出力口。 L0 / L1 を import 可)
        + api_tabs の記録・流れ・行 (= Claude Code の居ないタブの記録を jsonl と同じ形で流す。 jsonl を読む)
    L3: routes / maintenance / rollover / sleep / cache_warm / accounts / account_fallback / account_hold / settings / limit_resume / error_resume / peers / child_watch / fork.lineage / main / cli / cli_spool / voice_call / device / ask / tickets / capacity / machine_load / tab_status / watchdog  (= orchestrator。 全層 import 可)

歴史: jsonl ↔ terminal が相互 import で双方向結合し、 同じ状態を両側から書く構造が
busy 誤表示 / 二重 spawn TOCTOU 系 bug の温床だった (= 2026-07-05 audit の層もつれ)。
共有純粋プリミティブ (jsonl_tail / jsonl_predicates) と共有 registry (jsonl_watcher)
を L0 に置いて一方向化した。 新しい共有が必要になったら L0 の folder に置く — 逆流 import
を書いた時点でこの test が落ちる。

module-level / function-level どちらの import も AST で拾う (= 遅延 import でも層違反は
層違反。 実行タイミングの問題ではなく所有権の問題)。
"""
from __future__ import annotations

import ast
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[2]

# backend 配下の module (= `backend/` からの dotted 名) → 層番号。 最も長く一致した名前の層が効く
# (= `jsonl` は L2 だが、 `jsonl.jsonl_tail` は L0)。
LEVELS: dict[str, int] = {
    "_common": 0,
    "_internal": 0,
    "observability": 0,
    "_generated": 0,
    "documents": 0,
    "push": 0,
    "speech": 0,
    "usage": 0,
    "fork": 0,
    "page_url": 0,
    "message_guards": 0,
    "link_preview": 0,
    "deck": 0,
    "deck.doors": 3,
    "deck.relay": 3,
    "deck.loops": 3,
    "google_calendar": 0,
    "caldav": 0,
    "ide": 0,
    "api_tabs.api_tab_table": 0,
    "api_tabs.api_spend": 0,
    "api_tabs.context_tokens": 0,
    "api_tabs.log_throttle": 0,
    "api_tabs.api_tab_sources": 0,
    "api_tabs.api_tab_source_file": 0,
    "api_tabs": 2,
    "fork.lineage": 3,
    "jsonl.jsonl_tail": 0,
    "jsonl.jsonl_predicates": 0,
    "jsonl.jsonl_watcher": 0,
    "jsonl.tab_records": 0,
    "permission_window": 0,
    "permission_window.window_answer": 1,
    "terminal": 1,
    "tier_tabs.envelope": 1,
    "jsonl": 2,
    "routes": 3,
    "tier_close": 3,
    "maintenance": 3,
    "rollover": 3,
    "sleep": 3,
    "cache_warm": 3,
    "accounts": 3,
    "account_fallback": 3,
    "account_hold": 3,
    "settings": 3,
    "limit_resume": 3,
    "error_resume": 3,
    "peers": 3,
    "child_watch": 3,
    "engine_wake": 3,
    "tier_tabs": 3,
    "main": 3,
    "cli": 3,
    "cli_spool": 3,
    "voice_call": 3,
    "ask": 3,
    "tickets": 3,
    "remote_run": 3,
    "peer_update": 3,
    "device": 3,
    "capacity": 3,
    "machine_load": 3,
    "tab_status": 3,
    "watchdog": 3,
}


def _level_of(module: str) -> tuple[str, int] | None:
    parts = module.split(".")
    for size in range(len(parts), 0, -1):
        name = ".".join(parts[:size])
        if name in LEVELS:
            return name, LEVELS[name]
    return None


def _iter_backend_modules():
    for f in BACKEND_ROOT.rglob("*.py"):
        parts = f.relative_to(BACKEND_ROOT).parts
        if parts[0] in ("tests", "__pycache__"):
            continue
        parts = (*parts[:-1], f.stem)
        if parts[-1] == "__init__":
            parts = parts[:-1]
        if not parts:
            continue
        yield f, ".".join(parts)


def _imported_backend_modules(tree: ast.AST):
    for node in ast.walk(tree):
        names: list[str] = []
        if isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            names = [node.module, *(f"{node.module}.{a.name}" for a in node.names)]
        for mod in names:
            parts = mod.split(".")
            if parts[0] != "backend" or len(parts) < 2:
                continue
            yield ".".join(parts[1:]), getattr(node, "lineno", 0)


def test_every_backend_module_has_a_layer():
    """新 package / 新 top-level module は LEVELS への登録必須 (= 層無所属を作らない)。"""
    unknown = sorted({module.split(".")[0] for _, module in _iter_backend_modules() if _level_of(module) is None})
    assert not unknown, (
        f"layer 未定義の backend module: {unknown} — test_layering.LEVELS に層を宣言してください"
    )


def test_no_upward_imports():
    """下位層から上位層への import (= 逆流) を全 module / 全 import 形態で禁止する。"""
    violations: list[str] = []
    for f, module in _iter_backend_modules():
        mine = _level_of(module)
        if mine is None:
            continue  # test_every_backend_module_has_a_layer が別途落とす
        tree = ast.parse(f.read_text(encoding="utf-8"))
        for target_module, lineno in _imported_backend_modules(tree):
            target = _level_of(target_module)
            if target is None:
                continue
            if target[1] > mine[1]:
                violations.append(
                    f"{f.relative_to(BACKEND_ROOT.parent)}:{lineno}: "
                    f"L{mine[1]}({mine[0]}) → L{target[1]}({target[0]})"
                )
    assert not violations, "層の逆流 import:\n  " + "\n  ".join(violations)
