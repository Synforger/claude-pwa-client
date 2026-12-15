// The line the backend adds to the end of a message sent from the side panel of VS Code, after one space, in one of
// four forms (`backend/ide/ide_line.py` writes them):
//   `[VS Code <window>: <path>:<start>-<end> 選択中]`
//   `[VS Code <window>: <path> 見ている行 <start>-<end>]`   when nothing is selected
//   `[VS Code <window>: <path> プレビュー]`                 when a Markdown preview of the file is in front
//   `[VS Code <window>]`                                    when no file is known
// The record keeps it; the screen leaves it out, as it was not typed.

// Only the last such line of the text, and only in one of those forms: a text that merely mentions "[VS Code ...]"
// stays as typed. The path may hold brackets of its own (`app/[id]/page.tsx`). The form with the window alone has no
// ": " in the name, so that "[VS Code proj: メモ]" typed at the end stays.
const ADDED_LINE = new RegExp(
  ' \\[VS Code (?:' +
    '(?:(?!\\[VS Code )[^\\n])*: (?:(?!\\[VS Code )[^\\n])*(?:選択中|プレビュー|見ている行 \\d+-\\d+)' +
    '|(?:(?!\\[VS Code |: )[^\\n])*' +
    ')\\]\\s*$',
)

export function hideIdeLine(text) {
  if (typeof text !== 'string') return text
  return text.replace(ADDED_LINE, '')
}
