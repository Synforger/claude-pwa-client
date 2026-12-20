// "Fit" of the kanban: the largest zoom at which the whole board stands in the view (every column across, every band down). A zoom draws the board again in the room it has (the cards' words
// run on over the width the zoom leaves them), so the height is not in line with the zoom and no ratio of it gives the zoom that fits: the board is drawn at a zoom, looked at, and the zoom is
// found by halving between one that fits and one that does not (the way `weekDayWidth.js` finds the narrowest day). What is looked at is what the screen shows of a board that does not fit:
// the scroller's width past its frame and the view's height past its own.

import { NARROW_MAX_PX } from './ganttNarrow.js'
import { clampZoom, zoomRange } from './zoomState.js'

const SCREEN = 'kanban'
// The most times the zoom is halved: between the lowest zoom and the highest, this reaches a zoom within a percent of the largest that fits.
const ROUNDS_MAX = 14
// The search stops when the zoom that fits and the one that does not are this close (a ratio).
const PRECISION_RATIO = 1.004
// A board this close to its room (in pixels) fits.
const FIT_TOLERANCE_PX = 2
// A board that fits already is not drawn larger to fill the room (the same line as `fitZoom` of zoomState.js).
const LARGEST_FIT = 1
// A zoom is kept to three places, as a button's step is (`stepZoom`).
const ZOOM_PLACES = 1000
// What the view says when even the lowest zoom does not hold the board.
const SHORT = 'short'
// The board in a narrow view is as wide as this many views at zoom 1 (Kanban.css's `width: 328%`), so every column stands across at one over it.
export const NARROW_BOARD_VIEWS = 3.28

const roundedDown = (zoom) => Math.floor(zoom * ZOOM_PLACES) / ZOOM_PLACES

/**
 * Set the zoom so that the board of the kanban in `pane` stands whole in the scrolling view (`.deck-view`) that holds `pane`, as large as it can (not above 100%). A board that does not stand whole at the
 * lowest zoom is left at it and the view says `data-zoom-fit="short"`; a board that does has the mark taken away.
 * @param {HTMLElement | null} pane the kanban view (the element the zoom is written on)
 * @param {(zoom: number) => void} set puts a zoom on the screen at once (`useZoom`'s `set`)
 */
export function fitKanbanZoom(pane, set) {
  const view = pane?.closest('.deck-view')
  const scroller = pane?.querySelector('.deck-kanban-scroll')
  if (!view || !scroller) return
  const { min, max } = zoomRange(SCREEN)
  // in a narrow view the columns are swiped sideways: every one across is at most this zoom
  const widest = pane.clientWidth <= NARROW_MAX_PX ? 1 / NARROW_BOARD_VIEWS : Infinity
  const top = Math.min(max, LARGEST_FIT, widest)
  // the zoom is drawn, and the board is looked at in that drawing
  const fitsAt = (zoom) => {
    set(zoom)
    return Math.max(scroller.scrollWidth - scroller.clientWidth, view.scrollHeight - view.clientHeight) <= FIT_TOLERANCE_PX
  }
  const mark = (isShort) => {
    if (isShort) view.dataset.zoomFit = SHORT
    else delete view.dataset.zoomFit
  }
  if (fitsAt(top)) return mark(false)
  if (!fitsAt(min)) return mark(true)
  let fits = min
  let doesNot = top
  for (let round = 0; round < ROUNDS_MAX && doesNot / fits > PRECISION_RATIO; round += 1) {
    const middle = clampZoom(SCREEN, Math.sqrt(fits * doesNot))
    if (fitsAt(middle)) fits = middle
    else doesNot = middle
  }
  // what is left is a zoom looked at once more and found to fit: the one kept to its places, else the one the search found
  mark(!(fitsAt(roundedDown(fits)) || fitsAt(fits)))
}
