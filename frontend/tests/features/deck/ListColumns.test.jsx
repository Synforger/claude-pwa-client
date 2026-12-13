// @vitest-environment jsdom
//
// The columns at the right of a task row and a subtask row (state, due, deadline, marks, tier): every row has the same five cells in the same
// order whatever it has a value for, marks beyond two fold into one button, and each level has its own colour that its tag and its row's line share.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act, within } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchItems: vi.fn(), fetchOutlook: vi.fn(), postReorder: vi.fn() }))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))

import ListView from '../../../src/features/deck/ListView.jsx'
import { MARKS_SHOWN } from '../../../src/features/deck/RowColumns.jsx'
import { resetBoard } from '../../../src/features/deck/boardState.js'
import { resetDeck } from '../../../src/features/deck/deckState.js'
import { resetFolds } from '../../../src/features/deck/foldState.js'
import { setSessions } from '../../../src/state/sessions.js'
import { OUTLOOK_RESPONSE, TIER_DECK, TODAY, row } from './sampleBoard.js'

const COLUMNS = ['state', 'due', 'deadline', 'marks', 'tier']
const FOUR_MARKS = ['late_start', 'overdue', 'due_passed', 'date_soon']

// A task with no value in any column but its state, one with a value in every column, one with one mark, two and four, and subtasks of the first two.
const ITEMS = [
  row(1, 'goal', null, 1, 'Goal'),
  row(2, 'project', 1, 1, 'Project'),
  row(3, 'task', 2, 1, 'Bare task'),
  row(4, 'task', 2, 2, 'Full task', { state: 'doing', due: '2026-12-14', deadline: '2026-12-15', assignee: TIER_DECK, marks: ['date_soon'] }),
  row(5, 'task', 2, 3, 'Two marks', { assignee: TIER_DECK, marks: FOUR_MARKS.slice(0, MARKS_SHOWN) }),
  row(6, 'task', 2, 4, 'Four marks', { due: '2026-12-13', marks: FOUR_MARKS }),
  row(7, 'subtask', 3, 1, 'Bare sub'),
  row(8, 'subtask', 4, 1, 'Sub with a deadline', { deadline: '2026-12-16', assignee: 'operator', marks: ['overdue'] }),
]

beforeEach(() => {
  api.fetchItems.mockResolvedValue({ ok: true, today: TODAY, books: [{ name: 'personal', items: ITEMS, links: [], health_advice: {} }] })
  api.fetchOutlook.mockResolvedValue(OUTLOOK_RESPONSE)
})

afterEach(() => {
  cleanup()
  act(() => { resetBoard(); resetDeck(); resetFolds(); setSessions([]) })
  vi.resetAllMocks()
})

const titleOf = (node) => node.querySelector('[data-testid="deck-list-title"]').textContent
const rowOf = (title) => screen.getAllByTestId('deck-list-row').find((node) => titleOf(node) === title)
// The columns of the row itself (a task's own, not those of the subtasks drawn inside it).
const columnsOf = (title) => within(rowOf(title)).getAllByTestId('deck-list-columns')[0]
const cellOf = (title, column) => columnsOf(title).querySelector(`[data-col="${column}"]`)

async function show() {
  render(<ListView />)
  await screen.findByTestId('deck-list-book')
  fireEvent.click(within(rowOf('Bare task')).getAllByTestId('deck-list-fold')[0])
  fireEvent.click(within(rowOf('Full task')).getAllByTestId('deck-list-fold')[0])
}

describe('the columns at the right of a row', () => {
  it('gives every task and subtask the same five cells in the same order, an empty one where it has no value', async () => {
    await show()
    const titles = ['Bare task', 'Full task', 'Two marks', 'Four marks', 'Bare sub', 'Sub with a deadline']
    for (const title of titles) {
      expect(Array.from(columnsOf(title).children).map((cell) => cell.dataset.col), title).toEqual(COLUMNS)
    }
    expect(Array.from(columnsOf('Bare task').children).filter((cell) => cell.textContent === '').map((cell) => cell.dataset.col)).toEqual(['due', 'deadline', 'marks', 'tier'])
    expect(cellOf('Full task', 'due').textContent).toBe('due 12/14')
    expect(cellOf('Full task', 'deadline').textContent).toBe('⚑ 12/15')
    expect(cellOf('Sub with a deadline', 'deadline').textContent).toBe('⚑ 12/16')
    expect(cellOf('Sub with a deadline', 'due').textContent).toBe('')
  })

  it('shows up to two marks as they are and folds more into one button that opens them all', async () => {
    await show()
    const marksOf = (title) => within(cellOf(title, 'marks')).queryAllByTestId('deck-list-mark')
    expect(marksOf('Bare task')).toHaveLength(0)
    expect(marksOf('Full task')).toHaveLength(1)
    expect(marksOf('Two marks')).toHaveLength(MARKS_SHOWN)
    expect(within(cellOf('Two marks', 'marks')).queryByTestId('deck-list-marks-fold')).toBeNull()

    const fold = within(cellOf('Four marks', 'marks')).getByTestId('deck-list-marks-fold')
    expect(fold.textContent).toBe('Marks 4')
    expect(fold.getAttribute('aria-expanded')).toBe('false')
    expect(marksOf('Four marks')).toHaveLength(0)

    fireEvent.click(fold)
    expect(fold.getAttribute('aria-expanded')).toBe('true')
    expect(marksOf('Four marks').map((mark) => mark.dataset.mark)).toEqual(FOUR_MARKS)

    fireEvent.click(fold)
    expect(marksOf('Four marks')).toHaveLength(0)
  })

  it('leaves the other rows folded when one row opens its marks', async () => {
    await show()
    fireEvent.click(within(cellOf('Four marks', 'marks')).getByTestId('deck-list-marks-fold'))
    expect(within(cellOf('Two marks', 'marks')).queryAllByTestId('deck-list-mark')).toHaveLength(MARKS_SHOWN)
    expect(within(cellOf('Full task', 'marks')).queryAllByTestId('deck-list-mark')).toHaveLength(1)
  })
})

describe('the colour of a level', () => {
  it('tells the four levels apart by the class of the tag and of the row', async () => {
    await show()
    const levels = ['Goal', 'Project', 'Bare task', 'Bare sub']
    // The subtask has no tag of its own: the head line of the subtasks, under its task, carries it.
    const tags = [...levels.slice(0, 3).map((title) => within(rowOf(title)).getAllByTestId('deck-list-level')[0].className),
      within(rowOf('Bare task')).getAllByTestId('deck-list-level')[1].className]
    const rows = levels.map((title) => rowOf(title).className.split(' ')[0])
    expect(new Set(tags).size).toBe(4)
    expect(new Set(rows).size).toBe(4)
  })
})
