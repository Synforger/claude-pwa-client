// The rows to do today cut into one group for each tier, in the order of the tiers (the open tab's tier and below first, "no tier"
// last); inside a group the order stays the one of the one list of what to do. No screen, no request.

import { orderTiers, tierOfItem } from './tierId.js'

/** @typedef {{ tier: import('./tierId.js').Tier | null, entries: object[] }} TierGroup `tier` is null for "no tier". */

/**
 * @param {{ item: import('./boardData.js').Item }[]} entries the rows to do today, the first to do first
 * @param {import('./tierId.js').Tier | null} open the tier of the open tab
 * @returns {TierGroup[]}
 */
export function groupByTier(entries, open) {
  const tiers = new Map()
  const grouped = new Map()
  const none = []
  for (const entry of entries) {
    const tier = tierOfItem(entry.item)
    if (!tier) {
      none.push(entry)
      continue
    }
    tiers.set(tier.id, tier)
    grouped.set(tier.id, [...(grouped.get(tier.id) || []), entry])
  }
  return [
    ...orderTiers([...tiers.values()], open).map((tier) => ({ tier, entries: grouped.get(tier.id) })),
    ...(none.length > 0 ? [{ tier: null, entries: none }] : []),
  ]
}
