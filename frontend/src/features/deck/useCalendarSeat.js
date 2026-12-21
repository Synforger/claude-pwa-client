// What the three views of the calendar seat (today, the week, the month) share: the rows of the books the split lets through (machine, company or personal, tier), the events of
// the calendars of the books it lets through (each with the small tag of its book when there are several), the days of the tasks the grid draws and the tasks beside it (under it on a narrow screen), which follow the days the grid shows. The calendars are read for the
// range the view gives; the tasks need no read of their own.

import { useCallback, useMemo, useState } from 'react'
import { useT } from '../../i18n/t.js'
import { calendarRows, shownRange } from './calendarRows.js'
import { labelOr } from './labelOr.js'
import { useDisplay } from './displayState.js'
import { TODAY } from './seatState.js'
import { ALL, HERE, agentChoices, flatBooks, machineChoice, machineNames, resolveScope, shownBooks, splitBooks } from './splitScope.js'
import { useSplit } from './splitState.js'
import { hasSeveralAgents } from './tierId.js'
import { useBoard } from './useBoard.js'
import { dueKindText } from './dueKind.js'
import { toGridEvents, toTaskEvents } from './weekData.js'
import { useWeekEvents } from './useWeekEvents.js'

const DEADLINE_PREFIX = '⚑ '
const NO_ROWS = { sections: [], count: 0, questionCount: 0 }

/** What the days of the tasks are called: today (with the late rows), a day other than today, the week or the month. */
const scopeKeyOf = (seat, lateOn) => (seat === TODAY ? (lateOn ? 'today' : 'day') : seat)

const calendarNote = (status) => ({ unconnected: 'deck.week_not_connected', unreadable: 'deck.week_load_error', failed: 'deck.week_load_failed' })[status]

/**
 * @param {'today' | 'week' | 'month'} seat
 * @param {{ start: Date, end: Date }} range the days the calendars are read for (one object while the range stays, so that it is read once)
 * @returns the board's read, `withAgent`, `calendar` (the read of the calendars), `events` (the calendars' events and the days of the tasks, in
 *   FullCalendar's form), `rows` (the tasks beside the grid), `shown` (the days they are for, null before the board is read), `showDay` (what the
 *   grid calls with the day it starts with), `scopeKey` (what the days are called: `today`, `day` for another day than today, `week` or `month`)
 *   and `note` (a key) for a calendar that cannot be drawn
 */
export function useCalendarSeat(seat, range) {
  const t = useT()
  const board = useBoard()
  const { books: ownBooks, machines, peers, today } = board
  const { split } = useSplit()
  const { showProvisional } = useDisplay()
  const [shownDay, showDay] = useState(null)
  const calendar = useWeekEvents(range)
  // The split's first two steps cut the books (the other machines' too, read only); its tier step cuts the tasks. An event of a calendar belongs to a book of this machine, not
  // to a tier, so the tier step leaves the events alone.
  const names = machineNames(peers)
  const left = useMemo(() => splitBooks(ownBooks, machines, split, names.length > 0 ? names : machines.map((block) => block.machine)), [ownBooks, machines, split, names])
  const books = useMemo(() => shownBooks(left.books, left.machines), [left])
  const agents = useMemo(() => agentChoices(ownBooks, machines), [ownBooks, machines])
  const tier = useMemo(() => resolveScope(split, flatBooks(left), agents), [split, left, agents])
  const withAgent = useMemo(() => hasSeveralAgents(flatBooks({ books: ownBooks, machines })), [ownBooks, machines])
  const machine = machineChoice(split, names)
  const cuts = (machine !== ALL && machine !== HERE) || split.kind !== ALL
  const shownEvents = useMemo(() => {
    if (!cuts) return calendar.events
    const kept = new Set(left.books.map((book) => book.name))
    return calendar.events.filter((event) => kept.has(event.book))
  }, [calendar.events, cuts, left])
  const shown = useMemo(() => {
    const day = shownDay ?? today
    return day ? shownRange(seat, day) : null
  }, [seat, shownDay, today])
  // Today lists what is late too, on the day it is today and not on another day the screen has moved to.
  const lateOn = seat === TODAY && shown?.from === today ? today : null
  const rows = useMemo(
    () => (shown ? calendarRows(books, { range: shown, tier, lateOn, showProvisional }) : NO_ROWS),
    [books, shown, tier, lateOn, showProvisional],
  )
  const severalBooks = calendar.books.length > 1
  const bookTag = useCallback((book) => (severalBooks ? labelOr(t, `deck.book_${book}`, book) : null), [severalBooks, t])
  const events = useMemo(() => [
    ...toGridEvents(shownEvents, t('deck.week_no_title'), bookTag),
    ...(today ? toTaskEvents(books, today, { deadlinePrefix: DEADLINE_PREFIX, tier, showProvisional, dueNote: (item) => dueKindText(item, t) }) : []),
  ], [shownEvents, bookTag, books, today, tier, showProvisional, t])
  const scopeKey = scopeKeyOf(seat, lateOn)
  return { ...board, withAgent, calendar, events, rows, shown, showDay, scopeKey, note: calendarNote(calendar.status) }
}
