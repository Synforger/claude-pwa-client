// The rows a page draws as a table, for the screens that draw the table's rows (the table and the gantt): the books the page names, this machine's first and then the other machines', cut by the split, and from them
// one table for this machine's rows and one for each other machine's rows while their names stand over them (a machine is a heading the operator reads; a book is not), under the headings and in the order the face
// chose. The gantt reads the same tables, so the rows, their order and their headings are the table's whichever of the two shows them. A hook: it reads the board, the split and the display.

import { useMemo } from 'react'
import { groupByMachine, useMachineHeadings } from '../MachineHeading.jsx'
import { flatBooks, machineNames, shownBooks } from '../splitScope.js'
import { hasSeveralAgents } from '../tierId.js'
import { useBoard } from '../useBoard.js'
import { useTaskRows } from '../useTaskRows.js'
import { buildTable } from './tableRows.js'

/** The milestones in the order of their days. */
const BY_DAY = Object.freeze([Object.freeze({ column: 'due', direction: 'asc' })])

/**
 * @param {{ book: string | null, rootId: number | null }} page the page the rows stand in: one book (null for every book) and the row it lists the rows under (null for the books)
 * @param {ReturnType<typeof import('./viewShape.js').readTableView>} view the choices of the face
 * @param {{ milestones?: boolean, loose?: boolean }} [options] `milestones`: each table also holds the milestones as rows of their own (`milestoneTable`, null where the face lists milestones itself), for the screen that draws them over the rest; `loose`: a table of PJs also lists the tasks that belong to no PJ (when the face keeps them in)
 * @returns {{ loaded: boolean, today: string | null, peers: object | null, readFailure: boolean, reload: () => void, withAgent: boolean, headings: ReturnType<typeof useMachineHeadings>, hasRows: boolean, hasShown: boolean,
 *   tables: { machine: string | null, books: object[], readOnly: boolean, table: ReturnType<typeof buildTable>, milestoneTable: ReturnType<typeof buildTable> | null }[] }}
 */
export function useTablePage(page, view, { milestones = false, loose = false } = {}) {
  const { loaded, today, books: allBooks, machines, peers, readFailure, reload } = useBoard()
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
  const tables = useMemo(
    () => (headings.show ? groupByMachine(books, (book) => book.machine, headings.order) : [{ machine: null, items: books }]).map(({ machine, items }) => ({
      machine,
      books: items,
      readOnly: items.length > 0 && items.every((book) => book.machine),
      table: buildTable({ books: items, rootId: page.rootId, rowKind: view.rowKind, groups: view.tableGroup, sort: view.tableSort, columns: view.columns, scope: tier, flags, labelSplit: view.labelSplit, today, loose: loose && view.showLoose, insideOrder: view.insideOrder, labelOrder: view.labelOrder }),
      milestoneTable: milestones && view.rowKind !== 'milestone' ? buildTable({ books: items, rootId: page.rootId, rowKind: 'milestone', groups: [], sort: BY_DAY, columns: null, scope: tier, flags, labelSplit: view.labelSplit, today }) : null,
    })),
    [books, headings.show, headings.order, page.rootId, view.rowKind, view.tableGroup, view.tableSort, view.columns, tier, flags, view.labelSplit, view.showLoose, view.insideOrder, view.labelOrder, today, milestones, loose],
  )
  const hasShown = tables.some(({ table }) => table.count > 0 || table.hiddenCount.done + table.hiddenCount.cancelled > 0)
  return { loaded, today, peers, readFailure, reload, withAgent, headings, tables, hasRows, hasShown }
}
