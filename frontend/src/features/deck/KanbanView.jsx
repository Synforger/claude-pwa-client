// The kanban: the tasks as cards in four columns of state (not started, in progress, waiting, done in the last seven days), under the
// same bar of tiers as the list. It only reads: a task is moved by `tabs deck` and by "your turn".

import { useMemo } from 'react'
import { useT } from '../../i18n/t.js'
import KanbanColumn from './KanbanColumn.jsx'
import { kanbanColumns } from './kanbanData.js'
import { ListContext } from './ListContext.js'
import ListScope from './ListScope.jsx'
import { taskEntries } from './taskEntries.js'
import { useBoard } from './useBoard.js'
import { useTierScope } from './useTierScope.js'
import './Board.css'
import './Kanban.css'

export default function KanbanView() {
  const t = useT()
  const { loaded, today, books, readFailure, reload } = useBoard()
  const { open, scope, scopeAll, setScopeAll, withAgent } = useTierScope(books)
  const columns = useMemo(() => (today ? kanbanColumns(taskEntries(books, scope), today) : []), [books, scope, today])
  // The tag of the tier and the due day on a card read the words, today and the agent from the list's context.
  const context = useMemo(() => ({ t, today, withAgent, advice: {} }), [t, today, withAgent])
  const hasRows = books.some((book) => book.items.length > 0)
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
      {hasRows && <ListScope open={open} withAgent={withAgent} scopeAll={scopeAll} onScope={setScopeAll} t={t} />}
      {hasRows && !hasCards && <p className="dim" data-testid="deck-kanban-none-shown">{t('deck.kanban_none_shown')}</p>}
      {hasCards && (
        <ListContext.Provider value={context}>
          <div className="deck-kanban-board" data-testid="deck-kanban-board">
            {columns.map((column) => <KanbanColumn key={column.state} column={column} t={t} />)}
          </div>
        </ListContext.Provider>
      )}
    </div>
  )
}
