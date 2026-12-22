// The boxes of Deck that stand over the whole window (the sheet, the window of a write, the gantt shown alone) cover the clock and the notch at the top and the home bar at the foot of
// a phone, so each keeps its head (where the ✕ and the Back are) and its foot clear of them. A sheet whose head began at the top edge of the window would have its ✕ under the clock band the moment
// it opened. How it looks is tried in a headless Chrome with the safe areas given (`env(safe-area-inset-*)`); here is what the stylesheets promise.
import { readdirSync, readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'

const DECK_DIR = resolve(import.meta.dirname, '../../../src/features/deck')
const TOP = 'env(safe-area-inset-top)'
const BOTTOM = 'env(safe-area-inset-bottom)'

const read = (name) => readFileSync(resolve(DECK_DIR, name), 'utf-8')
/** The rules of a stylesheet as `{ selector, body }` (a rule inside a media query is a rule). */
const rulesOf = (text) => [...text.matchAll(/([^{}]+)\{([^{}]*)\}/g)].map(([, selector, body]) => ({ selector: selector.replace(/\/\*[\s\S]*?\*\//g, '').trim(), body }))
const ruleOf = (name, selector) => rulesOf(read(name)).find((rule) => rule.selector === selector)

describe('the boxes of Deck that stand over the whole window keep clear of the safe areas', () => {
  const stylesheets = readdirSync(DECK_DIR, { recursive: true }).filter((name) => name.endsWith('.css'))
  const windowBoxes = stylesheets.flatMap((name) => rulesOf(read(name)).filter((rule) => /position:\s*fixed/.test(rule.body) && /inset:\s*0/.test(rule.body)).map((rule) => ({ name, ...rule })))

  it('finds the boxes there are (the sheet, the window of a write, the gantt shown alone)', () => {
    expect(windowBoxes.map((box) => box.selector).sort()).toEqual(['.deck-gantt-full', '.deck-row-overlay', '.deck-sheet-overlay'])
  })

  it.each(['Sheet.css', 'RowDialog.css', 'Gantt.css'])('%s says the room the clock and the home bar take', (name) => {
    expect(read(name)).toContain(TOP)
    expect(read(name)).toContain(BOTTOM)
  })

  it('the head of the sheet (the ✕) starts under the band at the top', () => {
    expect(ruleOf('Sheet.css', '.deck-sheet-head').body).toContain(TOP)
  })

  it('what ends the sheet stays above the home bar: the field to talk in, or the body when there is none', () => {
    expect(ruleOf('Sheet.css', '.deck-sheet-talk').body).toContain(BOTTOM)
    expect(ruleOf('Sheet.css', '.deck-sheet-body:last-child').body).toContain(BOTTOM)
  })

  it.each(['.deck-row-overlay', '.deck-gantt-full'])('%s keeps its content out of all four safe areas', (selector) => {
    const body = rulesOf(read(selector === '.deck-row-overlay' ? 'RowDialog.css' : 'Gantt.css')).find((rule) => rule.selector === selector).body
    for (const side of ['top', 'right', 'bottom', 'left']) expect(body).toContain(`env(safe-area-inset-${side})`)
  })
})
