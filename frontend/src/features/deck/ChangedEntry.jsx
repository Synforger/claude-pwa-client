// One row of a card of the "changed" column: the row (its level tag and title) and what the tab changed in it (a row made, the old value → the new
// one of each field, a cancel with its reason, a new place among the brothers), with the button that puts it back as it was.

import { useState } from 'react'
import { applyRevertSteps, markSeen, settledLines } from './changedActions.js'
import DiffLine from './DiffLine.jsx'
import LevelTag from './LevelTag.jsx'
import { canRevert } from './changesTree.js'
import { errorText } from './YourTurnRow.jsx'

/** Put the entry back through the operator's own doors, then mark the lines it settles seen (no sentence: the card's head is where the operator writes one). */
async function putBack(entry) {
  await applyRevertSteps(entry)
  await markSeen(settledLines([entry]))
}

/** @param {{ entry: object, t: Function }} props */
export default function ChangedEntry({ entry, t }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const cancelled = entry.cancel !== null

  const revert = async () => {
    setBusy(true)
    setError(null)
    try {
      await putBack(entry)
    } catch (caught) {
      setError(caught)
      setBusy(false)
    }
  }

  return (
    <li className="deck-changed-entry" data-testid="deck-changed-entry" data-item={entry.itemId}>
      <span className="deck-turn-titleline">
        <LevelTag level={entry.item.level} />
        {entry.added && <span className="deck-proposal-plus" title={t('deck.changed_made')} data-testid="deck-changed-made">+</span>}
        <span className={`deck-turn-title${cancelled ? ' deck-proposal-struck' : ''}`} data-testid="deck-changed-title">{entry.item.title}</span>
      </span>
      {cancelled && <span className="deck-turn-line" data-testid="deck-changed-cancel">{entry.cancel ? t('deck.proposal_cancel', { reason: entry.cancel }) : t('deck.changed_cancelled')}</span>}
      {entry.diffs.map((line) => <DiffLine key={line.field} line={line} t={t} />)}
      {entry.order && <span className="deck-turn-line" data-testid="deck-changed-order">{t('deck.changed_order', { from: (entry.order.from ?? 0) + 1, to: (entry.order.to ?? 0) + 1 })}</span>}
      {canRevert(entry) && <button type="button" className="deck-turn-button" disabled={busy} onClick={revert} data-testid="deck-changed-revert">{t('deck.changed_revert')}</button>}
      {error && <span className="deck-turn-error" role="alert" data-testid="deck-changed-error">{errorText(error, t)}</span>}
    </li>
  )
}
