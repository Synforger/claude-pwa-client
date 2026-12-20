// Where the title of a row stands among the days when a narrow view writes it beside the bar (no title column). A title never leaves the days: it has the
// room of the columns on one side of the bar, and a bar that leaves no side room enough for it (it runs most of the way across the days) carries its title on itself.
// The sizes below are the ones of zoom 1 (`--deck-zoom` of Gantt.css): a zoom scales the words and the least width of a day. A title is also always read: the CSS holds it at the edge of what is seen (the left edge, and the right edge too for a title before its bar) when the days are moved
// past its place, and on the first screen a title after its bar is not set where it would stand beyond the right edge. No screen, no request.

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
// The least of a title after its bar that is to be seen on the first screen: its name tag and enough of its words to tell it from the rows beside it.
const SEEN_MIN_PX = 120
// Where no side holds the title and the bar is too short to carry it (the title on it would hide the bar), the title is set after the bar all the same, if this much of it is seen.
const SEEN_LEAST_PX = 60
// What of a bar stays seen beside the title it carries.
const BAR_LEFT_PX = 24

// The zoom's floor under the words (Gantt.css: `max(6px, 12px * zoom)`), as a factor of the 12px they are drawn at zoom 1.
const WORDS_MIN_SCALE = 6 / 12

/** How much the zoom scales what stands beside a bar: its words, the name tag and the marks are drawn at the zoom with a floor under the words. */
export const wordsScale = (zoom) => Math.max(WORDS_MIN_SCALE, zoom)

const isWide = (char) => char.charCodeAt(0) >= 0x2e80

/** The width of `text` in pixels at 12px, a full-width character counted whole (an estimate: the layout is not asked). */
export const textPx = (text) => [...text].reduce((sum, char) => sum + (isWide(char) ? WIDE_PX : NARROW_PX), 0)

/**
 * The room a row's title wants beside its bar, in pixels: its chrome, its words (up to the width the title is cut at) and its tag, if the row has one.
 * @param {string} title
 * @param {string} tag the tag's words, `''` for a row with no tag
 */
export function wantedPx(title, tag, zoom = 1) {
  const tagPx = tag ? GAP_PX + TAG_CHROME_PX + textPx(tag) * TAG_SCALE : 0
  return (TITLE_CHROME_PX + Math.min(textPx(title), TITLE_MAX_PX) + tagPx) * wordsScale(zoom)
}

/** The room a title may be cut down to beside a bar: the chrome and `TITLE_MIN_PX` of words, and the tag in full. */
export function leastPx(title, tag, zoom = 1) {
  const tagPx = tag ? GAP_PX + TAG_CHROME_PX + textPx(tag) * TAG_SCALE : 0
  return (TITLE_CHROME_PX + Math.min(textPx(title), TITLE_MIN_PX) + tagPx) * wordsScale(zoom)
}

/**
 * Where the title of a row stands: `side` `after` (from the day after the bar's last) or `before` (ending at the bar's first), `at` the place of the day it is set
 * against, or `over` (on the bar, from its first day, `from` and `to` its places).
 * A side is taken when its columns, at the least width of a day, hold the title whole; failing that the side that holds the most, when it holds the least a title
 * may be cut down to; failing that, the bar when it is long enough to carry the title, else after the bar, cut by the edge of what is seen. A side after the bar is not taken when its title would stand beyond what the first screen shows (`viewPx` wide, 0 when it is
 * not measured), since that is where the title is not seen: a title before its bar is held at the right edge by the CSS, one on the bar at the left.
 * @param {import('./ganttRows.js').GanttRow} row
 * @param {ReturnType<import('./ganttRange.js').rangeOf>} range
 * @param {string} tag the words of the row's tag
 * @param {number} viewPx the width of what is seen of the days at the first, 0 when it is not known
 * @param {number} zoom the zoom of the gantt (`--deck-zoom`): the days are drawn `dayPx` wide times it at the least, and the words at it
 * @returns {{ side: 'after' | 'before' | 'over', at: number, from?: number, to?: number, edge: 'before' | 'after' | null }}
 */
export function inlinePlace(row, range, tag, viewPx = 0, zoom = 1) {
  const { bar } = row
  if (!bar) return { side: 'after', at: range.todayAt, edge: null }
  if (bar.edge === 'before') return { side: 'after', at: 0, edge: 'before' }
  if (bar.edge === 'after') return { side: 'before', at: range.days.length - 1, edge: 'after' }
  const lastAt = range.days.length - 1
  // The days are drawn `dayPx` times the zoom wide at the least, and as wide as the view where the view is wider than that.
  const dayPx = Math.max(range.dayPx * zoom, viewPx / range.days.length)
  const room = { after: (lastAt - bar.to) * dayPx, before: bar.from * dayPx }
  const at = { after: bar.to, before: bar.from }
  const seenMin = SEEN_MIN_PX * wordsScale(zoom)
  const seen = (side) => side === 'before' || viewPx <= 0 || (bar.to + 1) * dayPx + GAP_PX + seenMin <= viewPx
  const order = bar.tagSide === 'before' ? ['before', 'after'] : ['after', 'before']
  const wanted = wantedPx(row.item.title, tag, zoom)
  const whole = order.find((side) => room[side] >= wanted && seen(side))
  if (whole) return { side: whole, at: at[whole], edge: null }
  const usable = order.filter(seen)
  const most = usable.reduce((best, side) => (best === null || room[side] > room[best] ? side : best), null)
  if (most && room[most] >= leastPx(row.item.title, tag, zoom)) return { side: most, at: at[most], edge: null }
  // The bar carries the title when it is long enough for it to leave some of the bar seen; a short bar keeps its title beside it, after it, cut by the edge where it must be.
  const barPx = (bar.to - bar.from + 1) * dayPx
  const afterSeen = (bar.to + 1) * dayPx + GAP_PX + SEEN_LEAST_PX * wordsScale(zoom) <= viewPx
  if (barPx < wanted + BAR_LEFT_PX && afterSeen) return { side: 'after', at: bar.to, edge: null }
  return { side: 'over', at: bar.from, from: bar.from, to: bar.to, edge: null }
}
