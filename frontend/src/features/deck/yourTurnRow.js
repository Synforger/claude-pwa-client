// What one row of "your turn" shows, worked out from the entry the backend sent: the way from the goal, the cells of its fixed
// columns, the tab it talks with, and the answer the button of a human-only row sends. A pure function, so the screen only draws it.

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

/**
 * The words the answer field of a human-only row opens with: the recommendation of the row, which the operator may keep or write over
 * (an empty field when the row has none).
 */
export const answerDraftOf = (item) => clean(item.recommendation)

/**
 * What the answer field sends once it is confirmed: the row's own recommendation (`recommend`) when the words are still it, else the
 * words typed. Null when the field is empty, which has nothing to confirm.
 * @param {string} recommendation the row's recommendation
 * @param {string} draft the words in the field
 * @returns {{ recommend: true } | { text: string } | null}
 */
export function answerBodyOf(recommendation, draft) {
  const text = clean(draft)
  if (!text) return null
  return text === clean(recommendation) ? { recommend: true } : { text }
}

/**
 * @param {import('./yourTurnData.js').Entry} entry
 * @param {string | null} today the day the days are written against
 * @returns the lines of a row
 */
export function rowOf(entry, today = null) {
  const { item, path } = entry
  const tier = ownTierOf(item)
  return {
    key: `${item.book}:${item.id}`,
    book: item.book,
    id: item.id,
    state: item.state,
    // The way from the goal down to (not including) the subtask, one step for each level, and the subtask's own title apart: the screen
    // nests the steps under their level's line and draws the title innermost.
    way: path.map((step) => ({ level: step.level, title: step.title })),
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
  }
}
