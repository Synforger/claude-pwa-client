// @vitest-environment jsdom
//
// The kanban: the tasks as cards in four columns of state, a provisional task a dashed card among the not started, done tasks of the last
// seven days only, the subtasks of a task one count, and the same bar of tiers as the list.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, screen, act, within } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchItems: vi.fn(), fetchOutlook: vi.fn() }))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))

import KanbanView from '../../../src/features/deck/KanbanView.jsx'
import { resetBoard } from '../../../src/features/deck/boardState.js'
import { resetDeck } from '../../../src/features/deck/deckState.js'
import { choose, resetSeats } from '../../../src/features/deck/seatState.js'
import { setSessions } from '../../../src/state/sessions.js'
import { ITEMS_RESPONSE, OUTLOOK_RESPONSE, TODAY, row } from './sampleBoard.js'

beforeEach(() => {
  api.fetchItems.mockResolvedValue(ITEMS_RESPONSE)
  api.fetchOutlook.mockResolvedValue(OUTLOOK_RESPONSE)
})

afterEach(() => {
  cleanup()
  act(() => { resetBoard(); resetDeck(); resetSeats(); setSessions([]) })
  vi.resetAllMocks()
})

// The bar of the task seat narrows the cards to `tier` of the agent `agent_a` and the tiers below it.
const narrowTo = (tier) => act(() => choose({ scope: `agent_a:${tier}` }))
const columnOf = (state) => screen.getAllByTestId('deck-kanban-column').find((node) => node.getAttribute('data-state') === state)
const cardTitles = (state) => within(columnOf(state)).queryAllByTestId('deck-kanban-title').map((node) => node.textContent)
const cardOf = (title) => screen.getAllByTestId('deck-kanban-card').find((node) => within(node).getByTestId('deck-kanban-title').textContent === title)

async function show() {
  render(<KanbanView />)
  await screen.findByTestId('deck-kanban-board')
}

describe('the columns', () => {
  it('are not started, in progress, waiting and done, each with its cards in the order of the list and how many it holds', async () => {
    await show()
    expect(screen.getAllByTestId('deck-kanban-column').map((node) => node.getAttribute('data-state'))).toEqual(['todo', 'doing', 'waiting', 'done'])
    expect(cardTitles('todo')).toEqual(['Tables and rules', 'Doors for the tabs', 'Maybe a map screen', 'Check the sample', 'Release notes', 'Mirror of an outside row'])
    expect(cardTitles('waiting')).toEqual(['Phone signing'])
    expect(cardTitles('done')).toEqual(['Write the plan'])
    expect(within(columnOf('todo')).getByTestId('deck-kanban-count').textContent).toBe('6')
    expect(within(columnOf('doing')).getByTestId('deck-kanban-none')).toBeTruthy()
  })

  it('leave out a task put away or cancelled and a task done more than seven days ago', async () => {
    api.fetchItems.mockResolvedValue({ ...ITEMS_RESPONSE, books: [{ ...ITEMS_RESPONSE.books[0], items: [
      ...ITEMS_RESPONSE.books[0].items,
      row(30, 'task', 2, 7, 'Done long ago', { state: 'done', updated_at: '2026-12-01T09:00:00+09:00' }),
    ] }] })
    await show()
    const shown = screen.getAllByTestId('deck-kanban-title').map((node) => node.textContent)
    for (const gone of ['Own calendar widget', 'Widget on the lock screen', 'Done long ago']) expect(shown).not.toContain(gone)
  })

  it('give no check for showing done and cancelled rows and no way to write', async () => {
    await show()
    expect(screen.queryByTestId('deck-list-closed')).toBeNull()
    expect(screen.queryAllByRole('checkbox')).toHaveLength(0)
    expect(screen.getByTestId('deck-kanban-board').querySelectorAll('button')).toHaveLength(0)
  })
})

describe('a card', () => {
  it('shows the level tag, the title, the project, the tier, the due day, the deadline, the marks and the subtasks of a task', async () => {
    await show()
    const card = within(cardOf('Doors for the tabs'))
    expect(card.getByTestId('deck-list-level').textContent).toBe('Task')
    expect(card.getByTestId('deck-kanban-project').textContent).toBe('Deck core')
    expect(card.getByTestId('deck-list-tier-tag').textContent).toBe('AP / Client')
    expect(card.getByTestId('deck-list-due').textContent).toBe('due 12/14')
    expect(card.getByTestId('deck-list-deadline').textContent).toBe('⚑ 12/14')
    expect(card.getByTestId('deck-kanban-mark').getAttribute('data-mark')).toBe('date_soon')
    const subs = within(cardOf('Tables and rules'))
    expect(subs.getByTestId('deck-kanban-sub-count').textContent).toBe('3 subtasks')
    expect(subs.getByTestId('deck-kanban-your-turn').textContent).toBe('Your turn 1')
    expect(within(cardOf('Doors for the tabs')).queryByTestId('deck-kanban-subs')).toBeNull()
  })

  it('is a dashed card marked "Provisional" when the task is provisional', async () => {
    await show()
    const card = cardOf('Maybe a map screen')
    expect(card.className).toContain('deck-kanban-card-provisional')
    expect(within(card).getByTestId('deck-kanban-provisional').textContent).toBe('Provisional')
    expect(columnOf('todo').contains(card)).toBe(true)
  })
})

describe('the tiers', () => {
  it('narrow the cards to the chosen tier and the tiers below it until "all" is chosen', async () => {
    narrowTo('tiers/AP/tiers/Deck')
    await show()
    expect(cardTitles('todo')).toEqual(['Tables and rules', 'Maybe a map screen', 'Check the sample'])
    expect(cardTitles('waiting')).toEqual([])
    act(() => choose({ scope: 'all' }))
    expect(cardTitles('waiting')).toEqual(['Phone signing'])
    expect(cardTitles('todo')).toHaveLength(6)
  })

  it('show every card when nothing is chosen, whatever tab is open', async () => {
    act(() => setSessions([{ id: 'ses_a', title: 'work', created_at: 1, agent_id: 'agent_a', tier: 'tiers/AP/tiers/Deck' }]))
    await show()
    expect(cardTitles('todo')).toHaveLength(6)
  })

  it('keep the tasks given to the operator and the tasks with a subtask given to the operator when "you" is chosen', async () => {
    act(() => choose({ scope: 'you' }))
    await show()
    expect(screen.getAllByTestId('deck-kanban-title').map((node) => node.textContent)).toEqual(['Tables and rules'])
  })

  it('show done tasks of any age and the cancelled ones in the done column when done and cancelled rows are asked for', async () => {
    api.fetchItems.mockResolvedValue({ ...ITEMS_RESPONSE, books: [{ ...ITEMS_RESPONSE.books[0], items: [
      ...ITEMS_RESPONSE.books[0].items,
      row(30, 'task', 2, 7, 'Done long ago', { state: 'done', updated_at: '2026-12-01T09:00:00+09:00' }),
    ] }] })
    act(() => choose({ showClosed: true }))
    await show()
    expect(cardTitles('done')).toEqual(['Write the plan', 'Own calendar widget', 'Done long ago'])
    expect(within(cardOf('Own calendar widget')).getByTestId('deck-kanban-cancelled').textContent).toBe('Cancelled')
  })

  it('say so when the cut leaves no card', async () => {
    api.fetchItems.mockResolvedValue({ ok: true, today: TODAY, books: [{ name: 'personal', items: [row(1, 'task', null, 1, 'only', { state: 'someday' })], links: [], health_advice: {} }] })
    render(<KanbanView />)
    expect(await screen.findByTestId('deck-kanban-none-shown')).toBeTruthy()
  })
})
