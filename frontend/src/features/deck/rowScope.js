// Which rows the bar of a seat lets through: every row, or the rows a tier holds and the tiers below it; and the tiers the operator can
// pick. No screen, no request.

import { ALL } from './seatState.js'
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
 * The tier a choice cuts the rows to. A choice that names a tier no row stands in any more lets every row through.
 * @param {string} choice `ALL` or a tier's id
 * @param {import('./boardData.js').Book[]} books
 * @returns {import('./tierId.js').Tier | null} null for no cut
 */
export function resolveScope(choice, books) {
  if (choice === ALL) return null
  const tier = tierChoices(books).find((candidate) => candidate.id === choice)
  return tier ? parseTierId(tier.id) : null
}

/**
 * Whether a row stays: it is the tier's or below it.
 * @param {import('./tierId.js').Tier | null} tier the tier the rows are cut to
 * @param {(item: object) => import('./tierId.js').Tier | null} tierOf the tier of a row of its book
 * @returns {((item: object) => boolean) | null} null when nothing is cut
 */
export function rowMatcher(tier, tierOf) {
  return tier ? (item) => isInScope(tierOf(item), tier) : null
}
