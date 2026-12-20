// One card of the "changed" column: what one tab already wrote on one day (the changes that did not wait for the operator), open to see every row it changed. Shut it shows the tab,
// the day and how many rows, and, always in the head beside them, "Talk ›" to the tab that wrote them (to the tab of the tier that holds the first row when that tab is gone; the sentence
// about the changes is only written in the field of the conversation), "Seen" (the card leaves the column), "Put back" (every change of the card that has a way back is written back through the operator's
// own doors and the card leaves the column; the ones with none stay, and the card says which and why; a change of state is one of them) and one line for a sentence (it may be empty): a press acts at once, with the sentence in the line
// (trimmed) if there is one, which is kept in the record of the rows and told to the tab that wrote the changes. There is no second step. Open, the rows with their old → new values, each with its own "Put back".

import { useState } from 'react'
import { markSeen, revertCard } from './changedActions.js'
import { canRevert } from './changesTree.js'
import ChangedEntry from './ChangedEntry.jsx'
import ProposalNote from './ProposalNote.jsx'
import { DrawerToggle } from './RowDrawer.jsx'
import { changedPrefill } from './talkPrefill.js'
import { useGoToConversation } from './useGoToConversation.js'
import { errorText } from './YourTurnRow.jsx'
import { counterpartOf } from './yourTurnRow.js'

/** @param {{ card: object, tab: object | null, t: Function }} props `tab` is the tab that wrote, from the list of tabs */
export default function ChangedCard({ card, tab, t }) {
  const counterpart = counterpartOf(card.tab, tab)
  const [open, setOpen] = useState(false)
  // 'seen' or 'revert' while a press is on its way (the buttons and the line cannot be used then)
  const [pressed, setPressed] = useState(null)
  const [error, setError] = useState(null)
  const [note, setNote] = useState('')
  // The rows that keep a change a put back could not undo, said under the head
  const [left, setLeft] = useState([])
  const who = counterpart?.name || t('deck.tab_gone_name')
  const busy = pressed !== null
  const label = t('deck.changed_label', { day: card.day, count: card.entries.length })
  // A tab that is gone has no conversation: the door of the first row names the tab of the tier that holds it
  const first = card.entries[0]
  const viaRow = counterpart?.kind === 'gone' && first ? { book: first.book, id: first.itemId } : null
  const { go, opening, error: openError } = useGoToConversation(counterpart, viaRow, null, changedPrefill(label, t))
  const anyBack = card.entries.some(canRevert)

  const seen = async () => {
    setPressed('seen')
    setError(null)
    try {
      await markSeen(card.lines, { decision: 'seen', note: note.trim(), label })
    } catch (caught) {
      setError(caught)
      setPressed(null)
    }
  }

  const putBack = async () => {
    setPressed('revert')
    setError(null)
    setLeft([])
    try {
      const { left: kept, failure } = await revertCard(card, { note: note.trim(), label })
      setLeft(kept)
      if (failure) setError(failure)
      else setNote('')
    } catch (caught) {
      setError(caught)
    }
    setPressed(null)
  }

  const titles = (entries) => entries.map((entry) => t('deck.proposal_quoted', { title: entry.item.title })).join(t('deck.proposal_n_sep')).trim()
  const shown = error || openError
  return (
    <article className="deck-proposal deck-changed" data-testid="deck-changed" data-day={card.day}>
      <div className="deck-proposal-head">
        <DrawerToggle open={open} onToggle={() => setOpen(!open)} title={who} t={t} />
        <span className="deck-proposal-who">
          <span className="deck-proposal-tab" data-testid="deck-changed-tab">{counterpart?.kind === 'fork' ? `⑂ ${who}` : who}</span>
          <span className="deck-proposal-name" data-testid="deck-changed-day">{card.day}</span>
          <span className="deck-tag" data-testid="deck-changed-count">{t('deck.proposal_count', { count: card.entries.length })}</span>
        </span>
        <span className="deck-proposal-actions" data-testid="deck-changed-actions">
          {go && <button type="button" className="deck-turn-link" disabled={opening} onClick={go} data-testid="deck-changed-go">{t('deck.turn_go')}</button>}
          <button type="button" className="deck-turn-button deck-turn-button-primary" disabled={busy} onClick={seen} data-testid="deck-changed-seen">{t('deck.changed_seen')}</button>
          <button type="button" className="deck-turn-button" disabled={busy || !anyBack} onClick={putBack} data-testid="deck-changed-revert-all">{t('deck.changed_revert')}</button>
          <ProposalNote value={note} busy={busy} onChange={setNote} t={t} />
        </span>
      </div>
      {open && (
        <div className="deck-proposal-body" data-testid="deck-changed-body">
          <ul className="deck-changed-entries">
            {card.entries.map((entry) => <ChangedEntry key={entry.key} entry={entry} t={t} />)}
          </ul>
        </div>
      )}
      {left.length > 0 && <p className="deck-turn-line" data-testid="deck-changed-left">{t('deck.changed_left', { count: left.length, titles: titles(left) })}</p>}
      {shown && <p className="deck-turn-error" role="alert" data-testid="deck-changed-error-line">{errorText(shown, t)}</p>}
    </article>
  )
}
