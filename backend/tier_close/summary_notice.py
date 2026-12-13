"""Tells the tab of the company's summary tier (outward name `まとめの階層`) that a tier's folder moved, when lines that
name the old path exist. Called by `close_sequence`: the receiver is looked up before the folder moves (the guard answers for a folder that
exists), the notice is sent after.

The message is the client's own notice (no sender) and carries no path, only how many lines name it: the tab reads the
lines itself. The receiver is the tab that works in the folder the guard shows under that outward name to the closed tier; the
choice among several tabs is the one `tabs send` makes (`cli/tabs.py: outward_holder`). When no tab is found the notice
is not sent and the answer says so: the folder has moved already, and that is no reason to undo the close.
"""
from __future__ import annotations

import logging
import os
from pathlib import Path

from backend._common.state import sessions_meta
from backend.cli.hidden_tabs import ask_outward_names
from backend.cli.tabs import outward_holder
from backend.jsonl.jsonl_predicates import CLIENT_NOTICE_OPENING
from backend.routes.agent_messages import deliver_or_keep
from backend.terminal.tab_tier import tab_tier
from backend.terminal.tier import tier_path

logger = logging.getLogger(__name__)

OUTWARD_NAME = "まとめの階層"
TAG = "tier-moved"
#: What the answer of the door says about the notice
NONE_NEEDED, SENT, KEPT, NO_RECEIVER, FAILED = "none_needed", "sent", "kept", "no_receiver", "failed"


def notice_text(line_count: int) -> str:
    """The message: the client's opening line, then a block that says a tier folder moved and how many lines name it."""
    return (f"{CLIENT_NOTICE_OPENING}\n<{TAG} lines=\"{line_count}\">\n"
            f"段の folder の path が変わりました (閉じた段の folder を _archive へ動かしました)。 古い path を書いている行が "
            f"{line_count} 本あります。 階層・境界の設定の側で直してください\n</{TAG}>")


def receiver_for(viewer_folder: Path) -> str | None:
    """The tab to tell: the tab of the tier shown to a viewer working in `viewer_folder` under the outward name, None when there is none."""
    from backend._common.config import AGENTS  # noqa: PLC0415 - read when used, as the configuration may change
    folder = ask_outward_names(viewer_folder, None).get(OUTWARD_NAME)
    if folder is None:
        return None
    there = []
    for meta in sessions_meta.values():
        tier = tab_tier(meta.id)
        cwd = (AGENTS.get(meta.agent_id) or {}).get("cwd")
        if tier is not None and cwd and _same(tier_path(Path(cwd).expanduser(), tier), folder):
            there.append({"id": meta.id, "child": meta.child,
                          "tier_tab": meta.tier_tab if meta.tier_tab == tier else None})
    if not there:
        return None
    holder, refusal = outward_holder(there, [tab for tab in there if tab["tier_tab"]])
    return None if refusal else holder


async def tell_summary_tier(receiver: str | None, line_count: int) -> str:
    """Send the notice (`line_count` lines name the old path) to the tab `receiver` (from `receiver_for`, asked before the
    folder moved) → one of `NONE_NEEDED`, `SENT`, `KEPT`, `NO_RECEIVER`, `FAILED`."""
    if line_count <= 0:
        return NONE_NEEDED
    if receiver is None:
        logger.warning("tier close: no tab holds the outward name of the summary tier; lines=%d", line_count)
        return NO_RECEIVER
    try:
        result = await deliver_or_keep(receiver, notice_text(line_count))
    except Exception:  # noqa: BLE001 - the folder has moved: a notice that cannot be sent is reported, and does not undo the close
        logger.warning("tier close: the notice to the summary tier was not delivered", exc_info=True)
        return FAILED
    if not result.get("ok"):
        return FAILED
    return KEPT if result.get("kept") or result.get("queued") else SENT


def _same(left: Path, right: str | Path) -> bool:
    return os.path.realpath(left) == os.path.realpath(right)
