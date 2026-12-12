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
import { setActiveId, setSessions } from '../../../src/state/sessions.js'
import { ITEMS_RESPONSE, OUTLOOK_RESPONSE, PERSONAL_ITEMS, TIER_DECK, TODAY, row as sampleRow } from './sampleBoard.js'

beforeEach(() => {
  api.fetchItems.mockResolvedValue(ITEMS_RESPONSE)
  api.fetchOutlook.mockResolvedValue(OUTLOOK_RESPONSE)
})

afterEach(() => {
  cleanup()
  act(() => { resetBoard(); resetDeck(); setSessions([]) })
  vi.restoreAllMocks()
  vi.resetAllMocks()
})

const titleOf = (row) => row.querySelector('[data-testid="deck-list-title"]').firstChild.textContent
const tierNames = () => screen.getAllByTestId('deck-list-tier-name').map((node) => node.textContent)
const tierBlock = (name) => screen.getAllByTestId('deck-list-tier').find((node) => within(node).getByTestId('deck-list-tier-name').textContent === name)
const titles = (name) => within(tierBlock(name)).getAllByTestId('deck-list-title').map((node) => node.firstChild.textContent)
const rowOf = (name, title) => within(tierBlock(name)).getAllByTestId('deck-list-row').find((node) => titleOf(node) === title)
const handleOf = (name, title) => within(rowOf(name, title)).getByTestId('deck-list-handle')

const DECK = 'AP / Deck'
const CLIENT = 'AP / Client'
const NONE = 'No tier'

// The open tab works in `tier` of the agent `agent_a`.
const openTab = (tier) => act(() => {
  setSessions([{ id: 'ses_a', title: 'work', created_at: 1, agent_id: 'agent_a', tier }])
  setActiveId('ses_a')
})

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
  it('shows each book under its name and cut into the trees of its tiers, the goals first and the rows in the hand\'s order, the subtasks folded under their task', async () => {
    await show()
    expect(screen.getByTestId('deck-list-book-name').textContent).toBe('Personal')
    expect(tierNames()).toEqual([CLIENT, DECK, NONE])
    expect(titles(CLIENT)).toEqual([
      'Ship Deck', 'Deck core', 'Doors for the tabs', 'Deploy', 'Phone signing', 'Widget on the lock screen', 'Release notes', 'Mirror of an outside row',
    ])
    expect(titles(DECK)).toEqual(['Ship Deck', 'Deck core', 'Tables and rules', 'Maybe a map screen', 'Check the sample'])
    expect(titles(NONE)).toEqual(['Standing: deck tab', 'Questions to the operator', 'Spend on the extra seat?'])
    expect(within(rowOf(DECK, 'Tables and rules')).getByTestId('deck-list-count').textContent).toBe('2')
  })

  it('draws the rows above a tier\'s rows faint, as the way, and its own rows as they are', async () => {
    await show()
    expect(rowOf(DECK, 'Ship Deck').getAttribute('data-way')).toBe('true')
    expect(rowOf(DECK, 'Deck core').getAttribute('data-way')).toBeNull()
    expect(rowOf(DECK, 'Tables and rules').getAttribute('data-way')).toBeNull()
    expect(rowOf(CLIENT, 'Deck core').className).toContain('deck-list-row-way')
    expect(rowOf(NONE, 'Standing: deck tab').className).not.toContain('deck-list-row-way')
    expect(rowOf(DECK, 'Maybe a map screen').className).not.toContain('deck-list-row-way')
  })

  it('puts the open tab\'s tier first', async () => {
    openTab('tiers/AP/tiers/Deck')
    await show()
    expect(tierNames()).toEqual([DECK, CLIENT, NONE])
  })

  it('names a tier with the agent in front only when the rows belong to more than one agent', async () => {
    await show()
    expect(tierNames()).not.toContain('agent_a · AP / Deck')
    cleanup()
    act(() => resetBoard())
    const other = PERSONAL_ITEMS.map((item) => (item.id === 10 ? { ...item, assignee: 'agent_b:tiers/Home' } : item))
    api.fetchItems.mockResolvedValue({ ...ITEMS_RESPONSE, books: [{ ...ITEMS_RESPONSE.books[0], items: other }] })
    await show()
    expect(tierNames()).toEqual(['agent_a · AP / Client', 'agent_a · AP / Deck', 'agent_b · Home', NONE])
  })

  it('opens the subtasks of a task with its fold in that tree alone, and folds them again', async () => {
    await show()
    fireEvent.click(within(rowOf(DECK, 'Tables and rules')).getByTestId('deck-list-fold'))
    expect(titles(DECK)).toContain('Write the migration')
    expect(titles(DECK)).not.toContain('Name of the table')
    // a question to the operator under the task stands in the task's tier as a row of its own, not faint
    expect(titles(DECK)).toContain('Where do the books live?')
    expect(rowOf(DECK, 'Where do the books live?').getAttribute('data-way')).toBeNull()
    fireEvent.click(within(rowOf(DECK, 'Tables and rules')).getByTestId('deck-list-fold'))
    expect(titles(DECK)).not.toContain('Write the migration')
  })

  it('shows the state, the due day, the deadline, the marks and the labels of a row, and a person\'s name but not the tier that the heading names', async () => {
    await show()
    const row = rowOf(CLIENT, 'Doors for the tabs')
    expect(within(row).getByTestId('deck-list-state').textContent).toBe('To do')
    expect(within(row).getByTestId('deck-list-due').textContent).toBe('Due 2026-12-14')
    expect(within(row).getByTestId('deck-list-deadline').textContent).toBe('Deadline 2026-12-14')
    expect(within(row).queryByTestId('deck-list-assignee')).toBeNull()
    expect(within(row).getByTestId('deck-list-mark').textContent).toBe('Due soon')
    expect(row.textContent).toContain('#backend')
    expect(within(rowOf(CLIENT, 'Phone signing')).getByTestId('deck-list-mark').getAttribute('data-mark')).toBe('wait_has_condition')
    expect(within(rowOf(NONE, 'Spend on the extra seat?')).getByTestId('deck-list-assignee').textContent).toBe('You')
  })

  it('shows health and Deck\'s advice on a goal or a project only, the advice only where it differs from the owner\'s', async () => {
    await show()
    expect(within(rowOf(DECK, 'Ship Deck')).getByTestId('deck-list-health').textContent).toBe('On track')
    expect(within(rowOf(DECK, 'Ship Deck')).queryByTestId('deck-list-advice')).toBeNull()
    expect(within(rowOf(CLIENT, 'Deploy')).getByTestId('deck-list-health').textContent).toBe('On track')
    expect(within(rowOf(CLIENT, 'Deploy')).getByTestId('deck-list-advice').textContent).toBe('Deck advises: At risk')
    expect(within(rowOf(DECK, 'Tables and rules')).queryByTestId('deck-list-health')).toBeNull()
  })

  it('leaves done and cancelled rows out until asked', async () => {
    await show()
    expect(titles(DECK)).not.toContain('Own calendar widget')
    fireEvent.click(screen.getByTestId('deck-list-closed'))
    expect(titles(DECK)).toContain('Own calendar widget')
    expect(titles(DECK)).toContain('Write the plan')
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
  it('moves a row up with the arrow key on its handle among the brothers of its tree, asking for the order of every child of the parent: hidden ones and those of other tiers in place', async () => {
    api.postReorder.mockImplementation(answerFor(2))
    await show()
    fireEvent.keyDown(handleOf(DECK, 'Check the sample'), { key: 'ArrowUp' })
    await waitFor(() => expect(api.postReorder).toHaveBeenCalledWith({ book: 'personal', parentId: 2, ids: [4, 5, 6, 16, 7, 8] }))
    await waitFor(() => expect(titles(DECK)).toEqual(['Ship Deck', 'Deck core', 'Tables and rules', 'Check the sample', 'Maybe a map screen']))
  })

  it('moves a row among the brothers that stand in its tree only, so a row of another tier is not stepped over', async () => {
    api.postReorder.mockImplementation(answerFor(1))
    await show()
    fireEvent.keyDown(handleOf(DECK, 'Deck core'), { key: 'ArrowDown' })
    expect(api.postReorder).not.toHaveBeenCalled()
    fireEvent.keyDown(handleOf(CLIENT, 'Deploy'), { key: 'ArrowUp' })
    await waitFor(() => expect(api.postReorder).toHaveBeenCalledWith({ book: 'personal', parentId: 1, ids: [3, 2] }))
  })

  it('does nothing at the top or the bottom of the brothers', async () => {
    api.postReorder.mockImplementation(answerFor(null))
    await show()
    fireEvent.keyDown(handleOf(NONE, 'Standing: deck tab'), { key: 'ArrowUp' })
    fireEvent.keyDown(handleOf(NONE, 'Standing: deck tab'), { key: 'ArrowDown' })
    expect(api.postReorder).not.toHaveBeenCalled()
  })

  it('moves a goal among the goals that stand in its tree', async () => {
    const items = [
      sampleRow(1, 'goal', null, 1, 'First goal'), sampleRow(2, 'goal', null, 2, 'Second goal'),
      sampleRow(3, 'task', 1, 1, 'Under the first', { assignee: TIER_DECK }), sampleRow(4, 'task', 2, 1, 'Under the second', { assignee: TIER_DECK }),
    ]
    api.fetchItems.mockResolvedValue({ ok: true, today: TODAY, books: [{ name: 'personal', items, links: [], health_advice: {} }] })
    api.postReorder.mockImplementation(async ({ ids }) => ({ ok: true, items: ids.map((id, at) => ({ ...items.find((item) => item.id === id), position: at + 1 })) }))
    await show()
    fireEvent.keyDown(handleOf(DECK, 'Second goal'), { key: 'ArrowUp' })
    await waitFor(() => expect(api.postReorder).toHaveBeenCalledWith({ book: 'personal', parentId: null, ids: [2, 1] }))
  })

  it('puts a row dragged by the pointer where it is let go, among the brothers of its tree by the middles of their rows', async () => {
    api.postReorder.mockImplementation(answerFor(2))
    // each row stands at a height of 100 times its id, 20 high
    vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function rect() {
      const id = Number(this.dataset?.rowId || 0)
      return { top: id * 100, height: 20, bottom: id * 100 + 20, left: 0, right: 0, width: 0, x: 0, y: 0, toJSON: () => ({}) }
    })
    await show()
    const handle = handleOf(DECK, 'Tables and rules')
    fireEvent.pointerDown(handle, { clientY: 500, pointerId: 1, button: 0 })
    fireEvent.pointerMove(handle, { clientY: 1700, pointerId: 1 })
    expect(rowOf(DECK, 'Tables and rules').className).toContain('deck-list-row-dragging')
    expect(rowOf(DECK, 'Check the sample').className).toContain('deck-list-row-drop-after')
    fireEvent.pointerUp(handle, { clientY: 1700, pointerId: 1 })
    await waitFor(() => expect(api.postReorder).toHaveBeenCalledWith({ book: 'personal', parentId: 2, ids: [4, 6, 7, 8, 16, 5] }))
    expect(rowOf(DECK, 'Check the sample').className).not.toContain('deck-list-row-drop-after')
  })

  it('asks for nothing when the row is let go where it was', async () => {
    vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function rect() {
      const id = Number(this.dataset?.rowId || 0)
      return { top: id * 100, height: 20, bottom: id * 100 + 20, left: 0, right: 0, width: 0, x: 0, y: 0, toJSON: () => ({}) }
    })
    await show()
    const handle = handleOf(DECK, 'Tables and rules')
    fireEvent.pointerDown(handle, { clientY: 510, pointerId: 1, button: 0 })
    fireEvent.pointerUp(handle, { clientY: 510, pointerId: 1 })
    expect(api.postReorder).not.toHaveBeenCalled()
  })

  it('tells the operator and reads the rows again when the backend refuses the order', async () => {
    api.postReorder.mockRejectedValue(new DeckApiError('deck_refused', 'not exactly the children', 409))
    await show()
    fireEvent.keyDown(handleOf(DECK, 'Check the sample'), { key: 'ArrowUp' })
    expect((await screen.findByTestId('deck-reorder-failed')).textContent).toContain('deck_refused')
    await waitFor(() => expect(api.fetchItems).toHaveBeenCalledTimes(2))
  })
})
