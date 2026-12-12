// One column of the kanban: the name of a state with how many cards it holds, and the cards.

import KanbanCard from './KanbanCard.jsx'
import { DONE_KEEP_DAYS } from './kanbanData.js'

export default function KanbanColumn({ column, showClosed, t }) {
  return (
    <section className={`deck-kanban-column deck-kanban-column-${column.state}`} aria-label={t(`deck.state_${column.state}`)} data-testid="deck-kanban-column" data-state={column.state}>
      <header className="deck-kanban-column-head">
        <span className="deck-kanban-column-name">{t(`deck.state_${column.state}`)}</span>
        <span className="deck-kanban-column-count" data-testid="deck-kanban-count">{column.cards.length}</span>
        {column.state === 'done' && !showClosed && <span className="deck-kanban-column-note">{t('deck.kanban_done_note', { days: DONE_KEEP_DAYS })}</span>}
      </header>
      <div className="deck-kanban-cards">
        {column.cards.map((card) => <KanbanCard key={card.key} card={card} t={t} />)}
        {column.cards.length === 0 && <span className="dim deck-kanban-none" data-testid="deck-kanban-none">{t('deck.kanban_column_empty')}</span>}
      </div>
    </section>
  )
}
