// Where the title of a row stands among the days when a narrow view writes it beside the bar (no title column). A title never leaves the days: it has the
// room of the columns on one side of the bar, and a bar that leaves no side room enough for it (it runs most of the way across the days) carries its title on itself.
// No screen, no request.

// The width a title takes at the most: `max-width: 12em` of `.deck-gantt-inline .deck-gantt-title-text` at 12px.
const TITLE_MAX_PX = 144
// A full-width character at 12px, and the other characters' mean at the same size; the tag is written at 10px.
const WIDE_PX = 12
const NARROW_PX = 6.5
const TAG_SCALE = 10 / 12
// What stands beside the words: the fold, the name tag and the state mark with their gaps; the tag's padding and border; the gap between the title and the tag; the margin at the shape.
const TITLE_CHROME_PX = 70
const TAG_CHROME_PX = 14
const GAP_PX = 6
// The least a title gets beside a bar before it is carried on the bar instead: a title cut shorter than this does not tell one row from another.
const TITLE_MIN_PX = 80

const isWide = (char) => char.charCodeAt(0) >= 0x2e80

/** The width of `text` in pixels at 12px, a full-width character counted whole (an estimate: the layout is not asked). */
export const textPx = (text) => [...text].reduce((sum, char) => sum + (isWide(char) ? WIDE_PX : NARROW_PX), 0)

/**
 * The room a row's title wants beside its bar, in pixels: its chrome, its words (up to the width the title is cut at) and its tag, if the row has one.
 * @param {string} title
 * @param {string} tag the tag's words, `''` for a row with no tag
 */
export function wantedPx(title, tag) {
  const tagPx = tag ? GAP_PX + TAG_CHROME_PX + textPx(tag) * TAG_SCALE : 0
  return TITLE_CHROME_PX + Math.min(textPx(title), TITLE_MAX_PX) + tagPx
}

/** The room a title may be cut down to beside a bar: the chrome and `TITLE_MIN_PX` of words, and the tag in full. */
export function leastPx(title, tag) {
  const tagPx = tag ? GAP_PX + TAG_CHROME_PX + textPx(tag) * TAG_SCALE : 0
  return TITLE_CHROME_PX + Math.min(textPx(title), TITLE_MIN_PX) + tagPx
}

/**
 * Where the title of a row stands: `side` `after` (from the day after the bar's last) or `before` (ending at the bar's first), `at` the place of the day it is set
 * against, or `over` (on the bar, held at the left of what is seen while the bar lasts, `from` and `to` its places).
 * A side is taken when its columns, at the least width of a day, hold the title whole; failing that the side that holds the most, when it holds the least a title
 * may be cut down to; failing that, the bar.
 * @param {import('./ganttRows.js').GanttRow} row
 * @param {ReturnType<import('./ganttRange.js').rangeOf>} range
 * @param {string} tag the words of the row's tag
 * @returns {{ side: 'after' | 'before' | 'over', at: number, from?: number, to?: number, edge: 'before' | 'after' | null }}
 */
export function inlinePlace(row, range, tag) {
  const { bar } = row
  if (!bar) return { side: 'after', at: range.todayAt, edge: null }
  if (bar.edge === 'before') return { side: 'after', at: 0, edge: 'before' }
  if (bar.edge === 'after') return { side: 'before', at: range.days.length - 1, edge: 'after' }
  const lastAt = range.days.length - 1
  const room = { after: (lastAt - bar.to) * range.dayPx, before: bar.from * range.dayPx }
  const at = { after: bar.to, before: bar.from }
  const order = bar.tagSide === 'before' ? ['before', 'after'] : ['after', 'before']
  const wanted = wantedPx(row.item.title, tag)
  const whole = order.find((side) => room[side] >= wanted)
  if (whole) return { side: whole, at: at[whole], edge: null }
  const most = order.reduce((best, side) => (room[side] > room[best] ? side : best))
  if (room[most] >= leastPx(row.item.title, tag)) return { side: most, at: at[most], edge: null }
  return { side: 'over', at: bar.from, from: bar.from, to: bar.to, edge: null }
}
