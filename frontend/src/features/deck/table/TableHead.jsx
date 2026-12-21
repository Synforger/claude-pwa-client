// The heading line of the table: a press on a column's heading puts the rows in the order of that column (a second press turns it round), and the column that was first becomes the second.
// The place of a column in the order stands beside its name with the way it runs.

import { rankOf } from './tableSort.js'

const SUPERSCRIPT = { 1: '¹', 2: '²' }

/** @param {{ columns: string[], level: string, sort: { column: string, direction: string }[], onPress: (column: string) => void, t: Function }} props `level` is the kind of row the table lists (its title column is named "Title" for tasks and requests) */
export default function TableHead({ columns, level, sort, onPress, t }) {
  return (
    <div className="deck-table-head" data-testid="deck-table-head">
      <span />
      {columns.map((column) => {
        const rank = rankOf(sort, column)
        const part = rank ? sort[rank - 1] : null
        const arrow = part ? `${part.direction === 'asc' ? '↑' : '↓'}${sort.length > 1 ? SUPERSCRIPT[rank] : ''}` : '↕'
        return (
          <button
            key={column}
            type="button"
            className={`deck-table-heading${part ? ' deck-table-heading-sorted' : ''}`}
            aria-sort={part ? (part.direction === 'asc' ? 'ascending' : 'descending') : 'none'}
            onClick={() => onPress(column)}
            data-testid={`deck-table-heading-${column}`}
          >
            {t(column === 'name' && (level === 'task' || level === 'subtask') ? 'deck.table_column_name_task' : `deck.table_column_${column}`)} <span aria-hidden="true">{arrow}</span>
          </button>
        )
      })}
    </div>
  )
}
