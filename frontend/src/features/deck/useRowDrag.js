// Dragging a row among its brothers, by the pointer (a mouse or a finger) on the row's handle, or by the arrow keys on the handle.
// The rows of one parent carry `data-parent` (the parent's id, or `root`) and `data-row-id`, and stand inside an element marked
// `data-drag-container` (one book); the middles of the brothers on the screen decide where the row lands (`dropIndex`). One set of
// handlers serves every row: they read which row from the handle's own row. The new order is not worked out here: `onDrop` does that.

import { useMemo, useRef, useState } from 'react'
import { dropIndex } from './boardData.js'

// Near the top or the bottom of the scrolling view a drag scrolls it, by this many px for each move of the pointer.
const EDGE_PX = 48
const SCROLL_STEP_PX = 14

const KEY_STEP = { ArrowUp: -1, ArrowDown: 1 }

const brothersOf = (container, parent) => [...container.querySelectorAll(`[data-parent="${parent}"]`)]

const middleOf = (element) => {
  const rect = element.getBoundingClientRect()
  return rect.top + rect.height / 2
}

/** The row a handle belongs to: `{ id, parent, container }`. */
function rowOf(handle) {
  const element = handle.closest('[data-row-id]')
  return { id: Number(element.dataset.rowId), parent: element.dataset.parent, container: element.closest('[data-drag-container]') }
}

/**
 * @param {{ onDrop: (drop: { parent: string, id: number, index: number, visibleIds: number[] }) => void }} options
 *   `index` counts the brothers on the screen without the dragged row; `visibleIds` are those with it, from the top.
 * @returns {{ drag: { id: number, parent: string, index: number } | null, handlers: object }} the handlers go on every handle
 */
export function useRowDrag({ onDrop }) {
  const [drag, setDrag] = useState(null)
  const current = useRef(null)

  const handlers = useMemo(() => {
    const place = ({ id, parent, container }, y) => {
      const others = brothersOf(container, parent).filter((element) => Number(element.dataset.rowId) !== id)
      current.current = { id, parent, index: dropIndex(others.map(middleOf), y) }
      setDrag(current.current)
      const view = container.closest('.deck-view')
      if (view) {
        const { top, bottom } = view.getBoundingClientRect()
        if (y < top + EDGE_PX) view.scrollBy(0, -SCROLL_STEP_PX)
        else if (y > bottom - EDGE_PX) view.scrollBy(0, SCROLL_STEP_PX)
      }
    }
    const finish = (row, dropped) => {
      const last = current.current
      current.current = null
      setDrag(null)
      if (!dropped || !last) return
      const visibleIds = brothersOf(row.container, row.parent).map((element) => Number(element.dataset.rowId))
      onDrop({ parent: row.parent, id: row.id, index: last.index, visibleIds })
    }
    return {
      onPointerDown: (event) => {
        if (event.button !== undefined && event.button !== 0) return
        event.currentTarget.setPointerCapture?.(event.pointerId)
        place(rowOf(event.currentTarget), event.clientY)
      },
      onPointerMove: (event) => {
        const row = rowOf(event.currentTarget)
        if (current.current?.id === row.id) place(row, event.clientY)
      },
      onPointerUp: (event) => finish(rowOf(event.currentTarget), true),
      onPointerCancel: (event) => finish(rowOf(event.currentTarget), false),
      onKeyDown: (event) => {
        const step = KEY_STEP[event.key]
        if (!step) return
        event.preventDefault()
        const row = rowOf(event.currentTarget)
        const brothers = brothersOf(row.container, row.parent).map((element) => Number(element.dataset.rowId))
        const index = brothers.indexOf(row.id) + step
        if (index < 0 || index >= brothers.length) return
        onDrop({ parent: row.parent, id: row.id, index, visibleIds: brothers })
      },
    }
  }, [onDrop])

  return { drag, handlers }
}
