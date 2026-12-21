// The month's grid, drawn by FullCalendar: the days of the month in cells, seven columns by the weeks the month has, whatever the width; what a day's
// cell cannot hold is "+N". It moves from month to month and says which days it shows (`onRange`) and which month it is (`onDay`, the first day of it)
// each time, so that the calendars are read for the days and the tasks are those of the month.

import { useEffect, useRef, useSyncExternalStore } from 'react'
import { Calendar } from '@fullcalendar/core'
import jaLocale from '@fullcalendar/core/locales/ja'
import dayGridPlugin from '@fullcalendar/daygrid'
import { useT } from '../../i18n/t.js'
import { subscribe, getSnapshot } from '../../state/locale.js'
import { dayKey } from './calendarRows.js'
import { eventContent, noteOnEvent } from './eventContent.js'
import { pressEvent } from './eventPress.js'

const MONDAY = 1

/** @param {{ events: object[], zoom?: number, onRange: (range: { start: Date, end: Date }) => void, onDay: (day: string) => void, onReload?: () => void }} props `events` are in
    FullCalendar's form; with `onReload` a ⟳ button stands in the toolbar; `zoom` is the number the screen's zoom last settled at. */
export default function MonthGrid({ events, zoom = 1, onRange, onDay, onReload }) {
  const t = useT()
  const { lang } = useSyncExternalStore(subscribe, getSnapshot)
  const hostRef = useRef(null)
  const calendarRef = useRef(null)
  // The latest functions, so that the grid need not be built again when the caller's change.
  const reloadRef = useRef(onReload)
  const rangeRef = useRef(onRange)
  const dayRef = useRef(onDay)
  useEffect(() => {
    reloadRef.current = onReload
    rangeRef.current = onRange
    dayRef.current = onDay
  }, [onReload, onRange, onDay])
  const hasReload = !!onReload

  useEffect(() => {
    const calendar = new Calendar(hostRef.current, {
      plugins: [dayGridPlugin],
      locale: lang === 'ja' ? jaLocale : 'en',
      initialView: 'dayGridMonth',
      customButtons: { reload: { text: '⟳', hint: t('deck.month_reload'), click: () => reloadRef.current?.() } },
      headerToolbar: { left: 'prev,next today', center: 'title', right: hasReload ? 'reload' : '' },
      firstDay: MONDAY,
      // A month is as many weeks as it has, not six.
      fixedWeekCount: false,
      height: '100%',
      expandRows: true,
      dayMaxEvents: true,
      moreLinkContent: ({ num }) => `+${num}`,
      eventContent,
      eventDidMount: noteOnEvent,
      eventClick: pressEvent,
      datesSet: ({ start, end, view }) => {
        rangeRef.current({ start, end })
        dayRef.current?.(dayKey(view.currentStart))
      },
    })
    calendar.render()
    calendarRef.current = calendar
    return () => calendar.destroy()
  }, [lang, t, hasReload])

  // A zoom that has settled (the size of the grid is the CSS variable `--deck-zoom` of its wrapper): FullCalendar measures the days' cells again.
  const drawnRef = useRef(zoom)
  useEffect(() => {
    if (drawnRef.current === zoom) return
    drawnRef.current = zoom
    calendarRef.current?.updateSize()
  }, [zoom])

  useEffect(() => {
    calendarRef.current.removeAllEventSources()
    calendarRef.current.addEventSource(events)
  }, [events, lang, t, hasReload])

  return <div className="deck-week-grid" ref={hostRef} data-testid="deck-month-grid" />
}
