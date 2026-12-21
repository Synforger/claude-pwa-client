// What a zoom does to the gantt's sizes: the pixels the links' lines are drawn in (the CSS draws the rest from `--deck-zoom` with the same numbers), and what it takes to see every
// row and every day in one screen. No screen, no request.

import { GANTT_ROW_PX } from './ganttRange.js'

// The least a row is drawn high (and so a bar, a title): below this a row is a line, and the CSS's `max(…px, …)` of the row says the same number.
export const ROW_MIN_PX = 6
// The title column's width at zoom 1 in a wide and in a narrow view (Gantt.css's `--gantt-title`), and the least it is drawn wide (enough for a few letters and "…", which is what a press opens the row from).
export const TITLE_PX = 268
export const TITLE_NARROW_PX = 192
export const TITLE_MIN_PX = 44
// The height of the axis of days over the rows (Gantt.css's `.deck-gantt-days`).
const AXIS_PX = 24

/** The height of a row in pixels at `zoom`. */
export const rowPxOf = (zoom) => Math.max(ROW_MIN_PX, Math.round(GANTT_ROW_PX * zoom))

/**
 * How much room the chart has over what it takes at zoom 1, along the days and down the rows: the two ratios `fitZoom` takes.
 * @param {{ width: number, height: number, days: number, dayPx: number, titlePx: number, rows: number }} sizes
 *   the room in pixels (the chart's frame and the view's height under the bar over the chart), and the chart: how many days of how many pixels each, the title column, how many rows (a heading is a row)
 */
export function ganttFitRatios({ width, height, days, dayPx, titlePx, rows }) {
  return [width / (titlePx + days * dayPx), height / (AXIS_PX + rows * GANTT_ROW_PX)]
}
