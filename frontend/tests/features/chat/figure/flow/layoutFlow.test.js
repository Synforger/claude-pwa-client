// A flow block is read as written, and its boxes never lie on each other, with loops and long ways drawn around them.
import { describe, it, expect } from 'vitest'
import { parseFlow } from '../../../../../src/features/chat/figure/flow/parseFlow.js'
import { ARROW_TEXT_HEIGHT_PX, HEAD_PX, layoutFlow } from '../../../../../src/features/chat/figure/flow/layoutFlow.js'

const laidOut = (source) => {
  const { flow } = parseFlow(source)
  const layout = layoutFlow(flow)
  return { flow, layout, box: Object.fromEntries(flow.boxes.map((name, i) => [name, layout.boxes[i]])) }
}
const overlaps = (boxes) => boxes.some((a, i) => boxes.slice(i + 1).some((b) => (
  a.x < b.x + b.width && b.x < a.x + a.width && a.y < b.y + b.height && b.y < a.y + a.height)))

describe('parseFlow', () => {
  it('reads boxes, arrows and the text of an arrow, with a colon inside a box left there', () => {
    expect(parseFlow('10:00 開始 -> 確認 : 毎朝 -> すぐ\n確認 → 終了').flow).toEqual({
      boxes: ['10:00 開始', '確認', '終了'],
      arrows: [{ from: 0, to: 1, text: '毎朝 -> すぐ' }, { from: 1, to: 2, text: '' }],
    })
  })

  it('draws an arrow written twice once', () => {
    expect(parseFlow('a -> b\na -> b : yes').flow.arrows).toEqual([{ from: 0, to: 1, text: 'yes' }])
  })
})

describe('layoutFlow', () => {
  it('puts a box below every box that leads to it, and never on another box', () => {
    const { flow, layout, box } = laidOut('a -> b\na -> c\nb -> d\nc -> d\nd -> e\na -> e : skip\nb -> f\nc -> f')
    for (const { from, to } of flow.arrows) expect(layout.boxes[to].y).toBeGreaterThan(layout.boxes[from].y)
    expect(overlaps(layout.boxes)).toBe(false)
    expect(box.e.y).toBeGreaterThan(box.d.y)
    for (const b of layout.boxes) expect(b.x + b.width).toBeLessThanOrEqual(layout.width)
  })

  it('draws a way back and a step to itself right of the boxes, inside the drawing', () => {
    const { layout, box } = laidOut('check -> fix : bad\nfix -> check : again\ncheck -> done\ndone -> done : wait')
    expect(box.fix.y).toBeGreaterThan(box.check.y)
    expect(layout.arrows).toHaveLength(4)
    const right = Math.max(...layout.boxes.map((b) => b.x + b.width))
    expect(layout.width).toBeGreaterThan(right)
    for (const { text } of layout.arrows) {
      if (text) expect(text.x + text.width / 2).toBeLessThanOrEqual(layout.width)
    }
  })

  it('leaves a piece of an arrow to be seen between its text and its head', () => {
    const { flow, layout } = laidOut('check -> ship : yes\ncheck -> order : no')
    flow.arrows.forEach(({ to }, i) => {
      const textBottom = layout.arrows[i].text.y + ARROW_TEXT_HEIGHT_PX / 2
      expect(layout.boxes[to].y - HEAD_PX - textBottom).toBeGreaterThanOrEqual(3)
    })
  })

  it('ends for boxes that all lead to each other', () => {
    expect(laidOut('a -> b\nb -> c\nc -> a\nb -> a\nc -> b').layout.boxes).toHaveLength(3)
  })

  it('orders a rank so that two plain chains do not cross', () => {
    const { box } = laidOut('top -> left\ntop -> right\nright -> under right\nleft -> under left')
    expect(Math.sign(box['under right'].x - box['under left'].x)).toBe(Math.sign(box.right.x - box.left.x))
  })

  it('breaks long words of a box into lines no wider than a box', () => {
    const { layout } = laidOut('これは箱の中に入りきらないほど長い日本語の説明です。 -> a_very_long_identifier_without_any_space_at_all_here')
    for (const b of layout.boxes) {
      expect(b.width).toBeLessThanOrEqual(190)
      expect(b.lines.length).toBeGreaterThan(1)
      for (const line of b.lines) expect(line).not.toMatch(/^[、。]/)
    }
  })
})
