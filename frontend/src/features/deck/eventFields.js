// The fields of the sheet of an event of a calendar: everything `GET /deck/operator/calendar` gives of it (title, when, whole day or not, the book it is of and
// its colour, its id). A place, a description and the guests are not read from the calendar by this machine (`docs/reference/calendar.md`), so there is nothing of
// them to show. No screen, no request. Used by `EventSheet.jsx`.

const DAY_MS = 86_400_000
const pad = (value) => String(value).padStart(2, '0')
// A day is written without its year for this year, as the sheet of a row writes a time (`recordLines.js`).
const dayOf = (time, now) => `${time.getFullYear() === now.getFullYear() ? '' : `${time.getFullYear()}/`}${time.getMonth() + 1}/${time.getDate()}`
const clockOf = (time) => `${pad(time.getHours())}:${pad(time.getMinutes())}`

/** A date `YYYY-MM-DD` as a day of the device's time (midnight). */
const dateOnly = (text) => {
  const [year, month, day] = text.split('-').map(Number)
  return new Date(year, month - 1, day)
}

/**
 * When an event is, as one line: a whole day or days as dates (the end a calendar gives is the day after the last, which is taken back here), else the day and the
 * start, and the end (with its day when it is another day).
 * @param {{ start: string, end: string, all_day: boolean }} event
 */
export function whenText({ start, end, all_day: isAllDay }, now = new Date()) {
  if (isAllDay) {
    const first = dateOnly(start)
    const last = new Date(dateOnly(end).getTime() - DAY_MS)
    return last > first ? `${dayOf(first, now)} – ${dayOf(last, now)}` : dayOf(first, now)
  }
  const from = new Date(start)
  const to = new Date(end)
  if (Number.isNaN(from.getTime()) || Number.isNaN(to.getTime())) return `${start} – ${end}`
  const [first, last] = [dayOf(from, now), dayOf(to, now)]
  return first === last ? `${first} ${clockOf(from)} – ${clockOf(to)}` : `${first} ${clockOf(from)} – ${last} ${clockOf(to)}`
}

/**
 * @param {{ id: string, book?: string, color: string | null, title: string, start: string, end: string, all_day: boolean }} event
 * @param {{ t: Function, bookName: (book: string) => string }} words
 * @returns {import('./sheetFields.js').SheetField[]}
 */
export function eventFields(event, { t, bookName }) {
  return [
    { key: 'event_title', lines: event.title ? [event.title] : [] },
    { key: 'event_when', lines: [whenText(event)] },
    { key: 'event_all_day', lines: [t(event.all_day ? 'deck.sheet_yes' : 'deck.sheet_no')] },
    { key: 'event_book', lines: event.book ? [bookName(event.book)] : [] },
    { key: 'event_color', lines: event.color ? [event.color] : [] },
    { key: 'event_id', lines: event.id ? [event.id] : [] },
  ]
}
