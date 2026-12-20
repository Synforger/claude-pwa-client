// What one entry of a proposal says under its row in the list's own parts: for a cancel its reason, for a change the fields with the old value
// and the new one (a move as the place it leaves and the place it goes to), and the button that decides this entry alone (none for a proposal of another machine: it is decided there). A row put forward
// shows no fields, since the row itself is what is put forward.

import { useState } from 'react'
import { postConfirm, postConfirmEntry } from './deckApi.js'
import { applyEntryDecided } from './deckState.js'
import { bundleKey, proposalEntryKey } from './proposalData.js'
import { actionOf, diffOf } from './proposalTree.js'
import DiffLine from './DiffLine.jsx'
import { blockedWhy } from './refusedRows.js'
import { errorText } from './YourTurnRow.jsx'

/** @param {{ bundle: object, entry: object, t: Function }} props */
export default function ProposalEntry({ bundle, entry, t }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const action = actionOf(entry)
  const lines = action === 'add' ? [] : diffOf(entry)
  // What the decision of this entry would be refused for now: it is said before the button is pressed, and the button is not offered
  const blocked = entry.problems?.length ? blockedWhy(entry.problems, t) : ''

  const confirm = async () => {
    setBusy(true)
    setError(null)
    try {
      if (entry.id === null) await postConfirm({ book: bundle.book, id: entry.item.id })
      else await postConfirmEntry({ book: bundle.book, proposal: bundle.id, entry: entry.id })
      applyEntryDecided(bundleKey(bundle), proposalEntryKey(entry))
    } catch (caught) {
      setError(caught)
      setBusy(false)
    }
  }

  return (
    <span className="deck-proposal-entry" data-testid="deck-proposal-entry" data-kind={entry.kind} data-action={action} data-item={entry.item.id}>
      {action === 'cancel' && <span className="deck-task-note" data-testid="deck-proposal-cancel">{t('deck.proposal_cancel', { reason: entry.cancel })}</span>}
      {lines.map((line) => <DiffLine key={line.field} line={line} t={t} />)}
      {blocked && <span className="deck-turn-error" data-testid="deck-proposal-entry-blocked">{t('deck.proposal_entry_blocked', { why: blocked })}</span>}
      {!bundle.machine && !blocked && (
        <button type="button" className="deck-turn-button" disabled={busy} onClick={confirm} data-testid="deck-proposal-confirm">
          {t('deck.proposal_decide_row')}
        </button>
      )}
      {error && <span className="deck-turn-error" role="alert" data-testid="deck-proposal-error">{errorText(error, t, () => entry.item.title)}</span>}
    </span>
  )
}
