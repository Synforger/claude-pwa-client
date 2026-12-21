// One row of the table: the mark of its state, then the cells of the columns the page has, in their order. A request stands one step in under its task.

import { EstimateCell, DueCell, HolderCell, MarkCell, NameCell, ProgressCell, ProjectsCell, StateCell } from './TableCells.jsx'

/** @param {{ row: object, request: boolean, columns: string[], today: string | null, withAgent: boolean, t: Function }} props */
export default function TableRow({ row, request, columns, today, withAgent, t }) {
  const { item } = row
  const cells = {
    name: <NameCell key="name" row={row} request={request} t={t} />,
    // a request stands under its task, which already says where it is
    pj: request ? <div key="pj" className="deck-table-cell" data-column="pj" /> : <ProjectsCell key="pj" row={row} t={t} />,
    assignee: <HolderCell key="assignee" row={row} withAgent={withAgent} t={t} />,
    due: <DueCell key="due" row={row} today={today} t={t} />,
    state: <StateCell key="state" row={row} today={today} t={t} />,
    progress: <ProgressCell key="progress" row={row} t={t} />,
    estimate: <EstimateCell key="estimate" row={row} t={t} />,
  }
  return (
    <div className={`deck-table-row deck-table-level-${item.level}${request ? ' deck-table-request' : ''}${row.state === 'done' || row.state === 'cancelled' ? ' deck-table-closed' : ''}`} data-testid="deck-table-row" data-row-id={item.id} data-level={item.level}>
      <MarkCell state={row.state} />
      {columns.map((column) => cells[column])}
    </div>
  )
}
