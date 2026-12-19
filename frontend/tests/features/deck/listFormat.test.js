import { describe, it, expect } from 'vitest'
import { dayText, figuresText, hoursText, pctText } from '../../../src/features/deck/listFormat.js'

describe('how the list writes a day and a sum', () => {
  it('drops the year of a day in the year of today and keeps it for another year', () => {
    expect(dayText('2026-12-03', '2026-12-13')).toBe('12/3')
    expect(dayText('2027-01-05', '2026-12-13')).toBe('2027/1/5')
    expect(dayText('2026-12-03', null)).toBe('2026/12/3')
    expect(dayText(null, '2026-12-13')).toBe('')
  })

  it('writes a % with two decimals and hours as they are, the hours after the % only when there are any', () => {
    expect([pctText(12), pctText(0.3), pctText(0.1 + 0.2), hoursText(6), hoursText(1.5)]).toEqual(['12.00%', '0.30%', '0.30%', '6h', '1.5h'])
    expect([figuresText({ pct: 12, hours: 6 }), figuresText({ pct: 0.09, hours: 0 })]).toEqual(['12.00% · 6h', '0.09%'])
  })
})
