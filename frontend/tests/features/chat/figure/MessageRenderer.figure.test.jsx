// @vitest-environment jsdom
//
// A ```chart or ```svg block of a reply is drawn in place; one that cannot be drawn stays a code block with the reason.
// A drawing is only ever an <img>, so nothing in it can run.
import { describe, it, expect, afterEach } from 'vitest'
import { render, cleanup, fireEvent } from '@testing-library/react'
import MessageRenderer, { COLLAPSE_CHARS, isCollapsibleMessage, previewUpTo } from '../../../../src/features/chat/MessageRenderer.jsx'
import { figureLines } from '../../../../src/features/chat/figure/figureFences.js'
import { svgImageSource } from '../../../../src/features/chat/figure/svgImageSource.js'

afterEach(cleanup)

const fence = (language, body) => `\`\`\`${language}\n${body}\n\`\`\``
const show = (text, props = {}) => render(<MessageRenderer text={text} onOpenFile={() => {}} {...props} />).container
const drawn = (url) => decodeURIComponent(url.slice(url.indexOf(',') + 1))

describe('a chart block', () => {
  it('draws one bar per value with the value as written', () => {
    const container = show(`before\n\n${fence('chart', 'bar Items\nweek, open, closed\nW1, 3, 1\nW2, 7, -')}\n\nafter`)
    expect(container.querySelector('.fig-title').textContent).toBe('Items')
    expect(container.querySelectorAll('.fig-bar')).toHaveLength(3)
    expect([...container.querySelectorAll('.fig-bar-value')].map((n) => n.textContent)).toEqual(['3', '1', '7', '–'])
    expect([...container.querySelectorAll('.fig-key')].map((n) => n.textContent)).toEqual(['open', 'closed'])
    expect(container.querySelector('.md-code')).toBeNull()
  })

  it('draws bars from zero, negative ones to the left of it', () => {
    const container = show(fence('chart', 'bar\nname, delta\nup, 3\ndown, -1'))
    const [up, down] = [...container.querySelectorAll('.fig-bar')]
    expect([up.style.left, up.style.width]).toEqual(['25%', '75%'])
    expect([down.style.left, down.style.width]).toEqual(['0%', '25%'])
    expect(down.className).toContain('negative')
    expect(container.querySelector('.fig-legend')).toBeNull()
    expect(container.querySelector('.fig-subtitle').textContent).toBe('delta')
  })

  it('stacks the parts of one x on one bar against the largest sum, with the values as written', () => {
    const container = show(fence('chart', 'stack Tasks\narea, done, left\nChat, 30, 10\nFiles, 10, -\nVoice, 0, 20'))
    const bars = [...container.querySelectorAll('.fig-stack-track')]
      .map((track) => [...track.querySelectorAll('.fig-segment')].map((part) => part.style.width))
    expect(bars).toEqual([['75%', '25%'], ['25%'], ['50%']])
    // a part keeps the colour of its series where the ones before it are empty
    expect(container.querySelectorAll('.fig-stack-track')[2].querySelector('.fig-segment').style.background)
      .toBe('var(--fig-series-2)')
    expect([...container.querySelectorAll('.fig-stack-values')].map((row) => [...row.children].map((n) => n.textContent)))
      .toEqual([['30', '10'], ['10', '–'], ['0', '20']])
    expect([...container.querySelectorAll('.fig-legend .fig-key')].map((n) => n.textContent)).toEqual(['done', 'left'])
    expect(container.querySelector('.md-code')).toBeNull()
  })

  it('keeps a stacked bar with a negative value as a code block with the reason', () => {
    const container = show(fence('chart', 'stack\narea, done, left\nChat, 3, -1'))
    expect(container.querySelector('.fig-error').textContent).toContain('-1')
    expect(container.querySelector('.fig-chart')).toBeNull()
  })

  it('draws a line per series and reads the values of the tapped x', () => {
    const container = show(fence('chart', 'line\nday, a, b\nMon, 1, 4\nTue, , 5\nWed, 3, 6'))
    expect(container.querySelectorAll('.fig-line')).toHaveLength(2)
    // the missing value breaks the first line in two
    expect(container.querySelector('.fig-line').getAttribute('d').match(/M/g)).toHaveLength(2)
    expect(container.querySelector('.fig-readout').textContent).toBe('Weda3b6')
    fireEvent.pointerDown(container.querySelector('.fig-plot'), { clientX: 0 })
    expect(container.querySelector('.fig-readout').textContent).toBe('Mona1b4')
  })

  it('shows the text it was drawn from, and back', () => {
    const container = show(fence('chart', 'bar\nname, n\na, 1'))
    const toggle = container.querySelector('.fig-toggle')
    fireEvent.click(toggle)
    expect(container.querySelector('.md-code').textContent).toBe('bar\nname, n\na, 1\n')
    expect(container.querySelector('.fig-chart')).toBeNull()
    fireEvent.click(toggle)
    expect(container.querySelector('.fig-chart')).not.toBeNull()
  })

  it('stays a code block with the reason when it cannot be read', () => {
    const container = show(fence('chart', 'bar\nname, n\na, many'))
    expect(container.querySelector('.md-code').textContent).toContain('a, many')
    expect(container.querySelector('.fig-error').textContent).toContain('many')
    expect(container.querySelector('.fig-chart')).toBeNull()
  })

  it('is drawn while the reply is still arriving, and in a note', () => {
    const text = fence('chart', 'bar\nname, n\na, 1')
    expect(show(text, { streaming: true }).querySelector('.fig-chart')).not.toBeNull()
    cleanup()
    expect(show(text, { asWritten: true }).querySelector('.fig-chart')).not.toBeNull()
  })
})

describe('an svg block', () => {
  const svg = '<svg viewBox="0 0 120 40"><script>window.ran = 1</script><rect width="120" height="40" onload="window.ran = 2"/></svg>'

  it('is shown as an image and never put into the page', () => {
    const container = show(fence('svg', svg))
    const img = container.querySelector('img.fig-svg')
    expect(img.getAttribute('src').startsWith('data:image/svg+xml;charset=utf-8,')).toBe(true)
    expect(container.querySelector('svg, script, rect')).toBeNull()
    expect(window.ran).toBeUndefined()
  })

  it('gets the namespace and the size an image needs', () => {
    const text = drawn(svgImageSource(svg))
    expect(text).toContain('xmlns="http://www.w3.org/2000/svg"')
    expect(text).toContain('width="120"')
    expect(text).toContain('height="40"')
    expect(drawn(svgImageSource('<svg viewBox="0 0 10 20" width="100%"><g/></svg>'))).toMatch(/width="10" height="20"/)
    expect(drawn(svgImageSource('<svg width="5" height="6" viewBox="0 0 50 60"/>'))).toContain('width="5"')
    expect(drawn(svgImageSource('<?xml version="1.0"?>\n<svg xmlns="http://www.w3.org/2000/svg"><use xlink:href="#a"/></svg>')))
      .toContain('xmlns:xlink=')
  })

  it.each(['<svg><rect></svg>', 'not a drawing', '<html><svg/></html>'])('stays a code block with the reason: %s', (body) => {
    const container = show(fence('svg', body))
    expect(container.querySelector('img')).toBeNull()
    expect(container.querySelector('.md-code').textContent).toContain(body)
    expect(container.querySelector('.fig-error')).not.toBeNull()
  })

  it('turns into a code block when the browser refuses the image', () => {
    const container = show(fence('svg', svg))
    fireEvent.error(container.querySelector('img.fig-svg'))
    expect(container.querySelector('img')).toBeNull()
    expect(container.querySelector('.fig-error')).not.toBeNull()
  })

  it('leaves other languages as code', () => {
    const container = show(fence('xml', svg))
    expect(container.querySelector('img')).toBeNull()
    expect(container.querySelector('.md-figure')).toBeNull()
  })
})

describe('folding a long reply', () => {
  const drawing = fence('svg', `<svg viewBox="0 0 10 10">\n${'<g/>\n\n'.repeat(1_000)}</svg>`)

  it('does not count the text of a figure', () => {
    const text = `intro\n\n${drawing}\n\noutro`
    expect(text.length).toBeGreaterThan(COLLAPSE_CHARS)
    expect(isCollapsibleMessage(text)).toBe(false)
    expect(show(text).querySelector('img.fig-svg')).not.toBeNull()
  })

  it('keeps a figure whole in the preview of a reply that folds', () => {
    const text = `intro\n\n${drawing}\n\n${'long text\n\n'.repeat(600)}`
    expect(isCollapsibleMessage(text)).toBe(true)
    const preview = previewUpTo(text, 2_000)
    expect(preview).toContain(drawing)
    expect(preview.length).toBeLessThan(text.length)
  })

  it('counts a figure block that is never closed, and other code blocks', () => {
    expect(isCollapsibleMessage(`\`\`\`svg\n${'x\n'.repeat(3_000)}`)).toBe(true)
    expect(isCollapsibleMessage(fence('js', 'x\n'.repeat(3_000)))).toBe(true)
    expect(figureLines('a\n````chart\n```\n````\nb')).toEqual([false, true, true, true, false])
    expect(figureLines('```js\n```chart\n```')).toEqual([false, false, false])
  })
})
