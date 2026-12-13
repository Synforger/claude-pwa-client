// One card of the "changed" column: what one tab already wrote on one day (the changes that did not wait for the operator), open to see every
// row it changed. Shut it shows the tab, the day, how many rows and the "Talk ›" to that tab (none when the tab is gone, which the backend says with
// `writer_alive`: a change of a gone tab has no conversation to go to); open, the rows with their old → new values and a button
// for each that puts it back; "Seen" takes the card out of the column.

import { useState } from 'react'
import { postSeenChanges } from './deckApi.js'
import { idsByBook } from './changesTree.js'
import { applyChangesSeen } from './deckState.js'
import ChangedEntry from './ChangedEntry.jsx'
import { DrawerToggle } from './RowDrawer.jsx'
import { errorText } from './YourTurnRow.jsx'
import { changedPrefill } from './talkPrefill.js'
import { useGoToConversation } from './useGoToConversation.js'
import { counterpartOf } from './yourTurnRow.js'

/** @param {{ card: object, tab: object | null, t: Function }} props `card.alive` says whether the tab that wrote is still there; `tab` is that tab from the list of tabs */
export default function ChangedCard({ card, tab, t }) {
  const counterpart = counterpartOf(card.tab, tab)
  const { go, opening, error: openError } = useGoToConversation(counterpart, null, null, changedPrefill(card, t))
  const [open, setOpen] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const who = counterpart?.name || t('deck.tab_gone_name')

  const seen = async () => {
    setBusy(true)
    setError(null)
    try {
      for (const [book, eventIds] of Object.entries(idsByBook(card.lines))) await postSeenChanges({ book, eventIds })
      applyChangesSeen(card.lines)
    } catch (caught) {
      setError(caught)
      setBusy(false)
    }
  }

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
        {card.alive && go && <button type="button" className="deck-turn-link" disabled={opening} onClick={go} data-testid="deck-changed-go">{t('deck.turn_go')}</button>}
      </div>
      {open && (
        <div className="deck-proposal-body" data-testid="deck-changed-body">
          <ul className="deck-changed-entries">
            {card.entries.map((entry) => <ChangedEntry key={entry.key} entry={entry} t={t} />)}
          </ul>
          <button type="button" className="deck-turn-button deck-turn-button-primary" disabled={busy} onClick={seen} data-testid="deck-changed-seen">{t('deck.changed_seen')}</button>
        </div>
      )}
      {shown && <p className="deck-turn-error" role="alert" data-testid="deck-changed-error-line">{errorText(shown, t)}</p>}
    </article>
  )
}
