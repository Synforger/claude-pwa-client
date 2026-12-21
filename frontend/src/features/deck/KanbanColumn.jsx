// The cards of one state in one project's band (or in one label's section of it): a cell of the board. The done cell shows the cards done last, `DONE_SHOWN` of them, and says how many more there are in a line that opens the rest.

import { useState } from 'react'
import KanbanCard from './KanbanCard.jsx'
import KanbanFolded from './KanbanFolded.jsx'

// How many done cards a cell shows before "N more".
export const DONE_SHOWN = 3

/** @param {{ cell: { state: string, cards: object[] }, t: Function }} props */
export default function KanbanColumn({ cell, t }) {
  const [isExpanded, setIsExpanded] = useState(false)
  const cut = cell.state === 'done' && !isExpanded && cell.cards.length > DONE_SHOWN
  const cards = cut ? cell.cards.slice(0, DONE_SHOWN) : cell.cards
  return (
    <div className={`deck-kanban-cell deck-kanban-cell-${cell.state}`} aria-label={t(`deck.state_${cell.state}`)} data-state={cell.state} data-testid="deck-kanban-cell">
      {cards.map((card) => (card.alsoIn ? <KanbanFolded key={card.key} card={card} t={t} /> : <KanbanCard key={card.key} card={card} t={t} />))}
      {cut && <button type="button" className="deck-kanban-more" onClick={() => setIsExpanded(true)} data-testid="deck-kanban-more">{t('deck.kanban_more', { count: cell.cards.length - DONE_SHOWN })}</button>}
    </div>
  )
}
