// What one row of "your turn" shows, worked out from the entry the backend sent: the way from the goal, the cells of its fixed
// columns, the tab it talks with, and what its drawer shows. A pure function, so the screen only draws it.

import { dayText } from './listFormat.js'
import { ownTierOf } from './tierId.js'

/** The ` › ` that stands between the steps of the way. */
export const PATH_SEPARATOR = ' › '

// The marks of the backend (contract: `marks` of a row) that colour the due day (a due or a deadline that is close is `soon`).
const OVERDUE_MARKS = ['overdue', 'due_passed']
const SOON_MARKS = ['date_soon', 'deadline_soon']

const OPERATOR = 'operator'
// `2026-12-12T18:40:00+09:00`: the month, the day and the clock time as the backend wrote them (the machine's own day, no zone to move to).
const STAMP = /^\d{4}-(\d{2})-(\d{2})T(\d{2}:\d{2})/

const clean = (text) => (typeof text === 'string' ? text.trim() : '')

/** `late` when the day is past, `soon` when it is within the days the backend counts as soon, else null. */
export function dueMarkOf(marks) {
  if (!Array.isArray(marks)) return null
  if (marks.some((mark) => OVERDUE_MARKS.includes(mark))) return 'late'
  return marks.some((mark) => SOON_MARKS.includes(mark)) ? 'soon' : null
}

/** `12/12 18:40` from the time a row was last written; empty when the text is not a time. */
export function stampText(stamp) {
  const found = typeof stamp === 'string' ? STAMP.exec(stamp) : null
  return found ? `${Number(found[1])}/${Number(found[2])} ${found[3]}` : ''
}

/** The day of the machine as `YYYY-MM-DD`, which the days of the rows are written against (a day of this year drops its year). */
export function todayText(now = new Date()) {
  const month = String(now.getMonth() + 1).padStart(2, '0')
  return `${now.getFullYear()}-${month}-${String(now.getDate()).padStart(2, '0')}`
}

/**
 * The tab a row talks with, as its cell shows it. A tab that is in the list is a `fork` when it was made from another tab and is no child
 * tab, else a `tab`, and `asleep` says whether its claude sleeps; a tab that is not in the list is `gone`, which has nothing to go to.
 * @param {string | null} id the row's `counterpart_tab`
 * @param {{ id: string, title: string, parent_id?: string | null, child?: boolean, asleep?: boolean } | null} tab
 * @returns {{ id: string, name: string, kind: 'tab' | 'fork' | 'gone', asleep: boolean } | null} null for a row with no counterpart
 */
export function counterpartOf(id, tab) {
  if (!id) return null
  if (!tab) return { id, name: id, kind: 'gone', asleep: false }
  return { id, name: tab.title || id, kind: tab.parent_id && !tab.child ? 'fork' : 'tab', asleep: !!tab.asleep }
}

/** Whether the tab has to be opened before the screen moves to its conversation: one that is gone from the list, or that sleeps. */
export const needsOpening = (counterpart) => counterpart.kind === 'gone' || counterpart.asleep

const NO_STANDING = new Set()

/**
 * The steps of the way as the screen draws them: the standing rows at the head of it (the goal of the daily errands, the tab's errands, "waiting for
 * a decision": the same three lines for every question under them) are one step, the innermost of them; the rows after them stay as they are.
 * @param {{ id: number, level: string, title: string }[]} path the rows above the subtask, the goal first
 * @param {string} book
 * @param {Set<string>} standing the keys (`book:id`) of the standing rows
 */
function wayOf(path, book, standing) {
  const last = path.findLastIndex((step) => standing.has(`${book}:${step.id}`))
  return path.slice(last === -1 ? 0 : last).map((step) => ({ level: step.level, title: step.title }))
}

/**
 * @param {import('./yourTurnData.js').Entry} entry
 * @param {string | null} today the day the days are written against
 * @param {Set<string>} [standing] the keys (`book:id`) of the standing rows, which the way names as one step
 * @returns the lines of a row
 */
export function rowOf(entry, today = null, standing = NO_STANDING) {
  const { item, path } = entry
  const tier = ownTierOf(item)
  return {
    key: `${item.book}:${item.id}`,
    book: item.book,
    id: item.id,
    state: item.state,
    // The way from the goal down to (not including) the subtask, one step for each level, and the subtask's own title apart: the screen
    // nests the steps under their level's line and draws the title innermost.
    way: wayOf(path, item.book, standing),
    title: item.title,
    conclusion: clean(item.conclusion),
    waiting: clean(item.wait_condition) || clean(item.waiting_on),
    answer: clean(item.answer),
    due: item.due ? dayText(item.due, today) : '',
    dueMark: dueMarkOf(item.marks),
    deadline: item.deadline ? dayText(item.deadline, today) : '',
    answeredAt: stampText(item.updated_at),
    counterpart: item.counterpart_tab || null,
    isOperator: item.assignee === OPERATOR,
    tier,
    needsHuman: !!item.needs_human,
    recommendation: clean(item.recommendation),
    candidates: (Array.isArray(item.candidates) ? item.candidates : []).map(clean).filter(Boolean),
    deadlineWith: clean(item.deadline_with),
    // Why the row was asked: what the asking tab wrote about it.
    why: clean(item.description) || clean(item.purpose),
    // What the row keeps of the operator's own words, when a tab wrote the answer with them.
    evidence: clean(item.done_evidence),
  }
}
