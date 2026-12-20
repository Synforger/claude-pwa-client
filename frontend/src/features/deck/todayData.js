// The day a number of days after another, counted by the calendar and not by the clock. Used by the calendar's, the kanban's and the gantt's
// days. No screen, no request.

const DAY_MS = 86_400_000

/** The day `days` after `day` (YYYY-MM-DD), by the calendar and not by the clock. */
export function addDays(day, days) {
  const [year, month, date] = day.split('-').map(Number)
  const moved = new Date(Date.UTC(year, month - 1, date) + days * DAY_MS)
  return moved.toISOString().slice(0, 10)
}
