// How the origin of a row is shown: a link the operator can press. The origin is either what Deck wrote for a row made on the operator's words (`/?ses=<tab id>&at=<time>`: the conversation
// the row was made in, and the moment) or the address a tab gave for a meeting or a thread. Anything else (a text that is no address) is shown as it was written, not as a link.
// A conversation link opens in the same window (it moves the screen to that tab; in the home-screen app a new window would be Safari's), a link to the outside opens in a new one.
// The time of a conversation link is written as the other times of the sheet are (`recordLines.js` `timeText`: the time of this machine). Pure over the text and the words (`t`).
// Used by `RowDrawer.jsx` and `sheetFields.js`.

import { timeText } from './recordLines.js'

const CONVERSATION_PATH = '/'
const CONVERSATION_MARK = 'ses'
// The base the relative link is read against; only the query matters.
const BASE = 'https://deck.invalid'

/** `12/21 03:36` from the `at` of a conversation link, in the time of this machine; empty when it holds none or is not a time. */
function momentOf(at) {
  return typeof at === 'string' && !Number.isNaN(new Date(at).getTime()) ? timeText(at) : ''
}

/**
 * @param {string | null | undefined} origin the `origin` of a row as the backend shows it
 * @param {Function} t the words
 * @returns {{ text: string, href: string | null, external: boolean } | null} null for no origin; `href` is null for a text that is not an address; `external` is true for a link that opens in a new window
 */
export function originOf(origin, t) {
  const text = typeof origin === 'string' ? origin.trim() : ''
  if (!text) return null
  if (text.startsWith(`${CONVERSATION_PATH}?`)) {
    const query = new URL(text, BASE)
    if (query.searchParams.has(CONVERSATION_MARK)) {
      const moment = momentOf(query.searchParams.get('at'))
      return { text: moment ? t('deck.origin_conversation_at', { time: moment }) : t('deck.origin_conversation'), href: text, external: false }
    }
  }
  return /^https?:\/\//.test(text) ? { text, href: text, external: true } : { text, href: null, external: false }
}
