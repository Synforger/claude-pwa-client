// The week's grid, drawn by FullCalendar: seven days by the hour whatever the width (the columns share the width of the view, a title is cut at its
// column's edge); the one day of the today view is the same grid with one day. It moves only inside the range that was read, and says the day it
// starts with (`onDay`) each time it moves.

import { useEffect, useRef, useSyncExternalStore } from 'react'
import { Calendar } from '@fullcalendar/core'
import jaLocale from '@fullcalendar/core/locales/ja'
import timeGridPlugin from '@fullcalendar/timegrid'
import { useT } from '../../i18n/t.js'
import { subscribe, getSnapshot } from '../../state/locale.js'
import { dayKey } from './calendarRows.js'
import { eventContent } from './eventContent.js'

const FIRST_HOUR = '07:00:00'
const LAST_HOUR = '22:00:00'
const MONDAY = 1
const SCROLL_BACK_MS = 3_600_000
// A day (and its all-day row) shows this many events and folds the rest into "+N more": a day with many rows due must not push the hours out of the grid.
const DAY_MAX_EVENTS = 3
// The head of a day of the week: the weekday and the date in a few letters, so that seven of them stand in the width of a phone.
const WEEK_HEADER = { weekday: 'short', day: 'numeric' }

/** @param {{ events: object[], range: { start: Date, end: Date }, oneDay?: boolean, onDay: (day: string) => void, onReload?: () => void }} props
    `events` are in FullCalendar's form; with `onReload` a ⟳ button stands in the toolbar; `oneDay` draws the single day of the today view. */
export default function WeekGrid({ events, range, oneDay = false, onDay, onReload }) {
  const t = useT()
  const { lang } = useSyncExternalStore(subscribe, getSnapshot)
  const hostRef = useRef(null)
  const calendarRef = useRef(null)
  // The latest reload, so that the button need not rebuild the grid when the caller's function changes.
  const reloadRef = useRef(onReload)
  const dayRef = useRef(onDay)
  useEffect(() => {
    reloadRef.current = onReload
    dayRef.current = onDay
  }, [onReload, onDay])
  const hasReload = !!onReload
  // numbers, so that reading the same range again keeps the view the operator chose
  const from = range.start.getTime()
  const to = range.end.getTime()

  useEffect(() => {
    const scroll = new Date(Date.now() - SCROLL_BACK_MS)
    const calendar = new Calendar(hostRef.current, {
      plugins: [timeGridPlugin],
      locale: lang === 'ja' ? jaLocale : 'en',
      initialView: oneDay ? 'timeGridDay' : 'timeGridWeek',
      views: { timeGridWeek: { dayHeaderFormat: WEEK_HEADER } },
      customButtons: { reload: { text: '⟳', hint: t('deck.week_reload'), click: () => reloadRef.current?.() } },
      headerToolbar: { left: 'prev,next today', center: 'title', right: hasReload ? 'reload' : '' },
      firstDay: MONDAY,
      slotMinTime: FIRST_HOUR,
      slotMaxTime: LAST_HOUR,
      scrollTime: `${String(scroll.getHours()).padStart(2, '0')}:00:00`,
      validRange: { start: new Date(from), end: new Date(to) },
      height: '100%',
      expandRows: true,
      dayMaxEvents: DAY_MAX_EVENTS,
      eventContent,
      nowIndicator: true,
      datesSet: ({ view }) => dayRef.current?.(dayKey(view.currentStart)),
    })
    calendar.render()
    calendarRef.current = calendar
    return () => calendar.destroy()
  }, [lang, t, from, to, oneDay, hasReload])

  useEffect(() => {
    calendarRef.current.removeAllEventSources()
    calendarRef.current.addEventSource(events)
  }, [events, lang, t, from, to, oneDay, hasReload])

  return <div className="deck-week-grid" ref={hostRef} data-testid="deck-week-grid" />
}
