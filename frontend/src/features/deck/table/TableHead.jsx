// The heading line of the table: a press on a column's heading puts the rows in the order of that column (a second press turns it round) and makes it the first of the order. The place of a column in the order
// stands beside its name with the way it runs. The column of a kind that is not an order (the count of what is under a row) is only a name.

import { rankOf } from './tableSort.js'
import { SORT_COLUMNS } from './viewShape.js'

const SUPERSCRIPT = ['⁰', '¹', '²', '³', '⁴', '⁵', '⁶', '⁷', '⁸', '⁹']
const superscriptOf = (rank) => String(rank).split('').map((digit) => SUPERSCRIPT[Number(digit)]).join('')

/** @param {{ columns: string[], rowKind: string, sort: { column: string, direction: string }[], onPress: (column: string) => void, t: Function, sortable?: string[] }} props
 *  `rowKind` is the kind of row the table lists (the title column is named after it); `sortable` the columns whose heading is pressed to put the rows in order (the table's own by default) */
export default function TableHead({ columns, rowKind, sort, onPress, t, sortable = SORT_COLUMNS }) {
  return (
    <div className="deck-table-head" data-testid="deck-table-head">
      <span />
      {['name', ...columns].map((column) => {
        const label = t(column === 'name' ? `deck.table_column_name_${rowKind}` : `deck.table_column_${column}`)
        if (!sortable.includes(column)) return <span key={column} className="deck-table-heading" data-testid={`deck-table-heading-${column}`}>{label}</span>
        const rank = rankOf(sort, column)
        const part = rank ? sort[rank - 1] : null
        const arrow = part ? `${part.direction === 'asc' ? '↑' : '↓'}${sort.length > 1 ? superscriptOf(rank) : ''}` : '↕'
        return (
          <button
            key={column}
            type="button"
            className={`deck-table-heading${part ? ' deck-table-heading-sorted' : ''}`}
            aria-sort={part ? (part.direction === 'asc' ? 'ascending' : 'descending') : 'none'}
            onClick={() => onPress(column)}
            data-testid={`deck-table-heading-${column}`}
          >
            {label} <span aria-hidden="true">{arrow}</span>
          </button>
        )
      })}
    </div>
  )
}
