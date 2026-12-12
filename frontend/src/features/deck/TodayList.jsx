// The rows to do today, a group for each tier under its name, in the order of the one list of what to do (the top first) inside a
// group. Used by the today view and beside the week.

import { groupByTier } from './todayGroups.js'
import { parseTierId, tierLabel } from './tierId.js'
import { dueMarkOf } from './yourTurnRow.js'

function TodayRow({ entry: { item, way, due }, t }) {
  const mark = dueMarkOf(item.marks)
  return (
    <li className="deck-row deck-today-row" data-testid="deck-today-row">
      {way && <span className="deck-row-way" data-testid="deck-today-way">{way}</span>}
      <span className="deck-row-title" data-testid="deck-today-title">{item.title}</span>
      <span className="deck-row-meta">
        <span className={`deck-row-state deck-row-state-${item.state}`} data-testid="deck-today-state">{t(`deck.state_${item.state}`)}</span>
        {due && <span className={`deck-row-due${mark ? ` deck-row-due-${mark}` : ''}`} data-testid="deck-today-due">{t('deck.due', { date: due })}</span>}
        {item.assignee === 'operator' && <span className="deck-row-tab">{t('deck.assignee_operator')}</span>}
        {item.assignee && item.assignee !== 'operator' && !parseTierId(item.assignee) && <span className="deck-row-assignee">{item.assignee}</span>}
      </span>
    </li>
  )
}

/** @param {{ entries: object[], open: import('./tierId.js').Tier | null, withAgent: boolean, t: Function }} props */
export default function TodayList({ entries, open, withAgent, t }) {
  if (entries.length === 0) return <p className="dim" data-testid="deck-today-empty">{t('deck.today_empty')}</p>
  return (
    <div className="deck-today-list" data-testid="deck-today-list">
      {groupByTier(entries, open).map(({ tier, entries: grouped }) => (
        <section key={tier?.id ?? ''} className="deck-today-tier" data-testid="deck-today-tier" data-tier={tier?.id ?? ''}>
          <div className="deck-tier-title" data-testid="deck-today-tier-name">{tier ? tierLabel(tier, { withAgent }) : t('deck.tier_none')}</div>
          <ol className="deck-today-rows">
            {grouped.map((entry) => <TodayRow key={entry.key} entry={entry} t={t} />)}
          </ol>
        </section>
      ))}
    </div>
  )
}
