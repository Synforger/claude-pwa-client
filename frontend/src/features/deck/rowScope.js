// Which rows the bar of the task seat lets through: every row, the rows given to the operator, or the rows a tier holds and the tiers
// below it; and the tiers the operator can pick. No screen, no request.

import { ALL, YOU } from './seatState.js'
import { compareTiers, isInScope, parseTierId, tierResolver } from './tierId.js'

const OPERATOR = 'operator'
const TIER_FOLDER = 'tiers'

/** Whether a row is given to the operator. */
export const isYours = (item) => item.assignee === OPERATOR

const tierIdOf = (agent, names) => `${agent}:${names.length === 0 ? 'normal' : names.map((name) => `${TIER_FOLDER}/${name}`).join('/')}`

/**
 * The tiers the operator can pick: every tier that holds a row and every tier above one, in the tree's order. An agent's own folder is
 * a choice only when several agents hold rows (with one it shows what "all" shows).
 * @param {import('./boardData.js').Book[]} books
 * @returns {import('./tierId.js').Tier[]}
 */
export function tierChoices(books) {
  const found = new Map()
  const agents = new Set()
  for (const book of books) {
    const tierOf = tierResolver(book.items)
    for (const item of book.items) {
      const tier = tierOf(item)
      if (!tier) continue
      agents.add(tier.agent)
      for (let length = 1; length <= tier.names.length; length += 1) {
        const names = tier.names.slice(0, length)
        const id = tierIdOf(tier.agent, names)
        if (!found.has(id)) found.set(id, { id, agent: tier.agent, names })
      }
    }
  }
  if (agents.size > 1) for (const agent of agents) found.set(tierIdOf(agent, []), { id: tierIdOf(agent, []), agent, names: [] })
  return [...found.values()].sort(compareTiers)
}

/**
 * What a choice lets through. A choice that names a tier no row stands in any more lets every row through.
 * @param {string} choice `ALL`, `YOU` or a tier's id
 * @param {import('./boardData.js').Book[]} books
 * @returns {{ tier: import('./tierId.js').Tier | null, onlyYou: boolean }} `tier` is the tier the rows are cut to (null for no cut)
 */
export function resolveScope(choice, books) {
  if (choice === YOU) return { tier: null, onlyYou: true }
  if (choice === ALL) return { tier: null, onlyYou: false }
  const tier = tierChoices(books).find((candidate) => candidate.id === choice)
  return { tier: tier ? parseTierId(tier.id) : null, onlyYou: false }
}

/**
 * Whether a row stays: it is the tier's or below it, and is given to the operator when `onlyYou`.
 * @param {{ tier: import('./tierId.js').Tier | null, onlyYou: boolean }} scope
 * @param {(item: object) => import('./tierId.js').Tier | null} tierOf the tier of a row of its book
 * @returns {((item: object) => boolean) | null} null when nothing is cut
 */
export function rowMatcher({ tier, onlyYou }, tierOf) {
  if (!tier && !onlyYou) return null
  return (item) => (!tier || isInScope(tierOf(item), tier)) && (!onlyYou || isYours(item))
}

/** The tasks of the kanban and the gantt that stay when only the operator's rows show: a task given to the operator, and a task with a subtask given to the operator. */
export function keepYours(entries, onlyYou) {
  return onlyYou ? entries.filter(({ item, subtasks }) => isYours(item) || subtasks.some(isYours)) : entries
}
