// The rows of one tier in one book's list, from the goals down, in the hand's order, with the tier's name over them. A drag among
// brothers asks the backend to put them in the new order; when it refuses, the book is read again and the operator is told. The order
// sent is the one of every child of the parent in the book: brothers of other tiers and hidden ones keep the places they have.

import { useCallback } from 'react'
import { orderAfterDrag, siblingIds } from './boardData.js'
import { reorderRows } from './boardReader.js'
import ListRow from './ListRow.jsx'
import { useRowDrag } from './useRowDrag.js'

const ROOT = 'root'

export default function TierSection({ book, section, rows, name, advice, onToggle, onProblem, onRefused, t }) {
  const known = new Set(book.items.map((item) => item.id))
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

  return (
    <section className="deck-list-tier" data-drag-container data-testid="deck-list-tier" data-tier={section.tier?.id ?? ''}>
      <div className="deck-tier-title" data-testid="deck-list-tier-name">{name}</div>
      <div className="deck-list-rows">
        {rows.map((row) => (
          <ListRow
            key={row.item.id}
            row={row}
            advice={advice}
            parent={parentOf(row.item)}
            isWay={section.wayIds.has(row.item.id)}
            isDragging={drag?.id === row.item.id}
            drop={dropAt && dropAt.id === row.item.id ? dropAt.side : null}
            handleProps={handlers}
            onToggle={() => onToggle(row, section.tier?.id ?? '')}
            t={t}
          />
        ))}
      </div>
    </section>
  )
}
