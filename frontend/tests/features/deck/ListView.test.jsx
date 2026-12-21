// @vitest-environment jsdom
//
// The list: every book's rows as one tree (a band for a goal, a card for a project with its tasks inside, a row for a task, its
// subtasks folded under it), the tier that holds a row as a tag at its right, the narrowing and the order the bar of the task seat chose
// (here set straight in seatState.js; the bar itself is tried in TaskSeat.test.jsx), a row put in a new place among its brothers by the keys or by the pointer, and the
// two things the operator writes from it: closing a goal and moving a deadline.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act, waitFor, within } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchItems: vi.fn(), fetchOutlook: vi.fn(), postReorder: vi.fn(), postState: vi.fn(), patchItem: vi.fn() }))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))

import ListView from '../../../src/features/deck/ListView.jsx'
import { resetBoard } from '../../../src/features/deck/boardState.js'
import { DeckApiError } from '../../../src/features/deck/deckApi.js'
import { applyDeckFrame, resetDeck } from '../../../src/features/deck/deckState.js'
import { resetFolds } from '../../../src/features/deck/foldState.js'
import { chooseDisplay } from '../../../src/features/deck/displayState.js'
import { TURN_PROPOSALS, getSnapshot as getSeats, resetSeats } from '../../../src/features/deck/seatState.js'
import { HAND, RANK } from '../../../src/features/deck/sortData.js'
import { chooseSort, resetSort } from '../../../src/features/deck/sortState.js'
import { chooseSplit } from '../../../src/features/deck/splitState.js'
import { setSessions } from '../../../src/state/sessions.js'
import { AGENT_NAMES, ITEMS_RESPONSE, OUTLOOK_RESPONSE, PERSONAL_ITEMS, TIER_DECK, TODAY, row as sampleRow } from './sampleBoard.js'
import { PROVISIONAL_GOAL, REAL_GOAL, REAL_ITEMS_RESPONSE, STANDING_GOAL, STANDING_PROJECT, WAITING } from './sampleRealBoard.js'
import { expectButtonsZoom, keep, kept, percentOf, useDeviceStorage } from './zoomAssert.js'

beforeEach(() => {
  // The provisional rows are left out unless the bar asks for them; most of what is tried here is about the rows with them in.
  act(() => chooseDisplay({ showProvisional: true }))
  // The list starts from the order of what to do first; what is tried here is mostly about the hand's order, so it is chosen.
  act(() => chooseSort('list', { order: HAND }))
  api.fetchItems.mockResolvedValue(ITEMS_RESPONSE)
  api.fetchOutlook.mockResolvedValue(OUTLOOK_RESPONSE)
})

afterEach(() => {
  cleanup()
  act(() => { resetBoard(); resetDeck(); resetFolds(); resetSeats(); resetSort(); setSessions([]) })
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

// The bar of the task seat narrows the list to `tier` of the agent `agent_a` and the tiers below it.
const narrowTo = (tier) => act(() => chooseSplit({ tier: `below:agent_a:${tier}` }))

const respondWith = (items, links = [], advice = {}) => api.fetchItems.mockResolvedValue({
  ok: true, today: TODAY, agents: AGENT_NAMES, books: [{ name: 'personal', items, links, health_advice: advice }],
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
    expect(screen.getByTestId('deck-list-book-name').textContent).toMatch(/^Personal/)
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
    expect(tags.map((tag) => tag.textContent)).toEqual(['Theme', 'PJ', 'Task', 'Request'])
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
    expect(screen.getAllByTestId('deck-list-owner')[0].getAttribute('title')).toBe('AP / Deck')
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
    expect(textOf('Widget on the lock screen', 'deck-list-tier-tag')).toBe('Beta · Home')
    expect(textOf('Tables and rules', 'deck-list-tier-tag')).toBe('Alpha · AP / Deck')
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
    act(() => chooseDisplay({ closedMode: 'flow', showCancelled: true }))
    expect(titles()).toContain('Own calendar widget')
    expect(titles()).toContain('Write the plan')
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

describe('the rows the tree keeps out and the look of a done row', () => {
  it('says under a project how many done and cancelled rows it keeps out, and beside the name of the book what the tree is made of', async () => {
    await show()
    expect(screen.getAllByTestId('deck-list-hidden-note').map((node) => node.textContent)).toEqual(['1 done, 1 cancelled hidden'])
    expect(within(rowOf('Deck core')).getAllByTestId('deck-list-hidden-note')).toHaveLength(1)
    expect(screen.getByTestId('deck-list-book-note').textContent).toBe('Tree of themes › PJs › tasks · done and cancelled are hidden')
  })

  it('draws no note when nothing is kept out', async () => {
    act(() => chooseDisplay({ closedMode: 'flow', showCancelled: true }))
    await show()
    expect(screen.queryAllByTestId('deck-list-hidden-note')).toHaveLength(0)
    expect(screen.getByTestId('deck-list-book-note').textContent).toBe('Tree of themes › PJs › tasks')
  })

  it('greys the title of a done or cancelled row and says the day it was done, the name tag staying as it is', async () => {
    act(() => chooseDisplay({ closedMode: 'flow', showCancelled: true }))
    await show()
    const done = rowOf('Write the plan')
    expect(done.className).toContain('deck-list-closed')
    expect(rowOf('Own calendar widget').className).toContain('deck-list-closed')
    expect(rowOf('Tables and rules').className).not.toContain('deck-list-closed')
    expect(textOf('Write the plan', 'deck-list-state')).toBe('Done 12/10')
    expect(within(done).getByTestId('deck-list-level').textContent).toBe('Task')
  })
})

describe('what each row shows', () => {
  const GIVEN = (done, total, extra = {}) => ({ done, total, doing: 0, waiting: 0, todo: total - done, estimate_pct: null, actual_pct: null, ...extra })
  const withFields = (fields) => PERSONAL_ITEMS.map((item) => (fields[item.id] ? { ...item, ...fields[item.id] } : item))

  it('shows a goal\'s term (its deadline), how far its projects have come and the state Deck derived from them', async () => {
    respondWith(withFields({ 1: { derived_state: 'doing', progress: GIVEN(1, 2) } }))
    await show()
    expect(textOf('Ship Deck', 'deck-list-term')).toBe('Term 12/31')
    expect(textOf('Ship Deck', 'deck-list-goal-progress')).toBe('PJ 1 / 2 done')
    expect(within(rowOf('Ship Deck')).getAllByTestId('deck-list-derived-state')[0].dataset.state).toBe('doing')
    expect(within(rowOf('Ship Deck')).queryByTestId('deck-list-health')).toBeNull()
  })

  it('counts a goal\'s projects and a project\'s tasks itself for a row that carries no progress', async () => {
    await show()
    expect(textOf('Ship Deck', 'deck-list-goal-progress')).toBe('PJ 0 / 2 done')
    const progress = within(rowOf('Deck core')).getAllByTestId('deck-list-progress')[0]
    expect([progress.textContent, progress.dataset.done, progress.dataset.total]).toEqual(['Tasks 1 / 5 done', '1', '5'])
    expect(textOf('Deck core', 'deck-list-due')).toBe('due 12/20')
  })

  it('shows a project\'s tasks done over all of them with the estimate and its actual, and how it is going only when it is at risk or late, with the reasons for a tooltip', async () => {
    respondWith(withFields({
      2: { derived_state: 'doing', progress: GIVEN(1, 5, { estimate_pct: 14, actual_pct: 0.75 }), situation: { level: 'on_track', why: [] } },
      3: { derived_state: 'todo', progress: GIVEN(0, 4), situation: { level: 'late', why: ['Release notes is past its day'] } },
    }))
    await show()
    expect(textOf('Deck core', 'deck-list-project-progress')).toBe('Tasks 1 / 5 done')
    expect(textOf('Deck core', 'deck-list-totals')).toBe('Estimate 14.00% of which actual 0.75%')
    expect(within(rowOf('Deck core')).queryByTestId('deck-list-situation')).toBeNull()
    const late = within(rowOf('Deploy')).getAllByTestId('deck-list-situation')[0]
    expect([late.textContent, late.dataset.level, late.title]).toEqual(['Late', 'late', 'Release notes is past its day'])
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
    expect(textOf('Tables and rules', 'deck-list-count')).toBe('Requests: 2')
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
  it('shows every row when nothing is chosen, whatever tab is open', async () => {
    act(() => setSessions([{ id: 'ses_a', title: 'work', created_at: 1, agent_id: 'agent_a', tier: 'tiers/AP/tiers/Deck' }]))
    await show()
    expect(titles()).toEqual(DEFAULT_TITLES)
  })

  it('keeps the rows of the chosen tier and the rows above them, those above drawn as the way, and the other tiers\' rows go', async () => {
    narrowTo('tiers/AP/tiers/Deck')
    await show()
    expect(titles()).toEqual(DECK_TITLES)
    expect(rowOf('Ship Deck').getAttribute('data-way')).toBe('true')
    expect(rowOf('Deck core').getAttribute('data-way')).toBeNull()
    expect(rowOf('Tables and rules').getAttribute('data-way')).toBeNull()
  })

  it('takes the tiers below the chosen tier in with it', async () => {
    narrowTo('tiers/AP')
    await show()
    expect(titles()).toEqual(DEFAULT_TITLES.filter((title) => !['Standing: deck tab', 'Questions to the operator', 'Spend on the extra seat?'].includes(title)))
  })

  it('shows every row again when "all" is chosen, and narrows again with the tier', async () => {
    narrowTo('tiers/AP/tiers/Deck')
    await show()
    act(() => chooseSplit({ tier: 'all' }))
    expect(titles()).toEqual(DEFAULT_TITLES)
    narrowTo('tiers/AP/tiers/Deck')
    expect(titles()).toEqual(DECK_TITLES)
  })

  it('shows every row for a tier no row stands in any more', async () => {
    narrowTo('tiers/Home')
    await show()
    expect(titles()).toEqual(DEFAULT_TITLES)
  })
})

describe('a goal that holds only proposals', () => {
  // The provisional rows are left out, and the goal would look empty: a line under its band says how many proposals wait and goes to them.
  const PROPOSED = [
    sampleRow(1, 'goal', null, 1, 'Empty looking goal'),
    sampleRow(2, 'project', 1, 1, 'Proposed project', { state: 'provisional' }),
    sampleRow(3, 'task', 2, 1, 'Proposed task', { state: 'provisional' }),
    sampleRow(4, 'goal', null, 2, 'Goal with a row'),
    sampleRow(5, 'project', 4, 1, 'Real project'),
    sampleRow(6, 'project', 4, 2, 'Proposed too', { state: 'provisional' }),
  ]

  it('has a line "提案 N 件 ›" under its band, and none under a goal that holds a confirmed row', async () => {
    act(() => chooseDisplay({ showProvisional: false }))
    respondWith(PROPOSED)
    await show()
    const lines = screen.getAllByTestId('deck-list-goal-proposals')
    expect(lines).toHaveLength(1)
    expect(lines[0].textContent).toBe('2 proposals ›')
    expect(rowOf('Empty looking goal').contains(lines[0])).toBe(true)
  })

  it('goes to the proposals of Your turn when it is pressed', async () => {
    act(() => chooseDisplay({ showProvisional: false }))
    respondWith(PROPOSED)
    await show()
    fireEvent.click(screen.getByTestId('deck-list-goal-proposals'))
    expect(getSeats().pane).toBe('your_turn')
    expect(getSeats().turnView).toBe(TURN_PROPOSALS)
  })

  it('is not drawn when the bar shows the provisional rows: the goal is not empty then', async () => {
    respondWith(PROPOSED)
    await show()
    expect(screen.queryByTestId('deck-list-goal-proposals')).toBeNull()
  })
})

describe('the order', () => {
  // The rows that have a place in the backend's one order (`rank`) come first among their brothers, in that order; the rest follow in the hand's order.
  it('puts a row of a better rank before one the operator put first', async () => {
    respondWith(PERSONAL_ITEMS.map((item) => (item.id === 6 ? { ...item, position: 0 } : item)))
    await show()
    expect(titles().slice(2, 4)).toEqual(['Doors for the tabs', 'Tables and rules'])
    act(() => chooseSort('list', { order: RANK }))
    expect(titles().slice(2, 4)).toEqual(['Tables and rules', 'Doors for the tabs'])
  })

  it('stops the drag handles when the order is not the hand\'s, and a key on a handle then asks for nothing', async () => {
    api.postReorder.mockImplementation(answerFor(2))
    await show()
    expect(handleOf('Tables and rules').disabled).toBe(false)
    act(() => chooseSort('list', { order: RANK }))
    expect(handleOf('Tables and rules').disabled).toBe(true)
    fireEvent.keyDown(handleOf('Tables and rules'), { key: 'ArrowDown' })
    expect(api.postReorder).not.toHaveBeenCalled()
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
    narrowTo('tiers/AP/tiers/Deck')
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

describe('a notebook in the shape of the operator\'s: every working row stands under the standing goal', () => {
  it('opens on the real goals, with the standing goal after them (open, as any goal is), so that the errands are not a wall in front of them', async () => {
    api.fetchItems.mockResolvedValue(REAL_ITEMS_RESPONSE)
    render(<ListView />)
    const books = await screen.findAllByTestId('deck-list-book')
    const own = (book) => [...book.querySelectorAll('[data-testid="deck-list-row"]')].map(titleOf)
    expect(own(books[0]).filter((title) => [STANDING_GOAL, REAL_GOAL, PROVISIONAL_GOAL].includes(title))).toEqual([REAL_GOAL, PROVISIONAL_GOAL, STANDING_GOAL])
    // the standing goal is open and its rows follow it: the last of the goals is the one the first goal's own rows do not reach
    expect(own(books[0]).indexOf(STANDING_GOAL)).toBeGreaterThan(own(books[0]).indexOf(PROVISIONAL_GOAL))
    expect(own(books[1]).slice(0, 3)).toEqual([STANDING_GOAL, STANDING_PROJECT, WAITING])
  })
})

describe('closing a goal', () => {
  const GOALS = [
    sampleRow(1, 'goal', null, 1, 'Ship Deck', { deadline: '2026-12-31', deadline_with: 'the customer', done_condition: 'Deck is the only place of the tasks' }),
    sampleRow(2, 'goal', null, 2, 'Old goal', { state: 'done' }),
    sampleRow(3, 'goal', null, 3, 'Standing', { permanent_key: 'waiting' }),
  ]
  const openClose = async () => {
    respondWith(GOALS)
    await show()
    fireEvent.click(within(rowOf('Ship Deck')).getByTestId('deck-goal-close-open'))
    return screen.getByTestId('deck-goal-close')
  }

  it('has a ⋯ on an open goal only, and says what the goal has to reach to be done', async () => {
    act(() => chooseDisplay({ closedMode: 'flow', showCancelled: true }))
    respondWith(GOALS)
    await show()
    expect(within(rowOf('Ship Deck')).getAllByTestId('deck-goal-close-open')).toHaveLength(1)
    expect(within(rowOf('Old goal')).queryByTestId('deck-goal-close-open')).toBeNull()
    expect(within(rowOf('Standing')).queryByTestId('deck-goal-close-open')).toBeNull()
  })

  it('marks the goal done without a reason, as the operator, and reads the board again', async () => {
    api.postState.mockResolvedValue({ ok: true })
    const dialog = await openClose()
    expect(within(dialog).getByTestId('deck-goal-close-condition').textContent).toBe('Aim: Deck is the only place of the tasks')
    expect(within(dialog).getByTestId('deck-goal-close-reason').disabled).toBe(true)
    fireEvent.click(within(dialog).getByTestId('deck-goal-close-submit'))
    await waitFor(() => expect(api.postState).toHaveBeenCalledWith({ book: 'personal', id: 1, to: 'done' }))
    await waitFor(() => expect(screen.queryByTestId('deck-goal-close')).toBeNull())
    expect(api.fetchItems).toHaveBeenCalledTimes(2)
  })

  it('cancels the goal only with a reason in a line, and sends the reason trimmed', async () => {
    api.postState.mockResolvedValue({ ok: true })
    const dialog = await openClose()
    fireEvent.click(within(dialog).getByTestId('deck-goal-close-cancelled'))
    const submit = within(dialog).getByTestId('deck-goal-close-submit')
    expect(submit.disabled).toBe(true)
    fireEvent.change(within(dialog).getByTestId('deck-goal-close-reason'), { target: { value: '  no longer wanted ' } })
    expect(submit.disabled).toBe(false)
    fireEvent.click(submit)
    await waitFor(() => expect(api.postState).toHaveBeenCalledWith({ book: 'personal', id: 1, to: 'cancelled', reason: 'no longer wanted' }))
  })

  it('keeps the window open with the reasons when the backend refuses, and writes nothing else', async () => {
    api.postState.mockRejectedValue(new DeckApiError('deck_refused', 'refused', 409, ['already_in_state', 'move_not_allowed:done>cancelled']))
    const dialog = await openClose()
    fireEvent.click(within(dialog).getByTestId('deck-goal-close-submit'))
    const refused = await screen.findByTestId('deck-row-refused')
    expect(refused.textContent).toContain('It is already in that state')
    expect(refused.textContent).toContain('Deck refused: move_not_allowed:done>cancelled')
    expect(screen.getByTestId('deck-goal-close')).toBeTruthy()
    fireEvent.click(screen.getByTestId('deck-row-back'))
    expect(screen.queryByTestId('deck-goal-close')).toBeNull()
  })
})

describe('moving a deadline', () => {
  const ROWS = [
    sampleRow(1, 'goal', null, 1, 'Ship Deck', { deadline: '2026-12-31', deadline_with: 'the customer', due: '2026-12-28' }),
    sampleRow(2, 'project', 1, 1, 'Deck core', { deadline: '2026-12-25', deadline_with: 'myself' }),
    sampleRow(3, 'task', 2, 1, 'Doors for the tabs', { deadline: '2026-12-24', deadline_with: 'the customer', due: '2026-12-20' }),
    sampleRow(4, 'task', 2, 2, 'Plain task', { due: '2026-12-21' }),
  ]
  const openDeadline = async (title) => {
    respondWith(ROWS)
    await show()
    fireEvent.click(within(rowOf(title)).getAllByTestId('deck-list-deadline')[0])
    return screen.getByTestId('deck-deadline-edit')
  }

  it('is pressed on a goal, a project and a task, opens on the deadline and the person it was promised to, and a row with no deadline has nothing to press', async () => {
    const dialog = await openDeadline('Doors for the tabs')
    expect(within(dialog).getByTestId('deck-deadline-day').value).toBe('2026-12-24')
    expect(within(dialog).getByTestId('deck-deadline-who').value).toBe('the customer')
    cleanup()
    for (const title of ['Ship Deck', 'Deck core']) {
      respondWith(ROWS)
      await show()
      expect(within(rowOf(title)).getAllByRole('button', { name: /deadline/i }).length).toBeGreaterThan(0)
      cleanup()
    }
    respondWith(ROWS)
    await show()
    expect(within(rowOf('Plain task')).queryByTestId('deck-list-deadline')).toBeNull()
  })

  it('writes the day and whom it was promised to, and asks for both before it can be saved', async () => {
    api.patchItem.mockResolvedValue({ ok: true })
    const dialog = await openDeadline('Doors for the tabs')
    const save = within(dialog).getByTestId('deck-deadline-save')
    fireEvent.change(within(dialog).getByTestId('deck-deadline-who'), { target: { value: '  ' } })
    expect(save.disabled).toBe(true)
    fireEvent.change(within(dialog).getByTestId('deck-deadline-who'), { target: { value: ' the board ' } })
    fireEvent.change(within(dialog).getByTestId('deck-deadline-day'), { target: { value: '2026-12-27' } })
    fireEvent.click(save)
    await waitFor(() => expect(api.patchItem).toHaveBeenCalledWith({ book: 'personal', id: 3, changes: { deadline: '2026-12-27', deadline_with: 'the board' } }))
    await waitFor(() => expect(screen.queryByTestId('deck-deadline-edit')).toBeNull())
  })

  it('takes the deadline off, and the person it was promised to with it', async () => {
    api.patchItem.mockResolvedValue({ ok: true })
    const dialog = await openDeadline('Deck core')
    fireEvent.click(within(dialog).getByTestId('deck-deadline-remove'))
    await waitFor(() => expect(api.patchItem).toHaveBeenCalledWith({ book: 'personal', id: 2, changes: { deadline: null, deadline_with: null } }))
  })

  it('says why when the backend refuses, and keeps the window', async () => {
    api.patchItem.mockRejectedValue(new DeckApiError('deck_refused', 'refused', 400, ['deadline_with_required']))
    const dialog = await openDeadline('Deck core')
    fireEvent.click(within(dialog).getByTestId('deck-deadline-save'))
    expect((await screen.findByTestId('deck-row-refused')).textContent).toBe('Say whom the deadline was promised to')
    expect(screen.getByTestId('deck-deadline-edit')).toBeTruthy()
  })
})

describe('the zoom', () => {
  useDeviceStorage()

  it('has its buttons at the right over the rows and a zoom of its own, kept for the tree and not for the table or the gantt', async () => {
    keep({ table: 0.5, gantt: 2 })
    await show()
    expect(screen.getByTestId('deck-list').className).toContain('deck-zoom-body')
    expect(percentOf('tree')).toBe('100%')
    await expectButtonsZoom('tree')
    fireEvent.click(screen.getByTestId('deck-zoom-out'))
    await waitFor(() => expect(kept()).toEqual({ table: 0.5, gantt: 2, tree: 0.8 }))
  })
})