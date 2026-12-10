"""The settings screen's endpoints.

- GET /settings : what the screen shows (usage and lines of the accounts, the tabs stopped by a line, the sleep and the
  rollover of each agent, the table of accounts by tier, the notification title, the child limit, the machine)
- PUT /settings : change some of the fields the screen may change (a partial update in the shape of `config.json`);
  the answer is what GET gives after the change. An update that names `tier_accounts` is also put onto the tabs that
  exist, and the answer says what that did (`tier_accounts_applied`)
- POST /tier-accounts : write one row (or the `default`) of the table of accounts by tier, naming the tier by a tab that
  works in it, for `tabs tier-account`; from this machine only
- PUT /settings/api-sources/{source} : change settings of a program that lists API tabs (`api_tab_sources`), in its
  own settings file, within the fields it declared; the answer is what GET gives after the change

The fields, and what each may be set to, are in `backend/settings/settings_fields.py`. A field outside them is a 400.
"""
from __future__ import annotations

from fastapi import APIRouter, Body, Form, Request

from backend import api_tabs
from backend._common.errors import raise_error
from backend._common.local_door import require_this_machine
from backend._common.state import sessions_meta
from backend.accounts.tier_account_settings import read_table, tier_mark
from backend.accounts.tier_accounts import Applied, agent_takes_tier_accounts, apply_to_tabs
from backend.routes.agent_messages import resolve_receiver
from backend.settings import Rejected, build_view, update_settings
from backend.terminal.tab_tier import tab_tier

router = APIRouter()


@router.get("/settings")
def get_settings() -> dict:
    return build_view()


def _write(update: dict) -> Applied | None:
    """Write the update. One that names the table of accounts by tier is then put onto the tabs, also when no value
    differs, so that writing the table again takes the tabs the last write left. → what that did, None otherwise."""
    try:
        update_settings(update)
    except Rejected as error:
        raise_error(400, "settings_rejected", "設定を変えられませんでした", reasons=error.reasons)
    except (OSError, ValueError) as error:
        raise_error(500, "settings_not_written", "設定の file を読めない、 または書けません", reason=str(error))
    return apply_to_tabs() if "tier_accounts" in update else None


@router.put("/settings")
def put_settings(update: dict = Body(...)) -> dict:
    applied = _write(update)
    view = build_view()
    if applied is not None:
        view["tier_accounts_applied"] = applied.to_dict()
    return view


def _mark_of_tab(tab: str) -> str:
    """The mark of the tier the tab named `tab` (an id or a title) works in."""
    session_id = resolve_receiver(tab)
    tier = tab_tier(session_id)
    if tier is None:
        raise_error(409, "tier_account_no_tier",
                    "そのタブの段がまだ分かりません。 タブの claude が 1 回起動すると分かります")
    if not agent_takes_tier_accounts(sessions_meta[session_id].agent_id):
        raise_error(409, "tier_account_not_taken", "そのタブのエージェントは段の口座の表を使いません")
    return tier_mark(tier)


@router.post("/tier-accounts")
def post_tier_account(
    request: Request,
    tab: str | None = Form(None),
    default: bool = Form(False),
    remove: bool = Form(False),
    label: str | None = Form(None),
    parent: str | None = Form(None),
    child: str | None = Form(None),
) -> dict:
    """Write the row of the tier the tab `tab` works in (`label`, `parent`, `child`), remove it (`remove`), or write the
    `default` (`default`, with `parent` and `child`). The table is then put onto the tabs.
    → `{"default", "removed", "label", "parent", "child", "applied": {...}}`. No path of a tier is in the answer."""
    require_this_machine(request, "tier_account_local_only")
    label = (label or "").strip() or None
    names_accounts = bool(parent and child)
    if default:
        if tab or remove or label or not names_accounts:
            raise_error(400, "tier_account_bad_request", "default には parent と child だけを渡します")
        applied = _write({"tier_accounts": {"default": {"parent": parent, "child": child}}})
        return {"default": True, "removed": False, "label": None, "parent": parent, "child": child,
                "applied": applied.to_dict()}
    if not tab or (remove and (label or parent or child)) or (not remove and not (label and names_accounts)):
        raise_error(400, "tier_account_bad_request",
                    "タブと、 label・parent・child の 3 つ (または remove だけ) を渡します")
    mark = _mark_of_tab(tab)
    if remove:
        row = read_table().rows.get(mark)
        applied = _write({"tier_accounts": {"tiers": {mark: None}}})
        return {"default": False, "removed": row is not None, "label": row.label if row else None, "parent": None,
                "child": None, "applied": applied.to_dict()}
    applied = _write({"tier_accounts": {"tiers": {mark: {"label": label, "parent": parent, "child": child}}}})
    return {"default": False, "removed": False, "label": label, "parent": parent, "child": child,
            "applied": applied.to_dict()}


@router.put("/settings/api-sources/{source}")
def put_api_source_settings(source: str, body: dict = Body(...)) -> dict:
    declared = api_tabs.current_table().source(source)
    if declared is None:
        raise_error(404, "api_source_unknown", "その名前の API のタブの元はありません", source=source)
    if declared.settings is None:
        raise_error(400, "settings_rejected", "設定を変えられませんでした",
                    reasons=[f"{source}: no settings file is declared"])
    fields = api_tabs.sources.settings_fields(source)
    try:
        api_tabs.write_values(declared.settings, fields, body.get("values"))
    except api_tabs.SettingsRejected as error:
        raise_error(400, "settings_rejected", "設定を変えられませんでした", reasons=error.reasons)
    except (OSError, ValueError) as error:
        raise_error(500, "settings_not_written", "設定の file を読めない、 または書けません", reason=str(error))
    return build_view()
