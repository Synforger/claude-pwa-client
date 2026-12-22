// The order of the boxes in one cell of a column of a kind above the row (the themes of a PJ, the milestones it works toward): by the day nearest first, or by name. A row with no day stands after the ones that have one;
// two the same stand by name. No screen, no request.

export const BY_DAY = 'day'
export const BY_NAME = 'name'
/** The orders a cell of a kind can have. */
export const PLACE_ORDERS = [BY_DAY, BY_NAME]
/** The order each kind of cell has until the face chooses: milestones by their day, themes by name. */
export const DEFAULT_PLACE_ORDER = Object.freeze({ theme: BY_NAME, milestone: BY_DAY })

const LATE_DAY = '9999-12-31'
const dayOf = (item) => item.deadline || item.due || LATE_DAY
const byName = (a, b) => a.title.localeCompare(b.title)

/** @param {object[]} places the rows of one kind a row stands in @param {string} [order] `day` or `name` (the order of the kind is its first one when it is not given) @returns {object[]} a copy in that order */
export function orderPlaces(places, order = BY_NAME) {
  if (places.length < 2) return places
  const compare = order === BY_DAY ? (a, b) => dayOf(a).localeCompare(dayOf(b)) || byName(a, b) : byName
  return [...places].sort(compare)
}
