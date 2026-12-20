// Places the boxes and arrows of a flow chart: ranks from the top by the longest way to a box, each rank centred, and
// arrows that skip ranks led between the boxes of the ranks they pass. Pure arithmetic, in px at the chart's own size
// (a chart wider than the reply is dragged sideways, never shrunk). Called by FlowChart.jsx.

import { textWidth } from '../chartScale.js'
import { backArrows, orderRanks, ranksOf } from './flowRanks.js'
import { wrapText } from './wrapText.js'

export const BOX_FONT_PX = 13
export const ARROW_FONT_PX = 12
export const LINE_PX = 18
export const ARROW_TEXT_HEIGHT_PX = 16
export const HEAD_PX = 8 // the length and width of an arrow head
const AXIS_FONT_PX = 11 // the size `textWidth` measures at

const BOX_TEXT_MAX_PX = 150
const BOX_PAD_X = 10
const BOX_PAD_Y = 7
const BOX_MIN_WIDTH = 48
const PASS_WIDTH = 10 // room an arrow takes in a rank it passes
const GAP_X = 20
const GAP_Y = 30
const GAP_Y_WITH_TEXT = 48 // an arrow's text leaves a piece of the arrow to be seen above its head
const TEXT_AT = 0.6 // how far along its first stretch an arrow's text stands: past the middle, where branches are apart
const TEXT_PAD = 3
const LOOP_REACH = 28 // how far a step to itself bulges
const LANE_FIRST = 24 // how far right of the boxes the first arrow that goes back runs
const LANE_STEP = 16
const EDGE = 2 // room for the outline of a box at the sides of the drawing

const widthAt = (fontSize) => (text) => (textWidth(text) * fontSize) / AXIS_FONT_PX
const round = (value) => Math.round(value * 10) / 10

// A point of the curve from `a` to `b` that leaves and arrives upright, at `t` of its way.
function onCurve(a, b, t) {
  const eased = 3 * t * t - 2 * t * t * t
  const middle = (a.y + b.y) / 2
  const y = (1 - t) ** 3 * a.y + 3 * (1 - t) * t * middle + t ** 3 * b.y
  return { x: a.x + (b.x - a.x) * eased, y }
}

const upright = (a, b) => {
  const middle = round((a.y + b.y) / 2)
  return `C${round(a.x)} ${middle} ${round(b.x)} ${middle} ${round(b.x)} ${round(b.y)}`
}

function arrowText(text, at) {
  if (!text) return null
  return { text, x: round(at.x), y: round(at.y), width: round(widthAt(ARROW_FONT_PX)(text) + TEXT_PAD * 2) }
}

// -> { width, height, boxes: [{ x, y, width, height, lines }], arrows: [{ path, text }] }; `x` and `y` of a box are its
// top left corner, of an arrow's text its middle.
export function layoutFlow({ boxes, arrows }) {
  const measure = widthAt(BOX_FONT_PX)
  const items = boxes.map((name) => {
    const lines = wrapText(name, BOX_TEXT_MAX_PX, measure)
    const width = Math.max(BOX_MIN_WIDTH, Math.ceil(Math.max(...lines.map(measure))) + BOX_PAD_X * 2)
    return { lines, width, height: lines.length * LINE_PX + BOX_PAD_Y * 2 }
  })
  const back = backArrows(boxes.length, arrows)
  const forward = arrows.filter((arrow) => !back.has(arrow))
  const rankOf = ranksOf(boxes.length, forward)
  const ranks = Array.from({ length: Math.max(...rankOf) + 1 }, () => [])
  items.forEach((item, box) => ranks[rankOf[box]].push(item))

  // an arrow that skips ranks takes a place in each of them
  const links = []
  const ways = new Map() // arrow → the items it goes through
  for (const arrow of forward) {
    const way = [items[arrow.from]]
    for (let r = rankOf[arrow.from] + 1; r < rankOf[arrow.to]; r++) {
      const pass = { passing: true, width: PASS_WIDTH, height: 0 }
      ranks[r].push(pass)
      way.push(pass)
    }
    way.push(items[arrow.to])
    for (let i = 1; i < way.length; i++) links.push({ upper: way[i - 1], lower: way[i] })
    ways.set(arrow, way)
  }
  orderRanks(ranks, links)

  const rowWidth = (row) => row.reduce((sum, item) => sum + item.width, GAP_X * (row.length - 1))
  const bodyWidth = Math.max(...ranks.map(rowWidth))
  const gap = arrows.some((arrow) => arrow.text) ? GAP_Y_WITH_TEXT : GAP_Y
  let top = EDGE
  for (const row of ranks) {
    const height = Math.max(...row.map((item) => item.height))
    let left = EDGE + (bodyWidth - rowWidth(row)) / 2
    for (const item of row) {
      item.x = left
      item.y = item.passing ? top : top + (height - item.height) / 2
      item.rankTop = top
      item.rankBottom = top + height
      left += item.width + GAP_X
    }
    top += height + gap
  }
  const height = top - gap + EDGE

  let width = bodyWidth + EDGE * 2
  const reach = (text) => { if (text) width = Math.max(width, text.x + text.width / 2 + EDGE) }
  const middleX = (item) => item.x + item.width / 2
  const middleY = (item) => item.y + item.height / 2
  let lane = bodyWidth + LANE_FIRST
  const drawn = arrows.map((arrow) => {
    if (back.has(arrow)) {
      const [from, to] = [items[arrow.from], items[arrow.to]]
      const self = from === to
      const start = { x: from.x + from.width, y: middleY(from) - (self ? 7 : 0) }
      const end = { x: to.x + to.width, y: middleY(to) + (self ? 7 : 0) }
      const side = self ? start.x + LOOP_REACH : lane
      if (!self) lane += LANE_STEP
      width = Math.max(width, side + EDGE)
      // the middle of the curve, where its text stands
      const text = arrowText(arrow.text, { x: (start.x + end.x) / 8 + side * 0.75, y: (start.y + end.y) / 2 })
      reach(text)
      const path = `M${round(start.x)} ${round(start.y)}C${round(side)} ${round(start.y)} ${round(side)} ${round(end.y)} ${round(end.x)} ${round(end.y)}`
      return { path, text }
    }
    const way = ways.get(arrow)
    let at = { x: middleX(way[0]), y: way[0].y + way[0].height }
    let path = `M${round(at.x)} ${round(at.y)}`
    let text = null
    for (let i = 1; i < way.length; i++) {
      const item = way[i]
      const to = { x: middleX(item), y: item.passing ? item.rankTop : item.y }
      path += upright(at, to)
      if (i === 1) text = arrowText(arrow.text, onCurve(at, to, TEXT_AT))
      at = to
      if (item.passing) {
        at = { x: to.x, y: item.rankBottom }
        path += `L${round(at.x)} ${round(at.y)}`
      }
    }
    reach(text)
    return { path, text }
  })

  return {
    width: Math.ceil(width),
    height: Math.ceil(height),
    boxes: items.map(({ x, y, width: boxWidth, height: boxHeight, lines }) => (
      { x: round(x), y: round(y), width: boxWidth, height: boxHeight, lines })),
    arrows: drawn,
  }
}
