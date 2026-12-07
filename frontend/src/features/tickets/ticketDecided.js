// 票の「決め」 (= タブが自分で決めて進めた物) を、 票を読んだ結果から取り出す純関数。 決めは `decided: true` の `added` の件で、
// 本文の 1 段目 (= 最初の空行まで) がちょうど 3 行 (決めた事・なぜ・戻し方)、 空行より下が候補と経緯。 操作者が戻すよう求めると、
// その決めの時刻 (`decided_at`) を持つ `overturned` の件が足される (= 決めの件は書き換わらない)。

/** 決めの件の本文を 3 行と残りに分ける。 1 段目が 3 行でなければ null (= backend は断るので、 来るのは壊れた件だけ)。 */
function partsOf(text) {
  const lines = String(text ?? '').split('\n').map((line) => line.trimEnd())
  while (lines.length > 0 && lines[0].trim() === '') lines.shift()
  const blank = lines.findIndex((line) => line.trim() === '')
  const head = (blank < 0 ? lines : lines.slice(0, blank)).map((line) => line.trim())
  if (head.length !== 3) return null
  return { what: head[0], why: head[1], undo: head[2], rest: blank < 0 ? '' : lines.slice(blank + 1).join('\n').trim() }
}

/** 決めを、 枠で出す物 (`shown` = まだ戻すよう求めていない決めと、 今この画面で送った決め) と、 畳む物 (`past` = 前に覆した決め) に分ける。
 *  `sent` は今この画面で送った決めの時刻をキーにした Map。 */
export function splitDecisions(decisions, sent) {
  return {
    shown: decisions.filter((decision) => !decision.overturn || sent.has(decision.at)),
    past: decisions.filter((decision) => decision.overturn && !sent.has(decision.at)),
  }
}

/** `entries` は `GET /tickets/{id}/answer` の件。 → 新しい順の決めの並び。 1 つは
 *  { at, writer, what, why, undo, rest, overturn }。 `overturn` は戻すよう求めた件 ({ at, text })、 まだなら null。 */
export function decisionsOf(entries) {
  const lines = Array.isArray(entries) ? entries : []
  const overturned = new Map(lines.filter((entry) => entry.kind === 'overturned' && typeof entry.decided_at === 'string')
    .map((entry) => [entry.decided_at, { at: entry.at, text: String(entry.text ?? '') }]))
  const decisions = []
  for (const entry of lines) {
    if (entry.kind !== 'added' || entry.decided !== true) continue
    const parts = partsOf(entry.text)
    if (parts) decisions.push({ at: entry.at, writer: entry.tab_title || '', ...parts, overturn: overturned.get(entry.at) ?? null })
  }
  return decisions.reverse()
}
