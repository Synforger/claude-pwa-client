// Dragging a card to another column, by the pointer (a mouse or a finger) on the card's handle, or by the arrow keys on the handle. The cells
// of the board carry `data-kanban-cell`, `data-band` (the project's band) and `data-state` (the column); the cell under the pointer is where the
// card lands. What a drop means (a move, a refusal, nothing) is not worked out here: `onDrop` does that.

import { useCallback, useRef, useState } from 'react'
import { COLUMNS } from './kanbanData.js'

// Near an edge of the scrolling view a drag scrolls it, by this many px for each move of the pointer.
const EDGE_PX = 48
const SCROLL_STEP_PX = 14

const KEY_STEP = { ArrowLeft: -1, ArrowRight: 1 }

/** The cell under a point: `{ band, state }`, null over anything else. */
function cellAt(x, y) {
  const cell = document.elementFromPoint?.(x, y)?.closest?.('[data-kanban-cell]')
  return cell ? { band: cell.dataset.band, state: cell.dataset.state } : null
}

/** Scroll the views round a drag when the pointer is near their edge: the board sideways (a narrow screen holds one column) and the screen up and down. */
function scrollNear(handle, x, y) {
  const sideways = handle.closest('.deck-kanban-scroll')
  if (sideways) {
    const { left, right } = sideways.getBoundingClientRect()
    if (x < left + EDGE_PX) sideways.scrollBy(-SCROLL_STEP_PX, 0)
    else if (x > right - EDGE_PX) sideways.scrollBy(SCROLL_STEP_PX, 0)
  }
  const view = handle.closest('.deck-view')
  if (view) {
    const { top, bottom } = view.getBoundingClientRect()
    if (y < top + EDGE_PX) view.scrollBy(0, -SCROLL_STEP_PX)
    else if (y > bottom - EDGE_PX) view.scrollBy(0, SCROLL_STEP_PX)
  }
}

/**
 * @param {{ onDrop: (card: object, target: { band: string, state: string }) => void }} options
 * @returns {{ drag: { key: string, band: string, over: { band: string, state: string } | null } | null, handlersOf: (card: object) => object }}
 *   `handlersOf(card)` are the handlers of the handle of that card
 */
export function useKanbanDrag({ onDrop }) {
  const [drag, setDrag] = useState(null)
  const current = useRef(null)

  const finish = useCallback((card, dropped) => {
    const last = current.current
    current.current = null
    setDrag(null)
    if (dropped && last?.over) onDrop(card, last.over)
  }, [onDrop])

  const handlersOf = useCallback((card) => ({
    onPointerDown: (event) => {
      if (event.button !== undefined && event.button !== 0) return
      event.currentTarget.setPointerCapture?.(event.pointerId)
      current.current = { key: card.key, band: card.band, over: null }
      setDrag(current.current)
    },
    onPointerMove: (event) => {
      if (current.current?.key !== card.key) return
      current.current = { key: card.key, band: card.band, over: cellAt(event.clientX, event.clientY) }
      setDrag(current.current)
      scrollNear(event.currentTarget, event.clientX, event.clientY)
    },
    onPointerUp: () => finish(card, true),
    onPointerCancel: () => finish(card, false),
    onKeyDown: (event) => {
      const step = KEY_STEP[event.key]
      if (!step) return
      event.preventDefault()
      const state = COLUMNS[COLUMNS.indexOf(card.column) + step]
      if (state) onDrop(card, { band: card.band, state })
    },
  }), [finish, onDrop])

  return { drag, handlersOf }
}
