// The sentence written in the input field of the conversation the operator is sent to by "Talk ›", so that the talk starts with what it is about. The
// operator sends it themselves (it is only written, `state/inputPrefill.js`). A question is named by its title, as an answered row is. A bundle of the
// proposals is named by its sentence (an old bundle that has none, by the heading the card shows), a card of the changes by the first row it holds and what
// was done to it, an answered row by its title. Pure over the cards and the words. Used by `ProposalCard.jsx`, `ChangedCard.jsx` and `AnsweredRow.jsx`.

/** `About the proposal '<summary>': ` (the heading of the card when the bundle has no sentence). */
export function proposalPrefill(bundle, heading, t) {
  return t('deck.talk_prefill_proposal', { text: bundle.summary || heading })
}

/** What was done to the row of a changed entry, in one phrase: made, cancelled, its first field old → new, or its new place. Empty when the entry says nothing. */
export function whatChanged(entry, t) {
  if (entry.added) return t('deck.changed_made')
  if (entry.cancel !== null) return t('deck.changed_cancelled')
  const [diff] = entry.diffs
  if (diff) return `${t(`deck.proposal_field_${diff.field}`)} ${diff.from ?? t('deck.proposal_none')} → ${diff.to ?? t('deck.proposal_none')}`
  if (entry.order) return t('deck.changed_order', { from: (entry.order.from ?? 0) + 1, to: (entry.order.to ?? 0) + 1 })
  return ''
}

/** `About the change '<title of the row>: <what was done>': ` for the first row of the card. Empty for a card with no row. */
export function changedPrefill(card, t) {
  const [entry] = card.entries
  if (!entry) return ''
  const what = whatChanged(entry, t)
  return what ? t('deck.talk_prefill_change', { title: entry.item.title, what }) : t('deck.talk_prefill_change_bare', { title: entry.item.title })
}

/** `About the answer to '<title of the question>': `. */
export function answeredPrefill(row, t) {
  return t('deck.talk_prefill_answered', { title: row.title })
}

/** `About the question '<title of the question>': `. */
export function questionPrefill(row, t) {
  return t('deck.talk_prefill_question', { title: row.title })
}
