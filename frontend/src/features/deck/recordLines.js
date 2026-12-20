// The history of a row as the lines of its sheet: a line of the record (`events`) is when, who wrote it, and what happened (a move of the state, a field from its
// old value to its new one, an answer, the proof a row was done with), an entry of its `log.md` (`work_log`) is when and what happened, what was decided and the next step,
// and the two are told apart by `source`. No screen, no request. Used by `SheetRecord.jsx`.

import { machineLabel } from './agentNames.js'
import { labelOr } from './labelOr.js'
import { tierLabel, parseTierId } from './tierId.js'

// The lines the sheet does not write in its history: the operator's mark that a change was seen is not something that happened to the row, the work done on a row
// has its own part of the sheet, and the look Deck made at a day it follows is Deck's own bookkeeping.
const SKIPPED_KINDS = new Set(['reviewed', 'logged', 'patrolled'])
const EMPTY_KEY = 'deck.proposal_none'

/**
 * `12/19 18:05` for a time (an ISO time, in any offset) in the time of this machine, with the year in front (`2025/12/19 18:05`) for a day of another year than `now`'s;
 * the text as it is when it cannot be read. The one way the sheet writes a time: the record's lines and the fields that hold a time.
 */
export function timeText(at, now = new Date()) {
  const time = new Date(at)
  if (Number.isNaN(time.getTime())) return at
  const pad = (value) => String(value).padStart(2, '0')
  const year = time.getFullYear() === now.getFullYear() ? '' : `${time.getFullYear()}/`
  return `${year}${time.getMonth() + 1}/${time.getDate()} ${pad(time.getHours())}:${pad(time.getMinutes())}`
}

function writerText(event, t) {
  // The operator who decided on the screen of another machine is written `operator@<machine>` (a decision of a proposal that machine keeps, carried from that screen): the line says which screen
  if (event.writer_kind === 'human') {
    const at = typeof event.writer_id === 'string' ? event.writer_id.indexOf('@') : -1
    return at > 0 && at < event.writer_id.length - 1 ? t('deck.sheet_writer_human_via', { machine: machineLabel(event.writer_id.slice(at + 1)) }) : t('deck.sheet_writer_human')
  }
  const tier = parseTierId(event.writer_id)
  return tier ? tierLabel(tier, { withAgent: false }) : event.writer_id
}

const valueText = (value, t) => {
  if (value === null || value === undefined || value === '') return t(EMPTY_KEY)
  if (Array.isArray(value)) return value.length === 0 ? t(EMPTY_KEY) : value.join(', ')
  return String(value)
}

const stateText = (state, t) => labelOr(t, `deck.state_${state}`, state)

/** The words of a change `{ field: { from, to } }` of one or more fields: `<field> <from> → <to>`. */
function changeText(payload, t) {
  return Object.entries(payload)
    .filter(([, change]) => change && typeof change === 'object' && 'to' in change)
    .map(([field, change]) => t('deck.sheet_record_change', {
      field: labelOr(t, `deck.sheet_f_${field}`, field), from: valueText(change.from, t), to: valueText(change.to, t),
    }))
    .join(' / ')
}

function whatText(event, t, titleOf) {
  const { kind, payload } = event
  if (kind === 'created') return t('deck.sheet_record_created', { level: t(`deck.list_level_${payload.level}`), title: payload.title ?? '' })
  if (kind === 'state_changed') {
    const base = t('deck.sheet_record_state', { from: stateText(payload.from, t), to: stateText(payload.to, t) })
    return payload.reason ? `${base} (${t('deck.sheet_record_reason', { reason: payload.reason })})` : base
  }
  if (kind === 'started') return t('deck.sheet_record_started')
  if (kind === 'answered') return changeText(payload, t) || t('deck.sheet_record_answered')
  if (kind === 'reordered') return t('deck.sheet_record_reordered', { from: payload.from + 1, to: payload.to + 1 })
  if (kind === 'link_added' || kind === 'link_removed') {
    return t(`deck.sheet_record_${kind}`, { title: titleOf(payload.other_id) || payload.external_db || '' })
  }
  if (kind === 'noted') return t(`deck.sheet_record_noted_${NOTED_WORDS.includes(payload.decision) ? payload.decision : 'decided'}`, { proposal: payload.proposal ?? '', note: payload.note ?? '' })
  if (kind === 'dependency_resolved') return t('deck.sheet_record_dependency_resolved', { title: payload.prerequisite_title ?? '' })
  if (kind === 'label_added' || kind === 'label_removed') return t(`deck.sheet_record_${kind}`, { label: payload.name ?? payload.label ?? '' })
  return changeText(payload, t) || labelOr(t, `deck.sheet_record_kind_${kind}`, kind)
}

// The decisions a sentence of the operator's is written with, besides passing a proposal (`decided`): taking one back, and looking at the changes of a tab (`seen`, or `reverted` when they put them back).
const NOTED_WORDS = ['withdrawn', 'seen', 'reverted']

// The lines an entry of `log.md` is told in, with the word of each (the text that is none of the three has no word).
const LOG_PARTS = [['what', 'deck.sheet_record_log_what'], ['decided', 'deck.sheet_record_log_decided'], ['next', 'deck.sheet_record_log_next'], ['body', null]]
const BEFORE_ALL = Number.NEGATIVE_INFINITY

function eventLine(event, { t, titleOf, now }) {
  return { id: event.id, source: 'event', at: event.at, time: timeText(event.at, now), who: writerText(event, t), what: whatText(event, t, titleOf), parts: [] }
}

function logLine(entry, index, { t, now }) {
  const parts = LOG_PARTS.filter(([name]) => entry[name]).map(([name, key]) => ({ name, label: key ? t(key) : '', text: entry[name] }))
  return { id: `log-${index}`, source: 'log', at: entry.at, time: entry.at ? timeText(entry.at, now) : '', who: t('deck.sheet_record_log_who'), what: '', parts }
}

/**
 * The work done on a row (the `notes` of its record, as the backend gives them: newest first) as lines of the sheet: when, who wrote it, and what happened, what was decided and the next step.
 * @param {Array<{ at: string, writer_id: string, what: string | null, decided: string | null, next: string | null }>} notes
 */
export function noteLines(notes, { t, now = new Date() }) {
  return notes.map((note, index) => ({
    id: `note-${index}`,
    time: timeText(note.at, now),
    who: writerText({ writer_kind: note.writer_id.startsWith('operator') ? 'human' : 'tab', writer_id: note.writer_id }, t),
    parts: LOG_PARTS.filter(([name]) => note[name]).map(([name, key]) => ({ name, label: key ? t(key) : '', text: note[name] })),
  }))
}

const momentOf = (at) => {
  const moment = at ? Date.parse(at) : Number.NaN
  return Number.isNaN(moment) ? BEFORE_ALL : moment
}

/**
 * The history as the lines the sheet writes, oldest first: the lines of the record and the entries of the row's `log.md` in one run by their time (an entry with no
 * time, the text that came before the first heading of the file, goes first; lines of the same time stay in the order they came, the record's before the log's; the record's own
 * order is kept as the backend gave it).
 * @param {Array<{ id: number, at: string, writer_kind: string, writer_id: string, kind: string, payload: object }>} events
 * @param {{ t: Function, titleOf: (id: number | null) => string | null, now?: Date, log?: Array<{ at: string | null, what: string | null, decided: string | null, next: string | null, body: string | null }> }} words
 *   `titleOf` gives the title of a row of the book (for a dependency line), `now` the day the year of a time is compared with (a time of another year has its year
 *   written), `log` the entries of `log.md` in the order of the file
 * @returns {Array<{ id: number | string, source: 'event' | 'log', time: string, who: string, what: string, parts: Array<{ name: string, label: string, text: string }> }>}
 */
export function recordLines(events, { t, titleOf, now = new Date(), log = [] }) {
  const recorded = events.filter((event) => !SKIPPED_KINDS.has(event.kind)).map((event) => eventLine(event, { t, titleOf, now }))
  const logged = log
    .map((entry, index) => logLine(entry, index, { t, now }))
    .sort((left, right) => momentOf(left.at) - momentOf(right.at))
  // Two runs that are each oldest first (the record comes so from the backend): take from the log only what is older than the next line of the record.
  const merged = []
  let next = 0
  for (const line of recorded) {
    while (next < logged.length && momentOf(logged[next].at) < momentOf(line.at)) merged.push(logged[next++])
    merged.push(line)
  }
  return [...merged, ...logged.slice(next)].map((line) => ({ id: line.id, source: line.source, time: line.time, who: line.who, what: line.what, parts: line.parts }))
}
