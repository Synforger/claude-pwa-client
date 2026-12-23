// How a sentence written out from speech is added behind a draft. Pure. Used by useSpokenText.js.

// A draft that ends with a visible ASCII character (a Latin word or its punctuation) takes a space before the next
// words. Japanese text, and a draft that already ends with a space or a line break, takes nothing.
const LATIN_END = /[!-~]$/

export function joinSpoken(draft, said) {
  if (!draft) return said
  return LATIN_END.test(draft) ? `${draft} ${said}` : `${draft}${said}`
}
