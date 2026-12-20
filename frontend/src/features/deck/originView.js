// How the origin of a row is shown: a link the operator can press. The origin is either what Deck wrote for a row made on the operator's words (`/?ses=<tab id>&at=<time>`: the conversation
// the row was made in, and the moment) or the address a tab gave for a meeting or a thread. Anything else (a text that is no address) is shown as it was written, not as a link.
// Pure over the text and the words (`t`). Used by `RowDrawer.jsx` and `sheetFields.js`.

const CONVERSATION_PATH = '/'
const CONVERSATION_MARK = 'ses'
const STAMP = /^\d{4}-(\d{2})-(\d{2})T(\d{2}:\d{2})/
// The base the relative link is read against; only the query matters.
const BASE = 'https://deck.invalid'

/** `12/21 03:36` from the `at` of a conversation link; empty when it holds none or is not a time. */
function momentOf(at) {
  const found = typeof at === 'string' ? STAMP.exec(at) : null
  return found ? `${Number(found[1])}/${Number(found[2])} ${found[3]}` : ''
}

/**
 * @param {string | null | undefined} origin the `origin` of a row as the backend shows it
 * @param {Function} t the words
 * @returns {{ text: string, href: string | null } | null} null for no origin; `href` is null for a text that is not an address
 */
export function originOf(origin, t) {
  const text = typeof origin === 'string' ? origin.trim() : ''
  if (!text) return null
  if (text.startsWith(`${CONVERSATION_PATH}?`)) {
    const query = new URL(text, BASE)
    if (query.searchParams.has(CONVERSATION_MARK)) {
      const moment = momentOf(query.searchParams.get('at'))
      return { text: moment ? t('deck.origin_conversation_at', { time: moment }) : t('deck.origin_conversation'), href: text }
    }
  }
  return /^https?:\/\//.test(text) ? { text, href: text } : { text, href: null }
}
