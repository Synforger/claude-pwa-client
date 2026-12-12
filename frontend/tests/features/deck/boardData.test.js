import { describe, it, expect } from 'vitest'
import { applyOrder, dropIndex, moveBefore, orderAfterDrag, siblingIds, visibleRows, wayOf } from '../../../src/features/deck/boardData.js'
import { PERSONAL_ITEMS, row } from './sampleBoard.js'

const titlesOf = (rows) => rows.map((entry) => entry.item.title)
const none = new Map()

describe('the rows of the list', () => {
  it('puts the brothers in the hand\'s order and opens goals and projects, folding the subtasks of a task', () => {
    const rows = visibleRows(PERSONAL_ITEMS, { showClosed: false, pressed: none })
    expect(titlesOf(rows)).toEqual([
      'Ship Deck', 'Deck core', 'Tables and rules', 'Doors for the tabs', 'Maybe a map screen', 'Check the sample',
      'Deploy', 'Phone signing', 'Widget on the lock screen', 'Release notes', 'Mirror of an outside row',
      'Standing: deck tab', 'Questions to the operator', 'Spend on the extra seat?',
    ])
    expect(rows.map((entry) => entry.depth)).toEqual([0, 1, 2, 2, 2, 2, 1, 2, 2, 2, 2, 0, 1, 2])
    const tables = rows.find((entry) => entry.item.id === 5)
    expect([tables.childCount, tables.open]).toEqual([2, false])
  })

  it('opens what was pressed and closes what was pressed open, and leaves done and cancelled rows out unless asked', () => {
    const pressed = new Map([['personal:5', true], ['personal:2', false]])
    expect(titlesOf(visibleRows(PERSONAL_ITEMS, { showClosed: false, pressed }))).not.toContain('Tables and rules')
    const open = visibleRows(PERSONAL_ITEMS, { showClosed: true, pressed: new Map([['personal:5', true]]) })
    expect(titlesOf(open).slice(0, 8)).toEqual(['Ship Deck', 'Deck core', 'Write the plan', 'Tables and rules', 'Write the migration', 'Where do the books live?', 'Name of the table', 'Doors for the tabs'])
    expect(titlesOf(open)).toContain('Own calendar widget')
  })

  it('takes a row whose parent is not among the rows for a goal, and orders brothers of one place by id', () => {
    const items = [row(7, 'task', 99, 1, 'Orphan'), row(3, 'goal', null, 1, 'Second'), row(2, 'goal', null, 1, 'First')]
    expect(titlesOf(visibleRows(items, { showClosed: false, pressed: none }))).toEqual(['First', 'Second', 'Orphan'])
    expect(siblingIds(items, null)).toEqual([2, 3, 7])
    expect(siblingIds(items, 99)).toEqual([2, 3, 7])
  })

  it('gives the way from the goal down to the row above it', () => {
    const byId = new Map(PERSONAL_ITEMS.map((item) => [item.id, item]))
    expect(wayOf(byId.get(13), byId)).toEqual(['Ship Deck', 'Deck core', 'Tables and rules'])
    expect(wayOf(byId.get(1), byId)).toEqual([])
  })
})

describe('putting a row in a new place', () => {
  it('works out where a drag lands from the middles of the brothers above it', () => {
    expect([dropIndex([10, 30, 50], 5), dropIndex([10, 30, 50], 35), dropIndex([10, 30, 50], 99)]).toEqual([0, 2, 3])
  })

  it('moves a row before a brother, or to the end', () => {
    expect(moveBefore([1, 2, 3, 4], 4, 2)).toEqual([1, 4, 2, 3])
    expect(moveBefore([1, 2, 3, 4], 1, null)).toEqual([2, 3, 4, 1])
    expect(moveBefore([1, 2, 3], 1, 9)).toEqual([1, 2, 3])
  })

  it('keeps a hidden brother beside the visible one it followed, and answers null when nothing moves', () => {
    // 1 2 (hidden) 3 4: the screen shows 1 2 3 4 without 2? here 2 is hidden, so the screen shows 1 3 4
    const all = [1, 2, 3, 4]
    expect(orderAfterDrag(all, [1, 3, 4], 4, 1)).toEqual([1, 2, 4, 3])
    expect(orderAfterDrag(all, [1, 3, 4], 1, 2)).toEqual([2, 3, 4, 1])
    expect(orderAfterDrag(all, [1, 3, 4], 3, 1)).toBeNull()
    // let go where it stood among the visible brothers, with a hidden one (2) between 1 and 3: nothing moves
    expect(orderAfterDrag(all, [1, 3, 4], 1, 0)).toBeNull()
    expect(orderAfterDrag(all, [1, 3, 4], 4, 2)).toBeNull()
    expect(orderAfterDrag(all, [1, 3, 4], 3, 2)).toEqual([1, 2, 4, 3])
  })

  it('takes the places the backend answers for the children of one parent', () => {
    const next = applyOrder(PERSONAL_ITEMS, [{ ...PERSONAL_ITEMS.find((item) => item.id === 3), position: 1 }, { ...PERSONAL_ITEMS.find((item) => item.id === 2), position: 2 }])
    expect(next.find((item) => item.id === 3).position).toBe(1)
    expect(next.find((item) => item.id === 2).position).toBe(2)
    expect(next).toHaveLength(PERSONAL_ITEMS.length)
  })
})
