import { describe, it, expect } from 'vitest'
import { dayText, figuresText, hoursText, usdText } from '../../../src/features/deck/listFormat.js'

describe('how the list writes a day and a sum', () => {
  it('drops the year of a day in the year of today and keeps it for another year', () => {
    expect(dayText('2026-12-03', '2026-12-13')).toBe('12/3')
    expect(dayText('2027-01-05', '2026-12-13')).toBe('2027/1/5')
    expect(dayText('2026-12-03', null)).toBe('2026/12/3')
    expect(dayText(null, '2026-12-13')).toBe('')
  })

  it('writes dollars and hours with the cents that are there, the hours after the dollars only when there are any', () => {
    expect([usdText(12), usdText(12.5), usdText(0.1 + 0.2), hoursText(6), hoursText(1.5)]).toEqual(['$12', '$12.5', '$0.3', '6h', '1.5h'])
    expect([figuresText({ usd: 12, hours: 6 }), figuresText({ usd: 9, hours: 0 })]).toEqual(['$12 · 6h', '$9'])
  })
})
