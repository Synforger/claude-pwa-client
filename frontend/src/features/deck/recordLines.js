// A line of the record of a row (`events`) as one Japanese line for the sheet: when, who wrote it, and what happened (a move of the state, a field from its
// old value to its new one, an answer, the proof a row was done with). No screen, no request. Used by `SheetRecord.jsx`.

import { labelOr } from './labelOr.js'
import { tierLabel, parseTierId } from './tierId.js'

// The lines the sheet does not write: the operator's mark that a change was seen is not something that happened to the row.
const SKIPPED_KINDS = new Set(['reviewed'])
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
  if (event.writer_kind === 'human') return t('deck.sheet_writer_human')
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
  if (kind === 'dependency_resolved') return t('deck.sheet_record_dependency_resolved', { title: payload.prerequisite_title ?? '' })
  if (kind === 'label_added' || kind === 'label_removed') return t(`deck.sheet_record_${kind}`, { label: payload.name ?? payload.label ?? '' })
  return changeText(payload, t) || labelOr(t, `deck.sheet_record_kind_${kind}`, kind)
}

/**
 * The record as the lines the sheet writes, oldest first.
 * @param {Array<{ id: number, at: string, writer_kind: string, writer_id: string, kind: string, payload: object }>} events
 * @param {{ t: Function, titleOf: (id: number | null) => string | null, now?: Date }} words `titleOf` gives the title of a row of the book (for a dependency line), `now` the day the year of a time is
 *   compared with (a time of another year has its year written)
 * @returns {Array<{ id: number, time: string, who: string, what: string }>}
 */
export function recordLines(events, { t, titleOf, now = new Date() }) {
  return events
    .filter((event) => !SKIPPED_KINDS.has(event.kind))
    .map((event) => ({
      id: event.id, time: timeText(event.at, now), who: writerText(event, t), what: whatText(event, t, titleOf),
    }))
}
