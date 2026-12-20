// The sentence written in the input field of the conversation the operator is sent to by "Talk ›", so that the talk starts with what it is about. The
// operator sends it themselves (it is only written, `state/inputPrefill.js`). A question is named by its title, as an answered row is. A bundle of the
// proposals is named by its sentence (an old bundle that has none, by the heading the card shows), an answered row by its title. Pure over the cards and the words. Used by `ProposalCard.jsx`, `ChangedCard.jsx`, `YourTurnRow.jsx`, `AnsweredRow.jsx`, `DoRow.jsx` and `NewsRow.jsx`.

/** `About the proposal '<summary>': ` (the heading of the card when the bundle has no sentence). */
export function proposalPrefill(bundle, heading, t) {
  return t('deck.talk_prefill_proposal', { text: bundle.summary || heading })
}

/** `About the answer to '<title of the question>': `. */
export function answeredPrefill(row, t) {
  return t('deck.talk_prefill_answered', { title: row.title })
}

/** `About the question '<title of the question>': `. */
export function questionPrefill(row, t) {
  return t('deck.talk_prefill_question', { title: row.title })
}

/** `About the changes '<day>, <n> rows': ` (the name the card of the changes of a tab and a day is told to the tab by). */
export function changedPrefill(label, t) {
  return t('deck.talk_prefill_changed', { text: label })
}

/** `About the thing I do '<title>': ` (a do of the operator's). */
export function doPrefill(row, t) {
  return t('deck.talk_prefill_do', { title: row.title })
}

/** `About the thing that was done '<title>': ` (news that a row the operator asked for is done). */
export function newsPrefill(row, t) {
  return t('deck.talk_prefill_news', { title: row.title })
}
