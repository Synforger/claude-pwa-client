/** GENERATED FILE — do not edit by hand.
 * Source: contracts/schema/sse-events.yaml
 * Regenerate: cd contracts && npm run codegen:types
 */

export const SSE_EVENTS_SCHEMA_VERSION = "1.2" as const

/** tool_result を含む user 行 (= 既存 tool_use への結果紐付け専用、 表示バブルは作らない) */
export interface UserEvent {
  type: "user"
  /** session id (= 配送 envelope が注入) */
  sid?: string
  /** W3C trace_id 頭 8 文字 (= 配送 envelope が注入) */
  corr_id?: string
  message: {
    /** raw JSONL content list (= tool_result block 含む) */
    content: unknown[]
  }
  /** epoch ms of the row's timestamp (= the end time of the tool calls whose results the row holds; null when the row has none) */
  ts?: number | null
}

/** ユーザ発話 (= claude が JSONL の user 行に書いた瞬間) */
export interface UserMessageEvent {
  type: "user_message"
  /** session id (= UI 上のタブ ID) */
  sid: string
  /** server 生成、 dedup key */
  uuid: string
  /** ユーザ発話本文 */
  text: string
  /** W3C trace_id 頭 8 文字、 log 結合用 */
  corr_id: string
  /** 親 message uuid (= fork lineage) */
  parentUuid?: string | null
  /** raw JSONL content (= tool_result 含む list / string 両対応) */
  content?: Record<string, unknown>
  /** epoch ms (= 時系列表示ソートキー) */
  ts?: number | null
  /** client 発行 Idempotency-Key。 楽観 bubble ↔ 実 bubble の厳密対応付けに使う。 backend restart / TTL 超え / 対応付け失敗時は null */
  send_id?: string | null
}

/** claude 応答 (= text / held_text / thinking / tool_use ブロック含む) */
export interface AssistantEvent {
  type: "assistant"
  sid: string
  /** Anthropic message.id (= 同 message の delta frame 集約用) */
  uuid: string
  corr_id: string
  message: {
    /** text / held_text / thinking / tool_use ブロック list */
    content: ({
        type?: "text" | "held_text" | "thinking" | "tool_use"
      } & Record<string, unknown>)[]
  } & Record<string, unknown>
  parentUuid?: string | null
  /** duration_ms 等の補助メタ */
  meta?: Record<string, unknown>
  /** epoch ms (= 時系列表示ソートキー) */
  ts?: number | null
}

/** ターン完了メタ (= usage / stop_reason / model) */
export interface ResultEvent {
  type: "result"
  sid: string
  /** 親 assistant bubble の uuid */
  uuid?: string
  corr_id: string
  /** end_turn / max_tokens / refusal / pause_turn / model_context_window_exceeded 等 */
  stop_reason: string
  /** input_tokens / output_tokens / cache_* */
  usage?: Record<string, unknown>
  /** model 名 -> usage 写像 */
  modelUsage?: Record<string, unknown>
  /** refusal 時の詳細 (= 4.8 で公開化) */
  stop_details?: Record<string, unknown> | null
  /** stop_reason == refusal で true */
  is_error?: boolean
  total_cost_usd?: number
  num_turns?: number
  duration_ms?: number
}

/** AskUserQuestion tool 呼び出し (= ユーザに選択肢提示) */
export interface AskUserQuestionEvent {
  type: "ask_user_question"
  sid: string
  corr_id: string
  /** Anthropic tool_use id (= 回答時の紐付け key) */
  tool_use_id: string
  /** AskUserQuestion の questions array を含む */
  input: {
    questions?: (Record<string, unknown>)[]
  }
}

/** background task (= Monitor / バックグラウンド Bash / ScheduleWakeup / Cron) の完了通知 */
export interface TaskNotificationEvent {
  type: "task_notification"
  sid: string
  /** the notice's key (= task id + hash of its text), the same from the queue-operation row and the user row Claude Code writes for one notice, so that the screen shows it once */
  uuid: string
  corr_id: string
  taskId: string
  toolUseId?: string
  outputFile?: string
  /** completed / failed / cancelled 等 */
  status: string
  summary?: string
  /** summary 末尾の (exit code N) から抽出 */
  exitCode?: number | null
  /** epoch ms (= 時系列表示ソートキー) */
  ts?: number | null
}

/** system banner (= compact_boundary 等の境界情報) */
export interface SystemEvent {
  type: "system"
  sid: string
  uuid?: string
  corr_id: string
  subtype: "compact_boundary"
  /** subtype == compact_boundary のみ */
  compactMetadata?: {
    trigger?: string
    preTokens?: number
    postTokens?: number
    durationMs?: number
  }
}

/** Anthropic API error (= 529 overloaded / 401 unauthorized / network down 等) */
export interface SystemErrorEvent {
  type: "system_error"
  sid: string
  uuid?: string
  corr_id: string
  level: "info" | "warn" | "error"
  /** ユーザ向け表示文字列 */
  formatted: string
  /** HTTP status code */
  status?: number | null
  requestId?: string
  isNetworkDown?: boolean
  retryInMs?: number | null
  retryAttempt?: number | null
  timestamp?: string
}

/** claude CLI hook 実行の non-blocking 失敗記録 */
export interface HookErrorEvent {
  type: "hook_error"
  sid: string
  uuid?: string
  corr_id: string
  hookName: string
  /** PreToolUse / PostToolUse / UserPromptSubmit 等 */
  hookEvent: string
  toolUseID?: string
  exitCode?: number | null
  stderr?: string
  stdout?: string
  command?: string
  durationMs?: number | null
  timestamp?: string
}

/** slash command (/model 等) / scheduled task fire (/loop wakeup 等) の発火記録 */
export interface SystemNoteEvent {
  type: "system_note"
  sid: string
  uuid?: string
  corr_id: string
  subtype: "local_command" | "scheduled_task_fire"
  content: string
  level?: "info" | "warn" | "error"
  timestamp?: string
}

/** ユーザ手動ファイル添付 (= user メッセージに紐付く file 添付) */
export interface AttachmentEvent {
  type: "attachment"
  sid: string
  uuid: string
  corr_id: string
  subtype: "file"
  /** raw attachment dict (= path / mime / size 等) */
  attachment: Record<string, unknown>
}

/** 予算情報 (= 5h / 7d limit に対する現在使用額) */
export interface BudgetEvent {
  type: "budget"
  sid: string
  corr_id: string
  /** 現在使用 USD */
  used?: number
  /** 上限 USD */
  total?: number
  /** 残 USD */
  remaining?: number
}

/** /plan on / off 等のモード切替 */
export interface ModeEvent {
  type: "mode"
  sid: string
  corr_id: string
  /** default / plan / 等 */
  mode: string
}

/** permission mode 切替 (= acceptAll / acceptEdits / plan / default) */
export interface PermissionModeEvent {
  type: "permission_mode"
  sid: string
  corr_id: string
  permissionMode: string
}

/** 1 ターンの処理時間メタ (= Fable 5 で result event の duration_ms 欠落分の代替経路) */
export interface TurnDurationEvent {
  type: "turn_duration"
  sid: string
  uuid?: string
  corr_id: string
  /** 親 agent bubble uuid (= meta 反映先) */
  parentUuid?: string | null
  durationMs: number
  messageCount?: number
  timestamp?: string
}

/** stop hook (= turn 完了時の集約 hook) の summary、 batch メタ */
export interface StopHookSummaryEvent {
  type: "stop_hook_summary"
  sid: string
  corr_id: string
  summary?: string
}

/** away (= 離席中) hook の集約 summary、 batch メタ */
export interface AwaySummaryEvent {
  type: "away_summary"
  sid: string
  corr_id: string
  summary?: string
}

/** tmux pane の入力待ち検出状態 (= prompt detector、 遷移 or excerpt 変化時のみ) */
export interface PromptStateEvent {
  type: "prompt_state"
  sid: string
  corr_id: string
  /** active / tui / inline_tui / text_prompt / idle */
  state: string
  /** text_prompt の内訳 (= yn / password / otp / choice / generic)、 他 state は null */
  category?: string | null
  /** pane 末尾の抜粋 (= banner 表示用、 picker は option 範囲) */
  excerpt?: string
  /** ⏵⏵ bypass permissions chip が pane に見えてるか */
  bypass_mode_visible?: boolean
  /** 判定根拠 (= debug 用、 tier 名 + signature) */
  reason?: string
  /** quick-reply UI の型 (= numbers / yn / arrows / none) */
  input_mode?: string
  /** 数字 option (= 順序保持、 重複除去) */
  options?: string[]
  /** 1 打鍵後に Enter が要るか (= shell prompt true / Ink dialog false) */
  key_requires_enter?: boolean
}

/** stream のつなぎ直しの流し直しが、 画面の位置まで届かなかった印 (= 画面を閉じている間に書かれた行が窓の上限を超えた)。 画面は cache を捨てて履歴を取り直す */
export interface HistoryRefetchEvent {
  type: "history_refetch"
  /** session id (= 配送 envelope が注入) */
  sid: string
  /** W3C trace_id 頭 8 文字 (= 配送 envelope が注入) */
  corr_id: string
}

/** 画面から送った発話を、 起動中のタブのために預かって後で打ったが、 Claude が受け取らなかった印。 画面はその送信の吹き出しを届いていない形にし、 文を入力欄へ戻す */
export interface SendFailedEvent {
  type: "send_failed"
  /** session id */
  sid: string
  /** W3C trace_id 頭 8 文字 (= 配送 envelope が注入) */
  corr_id: string
  /** 画面が送信に付けた id (= Idempotency-Key) */
  send_id: string
}


export type AnySseEvent = UserEvent | UserMessageEvent | AssistantEvent | ResultEvent | AskUserQuestionEvent | TaskNotificationEvent | SystemEvent | SystemErrorEvent | HookErrorEvent | SystemNoteEvent | AttachmentEvent | BudgetEvent | ModeEvent | PermissionModeEvent | TurnDurationEvent | StopHookSummaryEvent | AwaySummaryEvent | PromptStateEvent | HistoryRefetchEvent | SendFailedEvent


export const SSE_EVENT_TYPES = ["user", "user_message", "assistant", "result", "ask_user_question", "task_notification", "system", "system_error", "hook_error", "system_note", "attachment", "budget", "mode", "permission_mode", "turn_duration", "stop_hook_summary", "away_summary", "prompt_state", "history_refetch", "send_failed"] as const

export type SseEventType = typeof SSE_EVENT_TYPES[number]
