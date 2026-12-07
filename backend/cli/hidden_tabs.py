"""How a tab sees the other tabs in `tabs list`: which tabs work in a boundary the viewer does not know, and what is
shown of them instead (the tier cell `HIDDEN` and the name cell `hidden_name`). The guard answers (`peers.py
--covers`, `--roles`, and its boundary table `corpus-scan.py`); nothing here asks the backend.

The viewer is a claude session: the one of the tab that asks, or `NOBODY`, a reader that has read no boundary (the
reader of what every tab reads, such as the load watch's state file).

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
from pathlib import Path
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


def known_to(me: str | None, other: str) -> bool:
    """このタブ (= claude の session `me`) が、 `other` の読んだ境界を全部知っているか (= 番人が答える)。
    このタブの会話が分からない時と、 番人が答えられない時は知らないとする。"""
    if not me or not PEERS.is_file():
        return False
    try:
        done = subprocess.run([sys.executable, str(PEERS), "--to", me, "--covers", other],
                              capture_output=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return done.returncode == 0


def works_unknown(me: str | None, folder: Path | None) -> bool:
    """`folder` (= 別のタブの階層の folder) を含む境界の中に、 このタブ (= claude の session `me`) が知らない
    境界が在るか (= 番人の `corpus-scan.py` の読み方で答える)。 起動したばかりのタブは境界の中をまだ読んで
    いないので、 読んだ印だけでは伏せられない。 働く folder は起動の時から決まっている。
    このタブの会話が分からない時と、 番人が答えられない時は在るとする。"""
    if folder is None:
        return False
    if me is None:
        return True
    try:
        spec = importlib.util.spec_from_file_location("corpus_scan", PEERS.parents[2] / "scanners/corpus-scan.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        areas = module.load_areas()
        unknown = set(module.unknown_areas(read_area_names(me) if me else [], areas))
    except Exception:  # noqa: BLE001  (= 番人の設定が壊れている / 番人が無い: 伏せる側に倒す)
        return True
    home = Path(os.path.realpath(folder))
    return any(name in unknown for name, roots in areas.items()
               for root in roots if home == root or root in home.parents)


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


def visible(mine: str | None, place: Place) -> bool:
    """このタブ (= claude の session `mine`) に、 `place` のタブの階層と名前を見せてよいか。 働く場所は、 読んだ
    境界と、 階層の folder を含む境界の 2 つで見る (= 起動したばかりのタブは、 まだ何も読んでいない)。"""
    return (not place.marks or known_to(mine, place.conversation)) and not works_unknown(mine, place.folder)


def is_seen(place: Place, *, is_self: bool, mine: str | None) -> bool:
    """Whether the viewer (claude session `mine`) sees the tab of `place` with its own tier and name, as `tabs list`
    shows it: its own tab (`is_self`) always, any other one when its tier is known and it is `visible`."""
    return place.tier is not None and (is_self or visible(mine, place))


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
