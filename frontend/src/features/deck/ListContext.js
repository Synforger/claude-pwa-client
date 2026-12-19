// What every row of one book's list reads from the book: the words, the lookups its figures come from, the drag in progress and the
// fold. The book's section provides it, so a row takes only its own node.

import { createContext, useContext } from 'react'

/**
 * @typedef {object} ListBook
 * @property {(key: string, values?: object) => string} t
 * @property {string | null} today
 * @property {boolean} withAgent more than one agent holds rows, so a tier's name has its agent in front
 * @property {import('./listStats.js').BookFacts} facts
 * @property {Record<string, string>} advice `health_advice` of the book
 * @property {Record<string, string[]>} obstacles the titles of the late tasks under a goal or a project, by row id
 * @property {Record<string, number>} workingChildren by the id of a subtask: how many child tabs that took it up are working now
 * @property {Record<string, { tab: string, title: string }>} forks by the id of a question of the operator's: the fork that holds it
 * @property {object} handlers the handlers of a drag handle
 * @property {boolean} canDrag a row can be dragged (only while the list is in the hand's order)
 * @property {boolean} readOnly the book is another machine's: it is read here, so its rows have no handle and no write
 * @property {{ id: number } | null} drag the row being dragged
 * @property {{ id: number, side: 'before' | 'after' } | null} dropAt where it would land
 * @property {(item: import('./boardData.js').Item) => void} toggle press or release the fold of a row
 * @property {{ bundle: object, entryOf: Map<number, object>, shown: Set<number>, toggleRow: (id: number) => void } | undefined} proposal
 *   only in the drawer of a proposal, which draws its rows with the list's own parts: the bundle, the entry of each row it is about, the rows whose
 *   own drawer is open and the press that opens one. A list that is not a proposal's has none.
 * @property {{ closeGoal: (item: import('./boardData.js').Item) => void, moveDeadline: (item: import('./boardData.js').Item) => void } | undefined} ask
 *   what the operator writes from the list (the other screens that draw rows give none, so a goal's ⋯ and a ⚑ deadline are not pressable there)
 */

export const ListContext = createContext(/** @type {ListBook | null} */ (null))

export const useListBook = () => useContext(ListContext)
