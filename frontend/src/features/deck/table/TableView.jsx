// The table view: the rows of a page in a table with a column for each fact, in place of the tree. The page is a book (the goals, with the chips of their projects), a goal (its projects), a project (its
// tasks, and the requests under their task) or a task; the face of the "Display ▾" button says the order (up to two columns, each heading of the table presses one), the headings the rows stand under,
// the columns that are hidden, how done, cancelled and provisional rows show and whether requests are rows. A narrow screen (an iPhone) draws each row as a card, the cells with their names.
// It has a zoom of its own (`ZoomPane.jsx`): the buttons stand at the right over the rows, and the rows are drawn larger and smaller; a table drawn larger turns to cards sooner, and where the words are too
// small it leaves the cells out and keeps the titles (Table.css).

import { useMemo, useRef } from 'react'
import { useT } from '../../../i18n/t.js'
import { useIsWide } from '../../../_common/useIsWide.js'
import { labelOr } from '../labelOr.js'
import { ListContext } from '../ListContext.js'
import MachineHeading, { useMachineHeadings } from '../MachineHeading.jsx'
import { milestoneRows } from '../milestoneData.js'
import MilestoneBand from '../MilestoneBand.jsx'
import PeerDownNote from '../PeerDownNote.jsx'
import { chooseDisplay } from '../displayState.js'
import ZoomBody from '../ZoomBody.jsx'
import ZoomControl from '../ZoomControl.jsx'
import ZoomPane from '../ZoomPane.jsx'
import { useZoomPane } from '../ZoomContext.js'
import { flatBooks, machineNames } from '../splitScope.js'
import { hasSeveralAgents } from '../tierId.js'
import { useBoard } from '../useBoard.js'
import { useTaskRows } from '../useTaskRows.js'
import TableGroupHead from './TableGroupHead.jsx'
import TableHead from './TableHead.jsx'
import TableRow from './TableRow.jsx'
import { buildTable } from './tableRows.js'
import { pressHeading } from './tableSort.js'
import { EVERY_BOOK } from './viewShape.js'
import './Table.css'

// From this width of the table the cells stand in columns; below it each row is a card.
const COLUMNS_FROM_PX = 640

function BookTable({ book, page, view, tier, today, withAgent, wide, readOnly, t }) {
  const flags = useMemo(
    () => ({ closedMode: view.closedMode, showCancelled: view.showCancelled, showProvisional: view.showProvisional, showRequests: view.showRequests }),
    [view.closedMode, view.showCancelled, view.showProvisional, view.showRequests],
  )
  const table = useMemo(
    () => buildTable({ items: book.items, rootId: page.rootId, group: view.tableGroup, sort: view.tableSort, scope: tier, flags, hidden: view.hiddenColumns }),
    [book.items, page.rootId, view.tableGroup, view.tableSort, tier, flags, view.hiddenColumns],
  )
  const milestones = useMemo(
    () => (page.rootId === null ? milestoneRows(book, { scope: tier, showDone: view.closedMode !== 'hide', showCancelled: view.showCancelled, showProvisional: view.showProvisional }) : []),
    [book, page.rootId, tier, view.closedMode, view.showCancelled, view.showProvisional],
  )
  const context = useMemo(() => ({ t, today, withAgent, advice: book.health_advice, readOnly }), [t, today, withAgent, book.health_advice, readOnly])
  if (table.count === 0 && milestones.length === 0 && table.hiddenCount.done + table.hiddenCount.cancelled === 0) return null
  const hiddenWords = [table.hiddenCount.done > 0 && t('deck.table_hidden_done', { count: table.hiddenCount.done }), table.hiddenCount.cancelled > 0 && t('deck.table_hidden_cancelled', { count: table.hiddenCount.cancelled })].filter(Boolean)
  return (
    <section className="deck-group deck-table-book" data-testid="deck-table-book" data-book={book.name} data-machine={readOnly ? book.machine : undefined}>
      <ListContext.Provider value={context}>{milestones.length > 0 && <MilestoneBand rows={milestones} />}</ListContext.Provider>
      <div className="deck-table-title-line">
        {/* the page of a row names its book in the way at its head */}
        {page.rootId === null && <h2 className="deck-table-book-name" data-testid="deck-table-book-name">{labelOr(t, `deck.book_${book.name}`, book.name)}</h2>}
        <span className="deck-table-note" data-testid="deck-table-note">
          {t(`deck.table_count_${table.level}`, { count: table.count })}
          {hiddenWords.length > 0 && ` · ${t('deck.table_hidden', { what: hiddenWords.join(t('deck.table_hidden_join')) })}`}
        </span>
      </div>
      {table.count > 0 && (
        <div className={`deck-table${wide ? '' : ' deck-table-narrow'}`} style={{ '--deck-table-columns': table.columns.map((column) => `var(--deck-table-${column})`).join(' ') }} data-testid="deck-table">
          {wide && <TableHead columns={table.columns} level={table.level} sort={view.tableSort} onPress={(column) => chooseDisplay({ tableSort: pressHeading(view.tableSort, column) })} t={t} />}
          {table.groups.map((group) => (
            <div key={group.id} className="deck-table-body">
              <TableGroupHead group={group} withAgent={withAgent} t={t} />
              {group.lines.map(({ row, request }) => <TableRow key={row.item.id} row={row} request={request} columns={table.columns} today={today} withAgent={withAgent} t={t} />)}
            </div>
          ))}
        </div>
      )}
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
  // The cells stand in columns from the width the columns need. Drawn larger, the table has less room (the rows are laid out over the width over the zoom), so it asks for more width; drawn smaller it asks no less,
  // since the columns are as wide in a table that is drawn small as in one that is not.
  const wide = useIsWide(widthRef, COLUMNS_FROM_PX * Math.max(zoom, 1))
  const { loaded, today, books: allBooks, machines, peers, readFailure, reload } = useBoard()
  const { books: ownBooks, machines: theirMachines, scope: tier } = useTaskRows(allBooks, machines, peers, today)
  const withAgent = useMemo(() => hasSeveralAgents(flatBooks({ books: allBooks, machines })), [allBooks, machines])
  const headings = useMachineHeadings(machineNames(peers))
  const books = useMemo(() => (page.book === null ? ownBooks : ownBooks.filter((book) => book.name === page.book)), [ownBooks, page.book])
  const peerBooks = useMemo(() => (page.rootId === null ? theirMachines.flatMap(({ books: theirs }) => theirs.filter((book) => page.book === null || book.name === page.book)) : []), [theirMachines, page.book, page.rootId])
  const hasRows = allBooks.some((book) => book.items.length > 0) || machines.some(({ books: theirs }) => theirs.some((book) => book.items.length > 0))
  const common = { page, view, tier, today, withAgent, wide, t }

  return (
    <ZoomBody className="deck-pane deck-pane-board deck-table-pane" data-testid="deck-table-pane">
      {readFailure && (
        <div className="deck-read-failure" role="alert" data-testid="deck-read-failure">
          <span>{t('deck.read_failed')}</span>
          <button type="button" className="deck-choice" onClick={reload} data-testid="deck-retry">{t('deck.retry')}</button>
        </div>
      )}
      {!loaded && !readFailure && <span className="dim" data-testid="deck-loading">{t('deck.loading')}</span>}
      {loaded && !hasRows && <p className="dim" data-testid="deck-list-empty">{t('deck.list_empty')}</p>}
      <PeerDownNote down={peers.down} t={t} />
      {headings.show && books.length > 0 && <MachineHeading machine={null} t={t} />}
      {books.map((book) => <BookTable key={book.name} book={book} readOnly={false} {...common} />)}
      {peerBooks.map((book, at) => [
        headings.show && book.machine !== peerBooks[at - 1]?.machine && <MachineHeading key={`heading-${book.machine}`} machine={book.machine} t={t} />,
        <BookTable key={`${book.machine}:${book.name}`} book={book} readOnly {...common} />,
      ])}
    </ZoomBody>
  )
}
