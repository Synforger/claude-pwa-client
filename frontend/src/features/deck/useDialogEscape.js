// Escape in a window of Deck (a list's write, a kanban move) closes that window only. The window listens on `document`, which the key reaches
// before `window`, where the Deck screen listens to close itself, and stops the key there. Used by `RowDialog.jsx`, `KanbanMoveDialog.jsx` and
// `KanbanElsewhereDialog.jsx`.

import { useEscape } from '../../_common/useEscape.js'

/** @param {() => void} onClose closes the window */
export function useDialogEscape(onClose) {
  useEscape((event) => {
    event.stopPropagation()
    onClose()
  }, { target: document })
}
