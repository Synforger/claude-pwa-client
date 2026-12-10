// What the cards of the table of accounts by tier on the settings screen compute: the names of the tiers, the tiers a
// row can be added for, and the update of `PUT /settings` a card sends. Pure.

/** mark → the name of its tier, for the tiers a tab of the list works in. The settings answer gives the mark of each
 *  tab (`tab_marks`) and no name; the name comes from the tab's row of the list (`tier`). */
export function tierNames(table, sessions) {
  const names = {}
  for (const session of sessions) {
    const mark = table.tab_marks?.[session.id]
    if (mark && session.tier) names[mark] = session.tier
  }
  return names
}

/** The tiers a row can be added for: those with a name and no row yet, by name. → [{ mark, tier }] */
export function tiersToAdd(table, sessions) {
  return Object.entries(tierNames(table, sessions))
    .filter(([mark]) => !table.tiers[mark])
    .map(([mark, tier]) => ({ mark, tier }))
    .sort((a, b) => a.tier.localeCompare(b.tier))
}

/** The name a new row starts with: the last folder of the tier. */
export function labelOfTier(tier) {
  return tier.split('/').filter(Boolean).pop() || tier
}

/** The key of the `default` in `writtenKey`; a mark is hex digits, so no row has it. */
export const DEFAULT_KEY = 'default'

/** Which card an update writes: the mark of its row, or `DEFAULT_KEY`. */
export function writtenKey(update) {
  return Object.keys(update.tier_accounts.tiers ?? {})[0] ?? DEFAULT_KEY
}

/** Writes the row of `mark`, or removes it (`row` null). */
export function rowUpdate(mark, row) {
  return { tier_accounts: { tiers: { [mark]: row } } }
}

/** Writes the accounts of every tier that has no row. */
export function defaultUpdate({ parent, child }) {
  return { tier_accounts: { default: { parent, child } } }
}
