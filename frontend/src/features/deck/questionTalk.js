// The question the operator was sent to talk about: "to the conversation" of a row of "your turn" moves the screen to the tab that asked it (or to the tab of the tier
// that holds it), which is no conversation of that question alone, so the screen keeps which row the operator came about, for that tab, until the screen leaves it. The band
// at the top of the conversation (`QuestionBand.jsx`) reads it, so that what the talk is about is there from the moment the screen moves. Used by `useGoToConversation.js` and
// `useQuestionBrief.js`.

import { createStore } from '../../state/_store.js'

const store = createStore(null, { name: 'deckQuestionTalk' })

export const getSnapshot = () => store.getSnapshot()
export const subscribe = (listener) => store.subscribe(listener)

/** The operator came to the tab `tab` about the row `book:id`. */
export function setQuestionTalk(tab, book, id) {
  if (tab && book && Number.isInteger(id)) store.setState({ tab, mark: `${book}:${id}` })
}

/** The screen left the conversation: nothing is talked about any more. */
export const clearQuestionTalk = () => store.setState(null)
