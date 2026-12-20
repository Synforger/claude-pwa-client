// The box under the buttons of a proposal's head: one sentence the operator writes with the decision (it may stay empty), sent with "Send" and shut with "Cancel".
// What it sends is the card's own (decide or take back); the box only holds the words and says which of the two it is for.

import { useEffect, useRef } from 'react'

/** @param {{ kind: 'decide' | 'withdraw', value: string, busy: boolean, onChange: (text: string) => void, onSend: () => void, onCancel: () => void, t: Function }} props */
export default function ProposalNote({ kind, value, busy, onChange, onSend, onCancel, t }) {
  const field = useRef(null)
  useEffect(() => { field.current?.focus() }, [])

  return (
    <div className="deck-proposal-note" data-testid="deck-proposal-note" data-kind={kind}>
      <textarea
        ref={field}
        className="deck-proposal-note-input"
        data-testid="deck-proposal-note-input"
        rows={2}
        value={value}
        disabled={busy}
        placeholder={t(`deck.proposal_note_placeholder_${kind}`)}
        aria-label={t(`deck.proposal_note_placeholder_${kind}`)}
        onChange={(event) => onChange(event.target.value)}
      />
      <span className="deck-proposal-note-buttons">
        <button type="button" className="deck-turn-button deck-turn-button-primary" disabled={busy} onClick={onSend} data-testid="deck-proposal-note-send">{t('deck.proposal_note_send')}</button>
        <button type="button" className="deck-turn-button" disabled={busy} onClick={onCancel} data-testid="deck-proposal-note-cancel">{t('deck.proposal_note_cancel')}</button>
      </span>
    </div>
  )
}
