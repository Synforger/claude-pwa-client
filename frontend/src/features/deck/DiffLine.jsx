// One field of a change, as the old value struck out and the new one after it (`from` and `to` are text; null is "none"). Used by the entries of the
// proposals and of the changes the tabs already wrote.

/** @param {{ line: { field: string, from: string | null, to: string | null }, t: Function }} props */
export default function DiffLine({ line, t }) {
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
