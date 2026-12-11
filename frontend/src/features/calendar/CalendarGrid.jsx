import { useEffect, useRef, useSyncExternalStore } from 'react'
import { Calendar } from '@fullcalendar/core'
import jaLocale from '@fullcalendar/core/locales/ja'
import listPlugin from '@fullcalendar/list'
import timeGridPlugin from '@fullcalendar/timegrid'
import { useT } from '../../i18n/t.js'
import { subscribe, getSnapshot } from '../../state/locale.js'
import { toGridEvents } from './calendarView.js'

// The grid, drawn by FullCalendar: three days by the hour from today, or the week as a list. It moves only inside the
// range that was read.
const FIRST_HOUR = '08:00:00'
const LAST_HOUR = '20:00:00'
const MONDAY = 1

export default function CalendarGrid({ events, range }) {
  const t = useT()
  const { lang } = useSyncExternalStore(subscribe, getSnapshot)
  const hostRef = useRef(null)
  const calendarRef = useRef(null)
  // numbers, so that reading the same range again keeps the view the operator chose
  const from = range.start.getTime()
  const to = range.end.getTime()

  useEffect(() => {
    const calendar = new Calendar(hostRef.current, {
      plugins: [timeGridPlugin, listPlugin],
      locale: lang === 'ja' ? jaLocale : 'en',
      initialView: 'threeDays',
      views: {
        threeDays: { type: 'timeGrid', duration: { days: 3 }, buttonText: t('calendar.three_days') },
        listWeek: { buttonText: t('calendar.week') },
      },
      headerToolbar: { left: 'prev,next', center: 'title', right: 'threeDays,listWeek' },
      firstDay: MONDAY,
      slotMinTime: FIRST_HOUR,
      slotMaxTime: LAST_HOUR,
      validRange: { start: new Date(from), end: new Date(to) },
      height: '100%',
      expandRows: true,
      nowIndicator: true,
    })
    calendar.render()
    calendarRef.current = calendar
    return () => calendar.destroy()
  }, [lang, t, from, to])

  useEffect(() => {
    calendarRef.current.removeAllEventSources()
    calendarRef.current.addEventSource(toGridEvents(events, t('calendar.no_title')))
  }, [events, lang, t, from, to])

  return <div className="calendar-grid" ref={hostRef} data-testid="calendar-grid" />
}
