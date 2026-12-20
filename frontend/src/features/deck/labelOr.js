// A word from the dictionary when it has one, else the name as the backend wrote it (an account, a book or a mark Deck has no word for yet).

export function labelOr(t, key, fallback) {
  const text = t(key)
  return text === key ? fallback : text
}
