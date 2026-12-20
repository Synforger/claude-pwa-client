import { describe, it, expect } from 'vitest'
import { columnOf, kanbanBoard } from '../../../src/features/deck/kanbanData.js'
import { taskEntries } from '../../../src/features/deck/taskEntries.js'
import { parseTierId } from '../../../src/features/deck/tierId.js'
import { PERSONAL_ITEMS, TIER_CLIENT, TIER_DECK, TODAY, row } from './sampleBoard.js'

const book = (items) => [{ name: 'personal', items, links: [], health_advice: {} }]
const boardOf = (items, scope = null, options = {}) => {
  const books = book(items)
  return kanbanBoard(books, taskEntries(books, scope), TODAY, { showProvisional: true, ...options })
}
const lanesOf = (board) => board.bands.flatMap((band) => band.lanes)
const titlesIn = (lane, state) => lane.cells.find((cell) => cell.state === state).cards.map((card) => card.item.title)
const laneNamed = (board, title) => lanesOf(board).find((lane) => lane.project?.title === title)

describe('the column of a task', () => {
  const task = (state, extra = {}) => row(1, 'task', null, 1, 't', { state, ...extra })

  it('is its state for a task not started, in progress or waiting, and "not started" for a provisional one when those are asked for', () => {
    for (const state of ['todo', 'doing', 'waiting']) expect(columnOf(task(state), TODAY)).toBe(state)
    expect(columnOf(task('provisional'), TODAY, { showProvisional: true })).toBe('todo')
  })

  it('is none for a provisional task unless those are asked for', () => {
    expect(columnOf(task('provisional'), TODAY)).toBeNull()
  })

  it('is none for a task put away or cancelled', () => {
    expect(columnOf(task('someday'), TODAY)).toBeNull()
    expect(columnOf(task('cancelled'), TODAY)).toBeNull()
  })

  it('is "done" for seven days after the day the record moved the task into done, and none after that', () => {
    expect(columnOf(task('done', { done_at: '2026-12-12T08:00:00+09:00' }), TODAY)).toBe('done')
    expect(columnOf(task('done', { done_at: '2026-12-05T23:59:00+09:00' }), TODAY)).toBe('done')
    expect(columnOf(task('done', { done_at: '2026-12-04T23:59:00+09:00' }), TODAY)).toBeNull()
  })

  it('counts a done task from the record, not from its last change', () => {
    const lateChange = { done_at: '2026-11-20T09:00:00+09:00', updated_at: '2026-12-12T09:00:00+09:00' }
    expect(columnOf(task('done', lateChange), TODAY)).toBeNull()
    expect(columnOf(task('done', { done_at: '2026-12-11T09:00:00+09:00', updated_at: '2026-11-01T09:00:00+09:00' }), TODAY)).toBe('done')
  })

  it('counts a done task that has no line of the record that says so from its last change', () => {
    expect(columnOf(task('done', { done_at: null, updated_at: '2026-12-10T09:00:00+09:00' }), TODAY)).toBe('done')
    expect(columnOf(task('done', { done_at: null, updated_at: '2026-12-01T09:00:00+09:00' }), TODAY)).toBeNull()
  })

  it('is "done" at any age, and for a cancelled task, when done and cancelled rows are asked for', () => {
    expect(columnOf(task('done', { done_at: '2026-11-01T09:00:00+09:00' }), TODAY, { showClosed: true })).toBe('done')
    expect(columnOf(task('cancelled'), TODAY, { showClosed: true })).toBe('done')
  })
})

describe('the board of the sample', () => {
  const board = boardOf(PERSONAL_ITEMS)

  it('has the four columns in the order not started, in progress, waiting, done, with how many cards each holds', () => {
    expect(board.columns).toEqual([{ state: 'todo', count: 6 }, { state: 'doing', count: 0 }, { state: 'waiting', count: 1 }, { state: 'done', count: 1 }])
  })

  it('has a band for each goal that holds a card, with a lane for each of its projects in the hand\'s order', () => {
    expect(board.bands.map((band) => band.goal.title)).toEqual(['Ship Deck'])
    expect(board.bands[0].lanes.map((lane) => [lane.project.title, lane.count])).toEqual([['Deck core', 5], ['Deploy', 3]])
  })

  it('has four cells in each lane, the cards in the order the list draws them and the provisional one among the not started', () => {
    const core = laneNamed(board, 'Deck core')
    expect(core.cells.map((cell) => cell.state)).toEqual(['todo', 'doing', 'waiting', 'done'])
    expect(titlesIn(core, 'todo')).toEqual(['Tables and rules', 'Doors for the tabs', 'Maybe a map screen', 'Check the sample'])
    expect(titlesIn(core, 'done')).toEqual(['Write the plan'])
    expect(titlesIn(laneNamed(board, 'Deploy'), 'waiting')).toEqual(['Phone signing'])
    expect(core.cells[0].cards.find((card) => card.item.title === 'Maybe a map screen').isProvisional).toBe(true)
  })

  it('leaves out a project that holds no card and a goal that holds no project with a card', () => {
    expect(lanesOf(board).map((lane) => lane.project.title)).not.toContain('Questions to the operator')
    expect(board.bands.map((band) => band.goal.title)).not.toContain('Standing: deck tab')
  })

  it('gives each card the band it stands in, its column, the project it stands in, its subtasks put together and the operator\'s questions among them', () => {
    const [card] = laneNamed(board, 'Deck core').cells[0].cards
    expect(card).toMatchObject({ key: 'personal:5', band: 'personal:2', column: 'todo', subCount: 3, asked: { count: 1, first: 'Where do the books live?' } })
    expect(card.project.title).toBe('Deck core')
    expect(laneNamed(board, 'Deck core').cells[0].cards[1]).toMatchObject({ subCount: 0, asked: { count: 0 } })
  })
})

describe('the cards the operator may move', () => {
  it('are the tasks given to the operator and no other', () => {
    const items = [
      ...PERSONAL_ITEMS,
      row(30, 'task', 2, 7, 'Mine', { assignee: 'operator' }),
    ]
    const cards = lanesOf(boardOf(items)).flatMap((lane) => lane.cells.flatMap((cell) => cell.cards))
    expect(cards.filter((card) => card.canMove).map((card) => card.item.title)).toEqual(['Mine'])
  })
})

describe('the cards of a project that stands under no goal, and of a task that stands under no project', () => {
  it('stand in a lane of their own with no band round it, and the loose tasks in a lane with no project', () => {
    const items = [row(1, 'project', null, 1, 'Loose project'), row(2, 'task', 1, 1, 'a'), row(3, 'task', null, 2, 'b')]
    const board = boardOf(items)
    expect(board.bands.map((band) => band.goal)).toEqual([null])
    expect(board.bands[0].lanes.map((lane) => [lane.project?.title ?? null, lane.count])).toEqual([['Loose project', 1], [null, 1]])
  })
})

describe('the count of the subtasks', () => {
  it('counts the subtasks that are not cancelled', () => {
    const items = [row(1, 'task', null, 1, 'a'), row(2, 'subtask', 1, 1, 'b'), row(3, 'subtask', 1, 2, 'c', { state: 'cancelled' })]
    expect(lanesOf(boardOf(items))[0].cells[0].cards[0].subCount).toBe(1)
  })
})

describe('a standing row', () => {
  it('is no card, as it is closed never and holds no day (a task with a `permanent_key`)', () => {
    const items = [row(1, 'task', null, 1, 'ordinary'), row(2, 'task', null, 2, 'standing', { state: 'doing', permanent_key: 'waiting_for_a_decision' })]
    const lane = lanesOf(boardOf(items))[0]
    expect(titlesIn(lane, 'doing')).toEqual([])
    expect(titlesIn(lane, 'todo')).toEqual(['ordinary'])
  })
})

describe('the tier a kanban is narrowed to', () => {
  it('keeps the tasks that tier holds and the tiers below it, a task with none of its own taking the tier above', () => {
    const board = boardOf(PERSONAL_ITEMS, parseTierId(TIER_CLIENT))
    expect(titlesIn(laneNamed(board, 'Deck core'), 'todo')).toEqual(['Doors for the tabs'])
    expect(titlesIn(laneNamed(board, 'Deploy'), 'todo')).toEqual(['Release notes', 'Mirror of an outside row'])
    expect(titlesIn(laneNamed(board, 'Deploy'), 'waiting')).toEqual(['Phone signing'])
    expect(board.columns.find((column) => column.state === 'done').count).toBe(0)
  })
})

describe('the subtasks as cards', () => {
  const withSubs = (scope = null) => {
    const books = book(PERSONAL_ITEMS)
    return kanbanBoard(books, taskEntries(books, scope, { withSubtasks: true }), TODAY, { showProvisional: true })
  }
  const cardsOf = (board) => lanesOf(board).flatMap((lane) => lane.cells.flatMap((cell) => cell.cards))

  it('are no card unless asked for, and then each stands in the column of its state in the lane of its task, with the title of its task', () => {
    expect(cardsOf(boardOf(PERSONAL_ITEMS)).some((card) => card.isSubtask)).toBe(false)
    const board = withSubs()
    const subs = cardsOf(board).filter((card) => card.isSubtask)
    expect(subs.map((card) => [card.item.title, card.column, card.parentTitle])).toEqual([
      ['Where do the books live?', 'todo', 'Tables and rules'],
      ['Write the migration', 'doing', 'Tables and rules'],
      ['Name of the table', 'done', 'Tables and rules']])
    expect(subs.every((card) => card.band === laneNamed(board, 'Deck core').key && card.subCount === 0)).toBe(true)
    expect(board.columns.map((column) => column.count)).toEqual([7, 1, 1, 2])
  })

  it('leave out the questions under a standing task, which are the operator\'s turn and not a card of a task of the board', () => {
    expect(cardsOf(withSubs()).some((card) => card.item.title === 'Spend on the extra seat?')).toBe(false)
  })

  it('follow the tier the screen is narrowed to (a subtask held by the operator is in the tier of its task)', () => {
    expect(cardsOf(withSubs(parseTierId(TIER_CLIENT))).filter((card) => card.isSubtask)).toEqual([])
    expect(cardsOf(withSubs(parseTierId(TIER_DECK))).filter((card) => card.isSubtask).map((card) => card.item.title)).toEqual(['Where do the books live?', 'Write the migration', 'Name of the table'])
  })
})
