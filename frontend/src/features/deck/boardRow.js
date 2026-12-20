// What one row of the list shows, worked out from the row the backend sent: the state, the due day with its mark, the marks of the
// review, the assignee, the labels, and for a goal or a project the health the owner set and the one Deck advises. A pure function,
// so the screen only draws it.

import { parseTierId } from './tierId.js'
import { dueMarkOf } from './yourTurnRow.js'

const OPERATOR = 'operator'
const GROUP_LEVELS = new Set(['goal', 'project'])

/**
 * @param {import('./boardData.js').Item} item
 * @param {Record<string, string>} adviceByRow `health_advice` of the book: by row id, the health Deck advises where it differs
 */
export function describeRow(item, adviceByRow) {
  const advised = adviceByRow?.[String(item.id)] || null
  return {
    state: item.state,
    due: item.due || null,
    deadline: item.deadline || null,
    dueMark: dueMarkOf(item.marks),
    marks: Array.isArray(item.marks) ? item.marks : [],
    labels: Array.isArray(item.labels) ? item.labels : [],
    isOperator: item.assignee === OPERATOR,
    // A tier is named by the tag at the right of the row (`TierTag`), so only a person is named here.
    assignee: item.assignee && item.assignee !== OPERATOR && !parseTierId(item.assignee) ? item.assignee : null,
    // Health is for the rows that hold work: a goal or a project.
    health: GROUP_LEVELS.has(item.level) ? item.health || null : null,
    advice: GROUP_LEVELS.has(item.level) && advised && advised !== item.health ? advised : null,
  }
}
