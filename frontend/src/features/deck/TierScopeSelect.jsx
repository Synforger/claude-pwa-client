// The choice of the tiers whose rows a seat shows, one part for the bar of the task seat and the bar of the calendar seat: "all", and a tier's name
// with "and below" after it for each tier that holds a row. Nothing else is a choice (no launch setting, no person). Used by TaskBar.jsx and CalendarBar.jsx.

import { tierChoices } from './rowScope.js'
import { ALL } from './seatState.js'
import { hasSeveralAgents, tierLabel } from './tierId.js'

/** @param {{ books: import('./boardData.js').Book[], value: string, onChange: (value: string) => void, testId: string, t: Function }} props `value` is `ALL` or a tier's id */
export default function TierScopeSelect({ books, value, onChange, testId, t }) {
  const withAgent = hasSeveralAgents(books)
  const tiers = tierChoices(books)
  // A tier no row stands in any more is not among the choices, and the views let every row through for it.
  const shown = value === ALL || tiers.some((tier) => tier.id === value) ? value : ALL
  return (
    <label className="deck-task-select">
      <span>{t('deck.task_scope')}</span>
      <select value={shown} onChange={(event) => onChange(event.target.value)} data-testid={testId}>
        <option value={ALL}>{t('deck.task_scope_all')}</option>
        {tiers.map((tier) => <option key={tier.id} value={tier.id}>{t('deck.task_scope_below', { tier: tierLabel(tier, { withAgent }) })}</option>)}
      </select>
    </label>
  )
}
