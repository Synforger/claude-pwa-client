// A row the operator answered. It stays, with the answer under its title, the time it was answered in the due column, and its way to
// the conversation.

import RowCells from './RowCells.jsx'
import RowHead from './RowHead.jsx'
import { counterpartOf, rowOf } from './yourTurnRow.js'

export default function AnsweredRow({ entry, tab, today, t }) {
  const row = rowOf(entry, today)
  const counterpart = counterpartOf(row.counterpart, tab)
  return (
    <article className="deck-turn-row" data-testid="deck-answered-row" data-book={row.book} data-item={row.id}>
      <RowHead row={row} counterpart={counterpart}>
        {row.answer && (
          <span className="deck-turn-line deck-turn-answer" data-testid="deck-row-answer">{t('deck.turn_answer', { text: row.answer })}</span>
        )}
      </RowHead>
      <RowCells row={row} counterpart={counterpart} t={t} stateKey="deck.state_answered" whenText={row.answeredAt} />
    </article>
  )
}
