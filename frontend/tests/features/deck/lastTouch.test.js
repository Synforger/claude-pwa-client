// What the head of a card says about the operator's last touch: the day as month and day, the words in one line and cut at 60 letters, nothing for no words.
import { describe, it, expect } from 'vitest'
import { TOUCH_WORDS_MAX, touchDay, touchOf, touchText, touchWords } from '../../../src/features/deck/lastTouch.js'
import { rowOf } from '../../../src/features/deck/yourTurnRow.js'
import { FORM_QUESTION, OLD_FORM_QUESTION } from './sampleYourTurn.js'

const t = (key, params = {}) => `${key}${Object.keys(params).length ? JSON.stringify(params) : ''}`

describe('the last touch', () => {
  it('reads the month and the day of the time of the line, and nothing from a text that is not a time', () => {
    expect(touchDay('2026-12-07T21:30:00+09:00')).toBe('12/7')
    expect(touchDay('2026-01-31T00:00:00+09:00')).toBe('1/31')
    expect(['', null, undefined, 'yesterday', 12].map(touchDay)).toEqual(['', '', '', '', ''])
  })

  it('keeps the words to one line and cuts them at 60 letters with a mark, counting a letter of Japanese as one', () => {
    expect(TOUCH_WORDS_MAX).toBe(60)
    expect(touchWords('  yes,\n  go ahead  ')).toBe('yes, go ahead')
    expect(touchWords('あ'.repeat(60))).toBe('あ'.repeat(60))
    expect(touchWords('あ'.repeat(61))).toBe(`${'あ'.repeat(60)}…`)
    expect(touchWords(null)).toBe('')
  })

  it('is a day and words, or nothing when the operator said nothing', () => {
    expect(touchOf({ at: '2026-12-07T21:30:00+09:00', words: 'yes' })).toEqual({ day: '12/7', words: 'yes' })
    expect([touchOf(null), touchOf(undefined), touchOf({ at: '2026-12-07T21:30:00+09:00', words: '  ' })]).toEqual([null, null, null])
    expect(touchText(touchOf({ at: '2026-12-07T21:30:00+09:00', words: 'yes' }), t)).toBe('deck.turn_touch{"day":"12/7","words":"yes"}')
    expect(touchText(null, t)).toBe('deck.turn_touch_none')
  })

  it('is read into the row with the three sentences of the form, and a question of the old form has none', () => {
    const row = rowOf(FORM_QUESTION, '2026-12-13')
    expect([row.hasForm, row.touch.day, row.outcomes.length, row.sinceLast.startsWith('You said yes')]).toEqual([true, '12/7', 2, true])
    const old = rowOf(OLD_FORM_QUESTION, '2026-12-13')
    expect([old.hasForm, old.touch, old.outcomes, old.sinceLast]).toEqual([false, null, [], ''])
  })
})
