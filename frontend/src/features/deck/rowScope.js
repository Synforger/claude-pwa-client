// Which rows the third step of the split (splitScope.js) lets through: every row, the rows a tier holds and the tiers below it, or the rows only that tier
// holds; and the tiers the operator can pick. No screen, no request.

import { compareTiers, isInScope, tierResolver } from './tierId.js'

const OPERATOR = 'operator'
const TIER_FOLDER = 'tiers'

/** Whether a row is given to the operator. */
export const isYours = (item) => item.assignee === OPERATOR

export const tierIdOf = (agent, names) => `${agent}:${names.length === 0 ? 'normal' : names.map((name) => `${TIER_FOLDER}/${name}`).join('/')}`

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
 * Whether a row stays: it is the tier's or below it (only the tier's, for a tier that is `only`).
 * @param {(import('./tierId.js').Tier & { only?: boolean }) | null} tier the tier the rows are cut to
 * @param {(item: object) => import('./tierId.js').Tier | null} tierOf the tier of a row of its book
 * @returns {((item: object) => boolean) | null} null when nothing is cut
 */
export function rowMatcher(tier, tierOf) {
  return tier ? (item) => isInScope(tierOf(item), tier) : null
}
