// What the split (splitScope.js: machine, company or personal, tier) leaves of what waits for the operator: the questions and the answered rows, the proposals, and
// the changes a tab wrote. A row stays when its machine and its book's kind pass the first two steps and the tier that holds it passes the third. The tier of a question
// is the tier it is given, else that of the nearest row above it that is given to one (as the list finds it), else the tier of the tab that asked it (a question to the
// operator is given to the operator alone). Pure: no screen, no request.

import { isInScope, ownTierOf, parseTierId, tabTierId } from './tierId.js'
import { ALL, rowStays } from './splitScope.js'

/**
 * The tier a row of "your turn" or a change is of.
 * @param {object} item the row
 * @param {Record<string, object>} [tabs] the tabs by id, as the list of tabs gives them
 * @param {object[]} [path] the rows above it, the goal first (each with `assignee` and `owner`)
 */
export function tierOfRow(item, tabs = {}, path = []) {
  const own = ownTierOf(item)
  if (own) return own
  for (let at = path.length - 1; at >= 0; at -= 1) {
    const above = ownTierOf(path[at])
    if (above) return above
  }
  return parseTierId(tabTierId(tabs[item.counterpart_tab]))
}

/**
 * @param {{ open: object[], answered: object[], proposals: object[], news: object[] }} turn what "your turn" holds
 * @param {object[]} changes the lines of the record the operator has not looked at
 * @param {{ split: import('./splitScope.js').Split, kinds: Record<string, string>, names: string[], scope: (import('./tierId.js').Tier & { only: boolean }) | null, tabs: Record<string, object> }} cut
 *   `kinds` is each book's kind (deckState), `scope` the tier the split's third step names (null for "all"), `tabs` the tabs by id
 * @returns {{ open: object[], answered: object[], proposals: object[], news: object[], changes: object[] }}
 */
export function splitTurn(turn, changes, { split, kinds, names, scope, tabs }) {
  const byTier = (tier) => !scope || isInScope(tier, scope)
  const entryStays = (entry) => rowStays(split, { machine: entry.item.machine || null, kind: kinds[entry.item.book] }, names) && byTier(tierOfRow(entry.item, tabs, entry.path))
  const bundleStays = (bundle) => rowStays(split, { machine: bundle.machine || null, kind: kinds[bundle.book] }, names) && byTier(parseTierId(bundle.tier))
  const newsStays = (line) => rowStays(split, { machine: line.item.machine || null, kind: kinds[line.item.book] }, names) && byTier(tierOfRow(line.item, tabs))
  const lineStays = (line) => rowStays(split, { kind: kinds[line.book] }, names) && byTier(tierOfRow(line.item, tabs))
  if (split.machine === ALL && split.kind === ALL && !scope) return { ...turn, changes }
  return { open: turn.open.filter(entryStays), answered: turn.answered.filter(entryStays), proposals: turn.proposals.filter(bundleStays), news: (turn.news ?? []).filter(newsStays), changes: changes.filter(lineStays) }
}
