// The heading over a group of rows when a screen puts its rows under headings (sortData.js `groupRecords`): the tier, with how many rows it holds. Used by the proposals.

import { tierLabel } from './tierId.js'

/** The words of a group's heading. */
export function headingText(group, t, withAgent) {
  if (group.kind === 'tier') return group.value ? tierLabel(group.value, { withAgent }) : t('deck.sort_no_tier')
  return ''
}

/** @param {{ group: ReturnType<typeof import('./sortData.js').groupRecords>[number], t: Function, withAgent?: boolean }} props */
export default function SortHeading({ group, t, withAgent = false }) {
  if (group.kind === 'none') return null
  return (
    <div className="deck-group-title deck-sort-heading" data-testid="deck-sort-heading" data-group={group.id}>
      {headingText(group, t, withAgent)} ({group.records.length})
    </div>
  )
}
