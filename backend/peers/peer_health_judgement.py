"""What a machine's record says and how to tell the sender and the operator: no file, no network, no clock of its own.

Used by `peer_health.py` (the next record and the notices), `peer_send.py` and `outbox_flush.py` (the words for the sender).
"""
from __future__ import annotations

from datetime import datetime, timezone

# Why a message was kept (= `reason` of the answer), and the end of the code of the error when it could not be kept.
PEER_OFFLINE = "peer_offline"
PEER_UNREACHABLE = "peer_unreachable"
# The reason of a message kept only because earlier ones for the same machine are still waiting.
EARLIER_WAITING = "earlier_waiting"

_ERROR_CODE_PREFIX = "agent_message_"
_MINUTE_SEC = 60
_HOUR_SEC = 3600

# How long a machine must not answer before the operator is told (= two looks of the watch and a little more, so one
# missed look or a short sleep tells nobody).
DOWN_NOTICE_SEC = 600.0
# The two notices, and the field of a record that remembers the first one was sent (= the `since` it was sent for).
NOTICE_DOWN = "down"
NOTICE_BACK = "back"
DOWN_NOTICE_FIELD = "down_notice_since"
# What the other machine's Tailscale serve answers when the backend behind it does not take the connection (= it is not
# running): the serve is reached, so the error is not `unreachable`.
_BAD_GATEWAY = "http_502"


def next_record(previous: dict | None, *, ok: bool, error: str | None, tailnet: dict, now: datetime) -> dict:
    """The record of a machine after a look. `since` is when it came to be in its present state (= answering or not):
    it stays while the state does, and so does the mark that the notice for it was sent."""
    stamp = now.astimezone(timezone.utc).isoformat(timespec="seconds")
    unchanged = previous is not None and previous.get("ok") == ok and isinstance(previous.get("since"), str)
    record = {"ok": ok, "since": previous["since"] if unchanged else stamp, "checked_at": stamp,
              "last_error": error, "tailnet": {"online": tailnet.get("online"), "last_seen": tailnet.get("last_seen")}}
    if unchanged and not ok and previous.get(DOWN_NOTICE_FIELD):
        record[DOWN_NOTICE_FIELD] = previous[DOWN_NOTICE_FIELD]
    return record


def notice_of(previous: dict | None, record: dict, now: datetime, *, down_after_sec: float) -> str | None:
    """Which notice the operator gets for a look: `NOTICE_DOWN` the first time a machine has not answered for
    `down_after_sec`, `NOTICE_BACK` when it answers after that notice was sent, else None. `record` is `next_record`."""
    if record["ok"]:
        return NOTICE_BACK if (previous or {}).get(DOWN_NOTICE_FIELD) else None
    since = _parse(record["since"])
    if since is None or record.get(DOWN_NOTICE_FIELD) == record["since"]:
        return None
    return NOTICE_DOWN if (now - since).total_seconds() >= down_after_sec else None


def with_down_notice_mark(record: dict) -> dict:
    """`record` marked as having sent the down notice for its `since` (= a restart of the backend sends no second one)."""
    return {**record, DOWN_NOTICE_FIELD: record["since"]}


def _parse(text: object) -> datetime | None:
    try:
        moment = datetime.fromisoformat(text) if isinstance(text, str) else None
    except ValueError:
        return None
    return moment if moment is not None and moment.tzinfo is not None else None


def _down_reason_words(record: dict) -> str:
    """Why the machine does not answer, in one clause: from the tailnet first, then from the error of the call."""
    if (record.get("tailnet") or {}).get("online") is False:
        return "機械が tailnet に居ません (眠り・電源・網)"
    error = record.get("last_error")
    if error == "unreachable":
        return "接続が開きません (backend が止まっているか、ログインが切れています)"
    if error == "no_answer":
        return "接続は開きますが答えません (backend が固まっています)"
    if error == _BAD_GATEWAY:
        return "backend に繋がりません (http_502。backend が止まっているか、ログインが切れています)"
    if isinstance(error, str) and error.startswith("http_"):
        return f"誤りを返します ({error})"
    return "答えません"


def notice_words(kind: str, name: str, previous: dict | None, record: dict, now: datetime) -> tuple[str, str]:
    """The title and the body of a notice. For `NOTICE_BACK`, `previous` is the record that was down."""
    if kind == NOTICE_DOWN:
        return f"{name} の client に 10 分届きません", _down_reason_words(record)
    since = _parse((previous or {}).get(DOWN_NOTICE_FIELD))
    minutes = "" if since is None else f"{max(1, int((now - since).total_seconds()) // _MINUTE_SEC)} 分"
    return f"{name} の client に届くようになりました", f"{minutes}届いていませんでした"


def reason_of(record: dict | None) -> str:
    """Why a machine that did not answer keeps its messages waiting: it is off the tailnet, or it is on it (or that
    cannot be told) and does not answer."""
    online = ((record or {}).get("tailnet") or {}).get("online")
    return PEER_OFFLINE if online is False else PEER_UNREACHABLE


def error_code(record: dict | None) -> str:
    """The code of the error a message gets when it could not be kept either."""
    return _ERROR_CODE_PREFIX + reason_of(record)


def _ago(then: datetime, now: datetime) -> str:
    seconds = max(0, int((now - then).total_seconds()))
    if seconds < _HOUR_SEC:
        return f"{max(1, seconds // _MINUTE_SEC)} 分前"
    return f"{seconds // _HOUR_SEC} 時間前"


def _last_seen_text(last_seen: str | None, now: datetime) -> str:
    try:
        seen = datetime.fromisoformat(last_seen) if last_seen else None
    except ValueError:
        seen = None
    if seen is None or seen.tzinfo is None:
        return "最後に見えた時刻は分かりません"
    return f"最後に見えたのは {seen.astimezone().strftime('%Y-%m-%d %H:%M')} ({_ago(seen, now)})"


def unreachable_message(name: str, record: dict | None, now: datetime) -> str:
    """The sentence for the sender about a machine that did not answer."""
    tailnet = (record or {}).get("tailnet") or {}
    if tailnet.get("online") is False:
        return (f"{name} の機械は tailnet に出ていません。 {_last_seen_text(tailnet.get('last_seen'), now)}。 "
                "眠っているか、 電源か網が落ちています")
    if tailnet.get("online") is True:
        return f"{name} の機械は tailnet には出ていますが、 client の backend が答えません"
    return f"{name} の機械に繋がりませんでした"
