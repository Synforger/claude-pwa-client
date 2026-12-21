// The rows of a page as the page's view says: a table, a tree, the kanban or the gantt. `scope` is the page (a book or every book, and the row the rows stand under), `view` the choices of the page.
// The table and the tree stand in the scope; the kanban and the gantt show the books the split lets through until they take a scope too.

import GanttView from '../GanttView.jsx'
import KanbanView from '../KanbanView.jsx'
import ListView from '../ListView.jsx'
import TableView from './TableView.jsx'
import { EVERY_BOOK, GANTT, KANBAN, TREE } from './viewShape.js'

/** @param {{ scope?: { book: string | null, rootId: number | null }, view: { kind: string } & ReturnType<typeof import('./viewShape.js').readTableView> }} props */
export default function RowsView({ scope = EVERY_BOOK, view }) {
  if (view.kind === TREE) return <ListView scope={scope} />
  if (view.kind === KANBAN) return <KanbanView />
  if (view.kind === GANTT) return <GanttView />
  return <TableView scope={scope} view={view} />
}
