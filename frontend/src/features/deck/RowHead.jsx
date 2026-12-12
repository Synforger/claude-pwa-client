// The top of a row of "your turn": the way from the goal, the title, and the state, due day and counterpart tab. The whole top
// is one button that goes to the counterpart tab's conversation when that tab is open on this screen.

import { selectTab } from '../../state/sessions.js'
import { setOverlay } from '../../state/ui.js'
import { PATH_SEPARATOR } from './yourTurnRow.js'

/** Go to the conversation of a tab and leave the Deck screen (the answer is given there, in the usual talk screen). */
export function openConversation(sid) {
  selectTab(sid)
  setOverlay('deck', false)
}

export default function RowHead({ row, tab, t }) {
  const body = (
    <>
      {row.way.length > 0 && <span className="deck-row-way" data-testid="deck-row-way">{row.way.join(PATH_SEPARATOR)}{PATH_SEPARATOR}</span>}
      <span className="deck-row-title" data-testid="deck-row-title">{row.title}</span>
      <span className="deck-row-meta">
        <span className={`deck-row-state deck-row-state-${row.state}`} data-testid="deck-row-state">{t(`deck.state_${row.state}`)}</span>
        {row.due && (
          <span className={`deck-row-due${row.dueMark ? ` deck-row-due-${row.dueMark}` : ''}`} data-testid="deck-row-due">{t('deck.due', { date: row.due })}</span>
        )}
        {row.counterpart && <span className="deck-row-tab" data-testid="deck-row-tab">{tab ? `↗ ${tab.title}` : t('deck.tab_gone', { id: row.counterpart })}</span>}
      </span>
    </>
  )
  if (!tab) return <div className="deck-row-head" data-testid="deck-row-head">{body}</div>
  return (
    <button type="button" className="deck-row-head deck-row-head-tap" onClick={() => openConversation(tab.id)} data-testid="deck-row-head">
      {body}
    </button>
  )
}
