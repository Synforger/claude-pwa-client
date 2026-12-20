// The line at the head of a card of "your turn" that says what the operator last said about it: "Last: 12/20 you said '…'" (the first
// words of what they said, cut at `TOUCH_WORDS_MAX` letters), or that they have not touched it. The backend reads it from the record of the
// row and the row above it (`last_touch` of an entry of your turn: `{ at, words }`, or null); nothing is kept apart from it here. Pure.

/** How many letters of what the operator said the head of a card shows. */
export const TOUCH_WORDS_MAX = 60

// `2026-12-20T09:00:00+09:00`: the month and the day as the backend wrote them (the machine's own day, no zone to move to).
const DAY = /^\d{4}-(\d{2})-(\d{2})T/

/** `12/20` from the time of a line of the record; empty when the text is not a time. */
export function touchDay(at) {
  const found = typeof at === 'string' ? DAY.exec(at) : null
  return found ? `${Number(found[1])}/${Number(found[2])}` : ''
}

/** What the operator said, kept to one line and cut at `TOUCH_WORDS_MAX` letters with a `…`. */
export function touchWords(words) {
  const letters = Array.from((typeof words === 'string' ? words : '').split(/\s+/).filter(Boolean).join(' '))
  return letters.length > TOUCH_WORDS_MAX ? `${letters.slice(0, TOUCH_WORDS_MAX).join('')}…` : letters.join('')
}

/**
 * The `last_touch` of an entry as the card reads it: the day and the first words, or null when the operator has not touched it.
 * @param {{ at?: string, words?: string } | null | undefined} touch
 */
export function touchOf(touch) {
  const words = touch ? touchWords(touch.words) : ''
  return words ? { day: touchDay(touch.at), words } : null
}

/** The sentence of the head of a card: what they said last, or that they have not touched it. @param {ReturnType<typeof touchOf>} touch */
export const touchText = (touch, t) => (touch ? t('deck.turn_touch', touch) : t('deck.turn_touch_none'))

/** Whether the backend said anything of the touch (`last_touch` is there, null or not): a machine of an older version does not carry it, and its cards say nothing rather than that the operator has not touched them. */
export const touchIsKnown = (entry) => entry !== null && typeof entry === 'object' && 'last_touch' in entry
