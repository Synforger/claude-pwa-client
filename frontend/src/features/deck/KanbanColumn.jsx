// The cards of one state in one project's band: a cell of the board. It is where a dragged card lands, so it carries its band and its state.

import KanbanCard from './KanbanCard.jsx'

/** @param {{ cell: { state: string, cards: object[] }, band: string, drag: object | null, handlersOf: (card: object) => object, busy: boolean, t: Function }} props */
export default function KanbanColumn({ cell, band, drag, handlersOf, busy, t }) {
  const isOver = drag?.over && drag.over.band === band && drag.over.state === cell.state
  // A cell of another project's band under the pointer is outlined by a dashed line (it refuses the card), never by a colour.
  const className = `deck-kanban-cell deck-kanban-cell-${cell.state}${isOver ? (drag.band === band ? ' deck-kanban-cell-over' : ' deck-kanban-cell-barred') : ''}`
  return (
    <div className={className} aria-label={t(`deck.state_${cell.state}`)} data-kanban-cell data-band={band} data-state={cell.state} data-testid="deck-kanban-cell">
      {cell.cards.map((card) => <KanbanCard key={card.key} card={card} t={t} busy={busy} dragging={drag?.key === card.key} handlers={handlersOf(card)} />)}
    </div>
  )
}
