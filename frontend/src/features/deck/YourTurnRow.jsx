// A row that waits for the operator: its head (the way, the title, the conclusion), the cells of its fixed columns, and the way to the
// conversation, where the answer is given. A row that only a human's answer can finish (money, what reaches outside, a guard's "yes")
// also holds one button that opens a one-line field for the human's answer (the recommendation of the row is in it when there is one, to
// keep or write over), and says that an answer given in the conversation does not finish it.

import { useState } from 'react'
import { DeckApiError, postAnswer } from './deckApi.js'
import { applyAnswered } from './deckState.js'
import RowCells from './RowCells.jsx'
import RowHead from './RowHead.jsx'
import { answerBodyOf, answerDraftOf, counterpartOf, rowOf } from './yourTurnRow.js'

export const errorText = (error, t) => (error instanceof DeckApiError && error.code !== 'network' ? error.message : t('deck.error_network'))

export default function YourTurnRow({ entry, tab, today, t }) {
  const row = rowOf(entry, today)
  const counterpart = counterpartOf(row.counterpart, tab)
  const [draft, setDraft] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const body = draft === null ? null : answerBodyOf(row.recommendation, draft)

  const confirmAnswer = async (event) => {
    event.preventDefault()
    if (!body) return
    setBusy(true)
    setError(null)
    try {
      const { item } = await postAnswer({ book: row.book, id: row.id, ...body })
      applyAnswered(item)
    } catch (caught) {
      setError(caught)
      setBusy(false)
    }
  }

  return (
    <article className={`deck-turn-row${row.state === 'waiting' ? ' deck-turn-row-waiting' : ''}`} data-testid="deck-row" data-book={row.book} data-item={row.id}>
      <RowHead row={row} counterpart={counterpart}>
        {row.conclusion && <span className="deck-turn-line" data-testid="deck-row-conclusion">{row.conclusion}</span>}
        {row.waiting && <span className="deck-turn-line" data-testid="deck-row-waiting">{t('deck.turn_waiting', { text: row.waiting })}</span>}
      </RowHead>
      <RowCells row={row} counterpart={counterpart} t={t} />
      {row.needsHuman && (
        <div className="deck-turn-extra" data-testid="deck-row-human">
          <span className="deck-turn-human-note">🔒 {t('deck.turn_human_note')}</span>
          {draft === null ? (
            <button type="button" className="deck-turn-button" onClick={() => setDraft(answerDraftOf(entry.item))} data-testid="deck-confirm-human">
              {t('deck.turn_confirm_human')}
            </button>
          ) : (
            <form className="deck-turn-answer-form" onSubmit={confirmAnswer} data-testid="deck-answer-form">
              <input
                className="deck-turn-answer-field" type="text" value={draft} disabled={busy} autoFocus
                aria-label={t('deck.turn_answer_field')} onChange={(event) => setDraft(event.target.value)} data-testid="deck-answer-field"
              />
              <button type="submit" className="deck-turn-button deck-turn-button-primary" disabled={busy || !body} data-testid="deck-answer-submit">{t('deck.turn_answer_submit')}</button>
              <button type="button" className="deck-turn-button" disabled={busy} onClick={() => { setDraft(null); setError(null) }} data-testid="deck-answer-cancel">{t('deck.turn_answer_cancel')}</button>
            </form>
          )}
        </div>
      )}
      {error && <p className="deck-turn-error" role="alert" data-testid="deck-row-error">{errorText(error, t)}</p>}
    </article>
  )
}
