// A provisional row: Deck's own guess (a goal or a task a tab set up), which only the operator may make firm. Pressing the button
// takes it out of "provisional"; the backend refuses when a field its level must hold is still empty, and says which.

import { useState } from 'react'
import { postConfirm } from './deckApi.js'
import { applyConfirmed } from './deckState.js'
import RowHead from './RowHead.jsx'
import { errorText } from './YourTurnRow.jsx'
import { rowOf } from './yourTurnRow.js'

export default function ProvisionalRow({ entry, tab, t }) {
  const row = rowOf(entry)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)

  const confirm = async () => {
    setBusy(true)
    setError(null)
    try {
      const { item } = await postConfirm({ book: row.book, id: row.id })
      applyConfirmed(item)
    } catch (caught) {
      setError(caught)
      setBusy(false)
    }
  }

  return (
    <article className="deck-row" data-testid="deck-provisional-row" data-book={row.book} data-item={row.id}>
      <RowHead row={row} tab={tab} t={t} />
      <div className="deck-row-choices">
        <button type="button" className="deck-choice deck-choice-recommended" disabled={busy} onClick={confirm} data-testid="deck-confirm">
          {t('deck.confirm')}
        </button>
      </div>
      {error && <p className="deck-row-error" role="alert" data-testid="deck-row-error">{errorText(error, t)}</p>}
    </article>
  )
}
