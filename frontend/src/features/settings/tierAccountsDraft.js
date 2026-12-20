// What the cards of the table of accounts by tier on the settings screen compute: the names of the tiers, the tiers a
// row can be added for, which rows are hierarchies, and the request a card sends (an update of `PUT /settings`, or the
// body of the write of a hierarchy). Pure.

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

/** Which card a request writes: the mark of its row, or `DEFAULT_KEY`. A request is `{ update }` (PUT /settings) or
 *  `{ body }` (POST /settings/tier-accounts/hierarchy). */
export function writtenKey(request) {
  if (request.body) return request.body.hierarchy
  return Object.keys(request.update.tier_accounts.tiers ?? {})[0] ?? DEFAULT_KEY
}

/** The rows of the table that are hierarchies, and those of single tiers, each by name. → [[mark, row]] */
export function splitRows(table) {
  const rows = Object.entries(table.tiers).sort(([, a], [, b]) => a.label.localeCompare(b.label))
  return { hierarchies: rows.filter(([, row]) => row.hierarchy), singles: rows.filter(([, row]) => !row.hierarchy) }
}

/** Writes the row of `mark`, or removes it (`row` null). */
export function rowUpdate(mark, row) {
  return { tier_accounts: { tiers: { [mark]: row } } }
}

/** The body of the write of a hierarchy as a whole: its row (`mark` null = every tier no hierarchy holds) and the accounts
 *  of all the tiers in it. A row that is not there yet needs its `label`. `only` = { parent, child } (an account or null
 *  for each) is sent whenever it is given: a side that is null takes `only` off, so what the operator chose is what the
 *  row has. */
export function hierarchyBody(mark, { label, parent, child, only }) {
  return { hierarchy: mark ?? DEFAULT_KEY, parent, child, ...(mark && label ? { label } : {}), ...(only ? { only } : {}) }
}

/** What a card's three choices (default / <account> only) start from: the `only` of the row. '' = default. */
export function onlyDraft(row) {
  return { onlyParent: row.only?.parent ?? '', onlyChild: row.only?.child ?? '' }
}

/** The `only` a card sends: both sides, always (an account, or null for "default"). */
export function onlyOf(draft) {
  return { parent: draft.onlyParent || null, child: draft.onlyChild || null }
}

/** The name of the account that falls back to `accountId` (its tabs move there at their line), null when none does:
 *  keeping the tabs of a tier on `accountId` takes them away from what that other account has. `accounts` = the
 *  `accounts` of GET /settings. */
export function accountLostBy(accounts, accountId) {
  const other = accounts.find(a => a.fallback?.to === accountId)
  return other ? (other.display_name || other.id) : null
}
