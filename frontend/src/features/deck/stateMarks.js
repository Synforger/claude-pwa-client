// The marks that say a state by a shape: the one at the head of a row of the table and the one before the state's words. No screen, no request.

/** The mark before the words of a state (a goal or a project that can be closed has its own). */
export const STATE_MARK = { doing: '▶', done_ready: '◉', waiting: '⏸', review: '◎', todo: '○', someday: '◌', provisional: '◇', done: '✓', cancelled: '✕' }

/** The mark at the head of a row of the table. */
export const ROW_MARK = { doing: '◐', done_ready: '◉', waiting: '⏸', review: '◎', todo: '○', someday: '◌', provisional: '◇', done: '✓', cancelled: '✕' }
