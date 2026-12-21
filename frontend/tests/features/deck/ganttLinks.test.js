import { describe, it, expect } from 'vitest'
import { foldKey } from '../../../src/features/deck/boardData.js'
import { ganttLinks } from '../../../src/features/deck/ganttLinks.js'
import { rangeOf } from '../../../src/features/deck/ganttRange.js'
import { ganttRows } from '../../../src/features/deck/ganttRows.js'
import { TODAY, row } from './sampleBoard.js'

const range = rangeOf(TODAY, 'quarter')
const ITEMS = [
  row(1, 'project', null, 1, 'P'),
  row(2, 'task', 1, 1, 'first', { start_planned: '2026-12-08', due: '2026-12-14' }),
  row(3, 'task', 1, 2, 'then', { start_planned: '2026-12-15', due: '2026-12-20' }),
  row(4, 'subtask', 3, 1, 'inside', { start_planned: '2026-12-16', due: '2026-12-17' }),
]
const dependsOn = (id, itemId, otherId, extra = {}) => ({ id, kind: 'depends', item_id: itemId, other_id: otherId, external_db: null, ...extra })

function linesOf(links, { items = ITEMS, pressed = new Map() } = {}) {
  const books = [{ name: 'personal', items, links }]
  return ganttLinks(books, ganttRows(books, { scope: null, showDone: false, showCancelled: false, pressed }, range))
}

describe('the line of a dependence', () => {
  it('carries the box each of its rows stands in, so that the gaps between boxes are part of its height', () => {
    const items = [row(1, 'goal', null, 1, 'G1'), row(2, 'task', 1, 1, 'first', { start_planned: '2026-12-08', due: '2026-12-14' }),
      row(3, 'goal', null, 2, 'G2'), row(4, 'task', 3, 1, 'then', { start_planned: '2026-12-15', due: '2026-12-20' })]
    expect(linesOf([dependsOn(1, 4, 2)], { items })[0]).toMatchObject({ fromAt: 1, toAt: 3, fromGroup: 0, toGroup: 1 })
  })

  it('runs from the end of the row that comes first to the start of the row that waits, with the places of the rows and of the days', () => {
    // rows: P (0), first (1), then (2), the line of the subtasks of `then` (3)
    expect(linesOf([dependsOn(1, 3, 2)])).toEqual([{ key: 'personal:1', fromAt: 1, toAt: 2, fromGroup: 0, toGroup: 0, fromDay: 9, toDay: 10, broken: false }])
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
    expect(line).toMatchObject({ fromAt: 2, toAt: 1 })
  })

  it('reaches a subtask once the fold of its task is pressed open, and has no line while it is folded', () => {
    expect(linesOf([dependsOn(1, 4, 2)])).toEqual([])
    const open = linesOf([dependsOn(1, 4, 2)], { pressed: new Map([[foldKey(ITEMS[2]), true]]) })
    expect(open).toMatchObject([{ fromAt: 1, toAt: 4 }])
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
