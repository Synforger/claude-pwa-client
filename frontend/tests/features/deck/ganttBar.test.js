import { describe, it, expect } from 'vitest'
import { coverOf, isUndated, placeBar, spanOf } from '../../../src/features/deck/ganttBar.js'
import { rangeOf } from '../../../src/features/deck/ganttRange.js'
import { TODAY, row } from './sampleBoard.js'

const item = (extra) => row(1, 'task', null, 1, 't', { created_at: '2026-12-10T09:00:00+09:00', ...extra })
const range = rangeOf(TODAY, 'quarter')
const placed = (extra) => placeBar(spanOf(item(extra)), range)

describe('the days of a bar', () => {
  it('start on the day the task started, else the day it was planned to start', () => {
    expect(spanOf(item({ start_actual: '2026-12-11', start_planned: '2026-12-09', due: '2026-12-20' })).start).toBe('2026-12-11')
    expect(spanOf(item({ start_planned: '2026-12-09', due: '2026-12-20' })).start).toBe('2026-12-09')
  })

  it('end on the due day, else the deadline', () => {
    expect(spanOf(item({ start_planned: '2026-12-09', due: '2026-12-20', deadline: '2026-12-25' })).end).toBe('2026-12-20')
    expect(spanOf(item({ start_planned: '2026-12-09', deadline: '2026-12-25' })).end).toBe('2026-12-25')
  })

  it('are a bar of the one day, a dot, when the start and the end are the same day', () => {
    expect(spanOf(item({ start_planned: '2026-12-10', due: '2026-12-10' }))).toMatchObject({ shape: 'bar', start: '2026-12-10', end: '2026-12-10', isPoint: true, deadline: null })
  })

  it('begin on the earlier of the two when the end comes before the start', () => {
    expect(spanOf(item({ start_planned: '2026-12-20', due: '2026-12-15' }))).toMatchObject({ shape: 'bar', start: '2026-12-15', end: '2026-12-20' })
  })

  it('are none for a row put away or cancelled', () => {
    expect(spanOf(item({ state: 'someday', start_planned: '2026-12-09' }))).toBeNull()
    expect(spanOf(item({ state: 'cancelled', due: '2026-12-20' }))).toBeNull()
    expect(spanOf(item({ state: 'cancelled', due: '2026-12-20' }), { showCancelled: true })).toMatchObject({ shape: 'diamond' })
    expect(spanOf(item({ state: 'someday', due: '2026-12-20' }), { showCancelled: true })).toBeNull()
  })

  it('is the same for a done row whether or not cancelled rows are asked for: only a cancelled row follows that choice', () => {
    expect(spanOf(item({ state: 'done', due: '2026-12-20' }))).toMatchObject({ shape: 'diamond' })
    expect(spanOf(item({ state: 'done', due: '2026-12-20' }), { showCancelled: true })).toMatchObject({ shape: 'diamond' })
  })
})

describe('a row that has one end only', () => {
  it('with a due day and no start is a diamond on that day, and the day it was made is not drawn', () => {
    expect(spanOf(item({ due: '2026-12-20' }))).toMatchObject({ shape: 'diamond', start: '2026-12-20', end: '2026-12-20', isPoint: false, hasStartDay: false, hasEndDay: true, endIsDue: true })
  })

  it('with a deadline and no due day nor start is a diamond on the deadline, and says it is the deadline', () => {
    expect(spanOf(item({ deadline: '2026-12-25' }))).toMatchObject({ shape: 'diamond', end: '2026-12-25', endIsDue: false, deadline: '2026-12-25' })
  })

  it('with a start and no end is an open bar that names its start only, from the day it started or the day it is planned to start', () => {
    expect(spanOf(item({ start_actual: '2026-12-11', start_planned: '2026-12-09' }))).toMatchObject({ shape: 'open', start: '2026-12-11', end: '2026-12-11', hasStartDay: true, hasEndDay: false })
    expect(spanOf(item({ start_planned: '2026-12-09' }))).toMatchObject({ shape: 'open', start: '2026-12-09' })
  })

  it('with neither day has no span, and is undated unless it is put away or cancelled (which has no bar at all)', () => {
    expect(spanOf(item({}))).toBeNull()
    expect(isUndated(item({}))).toBe(true)
    expect(isUndated(item({ due: '2026-12-20' }))).toBe(false)
    expect(isUndated(item({ state: 'someday' }))).toBe(false)
    expect(isUndated(item({ state: 'cancelled' }))).toBe(false)
    expect(isUndated(item({ state: 'cancelled' }), { showCancelled: true })).toBe(true)
  })
})

describe('the span that sums up the rows under a goal or a project', () => {
  const span = (start, end) => ({ shape: 'bar', start, end, isPoint: start === end, deadline: null })

  it('runs from the earliest start to the latest end, whatever order they come in', () => {
    expect(coverOf([span('2026-12-09', '2026-12-10'), span('2026-12-08', '2026-12-14'), span('2026-12-15', '2026-12-20')])).toMatchObject({ start: '2026-12-08', end: '2026-12-20' })
  })

  it('leaves out a row with no bar, has none when no row has one, and keeps the deadline it is given', () => {
    expect(coverOf([null, span('2026-12-09', '2026-12-10')], '2026-12-31')).toMatchObject({ start: '2026-12-09', end: '2026-12-10', deadline: '2026-12-31' })
    expect(coverOf([null])).toBeNull()
    expect(coverOf([])).toBeNull()
  })
})

describe('the place of a bar among the days', () => {
  it('is the places of its first and last day inside the range', () => {
    expect(placed({ start_planned: '2026-12-08', due: '2026-12-14' })).toMatchObject({ edge: null, from: 3, to: 9, cutBefore: false, cutAfter: false })
  })

  it('is cut at the edge with an arrow where it goes on past the range', () => {
    expect(placed({ start_planned: '2026-11-20', due: '2026-12-14' })).toMatchObject({ from: 0, to: 9, cutBefore: true, cutAfter: false })
    expect(placed({ start_planned: '2026-12-14', due: '2027-06-20' })).toMatchObject({ from: 9, to: 90, cutBefore: false, cutAfter: true })
  })

  it('is at an edge, whole, when it lies wholly before or after the range', () => {
    expect(placed({ start_planned: '2026-11-01', due: '2026-12-04' }).edge).toBe('before')
    expect(placed({ start_planned: '2027-03-07', due: '2027-04-01' }).edge).toBe('after')
  })

  it('puts the deadline on the day it falls on: inside the bar when it is on or before the due day, to the right of the bar when it is after', () => {
    const onDue = placed({ start_planned: '2026-12-08', due: '2026-12-14', deadline: '2026-12-14' })
    expect([onDue.to, onDue.deadlineAt]).toEqual([9, 9])
    const after = placed({ start_planned: '2026-12-08', due: '2026-12-14', deadline: '2026-12-18' })
    expect([after.to, after.deadlineAt]).toEqual([9, 13])
    const before = placed({ start_planned: '2026-12-08', due: '2026-12-14', deadline: '2026-12-11' })
    expect([before.to, before.deadlineAt]).toEqual([9, 6])
  })

  it('gives the place of the deadline only when it falls inside the range', () => {
    expect(placed({ due: '2026-12-14', deadline: '2026-12-16' }).deadlineAt).toBe(11)
    expect(placed({ due: '2026-12-14', deadline: '2027-09-01' }).deadlineAt).toBeNull()
    expect(placed({ due: '2026-12-14' }).deadlineAt).toBeNull()
  })
})

describe('the place of a diamond and of an open bar', () => {
  it('puts a diamond on the one column of its day', () => {
    expect(placed({ due: '2026-12-20' })).toMatchObject({ edge: null, from: 15, to: 15, cutBefore: false, cutAfter: false })
  })

  it('draws an open bar from its start to today, and from its start alone for the least width when that is after today', () => {
    expect(placed({ start_planned: '2026-12-08' })).toMatchObject({ edge: null, from: 3, to: 7 })
    // a day is 8 px wide on the three months and the least bar is 28 px: 4 days
    expect(placed({ start_planned: '2026-12-20' })).toMatchObject({ from: 15, to: 18 })
    expect(placed({ start_planned: '2026-12-12' })).toMatchObject({ from: 7, to: 10 })
  })

  it('cuts an open bar that started before the range at the edge, and puts one that starts after the range at the right edge as an arrow', () => {
    expect(placed({ start_planned: '2026-11-01' })).toMatchObject({ edge: null, from: 0, to: 7, cutBefore: true })
    expect(placed({ start_planned: '2027-06-01' }).edge).toBe('after')
  })

  it('puts the tag to the right of a shape in the left half of the days and to the left of one in the right half', () => {
    expect(placed({ due: '2026-12-20' }).tagSide).toBe('after')
    expect(placed({ due: '2027-02-10' }).tagSide).toBe('before')
    expect(placed({ start_planned: '2026-12-08' }).tagSide).toBe('after')
  })
})
