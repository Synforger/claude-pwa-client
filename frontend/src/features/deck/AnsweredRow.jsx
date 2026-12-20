// A row the operator answered. It stays, shut at first, with the answer under its title, the time it was answered in the due column and the "Talk ›"
// at its right (the conversation goes on there). Its drawer holds what the row said and the answer, and the operator's own words when a tab wrote
// the answer with them.

import { useState } from 'react'
import { DrawerToggle, RowDrawer } from './RowDrawer.jsx'
import RowCells from './RowCells.jsx'
import RowHead from './RowHead.jsx'
import { errorText } from './YourTurnRow.jsx'
import { answeredPrefill } from './talkPrefill.js'
import { useGoToConversation } from './useGoToConversation.js'
import { counterpartOf, rowOf } from './yourTurnRow.js'

export default function AnsweredRow({ entry, tab, today, t }) {
  const row = rowOf(entry, today)
  const counterpart = counterpartOf(row.counterpart, tab)
  const here = !row.machine
  const { go, opening, error } = useGoToConversation(here ? counterpart : null, here ? { book: row.book, id: row.id } : null, null, answeredPrefill(row, t))
  const [open, setOpen] = useState(false)
  return (
    <article className="deck-turn-row" data-testid="deck-answered-row" data-book={row.book} data-item={row.id} data-machine={row.machine || undefined}>
      <DrawerToggle open={open} onToggle={() => setOpen(!open)} title={row.title} t={t} />
      <RowHead row={row} onGo={go}>
        {row.answer && (
          <span className="deck-turn-line deck-turn-answer" data-testid="deck-row-answer">{t('deck.turn_answer', { text: row.answer })}</span>
        )}
      </RowHead>
      <RowCells row={row} counterpart={counterpart} t={t} onGo={go} busy={opening} stateKey="deck.state_answered" whenText={row.answeredAt} />
      {open && <RowDrawer row={row} counterpart={counterpart} t={t} />}
      {error && <p className="deck-turn-error" role="alert" data-testid="deck-row-error">{errorText(error, t)}</p>}
    </article>
  )
}
