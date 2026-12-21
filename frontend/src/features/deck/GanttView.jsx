// The gantt: the rows as the list's tree (goals down to subtasks, folded as the list is) with a bar each over the days of the width the
// operator picked, cut by the bar of the task seat (the split of machine, company or personal and tier, the order, done and cancelled rows), and a line from each row to the
// rows that wait for it. It only reads: a press on a title goes to the row's page (openSheetPress.js) and a row's days are set with `tabs deck`; each goal stands in a box of its own.

import { useMemo, useRef, useState } from 'react'
import { useT } from '../../i18n/t.js'
import GanttChart from './GanttChart.jsx'
import { ganttChart } from './ganttData.js'
import GanttWidth from './GanttWidth.jsx'
import { useNarrowView, useTableChoice } from './ganttNarrow.js'
import { useGanttFull } from './useGanttFull.js'
import { ganttFitRatios, TITLE_NARROW_PX, TITLE_PX } from './ganttZoom.js'
import { DEFAULT_WIDTH } from './ganttRange.js'
import { useFolds } from './foldState.js'
import { useBoard } from './useBoard.js'
import { useTaskRows } from './useTaskRows.js'
import { useZoom } from './useZoom.js'
import { roomUnder } from './zoomRoom.js'
import ZoomButtons from './ZoomButtons.jsx'
import { booksInScope } from './table/booksInScope.js'
import { EVERY_BOOK } from './table/viewShape.js'
import './Board.css'
import './Gantt.css'

// The frame's border (a line each side) is not room.
const BORDER_PX = 2

/** @param {{ scope?: { book: string | null, rootId: number | null } }} props `scope` is the page the chart stands in: one book (null for every book) and the row it draws the rows under (null for all) */
export default function GanttView({ scope: page = EVERY_BOOK }) {
  const t = useT()
  const { loaded, today, books: allBooks, machines, peers, readFailure, reload } = useBoard()
  const { shown, scope, showDone, showCancelled, showProvisional, openLevels, labelSplit } = useTaskRows(allBooks, machines, peers, today)
  const books = useMemo(() => booksInScope(shown, page), [shown, page])
  const { pressed, toggle } = useFolds()
  const [width, setWidth] = useState(DEFAULT_WIDTH)
  const ref = useRef(null)
  const scrollRef = useRef(null)
  const zoom = useZoom('gantt', ref, { scrollerRef: scrollRef })
  const { narrow, viewPx } = useNarrowView(ref)
  const [tableChosen, setTableChosen] = useTableChoice()
  // A narrow view with no title column writes each title beside its bar; the operator's "show the table" brings the column back.
  const inline = narrow && !tableChosen
  const [full, toggleFull] = useGanttFull()
  const chart = useMemo(
    () => (today ? ganttChart(books, { scope, showDone, showCancelled, showProvisional, labelSplit: labelSplit !== false, pressed, openLevels, today, width }) : null),
    [books, scope, showDone, showCancelled, showProvisional, labelSplit, pressed, openLevels, today, width],
  )
  // The full screen stands only while the chart has rows (its way out is in the bar over them).
  const stand = full && !!chart && chart.rows.length > 0
  const hasRows = allBooks.some((book) => book.items.length > 0) || machines.some(({ books: theirs }) => theirs.some((book) => book.items.length > 0))

  // "Fit": the zoom at which every day and every row stand in the view (the room the view has under the bar over the chart, against what the chart takes at zoom 1).
  const fit = () => {
    const view = ref.current?.closest('.deck-view')
    const scroll = scrollRef.current
    if (!scroll || !chart || (!stand && !view)) return
    // Full screen: the chart's frame is the room itself (it takes what the bar leaves); otherwise the view's height less what stands over the chart.
    const height = stand ? scroll.clientHeight : roomUnder(view, ref.current, ref.current.querySelector('.deck-gantt-head')) - BORDER_PX
    const titlePx = inline ? 0 : narrow ? TITLE_NARROW_PX : TITLE_PX
    zoom.fitTo(ganttFitRatios({ width: scroll.clientWidth - BORDER_PX, height, days: chart.range.days.length, dayPx: chart.range.dayPx, titlePx, rows: chart.rows.length, gaps: Math.max(0, chart.groupCount - 1) }))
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
      {hasRows && chart && chart.rows.length === 0 && <p className="dim" data-testid="deck-gantt-none-shown">{t('deck.gantt_none_shown')}</p>}
      {chart && chart.rows.length > 0 && (
        <>
          <p className="dim deck-gantt-note" data-testid="deck-gantt-note">{t('deck.gantt_note')}</p>
          <div className="deck-gantt-head" data-testid="deck-gantt-head">
            <div className="deck-gantt-controls">
              {narrow && (
                <button type="button" className="deck-choice deck-task-view deck-gantt-table-toggle" aria-pressed={tableChosen} onClick={() => setTableChosen(!tableChosen)} data-testid="deck-gantt-table-toggle">
                  {t('deck.gantt_table')}
                </button>
              )}
              <GanttWidth width={width} onWidth={setWidth} t={t} />
              <ZoomButtons screen="gantt" zoom={zoom} onFit={fit} t={t} />
              <button type="button" className="deck-choice deck-task-view deck-gantt-full-toggle" aria-pressed={stand} aria-label={stand ? t('deck.gantt_full_close') : undefined} title={stand ? t('deck.gantt_full_close') : undefined} onClick={toggleFull} data-testid="deck-gantt-full-toggle">
                {stand ? '×' : t('deck.gantt_full')}
              </button>
            </div>
          </div>
          <div className="deck-gantt-scroll" data-testid="deck-gantt-scroll" ref={scrollRef}>
            <GanttChart chart={chart} zoom={zoom.zoom} inline={inline} viewPx={viewPx} today={today} toggle={toggle} t={t} />
          </div>
        </>
      )}
    </div>
  )
}
