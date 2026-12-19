// Moving a card of the kanban: where a drop lands, what the backend's refusal asks for, and the values typed to meet it. No screen,
// no request.

export const ESTIMATE_FIELDS = ['estimate_head_pct', 'estimate_children_pct', 'estimate_hours']
export const ACTUAL_FIELDS = ['actual_head_pct', 'actual_children_pct', 'actual_hours']
export const EVIDENCE_FIELD = 'done_evidence'

const MISSING = 'missing_field:'
const OPEN_DEPENDENCY = 'dependency_open:'
// A line that only says why the actuals could not be filled in from the records: it asks for nothing of its own.
const ACTUALS_NOT_FILLED = 'actuals_not_filled'
const AMOUNT = /^\d+(\.\d+)?$/

/**
 * Where a card dropped on a cell of the board goes.
 * @param {import('./kanbanData.js').KanbanCard} card
 * @param {{ band: string, state: string }} target the band (project) and the column (state) of the cell
 * @returns {'stay' | 'elsewhere' | 'move'} `elsewhere` is another project's band, which a card never enters (its parent would change)
 */
export function dropOutcome(card, target) {
  if (target.band !== card.band) return 'elsewhere'
  return target.state === card.column ? 'stay' : 'move'
}

/**
 * What a refusal of a move says, sorted by what the operator can do about it.
 * @param {string[]} codes the codes of the backend's `deck_refused`
 * @returns {{ estimates: boolean, actuals: boolean, evidence: boolean, dependencies: number[], others: string[] }}
 *   `estimates`, `actuals` and `evidence` are what can be typed; `dependencies` are the rows it waits for (typing cannot solve them); `others` are codes this screen has no field for
 */
export function readRefusal(codes) {
  const missing = codes.filter((code) => code.startsWith(MISSING)).map((code) => code.slice(MISSING.length))
  const typed = new Set([...ESTIMATE_FIELDS, ...ACTUAL_FIELDS, EVIDENCE_FIELD])
  return {
    estimates: missing.some((name) => ESTIMATE_FIELDS.includes(name)),
    actuals: missing.some((name) => ACTUAL_FIELDS.includes(name)),
    evidence: codes.includes('evidence_required') || missing.includes(EVIDENCE_FIELD),
    dependencies: codes.filter((code) => code.startsWith(OPEN_DEPENDENCY)).map((code) => Number(code.slice(OPEN_DEPENDENCY.length))),
    others: codes.filter((code) => {
      if (code.startsWith(OPEN_DEPENDENCY) || code.startsWith(ACTUALS_NOT_FILLED) || code === 'evidence_required') return false
      return !(code.startsWith(MISSING) && typed.has(code.slice(MISSING.length)))
    }),
  }
}

/** A typed amount (% of the window, or hours) as a number, null when it is not a number of 0 or more (0 is a value). */
export const amountOf = (text) => (AMOUNT.test(String(text ?? '').trim()) ? Number(String(text).trim()) : null)

/**
 * The write the typed values make, or null while a field that is asked for is empty or not a number.
 * @param {ReturnType<typeof readRefusal>} refusal
 * @param {Record<string, string>} values the typed text of each field
 * @returns {{ changes: Record<string, number>, evidence: string | undefined } | null}
 */
export function entryRequest(refusal, values) {
  const changes = {}
  const asked = [...(refusal.estimates ? ESTIMATE_FIELDS : []), ...(refusal.actuals ? ACTUAL_FIELDS : [])]
  for (const name of asked) {
    const amount = amountOf(values[name])
    if (amount === null) return null
    changes[name] = amount
  }
  const proof = (values[EVIDENCE_FIELD] ?? '').trim()
  if (refusal.evidence && !proof) return null
  return { changes, evidence: refusal.evidence ? proof : undefined }
}

/** Whether the typed values can meet the refusal: something is asked for, and nothing that typing cannot solve holds the card. */
export const canEnter = (refusal, values) =>
  refusal.dependencies.length === 0 && refusal.others.length === 0 && (refusal.estimates || refusal.actuals || refusal.evidence) && entryRequest(refusal, values) !== null
