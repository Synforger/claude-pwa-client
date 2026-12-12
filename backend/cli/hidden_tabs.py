"""How a tab sees the other tabs in `tabs list`: which tabs work in a boundary the viewer does not know, and what is
shown of them instead (the tier cell `HIDDEN` and the name cell `hidden_name`). The guard answers (`peers.py
--covers`, `--roles`, and its boundary table `corpus-scan.py`); nothing here asks the backend.

The viewer is a claude session: the one of the tab that asks, or `NOBODY`, a reader that has read no boundary (the
reader of what every tab reads, such as the load watch's state file).

`Sight` is the judgement of one viewer over one look (one listing, one round of the load watch, one `tabs capacity`).
It asks the guard once per tab it is asked about, asks several at once (`Sight.prefetch`), and loads the guard's
boundary table once. Nothing is remembered beyond the `Sight`, because the marks change with time in the resident
backend. The functions `known_to`, `works_unknown`, `visible` and `is_seen` answer one question through a new `Sight`.
`Sight` lives in this file, not in a file of its own, because it reads `PEERS` and `MARKS` of this module, which the
tests point at a fake guard.

Used by `tabs.py` (the listing and the outward names of `send`), `capacity.py` and the load watch
(`backend/machine_load/reader_masks.py`), so that the heavy bundles of the machine's load are hidden as the listing
hides their tabs.
"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import ModuleType
from typing import NamedTuple

_PLATFORM_ROOT = os.environ.get("AGENT_PLATFORM_ROOT")
#: 番人の印の置き場。 根が無い時は今までの既定
MARKS = Path(os.environ.get("AREA_GUARD_STATE") or (
    Path(_PLATFORM_ROOT).expanduser() / "state/guard/marks" if _PLATFORM_ROOT else Path.home() / ".cache/area-guard"))


def read_areas(session: str) -> int:
    """その会話が読んだ境界の数 (= 番人が持つ印。 名前は出さない)。"""
    try:
        data = json.loads((MARKS / f"{session}.json").read_text())
    except (OSError, ValueError):
        return 0
    return len(data if isinstance(data, list) else data.get("areas") or [])


#: 番人の連絡の判定 (= 受け手が送り主の読んだ境界を知っているかを答える `--covers`)。
PEERS = Path.home() / ".git-hooks/agent-hooks/claude-code/peers.py"
#: このタブが知らない境界のタブに、 階層と名前の代わりに出す語 (= 階層と名前は、 そのタブが働く場所を言う)。
HIDDEN = "別の境界"
#: The session of a reader that has read no boundary: it knows a tab only when the tab has read none and works in none
NOBODY = ""


def read_area_names(session: str) -> list[str]:
    """その会話が読んだ境界の名前 (= 番人が持つ印。 判定にだけ使い、 出さない)。"""
    try:
        data = json.loads((MARKS / f"{session}.json").read_text())
    except (OSError, ValueError):
        return []
    return sorted(data if isinstance(data, list) else data.get("areas") or [])


#: このエージェントの物ではないタブの階層の欄に出す語
OTHER_AGENT = "別の agent"
#: 番人に「見せてよい外向きの名前」 を訊く時に待つ上限 (= 答えられない番人でも一覧と送信を止めない)
OUTWARD_NAMES_TIMEOUT_SEC = 30


class Place(NamedTuple):
    """タブが働く場所。 階層は別の agent のタブなら `OTHER_AGENT`、 階層の分からないこのエージェントのタブなら `None`。"""
    tier: str | None
    folder: Path | None
    conversation: str | None
    marks: int


#: How many questions to the guard run at the same time in `Sight.prefetch` (= a busy machine is not eaten by a
#: listing that asks about every tab)
GUARD_ASKS_MAX = 4
#: How long one question to the guard (`--covers`) may take before it counts as not answered
GUARD_ASK_TIMEOUT_SEC = 30


class Sight:
    """What the viewer (claude session `mine`) sees of the other tabs, for one look. The guard is asked once per
    conversation and its boundary table is loaded once; ask the guard for many conversations at once with `prefetch`.
    A new `Sight` forgets everything, so make one per look and drop it."""

    def __init__(self, mine: str | None) -> None:
        self.mine = mine
        self._known: dict[str, bool] = {}
        self._is_scan_read = False
        self._scan: tuple[dict, set[str]] | None = None

    def known(self, conversation: str) -> bool:
        """Whether the viewer knows every boundary `conversation` has read (the guard answers; the same conversation
        is asked once). Not known when the viewer's conversation is unknown or the guard cannot answer."""
        if conversation not in self._known:
            self._known[conversation] = self._ask_guard(conversation)
        return self._known[conversation]

    def prefetch(self, conversations: Iterable[str]) -> None:
        """Ask the guard about the `conversations` not asked yet, several at once, so that `known` calls it no more."""
        pending = list(dict.fromkeys(conversation for conversation in conversations if conversation not in self._known))
        if not pending:
            return
        with ThreadPoolExecutor(max_workers=min(GUARD_ASKS_MAX, len(pending))) as pool:
            self._known.update(zip(pending, pool.map(self._ask_guard, pending)))

    def asks_guard(self, place: Place, *, is_self: bool) -> bool:
        """Whether `is_seen` asks the guard about the tab of `place` (= `prefetch` its `conversation` first). A tab
        whose folder lies in a boundary the viewer does not know is hidden whatever the guard says, so it is not asked."""
        return (place.tier is not None and not is_self and bool(place.marks)
                and not self.works_unknown(place.folder))

    def works_unknown(self, folder: Path | None) -> bool:
        """Whether `folder` (the tier folder of another tab) lies in a boundary the viewer does not know, read as the
        guard's `corpus-scan.py` reads it (its table is loaded once). A tab that has just started has read no
        boundary yet, so the marks alone cannot hide it; its working folder is fixed from the start. Unknown when
        the viewer's conversation is unknown or the guard cannot answer."""
        if folder is None:
            return False
        if self.mine is None:
            return True
        scan = self._boundaries()
        if scan is None:
            return True
        areas, unknown = scan
        home = Path(os.path.realpath(folder))
        return any(name in unknown for name, roots in areas.items()
                   for root in roots if home == root or root in home.parents)

    def visible(self, place: Place) -> bool:
        """Whether the viewer may be shown the tier and name of the tab at `place`: judged by the boundaries the tab
        has read and by the boundary its tier folder lies in (the folder first, which needs no question to the guard)."""
        return not self.works_unknown(place.folder) and (not place.marks or self.known(place.conversation))

    def is_seen(self, place: Place, *, is_self: bool) -> bool:
        """Whether the viewer sees the tab of `place` with its own tier and name, as `tabs list` shows it: its own
        tab (`is_self`) always, any other one when its tier is known and it is `visible`."""
        return place.tier is not None and (is_self or self.visible(place))

    def _ask_guard(self, conversation: str) -> bool:
        """The guard's `--covers` for `conversation`: no when the viewer has no session, the guard is missing, fails
        or does not answer in time."""
        if not self.mine or not PEERS.is_file():
            return False
        try:
            done = subprocess.run([sys.executable, str(PEERS), "--to", self.mine, "--covers", conversation],
                                  capture_output=True, timeout=GUARD_ASK_TIMEOUT_SEC)
        except (OSError, subprocess.TimeoutExpired):
            return False
        return done.returncode == 0

    def _boundaries(self) -> tuple[dict, set[str]] | None:
        """The guard's boundary table and the names of those the viewer has not read; None when the guard's
        settings are broken or the guard is missing. Read on the first call only."""
        if not self._is_scan_read:
            self._is_scan_read = True
            try:
                scan = load_corpus_scan()
                areas = scan.load_areas()
                self._scan = (areas, set(scan.unknown_areas(read_area_names(self.mine) if self.mine else [], areas)))
            except Exception:  # noqa: BLE001  (= 番人の設定が壊れている / 番人が無い: 伏せる側に倒す)
                self._scan = None
        return self._scan


def load_corpus_scan() -> ModuleType:
    """The guard's boundary table `corpus-scan.py`, loaded from its file (= it is the guard's, not importable)."""
    spec = importlib.util.spec_from_file_location("corpus_scan", PEERS.parents[2] / "scanners/corpus-scan.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def known_to(me: str | None, other: str) -> bool:
    """`Sight.known` for the viewer (claude session `me`), answered once."""
    return Sight(me).known(other)


def works_unknown(me: str | None, folder: Path | None) -> bool:
    """`Sight.works_unknown` for the viewer (claude session `me`), answered once."""
    return Sight(me).works_unknown(folder)


def visible(mine: str | None, place: Place) -> bool:
    """`Sight.visible` for the viewer (claude session `mine`), answered once."""
    return Sight(mine).visible(place)


def is_seen(place: Place, *, is_self: bool, mine: str | None) -> bool:
    """`Sight.is_seen` for the viewer (claude session `mine`), answered once."""
    return Sight(mine).is_seen(place, is_self=is_self)


def ask_outward_names(folder: Path | None, session: str | None) -> dict[str, str]:
    """見る側のタブ (= 階層の folder `folder`、 claude の session `session`) に見せてよい外向きの名前を、 番人の
    `--roles` に訊く。 → 外向きの名前 → その名前の階層の folder (実体の path)。 番人が無い・`--roles` を知らない
    (= exit が 0 でない)・時間切れの時は名前は無し (= 外向きの名前を知らない機械でも、 今までの動きのまま進む)。"""
    if folder is None or not PEERS.is_file():
        return {}
    command = [sys.executable, str(PEERS), "--roles", "--folder", str(folder), *(["--session", session] if session else [])]
    try:
        done = subprocess.run(command, capture_output=True, text=True, errors="replace", timeout=OUTWARD_NAMES_TIMEOUT_SEC)
    except (OSError, subprocess.TimeoutExpired):
        return {}
    if done.returncode != 0:
        return {}
    names: dict[str, str] = {}
    for line in done.stdout.splitlines():
        name, tab_char, where = line.partition("\t")
        if tab_char and name.strip() and where.strip():
            names.setdefault(name.strip(), os.path.realpath(os.path.expanduser(where.strip())))
    return names


def hidden_name(outward: dict[str, str], folder: Path | None) -> str:
    """伏せたタブの名前の欄。 その階層の folder が見せてよい外向きの名前の folder と同じならその名前、 でなければ
    伏せたまま (= 伏せた行だということは、 階層の欄の `別の境界` が言う)。"""
    name = next((name for name, where in outward.items() if folder is not None and where == os.path.realpath(folder)), None)
    return name or f"({HIDDEN}のタブ)"
