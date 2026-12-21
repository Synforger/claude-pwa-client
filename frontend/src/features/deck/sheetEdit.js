// What the operator may write in the sheet of a row, and what a form typed there turns into: the fields the door of changes takes (`PATCH /deck/operator/items/{book}/{item}`,
// the fields of `EDITABLE_FIELDS` of the backend) and the move of the state (`POST .../state`). Only what differs from the row is sent. No screen, no request.
// The fields the door does not take (the level, the parent, the place, the labels, the first words of a request, what the record and the clock write) have no entry here.

export const LINE = 'line'
export const TEXT = 'text'
export const DAY = 'day'
export const NUMBER = 'number'
export const LIST = 'list'
export const CHOICE = 'choice'

/** How sure a due day is: followed from something sure, or an estimate. */
export const DUE_KIND_CHOICES = ['sure', 'estimate']

/** The fields of the form, in the order they are written; `levels` limits a field to rows of those levels, `choices` are the values of a `CHOICE`. */
export const EDIT_FIELDS = [
  { key: 'title', kind: LINE },
  { key: 'overview', kind: TEXT, levels: ['goal'] },
  { key: 'description', kind: TEXT },
  { key: 'purpose', kind: TEXT },
  { key: 'done_condition', kind: TEXT },
  { key: 'deliverable', kind: TEXT },
  { key: 'done_evidence', kind: TEXT },
  { key: 'waiting_on', kind: LINE },
  { key: 'wait_condition', kind: TEXT },
  { key: 'next_step', kind: TEXT },
  { key: 'conclusion', kind: TEXT },
  { key: 'recommendation', kind: TEXT },
  { key: 'candidates', kind: LIST },
  { key: 'estimate_head_pct', kind: NUMBER },
  { key: 'estimate_children_pct', kind: NUMBER },
  { key: 'estimate_hours', kind: NUMBER },
  { key: 'actual_head_pct', kind: NUMBER },
  { key: 'actual_children_pct', kind: NUMBER },
  { key: 'actual_hours', kind: NUMBER },
  { key: 'start_planned', kind: DAY },
  { key: 'start_actual', kind: DAY },
  { key: 'due', kind: DAY },
  { key: 'due_kind', kind: CHOICE, choices: DUE_KIND_CHOICES },
  { key: 'next_check', kind: DAY },
  { key: 'owner', kind: LINE, levels: ['project', 'milestone'] },
  { key: 'assignee', kind: LINE },
]

const ESTIMATE_KEYS = ['estimate_head_pct', 'estimate_children_pct', 'estimate_hours']
const isSet = (value) => value !== null && value !== undefined

/**
 * Whether a row under `item` holds an estimate: then the estimate of `item` is the sum of theirs (the backend writes it by itself and refuses a hand-written one as
 * `estimate_from_children`), so the form does not offer it. The same test as the backend's: a row that has `item` as its parent and any of the three estimates.
 * @param {import('./boardData.js').Item} item
 * @param {import('./boardData.js').Item[]} rows the rows of the book of `item`
 */
export const hasEstimateBelow = (item, rows) => rows.some((row) => row.parent_id === item.id && ESTIMATE_KEYS.some((key) => isSet(row[key])))

/** The states the operator moves a row to (a provisional row is confirmed in "your turn", and a row is not moved back to provisional). */
export const MOVE_STATES = ['todo', 'doing', 'waiting', 'someday', 'done', 'cancelled']

const text = (value) => (value === null || value === undefined ? '' : String(value))

/** The fields of the form a row opens with: every one as typed text. */
export function typedFrom(item) {
  const typed = { state: item.state, reason: '', evidence: '', deadline: text(item.deadline), deadline_with: text(item.deadline_with) }
  for (const { key, kind } of EDIT_FIELDS) typed[key] = kind === LIST ? (item[key] ?? []).join('\n') : text(item[key])
  return typed
}

/** The fields of the form for `item`: those of its level, without the three estimates while a row under it holds one (`rows` are the rows of its book). */
export function editFieldsOf(item, rows = []) {
  const summed = hasEstimateBelow(item, rows)
  return EDIT_FIELDS.filter(({ key, levels }) => (!levels || levels.includes(item.level)) && !(summed && ESTIMATE_KEYS.includes(key)))
}

/** The number a typed text is: null for none, NaN for a text that is not a number. */
const numberOf = (typed) => (typed.trim() === '' ? null : Number(typed))

/** The value a field is written as: its typed text kept to what is in it, a number as a number, a list as its lines; null for nothing. */
function valueOf(kind, typed) {
  if (kind === NUMBER) return numberOf(typed)
  if (kind === LIST) return typed.split('\n').map((line) => line.trim()).filter(Boolean)
  return typed.trim() === '' ? null : typed.trim()
}

const sameValue = (kind, before, after) => (kind === LIST ? JSON.stringify(before ?? []) === JSON.stringify(after) : (before ?? null) === after)

/**
 * What the typed form changes of a row.
 * @param {import('./boardData.js').Item} item
 * @param {ReturnType<typeof typedFrom>} typed
 * @param {import('./boardData.js').Item[]} [rows] the rows of the book of `item`: the estimate of a row with an estimate below it is not sent
 * @returns {{ changes: Record<string, unknown>, move: { to: string, reason?: string, evidence?: string } | null, problems: string[] }}
 *   `problems` are codes for what cannot be sent as typed (a text that is not a number, a deadline with nobody it was promised to, a cancel without its reason);
 *   the backend's own refusals come back from the doors
 */
export function editRequest(item, typed, rows = []) {
  const changes = {}
  const problems = []
  for (const { key, kind } of editFieldsOf(item, rows)) {
    const value = valueOf(kind, typed[key])
    if (Number.isNaN(value)) problems.push('invalid_number')
    else if (!sameValue(kind, item[key], value)) changes[key] = value
  }
  const deadline = typed.deadline.trim()
  const who = typed.deadline_with.trim()
  if (deadline !== text(item.deadline) || who !== text(item.deadline_with)) {
    if (deadline && !who) problems.push('deadline_with_required')
    else Object.assign(changes, { deadline: deadline || null, deadline_with: deadline ? who : null })
  }
  let move = null
  if (typed.state !== item.state) {
    const reason = typed.reason.trim()
    const evidence = typed.evidence.trim()
    if (typed.state === 'cancelled' && !reason) problems.push('cancel_reason_required')
    move = { to: typed.state, ...(reason && typed.state === 'cancelled' ? { reason } : {}), ...(evidence && typed.state === 'done' ? { evidence } : {}) }
  }
  return { changes, move, problems }
}
