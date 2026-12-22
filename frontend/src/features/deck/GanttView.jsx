// The gantt: the table's rows with a bar each over the days of the width the operator picked. At the left stands the table's title column (the mark, the level tag, the title, in the table's own parts) and the headings the face stacks;
// the kind of row, the headings and the order are the face's, as the table has them, and so are the presets. Cut by the bar of the task seat (the split of machine, company or personal and tier, done and cancelled rows),
// with a line from each row to the rows that wait for it. It only reads: a press on a title goes to the row's page (openSheetPress.js) and a row's days are set with `tabs deck`.

import { useMemo, useRef, useState } from 'react'
import { useT } from '../../i18n/t.js'
import GanttChart from './GanttChart.jsx'
import { ganttChart } from './ganttData.js'
import GanttWidth from './GanttWidth.jsx'
import { useGanttFolds } from './ganttFolds.js'
import { useNarrowView } from './ganttNarrow.js'
import { useDisplay } from './displayState.js'
import { useGanttFull } from './useGanttFull.js'
import { ganttFitRatios, TITLE_NARROW_PX, TITLE_PX } from './ganttZoom.js'
import { DEFAULT_WIDTH } from './ganttRange.js'
import { useGanttTagsInView } from './useGanttTagsInView.js'
import { useZoom } from './useZoom.js'
import { roomUnder } from './zoomRoom.js'
import ZoomButtons from './ZoomButtons.jsx'
import { readsOf } from './table/readsOf.js'
import { useTablePage } from './table/useTablePage.js'
import { EVERY_BOOK } from './table/viewShape.js'
import './Board.css'
import './table/Table.css'
import './Gantt.css'

// The frame's border (a line each side) is not room.
const BORDER_PX = 2

/** What a line of the chart reads of its table (the words, the way up through its rows, what its books give them; no write: the gantt only reads); the press of a fold is the line's own (GanttChart.jsx), and the folds are kept apart for each table. */
function contextOf({ section, table, books }, { t, today, withAgent, folds }) {
  const reads = readsOf(books, undefined)
  return {
    t, today, withAgent, wayOf: table.wayOf, bookOf: (item) => reads.get(item.book), canDrag: false, handlers: {}, drag: null, shut: new Set(),
    toggle: () => {}, jump: (homePath, homeId) => folds.jump(homePath.map((id) => `${section}/${id}`), homeId),
  }
}

/**
 * @param {{ scope?: { book: string | null, rootId: number | null }, view: ReturnType<typeof import('./table/viewShape.js').readTableView> }} props
 *   `scope` is the page the chart stands in: one book (null for every book) and the row it draws the rows under (null for all); `view` the choices of the face
 */
export default function GanttView({ scope: page = EVERY_BOOK, view }) {
  const t = useT()
  const { loaded, today, readFailure, reload, withAgent, headings, tables, hasRows } = useTablePage(page, view, { milestones: true })
  const { openLevels } = useDisplay()
  const [width, setWidth] = useState(DEFAULT_WIDTH)
  const ref = useRef(null)
  const scrollRef = useRef(null)
  const zoom = useZoom('gantt', ref, { scrollerRef: scrollRef })
  const narrow = useNarrowView(ref)
  const folds = useGanttFolds(scrollRef)
  useGanttTagsInView(scrollRef)
  const [full, toggleFull] = useGanttFull()
  const sections = useMemo(() => tables.map((one, section) => ({ ...one, section })), [tables])
  const contexts = useMemo(() => sections.map((one) => contextOf(one, { t, today, withAgent, folds })), [sections, t, today, withAgent, folds])
  const chart = useMemo(
    () => (today ? ganttChart(sections, { pressed: folds.pressed, openLevels, showCancelled: view.showCancelled, showRequests: view.showRequests, named: headings.show, today, width }) : null),
    [sections, folds.pressed, openLevels, view.showCancelled, view.showRequests, headings.show, today, width],
  )
  // The full screen stands only while the chart has rows (its way out is in the bar over them).
  const stand = full && !!chart && chart.lines.length > 0

  // "Fit": the zoom at which every day and every row stand in the view (the room the view has under the bar over the chart, against what the chart takes at zoom 1).
  const fit = () => {
    const room = ref.current?.closest('.deck-view')
    const scroll = scrollRef.current
    if (!scroll || !chart || (!stand && !room)) return
    // Full screen: the chart's frame is the room itself (it takes what the bar leaves); otherwise the view's height less what stands over the chart.
    const height = stand ? scroll.clientHeight : roomUnder(room, ref.current, ref.current.querySelector('.deck-gantt-head')) - BORDER_PX
    zoom.fitTo(ganttFitRatios({ width: scroll.clientWidth - BORDER_PX, height, days: chart.range.days.length, dayPx: chart.range.dayPx, titlePx: narrow ? TITLE_NARROW_PX : TITLE_PX, rows: chart.lines.length }))
  }

  return (
    <div ref={ref} className={`deck-pane deck-pane-board deck-list deck-gantt deck-zoomable${stand ? ' deck-gantt-full' : ''}`} data-testid="deck-gantt" data-full={stand ? 'true' : undefined}>
      {readFailure && (
        <div className="deck-read-failure" role="alert" data-testid="deck-read-failure">
          <span>{t('deck.read_failed')}</span>
          <button type="button" className="deck-choice" onClick={reload} data-testid="deck-retry">{t('deck.retry')}</button>
        </div>
      )}
      {!loaded && !readFailure && <span className="dim" data-testid="deck-loading">{t('deck.loading')}</span>}
      {loaded && !hasRows && <p className="dim" data-testid="deck-gantt-empty">{t('deck.list_empty')}</p>}
      {hasRows && chart && chart.lines.length === 0 && <p className="dim" data-testid="deck-gantt-none-shown">{t('deck.gantt_none_shown')}</p>}
      {chart && chart.lines.length > 0 && (
        <>
          <p className="dim deck-gantt-note" data-testid="deck-gantt-note">{t('deck.gantt_note')}</p>
          <div className="deck-gantt-head" data-testid="deck-gantt-head">
            <div className="deck-gantt-controls">
              <GanttWidth width={width} onWidth={setWidth} t={t} />
              <ZoomButtons screen="gantt" zoom={zoom} onFit={fit} t={t} />
              <button type="button" className="deck-choice deck-task-view deck-gantt-full-toggle" aria-pressed={stand} aria-label={stand ? t('deck.gantt_full_close') : undefined} title={stand ? t('deck.gantt_full_close') : undefined} onClick={toggleFull} data-testid="deck-gantt-full-toggle">
                {stand ? '×' : t('deck.gantt_full')}
              </button>
            </div>
          </div>
          <div className="deck-gantt-scroll" data-testid="deck-gantt-scroll" ref={scrollRef}>
            <GanttChart chart={chart} contexts={contexts} onToggle={(line) => folds.toggle(line.foldKey, line.open)} zoom={zoom.zoom} today={today} t={t} />
          </div>
        </>
      )}
    </div>
  )
}
