"""The settings screen's endpoints.

- GET /settings : what the screen shows (usage and lines of the accounts, the tabs stopped by a line, the sleep and the
  rollover of each agent, the table of accounts by tier, the notification title, the child limit, the machine)
- PUT /settings : change some of the fields the screen may change (a partial update in the shape of `config.json`);
  the answer is what GET gives after the change. An update that names `tier_accounts` is also put onto the tabs that
  exist, and the answer says what that did (`tier_accounts_applied`)
- POST /tier-accounts : write one row (or the `default`, or a hierarchy) of the table of accounts by tier, naming the tier
  by a tab that works in it, and its `only` (an account for the tier's tab, for its children), for `tabs tier-account`;
  from this machine only
- POST /settings/tier-accounts/hierarchy : write the accounts of a hierarchy (or of the `default`) as a whole: its row, and
  the removal of the rows of single tiers inside it; the settings screen's "save (the tiers inside too)"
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
from backend.accounts.tier_account_settings import (
    ACCOUNT_FIELDS, MARK, TierAccounts, plan_hierarchy_write, read_table, tier_mark, with_above)
from backend.accounts.tier_accounts import Applied, agent_takes_tier_accounts, apply_to_tabs, tabs_known_above
from backend.routes.agent_messages import resolve_receiver
from backend.settings import Rejected, build_view, update_settings
from backend.terminal.tab_tier import tab_tier

router = APIRouter()


@router.get("/settings")
def get_settings() -> dict:
    return build_view()


def _write(update: dict) -> Applied | None:
    """Write the update. One that names the table of accounts by tier is then put onto the tabs, also when no value
    differs, so that writing the table again takes the tabs the last write left. The rows it writes, and the ones the table
    holds without one, get their `above` as far as the tabs tell it. → what that did, None otherwise."""
    if "tier_accounts" in update:
        update = with_above(update, read_table(), tabs_known_above())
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


def _states_of(entry: TierAccounts | None) -> dict:
    """What the table says of a row (or `default`) after a write, in the answer of the doors: the `only` the row has and
    the accounts it gives with `only` applied."""
    if entry is None:
        return {"only": {}, "resolved": None}
    resolved = entry.resolved()
    return {"only": entry.only.to_dict(), "resolved": {"parent": resolved.parent, "child": resolved.child}}


def _write_hierarchy(target: str | None, *, parent: str, child: str, label: str | None,
                     only: dict[str, str | None] | None = None) -> dict:
    """Write the accounts of the hierarchy whose row has the mark `target` (a row is made with `label` when there is none),
    or of the `default` (`target` None), and remove the rows of single tiers inside it. `only` names the sides of `only`
    the write sets or takes off (None). The table is then put onto the tabs. → `{"label", "parent", "child",
    "removed_rows", "applied", "only", "resolved"}`. No path of a tier is in the answer."""
    table = read_table()
    if target is not None and target not in table.rows and not label:
        raise_error(404, "tier_hierarchy_unknown", "その階層の行はありません。 名前 (label) を渡すと、 行を足して階層にします")
    plan = plan_hierarchy_write(table, target, parent=parent, child=child, label=label, known=tabs_known_above(),
                                only=only)
    applied = _write(plan.update)
    row = table.rows.get(target) if target is not None else None
    after = read_table()
    return {"label": label or (row.label if row else None), "parent": parent, "child": child,
            "removed_rows": plan.removed_count, "applied": applied.to_dict(),
            **_states_of(after.default if target is None else after.rows.get(target))}


def _only_of(body: object) -> dict[str, str | None] | None:
    """The sides of `only` a request names: an object of `parent` and `child`, each an account or null (= take it off).
    None when it names none; a 400 for anything else."""
    if body is None:
        return None
    if not isinstance(body, dict) or set(body) - set(ACCOUNT_FIELDS) or not all(
            value is None or (isinstance(value, str) and value.strip()) for value in body.values()):
        raise_error(400, "tier_hierarchy_bad_request", "only は parent と child だけを持つ object で、 値は口座か null です")
    return {name: (value.strip() if value else None) for name, value in body.items()}


@router.post("/settings/tier-accounts/hierarchy")
def post_tier_hierarchy(body: dict = Body(...)) -> dict:
    """`{"hierarchy": "<mark>" | "default", "parent", "child", "label"?, "only"?}`: give a hierarchy's tiers these accounts,
    and remove the rows of single tiers inside it (for `default`: the rows no hierarchy holds). `label` names a row that is
    not there yet. `only` is `{"parent"?: account | null, "child"?: account | null}`: a side it names is set (null takes it
    off), a side it leaves out stays. → `{"hierarchy": the mark or "default", ...}` and what `_write_hierarchy` answers."""
    hierarchy, parent, child, label = (body.get(name) for name in ("hierarchy", "parent", "child", "label"))
    named = all(isinstance(value, str) and value.strip() for value in (parent, child))
    if not (hierarchy == "default" or (isinstance(hierarchy, str) and MARK.match(hierarchy))) or not named \
            or not (label is None or isinstance(label, str)):
        raise_error(400, "tier_hierarchy_bad_request",
                    "hierarchy (階層の印か default)・parent・child を渡します (label は文字列だけ)")
    written = _write_hierarchy(None if hierarchy == "default" else hierarchy, parent=parent, child=child,
                               label=(label or "").strip() or None, only=_only_of(body.get("only")))
    return {"hierarchy": hierarchy, **written}


#: What a form value of `only_parent` / `only_child` says to take the side off
NO_ONLY = "none"


def _only_of_form(only_parent: str | None, only_child: str | None) -> dict[str, str | None] | None:
    """The sides of `only` a form names (`none` takes the side off), None when it names none."""
    named = {name: (None if value.strip() == NO_ONLY else value.strip())
             for name, value in (("parent", only_parent), ("child", only_child)) if value and value.strip()}
    return named or None


def _filled_from(entry: TierAccounts | None, label: str | None, parent: str | None, child: str | None) -> tuple:
    """`label`, `parent` and `child` of a write, the ones the request left out taken from the row (or `default`) that is
    there; None for the ones neither names."""
    if entry is None:
        return label, parent, child
    return label or entry.label, parent or entry.parent, child or entry.child


@router.post("/tier-accounts")
def post_tier_account(
    request: Request,
    tab: str | None = Form(None),
    default: bool = Form(False),
    hierarchy: bool = Form(False),
    remove: bool = Form(False),
    label: str | None = Form(None),
    parent: str | None = Form(None),
    child: str | None = Form(None),
    only_parent: str | None = Form(None),
    only_child: str | None = Form(None),
) -> dict:
    """Write the row of the tier the tab `tab` works in (`label`, `parent`, `child`), write it as a hierarchy
    (`hierarchy`: the rows of single tiers inside it are removed), remove it (`remove`), or write the `default`
    (`default`: the rows no hierarchy holds are removed). What the request leaves out of `label`, `parent` and `child`
    is the row's (or `default`'s) own, so a request with only `only_parent` / `only_child` (an account, or `none` to take
    the side off) changes `only` of a row that is there, and `hierarchy` alone writes the row as it is. The table is then
    put onto the tabs. → `{"default", "hierarchy", "removed", "removed_rows", "label", "parent", "child", "only",
    "resolved", "applied": {...}}`. No path of a tier is in the answer."""
    require_this_machine(request, "tier_account_local_only")
    label = (label or "").strip() or None
    parent, child = (parent or "").strip() or None, (child or "").strip() or None
    only = _only_of_form(only_parent, only_child)
    answer = {"default": False, "hierarchy": False, "removed": False, "removed_rows": 0, "only": {}, "resolved": None}
    if default:
        if tab or remove or hierarchy or label:
            raise_error(400, "tier_account_bad_request", "default には parent・child・only だけを渡します")
        table = read_table()
        _, parent, child = _filled_from(table.default if table.default.parent else None, None, parent, child)
        if not (parent and child):
            raise_error(400, "tier_account_no_row", "default の行がまだありません。 parent と child を渡します")
        return {**answer, "default": True, **_write_hierarchy(None, parent=parent, child=child, label=None, only=only)}
    if not tab or (remove and (hierarchy or label or parent or child or only)):
        raise_error(400, "tier_account_bad_request", "タブと、 label・parent・child・only のどれか (または remove だけ) を渡します")
    mark = _mark_of_tab(tab)
    if remove:
        row = read_table().rows.get(mark)
        applied = _write({"tier_accounts": {"tiers": {mark: None}}})
        return {**answer, "removed": row is not None, "label": row.label if row else None, "parent": None,
                "child": None, "applied": applied.to_dict()}
    if not (hierarchy or label or parent or child or only):
        raise_error(400, "tier_account_bad_request", "書く物がありません。 label・parent・child・only・hierarchy のどれかを渡します")
    label, parent, child = _filled_from(read_table().rows.get(mark), label, parent, child)
    if not (label and parent and child):
        raise_error(400, "tier_account_no_row",
                    "そのタブの段の行がまだありません。 label・parent・child の 3 つを渡します")
    if hierarchy:
        return {**answer, "hierarchy": True, **_write_hierarchy(mark, parent=parent, child=child, label=label,
                                                                only=only)}
    row = {"label": label, "parent": parent, "child": child, **({"only": only} if only else {})}
    applied = _write({"tier_accounts": {"tiers": {mark: row}}})
    return {**answer, "label": label, "parent": parent, "child": child, "applied": applied.to_dict(),
            **_states_of(read_table().rows.get(mark))}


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
