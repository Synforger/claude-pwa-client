// The rows of a page as the page's view says: a table, the kanban or the gantt. `scope` is the page (a book or every book, and the row the rows stand under), `view` the choices of the page.
// All three stand in the scope.

import GanttView from '../GanttView.jsx'
import KanbanView from '../KanbanView.jsx'
import TableView from './TableView.jsx'
import { EVERY_BOOK, GANTT, KANBAN } from './viewShape.js'

/** @param {{ scope?: { book: string | null, rootId: number | null }, view: { kind: string } & ReturnType<typeof import('./viewShape.js').readTableView> }} props */
export default function RowsView({ scope = EVERY_BOOK, view }) {
  if (view.kind === KANBAN) return <KanbanView scope={scope} />
  if (view.kind === GANTT) return <GanttView scope={scope} view={view} />
  return <TableView scope={scope} view={view} />
}
