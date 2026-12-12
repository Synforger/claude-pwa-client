// A row the operator answered. It stays, with the answer under it, and its top still goes to the conversation.

import RowHead from './RowHead.jsx'
import { rowOf } from './yourTurnRow.js'

export default function AnsweredRow({ entry, tab, t }) {
  const row = rowOf(entry)
  return (
    <article className="deck-row deck-row-answered" data-testid="deck-answered-row" data-book={row.book} data-item={row.id}>
      <RowHead row={row} tab={tab} t={t} />
      {row.answer && (
        <p className="deck-row-answer" data-testid="deck-row-answer">
          <span className="deck-row-label">{t('deck.answer')}</span> {row.answer}
        </p>
      )}
    </article>
  )
}
