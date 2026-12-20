// "Fit" of the kanban: the zoom at which the whole board stands in the view (every column across, every band down). A zoom draws the board again in the room it has (the cards' words
// run on over the width the zoom leaves them), so its height is not in a straight line with the zoom: the zoom is moved towards the one that fits by measuring the drawn board a few times.

import { NARROW_MAX_PX } from './ganttNarrow.js'
import { roomUnder } from './zoomRoom.js'

// The most times it is measured; two or three are enough where the height follows the zoom, a few more where the words run on and the height is cut.
const ROUNDS_MAX = 5
// A height this close to the view's (in pixels) is fit.
const FIT_TOLERANCE_PX = 2
// The board in a narrow view is as wide as this many views at zoom 1 (Kanban.css's `width: 328%`), so every column stands across at one over it.
export const NARROW_BOARD_VIEWS = 3.28

const num = (value) => parseFloat(value) || 0
/**
 * Set the zoom so that the board of the kanban in `pane` stands whole in the scrolling view (`.deck-view`) that holds `pane`.
 * @param {HTMLElement | null} pane the kanban view (the element the zoom is written on)
 * @param {(zoom: number) => void} set puts a zoom on the screen at once (`useZoom`'s `set`)
 */
export function fitKanbanZoom(pane, set) {
  const view = pane?.closest('.deck-view')
  const board = pane?.querySelector('.deck-kanban-board')
  if (!view || !board) return
  const room = roomUnder(view, pane, pane.querySelector('.deck-kanban-bar'))
  // in a narrow view the columns are swiped sideways: every one across is at most this zoom
  const widest = pane.clientWidth <= NARROW_MAX_PX ? 1 / NARROW_BOARD_VIEWS : Infinity
  let zoom = num(pane.style.getPropertyValue('--deck-zoom')) || 1
  for (let round = 0; round < ROUNDS_MAX; round += 1) {
    const height = board.getBoundingClientRect().height
    if (height <= 0 || room <= 0) return
    if (Math.abs(height - room) <= FIT_TOLERANCE_PX && round > 0) return
    set(Math.min(widest, zoom * room / height))
    zoom = num(pane.style.getPropertyValue('--deck-zoom')) || zoom
  }
}
