// The kanban: a board of the tasks (and the subtasks too when the bar's check asks for them). The columns are states (not started, in progress, waiting, done in the last seven days), the bands across
// are the projects under their goals (a goal's band shuts the projects under it), and a task is a card in the cell of its project and its state.
// The bar of the task seat (the split of machine, company or personal and tier, the order, done and cancelled rows) cuts the cards. The folds of the bands are the list's and the
// gantt's (foldState.js): a band shut here is shut there. A card given to the operator is dragged to
// another column of its own band to move the task; the backend decides, and a refusal opens the window that asks for what is missing.

import { useMemo, useRef } from 'react'
import { useT } from '../../i18n/t.js'
import { isOpen } from './boardData.js'
import { useFolds } from './foldState.js'
import KanbanBand from './KanbanBand.jsx'
import { kanbanBoard } from './kanbanData.js'
import KanbanElsewhereDialog from './KanbanElsewhereDialog.jsx'
import KanbanHeads from './KanbanHeads.jsx'
import KanbanLane from './KanbanLane.jsx'
import KanbanMoveDialog from './KanbanMoveDialog.jsx'
import { ListContext } from './ListContext.js'
import { bookFacts } from './listStats.js'
import { taskEntries } from './taskEntries.js'
import MachineHeading, { useMachineHeadings } from './MachineHeading.jsx'
import { flatBooks, machineNames } from './splitScope.js'
import { hasSeveralAgents } from './tierId.js'
import { useBoard } from './useBoard.js'
import { useCardMove } from './useCardMove.js'
import { useKanbanDrag } from './useKanbanDrag.js'
import { useTaskRows } from './useTaskRows.js'
import { useZoom } from './useZoom.js'
import { fitKanbanZoom } from './kanbanZoom.js'
import ZoomButtons from './ZoomButtons.jsx'
import './Board.css'
import './Kanban.css'

export default function KanbanView() {
  const t = useT()
  const { loaded, today, books: allBooks, machines, peers, readFailure, reload } = useBoard()
  // `books` are this machine's and the other machines' rows the split lets through, in one list (a row of another machine is read here, opened there and never moved here)
  const { shown: books, scope, showClosed, showProvisional, showSubtasks, openLevels } = useTaskRows(allBooks, machines, peers, today)
  const withAgent = useMemo(() => hasSeveralAgents(flatBooks({ books: allBooks, machines })), [allBooks, machines])
  const headings = useMachineHeadings(machineNames(peers))
  const { pressed, toggle } = useFolds()
  const paneRef = useRef(null)
  const scrollRef = useRef(null)
  const zoom = useZoom('kanban', paneRef, { scrollerRef: scrollRef })
  const board = useMemo(
    () => (today ? kanbanBoard(books, taskEntries(books, scope, { withSubtasks: showSubtasks }), today, { showClosed, showProvisional }) : null),
    [books, scope, showClosed, showProvisional, showSubtasks, today],
  )
  const move = useCardMove({ reload })
  const { drag, handlersOf } = useKanbanDrag({ onDrop: move.drop })

  const hasRows = allBooks.some((book) => book.items.length > 0) || machines.some(({ books: theirs }) => theirs.some((book) => book.items.length > 0))
  const hasCards = !!board && board.bands.length > 0
  const severalBooks = hasCards && new Set(board.bands.map((band) => band.book)).size > 1
  const laneTitles = useMemo(() => new Map((board?.bands ?? []).flatMap((band) => band.lanes.map((lane) => [lane.key, lane.project?.title ?? t('deck.kanban_no_project')]))), [board, t])
  const titleOf = (card) => (id) => books.find((book) => book.name === card.book)?.items.find((item) => item.id === id)?.title ?? `#${id}`

  return (
    <div ref={paneRef} className="deck-pane deck-pane-board deck-list deck-kanban deck-zoomable" data-testid="deck-kanban">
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
        <div className="deck-kanban-bar">
          <ZoomButtons screen="kanban" zoom={zoom} onFit={() => fitKanbanZoom(paneRef.current, zoom.set)} t={t} />
        </div>
      )}
      {hasCards && (
        <div className="deck-kanban-scroll" ref={scrollRef}>
          <div className="deck-kanban-board" data-testid="deck-kanban-board">
            <KanbanHeads columns={board.columns} showClosed={showClosed} t={t} />
            {books.map((book, at) => {
              const bands = board.bands.filter((band) => band.book === book.name)
              if (bands.length === 0) return null
              // the first book of a machine that has a card has the machine's name over it (every machine chosen)
              const first = headings.show && !books.slice(0, at).some((other) => (other.machine || null) === (book.machine || null) && board.bands.some((band) => band.book === other.name))
              const shared = { t, today, withAgent, facts: bookFacts(book), advice: book.health_advice || {} }
              return (
                <ListContext.Provider key={book.name} value={shared}>
                  {first && <MachineHeading machine={book.machine || null} t={t} />}
                  <div className="deck-kanban-book" data-testid="deck-kanban-book" data-book={book.name}>
                    {severalBooks && <div className="deck-group-title">{book.name}</div>}
                    {bands.map((band) => (
                      <KanbanBand key={band.goal?.id ?? 'none'} band={band} open={band.goal ? isOpen(band.goal, pressed, openLevels) : true} onToggle={() => toggle(band.goal)} t={t}>
                        {band.lanes.map((lane) => (
                          <KanbanLane
                            key={lane.key}
                            lane={lane}
                            open={lane.project ? isOpen(lane.project, pressed, openLevels) : true}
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
