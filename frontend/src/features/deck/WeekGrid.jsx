// The week's grid, drawn by FullCalendar: seven days by the hour, each day as wide (and each half hour as tall) as the titles of the week's events need (`weekDayWidth.js`; the grid slides sideways
// when the seven are wider than the screen, and up and down); the one day of the today view is the same grid with one day. It moves only inside the range that was read, and says the day it
// starts with (`onDay`) each time it moves.

import { useEffect, useRef, useSyncExternalStore } from 'react'
import { Calendar } from '@fullcalendar/core'
import jaLocale from '@fullcalendar/core/locales/ja'
import timeGridPlugin from '@fullcalendar/timegrid'
import { useT } from '../../i18n/t.js'
import { subscribe, getSnapshot } from '../../state/locale.js'
import { dayKey } from './calendarRows.js'
import { eventContent } from './eventContent.js'
import { pressEvent } from './eventPress.js'
import { fitWeekSize, showToday } from './weekDayWidth.js'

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
    const host = hostRef.current
    const scroll = new Date(Date.now() - SCROLL_BACK_MS)
    // The week is sized to its titles once the events are drawn and again when the size of the screen changes; the week then opens where today can be read
    // (`data-week-fit` says which: the grid is hidden while it is fitted, as it is drawn at many sizes, and `data-week-fit-ms` how long the last fit took). A fit that a newer one has overtaken stops, and the grid is not watched while it is being fitted (the fit draws it again and again).
    let fitCount = 0
    let isFitting = false
    let todayShown = false
    let frame = 0
    const refit = () => {
      cancelAnimationFrame(frame)
      frame = requestAnimationFrame(async () => {
        fitCount += 1
        const mine = fitCount
        isFitting = true
        host.dataset.weekFit = 'fitting'
        const startedAt = performance.now()
        await fitWeekSize(calendar, host, () => mine !== fitCount)
        if (mine !== fitCount) return
        isFitting = false
        if (!todayShown) showToday(host)
        todayShown = true
        host.dataset.weekFitMs = String(Math.round(performance.now() - startedAt))
        host.dataset.weekFit = 'fitted'
      })
    }
    // The boxes of the events are drawn, and placed in time, after the events are given: look at the events' own place in the grid.
    const boxesWatch = new MutationObserver((records) => {
      if (!isFitting && records.some((record) => record.target.closest?.('.fc-timegrid-col-events'))) refit()
    })
    let hostWidth = host.clientWidth
    let hostHeight = host.clientHeight
    // a place without ResizeObserver (the unit tests' DOM) sizes the week once, when its events are drawn
    const sizeWatch = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(() => {
      if (host.clientWidth === hostWidth && host.clientHeight === hostHeight) return
      hostWidth = host.clientWidth
      hostHeight = host.clientHeight
      refit()
    })
    if (!oneDay) {
      sizeWatch?.observe(host)
      boxesWatch.observe(host, { childList: true, subtree: true, attributes: true, attributeFilter: ['style'] })
    }
    const calendar = new Calendar(host, {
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
      eventClick: pressEvent,
      // events at the same time stand side by side, so that none covers the title of another
      slotEventOverlap: false,
      nowIndicator: true,
      datesSet: ({ view }) => dayRef.current?.(dayKey(view.currentStart)),
    })
    calendar.render()
    calendarRef.current = calendar
    return () => {
      fitCount += 1
      cancelAnimationFrame(frame)
      sizeWatch?.disconnect()
      boxesWatch.disconnect()
      calendar.destroy()
    }
  }, [lang, t, from, to, oneDay, hasReload])

  useEffect(() => {
    calendarRef.current.removeAllEventSources()
    calendarRef.current.addEventSource(events)
  }, [events, lang, t, from, to, oneDay, hasReload])

  return <div className="deck-week-grid" ref={hostRef} data-testid="deck-week-grid" />
}
