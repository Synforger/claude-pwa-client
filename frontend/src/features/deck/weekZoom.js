// What a zoom does to the week's and the day's grid (`WeekGrid.jsx`): the grid is drawn at the sizes `weekDayWidth.js` found for whole titles (a width of a day, a height of a half hour)
// times the zoom, and FullCalendar is asked to measure again after each change; and what it takes to see every day and every hour in one screen. No request.
// The zoom is the CSS variable `--deck-zoom` that `useZoom.js` writes on the grid's wrapper; the stylesheet (Week.css) multiplies the two sizes by it.

import { ZOOM_VAR } from './useZoom.js'
import { roomUnder } from './zoomRoom.js'

const FRAME_VAR = '--deck-week-frame-px'
const AXIS_WIDTH_VAR = '--deck-week-axis-px'
const DAY_WIDTH_VAR = '--deck-week-day-px'
const SLOT_HEIGHT_VAR = '--deck-week-slot-px'
// A half hour's height when the fit left it alone (Week.css's default), and the narrowest a day is drawn (the CSS's `--deck-week-day-px` before the fit): the sizes of zoom 1 that no fit made larger.
export const SLOT_DEFAULT_PX = 18
export const DAY_DEFAULT_PX = 120
// The half hours of the grid (7:00 to 22:00) and the days of the week.
const SLOTS = 30
const DAYS = 7
const AXIS_FALLBACK_PX = 48
// FullCalendar draws a new size over a few frames: this many are waited for.
const SETTLE_FRAMES = 3
// The most times the frame is made again for what stands over the hours.
const FRAME_ROUNDS_MAX = 3
// FullCalendar places the boxes from the sizes it measured when its tables last changed in width, so a new size is followed by one a thousandth off and back.
const NUDGE = 1.002

const nextFrame = () => new Promise((resolve) => requestAnimationFrame(resolve))
const num = (value) => parseFloat(value) || 0
const gridOf = (wrapper) => wrapper?.querySelector('.deck-week-grid') ?? null

/** The sizes the fit left for zoom 1: a width of a day and a height of a half hour. */
function baseSizes(host) {
  return { day: num(getComputedStyle(host).getPropertyValue(DAY_WIDTH_VAR)) || DAY_DEFAULT_PX, slot: num(host.style.getPropertyValue(SLOT_HEIGHT_VAR)) || SLOT_DEFAULT_PX }
}

/**
 * The zoom of the size the words are drawn at (what `data-zoom-detail` is told from): the zoom times how much larger than the stylesheet's own sizes the fit had to make the grid,
 * so that a week on a phone (half hours as tall as its titles need) is not taken for a small one at 1.
 * @param {HTMLElement | null} wrapper the element `useZoom` writes on
 */
export function weekEffective(wrapper, zoom) {
  const host = gridOf(wrapper)
  if (!host) return zoom
  const { day, slot } = baseSizes(host)
  return zoom * Math.max(1, day / DAY_DEFAULT_PX, slot / SLOT_DEFAULT_PX)
}

/** The scroller of the hours (the one that moves up and down). */
const hoursScroller = (host) => host.querySelector('.fc-timegrid-body')?.closest('.fc-scroller')

/** What stands in the grid's frame that is not the hours: the toolbar, the heads of the days and the all-day row. */
const chromeOf = (host, hours) => host.offsetHeight - hours.clientHeight

/**
 * With the tasks under the grid (a narrow screen) the frame of the grid is as tall as its hours at the zoom, up to a screen of its own (Week.css's `--deck-week-frame-px`), so that a grid
 * zoomed out is a small grid in the page and not the same tall frame with its rows spread over it. Written on the wrapper; the stylesheet reads it only for the stacked layout.
 * @param {HTMLElement | null} wrapper
 * @param {number} zoom
 * @returns {boolean} whether the frame's height changed
 */
export function setFrameHeight(wrapper, zoom) {
  const host = gridOf(wrapper)
  const hours = host && hoursScroller(host)
  if (!host || !hours) return false
  const { slot } = baseSizes(host)
  const next = `${Math.round(chromeOf(host, hours) + SLOTS * slot * zoom)}px`
  const changed = wrapper.style.getPropertyValue(FRAME_VAR) !== next
  wrapper.style.setProperty(FRAME_VAR, next)
  return changed
}

/**
 * How much room the grid has over what it takes at zoom 1, across the days (the week only) and down the hours: the ratios `fitZoom` takes.
 * @param {HTMLElement | null} wrapper
 * @param {boolean} oneDay the grid is the one day of the today view
 * @param {boolean} stacked the tasks stand under the grid: the room down is what the screen shows of the page under the toolbar of the grid, not the frame the grid is in
 */
export function weekFitRatios(wrapper, oneDay, stacked) {
  const host = gridOf(wrapper)
  const hours = host && hoursScroller(host)
  if (!host || !hours) return []
  const { day, slot } = baseSizes(host)
  const view = wrapper.closest('.deck-view')
  const room = stacked && view ? roomUnder(view, wrapper, null) - chromeOf(host, hours) : hours.clientHeight
  const ratios = [room / (SLOTS * slot)]
  if (!oneDay) {
    const frame = host.querySelector('.fc-view-harness')?.clientWidth ?? 0
    // the hours' column as the stylesheet sizes the week by it (the width of the grid is the days plus this), not the width the column happens to be drawn at
    const axis = num(getComputedStyle(host).getPropertyValue(AXIS_WIDTH_VAR)) || AXIS_FALLBACK_PX
    ratios.push((frame - axis) / (DAYS * day))
  }
  return ratios
}

/**
 * Draw the grid again at the zoom its wrapper now has, and wait until FullCalendar has: the zoom is nudged and put back, so that it measures its tables again.
 * @param {import('@fullcalendar/core').Calendar} calendar
 * @param {HTMLElement} host the grid's element
 * @param {() => boolean} isStale true once a newer call has begun, which stops this one
 */
export async function settleWeekZoom(calendar, host, isStale) {
  const zoom = num(getComputedStyle(host).getPropertyValue(ZOOM_VAR)) || 1
  setFrameHeight(host.parentElement, zoom)
  host.style.setProperty(ZOOM_VAR, String(zoom * NUDGE))
  calendar.updateSize()
  await nextFrame()
  host.style.removeProperty(ZOOM_VAR)
  if (isStale()) return
  calendar.updateSize()
  for (let frame = 0; frame < SETTLE_FRAMES && !isStale(); frame += 1) await nextFrame()
  // What stands over the hours (the all-day row wraps in narrower days) is known only now that the grid is drawn at the zoom: the frame is made again to hold the hours, until it holds them.
  for (let round = 0; round < FRAME_ROUNDS_MAX && !isStale() && setFrameHeight(host.parentElement, zoom); round += 1) {
    calendar.updateSize()
    for (let frame = 0; frame < SETTLE_FRAMES && !isStale(); frame += 1) await nextFrame()
  }
}
