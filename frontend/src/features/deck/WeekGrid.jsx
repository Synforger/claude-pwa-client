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
import { eventContent, noteOnEvent } from './eventContent.js'
import { pressEvent } from './eventPress.js'
import { fitWeekSize, showToday } from './weekDayWidth.js'
import { settleWeekZoom } from './weekZoom.js'
import { ZOOM_VAR } from './useZoom.js'

const FIRST_HOUR = '07:00:00'
const LAST_HOUR = '22:00:00'
const MONDAY = 1
const SCROLL_BACK_MS = 3_600_000
// A day (and its all-day row) shows this many events and folds the rest into "+N more": a day with many rows due must not push the hours out of the grid.
const DAY_MAX_EVENTS = 3
// The head of a day of the week: the weekday and the date in a few letters, so that seven of them stand in the width of a phone.
const WEEK_HEADER = { weekday: 'short', day: 'numeric' }

/** @param {{ events: object[], range: { start: Date, end: Date }, oneDay?: boolean, zoom?: number, onDay: (day: string) => void, onReload?: () => void, onFitted?: () => void, onSettled?: () => void }} props
    `events` are in FullCalendar's form; with `onReload` a ⟳ button stands in the toolbar; `oneDay` draws the single day of the today view.
    `zoom` is the number the screen's zoom last settled at (the size of the grid itself is the CSS variable `--deck-zoom` of the grid's wrapper, which moves with the fingers; the number is
    what makes FullCalendar measure again); `onFitted` is told each time the size that fits the titles is found, which is what the words of the zoom's detail are counted against;
    `onSettled` is told each time the grid has been drawn at a zoom. */
export default function WeekGrid({ events, range, oneDay = false, zoom = 1, onDay, onReload, onFitted, onSettled }) {
  const t = useT()
  const { lang } = useSyncExternalStore(subscribe, getSnapshot)
  const hostRef = useRef(null)
  const calendarRef = useRef(null)
  // The latest reload, so that the button need not rebuild the grid when the caller's function changes.
  const reloadRef = useRef(onReload)
  const dayRef = useRef(onDay)
  const fittedRef = useRef(onFitted)
  const settledRef = useRef(onSettled)
  // what the zoom effect (below) calls: it belongs to the calendar of the effect that makes it, and stands still while the grid is fitted or the zoom is being drawn
  const zoomRef = useRef(null)
  useEffect(() => {
    reloadRef.current = onReload
    dayRef.current = onDay
    fittedRef.current = onFitted
    settledRef.current = onSettled
  }, [onReload, onDay, onFitted, onSettled])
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
    // the width the screen had when the fit began: the fit itself changes the height of the grid (it draws it in the frame of zoom 1), and only a new width is a new screen to fit
    let fitWidth = 0
    let todayShown = false
    let zoomCount = 0
    let isZooming = false
    let frame = 0
    const refit = () => {
      cancelAnimationFrame(frame)
      frame = requestAnimationFrame(async () => {
        fitCount += 1
        const mine = fitCount
        isFitting = true
        fitWidth = host.clientWidth
        host.dataset.weekFit = 'fitting'
        const startedAt = performance.now()
        // the titles are fitted at zoom 1 (the sizes found are the ones the zoom multiplies), and the zoom is put back once they are
        host.style.setProperty(ZOOM_VAR, '1')
        await fitWeekSize(calendar, host, () => mine !== fitCount)
        if (mine !== fitCount) return
        host.style.removeProperty(ZOOM_VAR)
        isFitting = false
        if (!todayShown) showToday(host)
        todayShown = true
        host.dataset.weekFitMs = String(Math.round(performance.now() - startedAt))
        fittedRef.current?.()
        // the grid is drawn at the zoom before it is said to be fitted (it stays out of sight till then), so that whoever waits for "fitted" reads a grid that is at rest
        await drawZoom()
        if (mine !== fitCount) return
        host.dataset.weekFit = 'fitted'
        if (host.clientWidth !== fitWidth) refit()
      })
    }
    // Draw the grid at the zoom its wrapper has now (a no-op at 1 before anything was fitted: the fit has drawn it).
    const drawZoom = async () => {
      zoomCount += 1
      const mine = zoomCount
      isZooming = true
      await settleWeekZoom(calendar, host, () => mine !== zoomCount || isFitting)
      if (mine !== zoomCount) return
      isZooming = false
      settledRef.current?.()
    }
    zoomRef.current = () => { if (oneDay || host.dataset.weekFit === 'fitted') drawZoom() }
    // The boxes of the events are drawn, and placed in time, after the events are given: look at the events' own place in the grid.
    const boxesWatch = new MutationObserver((records) => {
      if (!isFitting && !isZooming && records.some((record) => record.target.closest?.('.fc-timegrid-col-events'))) refit()
    })
    let hostWidth = host.clientWidth
    let hostHeight = host.clientHeight
    // a place without ResizeObserver (the unit tests' DOM) sizes the week once, when its events are drawn
    const sizeWatch = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(() => {
      if (host.clientWidth === hostWidth && host.clientHeight === hostHeight) return
      hostWidth = host.clientWidth
      hostHeight = host.clientHeight
      // the frame of a week with the tasks under it follows the zoom (weekZoom.js), which is not a new screen to fit the titles to
      if (!isZooming && !isFitting) refit()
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
      eventDidMount: noteOnEvent,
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
      zoomCount += 1
      zoomRef.current = null
      cancelAnimationFrame(frame)
      sizeWatch?.disconnect()
      boxesWatch.disconnect()
      calendar.destroy()
    }
  }, [lang, t, from, to, oneDay, hasReload])

  // A zoom that has settled: FullCalendar measures the grid again at the new sizes.
  const drawnRef = useRef(zoom)
  useEffect(() => {
    if (drawnRef.current === zoom) return
    drawnRef.current = zoom
    zoomRef.current?.()
  }, [zoom])

  useEffect(() => {
    calendarRef.current.removeAllEventSources()
    calendarRef.current.addEventSource(events)
  }, [events, lang, t, from, to, oneDay, hasReload])

  return <div className="deck-week-grid" ref={hostRef} data-testid="deck-week-grid" />
}
