// The week's grid, drawn by FullCalendar: seven days by the hour on a screen wide enough for them, else three days by the hour from
// today or the week as a list. It moves only inside the range that was read.

import { useEffect, useRef, useSyncExternalStore } from 'react'
import { Calendar } from '@fullcalendar/core'
import jaLocale from '@fullcalendar/core/locales/ja'
import listPlugin from '@fullcalendar/list'
import timeGridPlugin from '@fullcalendar/timegrid'
import { useT } from '../../i18n/t.js'
import { subscribe, getSnapshot } from '../../state/locale.js'

const FIRST_HOUR = '07:00:00'
const LAST_HOUR = '22:00:00'
const MONDAY = 1
const SCROLL_BACK_MS = 3_600_000
// A day (and its all-day row) shows this many events and folds the rest into "+N more": a day with many rows due must not push the hours out of the grid.
const DAY_MAX_EVENTS = 3

/** @param {{ events: object[], range: { start: Date, end: Date }, narrow: boolean, onReload?: () => void }} props `events` are in FullCalendar's form;
    with `onReload` a ⟳ button stands in the toolbar. */
export default function WeekGrid({ events, range, narrow, onReload }) {
  const t = useT()
  const { lang } = useSyncExternalStore(subscribe, getSnapshot)
  const hostRef = useRef(null)
  const calendarRef = useRef(null)
  // The latest reload, so that the button need not rebuild the grid when the caller's function changes.
  const reloadRef = useRef(onReload)
  useEffect(() => { reloadRef.current = onReload }, [onReload])
  const hasReload = !!onReload
  // numbers, so that reading the same range again keeps the view the operator chose
  const from = range.start.getTime()
  const to = range.end.getTime()

  useEffect(() => {
    const scroll = new Date(Date.now() - SCROLL_BACK_MS)
    const calendar = new Calendar(hostRef.current, {
      plugins: [timeGridPlugin, listPlugin],
      locale: lang === 'ja' ? jaLocale : 'en',
      initialView: narrow ? 'threeDays' : 'timeGridWeek',
      views: {
        threeDays: { type: 'timeGrid', duration: { days: 3 }, buttonText: t('deck.week_three_days') },
        listWeek: { buttonText: t('deck.week_list') },
      },
      customButtons: { reload: { text: '⟳', hint: t('deck.week_reload'), click: () => reloadRef.current?.() } },
      headerToolbar: narrow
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
      nowIndicator: true,
    })
    calendar.render()
    calendarRef.current = calendar
    return () => calendar.destroy()
  }, [lang, t, from, to, narrow, hasReload])

  useEffect(() => {
    calendarRef.current.removeAllEventSources()
    calendarRef.current.addEventSource(events)
  }, [events, lang, t, from, to, narrow, hasReload])

  return <div className="deck-week-grid" ref={hostRef} data-testid="deck-week-grid" />
}
