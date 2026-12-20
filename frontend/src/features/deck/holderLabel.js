// Who holds a row, in the one word the list's tag at the right of a row and the line "Waiting for: <row> (<holder>)" both use: the operator ("You"), a
// person's name, or the tier as "AP / Deck". No screen, no request.

import { describeRow } from './boardRow.js'
import { tierLabel } from './tierId.js'

/**
 * @param {import('./boardData.js').Item} item
 * @param {import('./tierId.js').Tier | null} tier the tier the row stands in (`tierResolver`)
 * @returns {{ kind: 'operator' } | { kind: 'person', name: string } | { kind: 'tier', tier: import('./tierId.js').Tier } | null} null for a row held by nobody
 */
export function holderOf(item, tier) {
  const info = describeRow(item)
  if (info.isOperator) return { kind: 'operator' }
  if (info.assignee) return { kind: 'person', name: info.assignee }
  return tier ? { kind: 'tier', tier } : null
}

/** The words of a holder: "You" (`deck.assignee_operator`), the person's name, or the tier's name (the agent in front only when `withAgent`; `machine` is the machine of a row of another machine, whose table names its agents). */
export function holderText(holder, { t, withAgent, machine = null }) {
  if (holder.kind === 'operator') return t('deck.assignee_operator')
  if (holder.kind === 'person') return holder.name
  return tierLabel(holder.tier, { withAgent, machine })
}
