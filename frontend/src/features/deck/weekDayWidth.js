// The width of a day of the week's grid, made from what the week holds: the narrowest width at which the title of every event of the hours is whole (wrapped inside its box, nothing cut),
// found by drawing the grid at a width and looking at it (the boxes' heights come from their times and from the height of the screen, so the width cannot be worked out from the titles alone).
// The width is the CSS variable `--deck-week-day-px` of the grid's host, which `Week.css` makes the width of the week (the grid slides sideways when that is wider than the screen; FullCalendar's own
// `dayMinWidth` is of its paid scroll-grid plugin, so it is not used), and FullCalendar is asked to measure its tables again after each change. Called by `WeekGrid.jsx` after the events are drawn
// and when the screen's height changes.

const DAY_WIDTH_VAR = '--deck-week-day-px'
// The widest a day is: a title that is still cut at that (many events at the same time) is cut, not given a screen of its own. The narrowest is what `Week.css` gives the variable.
const DAY_MAX_PX = 960
// The width is found to within this much.
const PRECISION_PX = 16
// What a sub-pixel rounding of a box may add.
const TOLERANCE_PX = 1
// FullCalendar draws a new width over a few frames: this many are waited for before the grid is read again.
const SETTLE_FRAMES = 3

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

/** Draw the week at `width` per day and say whether every title of its timed events is whole. */
async function isWholeAt(calendar, host, width) {
  host.style.setProperty(DAY_WIDTH_VAR, `${width}px`)
  calendar.updateSize()
  for (let frame = 0; frame < SETTLE_FRAMES; frame += 1) await nextFrame()
  return ![...host.querySelectorAll('.fc-timegrid-event')].some(isTitleCut)
}

/**
 * Give the days of the week held in `host` the narrowest width (from the one `Week.css` gives a day to `DAY_MAX_PX`) at which no title of its timed events is cut.
 * @param {import('@fullcalendar/core').Calendar} calendar
 * @param {HTMLElement} host
 * @param {() => boolean} isStale true once a newer fit has begun, which stops this one
 */
export async function fitDayWidth(calendar, host, isStale) {
  host.style.removeProperty(DAY_WIDTH_VAR)
  let narrow = parseFloat(getComputedStyle(host).getPropertyValue(DAY_WIDTH_VAR))
  if (await isWholeAt(calendar, host, narrow)) return
  let wide = narrow * 2
  while (wide < DAY_MAX_PX && !isStale() && !(await isWholeAt(calendar, host, wide))) {
    narrow = wide
    wide *= 2
  }
  wide = Math.min(wide, DAY_MAX_PX)
  while (wide - narrow > PRECISION_PX && !isStale()) {
    const middle = Math.round((narrow + wide) / 2)
    if (await isWholeAt(calendar, host, middle)) wide = middle
    else narrow = middle
  }
  if (!isStale()) await isWholeAt(calendar, host, wide)
}

/** Slide the week sideways so that today's column starts at the left of the frame, when it is not inside it (a no-op when today is not in the week). */
export function showToday(host) {
  const harness = host.querySelector('.fc-view-harness')
  const today = host.querySelector('.fc-col-header-cell.fc-day-today')
  if (!harness || !today) return
  const frame = harness.getBoundingClientRect()
  const column = today.getBoundingClientRect()
  if (column.left < frame.left || column.right > frame.right) harness.scrollLeft += column.left - frame.left
}
