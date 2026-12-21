"""`tabs deck labels`: the list of labels a book keeps, and putting a label on it.

    tabs deck labels [--book B]                                  the labels the book lists, each with what it gathers
    tabs deck labels add <name> --note <what it gathers> [--on <row>] [--book B] [--at <time>]
                                                                 put a label on the list (a tab does; `--on` names a row to tell the operator on, as a change: the project the
                                                                 label is for). A label is tied to a row (`tabs deck label <row> <name>`)
                                                                 only when it is on the list: any other name is refused with `label_not_listed:<name>`.

The words are made into calls here (`deck_plan.plan_of` takes them from `_HANDLERS`) and the answers into lines (`cli/deck.py`). Used by `cli/deck_plan.py` and `cli/deck.py`.
"""
from __future__ import annotations

import urllib.parse
from typing import Any

from backend.cli.deck_plan import BadWords, Plan, _book_segment, _given, _options, _read, _rows

ADD_WORD = "add"
ADD_USAGE = ("使い方: tabs deck labels add <名> --note <何をまとめるか> [--on <番号>] [--book <名>]。 --on は付けても付けなくてもかまいません: 付けると、"
             "一覧への足しが操作者の「変えた」にその行の記録として載ります (そのラベルでまとめる、一番関わる PJ の番号を名指します)")


def labels_plan(rest: list[str], tab: str, session: str | None) -> Plan:
    """`tabs deck labels ...`: the list (no word), or `add <name> --note <text>`."""
    if rest[:1] != [ADD_WORD]:
        return _read("/deck/labels", rest, tab, set())
    plain, given, _ = _options(rest[1:], {"--book", "--at", "--note", "--on"})
    if len(plain) != 1 or "--note" not in given:
        raise BadWords(ADD_USAGE)
    told_on: dict[str, int] = {}
    if "--on" in given:
        given, (row,) = _rows(given, given["--on"], name="--on")
        told_on = {"on_row": row}
    body: dict[str, Any] = {"tab": tab, "name": plain[0], "note": given["--note"], **told_on, **_given(given, at="--at")}
    return Plan("POST", f"/deck/labels/{_book_segment(given)}", body)


def labels_text(body: dict[str, Any]) -> str:
    """The list: a line for each label with what it gathers and who put it on the list."""
    lines = [f"{label['name']}  {label.get('note') or '(まとめる物の説明なし)'}{_who(label)}" for label in body.get("labels") or []]
    return "\n".join(lines) if lines else "一覧のラベルはありません (`tabs deck labels add <名> --note <何をまとめるか>` で足します)"


def added_text(body: dict[str, Any]) -> str:
    """What `labels add` printed: that the label went on the list, or was on it already."""
    return "ラベルを一覧に足しました" if body.get("added") else "もう一覧にあります (何も変えていません)"


def _who(label: dict[str, Any]) -> str:
    return f"  ({label['added_by']})" if label.get("added_by") else ""
