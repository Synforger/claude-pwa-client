import { describe, it, expect } from 'vitest'
import { clockOfTime, dayOfTime, doneDayOf, fullDayOfTime } from '../../../src/features/deck/doneDay.js'

describe('the day and the time a row was done', () => {
  it('are Japan\'s whatever offset the backend wrote the time in', () => {
    expect(dayOfTime('2026-12-21T12:01:00+09:00')).toBe('12-21')
    expect(dayOfTime('2026-12-20T15:30:00Z')).toBe('12-21')
    expect(clockOfTime('2026-12-20T15:30:00Z')).toBe('00:30')
    expect(fullDayOfTime('2026-12-20T15:30:00Z')).toBe('2026-12-21')
  })

  it('are empty for a time that cannot be read', () => {
    expect(dayOfTime(null)).toBe('')
    expect(clockOfTime('later')).toBe('')
  })

  it('is the day of the line that moved a row into done, else the day of its last change, in Japan\'s time', () => {
    expect(doneDayOf({ done_at: '2026-12-21T12:01:00+09:00', updated_at: '2026-12-25T09:00:00+09:00' })).toBe('2026-12-21')
    expect(doneDayOf({ done_at: '2026-12-20T15:30:00Z' })).toBe('2026-12-21')
    expect(doneDayOf({ done_at: null, updated_at: '2026-12-10T09:00:00+09:00' })).toBe('2026-12-10')
    expect(doneDayOf({})).toBe('')
  })
})
