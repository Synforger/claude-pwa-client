// What one row of "your turn" shows, worked out from the entry the backend sent: the way from the goal, the cells of its fixed
// columns, the tab it talks with, and what its drawer shows. A pure function, so the screen only draws it.

import { dayText } from './listFormat.js'
import { touchIsKnown, touchOf } from './lastTouch.js'
import { REVIEW, kindOf } from './yourTurnData.js'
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
const dayOf = (day, today) => (day ? dayText(day, today) : '')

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
 * @returns {{ id: string, name: string, kind: 'tab' | 'fork' | 'gone', asleep: boolean } | null} null for a row with no counterpart; a tab that is gone
 *   has no name (its id is not for the operator's eyes)
 */
export function counterpartOf(id, tab) {
  if (!id) return null
  if (!tab) return { id, name: '', kind: 'gone', asleep: false }
  return { id, name: tab.title || '', kind: tab.parent_id && !tab.child ? 'fork' : 'tab', asleep: !!tab.asleep }
}

/** Whether the tab has to be opened before the screen moves to its conversation: one that is gone from the list, or that sleeps. */
export const needsOpening = (counterpart) => counterpart.kind === 'gone' || counterpart.asleep

/**
 * The steps of the way as the screen draws them: every row above the subtask, the goal first, standing rows too, so that a row always shows the
 * goal and the project it belongs to.
 * @param {{ id: number, level: string, title: string }[]} path the rows above the subtask, the goal first
 */
function wayOf(path) {
  return path.map((step) => ({ level: step.level, title: step.title }))
}

/**
 * @param {import('./yourTurnData.js').Entry} entry
 * @param {string | null} today the day the days are written against
 * @returns the lines of a row
 */
export function rowOf(entry, today = null) {
  const { item, path } = entry
  const tier = ownTierOf(item)
  // A row put out for the operator to look at is not a question, whatever it was asked before: no recommendation to decide by, no question line.
  const isReview = entry.kind === REVIEW
  return {
    key: `${item.machine || ''}:${item.book}:${item.id}`,
    // The machine a row of another machine's Deck is kept on, and the page of the row in that machine's client; both null for a row of this machine.
    machine: item.machine || null,
    openUrl: item.machine && typeof item.open_url === 'string' ? item.open_url : null,
    // The page that takes the operator to the row's conversation in that machine's client ("Talk ›" of a row of another machine).
    talkUrl: item.machine && typeof item.talk_url === 'string' ? item.talk_url : null,
    book: item.book,
    id: item.id,
    state: item.state,
    level: item.level,
    // What the row asks of the operator: `question` (answer it) or `do` (do it and press "did it").
    kind: kindOf(entry),
    // What to look at, for a row in review whose reviewer is the operator (it stands among the questions, passed or sent back); null for any other row.
    review: isReview ? { note: clean(item.review_note) } : null,
    // The way from the goal down to (not including) the subtask, one step for each level, and the subtask's own title apart: the screen
    // nests the steps under their level's line and draws the title innermost.
    way: wayOf(path),
    title: item.title,
    conclusion: clean(item.conclusion),
    // What a task asks: its `wait_condition` is the question, and `title` stays the task's own. A request made for the operator (the form a question had before) is
    // titled with its question, so it has none apart.
    question: !isReview && item.level === 'task' ? clean(item.wait_condition) : '',
    waiting: isReview || item.level === 'task' ? '' : clean(item.wait_condition) || clean(item.waiting_on),
    answer: clean(item.answer),
    // The tab that made this request is checking whether it is still needed (the request is open past its due day and that tab was asked): the card says so and stays in the list.
    recheck: entry.recheck === true,
    // The day the answer is due: the question's own day of a task that asks (the task's own due stays what it was), else the row's.
    due: dayOf(item.question_due || item.due, today),
    dueMark: dueMarkOf(item.marks),
    deadline: item.deadline ? dayText(item.deadline, today) : '',
    answeredAt: stampText(item.updated_at),
    // A tab of another machine is not a tab of this one (its id could be any), so the row of another machine talks with none here.
    counterpart: item.machine ? null : item.counterpart_tab || null,
    isOperator: item.assignee === OPERATOR,
    tier,
    needsHuman: !!item.needs_human,
    recommendation: isReview ? '' : clean(item.recommendation),
    candidates: (Array.isArray(item.candidates) ? item.candidates : []).map(clean).filter(Boolean),
    // What a question is asked with besides its recommendation (a question asked before there was a form has none of the three): what happened since the operator
    // last touched it, how things stand now, and for each candidate (in the order of `candidates`) what would happen if it were chosen.
    sinceLast: clean(item.since_last),
    nowState: clean(item.now_state),
    outcomes: (Array.isArray(item.outcomes) ? item.outcomes : []).map(clean),
    // What the operator last said about the row or the row above it, read by the backend from the record: `{ day, words }`, or null when they have not touched it.
    touch: touchOf(entry.last_touch),
    touchKnown: touchIsKnown(entry),
    deadlineWith: clean(item.deadline_with),
    // Why the row was asked: what the asking tab wrote about it.
    why: clean(item.description) || clean(item.purpose),
    // Where the row came from, its purpose and whom it is for as the backend shows them (the row above's for a task or a request that holds none: `fromAbove` names which),
    // and `forOperator` when no one is named in a book of the operator's own.
    origin: clean(item.why?.origin),
    shownPurpose: clean(item.why?.purpose),
    forWhom: clean(item.why?.for_whom),
    forOperator: item.why?.for_whom_is_operator === true,
    fromAbove: Array.isArray(item.why?.from_above) ? item.why.from_above : [],
    // What the row keeps of the operator's own words, when a tab wrote the answer with them.
    evidence: clean(item.done_evidence),
    // What makes a thing the operator does done (a do shows it under its title).
    doneCondition: clean(item.done_condition),
    // The titles of the dos still open under an answered task: what the operator does after the answer.
    dos: (Array.isArray(entry.dos) ? entry.dos : []).map((one) => clean(one.title)).filter(Boolean),
    // The first words of the request the row was made from, as they were said.
    requestText: clean(item.request_text),
    // Whether the question holds the sentences it is asked with now (a question of the old form does not, and is shown as it was).
    hasForm: !!(clean(item.since_last) || clean(item.now_state) || (Array.isArray(item.outcomes) && item.outcomes.length > 0)),
  }
}
