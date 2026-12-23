// One card of the changes, as one row of the table of "your turn": what one tab already wrote on one day (the changes that did not wait for the operator), open to see every row it changed. Its title cell says
// the day and how many rows (the tab is in its column), and, always in the line of actions under the cells, "Talk ›" to the tab that wrote them (to the tab of the tier that holds the first row when that tab is gone; the sentence
// about the changes is only written in the field of the conversation), "Seen" (the card leaves the table), "Put back" (every change of the card that has a way back is written back through the operator's
// own doors and the card leaves the table; the ones with none stay, and the card says which and why; a change of state is one of them) and one line for a sentence (it may be empty): a press acts at once, with the sentence in the line
// (trimmed) if there is one, which is kept in the record of the rows and told to the tab that wrote the changes. There is no second step. Open, the rows with their old → new values, each with its own "Put back". A card that stands under two headings is one: a press holds every place of it (sharedRowState.js).

import { useState } from 'react'
import { markSeen, revertCard } from './changedActions.js'
import { canRevert } from './changesTree.js'
import ChangedEntry from './ChangedEntry.jsx'
import ProposalNote from './ProposalNote.jsx'
import RowCells from './RowCells.jsx'
import RowHead from './RowHead.jsx'
import { DrawerToggle } from './RowDrawer.jsx'
import { changedPrefill } from './talkPrefill.js'
import { useGoToConversation } from './useGoToConversation.js'
import { useSharedRowState } from './sharedRowState.js'
import { errorText } from './YourTurnRow.jsx'
import { counterpartOf } from './yourTurnRow.js'

// What a card holds while the operator looks at it: 'seen' or 'revert' while a press is on its way (the buttons and the line cannot be used then), the failure, the sentence of its line,
// and the rows that keep a change a put back could not undo (said under the row)
const UNTOUCHED = Object.freeze({ pressed: null, error: null, note: '', left: Object.freeze([]) })

/** @param {{ turn: object, places?: number, columns: string[], t: Function }} props `turn` is the row of the table (`turnRowOf`): `payload` is the card, `tab` the tab that wrote */
export default function ChangedCard({ turn, places, columns, t }) {
  const card = turn.payload
  const counterpart = counterpartOf(card.tab, turn.tab)
  const [open, setOpen] = useState(false)
  const [{ pressed, error, note, left }, patch] = useSharedRowState(turn.key, UNTOUCHED)
  const who = counterpart?.name || t('deck.tab_gone_name')
  const busy = pressed !== null
  const label = turn.item.title
  // A tab that is gone has no conversation: the door of the first row names the tab of the tier that holds it
  const first = card.entries[0]
  const viaRow = counterpart?.kind === 'gone' && first ? { book: first.book, id: first.itemId } : null
  const { go, opening, error: openError } = useGoToConversation(counterpart, viaRow, null, changedPrefill(label, t))
  const anyBack = card.entries.some(canRevert)

  const seen = async () => {
    patch({ pressed: 'seen', error: null })
    try {
      await markSeen(card.lines, { decision: 'seen', note: note.trim(), label })
    } catch (caught) {
      patch({ error: caught, pressed: null })
    }
  }

  const putBack = async () => {
    patch({ pressed: 'revert', error: null, left: [] })
    try {
      const { left: kept, failure } = await revertCard(card, { note: note.trim(), label })
      patch(failure ? { left: kept, error: failure } : { left: kept, note: '' })
    } catch (caught) {
      patch({ error: caught })
    }
    patch({ pressed: null })
  }

  const titles = (entries) => entries.map((entry) => t('deck.proposal_quoted', { title: entry.item.title })).join(t('deck.proposal_n_sep')).trim()
  const heading = (
    <>
      <span data-testid="deck-changed-day">{card.day}</span> <span className="deck-tag" data-testid="deck-changed-count">{t('deck.proposal_count', { count: card.entries.length })}</span>
    </>
  )
  // what the columns say of the row; a card has no day of its own
  const cells = { machine: null, state: turn.state, due: '', deadline: '', dueMark: null, isOperator: false, tier: turn.tier }
  const shown = error || openError
  return (
    <div className="deck-table-row deck-turn-row deck-turn-changed" data-testid="deck-changed" data-day={card.day}>
      <DrawerToggle open={open} onToggle={() => setOpen(!open)} title={who} t={t} />
      <RowHead row={{ title: heading, level: 'changed' }} onGo={null} places={places} />
      <RowCells row={cells} columns={columns} places={turn.places} counterpart={counterpart} t={t} onGo={null} />
      <div className="deck-do-actions deck-turn-actions" data-testid="deck-changed-actions">
        {go && <button type="button" className="deck-turn-link" disabled={opening} onClick={go} data-testid="deck-changed-go">{t('deck.turn_go')}</button>}
        <button type="button" className="deck-turn-button deck-turn-button-primary" disabled={busy} onClick={seen} data-testid="deck-changed-seen">{t('deck.changed_seen')}</button>
        <button type="button" className="deck-turn-button" disabled={busy || !anyBack} onClick={putBack} data-testid="deck-changed-revert-all">{t('deck.changed_revert')}</button>
        <ProposalNote value={note} busy={busy} onChange={(text) => patch({ note: text })} t={t} />
      </div>
      {open && (
        <div className="deck-turn-drawer deck-proposal-body" data-testid="deck-changed-body">
          <ul className="deck-changed-entries">
            {card.entries.map((entry) => <ChangedEntry key={entry.key} entry={entry} t={t} />)}
          </ul>
        </div>
      )}
      {left.length > 0 && <p className="deck-turn-line deck-turn-left" data-testid="deck-changed-left">{t('deck.changed_left', { count: left.length, titles: titles(left) })}</p>}
      {shown && <p className="deck-turn-error" role="alert" data-testid="deck-changed-error-line">{errorText(shown, t)}</p>}
    </div>
  )
}
