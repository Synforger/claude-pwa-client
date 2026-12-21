// What every row of the tree of a proposal reads from the book: the words, the lookups its figures come from and the fold. The tree of the proposal provides it, so a row takes only its own node.

import { createContext, useContext } from 'react'

/**
 * @typedef {object} ListBook
 * @property {(key: string, values?: object) => string} t
 * @property {string | null} today
 * @property {boolean} withAgent more than one agent holds rows, so a tier's name has its agent in front
 * @property {import('./listStats.js').BookFacts} facts
 * @property {Record<string, string>} advice `health_advice` of the book
 * @property {Record<string, number>} workingChildren by the id of a subtask: how many child tabs that took it up are working now
 * @property {(item: import('./boardData.js').Item) => void} toggle press or release the fold of a row
 * @property {{ bundle: object, entryOf: Map<number, object>, shown: Set<number>, toggleRow: (id: number) => void } | undefined} proposal
 *   only in the drawer of a proposal, which draws its rows with the list's own parts: the bundle, the entry of each row it is about, the rows whose
 *   own drawer is open and the press that opens one. A list that is not a proposal's has none.
 */

export const ListContext = createContext(/** @type {ListBook | null} */ (null))

export const useListBook = () => useContext(ListContext)
