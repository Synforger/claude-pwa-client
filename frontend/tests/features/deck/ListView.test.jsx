// @vitest-environment jsdom
//
// The list: every book's rows as one tree (a band for a goal, a card for a project with its tasks inside, a row for a task, its
// subtasks folded under it), the tier that holds a row as a tag at its right, a switch that narrows it to the open tab's tier, and a
// row put in a new place among its brothers by the keys or by the pointer.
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

const titleOf = (node) => node.querySelector('[data-testid="deck-list-title"]').textContent
const titles = () => screen.getAllByTestId('deck-list-row').map(titleOf)
const rowOf = (title) => screen.getAllByTestId('deck-list-row').find((node) => titleOf(node) === title)
const handleOf = (title) => within(rowOf(title)).getAllByTestId('deck-list-handle')[0]
const foldOf = (title) => within(rowOf(title)).getAllByTestId('deck-list-fold')[0]
const textOf = (title, testId) => within(rowOf(title)).getAllByTestId(testId)[0].textContent

const DEFAULT_TITLES = [
  'Ship Deck', 'Deck core', 'Tables and rules', 'Doors for the tabs', 'Maybe a map screen', 'Check the sample',
  'Deploy', 'Phone signing', 'Widget on the lock screen', 'Release notes', 'Mirror of an outside row',
  'Standing: deck tab', 'Questions to the operator', 'Spend on the extra seat?',
]
const DECK_TITLES = ['Ship Deck', 'Deck core', 'Tables and rules', 'Maybe a map screen', 'Check the sample']

// The open tab works in `tier` of the agent `agent_a`.
const openTab = (tier) => act(() => {
  setSessions([{ id: 'ses_a', title: 'work', created_at: 1, agent_id: 'agent_a', tier }])
  setActiveId('ses_a')
})

const respondWith = (items, links = [], advice = {}) => api.fetchItems.mockResolvedValue({
  ok: true, today: TODAY, books: [{ name: 'personal', items, links, health_advice: advice }],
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

describe('the tree', () => {
  it('shows each row once, from the goals down in the hand\'s order, under the book\'s name', async () => {
    await show()
    expect(screen.getByTestId('deck-list-book-name').textContent).toBe('Personal')
    expect(titles()).toEqual(DEFAULT_TITLES)
    expect(new Set(titles()).size).toBe(titles().length)
  })

  it('draws a project as a card with its tasks inside, and a goal as a band with its projects inside too, so its line runs down all it holds', async () => {
    await show()
    expect(rowOf('Deck core').contains(rowOf('Tables and rules'))).toBe(true)
    expect(rowOf('Deploy').contains(rowOf('Phone signing'))).toBe(true)
    expect(rowOf('Deck core').contains(rowOf('Phone signing'))).toBe(false)
    expect(rowOf('Ship Deck').contains(rowOf('Deck core'))).toBe(true)
    expect(rowOf('Ship Deck').contains(rowOf('Deploy'))).toBe(true)
    expect(rowOf('Ship Deck').contains(rowOf('Questions to the operator'))).toBe(false)
    expect(rowOf('Deck core').getAttribute('data-parent')).toBe('1')
  })

  it('names the four levels with tags that differ in words and in classes, the sub tag standing only on the head line of the subtasks', async () => {
    await show()
    fireEvent.click(foldOf('Tables and rules'))
    const head = within(rowOf('Tables and rules')).getAllByTestId('deck-list-level')
    const tags = [...['Ship Deck', 'Deck core'].map((title) => within(rowOf(title)).getAllByTestId('deck-list-level')[0]), ...head]
    expect(tags.map((tag) => tag.textContent)).toEqual(['Goal', 'PJ', 'Task', 'Sub'])
    expect(new Set(tags.map((tag) => tag.className)).size).toBe(4)
    expect(screen.getByTestId('deck-list-book').querySelectorAll('.deck-level-subtask')).toHaveLength(1)
    for (const title of ['Write the migration', 'Where do the books live?']) {
      expect(within(rowOf(title)).queryByTestId('deck-list-level')).toBeNull()
      expect(rowOf(title).className).toBe('deck-subtask')
    }
  })

  it('tells the tier that holds a row at its right, a question to the operator as theirs, and the owner of a project beside its title', async () => {
    await show()
    expect(textOf('Tables and rules', 'deck-list-tier-tag')).toBe('AP / Deck')
    expect(textOf('Doors for the tabs', 'deck-list-tier-tag')).toBe('AP / Client')
    expect(textOf('Deck core', 'deck-list-owner')).toBe('Owner AP / Deck')
    expect(textOf('Deploy', 'deck-list-owner')).toBe('Owner AP / Client')
    expect(textOf('Spend on the extra seat?', 'deck-list-assignee')).toBe('You')
    fireEvent.click(foldOf('Tables and rules'))
    expect(textOf('Where do the books live?', 'deck-list-assignee')).toBe('You')
    expect(textOf('Write the migration', 'deck-list-tier-tag')).toBe('AP / Deck')
  })

  it('names a tier with the agent in front only when the rows belong to more than one agent', async () => {
    await show()
    expect(textOf('Tables and rules', 'deck-list-tier-tag')).toBe('AP / Deck')
    cleanup()
    act(() => resetBoard())
    respondWith(PERSONAL_ITEMS.map((item) => (item.id === 10 ? { ...item, assignee: 'agent_b:tiers/Home' } : item)))
    await show()
    expect(textOf('Widget on the lock screen', 'deck-list-tier-tag')).toBe('agent_b · Home')
    expect(textOf('Tables and rules', 'deck-list-tier-tag')).toBe('agent_a · AP / Deck')
  })

  it('opens the subtasks of a task with the fold on their line, and folds them again', async () => {
    await show()
    fireEvent.click(foldOf('Tables and rules'))
    expect(titles()).toContain('Write the migration')
    expect(titles()).not.toContain('Name of the table')
    expect(rowOf('Tables and rules').contains(rowOf('Where do the books live?'))).toBe(true)
    fireEvent.click(foldOf('Tables and rules'))
    expect(titles()).not.toContain('Write the migration')
  })

  it('folds and opens a project the same way, a goal\'s projects going with it', async () => {
    await show()
    fireEvent.click(foldOf('Deck core'))
    expect(titles()).not.toContain('Tables and rules')
    fireEvent.click(foldOf('Ship Deck'))
    expect(titles()).toEqual(['Ship Deck', 'Standing: deck tab', 'Questions to the operator', 'Spend on the extra seat?'])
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
    expect(screen.getByTestId('deck-list').firstElementChild).toBe(screen.getByTestId('deck-outlook'))
  })

  it('says so when there is no row, and offers a new read when the rows cannot be read', async () => {
    api.fetchItems.mockResolvedValue({ ok: true, today: TODAY, books: [] })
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

describe('what each row shows', () => {
  it('shows a goal\'s term (its deadline), how many of its projects are done and its health', async () => {
    await show()
    expect(textOf('Ship Deck', 'deck-list-term')).toBe('Term 12/31')
    expect(textOf('Ship Deck', 'deck-list-goal-progress')).toBe('PJ 0 / 2 done')
    expect(textOf('Ship Deck', 'deck-list-health')).toBe('On track')
  })

  it('shows a project\'s done tasks over all of them as a bar and a number, its due day, and its health with Deck\'s advice where it differs', async () => {
    await show()
    const progress = within(rowOf('Deck core')).getAllByTestId('deck-list-progress')[0]
    expect([progress.textContent, progress.dataset.done, progress.dataset.total]).toEqual(['Tasks 1 / 5 done', '1', '5'])
    expect(textOf('Deck core', 'deck-list-due')).toBe('due 12/20')
    expect(textOf('Deploy', 'deck-list-health')).toBe('On track')
    expect(textOf('Deploy', 'deck-list-advice')).toBe('Deck advises: At risk')
    expect(within(rowOf('Deck core')).queryByTestId('deck-list-advice')).toBeNull()
  })

  it('shows what a project\'s leaves estimate and have spent, the leaves only', async () => {
    const withMoney = (id, extra) => PERSONAL_ITEMS.map((item) => (item.id === id ? { ...item, ...extra } : item))
    respondWith([
      ...withMoney(5, { estimate_head_usd: 50, estimate_children_usd: 50, estimate_hours: 50 }),
      sampleRow(30, 'subtask', 5, 4, 'Leaf one', { estimate_head_usd: 1, estimate_children_usd: 2, estimate_hours: 1, actual_head_usd: 0.5, actual_children_usd: 0.25 }),
      sampleRow(31, 'subtask', 5, 5, 'Leaf two', { estimate_head_usd: 3, estimate_children_usd: 6, estimate_hours: 2.5 }),
    ].map((item) => (item.id === 6 ? { ...item, estimate_head_usd: 2, estimate_hours: 1.5 } : item)))
    await show()
    expect(textOf('Deck core', 'deck-list-estimate')).toBe('Plan $14 · 5h')
    expect(textOf('Deck core', 'deck-list-actual')).toBe('Actual $0.75')
    expect(within(rowOf('Deploy')).queryByTestId('deck-list-totals')).toBeNull()
  })

  it('shows a task\'s state, its due day and its deadline apart, its marks and its labels', async () => {
    await show()
    expect(textOf('Doors for the tabs', 'deck-list-state')).toBe('To do')
    expect(textOf('Doors for the tabs', 'deck-list-due')).toBe('due 12/14')
    expect(textOf('Doors for the tabs', 'deck-list-deadline')).toBe('⚑ 12/14')
    expect(textOf('Doors for the tabs', 'deck-list-mark')).toBe('Due soon')
    expect(rowOf('Doors for the tabs').textContent).toContain('#backend')
    expect(rowOf('Doors for the tabs').querySelector('.deck-row-due-soon')).not.toBeNull()
  })

  it('draws a provisional row dashed with "Provisional (awaiting confirmation)", and no task row has a box that looks pressable', async () => {
    await show()
    expect(textOf('Maybe a map screen', 'deck-list-state')).toBe('Provisional (awaiting confirmation)')
    expect(rowOf('Maybe a map screen').className).toContain('deck-task-provisional')
    expect(document.querySelectorAll('.deck-box, input[type="checkbox"]:not(.deck-list-closed input)')).toHaveLength(0)
  })

  it('says what holds a task back: the rows it depends on that are not done, a book it waits for, and what a waiting task waits for', async () => {
    respondWith(PERSONAL_ITEMS, [
      { id: 1, kind: 'depends', item_id: 6, other_id: 5 },
      { id: 2, kind: 'depends', item_id: 11, other_id: 4 },
      { id: 3, kind: 'depends', item_id: 15, other_id: null, external_db: 'company' },
    ])
    await show()
    expect(textOf('Doors for the tabs', 'deck-list-blocker')).toBe('Waiting for: Tables and rules (AP / Deck)')
    expect(within(rowOf('Release notes')).queryByTestId('deck-list-blocker')).toBeNull()
    expect(textOf('Mirror of an outside row', 'deck-list-blocker')).toBe('Waiting for a row of the book company')
    expect(textOf('Phone signing', 'deck-list-blocker')).toBe('Waiting: the phone is on the desk')
    expect(within(rowOf('Tables and rules')).queryByTestId('deck-list-blocker')).toBeNull()
  })

  it('folds the subtasks into one line with their number, how many wait for the operator and the first question', async () => {
    await show()
    expect(textOf('Tables and rules', 'deck-list-count')).toBe('2 sub')
    expect(textOf('Tables and rules', 'deck-list-your-turn')).toBe('Your turn 1')
    expect(textOf('Tables and rules', 'deck-list-question')).toBe('“Where do the books live?”')
    expect(within(rowOf('Release notes')).queryByTestId('deck-list-count')).toBeNull()
  })

  it('shows "Standing" instead of a term and a progress on a standing goal and project', async () => {
    respondWith(PERSONAL_ITEMS.map((item) => (item.id === 20 || item.id === 21 ? { ...item, permanent_key: `standing-${item.id}` } : item)))
    await show()
    expect(textOf('Standing: deck tab', 'deck-list-standing')).toBe('Standing')
    expect(textOf('Questions to the operator', 'deck-list-standing')).toBe('Standing')
    expect(within(rowOf('Standing: deck tab')).queryByTestId('deck-list-goal-progress')).toBeNull()
  })
})

describe('the list narrowed to a tier', () => {
  it('shows every row and no switch when no tab is open', async () => {
    await show()
    expect(screen.queryByTestId('deck-list-scope')).toBeNull()
    expect(titles()).toEqual(DEFAULT_TITLES)
  })

  it('keeps the rows of the open tab\'s tier and the rows above them, those above drawn as the way, and the other tiers\' rows go', async () => {
    openTab('tiers/AP/tiers/Deck')
    await show()
    expect(screen.getByTestId('deck-list-scope-mine').textContent).toBe('AP / Deck and below')
    expect(screen.getByTestId('deck-list-scope-mine').getAttribute('aria-pressed')).toBe('true')
    expect(titles()).toEqual(DECK_TITLES)
    expect(rowOf('Ship Deck').getAttribute('data-way')).toBe('true')
    expect(rowOf('Deck core').getAttribute('data-way')).toBeNull()
    expect(rowOf('Tables and rules').getAttribute('data-way')).toBeNull()
  })

  it('takes the tiers below the open tab\'s tier in with it', async () => {
    openTab('tiers/AP')
    await show()
    expect(titles()).toEqual(DEFAULT_TITLES.filter((title) => !['Standing: deck tab', 'Questions to the operator', 'Spend on the extra seat?'].includes(title)))
  })

  it('shows every row again with "All", and narrows again with the tier', async () => {
    openTab('tiers/AP/tiers/Deck')
    await show()
    fireEvent.click(screen.getByTestId('deck-list-scope-all'))
    expect(titles()).toEqual(DEFAULT_TITLES)
    expect(screen.getByTestId('deck-list-scope-all').getAttribute('aria-pressed')).toBe('true')
    fireEvent.click(screen.getByTestId('deck-list-scope-mine'))
    expect(titles()).toEqual(DECK_TITLES)
  })

  it('says so when the tier holds no row', async () => {
    openTab('tiers/Home')
    render(<ListView />)
    expect(await screen.findByTestId('deck-list-none-shown')).toBeTruthy()
    expect(screen.queryAllByTestId('deck-list-row')).toEqual([])
  })
})

describe('the new place of a row', () => {
  it('moves a row up with the arrow key on its handle among the brothers on the screen, asking for the order of every child of the parent: hidden ones in place', async () => {
    api.postReorder.mockImplementation(answerFor(2))
    await show()
    fireEvent.keyDown(handleOf('Check the sample'), { key: 'ArrowUp' })
    await waitFor(() => expect(api.postReorder).toHaveBeenCalledWith({ book: 'personal', parentId: 2, ids: [4, 5, 6, 16, 7, 8] }))
    await waitFor(() => expect(titles().slice(1, 6)).toEqual(['Deck core', 'Tables and rules', 'Doors for the tabs', 'Check the sample', 'Maybe a map screen']))
  })

  it('moves a row among the brothers that are on the screen, so a row the tier leaves out keeps its place', async () => {
    api.postReorder.mockImplementation(answerFor(2))
    openTab('tiers/AP/tiers/Deck')
    await show()
    fireEvent.keyDown(handleOf('Tables and rules'), { key: 'ArrowDown' })
    await waitFor(() => expect(api.postReorder).toHaveBeenCalledWith({ book: 'personal', parentId: 2, ids: [4, 6, 7, 8, 5, 16] }))
  })

  it('does nothing at the top or the bottom of the brothers', async () => {
    api.postReorder.mockImplementation(answerFor(null))
    await show()
    fireEvent.keyDown(handleOf('Ship Deck'), { key: 'ArrowUp' })
    fireEvent.keyDown(handleOf('Standing: deck tab'), { key: 'ArrowDown' })
    expect(api.postReorder).not.toHaveBeenCalled()
  })

  it('moves a goal among the goals, and a project among the projects of its goal', async () => {
    const items = [
      sampleRow(1, 'goal', null, 1, 'First goal'), sampleRow(2, 'goal', null, 2, 'Second goal'),
      sampleRow(3, 'project', 1, 1, 'Under the first', { owner: TIER_DECK }), sampleRow(4, 'project', 1, 2, 'Also under the first', { owner: TIER_DECK }),
    ]
    respondWith(items)
    api.postReorder.mockImplementation(async ({ ids }) => ({ ok: true, items: ids.map((id, at) => ({ ...items.find((item) => item.id === id), position: at + 1 })) }))
    await show()
    fireEvent.keyDown(handleOf('Second goal'), { key: 'ArrowUp' })
    await waitFor(() => expect(api.postReorder).toHaveBeenCalledWith({ book: 'personal', parentId: null, ids: [2, 1] }))
    fireEvent.keyDown(handleOf('Also under the first'), { key: 'ArrowUp' })
    await waitFor(() => expect(api.postReorder).toHaveBeenCalledWith({ book: 'personal', parentId: 1, ids: [4, 3] }))
  })

  it('puts a row dragged by the pointer where it is let go, among the brothers by the middles of their rows', async () => {
    api.postReorder.mockImplementation(answerFor(2))
    // each row stands at a height of 100 times its id, 20 high
    vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function rect() {
      const id = Number(this.dataset?.rowId || 0)
      return { top: id * 100, height: 20, bottom: id * 100 + 20, left: 0, right: 0, width: 0, x: 0, y: 0, toJSON: () => ({}) }
    })
    await show()
    const handle = handleOf('Tables and rules')
    fireEvent.pointerDown(handle, { clientY: 500, pointerId: 1, button: 0 })
    fireEvent.pointerMove(handle, { clientY: 1700, pointerId: 1 })
    expect(rowOf('Tables and rules').className).toContain('deck-list-dragging')
    expect(rowOf('Check the sample').className).toContain('deck-list-drop-after')
    fireEvent.pointerUp(handle, { clientY: 1700, pointerId: 1 })
    await waitFor(() => expect(api.postReorder).toHaveBeenCalledWith({ book: 'personal', parentId: 2, ids: [4, 6, 7, 8, 16, 5] }))
    expect(rowOf('Check the sample').className).not.toContain('deck-list-drop-after')
  })

  it('asks for nothing when the row is let go where it was', async () => {
    vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function rect() {
      const id = Number(this.dataset?.rowId || 0)
      return { top: id * 100, height: 20, bottom: id * 100 + 20, left: 0, right: 0, width: 0, x: 0, y: 0, toJSON: () => ({}) }
    })
    await show()
    const handle = handleOf('Tables and rules')
    fireEvent.pointerDown(handle, { clientY: 510, pointerId: 1, button: 0 })
    fireEvent.pointerUp(handle, { clientY: 510, pointerId: 1 })
    expect(api.postReorder).not.toHaveBeenCalled()
  })

  it('tells the operator and reads the rows again when the backend refuses the order', async () => {
    api.postReorder.mockRejectedValue(new DeckApiError('deck_refused', 'not exactly the children', 409))
    await show()
    fireEvent.keyDown(handleOf('Check the sample'), { key: 'ArrowUp' })
    expect((await screen.findByTestId('deck-reorder-failed')).textContent).toContain('deck_refused')
    await waitFor(() => expect(api.fetchItems).toHaveBeenCalledTimes(2))
  })
})
