// The "Display ▾" face of "your turn" opens where the button is, under the band and over the rows, as the task seat's does. The face carries `order: 9` (Display.css) to stand under the lines of a task bar; the body of "your turn" is a
// column of the same kind, in which an order of 9 is the end of the column, so the face opened below every row. jsdom has no layout, so this reads the two rules: the column of "your turn" must set the face's order back.
import { readFileSync } from 'node:fs'
import { describe, it, expect } from 'vitest'

const css = (name) => readFileSync(new URL(`../../../src/features/deck/${name}`, import.meta.url), 'utf8')
const escaped = (text) => text.replace(/[.*+?^${}()|[\]\\>]/g, '\\$&')
const ruleOf = (text, selector) => text.match(new RegExp(`(?:^|\\n)${escaped(selector)}\\s*\\{[^}]*\\}`))?.[0]

describe('the face of "Display ▾" in your turn', () => {
  it('has an order after the lines of a task bar in the bar, and none in the column of your turn, where it would be last', () => {
    expect(ruleOf(css('Display.css'), '.deck-display-face')).toMatch(/order: 9/)
    expect(ruleOf(css('YourTurn.css'), '.deck-turn-body')).toMatch(/flex-direction: column/)
    expect(ruleOf(css('YourTurn.css'), '.deck-turn-body > .deck-display-face')).toMatch(/order: 0/)
  })
})
