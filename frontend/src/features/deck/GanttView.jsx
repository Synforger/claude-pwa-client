// The gantt: the rows as the list's tree (goals down to subtasks, folded as the list is) with a bar each over the days of the width the
// operator picked, cut by the bar of the task seat (the split of machine, company or personal and tier, the order, done and cancelled rows), and a line from each row to the
// rows that wait for it. It only reads; a row's days are set with `tabs deck`.

import { useMemo, useRef, useState } from 'react'
import { useT } from '../../i18n/t.js'
import GanttChart from './GanttChart.jsx'
import { ganttChart } from './ganttData.js'
import { barDaysText } from './ganttLabel.js'
import GanttWidth from './GanttWidth.jsx'
import { useIsNarrow, useTableChoice } from './ganttNarrow.js'
import { DEFAULT_WIDTH } from './ganttRange.js'
import { useFolds } from './foldState.js'
import { useBoard } from './useBoard.js'
import { useTaskRows } from './useTaskRows.js'
import './Board.css'
import './Gantt.css'

export default function GanttView() {
  const t = useT()
  const { loaded, today, books: allBooks, machines, peers, readFailure, reload } = useBoard()
  const { shown: books, scope, showClosed, showProvisional, openLevels } = useTaskRows(allBooks, machines, peers)
  const { pressed, toggle } = useFolds()
  const [width, setWidth] = useState(DEFAULT_WIDTH)
  const ref = useRef(null)
  const narrow = useIsNarrow(ref)
  const [tableChosen, setTableChosen] = useTableChoice()
  // A narrow view with no title column writes each title beside its bar; the operator's "show the table" brings the column back.
  const inline = narrow && !tableChosen
  const [pickedKey, setPickedKey] = useState(null)
  const chart = useMemo(
    () => (today ? ganttChart(books, { scope, showClosed, showProvisional, pressed, openLevels, today, width }) : null),
    [books, scope, showClosed, showProvisional, pressed, openLevels, today, width],
  )
  const pickRow = (key) => setPickedKey((was) => (was === key ? null : key))
  const picked = chart?.rows.find((row) => row.key === pickedKey) ?? null
  const pickedDays = picked ? barDaysText(picked, today, t) : ''
  const hasRows = allBooks.some((book) => book.items.length > 0) || machines.some(({ books: theirs }) => theirs.some((book) => book.items.length > 0))

  return (
    <div ref={ref} className="deck-pane deck-pane-board deck-list deck-gantt" data-testid="deck-gantt">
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
          <div className="deck-gantt-head" data-testid="deck-gantt-head">
            {picked && (
              <div className="deck-gantt-picked" data-testid="deck-gantt-picked">
                <span className="deck-gantt-picked-title">{picked.item.title}</span>
                {pickedDays && <span className="deck-gantt-picked-days">{pickedDays}</span>}
              </div>
            )}
            {narrow && (
              <button type="button" className="deck-choice deck-task-view deck-gantt-table-toggle" aria-pressed={tableChosen} onClick={() => setTableChosen(!tableChosen)} data-testid="deck-gantt-table-toggle">
                {t('deck.gantt_table')}
              </button>
            )}
            <GanttWidth width={width} onWidth={setWidth} t={t} />
          </div>
          <div className="deck-gantt-scroll" data-testid="deck-gantt-scroll">
            <GanttChart chart={chart} inline={inline} today={today} toggle={toggle} pickedKey={pickedKey} onPick={pickRow} t={t} />
          </div>
        </>
      )}
    </div>
  )
}
