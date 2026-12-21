// The columns at the right of a task row and a subtask row: state, due day, deadline, marks and the tier that holds the row. Every row has
// all five cells in this order, an empty cell where it has no value, so a column keeps its place from row to row. In a proposal's drawer a sixth
// holds the row's done condition.

import { useState } from 'react'
import { describeRow } from './boardRow.js'
import { useListBook } from './ListContext.js'
import { labelOr } from './labelOr.js'
import { Deadline, Due, StateText } from './RowFacts.jsx'
import TierTag from './TierTag.jsx'

/** How many marks a row shows on its own; more than this fold into one button that shows them all when it is pressed. */
export const MARKS_SHOWN = 2

/** The marks that are red: a date passed (late) or a deadline that is near or passed. The rest of the marks are not coloured. */
export const RED_MARKS = new Set(['late_start', 'overdue', 'due_passed', 'deadline_soon'])

function MarkCell({ item }) {
  const { t } = useListBook()
  const [open, setOpen] = useState(false)
  const { marks } = describeRow(item)
  const folds = marks.length > MARKS_SHOWN
  return (
    <>
      {folds && (
        <button type="button" className="deck-marks-fold" onClick={() => setOpen(!open)} aria-expanded={open} title={t('deck.list_marks_hint')} data-testid="deck-list-marks-fold">
          {t('deck.list_marks_count', { count: marks.length })}
        </button>
      )}
      {(!folds || open) && marks.map((mark) => (
        <span key={mark} className={`deck-mark${RED_MARKS.has(mark) ? ' deck-mark-late' : ''}`} title={labelOr(t, `deck.mark_${mark}_hint`, mark)} data-testid="deck-list-mark" data-mark={mark}>{labelOr(t, `deck.mark_${mark}`, mark)}</span>
      ))}
    </>
  )
}

export default function RowColumns({ node }) {
  const { item } = node
  const { t, proposal } = useListBook()
  return (
    <div className={`deck-task-right${proposal ? ' deck-task-right-with-condition' : ''}`} data-testid="deck-list-columns">
      <span className="deck-col deck-col-state" data-col="state"><StateText item={item} /></span>
      <span className="deck-col deck-col-due" data-col="due"><Due item={item} /></span>
      <span className="deck-col deck-col-deadline" data-col="deadline"><Deadline item={item} /></span>
      <span className="deck-col deck-col-marks" data-col="marks"><MarkCell item={item} /></span>
      <span className="deck-col deck-col-tier" data-col="tier"><TierTag node={node} /></span>
      {proposal && (
        <span className="deck-col deck-col-condition" data-col="condition" data-testid="deck-list-condition">
          {item.done_condition ? t('deck.list_done_condition', { text: item.done_condition }) : ''}
        </span>
      )}
    </div>
  )
}
