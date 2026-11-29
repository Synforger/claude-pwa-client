"""タブの記録の並び (= 前の会話から今の会話まで) と、 それを 1 本につないだ通しの位置。

1 つのタブ (= pwa_sid) の中で、 claude の会話は入れ替わる (= 自動の入れ替え / セッション終了 / `/clear`)。
記録 (= jsonl) は会話ごとに別の file になるが、 画面から見ればタブの会話は 1 本の続きで、 入れ替えの後も
それまでの会話はタブに残る (= docs/reference/rollover.md)。

画面へ渡す位置 (= 流し直しと live の frame の pos、 履歴 GET の pos) は、 file ごとの byte 位置ではなく、
タブの記録を古い順につないだ通しの byte 位置にする。 各記録の起点は控え (= backend/jsonl/history.py) が
持ち、 一度決めたら動かさない。 これで:

- 画面を閉じている間に会話が入れ替わっても、 前の会話の残り (= 締めの作業と、 入れ替えの発話) を流し直せる
- 画面の offset が前の会話の位置か今の会話の位置かを取り違えない (= file ごとの位置だった頃は、 今の会話の
  記録が前の会話の offset より育つと、 今の会話の頭を飛ばしていた)
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from backend._common.config import entity_key
from backend.jsonl import history


@dataclass(frozen=True)
class Segment:
    """タブの記録の 1 本 (= 1 つの会話の jsonl) と、 通しの位置での起点。 ended_at は終わった会話の終わった時刻
    (= unix 秒。 今の会話は None)。 同じ記録かは path と起点で決まる。"""
    path: Path
    base: int
    ended_at: int | None = field(default=None, compare=False)


def _same_record(a: Path, b: Path) -> bool:
    """Whether `a` and `b` are the same file: the same path, or the same file reached by two spellings (= two accounts
    that keep their records in one folder name one conversation by two paths)."""
    if a == b:
        return True
    key = entity_key(a)
    return key is not None and key == entity_key(b)


def segments(sid: str, current: Path | None) -> list[Segment]:
    """タブの記録を古い順に返す。 最後が今の会話 (= current)。 消えた記録は除く。

    current は呼び手が `_latest_jsonl(sid)` で引いた今の会話の記録 (= 引けなければ None で、 終わった
    会話だけを返す)。 今の会話が控えに載っている (= 終わった直後で、 次の会話がまだ起動していない) 時は、
    控えの起点をそのまま使う。 同じ file は 1 本に数える (= 口座を移して同じ会話を開き直しても、 鎖は伸びない)。
    """
    out: list[Segment] = []
    current_base: int | None = None
    ended_times = history.ended_times(sid)
    for path, base in history.ended(sid):
        if path is None:
            continue
        if current is not None and _same_record(path, current):
            current_base = base
            continue
        if path.is_file() and not any(_same_record(path, seen.path) for seen in out):
            out.append(Segment(path, base, ended_times.get(base)))
    if current is not None:
        out.append(Segment(current, history.next_base(sid) if current_base is None else current_base))
    return out


def base_of(sid: str, current: Path) -> int:
    """今の会話の記録の起点 (= live の行の file 内の位置に足すと、 通しの位置になる)。"""
    return segments(sid, current)[-1].base
