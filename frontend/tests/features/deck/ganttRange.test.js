import { describe, it, expect } from 'vitest'
import { DEFAULT_WIDTH, WIDTH_NAMES, isTick, rangeOf } from '../../../src/features/deck/ganttRange.js'
import { TODAY } from './sampleBoard.js'

describe('the days of each width', () => {
  it('are five, from a week to a year, with three months the one the gantt opens on', () => {
    expect(WIDTH_NAMES).toEqual(['week', 'month', 'quarter', 'half', 'year'])
    expect(DEFAULT_WIDTH).toBe('quarter')
  })

  it.each([
    ['week', 7, '2026-12-11', '2026-12-17', 'day'],
    ['month', 31, '2026-12-09', '2027-01-08', 'week'],
    ['quarter', 91, '2026-12-05', '2027-03-05', 'week'],
    ['half', 182, '2026-11-28', '2027-05-28', 'month'],
    ['year', 365, '2026-11-14', '2027-11-13', 'month'],
  ])('of a %s hold %i days, open on %s, end on %s and carry a date over each %s', (width, count, start, end, tick) => {
    const range = rangeOf(TODAY, width)
    expect(range).toMatchObject({ width, start, end, tick })
    expect(range.days).toHaveLength(count)
    expect(range.days[range.todayAt]).toBe(TODAY)
  })

  it('open on three months when no width is given', () => {
    expect(rangeOf(TODAY).width).toBe('quarter')
  })
})

describe('the days that carry a date', () => {
  it('are every day, each Monday or each first of a month by the width', () => {
    expect(['2026-12-11', '2026-12-12'].map((day) => isTick(day, 'day'))).toEqual([true, true])
    expect(['2026-12-07', '2026-12-08'].map((day) => isTick(day, 'week'))).toEqual([true, false])
    expect(['2027-01-01', '2027-01-02'].map((day) => isTick(day, 'month'))).toEqual([true, false])
  })
})
