import { describe, it, expect } from 'vitest'
import { ganttGroups, placeBar, rangeOf, spanOf } from '../../../src/features/deck/ganttData.js'
import { taskEntries } from '../../../src/features/deck/taskEntries.js'
import { PERSONAL_ITEMS, TODAY, row } from './sampleBoard.js'

const item = (extra) => row(1, 'task', null, 1, 't', { created_at: '2026-12-10T09:00:00+09:00', ...extra })
const range = rangeOf(TODAY)
const placed = (extra) => placeBar(spanOf(item(extra)), range)

describe('the days the chart shows', () => {
  it('run from seven days before today to thirty-five after it', () => {
    expect(range).toMatchObject({ start: '2026-12-05', end: '2027-01-16', todayAt: 7 })
    expect(range.days).toHaveLength(43)
    expect(range.days[range.todayAt]).toBe(TODAY)
  })
})

describe('the days of a bar', () => {
  it('start on the day the task started, else the day it was planned to start, else the day it was made', () => {
    expect(spanOf(item({ start_actual: '2026-12-11', start_planned: '2026-12-09', due: '2026-12-20' })).start).toBe('2026-12-11')
    expect(spanOf(item({ start_planned: '2026-12-09', due: '2026-12-20' })).start).toBe('2026-12-09')
    expect(spanOf(item({ due: '2026-12-20' })).start).toBe('2026-12-10')
  })

  it('end on the due day, else the deadline', () => {
    expect(spanOf(item({ due: '2026-12-20', deadline: '2026-12-25' })).end).toBe('2026-12-20')
    expect(spanOf(item({ deadline: '2026-12-25' })).end).toBe('2026-12-25')
  })

  it('are the one day it starts on, a point, with neither day', () => {
    expect(spanOf(item({}))).toMatchObject({ start: '2026-12-10', end: '2026-12-10', isPoint: true, deadline: null })
  })

  it('begin on the earlier of the two when the end comes before the start', () => {
    expect(spanOf(item({ start_planned: '2026-12-20', due: '2026-12-15' }))).toMatchObject({ start: '2026-12-15', end: '2026-12-20' })
  })
})

describe('the place of a bar among the days', () => {
  it('is the places of its first and last day inside the range', () => {
    expect(placed({ start_planned: '2026-12-08', due: '2026-12-14' })).toMatchObject({ edge: null, from: 3, to: 9, cutBefore: false, cutAfter: false })
  })

  it('is cut at the edge with an arrow where it goes on past the range', () => {
    expect(placed({ start_planned: '2026-11-20', due: '2026-12-14' })).toMatchObject({ from: 0, to: 9, cutBefore: true, cutAfter: false })
    expect(placed({ start_planned: '2026-12-14', due: '2027-02-20' })).toMatchObject({ from: 9, to: 42, cutBefore: false, cutAfter: true })
  })

  it('is at an edge, whole, when it lies wholly before or after the range', () => {
    expect(placed({ start_planned: '2026-11-01', due: '2026-12-04' }).edge).toBe('before')
    expect(placed({ start_planned: '2027-01-17', due: '2027-02-01' }).edge).toBe('after')
  })

  it('gives the place of the deadline only when it falls inside the range', () => {
    expect(placed({ due: '2026-12-14', deadline: '2026-12-16' }).deadlineAt).toBe(11)
    expect(placed({ due: '2026-12-14', deadline: '2027-03-01' }).deadlineAt).toBeNull()
    expect(placed({ due: '2026-12-14' }).deadlineAt).toBeNull()
  })
})

describe('the groups of bars', () => {
  const { groups } = ganttGroups(taskEntries([{ name: 'personal', items: PERSONAL_ITEMS, links: [], health_advice: {} }], null), TODAY)
  const rowsOf = (title) => groups.find((group) => group.project.title === title).rows.map((entry) => entry.item.title)

  it('are a project each with its tasks, one row each, in the order of the list', () => {
    expect(groups.map((group) => group.project.title)).toEqual(['Deck core', 'Deploy'])
    expect(rowsOf('Deck core')).toEqual(['Write the plan', 'Tables and rules', 'Doors for the tabs', 'Maybe a map screen', 'Check the sample'])
  })

  it('leave out a task put away or cancelled', () => {
    expect(rowsOf('Deploy')).toEqual(['Phone signing', 'Release notes', 'Mirror of an outside row'])
  })

  it('leave out a done task whose bar lies outside the range and keep an open one with its arrow at the edge', () => {
    const old = [row(1, 'project', null, 1, 'P'), row(2, 'task', 1, 1, 'old done', { state: 'done', due: '2026-10-01', created_at: '2026-09-20T09:00:00+09:00' }),
      row(3, 'task', 1, 2, 'old open', { due: '2026-10-01', created_at: '2026-09-20T09:00:00+09:00' })]
    const { groups: found } = ganttGroups(taskEntries([{ name: 'personal', items: old, links: [], health_advice: {} }], null), TODAY)
    expect(found[0].rows.map((entry) => [entry.item.title, entry.bar.edge])).toEqual([['old open', 'before']])
  })

  it('leave out a standing row, a task with a `permanent_key`', () => {
    const items = [row(1, 'project', null, 1, 'P'), row(2, 'task', 1, 1, 'standing', { state: 'doing', permanent_key: 'waiting_for_a_decision' }), row(3, 'task', 1, 2, 'ordinary', { due: '2026-12-14' })]
    const { groups: found } = ganttGroups(taskEntries([{ name: 'personal', items, links: [], health_advice: {} }], null), TODAY)
    expect(found[0].rows.map((entry) => entry.item.title)).toEqual(['ordinary'])
  })

  it('put a task with no project in a group of its own', () => {
    const { groups: found } = ganttGroups(taskEntries([{ name: 'personal', items: [row(1, 'task', null, 1, 'loose', { due: '2026-12-14' })], links: [], health_advice: {} }], null), TODAY)
    expect(found).toHaveLength(1)
    expect(found[0].project).toBeNull()
  })
})
