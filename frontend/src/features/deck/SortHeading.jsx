// The heading over a group of rows when a screen puts its rows under headings (sortData.js `groupRecords`): the band of days, the state, the tier, the milestone, with how many rows it holds.
// Used by the flat list, "your turn" and the proposals, which say the headings alike.

import { tierLabel } from './tierId.js'

/** The words of a group's heading. */
export function headingText(group, t, withAgent) {
  if (group.kind === 'band') return t(`deck.sort_band_${group.value}`)
  if (group.kind === 'state') return group.value === 'provisional' ? t('deck.list_provisional') : t(`deck.state_${group.value}`)
  if (group.kind === 'tier') return group.value ? tierLabel(group.value, { withAgent }) : t('deck.sort_no_tier')
  if (group.kind === 'milestone') return group.value ? group.value.title : t('deck.sort_no_milestone')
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
