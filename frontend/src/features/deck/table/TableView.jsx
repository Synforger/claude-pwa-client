// The table view: the rows of a page in a table with a column for each fact, and a column for each kind of row above or below the ones it lists. The face of the "Display ▾" button says which kind of row the
// table lists (themes, milestones, PJs or tasks), the headings the rows stand under (any number stacked; a theme or a milestone heading nests), the order (any number stacked), the columns shown, how done, cancelled
// and provisional rows show, whether requests are rows and whether a PJ's tasks are cut by label. The page is a book or a row of it (the rows under that row are listed). A narrow screen (an iPhone) draws each row
// as a card, the cells with their names. It has a zoom of its own (`ZoomPane.jsx`): the buttons stand at the right over the rows, and the rows are drawn larger and smaller; a table drawn larger turns to cards
// sooner, and where the words are too small it leaves the cells out and keeps the titles (Table.css).

import { useCallback, useMemo, useRef, useState } from 'react'
import { useT } from '../../../i18n/t.js'
import { useIsWide } from '../../../_common/useIsWide.js'
import { orderAfterDrag, siblingIds } from '../boardData.js'
import { machineLabel } from '../agentNames.js'
import { reorderRows } from '../boardReader.js'
import { labelOr } from '../labelOr.js'
import { bookFacts } from '../listStats.js'
import MachineHeading, { useMachineHeadings } from '../MachineHeading.jsx'
import PeerDownNote from '../PeerDownNote.jsx'
import { chooseDisplay } from '../displayState.js'
import RowWriteDialog from '../RowWriteDialog.jsx'
import { useRowDrag } from '../useRowDrag.js'
import { useRowWrite } from '../useRowWrite.js'
import ZoomBody from '../ZoomBody.jsx'
import ZoomControl from '../ZoomControl.jsx'
import ZoomPane from '../ZoomPane.jsx'
import { useZoomPane } from '../ZoomContext.js'
import { flatBooks, machineNames } from '../splitScope.js'
import { hasSeveralAgents } from '../tierId.js'
import { useBoard } from '../useBoard.js'
import { useTaskRows } from '../useTaskRows.js'
import TableBody from './TableBody.jsx'
import { TableContext } from './TableContext.js'
import TableHead from './TableHead.jsx'
import { buildTable } from './tableRows.js'
import { useHeadingFolds } from './useHeadingFolds.js'
import { effectiveSort, pressHeading, sortableColumns } from './tableSort.js'
import { columnsFromPx, columnsSwitchPx, templateOf } from './tableWidth.js'
import { EVERY_BOOK, HAND, groupFits, shownColumns } from './viewShape.js'
import './Table.css'

function BookTable({ book, table, page, view, today, withAgent, wide, readOnly, onProblem, onRefused, t }) {
  const containerRef = useRef(null)
  const { wayOf } = table
  const folds = useHeadingFolds(containerRef)
  // a heading cuts the rows of one parent apart, so the places a drag could put a row in are not the places of the parent: with headings the hand's order has no handle
  const canDrag = !readOnly && view.tableSort[0]?.column === HAND && !table.grouped
  const onDrop = useCallback(async ({ parent, id, index, visibleIds }) => {
    const parentId = parent === 'root' ? null : Number(parent)
    const ids = orderAfterDrag(siblingIds(book.items, parentId), visibleIds, id, index)
    if (!ids) return
    const refusal = await reorderRows({ book: book.name, parentId, ids })
    if (refusal) {
      onProblem(refusal)
      onRefused()
    }
  }, [book.items, book.name, onProblem, onRefused])
  const { drag, handlers } = useRowDrag({ onDrop })
  const write = useRowWrite({ book: book.name, reload: onRefused })
  const ask = readOnly ? undefined : write.ask
  const facts = useMemo(() => bookFacts(book), [book])
  const context = useMemo(
    () => ({ t, today, withAgent, wayOf, advice: book.health_advice, obstacles: book.obstacles, workingChildren: book.working_children, facts, canDrag, handlers, drag, ask, ...folds }),
    [t, today, withAgent, wayOf, book.health_advice, book.obstacles, book.working_children, facts, canDrag, handlers, drag, ask, folds],
  )
  if (table.count === 0 && table.hiddenCount.done + table.hiddenCount.cancelled === 0) return null
  const hiddenWords = [table.hiddenCount.done > 0 && t('deck.table_hidden_done', { count: table.hiddenCount.done }), table.hiddenCount.cancelled > 0 && t('deck.table_hidden_cancelled', { count: table.hiddenCount.cancelled })].filter(Boolean)
  return (
    <section className="deck-group deck-table-book" ref={containerRef} data-drag-container data-testid="deck-table-book" data-book={book.name} data-machine={readOnly ? book.machine : undefined}>
      <div className="deck-table-title-line">
        {/* the page of a row names its book in the way at its head */}
        {readOnly && <span className="deck-tag deck-tag-machine" data-testid="deck-table-machine">{machineLabel(book.machine)}</span>}
        {page.rootId === null && <h2 className="deck-table-book-name" data-testid="deck-table-book-name">{labelOr(t, `deck.book_${book.name}`, book.name)}</h2>}
        <span className="deck-table-note" data-testid="deck-table-note">
          {t(`deck.table_count_${table.rowKind}`, { count: table.count })}
          {hiddenWords.length > 0 && ` · ${t('deck.table_hidden', { what: hiddenWords.join(t('deck.table_hidden_join')) })}`}
        </span>
      </div>
      {table.count > 0 && (
        <TableContext.Provider value={context}>
          <div className="deck-table-frame" data-testid="deck-table-frame">
          <div className={`deck-table${wide ? '' : ' deck-table-narrow'}`} style={{ '--deck-table-template': templateOf(table.columns), '--deck-table-min': `${columnsFromPx(table.columns)}px` }} data-testid="deck-table">
            {wide && <TableHead columns={table.columns} rowKind={table.rowKind} sort={effectiveSort(view.tableSort, table.columns, table.rowKind)} sortable={sortableColumns(table.columns, table.rowKind)} onPress={(column) => chooseDisplay({ tableSort: pressHeading(view.tableSort, column) })} t={t} />}
            <TableBody nodes={table.nodes} columns={table.columns} />
          </div>
          </div>
        </TableContext.Provider>
      )}
      {!readOnly && <RowWriteDialog write={write} t={t} />}
    </section>
  )
}

/**
 * @param {{ scope?: { book: string | null, rootId: number | null }, view: ReturnType<typeof import('./viewShape.js').readTableView> }} props
 *   `scope` is the page the table stands in: one book (null for every book) and the row it lists the rows under (null for the goals); `view` the choices of the face
 */
export default function TableView({ scope: page = EVERY_BOOK, view }) {
  const t = useT()
  const ref = useRef(null)
  return (
    <ZoomPane screen="table" data-testid="deck-table-zoom">
      <div className="deck-zoom-bar" ref={ref}><ZoomControl t={t} /></div>
      <TablePane page={page} view={view} widthRef={ref} />
    </ZoomPane>
  )
}

/** The rows of the table, drawn at the zoom of the frame round them. `widthRef` is the bar over them, which is as wide as the frame (the rows are zoomed, so their own width is not what the frame has). */
function TablePane({ page, view, widthRef }) {
  const t = useT()
  const { zoom } = useZoomPane().zoom
  // The cells stand in columns from the width the columns the table starts with need (`columnsSwitchPx`): drawn larger the rows have less room, so it asks for more width; drawn smaller the same frame holds a wider
  // row, so a card turns into a table at a zoom. The columns beyond the ones it starts with go sideways inside the frame, the title staying at the left.
  const columns = useMemo(() => shownColumns({ columns: view.columns, rowKind: view.rowKind, groups: view.tableGroup.filter((group) => groupFits(group, view.rowKind)) }), [view.columns, view.rowKind, view.tableGroup])
  const groups = useMemo(() => view.tableGroup.filter((group) => groupFits(group, view.rowKind)), [view.tableGroup, view.rowKind])
  const startColumns = useMemo(() => shownColumns({ columns: null, rowKind: view.rowKind, groups }), [view.rowKind, groups])
  const wide = useIsWide(widthRef, columnsSwitchPx(columns, startColumns, undefined, zoom))
  const { loaded, today, books: allBooks, machines, peers, readFailure, reload } = useBoard()
  const [problem, setProblem] = useState(null)
  const { books: ownBooks, machines: theirMachines, scope: tier } = useTaskRows(allBooks, machines, peers, today, { ordered: false })
  const withAgent = useMemo(() => hasSeveralAgents(flatBooks({ books: allBooks, machines })), [allBooks, machines])
  const headings = useMachineHeadings(machineNames(peers))
  const books = useMemo(() => (page.book === null ? ownBooks : ownBooks.filter((book) => book.name === page.book)), [ownBooks, page.book])
  const peerBooks = useMemo(() => (page.rootId === null ? theirMachines.flatMap(({ books: theirs }) => theirs.filter((book) => page.book === null || book.name === page.book)) : []), [theirMachines, page.book, page.rootId])
  const hasRows = allBooks.some((book) => book.items.length > 0) || machines.some(({ books: theirs }) => theirs.some((book) => book.items.length > 0))
  const flags = useMemo(
    () => ({ closedMode: view.closedMode, showCancelled: view.showCancelled, showProvisional: view.showProvisional, showRequests: view.showRequests }),
    [view.closedMode, view.showCancelled, view.showProvisional, view.showRequests],
  )
  // the table of each book, this machine's first and then the other machines'
  const tables = useMemo(
    () => [...books.map((book) => ({ book, readOnly: false })), ...peerBooks.map((book) => ({ book, readOnly: true }))].map((entry) => ({
      ...entry,
      table: buildTable({ book: entry.book, rootId: page.rootId, rowKind: view.rowKind, groups: view.tableGroup, sort: view.tableSort, columns: view.columns, scope: tier, flags, labelSplit: view.labelSplit, today }),
    })),
    [books, peerBooks, page.rootId, view.rowKind, view.tableGroup, view.tableSort, view.columns, tier, flags, view.labelSplit, today],
  )
  const hasShown = tables.some(({ table }) => table.count > 0 || table.hiddenCount.done + table.hiddenCount.cancelled > 0)
  const common = { page, view, today, withAgent, wide, onProblem: setProblem, onRefused: reload, t }

  return (
    <ZoomBody className="deck-pane deck-pane-board deck-table-pane" data-testid="deck-table-pane">
      {readFailure && (
        <div className="deck-read-failure" role="alert" data-testid="deck-read-failure">
          <span>{t('deck.read_failed')}</span>
          <button type="button" className="deck-choice" onClick={reload} data-testid="deck-retry">{t('deck.retry')}</button>
        </div>
      )}
      {problem && (
        <div className="deck-read-failure" role="alert" data-testid="deck-reorder-failed">
          <span>{t('deck.reorder_failed', { code: problem })}</span>
          <button type="button" className="deck-choice" onClick={() => setProblem(null)}>{t('common.close')}</button>
        </div>
      )}
      {!loaded && !readFailure && <span className="dim" data-testid="deck-loading">{t('deck.loading')}</span>}
      {loaded && !hasRows && <p className="dim" data-testid="deck-list-empty">{t('deck.list_empty')}</p>}
      {hasRows && !hasShown && <p className="dim" data-testid="deck-table-none-shown">{t('deck.list_none_shown')}</p>}
      <PeerDownNote down={peers.down} t={t} />
      {headings.show && books.length > 0 && <MachineHeading machine={null} t={t} />}
      {tables.map(({ book, readOnly, table }, at) => [
        readOnly && headings.show && book.machine !== tables[at - 1]?.book.machine && <MachineHeading key={`heading-${book.machine}`} machine={book.machine} t={t} />,
        <BookTable key={`${book.machine ?? ''}:${book.name}`} book={book} table={table} readOnly={readOnly} {...common} />,
      ])}
    </ZoomBody>
  )
}
