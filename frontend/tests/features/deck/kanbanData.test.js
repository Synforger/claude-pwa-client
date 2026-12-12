import { describe, it, expect } from 'vitest'
import { columnOf, kanbanColumns } from '../../../src/features/deck/kanbanData.js'
import { taskEntries } from '../../../src/features/deck/taskEntries.js'
import { parseTierId } from '../../../src/features/deck/tierId.js'
import { PERSONAL_ITEMS, TIER_CLIENT, TODAY, row } from './sampleBoard.js'

const book = (items) => [{ name: 'personal', items, links: [], health_advice: {} }]
const titlesOf = (columns, state) => columns.find((column) => column.state === state).cards.map((card) => card.item.title)
const columnsOf = (items, scope = null) => kanbanColumns(taskEntries(book(items), scope), TODAY)

describe('the column of a task', () => {
  const task = (state, extra = {}) => row(1, 'task', null, 1, 't', { state, ...extra })

  it('is its state for a task not started, in progress or waiting, and "not started" for a provisional one', () => {
    for (const state of ['todo', 'doing', 'waiting']) expect(columnOf(task(state), TODAY)).toBe(state)
    expect(columnOf(task('provisional'), TODAY)).toBe('todo')
  })

  it('is none for a task put away or cancelled', () => {
    expect(columnOf(task('someday'), TODAY)).toBeNull()
    expect(columnOf(task('cancelled'), TODAY)).toBeNull()
  })

  it('is "done" for seven days after the day the row last changed, and none after that', () => {
    expect(columnOf(task('done', { updated_at: '2026-12-12T08:00:00+09:00' }), TODAY)).toBe('done')
    expect(columnOf(task('done', { updated_at: '2026-12-05T23:59:00+09:00' }), TODAY)).toBe('done')
    expect(columnOf(task('done', { updated_at: '2026-12-04T23:59:00+09:00' }), TODAY)).toBeNull()
  })
})

describe('the cards of the sample', () => {
  const columns = columnsOf(PERSONAL_ITEMS)

  it('are the tasks only, four columns in the order not started, in progress, waiting, done', () => {
    expect(columns.map((column) => column.state)).toEqual(['todo', 'doing', 'waiting', 'done'])
    expect(titlesOf(columns, 'doing')).toEqual([])
    expect(titlesOf(columns, 'waiting')).toEqual(['Phone signing'])
    expect(titlesOf(columns, 'done')).toEqual(['Write the plan'])
  })

  it('stand in each column in the order the list draws them, the provisional one among the not started', () => {
    expect(titlesOf(columns, 'todo')).toEqual(['Tables and rules', 'Doors for the tabs', 'Maybe a map screen', 'Check the sample', 'Release notes', 'Mirror of an outside row'])
    expect(columns[0].cards.find((card) => card.item.title === 'Maybe a map screen').isProvisional).toBe(true)
  })

  it('carry the project the task stands in, its subtasks put together and the operator\'s questions among them', () => {
    const card = columns[0].cards[0]
    expect(card.project.title).toBe('Deck core')
    expect(card.subCount).toBe(3)
    expect(card.asked).toEqual({ count: 1, first: 'Where do the books live?' })
    expect(columns[0].cards[1]).toMatchObject({ subCount: 0, asked: { count: 0 } })
  })

  it('count the subtasks that are not cancelled', () => {
    const items = [row(1, 'task', null, 1, 'a'), row(2, 'subtask', 1, 1, 'b'), row(3, 'subtask', 1, 2, 'c', { state: 'cancelled' })]
    expect(columnsOf(items)[0].cards[0].subCount).toBe(1)
  })
})

describe('a standing row', () => {
  it('is no card, as it is closed never and holds no day (a task with a `permanent_key`)', () => {
    const items = [row(1, 'task', null, 1, 'ordinary'), row(2, 'task', null, 2, 'standing', { state: 'doing', permanent_key: 'waiting_for_a_decision' })]
    expect(titlesOf(columnsOf(items), 'doing')).toEqual([])
    expect(titlesOf(columnsOf(items), 'todo')).toEqual(['ordinary'])
  })
})

describe('the tier a kanban is narrowed to', () => {
  it('keeps the tasks that tier holds and the tiers below it, a task with none of its own taking the tier above', () => {
    const columns = columnsOf(PERSONAL_ITEMS, parseTierId(TIER_CLIENT))
    expect(titlesOf(columns, 'todo')).toEqual(['Doors for the tabs', 'Release notes', 'Mirror of an outside row'])
    expect(titlesOf(columns, 'waiting')).toEqual(['Phone signing'])
    expect(titlesOf(columns, 'done')).toEqual([])
  })
})
