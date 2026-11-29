// @vitest-environment jsdom
//
// A ```flow block of a reply is drawn as a flow chart; one that cannot be read stays a code block with the reason.
import { describe, it, expect, afterEach } from 'vitest'
import { render, cleanup, fireEvent, waitFor } from '@testing-library/react'
import MessageRenderer from '../../../../../src/features/chat/MessageRenderer.jsx'

afterEach(cleanup)

const flow = (body) => `\`\`\`flow\n${body}\n\`\`\``
const show = (text) => render(<MessageRenderer text={text} onOpenFile={() => {}} />).container
const boxes = (container) => [...container.querySelectorAll('.fig-flow-box')].map((box) => {
  const rect = box.querySelector('rect')
  const [x, y, width, height] = ['x', 'y', 'width', 'height'].map((name) => Number(rect.getAttribute(name)))
  return { name: box.textContent, x, y, width, height, middle: x + width / 2 }
})
const drawn = async (container) => {
  await waitFor(() => expect(container.querySelector('.fig-flow svg')).not.toBeNull(), { timeout: 5_000 })
  return Object.fromEntries(boxes(container).map((box) => [box.name, box]))
}

describe('a flow block', () => {
  it('stands the two ways of a branch side by side under the box they leave', async () => {
    const container = show(flow('受付 -> 確認\n確認 -> 発送\n確認 -> 返却'))
    const at = await drawn(container)
    expect(at['確認'].y).toBeGreaterThan(at['受付'].y + at['受付'].height)
    expect(at['発送'].y).toBe(at['返却'].y)
    expect(at['発送'].x + at['発送'].width).toBeLessThan(at['返却'].x)
    expect(at['確認'].middle).toBeCloseTo((at['発送'].middle + at['返却'].middle) / 2, 0)
    expect(container.querySelectorAll('.fig-flow-arrow')).toHaveLength(3)
    expect(container.querySelector('.md-code')).toBeNull()
  })

  it('brings ways that join to one box below them all', async () => {
    const at = await drawn(show(flow('a → b\na → c\nb → d\nc → e → d')))
    expect(at.d.y).toBeGreaterThan(Math.max(at.b.y, at.c.y, at.e.y))
    expect(Object.keys(at)).toEqual(['a', 'b', 'c', 'd', 'e'])
  })

  it('writes the text of an arrow beside it, apart for the two ways of a branch', async () => {
    const container = show(flow('在庫 -> 発送 : ある\n在庫 -> 取り寄せ ： ない'))
    await drawn(container)
    const texts = [...container.querySelectorAll('.fig-flow-text')].map((g) => {
      const rect = g.querySelector('rect')
      return { text: g.textContent, left: Number(rect.getAttribute('x')), width: Number(rect.getAttribute('width')) }
    })
    expect(texts.map((t) => t.text)).toEqual(['ある', 'ない'])
    expect(texts[0].left + texts[0].width).toBeLessThanOrEqual(texts[1].left)
  })

  it('keeps its letters at 12 px or more and its own size, however wide', async () => {
    const container = show(flow(Array.from({ length: 6 }, (_, i) => `始まり -> 分かれた先の長い名前の箱 ${i}`).join('\n')))
    await drawn(container)
    const svg = container.querySelector('.fig-flow svg')
    expect(Number(svg.getAttribute('width'))).toBeGreaterThan(600)
    expect(svg.getAttribute('viewBox')).toBe(`0 0 ${svg.getAttribute('width')} ${svg.getAttribute('height')}`)
    const sizes = [...container.querySelectorAll('.fig-flow text')].map((t) => Number(t.getAttribute('font-size')))
    expect(Math.min(...sizes)).toBeGreaterThanOrEqual(12)
  })

  it.each([
    ['a line without an arrow', 'a -> b\njust words', 'line 2'],
    ['an arrow with no box', 'a ->', 'line 1'],
    ['no arrows at all', '', 'no arrows'],
    ['too many boxes', Array.from({ length: 41 }, (_, i) => `x${i} -> x${i + 1}`).join('\n'), 'more than 40 boxes'],
  ])('stays a code block with the reason for %s', async (_name, body, reason) => {
    const container = show(flow(body))
    await waitFor(() => expect(container.querySelector('.fig-error')).not.toBeNull(), { timeout: 5_000 })
    expect(container.querySelector('.fig-error').textContent).toContain(reason)
    expect(container.querySelector('.md-code')).not.toBeNull()
    expect(container.querySelector('.fig-flow')).toBeNull()
  })

  it('shows the text it was drawn from, and back', async () => {
    const container = show(flow('a -> b'))
    await drawn(container)
    fireEvent.click(container.querySelector('.fig-toggle'))
    expect(container.querySelector('.md-code').textContent).toBe('a -> b\n')
    fireEvent.click(container.querySelector('.fig-toggle'))
    expect(container.querySelector('.fig-flow')).not.toBeNull()
  })
})
