// What every row and heading of a table reads from the table: the words, the day, whether an agent's name stands in front of a tier, the way up through the rows of a kind, the hand's drag, and the folds of
// the headings with the jump to a row's own place. A table holds the rows of several books, so what is the book's (what holds a row back, the late tasks, the child tabs at work, the writes) is read through `bookOf`
// for the row. The table provides it, so a cell takes only its own row.

import { createContext, useContext } from 'react'

/** @typedef {{ facts: import('../listStats.js').BookFacts, obstacles: Record<string, string[]> | undefined, workingChildren: Record<string, number> | undefined, ask: { closeGoal: (item: object) => void, moveDeadline: (item: object) => void } | undefined }} BookReads */

/**
 * @typedef {object} TableBook
 * @property {(key: string, values?: object) => string} t
 * @property {string | null} today
 * @property {boolean} withAgent more than one agent holds rows, so a tier's name has its agent in front
 * @property {(item: object) => object[]} wayOf the rows of the item's own kind above it, the highest first
 * @property {((item: object) => BookReads | undefined) | undefined} bookOf what the book of a row gives its rows: `facts` (the lookups of the book, what holds a row back is worked out from them), `obstacles` (by the id of a theme or a PJ, the titles of the late tasks under it), `workingChildren` (by the id of a request, how many child tabs work on it now), and `ask` (what the operator writes from the table: none for a book of another machine, whose rows are only read). The table of "your turn" gives none
 * @property {boolean} canDrag a row can be dragged (only while the first of the order is the hand's, and the rows are this machine's)
 * @property {object} handlers the handlers of a drag handle
 * @property {{ id: number } | null} drag the row being dragged
 * @property {Set<string>} shut the headings that are folded
 * @property {(id: string) => void} toggle fold or open a heading
 * @property {(homePath: string[], homeId: string) => void} jump open the headings above a row's own place and go there
 * @property {((line: object) => import('react').ReactNode) | undefined} renderLine what draws a line of the table when the screen's rows are not the table's own ("your turn")
 */

export const TableContext = createContext(/** @type {TableBook | null} */ (null))

export const useTableBook = () => useContext(TableContext)

/** What the book of a row gives it (see `bookOf`), nothing where the table gives none. */
export function useBookReads(item) {
  return useTableBook().bookOf?.(item)
}
