// Reads the text of a ```flow block into boxes and arrows. Called by the figure block of a reply.
//
//   Receive -> Check                 <- one arrow on a line, `->` or `→`
//   Check -> Send : yes              <- the text of the arrow after ` : ` (or ` ： `)
//   Check -> Fix : no
//   Fix -> Check -> Log              <- a line may chain; its text belongs to the last arrow
//
// A box is the words between the arrows; the same words are the same box. A block that cannot be read answers with a
// reason instead of drawing part of it.

export const MAX_FLOW_BOXES = 40 // more is a diagram nobody reads on a phone
export const MAX_FLOW_ARROWS = 60

const ARROW = /->|→/
// the colon needs a space on both sides, so that a time or a ratio in a box (`10:00`) stays in the box
const TEXT_MARK = /\s[:：](\s+|$)/

// -> { boxes: [name], text } of one line
function readLine(line) {
  const first = ARROW.exec(line)
  const mark = first && TEXT_MARK.exec(line.slice(first.index))
  const end = mark ? first.index + mark.index : line.length
  const text = mark ? line.slice(end + mark[0].length).trim() : ''
  return { boxes: line.slice(0, end).split(new RegExp(ARROW, 'g')).map((name) => name.trim()), text }
}

// -> { flow: { boxes, arrows } } or { error: { code, line?, value? } }. `boxes` are the names in the order they first
// appear, `arrows` are { from, to, text } with the places of the boxes. `line` counts from the block's first line.
export function parseFlow(source) {
  const fail = (code, extra) => ({ error: { code, ...extra } })
  const boxes = []
  const arrows = new Map() // "from to" → arrow
  const placeOf = (name) => {
    const at = boxes.indexOf(name)
    return at >= 0 ? at : boxes.push(name) - 1
  }
  for (const [index, raw] of source.split('\n').entries()) {
    const line = raw.trim()
    if (line === '') continue
    const { boxes: names, text } = readLine(line)
    if (names.length < 2) return fail('flow_arrow', { line: index + 1 })
    if (names.includes('')) return fail('flow_box', { line: index + 1 })
    for (let i = 1; i < names.length; i++) {
      const from = placeOf(names[i - 1])
      const to = placeOf(names[i])
      const label = i === names.length - 1 ? text : ''
      const key = `${from} ${to}`
      const written = arrows.get(key)
      if (written) written.text ||= label
      else arrows.set(key, { from, to, text: label })
    }
  }
  if (arrows.size === 0) return fail('flow_empty')
  if (boxes.length > MAX_FLOW_BOXES) return fail('flow_boxes', { value: MAX_FLOW_BOXES })
  if (arrows.size > MAX_FLOW_ARROWS) return fail('flow_arrows', { value: MAX_FLOW_ARROWS })
  return { flow: { boxes, arrows: [...arrows.values()] } }
}
