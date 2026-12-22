import { describe, it, expect } from 'vitest'
import { ganttLinks } from '../../../src/features/deck/ganttLinks.js'
import { rangeOf } from '../../../src/features/deck/ganttRange.js'
import { ganttLines } from '../../../src/features/deck/ganttLines.js'
import { buildTable } from '../../../src/features/deck/table/tableRows.js'
import { TODAY, row } from './sampleBoard.js'

const range = rangeOf(TODAY, 'quarter')
const ITEMS = [
  row(1, 'project', null, 1, 'P'),
  row(2, 'task', 1, 1, 'first', { start_planned: '2026-12-08', due: '2026-12-14' }),
  row(3, 'task', 1, 2, 'then', { start_planned: '2026-12-15', due: '2026-12-20' }),
  row(4, 'subtask', 3, 1, 'inside', { start_planned: '2026-12-16', due: '2026-12-17' }),
]
const dependsOn = (id, itemId, otherId, extra = {}) => ({ id, kind: 'depends', item_id: itemId, other_id: otherId, external_db: null, ...extra })

const FLAGS = { closedMode: 'hide', showCancelled: false, showProvisional: false, showRequests: true }

/** The lines of dependence of the gantt of the tasks of one book, by the hand's order (`groups` put the headings in, which count as lines). */
function linesOf(links, { items = ITEMS, groups = [] } = {}) {
  const books = [{ name: 'personal', items, links }]
  const table = buildTable({ books, rootId: null, rowKind: 'task', groups, sort: [{ column: 'hand', direction: 'asc' }], columns: null, scope: null, flags: FLAGS, labelSplit: true, today: TODAY })
  return ganttLinks(books, ganttLines([{ machine: null, table }], { range, pressed: new Map(), openLevels: { goal: true, project: true, task: false }, showCancelled: false, showRequests: true, named: false }))
}

describe('the line of a dependence', () => {
  it('runs from the end of the row that comes first to the start of the row that waits, with the places of the rows among the lines and of the days', () => {
    // lines: first (0), then (1), the request `inside` under it (2)
    expect(linesOf([dependsOn(1, 3, 2)])).toEqual([{ key: 'personal:1', fromAt: 0, toAt: 1, fromDay: 9, toDay: 10, broken: false }])
  })

  it('counts a heading as a line, so a row is found at its place when the rows stand under headings', () => {
    // the heading "no label" (0), first (1), then (2), inside (3)
    expect(linesOf([dependsOn(1, 3, 2)], { groups: ['label'] })).toMatchObject([{ fromAt: 1, toAt: 2 }])
  })

  it('draws one line for a row that stands in two places, from the first of its lines', () => {
    // lines: the PJ (0), the label a (1), first (2), the label b (3), first again (4), then no label (5), then (6), inside (7): the line leaves the first of them
    const labelled = ITEMS.map((item) => (item.id === 2 ? { ...item, labels: ['a', 'b'] } : item))
    const links = linesOf([dependsOn(1, 3, 2)], { items: labelled, groups: ['project'] })
    expect(links).toHaveLength(1)
    expect(links[0].fromAt).toBe(2)
  })

  it('is broken when the row that waits starts before the first is done', () => {
    const early = ITEMS.map((item) => (item.id === 3 ? { ...item, start_planned: '2026-12-13' } : item))
    expect(linesOf([dependsOn(1, 3, 2)], { items: early })[0].broken).toBe(true)
  })

  it('is not broken when the row that waits starts on the day the first ends', () => {
    const same = ITEMS.map((item) => (item.id === 3 ? { ...item, start_planned: '2026-12-14' } : item))
    expect(linesOf([dependsOn(1, 3, 2)], { items: same })[0].broken).toBe(false)
  })

  it('is broken when the first ends after the deadline of the row that waits', () => {
    const tight = ITEMS.map((item) => (item.id === 3 ? { ...item, deadline: '2026-12-12' } : item))
    expect(linesOf([dependsOn(1, 3, 2)], { items: tight })[0].broken).toBe(true)
  })

  it('goes up when the row that comes first stands below the one that waits', () => {
    const [line] = linesOf([dependsOn(1, 2, 3)])
    expect(line).toMatchObject({ fromAt: 1, toAt: 0 })
  })

  it('reaches a request, which stands as a line under its task', () => {
    expect(linesOf([dependsOn(1, 4, 2)])).toMatchObject([{ fromAt: 0, toAt: 2 }])
  })

  it('is none for a link that is not a dependence, for a book outside the book, and for a row with no place among the days shown', () => {
    expect(linesOf([{ id: 1, kind: 'related', item_id: 3, other_id: 2 }, dependsOn(2, 3, null, { external_db: 'company' })])).toEqual([])
    const far = ITEMS.map((item) => (item.id === 2 ? { ...item, start_planned: '2025-01-01', due: '2025-01-05' } : item))
    expect(linesOf([dependsOn(1, 3, 2)], { items: far })).toEqual([])
  })

  it('is not broken by days the rows have not set: a row that waits with no start day starts the day it was made, which is not a plan', () => {
    const unplanned = ITEMS.map((item) => (item.id === 3 ? { ...item, start_planned: null } : item))
    expect(linesOf([dependsOn(1, 3, 2)], { items: unplanned })[0].broken).toBe(false)
    // the row that comes first has no day of its end either: it ends where it starts
    const noEnd = ITEMS.map((item) => (item.id === 2 ? { ...item, due: null } : item.id === 3 ? { ...item, start_planned: '2026-12-08' } : item))
    expect(linesOf([dependsOn(1, 3, 2)], { items: noEnd })[0].broken).toBe(false)
  })

  it('is broken all the same when the row that comes first ends past the deadline of the row that waits, whatever its start', () => {
    const late = ITEMS.map((item) => (item.id === 3 ? { ...item, start_planned: null, deadline: '2026-12-12' } : item))
    expect(linesOf([dependsOn(1, 3, 2)], { items: late })[0].broken).toBe(true)
  })
})
