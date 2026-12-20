// @vitest-environment jsdom
//
// What the list shows of a row besides its own columns: the next step of a task, how many of its subtasks are done, who a row waits for,
// the child tabs working on a subtask, why a row was cancelled and, for a goal and a project, the late tasks under it. And what the list
// leaves out: a name tag on each subtask row, a box that looks pressable, an answer to a press on a row, a colour that is not a level's.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act, within } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchItems: vi.fn(), fetchOutlook: vi.fn(), postReorder: vi.fn() }))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))

import ListView from '../../../src/features/deck/ListView.jsx'
import { resetBoard } from '../../../src/features/deck/boardState.js'
import { resetDeck } from '../../../src/features/deck/deckState.js'
import { resetFolds } from '../../../src/features/deck/foldState.js'
import { chooseDisplay } from '../../../src/features/deck/displayState.js'
import { resetSeats } from '../../../src/features/deck/seatState.js'
import { patchSession, setSessions } from '../../../src/state/sessions.js'
import { OUTLOOK_RESPONSE, PERSONAL_ITEMS, TODAY, row } from './sampleBoard.js'

const TASK = 5
const SUBTASK = 12

const withChanges = (changes) => PERSONAL_ITEMS.map((item) => (changes[item.id] ? { ...item, ...changes[item.id] } : item))

function respondWith({ items = PERSONAL_ITEMS, links = [], obstacles = {}, workingChildren = {}, forks = {} } = {}) {
  api.fetchItems.mockResolvedValue({
    ok: true, today: TODAY,
    books: [{ name: 'personal', items, links, health_advice: {}, obstacles, working_children: workingChildren, forks }],
  })
}

beforeEach(() => {
  respondWith()
  api.fetchOutlook.mockResolvedValue(OUTLOOK_RESPONSE)
})

afterEach(() => {
  cleanup()
  act(() => { resetBoard(); resetDeck(); resetFolds(); resetSeats(); setSessions([]) })
  vi.restoreAllMocks()
  vi.resetAllMocks()
})

const titleOf = (node) => node.querySelector('[data-testid="deck-list-title"]').textContent
const rowOf = (title) => screen.getAllByTestId('deck-list-row').find((node) => titleOf(node) === title)
const foldOf = (title) => within(rowOf(title)).getAllByTestId('deck-list-fold')[0]
const textsOf = (title, testId) => within(rowOf(title)).queryAllByTestId(testId).map((node) => node.textContent)

async function show() {
  render(<ListView />)
  await screen.findByTestId('deck-list-book')
}

describe('the lines under the title of a task', () => {
  it('shows the next step of a task that is open, and none for a task that has none or is closed', async () => {
    respondWith({ items: withChanges({ [TASK]: { next_step: 'Narrow the filter to three terms' }, 4: { next_step: 'Was the last step' } }) })
    await show()
    expect(textsOf('Tables and rules', 'deck-list-next-step')).toEqual(['Next: Narrow the filter to three terms'])
    expect(within(rowOf('Doors for the tabs')).queryByTestId('deck-list-next-step')).toBeNull()
    act(() => chooseDisplay({ showClosed: true }))
    expect(within(rowOf('Write the plan')).queryByTestId('deck-list-next-step')).toBeNull()
  })

  it('says how many of the subtasks of a task are done out of all of them, cancelled ones left out', async () => {
    respondWith({ items: [...PERSONAL_ITEMS, row(30, 'subtask', TASK, 4, 'Dropped idea', { state: 'cancelled', assignee: 'operator' })] })
    await show()
    expect(textsOf('Tables and rules', 'deck-list-subtask-progress')).toEqual(['Requests below 1/3 done'])
    expect(within(rowOf('Doors for the tabs')).queryByTestId('deck-list-subtask-progress')).toBeNull()
  })

  it('names the row a task waits for with the tier that holds it, and says the same under a subtask', async () => {
    respondWith({ links: [{ id: 1, kind: 'depends', item_id: 6, other_id: TASK }, { id: 2, kind: 'depends', item_id: SUBTASK, other_id: 6 }] })
    await show()
    fireEvent.click(foldOf('Tables and rules'))
    expect(textsOf('Doors for the tabs', 'deck-list-blocker')[0]).toBe('Waiting for: Tables and rules (AP / Deck)')
    expect(textsOf('Write the migration', 'deck-list-blocker')).toEqual(['Waiting for: Doors for the tabs (AP / Client)'])
  })

  it.each([['operator', 'You'], ['Sato', 'Sato']])('writes the holder of the row it waits for in the word of the tag at the right of that row: %s is %s', async (assignee, word) => {
    respondWith({ items: withChanges({ 5: { assignee } }), links: [{ id: 1, kind: 'depends', item_id: 6, other_id: TASK }] })
    await show()
    expect(textsOf('Doors for the tabs', 'deck-list-blocker')).toEqual([`Waiting for: Tables and rules (${word})`])
  })
})

describe('the lines under a subtask', () => {
  it('says how many child tabs are working on it, and nothing when none is', async () => {
    respondWith({ workingChildren: { [SUBTASK]: 2 } })
    await show()
    fireEvent.click(foldOf('Tables and rules'))
    expect(textsOf('Write the migration', 'deck-list-working-children')).toEqual(['2 child tabs working'])
    expect(within(rowOf('Where do the books live?')).queryByTestId('deck-list-working-children')).toBeNull()
  })

  it('shows the fork that holds a question as "⑂ <its name>" under the row, and nothing for a row with none', async () => {
    respondWith({ forks: { [SUBTASK]: { tab: 'ses_fork', title: 'fork of the books' } } })
    await show()
    fireEvent.click(foldOf('Tables and rules'))
    expect(textsOf('Write the migration', 'deck-list-fork')).toEqual(['⑂ fork of the books'])
    expect(within(rowOf('Where do the books live?')).queryByTestId('deck-list-fork')).toBeNull()
    expect(textsOf('Write the migration', 'deck-list-working-children')).toEqual([])
  })

  it('shows asleep on the fork from the tab\'s row in the list, and takes it off when that row says the tab is awake', async () => {
    respondWith({ forks: { [SUBTASK]: { tab: 'ses_fork', title: 'fork of the books' } } })
    act(() => setSessions([{ id: 'ses_fork', asleep: true }]))
    await show()
    fireEvent.click(foldOf('Tables and rules'))
    expect(textsOf('Write the migration', 'deck-list-fork')).toEqual(['⑂ fork of the books asleep'])
    act(() => patchSession('ses_fork', { asleep: false }))
    expect(textsOf('Write the migration', 'deck-list-fork')).toEqual(['⑂ fork of the books'])
    act(() => patchSession('ses_fork', { asleep: true }))
    expect(textsOf('Write the migration', 'deck-list-fork')).toEqual(['⑂ fork of the books asleep'])
  })

  it('shows no asleep on a fork whose tab has no row in the list', async () => {
    respondWith({ forks: { [SUBTASK]: { tab: 'ses_fork', title: 'fork of the books' } } })
    act(() => setSessions([{ id: 'ses_other', asleep: true }]))
    await show()
    fireEvent.click(foldOf('Tables and rules'))
    expect(textsOf('Write the migration', 'deck-list-fork')).toEqual(['⑂ fork of the books'])
  })

  it('folds the subtasks at first, and a row drawn when opened has no name tag of its own', async () => {
    await show()
    expect(screen.queryByText('Write the migration')).toBeNull()
    fireEvent.click(foldOf('Tables and rules'))
    expect(within(rowOf('Write the migration')).queryByTestId('deck-list-level')).toBeNull()
  })
})

describe('a cancelled row', () => {
  it('shows its reason in a line under it once cancelled rows are shown, for a task and for a subtask', async () => {
    respondWith({ items: withChanges({ 8: { cancel_reason: 'We build on the system calendar' } }).concat(
      row(31, 'subtask', TASK, 4, 'Dropped idea', { state: 'cancelled', assignee: 'operator', cancel_reason: 'Not needed any more' })) })
    await show()
    expect(screen.queryByTestId('deck-list-cancel-reason')).toBeNull()
    act(() => chooseDisplay({ showClosed: true }))
    fireEvent.click(foldOf('Tables and rules'))
    expect(textsOf('Own calendar widget', 'deck-list-cancel-reason')).toEqual(['Cancelled because: We build on the system calendar'])
    expect(textsOf('Dropped idea', 'deck-list-cancel-reason')).toEqual(['Cancelled because: Not needed any more'])
  })
})

describe('the obstacle of a goal and a project', () => {
  it('names the late tasks under them, and draws none for a row that has none', async () => {
    respondWith({ obstacles: { 1: ['Doors for the tabs', 'Tables and rules'], 2: ['Doors for the tabs'] } })
    await show()
    expect(textsOf('Ship Deck', 'deck-list-obstacle')[0]).toBe('Obstacle: late — Doors for the tabs / Tables and rules')
    expect(within(rowOf('Deck core')).getAllByTestId('deck-list-obstacle')[0].textContent).toBe('Obstacle: late — Doors for the tabs')
    expect(within(rowOf('Deploy')).queryByTestId('deck-list-obstacle')).toBeNull()
    expect(rowOf('Ship Deck').querySelector('.deck-late').textContent).toBe('late')
  })
})

describe('what the list leaves out', () => {
  it('does nothing when a row is pressed', async () => {
    await show()
    const before = document.body.innerHTML
    for (const title of ['Tables and rules', 'Doors for the tabs', 'Deck core', 'Ship Deck']) {
      fireEvent.click(within(rowOf(title)).getAllByTestId('deck-list-title')[0])
    }
    expect(document.body.innerHTML).toBe(before)
  })

  it('draws no box on a task row, whatever its state', async () => {
    await show()
    expect(screen.getByTestId('deck-list-book').querySelectorAll('.deck-box')).toHaveLength(0)
  })

  it('makes only a date that has passed or a deadline red: the marks of a late start, a deadline and an overdue day are, the others are not', async () => {
    respondWith({ items: withChanges({ [TASK]: { marks: ['overdue', 'date_soon'] }, 6: { marks: ['late_start', 'size_off_guide'] } }) })
    await show()
    const marks = (title) => within(rowOf(title)).getAllByTestId('deck-list-mark').map((mark) => [mark.dataset.mark, mark.className.includes('deck-mark-late')])
    expect(marks('Tables and rules').slice(0, 2)).toEqual([['overdue', true], ['date_soon', false]])
    expect(marks('Doors for the tabs').slice(0, 2)).toEqual([['late_start', true], ['size_off_guide', false]])
  })
})
