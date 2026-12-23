// The order of the rows of "your turn": the columns an order is made of are the task table's (the title, the places above, the state, the day) and the ones that only a row that waits has (the one order of what to do,
// how long it has waited, when it was made and when it moved, the tab that asks, the holder). Any number stack, each rising or falling; a row with no value for a column stands last whichever way it runs, and a tie is
// left to the tie of the row's kind when it has one (`tieKey`: the proposal that waited longest, the newest of the rows answered and of the looks), then the rank of the row, then the hand's place, then the row's name, so that no two orders leave a tie open. No screen, no request.

import { STATE_ORDER } from '../table/tableSort.js'
import { DESC } from '../table/viewShape.js'
import { TURN_SORT_COLUMNS } from './turnShape.js'

const isEmpty = (value) => value === null || value === undefined || value === ''
const compare = (a, b) => (a < b ? -1 : a > b ? 1 : 0)

/** The rank of two rows (a row with none stands last). */
const compareRanks = (a, b) => (isEmpty(a) ? (isEmpty(b) ? 0 : 1) : isEmpty(b) ? -1 : compare(a, b))

/** Two keys part by part (the one order of what to do is a list: numbers as numbers, texts by their characters, as the backend compares them). */
function compareKeys(a, b) {
  if (!Array.isArray(a) || !Array.isArray(b)) return compare(a, b)
  for (let at = 0; at < Math.min(a.length, b.length); at += 1) {
    if (a[at] !== b[at]) return a[at] < b[at] ? -1 : 1
  }
  return a.length - b.length
}

/** The sortable columns of a turn row. @param {object} row the row `turnRowOf` makes */
function keyOf(row, column) {
  switch (column) {
    case 'name': return row.item.title
    case 'theme':
    case 'milestone':
    case 'project': return row.places[column][0]?.title ?? null
    case 'state': {
      const at = STATE_ORDER.indexOf(row.state)
      return at < 0 ? STATE_ORDER.length : at
    }
    case 'due': return row.dueDay
    case 'rank': return row.rankKey
    case 'waiting': return row.waitingSince
    case 'created': return row.item.created_at || null
    case 'moved': return row.item.updated_at || null
    case 'tab': return row.tabName || null
    case 'assignee': return row.holder
    default: return null
  }
}

/** The comparison of two rows by an order. */
export function comparatorOf(sort) {
  return (a, b) => {
    for (const { column, direction } of sort) {
      const left = keyOf(a, column)
      const right = keyOf(b, column)
      if (isEmpty(left) !== isEmpty(right)) return isEmpty(left) ? 1 : -1
      if (isEmpty(left)) continue
      const by = (direction === DESC ? -1 : 1) * compareKeys(left, right)
      if (by !== 0) return by
    }
    return compareKeys(a.tieKey ?? [], b.tieKey ?? []) || compareRanks(a.item.rank, b.item.rank) || compare(a.item.position ?? 0, b.item.position ?? 0) || compare(a.key, b.key)
  }
}

/** The rows in the order `sort` asks for (a copy). A column "your turn" does not offer is left out. */
export const sortTurnRows = (rows, sort) => [...rows].sort(comparatorOf(sort.filter((part) => TURN_SORT_COLUMNS.includes(part.column))))

/** The columns an order can still take on: the ones that are not in it. */
export const turnSortChoices = (sort) => TURN_SORT_COLUMNS.filter((column) => !sort.some((part) => part.column === column))
