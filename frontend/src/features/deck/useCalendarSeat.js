// What the week and the month share: the rows of the books, the tier the rows are cut by, the mode of the seat (the calendar's events or the
// days of the tasks) and the events the grid draws for it. The calendars are read only in the events mode; the tasks' days come from the rows.

import { useMemo, useState, useSyncExternalStore } from 'react'
import { useT } from '../../i18n/t.js'
import { getSnapshot as getSessionsSnapshot, subscribe as subscribeSessions } from '../../state/sessions.js'
import { hasSeveralAgents } from './tierId.js'
import { useBoard } from './useBoard.js'
import { useOpenTier } from './useOpenTier.js'
import { EVENTS, useViewMode } from './viewModeState.js'
import { toGridEvents, toTaskEvents } from './weekData.js'
import { useWeekEvents } from './useWeekEvents.js'

const DEADLINE_PREFIX = '⚑ '

const calendarNote = (status) => ({ unconnected: 'deck.week_not_connected', unreadable: 'deck.week_load_error', failed: 'deck.week_load_failed', no_tab: 'deck.week_no_tab', unknown_tab: 'deck.week_unknown_tab', no_book: 'deck.week_no_book' })[status]

/**
 * @param {'week' | 'month'} seat
 * @param {{ start: Date, end: Date }} range the days the calendars are read for (one object while the range stays, so that it is read once)
 * @returns the board's read, the open tab's tier, `mode` and `setMode`, `scopeAll` and `setScopeAll`, `withAgent`, `scope` (the tier the rows are cut
 *   by, null for all), the `calendar` read, the `events` to draw and the `note` (a key, only in the events mode) for a calendar that cannot be drawn
 */
export function useCalendarSeat(seat, range) {
  const t = useT()
  const { activeId } = useSyncExternalStore(subscribeSessions, getSessionsSnapshot)
  const open = useOpenTier()
  const [mode, setMode] = useViewMode(seat)
  const [scopeAll, setScopeAll] = useState(false)
  const board = useBoard()
  const { books, today } = board
  const inEvents = mode === EVENTS
  // Without a tab to ask for, nothing is read; the tasks' days need no calendar.
  const calendar = useWeekEvents(inEvents ? activeId : null, range)
  // Without an open tab there is no tier to cut by.
  const scope = open && !scopeAll ? open : null
  const withAgent = useMemo(() => hasSeveralAgents(books), [books])
  const events = useMemo(() => {
    if (inEvents) return toGridEvents(calendar.events, t('deck.week_no_title'))
    return today ? toTaskEvents(books, today, { deadlinePrefix: DEADLINE_PREFIX, scope }) : []
  }, [inEvents, calendar.events, books, today, scope, t])
  const note = inEvents ? calendarNote(calendar.status) : undefined
  return { ...board, open, mode, setMode, scopeAll, setScopeAll, scope, withAgent, calendar, events, note, inEvents }
}
