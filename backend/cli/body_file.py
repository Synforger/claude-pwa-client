"""`tabs` と `cpc retier` が、 引数で渡された本文の file (= 連絡の本文・子の仕事・報告・Deck の `@file`・対応の表) を読む口。

読めない file (= 無い・権限が無い・UTF-8 の文字ではない) は、 どの命令でも同じ 1 文の `BodyFileUnreadable` にする。
呼ぶのは `tabs.py` (send・new・report)・`ask.py`・`deck_plan.py`・`retier.py` で、 受けた側が自分の断り方で出す
(= 例外のまま traceback にしない)。 標準ライブラリだけで動く (= `tabs` が素の python3 で動く決めのため)。
"""
from __future__ import annotations

from pathlib import Path


class BodyFileUnreadable(Exception):
    """本文の file を読めなかった。 `str()` が、 利用者へそのまま出せる文 1 つ。"""


def read_body_file(path: Path) -> str:
    """`path` を UTF-8 で読んだ全文。 読めなければ `BodyFileUnreadable` (= 文は、 読めない理由か UTF-8 でない位置を言う)。"""
    try:
        return path.read_text(encoding="utf-8")
    except OSError as error:
        raise BodyFileUnreadable(f"{path} を読めません: {error.strerror or type(error).__name__}") from error
    except UnicodeDecodeError as error:
        raise BodyFileUnreadable(f"{path} は UTF-8 の文字ではありません ({error.start + 1} バイト目)") from error
