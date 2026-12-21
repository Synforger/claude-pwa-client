// The cell of the column "marks": the marks Deck sets on a row (a day passed, a deadline near, a size off the guide ...) as small tags, the red ones for a date passed or a deadline near. The first one is shown and
// the rest fold into one button "Marks N" that shows them all when it is pressed, so a narrow column keeps its height. A row with no marks has an empty cell, so the column keeps its place from row to row.

import { useState } from 'react'
import { describeRow } from '../boardRow.js'
import { labelOr } from '../labelOr.js'
import { RED_MARKS } from '../RowColumns.jsx'
import { useTableBook } from './TableContext.js'

/** How many marks a row shows on its own; more than this fold into one button. */
const MARKS_SHOWN = 1

/** @param {{ row: { item: object } }} props the row whose marks the cell draws */
export default function MarksCell({ row }) {
  const { t } = useTableBook()
  const [open, setOpen] = useState(false)
  const { marks } = describeRow(row.item)
  const folds = marks.length > MARKS_SHOWN
  const shown = folds && !open ? marks.slice(0, MARKS_SHOWN) : marks
  return (
    <div className="deck-table-cell deck-table-marks" data-column="marks" data-label={t('deck.table_column_marks')} data-testid="deck-table-marks">
      {shown.map((mark) => (
        <span key={mark} className={`deck-mark${RED_MARKS.has(mark) ? ' deck-mark-late' : ''}`} title={labelOr(t, `deck.mark_${mark}_hint`, mark)} data-testid="deck-table-mark" data-mark={mark}>{labelOr(t, `deck.mark_${mark}`, mark)}</span>
      ))}
      {folds && (
        <button type="button" className="deck-marks-fold" onClick={() => setOpen(!open)} aria-expanded={open} title={t('deck.list_marks_hint')} data-testid="deck-table-marks-fold">
          {open ? '−' : `+${marks.length - MARKS_SHOWN}`}
        </button>
      )}
    </div>
  )
}
