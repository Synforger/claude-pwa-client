// The table view: the rows of a page in a table with a column for each fact, and a column for each kind of row above or below the ones it lists. The face of the "Display ▾" button says which kind of row the
// table lists (themes, milestones, PJs or tasks), the headings the rows stand under (any number stacked; a theme or a milestone heading nests), the order (any number stacked), the columns shown, how done, cancelled
// and provisional rows show, whether requests are rows and whether a PJ's tasks are cut by label. The page is every book or one, or a row of it (the rows under that row are listed). The rows of all the books stand in one table (the book is where Deck keeps a row, not a division the operator reads); only the headings the face chose set them apart. A narrow screen (an iPhone) draws each row
// as a card, the cells with their names. It has a zoom of its own (`ZoomPane.jsx`): the buttons stand at the right over the rows, and the rows are drawn larger and smaller; a table drawn larger turns to cards
// sooner, and where the words are too small it leaves the cells out and keeps the titles (Table.css).

import { useCallback, useMemo, useRef, useState } from 'react'
import { useT } from '../../../i18n/t.js'
import { useIsWide } from '../../../_common/useIsWide.js'
import { orderAfterDrag, siblingIds } from '../boardData.js'
import { machineLabel } from '../agentNames.js'
import { reorderRows } from '../boardReader.js'
import { bookFacts } from '../listStats.js'
import MachineHeading, { groupByMachine, useMachineHeadings } from '../MachineHeading.jsx'
import PeerDownNote from '../PeerDownNote.jsx'
import { chooseDisplay } from '../displayState.js'
import RowWriteDialog from '../RowWriteDialog.jsx'
import { useRowDrag } from '../useRowDrag.js'
import { useRowWrite } from '../useRowWrite.js'
import ZoomBody from '../ZoomBody.jsx'
import ZoomControl from '../ZoomControl.jsx'
import ZoomPane from '../ZoomPane.jsx'
import { useZoomPane } from '../ZoomContext.js'
import { flatBooks, machineNames, shownBooks } from '../splitScope.js'
import { hasSeveralAgents } from '../tierId.js'
import { useBoard } from '../useBoard.js'
import { useTaskRows } from '../useTaskRows.js'
import TableBody from './TableBody.jsx'
import { TableContext } from './TableContext.js'
import TableHead from './TableHead.jsx'
import { readParentKey } from './dragParent.js'
import { buildTable } from './tableRows.js'
import { useHeadingFolds } from './useHeadingFolds.js'
import { effectiveSort, pressHeading, sortableColumns } from './tableSort.js'
import { columnsFromPx, columnsSwitchPx, templateOf } from './tableWidth.js'
import { EVERY_BOOK, HAND } from './viewShape.js'
import './Table.css'

/** What each book gives its rows: the lookups of the book, its late tasks and the child tabs at work, and the writes (none for a book of another machine, whose rows are only read). */
function readsOf(books, ask) {
  return new Map(books.map((book) => [book.name, { facts: bookFacts(book), obstacles: book.obstacles, workingChildren: book.working_children, ask: book.machine ? undefined : ask }]))
}

/** One machine's rows as one table: the rows of its books, under the headings the face chose. `readOnly` is a table of another machine's rows. */
function RowsTable({ books, table, readOnly, view, today, withAgent, wide, onProblem, onRefused, t }) {
  const containerRef = useRef(null)
  const { wayOf } = table
  const folds = useHeadingFolds(containerRef)
  const bookByName = useMemo(() => new Map(books.map((book) => [book.name, book])), [books])
  // a heading cuts the rows of one parent apart, so the places a drag could put a row in are not the places of the parent: with headings the hand's order has no handle
  const canDrag = !readOnly && view.tableSort[0]?.column === HAND && !table.grouped
  const onDrop = useCallback(async ({ parent, id, index, visibleIds }) => {
    const { book: name, parentId } = readParentKey(parent)
    const book = bookByName.get(name)
    if (!book) return
    const ids = orderAfterDrag(siblingIds(book.items, parentId), visibleIds, id, index)
    if (!ids) return
    const refusal = await reorderRows({ book: book.name, parentId, ids })
    if (refusal) {
      onProblem(refusal)
      onRefused()
    }
  }, [bookByName, onProblem, onRefused])
  const { drag, handlers } = useRowDrag({ onDrop })
  const write = useRowWrite({ reload: onRefused })
  const reads = useMemo(() => readsOf(books, readOnly ? undefined : write.ask), [books, readOnly, write.ask])
  const bookOf = useCallback((item) => reads.get(item.book), [reads])
  const context = useMemo(
    () => ({ t, today, withAgent, wayOf, bookOf, canDrag, handlers, drag, ...folds }),
    [t, today, withAgent, wayOf, bookOf, canDrag, handlers, drag, folds],
  )
  if (table.count === 0 && table.hiddenCount.done + table.hiddenCount.cancelled === 0) return null
  const hiddenWords = [table.hiddenCount.done > 0 && t('deck.table_hidden_done', { count: table.hiddenCount.done }), table.hiddenCount.cancelled > 0 && t('deck.table_hidden_cancelled', { count: table.hiddenCount.cancelled })].filter(Boolean)
  const machine = readOnly ? books[0]?.machine : undefined
  return (
    <section className="deck-group deck-table-section" ref={containerRef} data-drag-container data-testid="deck-table-section" data-machine={machine}>
      <div className="deck-table-title-line">
        {/* the tag of the other machine whose rows these are (a book is not named: it is where Deck keeps a row) */}
        {readOnly && <span className="deck-tag deck-tag-machine" data-testid="deck-table-machine">{machineLabel(machine)}</span>}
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
  // The cells stand in columns from the width a row has after the zoom (`columnsSwitchPx`): drawn smaller the same frame holds a wider row, so a card turns into a table at a zoom. What the columns need beyond the
  // frame goes sideways inside it, the title staying at the left.
  const wide = useIsWide(widthRef, columnsSwitchPx(zoom))
  const { loaded, today, books: allBooks, machines, peers, readFailure, reload } = useBoard()
  const [problem, setProblem] = useState(null)
  const { books: ownBooks, machines: theirMachines, scope: tier } = useTaskRows(allBooks, machines, peers, today, { ordered: false })
  const withAgent = useMemo(() => hasSeveralAgents(flatBooks({ books: allBooks, machines })), [allBooks, machines])
  const headings = useMachineHeadings(machineNames(peers))
  // the books the page draws, this machine's first and then the other machines' (a book of another machine stands as `<machine>/<book>`, so no two books share a name)
  const books = useMemo(() => {
    const own = page.book === null ? ownBooks : ownBooks.filter((book) => book.name === page.book)
    // the rows of a row's page are this machine's (the numbers of another machine's rows are its own)
    const theirs = page.rootId === null ? theirMachines.map((block) => ({ ...block, books: block.books.filter((book) => page.book === null || book.name === page.book) })) : []
    return shownBooks(own, theirs)
  }, [ownBooks, theirMachines, page.book, page.rootId])
  const hasRows = allBooks.some((book) => book.items.length > 0) || machines.some(({ books: theirs }) => theirs.some((book) => book.items.length > 0))
  const flags = useMemo(
    () => ({ closedMode: view.closedMode, showCancelled: view.showCancelled, showProvisional: view.showProvisional, showRequests: view.showRequests }),
    [view.closedMode, view.showCancelled, view.showProvisional, view.showRequests],
  )
  // one table for the rows of this machine, and one for each other machine's rows while their names stand over them (a machine is a heading the operator reads; a book is not)
  const tables = useMemo(
    () => (headings.show ? groupByMachine(books, (book) => book.machine, headings.order) : [{ machine: null, items: books }]).map(({ machine, items }) => ({
      machine,
      books: items,
      readOnly: items.length > 0 && items.every((book) => book.machine),
      table: buildTable({ books: items, rootId: page.rootId, rowKind: view.rowKind, groups: view.tableGroup, sort: view.tableSort, columns: view.columns, scope: tier, flags, labelSplit: view.labelSplit, today }),
    })),
    [books, headings.show, headings.order, page.rootId, view.rowKind, view.tableGroup, view.tableSort, view.columns, tier, flags, view.labelSplit, today],
  )
  const hasShown = tables.some(({ table }) => table.count > 0 || table.hiddenCount.done + table.hiddenCount.cancelled > 0)
  const common = { view, today, withAgent, wide, onProblem: setProblem, onRefused: reload, t }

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
      {tables.map(({ machine, books: inTable, readOnly, table }) => [
        headings.show && <MachineHeading key={`heading-${machine ?? ''}`} machine={machine} t={t} />,
        <RowsTable key={`table-${machine ?? ''}`} books={inTable} table={table} readOnly={readOnly} {...common} />,
      ])}
    </ZoomBody>
  )
}
