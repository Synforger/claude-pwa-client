// The colours of the four levels of the list, read from the one block of Board.css that sets them: the tag and the thin line of a row's left
// take the same variable, the text of a tag is readable on it (4.5:1), and the line is seen against the card it stands in (3:1).
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, it, expect } from 'vitest'

const css = readFileSync(resolve(import.meta.dirname, '../../../src/features/deck/Board.css'), 'utf-8')

const LEVELS = ['goal', 'project', 'task', 'subtask']
const FILLED = ['goal', 'project', 'task']
const ROW_CLASS = { goal: 'deck-goal', project: 'deck-project', task: 'deck-task', subtask: 'deck-subtask' }
// The ground a row stands on: the project card's `--surface` falls back to this.
const CARD = '#202024'
const TEXT_RATIO = 4.5
const LINE_RATIO = 3

const hex = (text) => [1, 3, 5].map((start) => parseInt(text.slice(start, start + 2), 16) / 255)
const channel = (value) => (value <= 0.03928 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4)
const luminance = (text) => hex(text).map(channel).reduce((sum, value, index) => sum + value * [0.2126, 0.7152, 0.0722][index], 0)
const ratio = (one, other) => {
  const [high, low] = [luminance(one), luminance(other)].sort((a, b) => b - a)
  return (high + 0.05) / (low + 0.05)
}

const variable = (name) => css.match(new RegExp(`--${name}:\\s*(#[0-9a-fA-F]{6})`))?.[1]
const rule = (selector) => css.match(new RegExp(`(?:^|\\n)${selector.replace('.', '\\.')}\\s*\\{([^}]*)\\}`))?.[1] || ''

describe('the colours of the levels', () => {
  it('sets one colour for each level in one place, and the four differ', () => {
    const colours = LEVELS.map((level) => variable(`deck-level-${level}`))
    expect(colours.every(Boolean)).toBe(true)
    expect(new Set(colours).size).toBe(4)
    expect(css.match(/--deck-level-(goal|project|task|subtask):/g)).toHaveLength(LEVELS.length)
  })

  it('gives the tag and the left line of a level the same variable', () => {
    for (const level of LEVELS) {
      const own = `var(--deck-level-${level})`
      expect(rule(`.deck-level-${level}`), `tag of ${level}`).toContain(own)
      expect(rule(`.${ROW_CLASS[level]}`), `row of ${level}`).toMatch(new RegExp(`border-left:[^;]*${own.replace(/[()]/g, '\\$&')}`))
    }
  })

  it('draws the region of the subtasks one level inside its task, with the line of the subtask level at its left', () => {
    expect(rule('.deck-subs')).toMatch(/border-left:[^;]*var\(--deck-level-subtask\)/)
    expect(rule('.deck-subs')).toMatch(/margin:\s*\d+px 0 0 \d+px/)
  })

  it('keeps the text of a filled tag at 4.5:1 and a subtask tag at 4.5:1 against the card', () => {
    for (const level of FILLED) {
      expect(ratio(variable(`deck-level-${level}-ink`), variable(`deck-level-${level}`)), level).toBeGreaterThanOrEqual(TEXT_RATIO)
    }
    expect(ratio(variable('deck-level-subtask'), CARD)).toBeGreaterThanOrEqual(TEXT_RATIO)
  })

  it('keeps the line of each level at 3:1 against the card', () => {
    for (const level of LEVELS) expect(ratio(variable(`deck-level-${level}`), CARD), level).toBeGreaterThanOrEqual(LINE_RATIO)
  })
})
