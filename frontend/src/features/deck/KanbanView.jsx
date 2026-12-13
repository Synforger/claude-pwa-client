// The kanban: the tasks as cards in four columns of state (not started, in progress, waiting, done in the last seven days), cut by the
// bar of the task seat (the tiers, the order, done and cancelled rows). It only reads: a task is moved by `tabs deck` and by "your turn".

import { useMemo } from 'react'
import { useT } from '../../i18n/t.js'
import KanbanColumn from './KanbanColumn.jsx'
import { kanbanColumns } from './kanbanData.js'
import { ListContext } from './ListContext.js'
import { taskEntries } from './taskEntries.js'
import { hasSeveralAgents } from './tierId.js'
import { useBoard } from './useBoard.js'
import { keepYours } from './rowScope.js'
import { useTaskRows } from './useTaskRows.js'
import './Board.css'
import './Kanban.css'

export default function KanbanView() {
  const t = useT()
  const { loaded, today, books: allBooks, readFailure, reload } = useBoard()
  const { books, scope, onlyYou, showClosed } = useTaskRows(allBooks)
  const withAgent = useMemo(() => hasSeveralAgents(allBooks), [allBooks])
  const columns = useMemo(
    () => (today ? kanbanColumns(keepYours(taskEntries(books, scope), onlyYou), today, { showClosed }) : []),
    [books, scope, onlyYou, showClosed, today],
  )
  // The tag of the tier and the due day on a card read the words, today and the agent from the list's context.
  const context = useMemo(() => ({ t, today, withAgent, advice: {} }), [t, today, withAgent])
  const hasRows = allBooks.some((book) => book.items.length > 0)
  const hasCards = columns.some(({ cards }) => cards.length > 0)

  return (
    <div className="deck-pane deck-pane-board deck-list deck-kanban" data-testid="deck-kanban">
      {readFailure && (
        <div className="deck-read-failure" role="alert" data-testid="deck-read-failure">
          <span>{t('deck.read_failed')}</span>
          <button type="button" className="deck-choice" onClick={reload} data-testid="deck-retry">{t('deck.retry')}</button>
        </div>
      )}
      {!loaded && !readFailure && <span className="dim" data-testid="deck-loading">{t('deck.loading')}</span>}
      {loaded && !hasRows && <p className="dim" data-testid="deck-kanban-empty">{t('deck.list_empty')}</p>}
      {hasRows && !hasCards && <p className="dim" data-testid="deck-kanban-none-shown">{t('deck.kanban_none_shown')}</p>}
      {hasCards && (
        <ListContext.Provider value={context}>
          <div className="deck-kanban-board" data-testid="deck-kanban-board">
            {columns.map((column) => <KanbanColumn key={column.state} column={column} showClosed={showClosed} t={t} />)}
          </div>
        </ListContext.Provider>
      )}
    </div>
  )
}
