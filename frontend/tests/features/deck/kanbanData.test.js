import { describe, it, expect } from 'vitest'
import { columnOf, kanbanBoard } from '../../../src/features/deck/kanbanData.js'
import { taskEntries } from '../../../src/features/deck/taskEntries.js'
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

  it('is "done" at any age when done rows are asked for, and the cancelled ones do not come with them', () => {
    const old = task('done', { done_at: '2026-11-01T09:00:00+09:00' })
    expect(columnOf(old, TODAY, { showDone: true })).toBe('done')
    expect(columnOf(old, TODAY, { showCancelled: true })).toBeNull()
    expect(columnOf(task('cancelled'), TODAY, { showDone: true })).toBeNull()
  })

  it('is "done" for a cancelled task when cancelled rows are asked for, and the done ones of any age do not come with them', () => {
    expect(columnOf(task('cancelled'), TODAY, { showCancelled: true })).toBe('done')
    expect(columnOf(task('done', { done_at: '2026-12-12T08:00:00+09:00' }), TODAY, { showCancelled: true })).toBe('done')
  })
})

describe('the board of the sample', () => {
  const board = boardOf(PERSONAL_ITEMS)

  it('has the five columns in the order not started, in progress, waiting, in review, done, with how many cards each holds', () => {
    expect(board.columns).toEqual([{ state: 'todo', count: 6 }, { state: 'doing', count: 0 }, { state: 'waiting', count: 1 }, { state: 'review', count: 0 }, { state: 'done', count: 1 }])
  })

  it('has a band for each goal that holds a card, with a lane for each of its projects in the hand\'s order', () => {
    expect(board.bands.map((band) => band.goal.title)).toEqual(['Ship Deck'])
    expect(board.bands[0].lanes.map((lane) => [lane.project.title, lane.count])).toEqual([['Deck core', 5], ['Deploy', 3]])
  })

  it('has five cells in each lane, the cards in the order the list draws them and the provisional one among the not started', () => {
    const core = laneNamed(board, 'Deck core')
    expect(core.cells.map((cell) => cell.state)).toEqual(['todo', 'doing', 'waiting', 'review', 'done'])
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

describe('the done column', () => {
  const doneRows = ['2026-12-12', '2026-12-14', '2026-12-13'].map((day, at) => row(40 + at, 'task', 2, 10 + at, `Done ${day}`, { state: 'done', done_at: `${day}T09:00:00+09:00` }))

  it('runs from the one done first when the face says oldest first', () => {
    const lane = lanesOf(boardOf([...PERSONAL_ITEMS, ...doneRows], null, { doneOrder: 'oldest' })).find((one) => one.project?.id === 2)
    const done = lane.cells.find((cell) => cell.state === 'done').cards
    expect(done.filter((card) => card.item.title.startsWith('Done ')).map((card) => card.doneDay)).toEqual(['2026-12-12', '2026-12-13', '2026-12-14'])
  })

  it('runs from the task done last to the one done first, each card with the day it was done', () => {
    const lane = lanesOf(boardOf([...PERSONAL_ITEMS, ...doneRows])).find((one) => one.project?.id === 2)
    const done = lane.cells.find((cell) => cell.state === 'done').cards
    expect(done.filter((card) => card.item.title.startsWith('Done ')).map((card) => card.doneDay)).toEqual(['2026-12-14', '2026-12-13', '2026-12-12'])
  })

  it('has no day on a card of any other column', () => {
    const cards = lanesOf(boardOf(PERSONAL_ITEMS)).flatMap((lane) => lane.cells.filter((cell) => cell.state !== 'done').flatMap((cell) => cell.cards))
    expect(cards.length).toBeGreaterThan(0)
    expect(cards.every((card) => card.doneDay === '')).toBe(true)
  })

  it('has no flag that says a card can be moved: the board only looks', () => {
    const cards = lanesOf(boardOf([...PERSONAL_ITEMS, row(30, 'task', 2, 7, 'Mine', { assignee: 'operator' })])).flatMap((lane) => lane.cells.flatMap((cell) => cell.cards))
    expect(cards.some((card) => 'canMove' in card)).toBe(false)
  })
})

describe('the tasks that belong to no project', () => {
  it('stand in a lane of their own with no project, last in the band of their theme, whatever the order of the list', () => {
    const board = boardOf([
      row(1, 'goal', null, 1, 'G'),
      row(3, 'task', 1, 1, 'Loose first'),
      row(2, 'project', 1, 2, 'P'),
      row(4, 'task', 2, 1, 'In P'),
    ])
    expect(lanesOf(board).map((lane) => lane.project?.title ?? null)).toEqual(['P', null])
    expect(titlesIn(lanesOf(board)[1], 'todo')).toEqual(['Loose first'])
  })
})

describe('the sections of a project\'s band', () => {
  const items = [
    row(1, 'goal', null, 1, 'G'), row(2, 'project', 1, 1, 'P'),
    row(3, 'task', 2, 1, 'Plain'), row(4, 'task', 2, 2, 'Backend one', { labels: ['backend'] }), row(5, 'task', 2, 3, 'Both', { labels: ['screens', 'backend'], state: 'doing' }),
    row(6, 'task', 2, 4, 'Backend done', { labels: ['backend'], state: 'done', done_at: '2026-12-11T09:00:00+09:00' }),
  ]
  const sectionsOf = (board) => laneNamed(board, 'P').sections
  const shape = (sections) => sections.map((section) => [section.label, section.count, section.cells.map((cell) => cell.cards.map((card) => `${card.item.title}${card.places > 1 ? `*${card.places}` : ''}`))])

  it('are one for each label by name and last the tasks with none, a task under two labels whole under each', () => {
    expect(shape(sectionsOf(boardOf(items)))).toEqual([
      ['backend', 3, [['Backend one'], ['Both*2'], [], [], ['Backend done']]],
      ['screens', 1, [[], ['Both*2'], [], [], []]],
      [null, 1, [['Plain'], [], [], [], []]],
    ])
  })

  it('keep the cards of the project whole in its cells, counted once, whatever the sections hold', () => {
    const board = boardOf(items)
    const lane = laneNamed(board, 'P')
    expect(lane.count).toBe(4)
    expect(lane.cells.map((cell) => cell.cards.length)).toEqual([2, 1, 0, 0, 1])
    expect(board.columns.map((column) => column.count)).toEqual([2, 1, 0, 0, 1])
    expect(lane.cells.flatMap((cell) => cell.cards).every((card) => card.places === undefined)).toBe(true)
  })

  it('are none when no card has a label, when the split is off, and for the tasks that stand under no project', () => {
    expect(sectionsOf(boardOf(items.map((item) => ({ ...item, labels: [] }))))).toBeNull()
    expect(sectionsOf(boardOf(items, null, { labelSplit: false }))).toBeNull()
    const loose = boardOf([row(1, 'goal', null, 1, 'G'), row(3, 'task', 1, 1, 'Loose', { labels: ['backend'] })])
    expect(lanesOf(loose).map((lane) => lane.sections)).toEqual([null])
  })

  it('keep the done cards of a section with the one done last first', () => {
    const more = [...items, row(7, 'task', 2, 5, 'Backend done later', { labels: ['backend'], state: 'done', done_at: '2026-12-12T09:00:00+09:00' })]
    expect(shape(sectionsOf(boardOf(more)))[0][2][4]).toEqual(['Backend done later', 'Backend done'])
  })
})
