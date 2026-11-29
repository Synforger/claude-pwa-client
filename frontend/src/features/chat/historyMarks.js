// Where the chat says the unread messages begin. Pure; computed from the messages the chat draws and from what the
// history GET tells.
import { oldestPos } from './messagePos.js'

/**
 * Where the unread mark goes among the messages shown.
 *
 * @param unread `{ since, until }`: the position the screen had drawn when the tab was opened, and where the record
 *   ended then (= what arrives later is read as it comes); null when nothing is known.
 * @param shown the messages the chat draws, in order.
 * @param oldest the position of the first message of the tab's record.
 * @returns `{ earlier: true }` when the unread messages begin above the first one shown, `{ before: message }` for
 *   the first unread one, or null.
 */
export function unreadMark(unread, shown, oldest) {
  if (!unread) return null
  const first = shown.findIndex(message => message.pos > unread.since && message.pos <= unread.until)
  if (first < 0) return null
  const aboveIsUnread = oldestPos(shown) === shown[first].pos && shown[first].pos > oldest
  return aboveIsUnread ? { earlier: true } : { before: shown[first] }
}
