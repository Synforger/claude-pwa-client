"""子のタブ (= あるタブの claude が、 仕事を渡すために立てる別のタブ)。

タブの中の claude が `POST /sessions/{sid}/children` を叩くと、 backend が新しいタブを立て、 渡された本文を
そのタブの最初の発話として、 叩いたタブ (= 親) からの連絡の封筒に入れて届ける。 子のタブは自分の会話を持つ
ので、 親の会話が終わっても (= 自動の入れ替えで起動し直しても) 回り続ける。 親子の関係はタブの記録が持つ
(= `parent_id` と `child`)。 タブの id は入れ替えでも変わらないので、 子は親のタブの id 宛てに連絡を返せば、
親の今の会話に届く。 子は親と同じ階層で、 親の仕事の続きを受け持つ (= 階層を決めるのは起動する側)。

子の口座は親から継がず、 段が子に強いる口座 (= 表の `only.child`) > 呼び手の `account` > 親のタブの `child_account` >
段の口座の表の順に決める (= `accounts/child_account.py`。 強いた時は、 上書きした物を答えの 1 行 `account_override` で言う)。 決めた口座を子の本来の口座にしてから、 新しい会話の口座の決まり
(= `account_hold/new_conversation_account.py`。 本来の口座が線の手前なら逃げ先で立つ) を通す。 親の本来の口座は
子の記録に残し (= `parent_home`)、 別の機械との連絡の判定に使う。

最初の発話は、 同じ機械の別のタブからの連絡と同じ封筒にする (= 1 行目は `AGENT_MESSAGE_OPENING`)。 子の
claude も、 端末の入力を読む外の道具も、 「人が打った文ではない」 を連絡と同じ 1 行目で見分ける。 届ける前の
検査 (= `agent_message_check`) は、 自動の入れ替えと同じに宛先を親の今の会話として通す (= 子は親の仕事の
続きで、 親が読んだ境界の名前と中身は通り、 読んでいない境界の物は止まる)。 親の会話の記録が見つからない時
だけ、 「どの会話でもない宛先」 の名前で通す (= 何も読んでいない相手)。 検査が通るまでタブは立てない
(= 断られた本文で空のタブを残さない)。

子が走る口座は、 立てる前にも `GET /sessions/{親}/child-account` で訊ける (= `tabs child-account`)。 答えは立てる口と
同じ 2 つの関数 (= 本来の口座は `_account_of_new_child`、 走る口座は `account_to_start_on`) で決め、 何も書かない。

子のタブの agent は、 呼び手が `agent_id` で選ぶか、 親の agent の設定の `child_agent` (= 子のタブはこの agent で
立てる) が決める。 どちらも無ければ親と同じ agent で立てる。 1 つのタブが同時に持てる子の数は
`child_sessions_max` が決める (= 書かなければ上限なし。 数を書いた時だけその数で止める)。 閉じるのは今までの
タブと同じ `DELETE /sessions/{sid}` で、 閉じた子は数から外れる。

親は、 自分の子が今何に止められているか (= 止まった子の見回りと同じ区切りの判定) を `GET /sessions/{親}/children` で
読める。 `tabs children` はこれで、 裏のコマンドの終わりを待つ子を 「止まった子」 と見分ける。

親は、 報告を受けて待たせておく子を今すぐ眠らせられる (= `POST /sessions/{親}/children/{子}/sleep`)。 眠らせ方と
起こし方は、 静かなタブを眠らせる見回りと同じ (= `backend/sleep/`、 届いた連絡で同じ会話のまま起きる)。 違うのは、
静かな時間を待たないことだけ。 眠った子も閉じるまでは子の数に入る。

親は、 渡した仕事が変わった子の題を替えられる (= `POST /sessions/{親}/children/{子}/title`)。
"""
from __future__ import annotations

import asyncio
import logging

from fastapi import APIRouter, Form, Request

from backend._common.local_door import require_this_machine
from backend._common.errors import raise_error
from backend.account_fallback import fallback_settings
from backend.account_fallback.fallback_sensors import read_tab_break
from backend.account_fallback.fallback_settings import display_name_of
from backend.accounts.child_account import ChildAccount, choose_child_account
from backend.accounts.tab_claim import claimed
from backend.accounts.tier_account_settings import read_table
from backend.accounts.tier_accounts import home_account
from backend.cli.child_start import read_settings
from backend.routes.agent_messages import envelope, judge
from backend._common.state import (
    SessionDef,
    register_session,
    rename_session,
    sessions_meta,
    sessions_overview,
)
from backend.sleep.sleeper import sleep_now
from backend.terminal.routes import pty_send
from backend.terminal.runner import jsonl_path_for_session
from backend.terminal.session_resolver import ensure_pty_session_for
from backend.terminal.tab_tier import tab_tier

logger = logging.getLogger(__name__)
router = APIRouter()


def children_of(parent_id: str) -> list[str]:
    """そのタブの子のタブの id (= 立てた順)。 フォークのタブは数えない。"""
    return [m.id for m in sessions_meta.values() if m.child and m.parent_id == parent_id]


def _parent_tab(session_id: str) -> SessionDef:
    """子を立てる側のタブ。 無ければ 404。"""
    parent = sessions_meta.get(session_id)
    if parent is None:
        raise_error(404, "child_session_unknown_parent", f"親のタブが見つかりません: {session_id}", session=session_id)
    return parent


def _named_account(account: str | None) -> str | None:
    """呼び手が名指した口座。 名指しが無ければ None、 設定に無い口座なら 400。"""
    from backend._common.config import ACCOUNTS  # noqa: PLC0415
    account = (account or "").strip() or None
    if account is not None and account not in ACCOUNTS:
        known = ", ".join(ACCOUNTS)
        raise_error(400, "child_account_unknown", f"口座 {account} は設定にありません。 在る口座: {known}",
                    account=account, accounts=known)
    return account


def _account_of_new_child(parent: SessionDef, named: str | None) -> ChildAccount:
    """子の本来の口座と固定の印。 親のタブの選びが設定から消えた口座なら、 段の口座の表に戻る。"""
    from backend._common.config import ACCOUNTS  # noqa: PLC0415
    own_choice = parent.child_account if parent.child_account in ACCOUNTS else None
    tier = read_table().for_tier(tab_tier(parent.id))
    return choose_child_account(named=named, parent_choice=own_choice, tier_choice=tier.child,
                                forced=tier.force_child, parent_home=home_account(parent),
                                parent_pinned=parent.account_pinned, with_fallback=fallback_settings.read_rules())


def override_note(chosen: ChildAccount) -> str | None:
    """`tabs new` と `tabs child-account` が言う 1 行: 段が子に強いた口座が、 名指しや親の選びを上書きした時。 無ければ None。"""
    if chosen.account is None or not chosen.overridden:
        return None
    overridden = "・".join(display_name_of(account) for account in chosen.overridden)
    return f"この階層は {display_name_of(chosen.account)} のみなので {overridden} を上書きしました"


@router.post("/sessions/{session_id}/children")
async def post_child_session(
    request: Request,
    session_id: str,
    agent_id: str | None = Form(None),
    text: str = Form(...),
    title: str | None = Form(None),
    account: str | None = Form(None),
) -> dict:
    """タブの中の claude が、 子のタブを立てて最初の発話を渡す。 → 立てたタブの記録 (= `GET /sessions` の 1 件)。

    form:
        agent_id (str): 子のタブの agent (= `config.json` の `agents` の key)。 省くと親の agent の `child_agent`、
                        それも無ければ親と同じ agent
        text     (str): 子のタブの最初の発話に入れる本文 (= 渡す仕事)
        title    (str): 子のタブの名前 (= 省くと agent の既定の名前)
        account  (str): 子のタブの口座 (= `config.json` の `accounts` の key)。 省くと親のタブの `child_account`、
                        それも無ければ親の段の口座の表の子の口座 (表が無ければ既定の口座)

    答えは立てたタブの記録に `started` (= 最初の発話を渡せたか)・`stops_at_once` (= 子の口座が止める線の上で、
    立った直後の区切りで止まる時の口座。 そうでなければ null) と `account_override` (= 段が子に強いた口座が上書きした
    名指しや親の選びを言う 1 行。 無ければ null) を足した物。 本文の頭の `<child-start>` の塊に親が選んだ model と effort が在れば、
    タブの記録に覚える (= 入れ替えで起き直した子も同じ値で起動する。 `routes/rollover.py`)。
    """
    from backend._common.config import AGENT_MESSAGE_CHECK, AGENTS, CHILD_SESSIONS_MAX  # noqa: PLC0415
    # The account hold imports the account fallback, which sends its messages through the message route.
    from backend.account_hold.new_conversation_account import (  # noqa: PLC0415
        choose_account_for_new_conversation,
        stops_at_once,
    )
    require_this_machine(request, "child_session_local_only")
    parent = _parent_tab(session_id)
    agent_id = agent_id or (AGENTS.get(parent.agent_id) or {}).get("child_agent") or parent.agent_id
    if agent_id not in AGENTS:
        raise_error(400, "invalid_agent_id", "agent_id が無効です")
    if not text.strip():
        raise_error(400, "child_session_empty", "本文が空です")
    account = _named_account(account)
    held = children_of(session_id)
    if CHILD_SESSIONS_MAX is not None and len(held) >= CHILD_SESSIONS_MAX:
        raise_error(409, "child_session_limit",
                    f"このタブの子は {len(held)} 個で、 上限 ({CHILD_SESSIONS_MAX}) に届いています。 終わった子を閉じてから立ててください",
                    limit=CHILD_SESSIONS_MAX, children=", ".join(held))
    if AGENT_MESSAGE_CHECK:
        # 子は親の仕事の続き (= 同じ階層で立ち、 同じ境界を読む)。 宛先は親の今の会話にする。 記録が無い時だけ、
        # この機械のどの会話でもない名前 (= 何も読んでいない相手) で通す。
        record = jsonl_path_for_session(session_id)
        name = record.stem if record is not None else f"child:{session_id}"
        await judge(name, text, session_id)
    # The child works in its parent's tier from the start: its memo, its top page and `tabs list` know the tier
    # before its claude reports it, and a message that wakes it later starts it there.
    chosen = _account_of_new_child(parent, account)
    meta = register_session(agent_id, (title or "").strip() or None, parent_id=session_id,
                            account_id=chosen.account, child=True, tier=tab_tier(session_id),
                            account_pinned=chosen.pinned, parent_home=home_account(parent),
                            child_settings=read_settings(text), account_named=chosen.named)
    with claimed(meta.id):
        # a new conversation: while the child's own account is near its line it starts on the fallback
        if await asyncio.to_thread(choose_account_for_new_conversation, meta.id) is not None:
            sessions_overview.notify()
        try:
            await ensure_pty_session_for(meta.id)
        except Exception:
            logger.exception("child session spawn failed for %s", meta.id)
    # 子は親が立てたので、 封筒には親のタブ名をそのまま出す (= 送り主の名前を伏せる検査は、 相手を知らない
    # 連絡のための物)。
    result = await pty_send(meta.id, {"text": envelope(session_id, text), "enter": True}, None)
    logger.info("child session parent=%s child=%s agent=%s account=%s pinned=%s chars=%d started=%s",
                session_id, meta.id, agent_id, meta.account_id, meta.account_pinned, len(text), result.get("ok"))
    return {**meta.to_dict(), "started": bool(result.get("ok")),
            "stops_at_once": await asyncio.to_thread(stops_at_once, meta.id), "account_override": override_note(chosen)}


@router.get("/sessions/{session_id}/child-account")
async def get_child_account(request: Request, session_id: str, account: str | None = None) -> dict:
    """The account a child the tab opened now (`POST /sessions/{id}/children`, with `account` when given) would run on.
    Opens no tab and writes nothing. → `{"account": the account it would run on, "home": the account it would belong
    to, "pinned": bool, "override": the line `override_note` says or null}`; `home` is null when nothing names an
    account, `account` when there is no default one either."""
    # The account hold imports the account fallback, which sends its messages through the message route.
    from backend.account_hold.new_conversation_account import account_to_start_on  # noqa: PLC0415
    require_this_machine(request, "child_session_local_only")
    parent = _parent_tab(session_id)
    chosen = _account_of_new_child(parent, _named_account(account))
    # the fields of the child's record the account is chosen from, on a record that is never registered
    unopened = SessionDef(id="", agent_id=parent.agent_id, title="", created_at=0, child=True,
                          tier=tab_tier(session_id), account_id=chosen.account, account_pinned=chosen.pinned)
    return {"account": await asyncio.to_thread(account_to_start_on, unopened), "home": chosen.account,
            "pinned": chosen.pinned, "override": override_note(chosen)}


@router.get("/sessions/{session_id}/children")
async def get_children(request: Request, session_id: str) -> dict:
    """What holds each child of the tab now: the conditions that keep it from being at a break, as the child watch
    reads them (`child_watch/watch_sensors.py`: the sleep judgement asked by hand, a usage-limit stop taken into
    account). → `{"children": [{"id": …, "blocked_by": [...] | null}]}`; an empty list = the child is at a break (its
    claude waits for input with nothing running), null = the child is asleep. `tabs children` reads it, so that a
    child waiting for a command it started in the background is not shown as stopped."""
    require_this_machine(request, "child_session_local_only")
    if session_id not in sessions_meta:
        raise_error(404, "session_not_found", f"タブが見つかりません: {session_id}", session=session_id)

    def blocked_by(child_id: str) -> list[str] | None:
        if sessions_meta[child_id].sleep is not None:
            return None
        return list(read_tab_break(child_id).blocked_by)
    ids = children_of(session_id)
    found = await asyncio.gather(*(asyncio.to_thread(blocked_by, child_id) for child_id in ids))
    return {"children": [{"id": child_id, "blocked_by": held} for child_id, held in zip(ids, found)]}


@router.post("/sessions/{session_id}/children/{child_id}/sleep")
async def post_child_sleep(request: Request, session_id: str, child_id: str) -> dict:
    """親のタブが、 自分の子のタブの claude を今すぐ眠らせる。 → `{"ok": true}` (= 眠った、 または前から眠っている)。

    子が答えを書き終える間と、 その答えのコマンドが走る間は、 最大 60 秒待つ (= `sleeper.PASSING_WAIT_SEC`)。
    ほかの理由 (= 起こしの予約・声の通話・入れ替えの最中など) で眠らせられない時は 409 で、 理由を `reasons` に返す。
    """
    require_this_machine(request, "child_session_local_only")
    if child_id not in children_of(session_id):
        raise_error(404, "child_session_not_a_child", f"{child_id} は {session_id} の子のタブではありません",
                    session=session_id, child=child_id)
    if sessions_meta[child_id].sleep is not None:
        return {"ok": True, "already": True}
    reasons = await sleep_now(child_id)
    if reasons:
        raise_error(409, "child_sleep_refused", f"{child_id} を眠らせられません: {', '.join(reasons)}",
                    child=child_id, reasons=",".join(reasons))
    return {"ok": True, "already": False}


@router.post("/sessions/{session_id}/children/{child_id}/title")
async def post_child_title(request: Request, session_id: str, child_id: str, title: str = Form("")) -> dict:
    """The parent tab gives its own child the title of the work it holds now. → `{"ok": true, "title": ...}`."""
    require_this_machine(request, "child_session_local_only")
    if child_id not in children_of(session_id):
        raise_error(404, "child_session_not_a_child", f"{child_id} は {session_id} の子のタブではありません",
                    session=session_id, child=child_id)
    named = title.strip()
    if not named:
        raise_error(400, "child_title_required", "title が空です", child=child_id)
    rename_session(child_id, named)
    return {"ok": True, "title": named}
