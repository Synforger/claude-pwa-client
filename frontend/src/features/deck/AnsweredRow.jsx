// A row the operator answered. It stays, shut at first, with the answer under its title, "Answered" and the time it was answered in the state column, its own due day in the due column and the "Talk ›"
// at its right (the conversation goes on there). Its drawer holds what the row said and the answer, and the operator's own words when a tab wrote
// the answer with them.

import { useState } from 'react'
import { DrawerToggle, RowDrawer } from './RowDrawer.jsx'
import RowCells from './RowCells.jsx'
import RowHead from './RowHead.jsx'
import { errorText } from './YourTurnRow.jsx'
import { answeredPrefill } from './talkPrefill.js'
import { tierLabel } from './tierId.js'
import { useGoToConversation } from './useGoToConversation.js'
import { counterpartOf, rowOf } from './yourTurnRow.js'

/** @param {{ turn: object, columns: string[], today: string | null, t: Function }} props `turn` is the row of the table (`turnRowOf`): the entry, the tab it was asked by and where it belongs */
export default function AnsweredRow({ turn, columns, today, t }) {
  const row = rowOf(turn.entry, today)
  const counterpart = counterpartOf(row.counterpart, turn.tab)
  const here = !row.machine
  const { go, opening, error } = useGoToConversation(here ? counterpart : null, here ? { book: row.book, id: row.id } : null, null, answeredPrefill(row, t))
  const [open, setOpen] = useState(false)
  return (
    <div className="deck-table-row deck-turn-row" data-testid="deck-answered-row" data-book={row.book} data-item={row.id} data-machine={row.machine || undefined}>
      <DrawerToggle open={open} onToggle={() => setOpen(!open)} title={row.title} t={t} />
      <RowHead row={row} onGo={go}>
        {row.answer && (
          <span className="deck-turn-line deck-turn-answer" data-testid="deck-row-answer">{t('deck.turn_answer', { text: row.answer })}</span>
        )}
        {row.level === 'task' && (
          <span className="deck-turn-line deck-turn-moved" data-testid="deck-row-moved">
            {t(row.tier ? 'deck.turn_moved_to' : 'deck.turn_moved_to_nobody', { state: t(`deck.state_${row.state}`), tier: row.tier ? tierLabel(row.tier, { withAgent: false }) : '' })}
          </span>
        )}
        {row.dos.length > 0 && (
          <span className="deck-turn-line deck-turn-dos" data-testid="deck-row-dos">{t('deck.turn_dos_made', { titles: row.dos.join(t('deck.proposal_n_sep')) })}</span>
        )}
      </RowHead>
      <RowCells row={row} columns={columns} places={turn.places} counterpart={counterpart} t={t} onGo={go} busy={opening} stateKey="deck.state_answered" stateWhen={row.answeredAt} />
      {open && <RowDrawer row={row} counterpart={counterpart} t={t} />}
      {error && <p className="deck-turn-error" role="alert" data-testid="deck-row-error">{errorText(error, t)}</p>}
    </div>
  )
}
