// What the screen does with the answer of a send whose words the backend typed into a fork of the tab instead of the tab (the tab was
// at work): the sent bubble and the empty bubble of the answer that was to come are taken from the tab's list (the tab's record never
// gets the words, and the fork's record shows them once its tab is open), and the screen moves to the fork. Pure. Used by
// useChatStream.js.

/**
 * @param {object} result the answer of the send
 * @returns {{ id: string, session: object | null } | null} the fork the words went to, null when they went to the tab
 */
export function forkOf(result) {
  if (!result || typeof result.forked_to !== 'string' || !result.forked_to) return null
  return { id: result.forked_to, session: result.forked_session && typeof result.forked_session === 'object' ? result.forked_session : null }
}

/**
 * @param {object[]} messages the tab's messages
 * @param {(message: object) => boolean} match picks the bubble of the words that were sent
 * @returns {object[] | null} the messages without the sent bubble and the empty "thinking" bubbles behind it; null when the bubble is not there
 */
export function withoutSentBubble(messages, match) {
  const index = messages.findIndex(m => m && m.role === 'user' && match(m))
  if (index < 0) return null
  const next = messages.filter((_, at) => at !== index)
  while (next.length) {
    const tail = next[next.length - 1]
    if (tail.role === 'agent' && tail.streaming && !tail.text && !tail.thinking && !tail.tools?.length) next.pop()
    else break
  }
  return next
}
