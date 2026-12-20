// How the week's grid is sized to what it holds, so that the title of every event of the hours is whole (wrapped inside its box, nothing cut): the narrowest day that does it, and when
// even a day as wide as the frame cannot (a phone), the taller half hour that does. Found by drawing the grid at a size and looking at it (the boxes' heights come from their times and the
// screen's height, so the size cannot be worked out from the titles alone). The day's width is the CSS variable `--deck-week-day-px` and the half hour's height `--deck-week-slot-px`, both of
// the grid's host, and FullCalendar is asked to measure its tables again after each change (its own `dayMinWidth` is of its paid scroll-grid plugin, so it is not used).
// Called by `WeekGrid.jsx` after the events are drawn and when the size of the screen changes.

import { setFrameHeight } from './weekZoom.js'

const DAY_WIDTH_VAR = '--deck-week-day-px'
const SLOT_HEIGHT_VAR = '--deck-week-slot-px'
// A half hour is never made taller than this: a title that is still cut at that (many events at the same time) is cut, not given a screen of its own.
const SLOT_MAX_PX = 320
// The sizes are found to within this much.
const WIDTH_PRECISION_PX = 16
const HEIGHT_PRECISION_PX = 4
// What a sub-pixel rounding of a box may add.
const TOLERANCE_PX = 1
// FullCalendar draws a new size over a few frames: this many are waited for before the grid is read again.
const SETTLE_FRAMES = 3
// The boxes of the events are placed a little after they are drawn: this many frames are waited for them, and a fit is made again (up to this many times) while a title is still cut at its end.
const PLACE_FRAMES_MAX = 30
const ROUNDS_MAX = 3
// The hours column's width when the grid does not say it.
const AXIS_FALLBACK_PX = 48

const nextFrame = () => new Promise((resolve) => requestAnimationFrame(resolve))

/** True when the title of a timed event is cut by its box (its text is wider or taller than the element, or the element stands past the box). */
function isTitleCut(event) {
  const title = event.querySelector('.fc-event-title')
  if (!title) return false
  const box = event.getBoundingClientRect()
  const own = title.getBoundingClientRect()
  return title.scrollWidth - title.clientWidth > TOLERANCE_PX
    || title.scrollHeight - title.clientHeight > TOLERANCE_PX
    || own.right - box.right > TOLERANCE_PX
    || own.bottom - box.bottom > TOLERANCE_PX
    || box.left - own.left > TOLERANCE_PX
}

/**
 * Draw the week at the sizes given (a width of a day, a height of a half hour; null leaves what the stylesheet gives) and say whether every title of its timed events is whole.
 * FullCalendar places the boxes from the rows it measured when its tables last changed in width, so a new height of the half hour is followed by a width one pixel off and back.
 */
async function isWholeAt(calendar, host, { width = null, slot = null }) {
  if (width !== null) host.style.setProperty(DAY_WIDTH_VAR, `${width}px`)
  if (slot !== null) {
    host.style.setProperty(SLOT_HEIGHT_VAR, `${slot}px`)
    host.style.setProperty(DAY_WIDTH_VAR, `${width + 1}px`)
    calendar.updateSize()
    await nextFrame()
    host.style.setProperty(DAY_WIDTH_VAR, `${width}px`)
  }
  calendar.updateSize()
  for (let frame = 0; frame < SETTLE_FRAMES; frame += 1) await nextFrame()
  return !timedEvents(host).some(isTitleCut)
}

const timedEvents = (host) => [...host.querySelectorAll('.fc-timegrid-event')]

/** Wait until every timed event has a box with a height (they are placed in time after they are drawn, and a title is measured against that box). */
async function waitForBoxes(host) {
  for (let frame = 0; frame < PLACE_FRAMES_MAX; frame += 1) {
    if (timedEvents(host).every((event) => event.getBoundingClientRect().height > 0)) return
    await nextFrame()
  }
}

/** The narrowest size in `[low, high]` at which `isWhole` holds, found by halving (`high` is taken as given to hold); the sizes are asked for in order, as the grid is drawn at each. */
async function narrowestWhole(low, high, precision, isWhole, isStale) {
  let narrow = low
  let wide = high
  while (wide - narrow > precision && !isStale()) {
    const middle = Math.round((narrow + wide) / 2)
    if (await isWhole(middle)) wide = middle
    else narrow = middle
  }
  return wide
}

/** One search for the size (see `fitWeekSize`): the day first, then, when a day as wide as the frame cuts a title, the half hour. */
async function searchSize(calendar, host, isStale) {
  host.style.removeProperty(DAY_WIDTH_VAR)
  host.style.removeProperty(SLOT_HEIGHT_VAR)
  // The grid is fitted in the frame it is drawn in at zoom 1: a frame taller than the hours stretches the half hours, and the fit would take that height for the grid's own,
  // then the frame is made as tall as the hours and the boxes shrink under titles that were whole.
  setFrameHeight(host.parentElement, 1)
  calendar.updateSize()
  for (let frame = 0; frame < SETTLE_FRAMES; frame += 1) await nextFrame()
  const narrowest = parseFloat(getComputedStyle(host).getPropertyValue(DAY_WIDTH_VAR))
  if (await isWholeAt(calendar, host, {})) return
  const frame = host.querySelector('.fc-view-harness').clientWidth
  const axis = host.querySelector('.fc-timegrid-axis')?.getBoundingClientRect().width || AXIS_FALLBACK_PX
  const widest = Math.max(narrowest, Math.floor(frame - axis))
  const wholeAtWidth = (width) => isWholeAt(calendar, host, { width })
  if (await wholeAtWidth(widest)) {
    const width = await narrowestWhole(narrowest, widest, WIDTH_PRECISION_PX, wholeAtWidth, isStale)
    if (!isStale()) await wholeAtWidth(width)
    return
  }
  const natural = host.querySelector('.fc-timegrid-slot-lane')?.getBoundingClientRect().height ?? SLOT_MAX_PX
  const wholeAtSlot = (slot) => isWholeAt(calendar, host, { width: widest, slot })
  if (!(await wholeAtSlot(SLOT_MAX_PX))) {
    // not even the tallest half hour holds the titles: the grid keeps its own height for it
    host.style.removeProperty(SLOT_HEIGHT_VAR)
    calendar.updateSize()
    return
  }
  const slot = await narrowestWhole(natural, SLOT_MAX_PX, HEIGHT_PRECISION_PX, wholeAtSlot, isStale)
  if (!isStale()) await wholeAtSlot(slot)
}

/**
 * Size the week held in `host` so that no title of its timed events is cut: the narrowest day from the width the stylesheet gives to the frame's width less the hours column and,
 * when a day that wide still cuts a title, the shortest half hour that does not (up to `SLOT_MAX_PX`). The search is made again (up to `ROUNDS_MAX` times) while a title is cut at its end.
 * @param {import('@fullcalendar/core').Calendar} calendar
 * @param {HTMLElement} host
 * @param {() => boolean} isStale true once a newer fit has begun, which stops this one
 */
export async function fitWeekSize(calendar, host, isStale) {
  for (let round = 0; round < ROUNDS_MAX && !isStale(); round += 1) {
    await waitForBoxes(host)
    await searchSize(calendar, host, isStale)
    if (isStale() || !timedEvents(host).some(isTitleCut)) return
  }
}

/** The scroller of the hours (the one that moves up and down). */
const hoursScroller = (host) => host.querySelector('.fc-timegrid-body')?.closest('.fc-scroller')

/**
 * Open the week where today can be read: slide it sideways so that today's column starts at the left of the frame when it is not inside it, and up or down so that the earliest event
 * of that column stands inside the hours' frame (the first event of the week when today has none). A no-op when today is not in the week.
 */
export function showToday(host) {
  const harness = host.querySelector('.fc-view-harness')
  const today = host.querySelector('.fc-col-header-cell.fc-day-today')
  if (!harness || !today) return
  const frame = harness.getBoundingClientRect()
  const column = today.getBoundingClientRect()
  if (column.left < frame.left || column.right > frame.right) harness.scrollLeft += column.left - frame.left
  const hours = hoursScroller(host)
  const events = [...host.querySelectorAll('.fc-timegrid-event')]
  const inToday = events.filter((event) => event.getBoundingClientRect().left >= column.left - TOLERANCE_PX && event.getBoundingClientRect().right <= column.right + TOLERANCE_PX)
  const earliest = (inToday.length > 0 ? inToday : events).map((event) => event.getBoundingClientRect().top).sort((a, b) => a - b)[0]
  if (hours && earliest !== undefined) hours.scrollTop += earliest - hours.getBoundingClientRect().top - TOLERANCE_PX
}
