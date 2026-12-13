// The heads of the four columns over the board: the name of a state with a sign for it (the colours belong to the levels, so a state is told
// by a sign and a shape) and how many cards it holds. Done is said to hold only the last seven days unless done rows are all asked for.

import { DONE_KEEP_DAYS } from './kanbanData.js'

/** @param {{ columns: { state: string, count: number }[], showClosed: boolean, t: Function }} props */
export default function KanbanHeads({ columns, showClosed, t }) {
  return (
    <div className="deck-kanban-heads" data-testid="deck-kanban-heads">
      {columns.map(({ state, count }) => (
        <div key={state} className="deck-kanban-column-head" data-testid="deck-kanban-column" data-state={state}>
          <span className={`deck-kanban-column-name deck-row-state-${state}`}>{t(`deck.state_${state}`)}</span>
          <span className="deck-kanban-column-count" data-testid="deck-kanban-count">{count}</span>
          {state === 'done' && !showClosed && <span className="deck-kanban-column-note">{t('deck.kanban_done_note', { days: DONE_KEEP_DAYS })}</span>}
        </div>
      ))}
    </div>
  )
}
