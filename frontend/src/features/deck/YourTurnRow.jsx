// A row that waits for the operator. It is shut at first: the ▸, the head (the title, with the recommendation in one line under it) and the cells of its fixed columns. Under them stands the line of actions: "Talk ›"
// (to the conversation of the tab, opening the tab first when it sleeps or is gone, where the recommendation is argued about), the one button that decides by the recommendation (the operator's own write, which
// also finishes a row only a human's answer can finish) and the one line that writes the tab. A row in review shows what to look at instead, and "Pass" / "Send back" stand where the deciding button does. An answer other than the recommendation is said in the conversation or in that line. The drawer holds the rest of
// what the row says.

import { machineLabel } from './agentNames.js'
import { refusedEntries, refusedLine } from './refusedRows.js'
import { useState } from 'react'
import { DeckApiError, postAnswer } from './deckApi.js'
import { applyAnswered, applyDone } from './deckState.js'
import { runRowWrite, useRowWrite } from './rowWrites.js'
import { DrawerToggle, RowDrawer } from './RowDrawer.jsx'
import RowCells, { TalkThere } from './RowCells.jsx'
import RecommendLine from './RecommendLine.jsx'
import RefLine from './RefLine.jsx'
import ReviewActions from './ReviewActions.jsx'
import RowHead from './RowHead.jsx'
import RowSend from './RowSend.jsx'
import { touchText } from './lastTouch.js'
import { questionPrefill } from './talkPrefill.js'
import { useGoToConversation } from './useGoToConversation.js'
import { counterpartOf, rowOf } from './yourTurnRow.js'

// The words of a failure for the screen. The backend's own sentence names the tab that is gone, and a tab's id is not for the operator's eyes.
const SCREEN_WORDS = { deck_tab_gone: 'deck.error_tab_gone', deck_peer_version_old: 'deck.error_peer_version_old' }

/** A failure in the operator's words. `titleOf(item, entry)` (when the screen can give the title of a row) turns a refusal of a decision into one line for each
 *  row it is about, never the commands the backend's own sentence tells a tab. */
export const errorText = (error, t, titleOf = null) => {
  if (!(error instanceof DeckApiError) || error.code === 'network') return t('deck.error_network')
  const refused = titleOf ? refusedEntries(error, t) : []
  if (refused.length) return refused.map((one) => refusedLine(one, titleOf, t)).join('\n')
  // The other machine does not answer: the card says so (with the machine) and that nothing was written; a call that left may have been written there, which a new read shows
  if (error.code === 'deck_peer_no_answer') return t(error.params?.sent ? 'deck.error_peer_no_answer_sent' : 'deck.error_peer_no_answer', { machine: error.params?.machine ? machineLabel(error.params.machine) : '' })
  return SCREEN_WORDS[error.code] ? t(SCREEN_WORDS[error.code], { machine: machineLabel(error.params?.machine) }) : error.message
}

/** @param {{ turn: object, places?: number, columns: string[], today: string | null, t: Function }} props `turn` is the row of the table (`turnRowOf`): the entry, the tab that asks and where it belongs */
export default function YourTurnRow({ turn, places, columns, today, t }) {
  const row = rowOf(turn.entry, today)
  const counterpart = counterpartOf(row.counterpart, turn.tab)
  // A row of another machine is read here and talked about there: it has no conversation on this machine and nothing the operator writes
  const here = !row.machine
  const { go, opening, error: openError } = useGoToConversation(here ? counterpart : null, here ? { book: row.book, id: row.id } : null, null, questionPrefill(row, t))
  const [open, setOpen] = useState(false)
  const { busy: deciding, error } = useRowWrite({ book: row.book, id: row.id })

  const decide = () => runRowWrite({ book: row.book, id: row.id }, async () => {
    const { item } = await postAnswer({ book: row.book, id: row.id, recommend: true })
    applyAnswered(item)
  })

  const shown = error || openError
  return (
    <div className={`deck-table-row deck-turn-row${row.state === 'waiting' ? ' deck-turn-row-waiting' : ''}`} data-testid="deck-row" data-book={row.book} data-item={row.id} data-machine={row.machine || undefined}>
      <DrawerToggle open={open} onToggle={() => setOpen(!open)} title={row.title} t={t} />
      <RowHead row={row} onGo={go} places={places} lock={row.needsHuman ? t('deck.turn_human_mark') : undefined}>
        {row.touchKnown && <span className="deck-turn-line deck-turn-touch" data-testid="deck-row-touch">{touchText(row.touch, t)}</span>}
        {row.recommendation && <RecommendLine text={row.recommendation} t={t} />}
        {row.review && <span className="deck-turn-line deck-turn-review" data-testid="deck-row-review">{t('deck.review_show')} <RefLine text={row.review.note} /></span>}
        {row.question && <span className="deck-turn-line deck-turn-question" data-testid="deck-row-question">{t('deck.turn_asks', { text: row.question })}</span>}
        {row.waiting && <span className="deck-turn-line" data-testid="deck-row-waiting">{t('deck.turn_waiting', { text: row.waiting })}</span>}
        {row.recheck && <span className="deck-turn-line deck-turn-recheck" data-testid="deck-row-recheck">{t('deck.turn_recheck')}</span>}
      </RowHead>
      <RowCells row={row} columns={columns} places={turn.places} counterpart={counterpart} t={t} />
      {here ? (
        <div className="deck-do-actions deck-turn-actions" data-testid="deck-turn-actions">
          {go && <button type="button" className="deck-turn-link" disabled={opening} onClick={go} data-testid="deck-row-go">{t('deck.turn_go')}</button>}
          {row.recommendation && (
            <button type="button" className="deck-turn-button deck-turn-button-primary" disabled={deciding} onClick={decide} data-testid="deck-decide">{t('deck.turn_decide')}</button>
          )}
          {row.review && <ReviewActions item={{ book: row.book, id: row.id }} onDone={applyDone} t={t} />}
          <RowSend item={{ book: row.book, id: row.id }} t={t} testId="deck-row-send" />
        </div>
      ) : (row.talkUrl || row.openUrl) && (
        <div className="deck-do-actions deck-turn-actions" data-testid="deck-turn-actions"><TalkThere row={row} t={t} /></div>
      )}
      {open && (
        <RowDrawer row={row} counterpart={counterpart} t={t}>
          {row.needsHuman && <p className="deck-turn-human-note" data-testid="deck-row-human">🔒 {t('deck.turn_human_note')}</p>}
        </RowDrawer>
      )}
      {shown && <p className="deck-turn-error" role="alert" data-testid="deck-row-error">{errorText(shown, t)}</p>}
    </div>
  )
}
