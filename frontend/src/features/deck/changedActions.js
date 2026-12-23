// What the buttons of a card of the "changed" column do (the changes a tab already wrote): put the changes back through the operator's own doors, and mark their lines seen with the
// sentence the operator wrote, which the backend keeps in the record of each row and tells to the tab that wrote them. No screen: the card, the row of a card and "Seen all" call these.
// Used by `ChangedCard.jsx`, `ChangedEntry.jsx`, `NewsRow.jsx` and `SeeAll.jsx`.

import { fetchItems, patchItem, postReorder, postSeenChanges, postState } from './deckApi.js'
import { applyChangesSeen, applyNewsSeen } from './deckState.js'
import { brothersWithRowAt, canRevert, idsByBook, revertedEventIds, revertPlan } from './changesTree.js'

/** Do the steps that put the entry back, through the operator's own doors (nothing is marked seen here). */
export async function applyRevertSteps(entry) {
  for (const step of revertPlan(entry)) {
    if (step.op === 'patch') await patchItem({ book: entry.book, id: entry.itemId, changes: step.changes })
    if (step.op === 'state') await postState({ book: entry.book, id: entry.itemId, to: step.to })
    if (step.op === 'cancel') await postState({ book: entry.book, id: entry.itemId, to: 'cancelled', reason: 'put back' })
    if (step.op === 'order') {
      const { books } = await fetchItems([entry.book])
      const items = books.find((book) => book.name === entry.book)?.items || []
      await postReorder({ book: entry.book, parentId: entry.item.parent_id ?? null, ids: brothersWithRowAt(items, entry.item, step.from) })
    }
  }
}

/**
 * Mark lines seen, a book at a time (each book keeps its own record), and take them out of the screen's picture as each book answers.
 * @param {{ book: string, eventId: number }[]} lines
 * @param {{ decision?: 'seen' | 'reverted', note?: string, label?: string }} [words] how the operator looked, the sentence they wrote and what the card is called for the tab
 */
export async function markSeen(lines, words = {}) {
  for (const [book, eventIds] of Object.entries(idsByBook(lines))) {
    await postSeenChanges({ book, eventIds, ...words })
    applyChangesSeen(lines.filter((line) => line.book === book))
  }
}

/**
 * Mark everything given seen at one press, with no sentence: one call for each book, however many lines it has, and the news and the changes of a book leave the picture as that book answers.
 * A book that refuses stops there: what the books before it took is gone, the rest stays.
 * @param {{ book: string, eventId: number }[]} lines
 */
export async function markAllSeen(lines) {
  for (const [book, eventIds] of Object.entries(idsByBook(lines))) {
    const mine = [...new Set(eventIds)].map((eventId) => ({ book, eventId }))
    await markSeen(mine)
    applyNewsSeen(mine)
  }
}

/** The lines that putting some entries back settles, as `markSeen` takes them. */
export const settledLines = (entries) => entries.flatMap((entry) => revertedEventIds(entry).map((eventId) => ({ book: entry.book, eventId })))

/**
 * Put back every change of the card that has a way back, then mark the lines of those rows seen with the sentence (one notice to the tab, even when a row failed on the way: the ones put back
 * are marked and told). The changes with no way back stay in the card, with the lines of a change of state of a row whose other changes were put back.
 * @param {{ entries: object[] }} card
 * @param {{ note?: string, label?: string }} words
 * @returns {Promise<{ left: object[], failure: Error | null }>} `left` the rows that keep a change (no way back was found for it), `failure` what the door said when a row could not be put back (the rows after it were not tried)
 */
export async function revertCard(card, words) {
  const done = []
  let failure = null
  for (const entry of card.entries) {
    if (!canRevert(entry)) continue
    try {
      await applyRevertSteps(entry)
      done.push(entry)
    } catch (caught) {
      failure = caught
      break
    }
  }
  if (done.length > 0) await markSeen(settledLines(done), { decision: 'reverted', ...words })
  return { left: [...card.entries.filter((entry) => !canRevert(entry)), ...done.filter((entry) => entry.stateEventIds.length > 0)], failure }
}
