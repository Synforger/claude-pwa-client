// The zoom of the screens of Deck (the ones that draw a wide thing: the day, the week, the month, the gantt, the kanban; and the ones that draw a page of words: your turn and its proposals, the table, the tree, the page of a goal, a project or a milestone, the sheet of a row): the numbers (how far it goes in and out, how a button steps it,
// where the drawing is told to leave its words), and the choice each screen keeps on this device. No screen, no request; `useZoom.js` is what puts it on a screen.
// A zoom is a plain number, 1 being the size the screen had before there was a zoom; 0.5 draws everything half as large.

import { lsGet, lsSet } from '../../_common/storage.js'

export const ZOOM_KEY = 'deck.zoom'

// The smallest and the largest. The least a gantt of a hundred rows needs to stand in one phone screen is a little over a twentieth.
export const ZOOM_MIN = 0.05
export const ZOOM_MAX = 4
// One press of a button (and one step of a key) is this much bigger or smaller; it is a ratio, so that in and out undo each other.
export const ZOOM_STEP = 1.25
// The month is already the whole month in one screen at 1, so it is only drawn larger (to read the titles in the cells).
const MONTH_MIN = 1

// The screens that keep a zoom of their own, in the order of the seats. The rows under a page are drawn by the table, the tree, the kanban or the gantt, and take the zoom of that screen.
export const ZOOM_SCREENS = ['turn', 'proposals', 'today', 'week', 'month', 'table', 'tree', 'gantt', 'kanban', 'page', 'sheet']

/** How far a screen may go: `{ min, max }`. */
export const zoomRange = (screen) => ({ min: screen === 'month' ? MONTH_MIN : ZOOM_MIN, max: ZOOM_MAX })

/** `value` held inside what `screen` allows; a value that is not a number is 1. */
export function clampZoom(screen, value) {
  if (!Number.isFinite(value)) return 1
  const { min, max } = zoomRange(screen)
  return Math.min(max, Math.max(min, value))
}

/** One press: `direction` is 1 for in and -1 for out. Held inside the range, and rounded to three places so a press never adds a long tail. */
export const stepZoom = (screen, zoom, direction) => clampZoom(screen, Math.round(zoom * ZOOM_STEP ** direction * 1000) / 1000)

/** The percent a zoom is called in a button. */
export const zoomPercent = (zoom) => `${Math.round(zoom * 100)}%`

/**
 * The zoom at which a thing fits in one screen: the smallest of the ratios (the room a screen has over the room the thing takes at 1, one for each direction), and not
 * above 1, since a thing that already fits is not drawn larger to fill the room.
 * @param {string} screen
 * @param {number[]} ratios
 */
export function fitZoom(screen, ratios) {
  const finite = ratios.filter((ratio) => Number.isFinite(ratio) && ratio > 0)
  return clampZoom(screen, Math.min(1, ...finite))
}

// How much a screen draws at a zoom: all of it, the words cut short and the small marks left out, or colours and shapes with no words. The zoom is of the size the words are drawn at
// (`effective`: 1 for the size the screen had), so that a screen that was drawn large at 1 (a week on a phone, with half hours as tall as its titles need) counts its own size.
export const DETAIL_COMPACT_BELOW = 0.7
export const DETAIL_DOTS_BELOW = 0.35

/** @returns {'full' | 'compact' | 'dots'} */
export function detailOf(effective) {
  if (effective < DETAIL_DOTS_BELOW) return 'dots'
  return effective < DETAIL_COMPACT_BELOW ? 'compact' : 'full'
}

/** The zoom a screen starts at: what this device kept for it, else 1. A value that is out of the range is brought into it. */
export function readZoom(screen) {
  const saved = lsGet(ZOOM_KEY, null)
  const value = saved && typeof saved === 'object' ? saved[screen] : undefined
  return typeof value === 'number' ? clampZoom(screen, value) : 1
}

/** Keep `zoom` for `screen` on this device (the other screens' values stay). 1 is not kept: it is what a screen starts at. */
export function writeZoom(screen, zoom) {
  const saved = lsGet(ZOOM_KEY, null)
  const all = saved && typeof saved === 'object' ? { ...saved } : {}
  if (zoom === 1) delete all[screen]
  else all[screen] = zoom
  lsSet(ZOOM_KEY, all)
}
