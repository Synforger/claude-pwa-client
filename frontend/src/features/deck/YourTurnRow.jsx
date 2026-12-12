// A row that waits for the operator: its top, the conclusion, the recommendation, and one button for each candidate answer.
// A button answers the row without a conversation; a row with no candidate is answered in the conversation (tap the top).

import { useState } from 'react'
import { DeckApiError, postAnswer } from './deckApi.js'
import { applyAnswered } from './deckState.js'
import RowHead from './RowHead.jsx'
import { rowOf } from './yourTurnRow.js'

export const errorText = (error, t) => (error instanceof DeckApiError && error.code !== 'network' ? error.message : t('deck.error_network'))

export default function YourTurnRow({ entry, tab, t }) {
  const row = rowOf(entry)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)

  const answer = async (choice) => {
    setBusy(true)
    setError(null)
    try {
      const { item } = await postAnswer({ book: row.book, id: row.id, text: choice.label, recommend: choice.recommend })
      applyAnswered(item)
    } catch (caught) {
      setError(caught)
      setBusy(false)
    }
  }

  return (
    <article className="deck-row" data-testid="deck-row" data-book={row.book} data-item={row.id}>
      <RowHead row={row} tab={tab} t={t} />
      {row.conclusion && <p className="deck-row-conclusion" data-testid="deck-row-conclusion">{row.conclusion}</p>}
      {row.recommendation && (
        <p className="deck-row-recommendation" data-testid="deck-row-recommendation">
          <span className="deck-row-label">{t('deck.recommendation')}</span> {row.recommendation}
        </p>
      )}
      {row.choices.length > 0 && (
        <div className="deck-row-choices" data-testid="deck-row-choices">
          {row.choices.map((choice) => (
            <button
              key={`${choice.recommend ? 'r' : 'c'}:${choice.label}`}
              type="button"
              className={`deck-choice${choice.recommended ? ' deck-choice-recommended' : ''}`}
              disabled={busy}
              onClick={() => answer(choice)}
              data-testid="deck-choice"
            >
              {choice.label}
            </button>
          ))}
        </div>
      )}
      {error && <p className="deck-row-error" role="alert" data-testid="deck-row-error">{errorText(error, t)}</p>}
    </article>
  )
}
