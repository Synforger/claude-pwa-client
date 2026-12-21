// One book in the list: its name over its one tree, goals down to subtasks. A drag among brothers asks the backend to put them in
// the new order; when it refuses, the book is read again and the operator is told. The order sent is the one of every child of the
// parent in the book: brothers that are folded, hidden or left out by the tier keep the places they have. The writes that are not a drag (closing a
// goal, moving a deadline) open their window here, over the book's list.

import { machineLabel } from './agentNames.js'
import { useCallback, useMemo } from 'react'
import { orderAfterDrag, siblingIds } from './boardData.js'
import { reorderRows } from './boardReader.js'
import { labelOr } from './labelOr.js'
import { ListContext } from './ListContext.js'
import ListNode from './ListNode.jsx'
import MilestoneBand from './MilestoneBand.jsx'
import { milestoneLines } from './milestoneData.js'
import { brothersInView, ROOT } from './listTree.js'
import RowWriteDialog from './RowWriteDialog.jsx'
import { useRowDrag } from './useRowDrag.js'
import { useRowWrite } from './useRowWrite.js'

/** What a book that sends no working children has of them. */
const NONE = Object.freeze({})

/** Where the dragged row would land: before the brother at its index, else after the last. */
function landingOf(nodes, drag) {
  if (!drag) return null
  const brothers = brothersInView(nodes, drag.parent).filter((node) => node.item.id !== drag.id)
  if (drag.index < brothers.length) return { id: brothers[drag.index].item.id, side: 'before' }
  return brothers.length > 0 ? { id: brothers[brothers.length - 1].item.id, side: 'after' } : null
}

/** @param {{ book: object, note?: string, readOnly?: boolean }} props `note` is what stands beside the book's name (what the tree is made of and what it keeps out); `readOnly`: the book is another machine's (`book.machine`), read here and never written: no handle, no write window; `milestones` are the milestones the view shows (milestoneData.js), drawn over the goals */
export default function BookSection({ book, facts, nodes, milestones = [], note = '', today, withAgent, canDrag, toggle, onProblem, onRefused, t, readOnly = false }) {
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
  const write = useRowWrite({ book: book.name, reload: onRefused })
  const dropAt = useMemo(() => landingOf(nodes, drag), [nodes, drag])
  const milestonesOf = useMemo(() => milestoneLines(book).milestonesOf, [book])
  const shared = useMemo(
    () => ({
      t, today, withAgent, facts, advice: book.health_advice,
      workingChildren: book.working_children || NONE, handlers, canDrag: canDrag && !readOnly, readOnly, drag, dropAt, toggle,
      ask: readOnly ? undefined : write.ask, milestonesOf,
    }),
    [t, today, withAgent, facts, book.health_advice, book.working_children, handlers, canDrag, readOnly, drag, dropAt, toggle, write.ask, milestonesOf],
  )

  if (nodes.length === 0 && milestones.length === 0) return null
  return (
    <section className="deck-group deck-list-book" data-drag-container data-testid="deck-list-book" data-book={book.name} data-machine={readOnly ? book.machine : undefined}>
      <div className="deck-group-title" data-testid="deck-list-book-name">
        {readOnly && <span className="deck-tag deck-tag-machine" data-testid="deck-list-machine">{machineLabel(book.machine)}</span>}
        {labelOr(t, `deck.book_${book.name}`, book.name)}
        {note && <span className="deck-book-note" data-testid="deck-list-book-note">{note}</span>}
      </div>
      <ListContext.Provider value={shared}>
        {milestones.length > 0 && <MilestoneBand rows={milestones} />}
        {nodes.map((node) => <ListNode key={node.item.id} node={node} />)}
      </ListContext.Provider>
      {!readOnly && <RowWriteDialog write={write} t={t} />}
    </section>
  )
}
