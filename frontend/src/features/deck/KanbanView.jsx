// The kanban: a board of the tasks. The columns are states (not started, in progress, waiting, done in the last seven days), the bands across
// are the projects under their goals (a goal's band shuts the projects under it), and a task is a card in the cell of its project and its state.
// The bar of the task seat (the tiers, "you", the order, done and cancelled rows) cuts the cards. A card given to the operator is dragged to
// another column of its own band to move the task; the backend decides, and a refusal opens the window that asks for what is missing.

import { useCallback, useMemo, useState } from 'react'
import { useT } from '../../i18n/t.js'
import { foldKey, isOpen } from './boardData.js'
import KanbanBand from './KanbanBand.jsx'
import { kanbanBoard } from './kanbanData.js'
import KanbanElsewhereDialog from './KanbanElsewhereDialog.jsx'
import KanbanHeads from './KanbanHeads.jsx'
import KanbanHelp from './KanbanHelp.jsx'
import KanbanLane from './KanbanLane.jsx'
import KanbanMoveDialog from './KanbanMoveDialog.jsx'
import { ListContext } from './ListContext.js'
import { bookFacts } from './listStats.js'
import { keepYours } from './rowScope.js'
import { taskEntries } from './taskEntries.js'
import { hasSeveralAgents } from './tierId.js'
import { useBoard } from './useBoard.js'
import { useCardMove } from './useCardMove.js'
import { useKanbanDrag } from './useKanbanDrag.js'
import { useTaskRows } from './useTaskRows.js'
import './Board.css'
import './Kanban.css'

export default function KanbanView() {
  const t = useT()
  const { loaded, today, books: allBooks, readFailure, reload } = useBoard()
  const { books, scope, onlyYou, showClosed } = useTaskRows(allBooks)
  const withAgent = useMemo(() => hasSeveralAgents(allBooks), [allBooks])
  const [pressed, setPressed] = useState(() => new Map())
  const toggle = useCallback((item) => setPressed((was) => new Map(was).set(foldKey(item), !isOpen(item, was))), [])
  const board = useMemo(
    () => (today ? kanbanBoard(books, keepYours(taskEntries(books, scope), onlyYou), today, { showClosed }) : null),
    [books, scope, onlyYou, showClosed, today],
  )
  const move = useCardMove({ reload })
  const { drag, handlersOf } = useKanbanDrag({ onDrop: move.drop })

  const hasRows = allBooks.some((book) => book.items.length > 0)
  const hasCards = !!board && board.bands.length > 0
  const severalBooks = hasCards && new Set(board.bands.map((band) => band.book)).size > 1
  const laneTitles = useMemo(() => new Map((board?.bands ?? []).flatMap((band) => band.lanes.map((lane) => [lane.key, lane.project?.title ?? t('deck.kanban_no_project')]))), [board, t])
  const titleOf = (card) => (id) => books.find((book) => book.name === card.book)?.items.find((item) => item.id === id)?.title ?? `#${id}`

  return (
    <div className="deck-pane deck-pane-board deck-list deck-kanban" data-testid="deck-kanban">
      {readFailure && (
        <div className="deck-read-failure" role="alert" data-testid="deck-read-failure">
          <span>{t('deck.read_failed')}</span>
          <button type="button" className="deck-choice" onClick={reload} data-testid="deck-retry">{t('deck.retry')}</button>
        </div>
      )}
      {move.problem && (
        <div className="deck-read-failure" role="alert" data-testid="deck-kanban-move-failed">
          <span>{t('deck.kanban_move_failed', { code: move.problem })}</span>
          <button type="button" className="deck-choice" onClick={move.clearProblem}>{t('common.close')}</button>
        </div>
      )}
      {!loaded && !readFailure && <span className="dim" data-testid="deck-loading">{t('deck.loading')}</span>}
      {loaded && !hasRows && <p className="dim" data-testid="deck-kanban-empty">{t('deck.list_empty')}</p>}
      {hasRows && board && !hasCards && <p className="dim" data-testid="deck-kanban-none-shown">{t('deck.kanban_none_shown')}</p>}
      {hasCards && (
        <>
          <KanbanHelp t={t} />
          <div className="deck-kanban-scroll">
            <div className="deck-kanban-board" data-testid="deck-kanban-board">
              <KanbanHeads columns={board.columns} showClosed={showClosed} t={t} />
              {books.map((book) => {
                const bands = board.bands.filter((band) => band.book === book.name)
                if (bands.length === 0) return null
                const shared = { t, today, withAgent, facts: bookFacts(book), advice: book.health_advice || {} }
                return (
                  <ListContext.Provider key={book.name} value={shared}>
                    <div className="deck-kanban-book" data-testid="deck-kanban-book" data-book={book.name}>
                      {severalBooks && <div className="deck-group-title">{book.name}</div>}
                      {bands.map((band) => (
                        <KanbanBand key={band.goal?.id ?? 'none'} band={band} open={band.goal ? isOpen(band.goal, pressed) : true} onToggle={() => toggle(band.goal)} t={t}>
                          {band.lanes.map((lane) => (
                            <KanbanLane
                              key={lane.key}
                              lane={lane}
                              open={lane.project ? isOpen(lane.project, pressed) : true}
                              onToggle={() => toggle(lane.project)}
                              drag={drag}
                              handlersOf={handlersOf}
                              busy={move.busy}
                              withAgent={withAgent}
                              t={t}
                            />
                          ))}
                        </KanbanBand>
                      ))}
                    </div>
                  </ListContext.Provider>
                )
              })}
            </div>
          </div>
        </>
      )}
      {move.dialog?.kind === 'refused' && (
        <KanbanMoveDialog
          key={`${move.dialog.card.key}:${move.dialog.to}`}
          card={move.dialog.card}
          to={move.dialog.to}
          codes={move.dialog.codes}
          titleOf={titleOf(move.dialog.card)}
          busy={move.busy}
          onSubmit={move.submit}
          onClose={move.close}
          t={t}
        />
      )}
      {move.dialog?.kind === 'elsewhere' && (
        <KanbanElsewhereDialog card={move.dialog.card} fromTitle={laneTitles.get(move.dialog.card.band)} toTitle={laneTitles.get(move.dialog.band)} onClose={move.close} t={t} />
      )}
    </div>
  )
}
