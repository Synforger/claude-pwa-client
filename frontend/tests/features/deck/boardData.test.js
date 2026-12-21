import { describe, it, expect } from 'vitest'
import { applyOrder, childrenByParent, dropIndex, foldKey, isOpen, moveBefore, orderAfterDrag, siblingIds, wayOf } from '../../../src/features/deck/boardData.js'
import { PERSONAL_ITEMS, row } from './sampleBoard.js'
import { PERSONAL_BOOK_ITEMS, PROVISIONAL_GOAL, REAL_GOAL, STANDING_GOAL } from './sampleRealBoard.js'

const none = new Map()

describe('the rows of a book', () => {
  it('orders the brothers of one place by their position, then by id, and a row whose parent is not among the rows stands with the goals', () => {
    const items = [row(7, 'task', 99, 1, 'Orphan'), row(3, 'goal', null, 1, 'Second'), row(2, 'goal', null, 1, 'First')]
    expect(siblingIds(items, null)).toEqual([2, 3, 7])
    expect(siblingIds(items, 99)).toEqual([2, 3, 7])
  })

  it('folds the rows of a task until it is pressed, and opens a goal and a project until they are', () => {
    const [goal, project, task] = [row(1, 'goal', null, 1, 'G'), row(2, 'project', 1, 1, 'P'), row(3, 'task', 2, 1, 'T')]
    expect([goal, project, task].map((item) => isOpen(item, none))).toEqual([true, true, false])
    expect(isOpen(task, new Map([[foldKey(task), true]]))).toBe(true)
    expect(isOpen(project, new Map([[foldKey(project), false]]))).toBe(false)
    expect(foldKey(task)).toBe('personal:3')
  })

  it('opens a row by what `openLevels` says of its level (a standing goal is a goal like the others), and a pressed fold comes first', () => {
    const [goal, standing, project, task, subtask] = [row(1, 'goal', null, 1, 'G'), row(2, 'goal', null, 2, 'S', { permanent_key: 'daily' }), row(3, 'project', 1, 1, 'P'), row(4, 'task', 3, 1, 'T'), row(5, 'subtask', 4, 1, 'U')]
    const all = [goal, standing, project, task, subtask]
    expect(all.map((item) => isOpen(item, none))).toEqual([true, true, true, false, false])
    expect(all.map((item) => isOpen(item, none, { goal: false, project: false, task: true }))).toEqual([false, false, false, true, false])
    expect(isOpen(standing, none, { goal: false, project: true, task: false })).toBe(false)
    expect(isOpen(project, new Map([[foldKey(project), true]]), { goal: false, project: false, task: false })).toBe(true)
  })

  it('gives the way from the goal down to the row above it', () => {
    const byId = new Map(PERSONAL_ITEMS.map((item) => [item.id, item]))
    expect(wayOf(byId.get(13), byId)).toEqual(['Ship Deck', 'Deck core', 'Tables and rules'])
    expect(wayOf(byId.get(1), byId)).toEqual([])
  })
})

describe('a project under a milestone', () => {
  const items = [
    { id: 1, level: 'goal', parent_id: null, position: 1 },
    { id: 2, level: 'milestone', parent_id: null, position: 2 },
    { id: 3, level: 'project', parent_id: 2, position: 1 },
    { id: 4, level: 'project', parent_id: 2, position: 2 },
  ]

  it('stands with the goals of the tree (a milestone holds no row of it), and its brothers are the projects under the milestone', () => {
    expect(childrenByParent(items).get(null).map((item) => item.id)).toEqual([1, 3, 2, 4])
    expect(childrenByParent(items).has(2)).toBe(false)
    expect(siblingIds(items, 2)).toEqual([3, 4])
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

describe('the standing goal of a book in the hand\'s order', () => {
  const goals = PERSONAL_BOOK_ITEMS.filter((item) => item.level === 'goal')

  it('stands after the other goals whatever its place in the hand, as the backend puts it last', () => {
    expect(goals.find((item) => item.permanent_key).position).toBe(1)
    expect(siblingIds(PERSONAL_BOOK_ITEMS, null).map((id) => goals.find((item) => item.id === id).title)).toEqual([REAL_GOAL, PROVISIONAL_GOAL, STANDING_GOAL])
  })
})
