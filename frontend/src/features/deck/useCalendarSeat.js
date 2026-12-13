// What the three views of the calendar seat (today, the week, the month) share: the rows of the books, the tiers the bar picked, the events of
// the calendars, the days of the tasks the grid draws and the tasks beside it, which follow the days the grid shows. The calendars are read for the
// range the view gives; the tasks need no read of their own.

import { useCallback, useMemo, useState, useSyncExternalStore } from 'react'
import { useT } from '../../i18n/t.js'
import { getSnapshot as getSessionsSnapshot, subscribe as subscribeSessions } from '../../state/sessions.js'
import { calendarRows, shownRange } from './calendarRows.js'
import { orderedBooks } from './rowOrder.js'
import { resolveScope } from './rowScope.js'
import { PRIORITY, TODAY, WEEK, useSeats } from './seatState.js'
import { hasSeveralAgents } from './tierId.js'
import { useBoard } from './useBoard.js'
import { toGridEvents, toTaskEvents } from './weekData.js'
import { useWeekEvents } from './useWeekEvents.js'

const DEADLINE_PREFIX = '⚑ '
const NO_ROWS = { sections: [], count: 0, questionCount: 0 }
const WEEK_DAYS = 7

/** What the days of the tasks are called: today (with the late rows), a day other than today, the few days of a narrow week, the week or the month. */
function scopeKeyOf(seat, shownDays, lateOn) {
  if (seat === TODAY) return lateOn ? 'today' : 'day'
  return seat === WEEK && shownDays && shownDays.days < WEEK_DAYS ? 'days' : seat
}

const calendarNote = (status) => ({ unconnected: 'deck.week_not_connected', unreadable: 'deck.week_load_error', failed: 'deck.week_load_failed', no_tab: 'deck.week_no_tab', unknown_tab: 'deck.week_unknown_tab', no_book: 'deck.week_no_book' })[status]

/**
 * @param {'today' | 'week' | 'month'} seat
 * @param {{ start: Date, end: Date }} range the days the calendars are read for (one object while the range stays, so that it is read once)
 * @returns the board's read, `withAgent`, `calendar` (the read of the calendars), `events` (the calendars' events and the days of the tasks, in
 *   FullCalendar's form), `rows` (the tasks beside the grid), `shown` (the days they are for, null before the board is read), `showDay` (what the
 *   grid calls with the day it starts with and how many days it shows), `scopeKey` (what the days are called: `today`, `day` for another day
 *   than today, `week`, `days` for the few days of a narrow week, or `month`) and `note` (a key) for a calendar that cannot be drawn
 */
export function useCalendarSeat(seat, range) {
  const t = useT()
  const { activeId } = useSyncExternalStore(subscribeSessions, getSessionsSnapshot)
  const board = useBoard()
  const { books, today } = board
  const { calendarScope, showProvisional } = useSeats()
  const [shownDays, setShownDays] = useState(null)
  const showDay = useCallback((day, days) => setShownDays({ day, days }), [])
  const calendar = useWeekEvents(activeId, range)
  const { tier, onlyYou } = useMemo(() => resolveScope(calendarScope, books), [calendarScope, books])
  const withAgent = useMemo(() => hasSeveralAgents(books), [books])
  const shown = useMemo(() => {
    const day = shownDays?.day ?? today
    return day ? shownRange(seat, day, shownDays?.days) : null
  }, [seat, shownDays, today])
  // Today lists what is late too, on the day it is today and not on another day the screen has moved to.
  const lateOn = seat === TODAY && shown?.from === today ? today : null
  const rows = useMemo(
    () => (shown ? calendarRows(orderedBooks(books, PRIORITY), { range: shown, tier, onlyYou, lateOn, showProvisional }) : NO_ROWS),
    [books, shown, tier, onlyYou, lateOn, showProvisional],
  )
  const events = useMemo(() => [
    ...toGridEvents(calendar.events, t('deck.week_no_title')),
    ...(today ? toTaskEvents(books, today, { deadlinePrefix: DEADLINE_PREFIX, tier, onlyYou, showProvisional }) : []),
  ], [calendar.events, books, today, tier, onlyYou, showProvisional, t])
  const scopeKey = scopeKeyOf(seat, shownDays, lateOn)
  return { ...board, withAgent, calendar, events, rows, shown, showDay, scopeKey, note: calendarNote(calendar.status) }
}
