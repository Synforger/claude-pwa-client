// The week's grid, drawn by FullCalendar: seven days by the hour on a screen wide enough for them, else three days by the hour from
// today or the week as a list; the one day of the today view is the same grid with one day. It moves only inside the range that was read,
// and says the day it starts with and how many days it shows (`onDay`) each time it moves.

import { useEffect, useRef, useSyncExternalStore } from 'react'
import { Calendar } from '@fullcalendar/core'
import jaLocale from '@fullcalendar/core/locales/ja'
import listPlugin from '@fullcalendar/list'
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
const DAY_MS = 86_400_000

/** @param {{ events: object[], range: { start: Date, end: Date }, narrow: boolean, oneDay?: boolean, onDay: (day: string, days: number) => void, onReload?: () => void }} props
    `events` are in FullCalendar's form; with `onReload` a ⟳ button stands in the toolbar; `oneDay` draws the single day of the today view. */
export default function WeekGrid({ events, range, narrow, oneDay = false, onDay, onReload }) {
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
      plugins: [timeGridPlugin, listPlugin],
      locale: lang === 'ja' ? jaLocale : 'en',
      initialView: oneDay ? 'timeGridDay' : narrow ? 'threeDays' : 'timeGridWeek',
      views: {
        threeDays: { type: 'timeGrid', duration: { days: 3 }, buttonText: t('deck.week_three_days') },
        listWeek: { buttonText: t('deck.week_list') },
      },
      customButtons: { reload: { text: '⟳', hint: t('deck.week_reload'), click: () => reloadRef.current?.() } },
      headerToolbar: narrow && !oneDay
        ? { left: 'prev,next', center: 'title', right: `threeDays,listWeek${hasReload ? ' reload' : ''}` }
        : { left: 'prev,next today', center: 'title', right: hasReload ? 'reload' : '' },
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
      datesSet: ({ view }) => dayRef.current?.(dayKey(view.currentStart), Math.round((view.currentEnd - view.currentStart) / DAY_MS)),
    })
    calendar.render()
    calendarRef.current = calendar
    return () => calendar.destroy()
  }, [lang, t, from, to, narrow, oneDay, hasReload])

  useEffect(() => {
    calendarRef.current.removeAllEventSources()
    calendarRef.current.addEventSource(events)
  }, [events, lang, t, from, to, narrow, oneDay, hasReload])

  return <div className="deck-week-grid" ref={hostRef} data-testid="deck-week-grid" />
}
