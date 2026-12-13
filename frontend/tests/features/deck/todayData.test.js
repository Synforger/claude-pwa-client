import { describe, it, expect } from 'vitest'
import { addDays } from '../../../src/features/deck/todayData.js'

describe('the days counted by the calendar', () => {
  it('counts the day by the calendar, across a month and a year and in a short month', () => {
    expect([addDays('2026-12-30', 3), addDays('2026-02-27', 2), addDays('2026-12-13', -13)]).toEqual(['2027-01-02', '2026-03-01', '2026-11-30'])
  })
})
