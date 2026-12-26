// The two answers to a row in review: "Pass" and "Send back", with the one line that says what to fix (asked of sending back only). Both write as the operator
// at once. Drawn among the actions of a row of "your turn" (`YourTurnRow.jsx`) and in the open sheet of a row (`SheetReview.jsx`); the two places of one row
// are held by the same write (`rowWrites.js`), whose failure the caller shows.

import { useState } from 'react'
import { postReview } from './deckApi.js'
import { runRowWrite, useRowWrite } from './rowWrites.js'
import './YourTurn.css'
import './Proposals.css'

/** @param {{ item: { book: string, id: number }, onDone?: (row: object) => void, t: Function }} props `onDone` is given the row as written */
export default function ReviewActions({ item, onDone, t }) {
  const [reason, setReason] = useState('')
  const { busy } = useRowWrite(item)

  const answer = (verdict) => runRowWrite(item, async () => {
    const { item: written } = await postReview({ book: item.book, id: item.id, verdict, reason: verdict === 'fix' ? reason.trim() : '' })
    setReason('')
    onDone?.(written)
  })

  return (
    <span className="deck-review-acts">
      <button type="button" className="deck-turn-button deck-turn-button-primary" disabled={busy} onClick={() => answer('pass')} data-testid="deck-review-pass">{t('deck.review_pass')}</button>
      <input
        type="text"
        className="deck-proposal-note-input"
        value={reason}
        disabled={busy}
        onChange={(event) => setReason(event.target.value)}
        placeholder={t('deck.review_reason_placeholder')}
        aria-label={t('deck.review_reason_placeholder')}
        data-testid="deck-review-reason"
      />
      <button type="button" className="deck-turn-button" disabled={busy || !reason.trim()} onClick={() => answer('fix')} data-testid="deck-review-fix">{t('deck.review_fix')}</button>
    </span>
  )
}
