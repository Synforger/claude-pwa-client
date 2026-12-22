// One line of the table: a row of the kind the table lists with the cells of the columns it shows, in their order, and under it the requests of a task (a step in) and the list a count of a kind opened. A row
// of another machine, or while the order is not the hand's, has no handle.

import { useState } from 'react'
import { rowKey } from '../boardData.js'
import { parentKeyOf } from './dragParent.js'
import { BelowList } from './KindCells.jsx'
import RowCell from './RowCell.jsx'
import { MarkCell, NameCell } from './TableCells.jsx'
import { useTableBook } from './TableContext.js'

function Line({ lineId, row, request, columns, draggable, openKind, onToggle }) {
  const { item } = row
  const closed = row.state === 'done' || row.state === 'cancelled'
  return (
    <div
      className={`deck-table-row deck-table-level-${item.level}${request ? ' deck-table-request' : ''}${closed ? ' deck-table-closed' : ''}`}
      data-testid="deck-table-row"
      data-row-id={item.id}
      data-book={item.book}
      data-line-id={lineId}
      data-parent={draggable ? parentKeyOf(item) : undefined}
      data-level={item.level}
    >
      <MarkCell row={row} draggable={draggable} />
      <NameCell row={row} request={request} />
      {columns.map((column) => <RowCell key={column} column={column} row={row} request={request} open={openKind === column} onToggle={() => onToggle(column)} />)}
    </div>
  )
}

/** @param {{ line: { id: string, row: object, requests: object[] }, columns: string[] }} props `columns` are the columns after the title */
export default function TableRow({ line, columns }) {
  const { canDrag } = useTableBook()
  const [openKind, setOpenKind] = useState(null)
  const toggle = (column) => setOpenKind((was) => (was === column ? null : column))
  return (
    <>
      <Line lineId={line.id} row={line.row} request={false} columns={columns} draggable={canDrag} openKind={openKind} onToggle={toggle} />
      {openKind && <BelowList items={line.row.below[openKind] ?? []} kind={openKind} />}
      {line.requests.map((request) => <Line key={rowKey(request.item)} lineId={`row:${rowKey(request.item)}`} row={request} request columns={columns} draggable={false} openKind={null} onToggle={toggle} />)}
    </>
  )
}
