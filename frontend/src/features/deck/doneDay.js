// The day and the time a row was done, as the screens write them: in Japan's time (+09:00) whatever the time of the machine the screen is on, as the backend writes the times of its
// rows. No screen, no request. Used by `RowFacts.jsx`, `table/TableCells.jsx`, `kanbanData.js`, `ItemSheet.jsx` and `pages/` (the timeline groups its entries by this day).

const TOKYO = 'Asia/Tokyo'
const format = new Intl.DateTimeFormat('en-GB', { timeZone: TOKYO, year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' })

/** @returns {{ year: string, day: string, month: string, hour: string, minute: string } | null} the parts of an ISO time in Japan's time, null for a time that cannot be read */
function partsOf(at) {
  const time = new Date(at)
  if (!at || Number.isNaN(time.getTime())) return null
  return Object.fromEntries(format.formatToParts(time).map(({ type, value }) => [type, value]))
}

/** `12-21` (the day an ISO time falls on in Japan's time), empty for none. */
export function dayOfTime(at) {
  const parts = partsOf(at)
  return parts ? `${parts.month}-${parts.day}` : ''
}

/** `2026-12-21`, for putting days in order and for telling a day of another year. */
export function fullDayOfTime(at) {
  const parts = partsOf(at)
  return parts ? `${parts.year}-${parts.month}-${parts.day}` : ''
}

/** `12:01` (the time of day of an ISO time in Japan's time), empty for none. */
export function clockOfTime(at) {
  const parts = partsOf(at)
  return parts ? `${parts.hour}:${parts.minute}` : ''
}

/** The day a done row was done (`2026-12-21`, Japan's day), the day of the line of its record that moved it into done; a row with no such line has its last change. Empty for a row with neither. The caller says which rows are done. */
export const doneDayOf = (item) => fullDayOfTime(item.done_at || item.updated_at)
