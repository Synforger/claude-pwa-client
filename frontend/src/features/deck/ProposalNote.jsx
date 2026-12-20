// The one line beside the buttons of a proposal's head, always there: a sentence the operator may write with the decision (it may stay empty). "Pass" and "Take back" decide at once
// and send what is in the line, trimmed (the card's own `decide` and `withdraw` do that); the line only holds the words, and nothing in it sends. While a decision is on its way
// it cannot be written in, and when the decision is refused the words stay in it.

/** @param {{ value: string, busy: boolean, onChange: (text: string) => void, t: Function }} props */
export default function ProposalNote({ value, busy, onChange, t }) {
  return (
    <input
      type="text"
      className="deck-proposal-note-input"
      data-testid="deck-proposal-note-input"
      value={value}
      disabled={busy}
      placeholder={t('deck.proposal_note_placeholder')}
      aria-label={t('deck.proposal_note_placeholder')}
      onChange={(event) => onChange(event.target.value)}
    />
  )
}
