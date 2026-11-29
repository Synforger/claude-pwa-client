// Where each message of a tab starts in the tab's record: the position of the first record row that drew it (`pos`,
// set from the history's `positions` and from the stream's frames). The screen reads further back from the oldest
// position it holds, and places its marks by these positions. A message the screen made itself (a send not yet in
// the record, a session end mark) has none.

/** The earlier of two positions; either may be missing. */
export function earlierPos(a, b) {
  if (!Number.isFinite(a)) return Number.isFinite(b) ? b : undefined
  return Number.isFinite(b) ? Math.min(a, b) : a
}

/** The oldest position among `messages`; undefined when none has one. */
export function oldestPos(messages) {
  return messages.reduce((oldest, message) => earlierPos(oldest, message?.pos), undefined)
}

/** `messages` with the one whose uuid is `uuid` starting no later than `pos`. The same list when nothing changes. */
export function withPos(messages, uuid, pos) {
  if (!uuid || !Number.isFinite(pos)) return messages
  const at = messages.findIndex(message => message?.uuid === uuid)
  if (at < 0 || earlierPos(messages[at].pos, pos) === messages[at].pos) return messages
  const next = [...messages]
  next[at] = { ...messages[at], pos }
  return next
}
