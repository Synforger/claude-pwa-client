// @vitest-environment jsdom
//
// The list: every book's rows from the goals down in the hand's order, each with its state, due day, marks, assignee and (for a goal
// or a project) health and Deck's advice; a row is put in a new place among its brothers by the keys or by the pointer, and a
// refusal reads the rows again.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act, waitFor, within } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchItems: vi.fn(), fetchOutlook: vi.fn(), postReorder: vi.fn() }))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))

import ListView from '../../../src/features/deck/ListView.jsx'
import { resetBoard } from '../../../src/features/deck/boardState.js'
import { DeckApiError } from '../../../src/features/deck/deckApi.js'
import { applyDeckFrame, resetDeck } from '../../../src/features/deck/deckState.js'
import { ITEMS_RESPONSE, OUTLOOK_RESPONSE, PERSONAL_ITEMS } from './sampleBoard.js'

beforeEach(() => {
  api.fetchItems.mockResolvedValue(ITEMS_RESPONSE)
  api.fetchOutlook.mockResolvedValue(OUTLOOK_RESPONSE)
})

afterEach(() => {
  cleanup()
  act(() => { resetBoard(); resetDeck() })
  vi.restoreAllMocks()
  vi.resetAllMocks()
})

const titles = () => screen.getAllByTestId('deck-list-title').map((node) => node.firstChild.textContent)
const rowOf = (title) => screen.getAllByTestId('deck-list-row').find((node) => node.querySelector('[data-testid="deck-list-title"]').firstChild.textContent === title)
const handleOf = (title) => within(rowOf(title)).getByTestId('deck-list-handle')

async function show() {
  render(<ListView />)
  await screen.findByTestId('deck-list-book')
}

// The answer of the backend to a new order of the children of `parentId`: the rows with their new places.
const answerFor = (parentId) => async ({ ids }) => ({
  ok: true,
  items: ids.map((id, at) => ({ ...PERSONAL_ITEMS.find((item) => item.id === id), parent_id: parentId, position: at + 1 })),
})

describe('the rows', () => {
  it('shows each book under its name, the goals first and the rows in the hand\'s order, the subtasks folded under their task', async () => {
    await show()
    expect(screen.getByTestId('deck-list-book-name').textContent).toBe('Personal')
    expect(titles()).toEqual([
      'Ship Deck', 'Deck core', 'Tables and rules', 'Doors for the tabs', 'Maybe a map screen',
      'Deploy', 'Phone signing', 'Widget on the lock screen', 'Release notes', 'Mirror of an outside row',
      'Standing: deck tab', 'Questions to the operator', 'Spend on the extra seat?',
    ])
    expect(within(rowOf('Tables and rules')).getByTestId('deck-list-count').textContent).toBe('2')
  })

  it('opens the subtasks of a task with its fold, and folds them again', async () => {
    await show()
    fireEvent.click(within(rowOf('Tables and rules')).getByTestId('deck-list-fold'))
    expect(titles()).toContain('Write the migration')
    expect(titles()).not.toContain('Name of the table')
    fireEvent.click(within(rowOf('Tables and rules')).getByTestId('deck-list-fold'))
    expect(titles()).not.toContain('Write the migration')
  })

  it('shows the state, the due day, the deadline, the assignee, the marks and the labels of a row', async () => {
    await show()
    const row = rowOf('Doors for the tabs')
    expect(within(row).getByTestId('deck-list-state').textContent).toBe('To do')
    expect(within(row).getByTestId('deck-list-due').textContent).toBe('Due 2026-12-14')
    expect(within(row).getByTestId('deck-list-deadline').textContent).toBe('Deadline 2026-12-14')
    expect(within(row).getByTestId('deck-list-assignee').textContent).toBe('client-app')
    expect(within(row).getByTestId('deck-list-mark').textContent).toBe('Due soon')
    expect(row.textContent).toContain('#backend')
    expect(within(rowOf('Phone signing')).getByTestId('deck-list-mark').getAttribute('data-mark')).toBe('wait_has_condition')
  })

  it('shows health and Deck\'s advice on a goal or a project only, the advice only where it differs from the owner\'s', async () => {
    await show()
    expect(within(rowOf('Ship Deck')).getByTestId('deck-list-health').textContent).toBe('On track')
    expect(within(rowOf('Ship Deck')).queryByTestId('deck-list-advice')).toBeNull()
    expect(within(rowOf('Deploy')).getByTestId('deck-list-health').textContent).toBe('On track')
    expect(within(rowOf('Deploy')).getByTestId('deck-list-advice').textContent).toBe('Deck advises: At risk')
    expect(within(rowOf('Tables and rules')).queryByTestId('deck-list-health')).toBeNull()
  })

  it('leaves done and cancelled rows out until asked', async () => {
    await show()
    expect(titles()).not.toContain('Own calendar widget')
    fireEvent.click(screen.getByTestId('deck-list-closed'))
    expect(titles()).toContain('Own calendar widget')
    expect(titles()).toContain('Write the plan')
  })

  it('shows the outlook over the rows', async () => {
    await show()
    const list = screen.getByTestId('deck-list')
    expect(list.firstElementChild).toBe(screen.getByTestId('deck-outlook'))
  })

  it('says so when there is no row, and offers a new read when the rows cannot be read', async () => {
    api.fetchItems.mockResolvedValue({ ok: true, today: '2026-12-12', books: [] })
    render(<ListView />)
    expect((await screen.findByTestId('deck-list-empty')).textContent).toBe('No rows yet')
    cleanup()
    act(() => resetBoard())
    api.fetchItems.mockResolvedValue(ITEMS_RESPONSE)
    api.fetchItems.mockRejectedValueOnce(new DeckApiError('network', '', 0))
    render(<ListView />)
    fireEvent.click(await screen.findByTestId('deck-retry'))
    await screen.findByTestId('deck-list-book')
    expect(screen.queryByTestId('deck-read-failure')).toBeNull()
  })

  it('reads the rows again when a revision of the deck channel changes', async () => {
    await show()
    expect(api.fetchItems).toHaveBeenCalledTimes(1)
    act(() => applyDeckFrame({ revisions: { personal: 7 }, your_turn: 0 }))
    await waitFor(() => expect(api.fetchItems).toHaveBeenCalledTimes(2))
  })
})

describe('the new place of a row', () => {
  it('moves a row up with the arrow key on its handle, asking for the order of every child of the parent, hidden ones in place', async () => {
    api.postReorder.mockImplementation(answerFor(2))
    await show()
    fireEvent.keyDown(handleOf('Doors for the tabs'), { key: 'ArrowUp' })
    await waitFor(() => expect(api.postReorder).toHaveBeenCalledWith({ book: 'personal', parentId: 2, ids: [4, 6, 5, 7, 8] }))
    await waitFor(() => expect(titles().slice(1, 5)).toEqual(['Deck core', 'Doors for the tabs', 'Tables and rules', 'Maybe a map screen']))
  })

  it('does nothing at the top or the bottom of the brothers, and a goal moves among the goals', async () => {
    api.postReorder.mockImplementation(answerFor(null))
    await show()
    fireEvent.keyDown(handleOf('Deck core'), { key: 'ArrowUp' })
    fireEvent.keyDown(handleOf('Standing: deck tab'), { key: 'ArrowDown' })
    expect(api.postReorder).not.toHaveBeenCalled()
    fireEvent.keyDown(handleOf('Standing: deck tab'), { key: 'ArrowUp' })
    await waitFor(() => expect(api.postReorder).toHaveBeenCalledWith({ book: 'personal', parentId: null, ids: [20, 1] }))
  })

  it('puts a row dragged by the pointer where it is let go, among the brothers by the middles of their rows', async () => {
    api.postReorder.mockImplementation(answerFor(2))
    // each row stands at a height of 100 times its id, 20 high
    vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function rect() {
      const id = Number(this.dataset?.rowId || 0)
      return { top: id * 100, height: 20, bottom: id * 100 + 20, left: 0, right: 0, width: 0, x: 0, y: 0, toJSON: () => ({}) }
    })
    await show()
    const handle = handleOf('Doors for the tabs')
    fireEvent.pointerDown(handle, { clientY: 600, pointerId: 1, button: 0 })
    fireEvent.pointerMove(handle, { clientY: 800, pointerId: 1 })
    expect(rowOf('Doors for the tabs').className).toContain('deck-list-row-dragging')
    expect(rowOf('Maybe a map screen').className).toContain('deck-list-row-drop-after')
    fireEvent.pointerUp(handle, { clientY: 800, pointerId: 1 })
    await waitFor(() => expect(api.postReorder).toHaveBeenCalledWith({ book: 'personal', parentId: 2, ids: [4, 5, 7, 6, 8] }))
    expect(rowOf('Doors for the tabs').className).not.toContain('deck-list-row-dragging')
  })

  it('asks for nothing when the row is let go where it was', async () => {
    vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function rect() {
      const id = Number(this.dataset?.rowId || 0)
      return { top: id * 100, height: 20, bottom: id * 100 + 20, left: 0, right: 0, width: 0, x: 0, y: 0, toJSON: () => ({}) }
    })
    await show()
    const handle = handleOf('Doors for the tabs')
    fireEvent.pointerDown(handle, { clientY: 610, pointerId: 1, button: 0 })
    fireEvent.pointerUp(handle, { clientY: 610, pointerId: 1 })
    expect(api.postReorder).not.toHaveBeenCalled()
  })

  it('tells the operator and reads the rows again when the backend refuses the order', async () => {
    api.postReorder.mockRejectedValue(new DeckApiError('deck_refused', 'not exactly the children', 409))
    await show()
    fireEvent.keyDown(handleOf('Doors for the tabs'), { key: 'ArrowUp' })
    expect((await screen.findByTestId('deck-reorder-failed')).textContent).toContain('deck_refused')
    await waitFor(() => expect(api.fetchItems).toHaveBeenCalledTimes(2))
  })
})
