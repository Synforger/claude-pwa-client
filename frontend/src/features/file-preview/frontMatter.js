// md の先頭の frontmatter (= `---` で挟んだ YAML) を本文から切り離す判定 (= 純関数。 file にも DOM にも触らない)。
// プレビューが frontmatter を本文の上の表にして、 残りだけを Markdown として描くために使う。
//
//   splitFrontMatter(text) → { fields, raw, body }
//     fields : 表にできる時は [{ key, value }]、 frontmatter が無い時と表にできない時は null
//     raw    : 2 本の `---` の間の文字列 (= frontmatter が無い時は null)
//     body   : 閉じの後ろの本文 (= frontmatter が無い時は text そのまま)

const OPEN = '---'
const CLOSES = ['---', '...']
const NONE = (text) => ({ fields: null, raw: null, body: text })

// 字下げの無い `key: value` の行。 key は最初の `:` までで、 `:` の後ろは空白か行末でなければ key の形にしない
// (= `http://x` のような行を key にしない)
const KEY_LINE = /^([^\s:][^:]*):(?:\s+(.*))?$/
// 字下げの無い並びの行 (= `- a`、 値の無い `-` も)
const LIST_LINE = /^-(\s|$)/
const QUOTES = ['"', "'"]

function stripQuotes(value) {
  const quote = value[0]
  const enclosed = value.length >= 2 && QUOTES.includes(quote) && value[value.length - 1] === quote
  return enclosed ? value.slice(1, -1) : value
}

// 1 つのキーの値: 1 行ならその行 (囲みの引用符を外す)、 続き行があれば字下げのまま改行でつなぐ
function joinValue(inline, continuation) {
  if (continuation.length === 0) return stripQuotes(inline)
  const lines = inline === '' ? continuation : [inline, ...continuation]
  return lines.join('\n').trimEnd()
}

// 表にできない行が 1 つでもあれば null
function parseFields(raw) {
  const entries = []
  for (const line of raw.split(/\r?\n/)) {
    if (line.trim() === '') continue
    const current = entries[entries.length - 1]
    if (/^\s/.test(line) || LIST_LINE.test(line)) {
      if (!current) return null
      current.continuation.push(line.trimEnd())
      continue
    }
    const match = KEY_LINE.exec(line)
    if (!match) return null
    entries.push({ key: match[1].trim(), inline: (match[2] ?? '').trim(), continuation: [] })
  }
  return entries.map(({ key, inline, continuation }) => ({ key, value: joinValue(inline, continuation) }))
}

export function splitFrontMatter(text) {
  const firstBreak = text.indexOf('\n')
  if (firstBreak === -1 || text.slice(0, firstBreak).replace(/\r$/, '') !== OPEN) return NONE(text)
  const rawStart = firstBreak + 1
  let lineStart = rawStart
  while (lineStart <= text.length) {
    const lineBreak = text.indexOf('\n', lineStart)
    const lineEnd = lineBreak === -1 ? text.length : lineBreak
    if (CLOSES.includes(text.slice(lineStart, lineEnd).replace(/\r$/, ''))) {
      const raw = text.slice(rawStart, lineStart).replace(/\r?\n$/, '')
      return { fields: parseFields(raw), raw, body: lineBreak === -1 ? '' : text.slice(lineBreak + 1) }
    }
    if (lineBreak === -1) break
    lineStart = lineBreak + 1
  }
  return NONE(text)
}
