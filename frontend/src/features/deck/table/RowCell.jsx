// The cell of one column for one row of the table (a row of a line or the row a heading stands for): a fact of the row, the places a kind above it stands in, or how many rows of a kind are under it.

import { BelowCell, PlacesCell } from './KindCells.jsx'
import MarksCell from './MarksCell.jsx'
import { DeadlineCell, DueCell, EstimateCell, HolderCell, ProgressCell, StateCell } from './TableCells.jsx'
import { isAbove } from './rowRelations.js'

const FACT_CELLS = { assignee: HolderCell, due: DueCell, deadline: DeadlineCell, state: StateCell, progress: ProgressCell, estimate: EstimateCell, marks: MarksCell }

/**
 * The cell of a column for a row: a kind above the row's lists where it stands, a kind below it counts what is under it (and a request, which stands under its task, has none of them).
 * @param {{ column: string, row: object, request?: boolean, open: boolean, onToggle: () => void }} props `open` and `onToggle` are the list a count of a kind opens under the row
 */
export default function RowCell({ column, row, request = false, open, onToggle }) {
  if (FACT_CELLS[column]) {
    const Cell = FACT_CELLS[column]
    return <Cell row={row} />
  }
  if (request) return <div className="deck-table-cell" data-column={column} />
  return isAbove(column, row.kind) ? <PlacesCell row={row} kind={column} /> : <BelowCell row={row} kind={column} open={open} onToggle={onToggle} />
}
