// ToolUse / ToolResult 型 + 純粋判定。 React / DOM 非依存。

/** Anthropic tool_use block (= assistant message.content の type=tool_use)。 */
export interface ToolUse {
  id: string
  name: string
  input: Record<string, unknown>
  /** tool_use を載せた record 行の timestamp (= epoch ms、 呼び出しの時刻)。 時刻の無い行では無い。 */
  ts?: number
  /** ToolResult が紐付いた後に充填される (= reconcile 経路、 domain/Message attachToolResults)。
   *  ts は tool_result を載せた record 行の timestamp (= 終わりの時刻)。 時刻の無い行では無い。 */
  result?: { content: unknown; is_error: boolean; ts?: number }
}

/** Anthropic tool_result block (= user message.content の type=tool_result)。 */
export interface ToolResult {
  tool_use_id: string
  content: unknown
  is_error?: boolean
}

/** chat 表示で除外する tool 群 (= v1 components/MessageItem.jsx の filter ロジックを純粋化)。
 *  Agent / AskUserQuestion / TodoWrite は専用 bubble / overlay で別表示するため tools array から外す。 */
const EXCLUDED_FROM_INLINE_TOOLS = new Set(['Agent', 'AskUserQuestion', 'TodoWrite'])

export function isInlineTool(tool: ToolUse): boolean {
  return !EXCLUDED_FROM_INLINE_TOOLS.has(tool.name)
}

/** Bash / Read / Write / Edit 等 file-system 系の判定 (= diff view 等の分岐に使う)。 */
const FS_TOOL_NAMES = new Set(['Bash', 'Read', 'Write', 'Edit', 'Glob', 'Grep', 'NotebookEdit'])

export function isFileSystemTool(tool: ToolUse): boolean {
  return FS_TOOL_NAMES.has(tool.name)
}
