// The news that a row the operator asked for is done by someone else: the way, the title, "done" and when, with "Talk ›" to the tab that closed it, "Seen" (the news leaves the picture,
// as the card of the changes does: a line of the record that names the line that closed the row) and the one line for a sentence, kept in the record and told to the tab. The news also goes by itself
// after the days the backend keeps it.

import { useState } from 'react'
import { markSeen } from './changedActions.js'
import { applyNewsSeen } from './deckState.js'
import { DrawerToggle } from './RowDrawer.jsx'
import RowCells, { TalkThere } from './RowCells.jsx'
import RowHead from './RowHead.jsx'
import ProposalNote from './ProposalNote.jsx'
import { newsPrefill } from './talkPrefill.js'
import { useGoToConversation } from './useGoToConversation.js'
import { errorText } from './YourTurnRow.jsx'
import { counterpartOf, rowOf, stampText } from './yourTurnRow.js'

/** @param {{ turn: object, columns: string[], today: string | null, t: Function }} props `turn` is the row of the table (`turnRowOf`): `payload` is the line of the look (`{ item, event_id, at, writer_id }`), `tab` the tab that closed the row */
export default function NewsRow({ turn, columns, today, t }) {
  const line = turn.payload
  const row = rowOf(turn.entry, today)
  const counterpart = counterpartOf(line.writer_id, turn.tab)
  const here = !row.machine
  const { go, opening, error: openError } = useGoToConversation(here ? counterpart : null, here ? { book: row.book, id: row.id } : null, null, newsPrefill(row, t))
  const [open, setOpen] = useState(false)
  const [note, setNote] = useState('')
  const [seeing, setSeeing] = useState(false)
  const [error, setError] = useState(null)

  const seen = async () => {
    setSeeing(true)
    setError(null)
    try {
      const lines = [{ book: row.book, eventId: line.event_id }]
      await markSeen(lines, { decision: 'seen', note: note.trim(), label: row.title })
      applyNewsSeen(lines)
    } catch (caught) {
      setError(caught)
      setSeeing(false)
    }
  }

  const shown = error || openError
  return (
    <div className="deck-table-row deck-turn-row deck-news-row" data-testid="deck-news-row" data-book={row.book} data-item={row.id} data-machine={row.machine || undefined}>
      <DrawerToggle open={open} onToggle={() => setOpen(!open)} title={row.title} t={t} />
      <RowHead row={row} onGo={here ? go : null}>
        {row.requestText && <span className="deck-turn-line" data-testid="deck-news-request">{t('deck.turn_sum_request', { text: row.requestText })}</span>}
      </RowHead>
      <RowCells row={row} columns={columns} places={turn.places} counterpart={counterpart} t={t} onGo={null} stateKey="deck.state_done" stateWhen={stampText(line.at)} />
      <div className="deck-do-actions" data-testid="deck-news-actions">
        {here ? (
          <>
            {go && <button type="button" className="deck-turn-link" disabled={opening} onClick={go} data-testid="deck-news-go">{t('deck.turn_go')}</button>}
            <button type="button" className="deck-turn-button deck-turn-button-primary" disabled={seeing} onClick={seen} data-testid="deck-news-seen">{t('deck.changed_seen')}</button>
            <ProposalNote value={note} busy={seeing} onChange={setNote} t={t} />
          </>
        ) : (
          <TalkThere row={row} t={t} />
        )}
      </div>
      {open && (
        <div className="deck-turn-drawer" data-testid="deck-row-drawer">
          <dl className="deck-turn-fields">
            {row.evidence && <div className="deck-turn-field"><dt>{t('deck.turn_d_evidence')}</dt><dd>{row.evidence}</dd></div>}
            {row.doneCondition && <div className="deck-turn-field"><dt>{t('deck.do_d_done_when')}</dt><dd>{row.doneCondition}</dd></div>}
          </dl>
        </div>
      )}
      {shown && <p className="deck-turn-error" role="alert" data-testid="deck-row-error">{errorText(shown, t)}</p>}
    </div>
  )
}
