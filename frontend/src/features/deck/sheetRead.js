// The fields of the open sheet of a row as it is read: only those that hold something, in the order a reader wants them (what it is done by and how far it is, then who and when, then why, then the rest), each
// kept as `sheetFields.js` wrote it. The fields not named here follow in the order they came. No screen, no request. Used by `ItemSheet.jsx`.

const READ_ORDER = [
  'reviewer', 'review_note', 'done_evidence', 'done_condition', 'deliverable', 'next_step', 'wait', 'next_check', 'situation',
  'assignee', 'owner', 'due', 'due_kind', 'deadline', 'start_planned', 'start_actual', 'estimate', 'actual', 'dependency',
  'overview', 'description', 'purpose', 'origin', 'for_whom', 'request_text', 'conclusion', 'recommendation', 'candidates', 'answer',
]

/** @param {import('./sheetFields.js').SheetField[]} fields every field of the row, as `sheetFields` gives them */
export function readFields(fields) {
  const rank = (key) => {
    const at = READ_ORDER.indexOf(key)
    return at === -1 ? READ_ORDER.length : at
  }
  return fields.filter(({ lines }) => lines.length > 0).map((field, at) => ({ field, at })).sort((a, b) => rank(a.field.key) - rank(b.field.key) || a.at - b.at).map(({ field }) => field)
}
