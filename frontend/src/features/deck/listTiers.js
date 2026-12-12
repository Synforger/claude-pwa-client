// A book's rows cut into one tree for each tier: the rows the tier is assigned (its own) and the rows above them (the way, drawn
// faint), in the order of the tiers. A row with no tier stands in the tree "no tier", unless a row of a tier is below it: it is then
// only the way. No screen, no request.

import { orderTiers, tierResolver } from './tierId.js'

/** @typedef {{ tier: import('./tierId.js').Tier | null, items: import('./boardData.js').Item[], wayIds: Set<number> }} TierSection `tier` is null for "no tier". */

function ancestorsOf(item, byId) {
  const ancestors = []
  const seen = new Set([item.id])
  for (let parent = byId.get(item.parent_id); parent && !seen.has(parent.id); parent = byId.get(parent.parent_id)) {
    seen.add(parent.id)
    ancestors.push(parent)
  }
  return ancestors
}

/**
 * @param {import('./boardData.js').Item[]} items every row of one book
 * @param {import('./tierId.js').Tier | null} open the tier of the open tab, whose tree and the trees below it come first
 * @returns {TierSection[]} the trees, the tiers in the tree's order and "no tier" last; a book with no rows has none
 */
export function tierSections(items, open) {
  const byId = new Map(items.map((item) => [item.id, item]))
  const tierOf = tierResolver(items)
  const tiers = new Map(items.map((item) => [item.id, tierOf(item)]))
  const above = new Set(items.filter((item) => tiers.get(item.id)).flatMap((item) => ancestorsOf(item, byId).map((parent) => parent.id)))

  const owned = new Map()
  const none = []
  for (const item of items) {
    const tier = tiers.get(item.id)
    if (tier) owned.set(tier.id, [...(owned.get(tier.id) || []), item])
    else if (!above.has(item.id)) none.push(item)
  }

  const section = (tier, own) => {
    const ownIds = new Set(own.map((item) => item.id))
    const ids = new Set(ownIds)
    for (const item of own) for (const parent of ancestorsOf(item, byId)) ids.add(parent.id)
    return { tier, items: items.filter((item) => ids.has(item.id)), wayIds: new Set([...ids].filter((id) => !ownIds.has(id))) }
  }
  const tiersOwning = orderTiers([...owned.values()].map(([first]) => tiers.get(first.id)), open)
  return [
    ...tiersOwning.map((tier) => section(tier, owned.get(tier.id))),
    ...(none.length > 0 ? [section(null, none)] : []),
  ]
}
