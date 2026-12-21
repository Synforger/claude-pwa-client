// A thing the operator does with their own hands (a do): a request made for them with no recommendation. The row shows the way, the title, what makes it done and its day;
// the head of the row always holds "Talk ›", "Did it" (the row is done at once; the sentence in the line beside it, if any, is kept as the proof and told to the tab that made the row) and the one line for that
// sentence. A do is not answered: it stays until the operator presses "Did it", the machine's own check holds, or the tab that made it closes it on their words. A row of another machine is read here and done there.

import { useState } from 'react'
import { postState } from './deckApi.js'
import { applyDone } from './deckState.js'
import { DrawerToggle } from './RowDrawer.jsx'
import RowCells from './RowCells.jsx'
import RowHead from './RowHead.jsx'
import ProposalNote from './ProposalNote.jsx'
import { doPrefill } from './talkPrefill.js'
import { useGoToConversation } from './useGoToConversation.js'
import { errorText } from './YourTurnRow.jsx'
import { counterpartOf, rowOf } from './yourTurnRow.js'

function Field({ name, testid, children }) {
  return (
    <div className="deck-turn-field" data-testid={testid}>
      <dt>{name}</dt>
      <dd>{children}</dd>
    </div>
  )
}

/** @param {{ turn: object, columns: string[], today: string | null, t: Function }} props `turn` is the row of the table (`turnRowOf`): the entry, the tab that made it and where it belongs */
export default function DoRow({ turn, columns, today, t }) {
  const row = rowOf(turn.entry, today)
  const counterpart = counterpartOf(row.counterpart, turn.tab)
  const here = !row.machine
  const { go, opening, error: openError } = useGoToConversation(here ? counterpart : null, here ? { book: row.book, id: row.id } : null, null, doPrefill(row, t))
  const [open, setOpen] = useState(false)
  const [note, setNote] = useState('')
  const [doing, setDoing] = useState(false)
  const [error, setError] = useState(null)

  const did = async () => {
    setDoing(true)
    setError(null)
    try {
      const { item } = await postState({ book: row.book, id: row.id, to: 'done', evidence: note.trim() })
      applyDone(item)
    } catch (caught) {
      setError(caught)
      setDoing(false)
    }
  }

  const days = [row.due && t('deck.list_due', { date: row.due }), row.deadline && t('deck.list_deadline', { date: row.deadline })].filter(Boolean)
  const shown = error || openError
  return (
    <div className="deck-table-row deck-turn-row deck-do-row" data-testid="deck-do-row" data-line-id={`turn:${turn.key}`} data-book={row.book} data-item={row.id} data-machine={row.machine || undefined}>
      <DrawerToggle open={open} onToggle={() => setOpen(!open)} title={row.title} t={t} />
      <RowHead row={row} onGo={here ? go : null} lock={row.needsHuman ? t('deck.turn_human_mark') : undefined}>
        {row.doneCondition && <span className="deck-turn-line deck-do-condition" data-testid="deck-do-condition">{t('deck.do_done_when', { text: row.doneCondition })}</span>}
        {row.recheck && <span className="deck-turn-line deck-turn-recheck" data-testid="deck-row-recheck">{t('deck.turn_recheck')}</span>}
      </RowHead>
      <RowCells row={row} columns={columns} places={turn.places} counterpart={counterpart} t={t} onGo={null} busy={opening} />
      <div className="deck-do-actions" data-testid="deck-do-actions">
        {here ? (
          <>
            {go && <button type="button" className="deck-turn-link" disabled={opening} onClick={go} data-testid="deck-do-go">{t('deck.turn_go')}</button>}
            <button type="button" className="deck-turn-button deck-turn-button-primary" disabled={doing} onClick={did} data-testid="deck-do-did">{t('deck.do_did')}</button>
            <ProposalNote value={note} busy={doing} onChange={setNote} t={t} />
          </>
        ) : (
          (row.talkUrl || row.openUrl) && <a className="deck-turn-link" href={row.talkUrl || row.openUrl} target="_blank" rel="noopener noreferrer" data-testid="deck-row-talk-there">{t('deck.turn_go')}</a>
        )}
      </div>
      {open && (
        <div className="deck-turn-drawer" data-testid="deck-row-drawer">
          <dl className="deck-turn-fields">
            {row.doneCondition && <Field name={t('deck.do_d_done_when')} testid="deck-drawer-done-condition">{row.doneCondition}</Field>}
            {days.length > 0 && <Field name={t('deck.turn_d_days')} testid="deck-drawer-days">{days.join(' · ')}</Field>}
            {counterpart?.name && <Field name={t('deck.do_d_made_by')} testid="deck-drawer-asked">{counterpart.name}</Field>}
            {row.why && <Field name={t('deck.turn_d_why')} testid="deck-drawer-why">{row.why}</Field>}
          </dl>
          {row.needsHuman && <p className="deck-turn-human-note" data-testid="deck-row-human">🔒 {t('deck.do_human_note')}</p>}
        </div>
      )}
      {shown && <p className="deck-turn-error" role="alert" data-testid="deck-row-error">{errorText(shown, t)}</p>}
    </div>
  )
}
