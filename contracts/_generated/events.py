"""GENERATED FILE — do not edit by hand.

Source: contracts/schema/sse-events.yaml
Generator: contracts/codegen/gen-python.py
Regenerate: cd contracts && python codegen/gen-python.py
"""
from __future__ import annotations

from typing import Any, Literal, Optional, Union
from pydantic import BaseModel, ConfigDict, Field

SCHEMA_VERSION = "1.2"


class UserEvent(BaseModel):
    """tool_result を含む user 行 (= 既存 tool_use への結果紐付け専用、 表示バブルは作らない)"""
    model_config = ConfigDict(extra="forbid")
    type: Literal["user"]
    sid: Optional[str] = None  # session id (= 配送 envelope が注入)
    corr_id: Optional[str] = None  # W3C trace_id 頭 8 文字 (= 配送 envelope が注入)
    message: dict[str, Any]
    ts: Optional[int] = None  # epoch ms of the row's timestamp (= the end time of the tool calls whose results the row holds; null when the row has none)


class UserMessageEvent(BaseModel):
    """ユーザ発話 (= claude が JSONL の user 行に書いた瞬間)"""
    model_config = ConfigDict(extra="forbid")
    type: Literal["user_message"]
    sid: str  # session id (= UI 上のタブ ID)
    uuid: str  # server 生成、 dedup key
    text: str  # ユーザ発話本文
    corr_id: str  # W3C trace_id 頭 8 文字、 log 結合用
    parentUuid: Optional[str] = None  # 親 message uuid (= fork lineage)
    content: Optional[dict[str, Any]] = None  # raw JSONL content (= tool_result 含む list / string 両対応)
    ts: Optional[int] = None  # epoch ms (= 時系列表示ソートキー)
    send_id: Optional[str] = None  # client 発行 Idempotency-Key。 楽観 bubble ↔ 実 bubble の厳密対応付けに使う。 backend restart / TTL 超え / 対応付け失敗時は null


class AssistantEvent(BaseModel):
    """claude 応答 (= text / held_text / thinking / tool_use ブロック含む)"""
    model_config = ConfigDict(extra="forbid")
    type: Literal["assistant"]
    sid: str
    uuid: str  # Anthropic message.id (= 同 message の delta frame 集約用)
    corr_id: str
    message: dict[str, Any]
    parentUuid: Optional[str] = None
    meta: Optional[dict[str, Any]] = None  # duration_ms 等の補助メタ
    ts: Optional[int] = None  # epoch ms (= 時系列表示ソートキー)


class ResultEvent(BaseModel):
    """ターン完了メタ (= usage / stop_reason / model)"""
    model_config = ConfigDict(extra="forbid")
    type: Literal["result"]
    sid: str
    uuid: Optional[str] = None  # 親 assistant bubble の uuid
    corr_id: str
    stop_reason: str  # end_turn / max_tokens / refusal / pause_turn / model_context_window_exceeded 等
    usage: Optional[dict[str, Any]] = None  # input_tokens / output_tokens / cache_*
    modelUsage: Optional[dict[str, Any]] = None  # model 名 -> usage 写像
    stop_details: Optional[dict[str, Any]] = None  # refusal 時の詳細 (= 4.8 で公開化)
    is_error: Optional[bool] = None  # stop_reason == refusal で true
    total_cost_usd: Optional[float] = None
    num_turns: Optional[int] = None
    duration_ms: Optional[int] = None


class AskUserQuestionEvent(BaseModel):
    """AskUserQuestion tool 呼び出し (= ユーザに選択肢提示)"""
    model_config = ConfigDict(extra="forbid")
    type: Literal["ask_user_question"]
    sid: str
    corr_id: str
    tool_use_id: str  # Anthropic tool_use id (= 回答時の紐付け key)
    input: dict[str, Any]  # AskUserQuestion の questions array を含む


class TaskNotificationEvent(BaseModel):
    """background task (= Monitor / バックグラウンド Bash / ScheduleWakeup / Cron) の完了通知"""
    model_config = ConfigDict(extra="forbid")
    type: Literal["task_notification"]
    sid: str
    uuid: str  # the notice's key (= task id + hash of its text), the same from the queue-operation row and the user row Claude Code writes for one notice, so that the screen shows it once
    corr_id: str
    taskId: str
    toolUseId: Optional[str] = None
    outputFile: Optional[str] = None
    status: str  # completed / failed / cancelled 等
    summary: Optional[str] = None
    exitCode: Optional[int] = None  # summary 末尾の (exit code N) から抽出
    ts: Optional[int] = None  # epoch ms (= 時系列表示ソートキー)


class SystemEvent(BaseModel):
    """system banner (= compact_boundary 等の境界情報)"""
    model_config = ConfigDict(extra="forbid")
    type: Literal["system"]
    sid: str
    uuid: Optional[str] = None
    corr_id: str
    subtype: Literal["compact_boundary"]
    compactMetadata: Optional[dict[str, Any]] = None  # subtype == compact_boundary のみ


class SystemErrorEvent(BaseModel):
    """Anthropic API error (= 529 overloaded / 401 unauthorized / network down 等)"""
    model_config = ConfigDict(extra="forbid")
    type: Literal["system_error"]
    sid: str
    uuid: Optional[str] = None
    corr_id: str
    level: Literal["info", "warn", "error"]
    formatted: str  # ユーザ向け表示文字列
    status: Optional[int] = None  # HTTP status code
    requestId: Optional[str] = None
    isNetworkDown: Optional[bool] = None
    retryInMs: Optional[int] = None
    retryAttempt: Optional[int] = None
    timestamp: Optional[str] = None


class HookErrorEvent(BaseModel):
    """claude CLI hook 実行の non-blocking 失敗記録"""
    model_config = ConfigDict(extra="forbid")
    type: Literal["hook_error"]
    sid: str
    uuid: Optional[str] = None
    corr_id: str
    hookName: str
    hookEvent: str  # PreToolUse / PostToolUse / UserPromptSubmit 等
    toolUseID: Optional[str] = None
    exitCode: Optional[int] = None
    stderr: Optional[str] = None
    stdout: Optional[str] = None
    command: Optional[str] = None
    durationMs: Optional[int] = None
    timestamp: Optional[str] = None


class SystemNoteEvent(BaseModel):
    """slash command (/model 等) / scheduled task fire (/loop wakeup 等) の発火記録"""
    model_config = ConfigDict(extra="forbid")
    type: Literal["system_note"]
    sid: str
    uuid: Optional[str] = None
    corr_id: str
    subtype: Literal["local_command", "scheduled_task_fire"]
    content: str
    level: Optional[Literal["info", "warn", "error"]] = None
    timestamp: Optional[str] = None


class AttachmentEvent(BaseModel):
    """ユーザ手動ファイル添付 (= user メッセージに紐付く file 添付)"""
    model_config = ConfigDict(extra="forbid")
    type: Literal["attachment"]
    sid: str
    uuid: str
    corr_id: str
    subtype: Literal["file"]
    attachment: dict[str, Any]  # raw attachment dict (= path / mime / size 等)


class BudgetEvent(BaseModel):
    """予算情報 (= 5h / 7d limit に対する現在使用額)"""
    model_config = ConfigDict(extra="forbid")
    type: Literal["budget"]
    sid: str
    corr_id: str
    used: Optional[float] = None  # 現在使用 USD
    total: Optional[float] = None  # 上限 USD
    remaining: Optional[float] = None  # 残 USD


class ModeEvent(BaseModel):
    """/plan on / off 等のモード切替"""
    model_config = ConfigDict(extra="forbid")
    type: Literal["mode"]
    sid: str
    corr_id: str
    mode: str  # default / plan / 等


class PermissionModeEvent(BaseModel):
    """permission mode 切替 (= acceptAll / acceptEdits / plan / default)"""
    model_config = ConfigDict(extra="forbid")
    type: Literal["permission_mode"]
    sid: str
    corr_id: str
    permissionMode: str


class TurnDurationEvent(BaseModel):
    """1 ターンの処理時間メタ (= Fable 5 で result event の duration_ms 欠落分の代替経路)"""
    model_config = ConfigDict(extra="forbid")
    type: Literal["turn_duration"]
    sid: str
    uuid: Optional[str] = None
    corr_id: str
    parentUuid: Optional[str] = None  # 親 agent bubble uuid (= meta 反映先)
    durationMs: int
    messageCount: Optional[int] = None
    timestamp: Optional[str] = None


class StopHookSummaryEvent(BaseModel):
    """stop hook (= turn 完了時の集約 hook) の summary、 batch メタ"""
    model_config = ConfigDict(extra="forbid")
    type: Literal["stop_hook_summary"]
    sid: str
    corr_id: str
    summary: Optional[str] = None


class AwaySummaryEvent(BaseModel):
    """away (= 離席中) hook の集約 summary、 batch メタ"""
    model_config = ConfigDict(extra="forbid")
    type: Literal["away_summary"]
    sid: str
    corr_id: str
    summary: Optional[str] = None


class PromptStateEvent(BaseModel):
    """tmux pane の入力待ち検出状態 (= prompt detector、 遷移 or excerpt 変化時のみ)"""
    model_config = ConfigDict(extra="forbid")
    type: Literal["prompt_state"]
    sid: str
    corr_id: str
    state: str  # active / tui / inline_tui / text_prompt / idle
    category: Optional[str] = None  # text_prompt の内訳 (= yn / password / otp / choice / generic)、 他 state は null
    excerpt: Optional[str] = None  # pane 末尾の抜粋 (= banner 表示用、 picker は option 範囲)
    bypass_mode_visible: Optional[bool] = None  # ⏵⏵ bypass permissions chip が pane に見えてるか
    reason: Optional[str] = None  # 判定根拠 (= debug 用、 tier 名 + signature)
    input_mode: Optional[str] = None  # quick-reply UI の型 (= numbers / yn / arrows / none)
    options: Optional[list[str]] = None  # 数字 option (= 順序保持、 重複除去)
    key_requires_enter: Optional[bool] = None  # 1 打鍵後に Enter が要るか (= shell prompt true / Ink dialog false)


class HistoryRefetchEvent(BaseModel):
    """stream のつなぎ直しの流し直しが、 画面の位置まで届かなかった印 (= 画面を閉じている間に書かれた行が窓の上限を超えた)。 画面は cache を捨てて履歴を取り直す"""
    model_config = ConfigDict(extra="forbid")
    type: Literal["history_refetch"]
    sid: str  # session id (= 配送 envelope が注入)
    corr_id: str  # W3C trace_id 頭 8 文字 (= 配送 envelope が注入)


class SendFailedEvent(BaseModel):
    """画面から送った発話を、 起動中のタブのために預かって後で打ったが、 Claude が受け取らなかった印。 画面はその送信の吹き出しを届いていない形にし、 文を入力欄へ戻す"""
    model_config = ConfigDict(extra="forbid")
    type: Literal["send_failed"]
    sid: str  # session id
    corr_id: str  # W3C trace_id 頭 8 文字 (= 配送 envelope が注入)
    send_id: str  # 画面が送信に付けた id (= Idempotency-Key)


AnyEvent = Union[UserEvent, UserMessageEvent, AssistantEvent, ResultEvent, AskUserQuestionEvent, TaskNotificationEvent, SystemEvent, SystemErrorEvent, HookErrorEvent, SystemNoteEvent, AttachmentEvent, BudgetEvent, ModeEvent, PermissionModeEvent, TurnDurationEvent, StopHookSummaryEvent, AwaySummaryEvent, PromptStateEvent, HistoryRefetchEvent, SendFailedEvent]

EVENT_BY_TYPE: dict[str, type[BaseModel]] = {
    "user": UserEvent,
    "user_message": UserMessageEvent,
    "assistant": AssistantEvent,
    "result": ResultEvent,
    "ask_user_question": AskUserQuestionEvent,
    "task_notification": TaskNotificationEvent,
    "system": SystemEvent,
    "system_error": SystemErrorEvent,
    "hook_error": HookErrorEvent,
    "system_note": SystemNoteEvent,
    "attachment": AttachmentEvent,
    "budget": BudgetEvent,
    "mode": ModeEvent,
    "permission_mode": PermissionModeEvent,
    "turn_duration": TurnDurationEvent,
    "stop_hook_summary": StopHookSummaryEvent,
    "away_summary": AwaySummaryEvent,
    "prompt_state": PromptStateEvent,
    "history_refetch": HistoryRefetchEvent,
    "send_failed": SendFailedEvent,
}
