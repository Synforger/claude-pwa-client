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

  it('is told of a done row only', () => {
    expect(doneDayOf({ state: 'done', done_at: '2026-12-21T12:01:00+09:00' })).toBe('12-21')
    expect(doneDayOf({ state: 'doing', done_at: '2026-12-21T12:01:00+09:00' })).toBe('')
  })
})
