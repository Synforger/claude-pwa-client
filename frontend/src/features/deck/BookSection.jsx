// The rows of one book in the list, from the goals down, in the hand's order. A drag among brothers asks the backend to put them in
// the new order; when it refuses, the book is read again and the operator is told.

import { useCallback, useMemo } from 'react'
import { orderAfterDrag, siblingIds, visibleRows } from './boardData.js'
import { reorderRows } from './boardReader.js'
import ListRow from './ListRow.jsx'
import { labelOr } from './labelOr.js'
import { useRowDrag } from './useRowDrag.js'

const ROOT = 'root'

export default function BookSection({ book, showClosed, pressed, onToggle, onProblem, onRefused, t }) {
  const rows = useMemo(() => visibleRows(book.items, { showClosed, pressed }), [book.items, showClosed, pressed])
  const known = useMemo(() => new Set(book.items.map((item) => item.id)), [book.items])
  // A row whose parent is not among the rows stands with the goals.
  const parentOf = (item) => String(known.has(item.parent_id) ? item.parent_id : ROOT)

  const onDrop = useCallback(async ({ parent, id, index, visibleIds }) => {
    const parentId = parent === ROOT ? null : Number(parent)
    const ids = orderAfterDrag(siblingIds(book.items, parentId), visibleIds, id, index)
    if (!ids) return
    const refusal = await reorderRows({ book: book.name, parentId, ids })
    if (refusal) {
      onProblem(refusal)
      onRefused()
    }
  }, [book.items, book.name, onProblem, onRefused])

  const { drag, handlers } = useRowDrag({ onDrop })
  // The mark of where the dragged row will land: before the brother at `index`, or after the last one.
  const brothers = drag ? rows.filter((row) => row.item.id !== drag.id && parentOf(row.item) === drag.parent) : []
  const dropAt = drag ? (drag.index < brothers.length ? { id: brothers[drag.index].item.id, side: 'before' } : brothers.length > 0 ? { id: brothers[brothers.length - 1].item.id, side: 'after' } : null) : null

  if (rows.length === 0) return null
  return (
    <section className="deck-group deck-list-book" data-drag-container data-testid="deck-list-book" data-book={book.name}>
      <div className="deck-group-title" data-testid="deck-list-book-name">{labelOr(t, `deck.book_${book.name}`, book.name)}</div>
      <div className="deck-list-rows">
        {rows.map((row) => {
          const parent = parentOf(row.item)
          return (
            <ListRow
              key={row.item.id}
              row={row}
              advice={book.health_advice}
              parent={parent}
              isDragging={drag?.id === row.item.id}
              drop={dropAt && dropAt.id === row.item.id ? dropAt.side : null}
              handleProps={handlers}
              onToggle={() => onToggle(book.name, row)}
              t={t}
            />
          )
        })}
      </div>
    </section>
  )
}
