// What pressing an event of the grid of the week, today or the month does: the event of a calendar opens its sheet, the day of a row (its due day or its deadline) opens the
// sheet of the row. Given to FullCalendar as its `eventClick` by `WeekGrid.jsx` and `MonthGrid.jsx`.

import { openEventSheet, openRow } from './sheetState.js'

/** @param {{ event: { extendedProps: { row?: { book: string, id: number, machine?: string, open_url?: string }, calendarEvent?: object } } }} press what FullCalendar gives for a press */
export function pressEvent({ event }) {
  const { row, calendarEvent } = event.extendedProps
  if (row) openRow(row)
  else if (calendarEvent) openEventSheet(calendarEvent)
}
