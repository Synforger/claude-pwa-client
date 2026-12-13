// A provisional row: Deck's own guess (a goal or a task a tab set up), which only the operator may make firm. It is shut at first, like the others,
// with the "Talk ›" at its right (the tab of the row, else the tab that made it) and under it the button that takes it out of "provisional"; the
// backend refuses when a field its level must hold is still empty, and says which.

import { useState } from 'react'
import { postConfirm } from './deckApi.js'
import { applyConfirmed } from './deckState.js'
import { DrawerToggle, RowDrawer } from './RowDrawer.jsx'
import RowCells from './RowCells.jsx'
import RowHead from './RowHead.jsx'
import { errorText } from './YourTurnRow.jsx'
import { useGoToConversation } from './useGoToConversation.js'
import { counterpartOf, rowOf } from './yourTurnRow.js'

export default function ProvisionalRow({ entry, tab, today, t }) {
  const row = rowOf(entry, today)
  const counterpart = counterpartOf(row.counterpart, tab)
  const { go, opening, error: openError } = useGoToConversation(counterpart)
  const [open, setOpen] = useState(false)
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

  const button = (
    <button type="button" className="deck-turn-button" disabled={busy} onClick={confirm} data-testid="deck-confirm">{t('deck.turn_confirm_provisional')}</button>
  )
  const shown = error || openError
  return (
    <article className="deck-turn-row deck-turn-row-provisional" data-testid="deck-provisional-row" data-book={row.book} data-item={row.id}>
      <DrawerToggle open={open} onToggle={() => setOpen(!open)} title={row.title} t={t} />
      <RowHead row={row} onGo={go}>
        <span className="deck-turn-line" data-testid="deck-row-provisional-note">{t('deck.turn_provisional_note')}</span>
      </RowHead>
      <RowCells row={row} counterpart={counterpart} t={t} onGo={go} busy={opening} stateKey="deck.list_provisional" extra={button} />
      {open && <RowDrawer row={row} counterpart={counterpart} t={t} />}
      {shown && <p className="deck-turn-error" role="alert" data-testid="deck-row-error">{errorText(shown, t)}</p>}
    </article>
  )
}
