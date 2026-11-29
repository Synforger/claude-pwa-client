// The client's warm of a quiet tab's prompt cache (= backend/cache_warm/), and the filter that keeps it off the
// conversation.
//
// The backend types a short message into a quiet tab before its prompt cache runs out, and the claude answers it with
// one word. Neither is the operator's: the filter drops the warm and the answer that follows it before they reach the
// list of messages, so they draw nothing and do not count as new messages (= the list of tabs does not move). The
// first line is the client's notices' (`agentMessage.js`); the tag and the word are those of
// `backend/cache_warm/warm_envelope.py`, which a backend test holds equal.
import { CLIENT_NOTICE_OPENING } from './agentMessage.js'

export const CACHE_WARM_TAG = 'cache-warm'
export const CACHE_WARM_REPLY = 'warm-ok'

const HEAD = `${CLIENT_NOTICE_OPENING}\n<${CACHE_WARM_TAG} `
// The events that belong to an answer (= its bubble, and what is written into it when the turn ends).
const ANSWER_EVENTS = new Set(['assistant', 'result', 'turn_duration'])

/** Whether `text` (a user message) is the client's warm. */
export function isCacheWarm(text) {
  return typeof text === 'string' && text.trimStart().startsWith(HEAD)
}

const blocksOf = (event) => (Array.isArray(event.message?.content) ? event.message.content : [])
const wordsOf = (blocks) => blocks.filter(b => b?.type === 'text').map(b => b.text || '').join('').trim()
const callsATool = (blocks) => blocks.some(b => b?.type === 'tool_use')

/** Whether an answer event says nothing but the warm's word (= blank words, as in a row of thinking, too). */
function isQuietAnswer(event) {
  const blocks = blocksOf(event)
  const words = wordsOf(blocks)
  return !callsATool(blocks) && (words === '' || words === CACHE_WARM_REPLY)
}

/**
 * A filter for the events of one tab, in the order they come: `keep(event)` is false for the warm and the answer
 * that follows it. An answer that calls a tool or says other words (= a broken warm) is kept, and so is everything
 * after it. Without the warm before it (= the page of history starts after it), an answer of the one word alone is
 * dropped.
 */
export function createCacheWarmFilter() {
  let inWarm = false
  return function keep(event) {
    if (event?.type === 'user_message') {
      inWarm = isCacheWarm(event.text)
      return !inWarm
    }
    if (!ANSWER_EVENTS.has(event?.type)) return true
    if (inWarm) {
      if (event.type !== 'assistant' || isQuietAnswer(event)) return false
      inWarm = false
      return true
    }
    const blocks = blocksOf(event)
    return !(event.type === 'assistant' && !callsATool(blocks) && wordsOf(blocks) === CACHE_WARM_REPLY)
  }
}
