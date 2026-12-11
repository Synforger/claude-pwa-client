// What the calendar draws, worked out from today's date and the events the backend gives. No screen, no request.

/** How many days are read, today included. */
export const DAYS_READ = 14
// A calendar that has no color of its own is drawn in the screen's accent color.
const NO_COLOR = '#7c6fff'
// Above this lightness (0 to 1) a color takes black text, at or below it white.
const LIGHT_FROM = 0.6

/** From the start of today to the start of the day DAYS_READ days later, in the device's time. */
export function rangeFrom(now) {
  const start = new Date(now.getFullYear(), now.getMonth(), now.getDate())
  const end = new Date(now.getFullYear(), now.getMonth(), now.getDate() + DAYS_READ)
  return { start, end }
}

/** Black or white, whichever reads on `color` (`#rrggbb`). */
export function textColorOn(color) {
  const [red, green, blue] = [1, 3, 5].map((at) => parseInt(color.slice(at, at + 2), 16) / 255)
  return 0.299 * red + 0.587 * green + 0.114 * blue > LIGHT_FROM ? '#111111' : '#ffffff'
}

/** The events as FullCalendar takes them; `noTitle` names an event that has no title. */
export function toGridEvents(events, noTitle) {
  return events.map((event) => {
    const color = event.color || NO_COLOR
    return {
      id: event.id,
      title: event.title || noTitle,
      start: event.start,
      end: event.end,
      allDay: event.all_day,
      backgroundColor: color,
      borderColor: color,
      textColor: textColorOn(color),
    }
  })
}
