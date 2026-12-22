// The kanban: a board of the tasks (and the subtasks too when the bar's check asks for them). The columns are states (not started, in progress, waiting, done in the last seven days), the bands across
// are the projects under their goals (a goal's band shuts the projects under it), and a task is a card in the cell of its project and its state.
// A project's band whose tasks carry labels is cut into a section for each label unless the display menu's `labelSplit` is off (read from `useTaskRows`; on when it says nothing).
// The bar of the task seat (the split of machine, company or personal and tier, the order, done and cancelled rows) cuts the cards. The folds of the bands are the list's and the
// gantt's (foldState.js): a band shut here is shut there. The board only looks: a press on a card goes to the row's page and a press on a band's title to its page (openSheetPress.js);
// a card is not moved from here, the state of a row is changed with `tabs deck` or in the sheet.

import { useMemo, useRef } from 'react'
import { useT } from '../../i18n/t.js'
import { isOpen } from './boardData.js'
import { useFolds } from './foldState.js'
import KanbanBand from './KanbanBand.jsx'
import { kanbanBoard } from './kanbanData.js'
import KanbanHeads from './KanbanHeads.jsx'
import KanbanLane from './KanbanLane.jsx'
import { ListContext } from './ListContext.js'
import { bookFacts } from './listStats.js'
import { taskEntries } from './taskEntries.js'
import MachineHeading, { useMachineHeadings } from './MachineHeading.jsx'
import { flatBooks, machineNames } from './splitScope.js'
import { hasSeveralAgents } from './tierId.js'
import { useBoard } from './useBoard.js'
import { useTaskRows } from './useTaskRows.js'
import { useZoom } from './useZoom.js'
import { fitKanbanZoom } from './kanbanZoom.js'
import ZoomButtons from './ZoomButtons.jsx'
import { booksInScope } from './table/booksInScope.js'
import { EVERY_BOOK } from './table/viewShape.js'
import './Board.css'
import './Kanban.css'

/** @param {{ scope?: { book: string | null, rootId: number | null } }} props `scope` is the page the board stands in: one book (null for every book) and the row it holds the cards under (null for all) */
export default function KanbanView({ scope: page = EVERY_BOOK }) {
  const t = useT()
  const { loaded, today, books: allBooks, machines, peers, readFailure, reload } = useBoard()
  // `books` are this machine's and the other machines' rows the split lets through, in one list (a row of another machine is read here, opened there and never moved here)
  const { shown, scope, showDone, showCancelled, showProvisional, showSubtasks, openLevels, labelSplit, labelOrder, doneOrder } = useTaskRows(allBooks, machines, peers, today)
  const books = useMemo(() => booksInScope(shown, page), [shown, page])
  const withAgent = useMemo(() => hasSeveralAgents(flatBooks({ books: allBooks, machines })), [allBooks, machines])
  const headings = useMachineHeadings(machineNames(peers))
  const { pressed, toggle } = useFolds()
  const paneRef = useRef(null)
  const scrollRef = useRef(null)
  const zoom = useZoom('kanban', paneRef, { scrollerRef: scrollRef })
  const board = useMemo(
    () => (today ? kanbanBoard(books, taskEntries(books, scope, { withSubtasks: showSubtasks }), today, { showDone, showCancelled, showProvisional, labelSplit: labelSplit !== false, labelOrder, doneOrder }) : null),
    [books, scope, showDone, showCancelled, showProvisional, showSubtasks, labelSplit, labelOrder, doneOrder, today],
  )

  // on a page the band of the page's own row is not drawn: the head of the page says it
  const isPageRow = (row) => page.rootId !== null && row?.id === page.rootId && row.book === page.book
  const hasRows = allBooks.some((book) => book.items.length > 0) || machines.some(({ books: theirs }) => theirs.some((book) => book.items.length > 0))
  const hasCards = !!board && board.bands.length > 0

  return (
    <div ref={paneRef} className="deck-pane deck-pane-board deck-list deck-kanban deck-zoomable" data-testid="deck-kanban">
      {readFailure && (
        <div className="deck-read-failure" role="alert" data-testid="deck-read-failure">
          <span>{t('deck.read_failed')}</span>
          <button type="button" className="deck-choice" onClick={reload} data-testid="deck-retry">{t('deck.retry')}</button>
        </div>
      )}
      {!loaded && !readFailure && <span className="dim" data-testid="deck-loading">{t('deck.loading')}</span>}
      {loaded && !hasRows && <p className="dim" data-testid="deck-kanban-empty">{t('deck.list_empty')}</p>}
      {hasRows && board && !hasCards && <p className="dim" data-testid="deck-kanban-none-shown">{t('deck.kanban_none_shown')}</p>}
      {hasCards && <p className="dim deck-kanban-note" data-testid="deck-kanban-note">{t('deck.kanban_note')}</p>}
      {hasCards && <p className="dim deck-kanban-swipe" data-testid="deck-kanban-swipe">{t('deck.kanban_swipe')}</p>}
      {hasCards && (
        <div className="deck-kanban-bar">
          <ZoomButtons screen="kanban" zoom={zoom} onFit={() => fitKanbanZoom(paneRef.current, zoom.set)} t={t} />
        </div>
      )}
      {hasCards && (
        <div className="deck-kanban-scroll" ref={scrollRef}>
          <div className="deck-kanban-board" data-testid="deck-kanban-board">
            <KanbanHeads columns={board.columns} showDone={showDone} t={t} />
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
                    {bands.map((band) => (
                      <KanbanBand key={band.goal?.id ?? 'none'} band={band} open={band.goal ? isOpen(band.goal, pressed, openLevels) : true} bare={isPageRow(band.goal)} onToggle={() => toggle(band.goal)} t={t}>
                        {band.lanes.map((lane) => (
                          <KanbanLane
                            key={lane.key}
                            lane={lane}
                            open={lane.project && !isPageRow(lane.project) ? isOpen(lane.project, pressed, openLevels) : true}
                            bare={isPageRow(lane.project)}
                            onToggle={() => toggle(lane.project)}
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
    </div>
  )
}
