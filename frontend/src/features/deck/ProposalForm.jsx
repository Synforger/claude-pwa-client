// What a proposal is put forward with, read from the top in the order the operator thinks in when the card is opened: what happened since they last touched it,
// how things stand now, what passing it would do, and why. The words are the bundle's own (`since_last`, `now_state`, `if_passed`, `reason`); a bundle made before
// there were three of them has none and draws nothing here (its reason stays in the head, as it was). Used by `ProposalCard.jsx`.

const PARTS = [
  ['since-last', 'since_last', 'deck.proposal_f_since_last'],
  ['now', 'now_state', 'deck.proposal_f_now'],
  ['if-passed', 'if_passed', 'deck.proposal_f_if_passed'],
  ['reason', 'reason', 'deck.proposal_f_reason'],
]

/** Whether the bundle holds the sentences it is put forward with now (one made before them does not). */
export const hasForm = (bundle) => !!(bundle.since_last || bundle.now_state || bundle.if_passed)

/** @param {{ bundle: object, t: Function }} props */
export default function ProposalForm({ bundle, t }) {
  if (!hasForm(bundle)) return null
  return (
    <div className="deck-turn-form deck-proposal-form" data-testid="deck-proposal-form">
      {PARTS.filter(([, field]) => bundle[field]).map(([name, field, key]) => (
        <section key={name} className="deck-turn-form-part" data-testid={`deck-proposal-form-${name}`}>
          <h4 className="deck-turn-form-title">{t(key)}</h4>
          <p className="deck-turn-form-text">{bundle[field]}</p>
        </section>
      ))}
    </div>
  )
}
