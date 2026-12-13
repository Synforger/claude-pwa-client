// One entry of a proposal in its tree: a row put forward (a "+" before its title), or a change of a row, shown with what it would write
// (the old value struck out, then the new one; a move as the place it moves to) and a cancel as the title struck out with its reason.
// The button under it decides this entry alone.

import { useState } from 'react'
import { postConfirm, postConfirmEntry } from './deckApi.js'
import { applyEntryDecided } from './deckState.js'
import { bundleKey, proposalEntryKey } from './proposalData.js'
import { diffOf } from './proposalTree.js'
import { errorText } from './YourTurnRow.jsx'

function Diff({ line, t }) {
  const empty = t('deck.proposal_none')
  return (
    <span className="deck-proposal-diff" data-testid="deck-proposal-diff" data-field={line.field}>
      <span className="deck-proposal-field">{t(`deck.proposal_field_${line.field}`)}</span>
      <span className="deck-proposal-from">{line.from ?? empty}</span>
      <span aria-hidden="true">→</span>
      <span className="deck-proposal-to">{line.to ?? empty}</span>
    </span>
  )
}

/** @param {{ bundle: object, entry: object, t: Function }} props */
export default function ProposalEntry({ bundle, entry, t }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const added = entry.kind === 'add'
  const cancelled = !added && entry.cancel
  const lines = added ? [] : diffOf(entry)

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
    <span className="deck-proposal-entry" data-testid="deck-proposal-entry" data-kind={entry.kind} data-item={entry.item.id}>
      <span className="deck-turn-titleline">
        {added && <span className="deck-proposal-plus" aria-label={t('deck.proposal_adds')} title={t('deck.proposal_adds')} data-testid="deck-proposal-plus">+</span>}
        <span className={`deck-turn-title${cancelled ? ' deck-proposal-struck' : ''}`} data-testid="deck-proposal-title">{entry.item.title}</span>
      </span>
      {cancelled && <span className="deck-turn-line" data-testid="deck-proposal-cancel">{t('deck.proposal_cancel', { reason: entry.cancel })}</span>}
      {lines.map((line) => <Diff key={line.field} line={line} t={t} />)}
      <button type="button" className="deck-turn-button" disabled={busy} onClick={confirm} data-testid="deck-proposal-confirm">
        {t(added ? 'deck.proposal_confirm_add' : 'deck.proposal_confirm_change')}
      </button>
      {error && <span className="deck-turn-error" role="alert" data-testid="deck-proposal-error">{errorText(error, t)}</span>}
    </span>
  )
}
