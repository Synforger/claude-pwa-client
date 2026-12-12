// The rows to do today, in the order of the one list of what to do (the top first). Used by the today view and beside the week.

import { dueMarkOf } from './yourTurnRow.js'

export default function TodayList({ entries, t }) {
  if (entries.length === 0) return <p className="dim" data-testid="deck-today-empty">{t('deck.today_empty')}</p>
  return (
    <ol className="deck-today-list" data-testid="deck-today-list">
      {entries.map(({ key, item, way, due }) => {
        const mark = dueMarkOf(item.marks)
        return (
          <li key={key} className="deck-row deck-today-row" data-testid="deck-today-row">
            {way && <span className="deck-row-way" data-testid="deck-today-way">{way}</span>}
            <span className="deck-row-title" data-testid="deck-today-title">{item.title}</span>
            <span className="deck-row-meta">
              <span className={`deck-row-state deck-row-state-${item.state}`} data-testid="deck-today-state">{t(`deck.state_${item.state}`)}</span>
              {due && <span className={`deck-row-due${mark ? ` deck-row-due-${mark}` : ''}`} data-testid="deck-today-due">{t('deck.due', { date: due })}</span>}
              {item.assignee === 'operator' && <span className="deck-row-tab">{t('deck.assignee_operator')}</span>}
              {item.assignee && item.assignee !== 'operator' && <span className="deck-row-assignee">{item.assignee}</span>}
            </span>
          </li>
        )
      })}
    </ol>
  )
}
