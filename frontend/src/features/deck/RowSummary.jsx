// The top of the drawer of a row of "your turn": what the row asks and why, in sentences (`rowSummary.js`), so that the operator who opens the row knows
// what the question is before going to its conversation. Nothing is drawn for a row that has no sentence.

import { summaryLines } from './rowSummary.js'

/** @param {{ row: object, t: Function }} props */
export default function RowSummary({ row, t }) {
  const lines = summaryLines(row, t)
  if (lines.length === 0) return null
  return (
    <section className="deck-turn-summary" data-testid="deck-drawer-summary">
      <h4 className="deck-turn-summary-title">{t('deck.turn_sum_title')}</h4>
      {lines.map((line) => <p key={line.name} className="deck-turn-summary-line" data-testid={`deck-drawer-summary-${line.name}`}>{line.text}</p>)}
    </section>
  )
}
