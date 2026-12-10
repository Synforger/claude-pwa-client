// The line the backend adds to the end of a message sent from the side panel of VS Code, after one space:
// `[VS Code <window>: <path>:<start>-<end> 選択中]`, or with `見ている行 <start>-<end>` when nothing is selected.
// The record keeps it; the screen leaves it out, as it was not typed.

// Only the last such line of the text, and only with one of the two endings the backend writes: a text that merely
// mentions "[VS Code ...]" stays as typed. The path may hold brackets of its own (`app/[id]/page.tsx`).
const ADDED_LINE = / \[VS Code (?:(?!\[VS Code )[^\n])*: (?:(?!\[VS Code )[^\n])*(?:選択中|見ている行 \d+-\d+)\]\s*$/

export function hideIdeLine(text) {
  if (typeof text !== 'string') return text
  return text.replace(ADDED_LINE, '')
}
