"""claude が ~/.claude/projects/<cwd-hash>/<session_id>.jsonl に書く構造化ログの 1 行を、
frontend の processStreamEvent.js が期待する event 形式に変換する純粋関数。

JSONL と旧 SDK-SSE event はほぼ同型 (= message.role + content[] + tool_result + usage)
なので変換は最小限。 差分だけ吸収する:
    - AskUserQuestion: JSONL は tool_use(name="AskUserQuestion") で表現 → ask_user_question
      event を別途 emit (= processStreamEvent 側は assistant の tool から除外して別 bubble)
    - result: JSONL に独立 result 行が無い → assistant の stop_reason=="end_turn" のとき
      usage / model を載せた result event を合成 (= MetaLine の token / model 表示用)
    - user 素プロンプト: JSONL は content=string (= ユーザ発言) → user_message event に変換
    - subagent 出力: isSidechain=True の行は親 chat に混ぜない (= skip)
    - 作業中に入った発話: claude は user 行にせず `attachment` 行 (= `queued_command`) で記録する
      → 手が空いている時の発話と同じ user_message event に変換
    - slash command の内部表現: `/clear` 等を tmux 経由で送ると claude は
      `<command-name>/clear</command-name>` 形式の XML を user 行として JSONL に書く。
      これはユーザ発話ではなく claude 内部表現なので chat には出さない (= skip)。
    - 設定した言語でない地の文: タブの Claude Code の `language` が日本語で、 返事の text block の
      地の文が英語なら `held_text` block に変える (= 画面は畳んで出し、 声と小窓は読まない。
      判定 = backend/_common/prose_language.py)。 Claude Code が自分で書く知らせの行は英語でも畳まない
"""
from __future__ import annotations

import hashlib
import re

# harness 内部表現 / interrupt marker の判定 regex は行レベル純粋プリミティブとして
# core/jsonl_predicates.py に集約 (= jsonl / terminal 両 subsystem が使う共有底層)。
from backend.jsonl.jsonl_predicates import HARNESS_XML_RE, peer_message_text, queued_prompt_text, unwrap_pasted
from backend.jsonl.jsonl_tail import parse_jsonl_timestamp
from backend._common.prose_language import foreign_prose


def _ts_ms(line: dict) -> int | None:
    """JSONL 行の ISO timestamp を epoch ms (int) に変換 (= 時系列表示ソートのキー)。"""
    sec = parse_jsonl_timestamp(line.get("timestamp"))
    return int(sec * 1000) if sec is not None else None

# harness が background task (= Monitor / バックグラウンド Bash 等) の完了時に user 行として
# JSONL に書く `<task-notification>...` ブロック。 これはユーザの発話ではなく harness 通知なので、
# user バブルで右寄せ表示せず専用の system カード (task_notification event) に変換する。
# ただし busy 判定 (jsonl_session_status.is_user_prompt) では除外しない: 完了通知を受けて claude が
# 実際に proactive turn を走らせるため、 その間 busy=True で停止可能なのが公式の正しい挙動。
_TASK_NOTIFICATION_RE = re.compile(r"^\s*<task-notification\b")


def _extract_tag(text: str, tag: str) -> str | None:
    m = re.search(rf"<{tag}>(.*?)</{tag}>", text, re.S)
    return m.group(1).strip() if m else None


def parse_task_notification(text: str) -> dict | None:
    """`<task-notification>` user 行を構造化 dict に parse する。 該当しなければ None。

    抽出: taskId / toolUseId / outputFile / status / summary / exitCode。
    exitCode は summary 末尾の `(exit code N)` から拾う (= 失敗時の赤表示用)。
    """
    if not _TASK_NOTIFICATION_RE.match(text):
        return None
    summary = _extract_tag(text, "summary")
    exit_code: int | None = None
    if summary:
        m = re.search(r"exit code (\d+)", summary)
        if m:
            exit_code = int(m.group(1))
    return {
        "taskId": _extract_tag(text, "task-id"),
        "toolUseId": _extract_tag(text, "tool-use-id"),
        "outputFile": _extract_tag(text, "output-file"),
        "status": _extract_tag(text, "status"),
        "summary": summary,
        "exitCode": exit_code,
    }


def task_notification_key(text: str, task: dict) -> str:
    """The one key of a `<task-notification>`, the same from both rows Claude Code writes for it (= the queueing
    `queue-operation` row and the `user` row of the turn it starts): its task id and a hash of its whole text. A task
    that notifies several times (= a Monitor) gets a key per notice, since the texts differ."""
    digest = hashlib.sha1(text.strip().encode("utf-8")).hexdigest()[:16]
    return f"task-notification-{task.get('taskId') or 'none'}-{digest}"


def jsonl_line_to_events(line: dict, language: str | None = None) -> list[dict]:
    """JSONL 1 行 (parsed dict) を 0 個以上の processStreamEvent event に変換する。

    language はそのタブの Claude Code の設定の `language` (= `state.session_language`)。
    対象外 (= type が assistant / user 以外、 sidechain、 空) は空リストを返す。
    """
    if not isinstance(line, dict):
        return []
    if line.get("isSidechain"):
        return []
    # 別の session から Claude Code の口で届いた連絡 (= 印の付いた行と作業中の行の両方。 先に拾う)
    peer = peer_message_text(line)
    if peer is not None:
        return [{"type": "user_message", "text": peer, "uuid": line.get("uuid"),
                 "parentUuid": line.get("parentUuid"), "ts": _ts_ms(line)}]
    if line.get("isMeta"):
        # harness が注入するメタメッセージ (= tool call の malformed retry 指示 / caveat 等)。
        # ユーザー発言でも claude の応答でもないので chat には出さない。
        return []
    line_type = line.get("type")
    if line_type == "assistant":
        return _assistant_events(line, language)
    if line_type == "user":
        return _user_events(line)
    if line_type == "system":
        return _system_events(line)
    if line_type == "attachment":
        return _attachment_events(line)
    if line_type == "queue-operation":
        return _queue_operation_events(line)
    if line_type == "mode":
        return [{
            "type": "mode",
            "mode": line.get("mode") or "",
        }]
    if line_type == "permission-mode":
        return [{
            "type": "permission_mode",
            "permissionMode": line.get("permissionMode") or "",
        }]
    return []


def _attachment_events(line: dict) -> list[dict]:
    """`attachment` 行を event 化。 中身を見たい subtype は専用 event を出し、 残りは
    汎用 attachment カードに畳む。 deferred_tools_delta / date_change は内部メタなので skip。
    """
    a = line.get("attachment") or {}
    sub = a.get("type")
    uuid = line.get("uuid") or line.get("parentUuid")

    # hooks エラーは黄色 inline 警告で必ず出す (= ブラックボックス NG)。
    if sub == "hook_non_blocking_error":
        return [{
            "type": "hook_error",
            "uuid": uuid,
            "hookName": a.get("hookName") or "",
            "hookEvent": a.get("hookEvent") or "",
            "toolUseID": a.get("toolUseID") or "",
            "exitCode": a.get("exitCode"),
            "stderr": a.get("stderr") or "",
            "stdout": a.get("stdout") or "",
            "command": a.get("command") or "",
            "durationMs": a.get("durationMs"),
            "timestamp": line.get("timestamp"),
        }]

    # 予算情報は session-level に流して StatusBar に出す (= chat には出さない)。
    if sub == "budget_usd":
        return [{
            "type": "budget",
            "used": a.get("used"),
            "total": a.get("total"),
            "remaining": a.get("remaining"),
        }]

    # claude の作業中に端末から入った発話 (= 人が打った物と、 別のタブからの連絡)。 記録に在るのは
    # この行だけなので、 ここで渡さないと画面は記録から発話を戻せない (= 連絡は吹き出しが出ず、
    # 人が打った分は読み込み直しで消える)。 手が空いている時の発話と同じ形にする。
    if sub == "queued_command":
        text = queued_prompt_text(line)
        if text is None or not text.strip() or HARNESS_XML_RE.match(text.strip()):
            return []
        return [{"type": "user_message", "text": unwrap_pasted(text), "uuid": line.get("uuid"), "ts": _ts_ms(line)}]

    # ここから先で chat に出すのはユーザー手動添付の `file` のみ。
    # task_reminder は session_status 経路で agent_status.tasks に流し込んで専用パネルに
    # 集約する (= 同じ snapshot を毎ターン chat に貼らない)。
    # その他 subtype (skill_listing / edited_text_file / compact_file_reference /
    # command_permissions / auto_mode / deferred_tools_delta / date_change) は内部メタ寄りなので
    # chat には出さない (2026-06-12 棚卸し)。 queued_command のうち task の完了通知は
    # queue-operation の行から拾う (= `_queue_operation_events`)。
    if sub == "file":
        return [{
            "type": "attachment",
            "uuid": uuid,
            "subtype": sub,
            "attachment": a,
        }]
    return []


def _queue_operation_events(line: dict) -> list[dict]:
    """`queue-operation` の enqueue 行は内容に `<task-notification>` を含むことがある
    (= ScheduleWakeup / Cron / Monitor 等の完了通知)。 これは既存 user 行経由でも来るが、
    Fable 5 で queue-operation 経由のみで来るケースがあるので拾う。 両方の行が在る時に画面のカードが
    1 枚になるよう、 uuid は行の物でなく知らせの鍵 (`task_notification_key`) にする。
    """
    if line.get("operation") != "enqueue":
        return []
    content = line.get("content") or ""
    task = parse_task_notification(content) if isinstance(content, str) else None
    if task is None:
        return []
    return [{"type": "task_notification", "uuid": task_notification_key(content, task), "ts": _ts_ms(line), **task}]


def subagent_line_to_events(line: dict) -> list[dict]:
    """サブエージェント (= Task で起動した子 agent、 isSidechain=True) の 1 行を表示用 event に
    変換する。 親 chat 用の jsonl_line_to_events は sidechain を skip するが、 専用ビュー
    (= subagents_routes) では中身を見せたいので sidechain チェックを外して同じ
    assistant / user / system 変換を通す。"""
    if not isinstance(line, dict):
        return []
    if line.get("isMeta"):
        return []
    line_type = line.get("type")
    if line_type == "assistant":
        return _assistant_events(line)
    if line_type == "user":
        return _user_events(line)
    if line_type == "system":
        return _system_events(line)
    return []


def _system_events(line: dict) -> list[dict]:
    """system 行のうち frontend にとって意味があるものだけを event 化する。

    対応 subtype:
    - compact_boundary: 会話圧縮の境界 → CompactBanner 用 metadata
    - api_error: Anthropic API 側のエラー (= 529 overloaded / 401 / network down 等)。
      ブラックボックス化させない (= 2026-06-12 確定、 Fable 5 で多発するため必須)
    - turn_duration: 1 ターンの処理時間メタ。 直近 assistant bubble に紐付け表示
    - stop_hook_summary / away_summary / scheduled_task_fire 等は chat 非表示で skip
    """
    sub = line.get("subtype")
    if sub == "compact_boundary":
        # Claude Code writes these in the row's `compactMetadata`; a value in the row itself is read when it is absent.
        nested = line.get("compactMetadata")
        nested = nested if isinstance(nested, dict) else {}
        return [{
            "type": "system",
            "subtype": "compact_boundary",
            "uuid": line.get("uuid"),
            "compactMetadata": {key: nested.get(key, line.get(key))
                                for key in ("trigger", "preTokens", "postTokens", "durationMs")},
        }]
    if sub == "api_error":
        err = line.get("error") or {}
        return [{
            "type": "system_error",
            "uuid": line.get("uuid"),
            "level": line.get("level") or "error",
            "formatted": err.get("formatted") or err.get("message") or "API error",
            "status": err.get("status"),
            "requestId": err.get("requestId"),
            "isNetworkDown": bool(err.get("isNetworkDown")),
            "retryInMs": line.get("retryInMs"),
            "retryAttempt": line.get("retryAttempt"),
            "timestamp": line.get("timestamp"),
        }]
    if sub == "turn_duration":
        return [{
            "type": "turn_duration",
            "uuid": line.get("uuid"),
            "parentUuid": line.get("parentUuid"),
            "durationMs": line.get("durationMs"),
            "messageCount": line.get("messageCount"),
            "timestamp": line.get("timestamp"),
        }]
    # local_command: `/model claude-opus4-7` 等 slash command の実行記録。
    # scheduled_task_fire: `/loop` wakeup 等で claude が起きた時の発火 record。
    # どちらも折りたたみ system カードに畳む (= ブラックボックス回避だが目立たせない)。
    if sub in ("local_command", "scheduled_task_fire"):
        return [{
            "type": "system_note",
            "uuid": line.get("uuid"),
            "subtype": sub,
            "content": line.get("content") or "",
            "level": line.get("level") or "info",
            "timestamp": line.get("timestamp"),
        }]
    return []


def _is_claude_code_notice(line: dict) -> bool:
    """Claude Code が自分で書く知らせ (= 上限・ログイン・API のエラー) の行か。 モデルの返事ではない。"""
    return bool(line.get("isApiErrorMessage")) or (line.get("message") or {}).get("model") == "<synthetic>"


def _assistant_events(line: dict, language: str | None = None) -> list[dict]:
    msg = line.get("message") or {}
    content = msg.get("content") or []
    if not isinstance(content, list):
        return []
    if _is_claude_code_notice(line):
        language = None  # 止まった理由を操作者が読む行なので畳まない
    content = [_held(_without_signature(b), language) for b in content]

    # claude は 1 Anthropic message を複数 JSONL 行に分けて書く (= 同 message.id で
    # tool_use ブロックを別行で出す等)。 frontend の useStreamBuffer は uuid 単位で
    # bubble を dedup / merge するので、 行固有の line uuid ではなく message.id を
    # 使うことで「同じ assistant 発言」 を 1 bubble に集約させる。
    bubble_uuid = msg.get("id") or line.get("uuid")
    events: list[dict] = [{
        "type": "assistant",
        "message": {"content": content},
        "uuid": bubble_uuid,
        # ts = JSONL 行の timestamp (= 時系列表示ソートのキー、 到着順に依存せず順序を保つ)。
        "ts": _ts_ms(line),
    }]

    # AskUserQuestion は専用 bubble 用に別 event でも出す (= assistant 側は tool から除外される)
    for block in content:
        if not isinstance(block, dict):
            continue
        if block.get("type") == "tool_use" and block.get("name") == "AskUserQuestion":
            events.append({
                "type": "ask_user_question",
                "tool_use_id": block.get("id"),
                "input": block.get("input") or {},
            })

    # turn 完了時のメタ (= 直近 agent bubble に token / model を埋める)。
    # tool_use は turn 継続中 (= 次の assistant 行で続く) なので result を合成しない。
    # それ以外の確定 stop_reason (end_turn / max_tokens / refusal / pause_turn /
    # model_context_window_exceeded 等) は全部 result として送って、 MessageItem の
    # StopReasonChip / MetaLine / streaming flag を正しく落とす。
    stop_reason = msg.get("stop_reason")
    if stop_reason and stop_reason != "tool_use":
        model = msg.get("model")
        events.append({
            "type": "result",
            "usage": msg.get("usage"),
            "stop_reason": stop_reason,
            "modelUsage": {model: {}} if model else None,
            # refusal は MessageItem 側で danger chip を出させる。
            "is_error": stop_reason == "refusal",
            # 4.8 で公開化された refusal の理由詳細 (= stop_details)。 refusal 時のみ載せ、
            # MessageItem が danger chip に理由を inline 表示する。
            "stop_details": msg.get("stop_details") if stop_reason == "refusal" else None,
        })

    return events


# assistant event の中の block の種類 (= event の種類ではない。 契約 = sse-events.yaml の assistant.content)
HELD_TEXT = "held_text"


def _without_signature(block):
    """thinking の block から署名を外す。 API へ返す時のための物で画面は使わず、 乱数の形で圧縮も効かない
    (= 実測で gzip 後の履歴の 45〜60%)。"""
    if isinstance(block, dict) and "signature" in block:
        return {key: value for key, value in block.items() if key != "signature"}
    return block


def _held(block, language: str | None):
    """設定した言語でない地の文の text block を `held_text` に変える (= 他の block はそのまま)。"""
    if isinstance(block, dict) and block.get("type") == "text" and foreign_prose(block.get("text") or "", language):
        return {**block, "type": HELD_TEXT}
    return block


def _user_events(line: dict) -> list[dict]:
    msg = line.get("message") or {}
    content = msg.get("content")

    # 素のプロンプト (= ユーザ発言) は content=string で来る
    if isinstance(content, str):
        text = content.strip()
        if not text:
            return []
        # background task の完了通知は専用 system カードに変換 (= user バブルにしない)
        task = parse_task_notification(text)
        if task is not None:
            return [{"type": "task_notification", "uuid": task_notification_key(text, task), "ts": _ts_ms(line),
                     **task}]
        # claude TUI の slash command / stdout 内部表現は user 発話ではないので chat には出さない
        if HARNESS_XML_RE.match(text):
            return []
        return [{"type": "user_message", "text": unwrap_pasted(content), "uuid": line.get("uuid"),
                 "parentUuid": line.get("parentUuid"), "ts": _ts_ms(line)}]

    if isinstance(content, list):
        has_tool_result = any(
            isinstance(b, dict) and b.get("type") == "tool_result" for b in content
        )
        if has_tool_result:
            # 既存 tool_use に結果を紐付ける経路 (= processStreamEvent が処理)
            return [{"type": "user", "message": {"content": content}, "ts": _ts_ms(line)}]
        # tool_result でない array (= text block のユーザ発言) は user_message に畳む
        texts = [
            b.get("text", "")
            for b in content
            if isinstance(b, dict) and b.get("type") == "text"
        ]
        joined = "".join(texts).strip()
        if joined:
            return [{"type": "user_message", "text": unwrap_pasted("".join(texts)), "uuid": line.get("uuid"),
                     "parentUuid": line.get("parentUuid"), "ts": _ts_ms(line)}]

    return []
