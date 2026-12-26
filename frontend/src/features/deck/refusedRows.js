// What a refused decision of a bundle says, in the words of the operator's screen: for each row the backend refused (the rows it names with the code that
// stopped it: `personal#21 項目 1`), one line "『題』は 推奨が空なので確定できません", never the commands a tab is told to type. The rows that are not named are not refused,
// so the entries that pass can be decided alone. No screen, no request. Used by `ProposalCard.jsx`, `ProposalEntry.jsx` and `YourTurnRow.jsx`.

import { labelOr } from './labelOr.js'

// "personal#21 項目 1": the book, the number of the row and the number of the entry of the bundle.
const WHERE = /#(\d+)\s+項目\s+(\d+)/

/** The words of one code, for a row: a field that is empty is named by the word the row's sheet has for it. */
function reasonOf(code, t) {
  const [head, rest = ''] = code.split(':')
  if (head === 'missing_field') return { kind: 'field', text: labelOr(t, `deck.sheet_f_${rest}`, rest) }
  if (head === 'dependency_open') return { kind: 'other', text: t('deck.refused_dependency', { id: rest }) }
  if (head === 'evidence_required') return { kind: 'other', text: t('deck.refused_evidence') }
  if (head === 'waiting_on_left') return { kind: 'other', text: t('deck.refused_waiting') }
  if (head === 'parent_must_be') return { kind: 'other', text: t('deck.refused_parent_must_be') }
  if (head === 'parent_closed') return { kind: 'other', text: t('deck.refused_parent_closed', { id: rest }) }
  if (head === 'review_not_passed') return { kind: 'other', text: t('deck.refused_review') }
  if (head === 'open_row_below') return { kind: 'other', text: t('deck.refused_open_below', { id: rest }) }
  return { kind: 'other', text: t('deck.refused_other', { code }) }
}

/**
 * The entries a refusal is about, each with the row, the entry and the reasons in words.
 * @param {{ code?: string, rows?: Record<string, string[]> } | null} error
 * @param {Function} t
 * @returns {{ item: number, entry: number, fields: string[], others: string[] }[]}
 */
export function refusedEntries(error, t) {
  if (!error || error.code !== 'deck_refused' || !error.rows) return []
  const found = new Map()
  for (const [code, wheres] of Object.entries(error.rows)) {
    for (const where of wheres) {
      const hit = WHERE.exec(where)
      if (!hit) continue
      const item = Number(hit[1])
      const entry = Number(hit[2])
      const key = `${item}:${entry}`
      const refused = found.get(key) ?? { item, entry, fields: [], others: [] }
      const reason = reasonOf(code, t)
      ;(reason.kind === 'field' ? refused.fields : refused.others).push(reason.text)
      found.set(key, refused)
    }
  }
  return [...found.values()]
}

/**
 * What an entry's decision would be refused for now, in words (the codes the backend lists in `problems` of the entry): "推奨が空・親がプロジェクトではありません".
 * @param {string[]} codes
 * @param {Function} t
 * @returns {string}
 */
export function blockedWhy(codes, t) {
  const reasons = codes.map((code) => reasonOf(code, t))
  const fields = reasons.filter((reason) => reason.kind === 'field').map((reason) => reason.text)
  const others = reasons.filter((reason) => reason.kind !== 'field').map((reason) => reason.text)
  return [...(fields.length ? [t('deck.refused_empty', { fields: fields.join(t('deck.refused_sep')) })] : []), ...others].join(t('deck.refused_sep'))
}

/** One line for a refused entry: "『題』は 推奨・期限が空なので確定できません". `titleOf(item, entry)` gives the title of its row. */
export function refusedLine(refused, titleOf, t) {
  const why = [...(refused.fields.length ? [t('deck.refused_empty', { fields: refused.fields.join(t('deck.refused_sep')) })] : []), ...refused.others]
  return t('deck.refused_row', { title: titleOf(refused.item, refused.entry) || `#${refused.item}`, why: why.join(t('deck.refused_sep')) })
}
