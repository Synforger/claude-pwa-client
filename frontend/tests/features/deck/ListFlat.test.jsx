// @vitest-environment jsdom
//
// The list as a flat column: the tasks and the requests of the books in one column, each with the way down to it in small letters, in the order chosen over the whole and, when asked,
// under headings (the bands of days, the state, the tier, the milestone); the narrowing of the bar cuts it as it cuts the tree, and a press on [Tree] draws the tree again.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, screen, act, within } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchItems: vi.fn(), fetchOutlook: vi.fn(), postReorder: vi.fn(), postState: vi.fn(), patchItem: vi.fn() }))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))

import ListView from '../../../src/features/deck/ListView.jsx'
import { resetBoard } from '../../../src/features/deck/boardState.js'
import { resetDeck } from '../../../src/features/deck/deckState.js'
import { chooseDisplay } from '../../../src/features/deck/displayState.js'
import { resetFolds } from '../../../src/features/deck/foldState.js'
import { resetSeats } from '../../../src/features/deck/seatState.js'
import { chooseSort, resetSort } from '../../../src/features/deck/sortState.js'
import { chooseSplit } from '../../../src/features/deck/splitState.js'
import { setSessions } from '../../../src/state/sessions.js'
import { AGENT_NAMES, ITEMS_RESPONSE, OUTLOOK_RESPONSE, PERSONAL_ITEMS, TIER_CLIENT, TIER_DECK, TODAY, row } from './sampleBoard.js'

beforeEach(() => {
  act(() => chooseDisplay({ showProvisional: true }))
  act(() => chooseSort('list', { shape: 'flat' }))
  api.fetchItems.mockResolvedValue(ITEMS_RESPONSE)
  api.fetchOutlook.mockResolvedValue(OUTLOOK_RESPONSE)
})

afterEach(() => {
  cleanup()
  act(() => { resetBoard(); resetDeck(); resetFolds(); resetSeats(); resetSort(); setSessions([]) })
  vi.resetAllMocks()
})

async function show() {
  render(<ListView />)
  await screen.findByTestId('deck-flat')
}

const flatRows = () => screen.getAllByTestId('deck-flat-row')
const titleOf = (node) => node.querySelector('[data-testid="deck-list-title"]').textContent
const titles = () => flatRows().map(titleOf)
const rowOf = (title) => flatRows().find((node) => titleOf(node) === title)
const groupIds = () => screen.getAllByTestId('deck-flat-group').map((node) => node.getAttribute('data-group'))
const titlesOfGroup = (id) => within(screen.getAllByTestId('deck-flat-group').find((node) => node.getAttribute('data-group') === id)).getAllByTestId('deck-flat-row').map(titleOf)
const narrowTo = (tier) => act(() => chooseSplit({ tier: `below:agent_a:${tier}` }))

describe('the rows', () => {
  it('has each task and request once in one column, with no goal and no project among them: they are the way', async () => {
    await show()
    expect(titles()).toHaveLength(new Set(titles()).size)
    for (const way of ['Ship Deck', 'Deck core', 'Deploy', 'Standing: deck tab', 'Questions to the operator']) expect(titles()).not.toContain(way)
    for (const leaf of ['Tables and rules', 'Doors for the tabs', 'Write the migration', 'Spend on the extra seat?', 'Release notes', 'Maybe a map screen']) expect(titles()).toContain(leaf)
    expect(screen.queryByTestId('deck-list-book')).toBeNull()
  })

  it('writes the way down to a row over it, goal › project, and for a request the task above it as well', async () => {
    await show()
    const wayOf = (title) => within(rowOf(title)).getByTestId('deck-flat-way').textContent
    expect(wayOf('Tables and rules')).toBe('Ship Deck › Deck core')
    expect(wayOf('Write the migration')).toBe('Ship Deck › Deck core › Tables and rules')
    expect(wayOf('Spend on the extra seat?')).toBe('Standing: deck tab › Questions to the operator')
  })

  it('leaves out the rows that are done or cancelled until the bar asks for them, as the tree does', async () => {
    await show()
    expect(titles()).not.toContain('Write the plan')
    expect(titles()).not.toContain('Own calendar widget')
    cleanup()
    act(() => chooseDisplay({ showClosed: true }))
    await show()
    expect(titles()).toContain('Write the plan')
    expect(titles()).toContain('Own calendar widget')
  })

  it('has no handle that takes a place: the order is not the hand\'s, so no row has one to give', async () => {
    await show()
    const handles = screen.queryAllByTestId('deck-list-handle')
    expect(handles.every((handle) => handle.disabled)).toBe(true)
  })

  it('is cut by the tier the bar narrows to', async () => {
    await show()
    narrowTo('tiers/AP/tiers/Client')
    expect(titles()).toContain('Phone signing')
    expect(titles()).not.toContain('Tables and rules')
  })

  it('says there is no row when the books hold no task', async () => {
    api.fetchItems.mockResolvedValue({ ...ITEMS_RESPONSE, books: [{ name: 'personal', items: PERSONAL_ITEMS.filter((item) => item.level === 'goal'), links: [], health_advice: {} }] })
    render(<ListView />)
    expect(await screen.findByTestId('deck-list-none-shown')).toBeTruthy()
    expect(screen.queryByTestId('deck-flat')).toBeNull()
  })
})

describe('the order over the whole', () => {
  it('starts from the nearest day first under the bands of days: the day of the ⚑ deadline, a tie by what to do first, rows with no day last', async () => {
    await show()
    expect(groupIds()).toEqual(['band:soon', 'band:later', 'band:none'])
    expect(titlesOfGroup('band:soon')).toEqual(['Tables and rules', 'Where do the books live?', 'Doors for the tabs', 'Spend on the extra seat?'])
    expect(titlesOfGroup('band:later')).toEqual(['Release notes'])
  })

  it('writes the heading of a band with how many rows it holds', async () => {
    await show()
    const heading = screen.getAllByTestId('deck-sort-heading').find((node) => node.getAttribute('data-group') === 'band:soon')
    expect(heading.textContent).toBe('Within 3 days (4)')
  })

  it('puts the rows in the order chosen, over every row and not among brothers, with no heading when none is asked', async () => {
    act(() => chooseSort('list', { order: 'rank', group: 'none' }))
    await show()
    expect(groupIds()).toEqual(['all'])
    expect(screen.queryByTestId('deck-sort-heading')).toBeNull()
    expect(titles().slice(0, 4)).toEqual(['Tables and rules', 'Write the migration', 'Where do the books live?', 'Doors for the tabs'])
  })

  it('puts the rows of a state together under the state\'s name', async () => {
    act(() => chooseSort('list', { group: 'state' }))
    await show()
    expect(groupIds()).toEqual(['state:doing', 'state:todo', 'state:waiting', 'state:someday', 'state:provisional'])
    expect(titlesOfGroup('state:waiting')).toEqual(['Phone signing'])
  })

  it('puts the rows of a tier together, the tiers in the order of the tree and the rows of none last', async () => {
    act(() => chooseSort('list', { group: 'tier' }))
    await show()
    expect(groupIds()).toEqual([`tier:${TIER_CLIENT}`, `tier:${TIER_DECK}`, 'tier:'])
    expect(titlesOfGroup(`tier:${TIER_CLIENT}`)).toContain('Phone signing')
    expect(titlesOfGroup(`tier:${TIER_DECK}`)).toContain('Maybe a map screen')
    expect(titlesOfGroup('tier:')).toEqual(['Spend on the extra seat?'])
  })
})

describe('the milestones', () => {
  const ITEMS = [
    row(1, 'goal', null, 1, 'Ship'),
    row(2, 'project', 1, 1, 'Core', { owner: TIER_DECK }),
    row(3, 'project', 1, 2, 'Deploy', { owner: TIER_CLIENT }),
    row(4, 'task', 2, 1, 'Write', { assignee: TIER_DECK }),
    row(5, 'task', 3, 1, 'Sign', { assignee: TIER_CLIENT }),
    row(6, 'task', null, 9, 'Loose', { assignee: TIER_DECK }),
    row(30, 'milestone', null, 5, 'Release day', { owner: TIER_DECK, due: '2026-12-24', done_condition: 'the release is out' }),
  ]
  const LINKS = [{ id: 1, kind: 'milestone', item_id: 2, other_id: 30, external_db: null }]

  it('puts the rows of a project that works toward a milestone under it, and the others after', async () => {
    act(() => chooseSort('list', { group: 'milestone' }))
    api.fetchItems.mockResolvedValue({ ok: true, today: TODAY, agents: AGENT_NAMES, books: [{ name: 'personal', items: ITEMS, links: LINKS, health_advice: {} }] })
    await show()
    expect(groupIds()).toEqual(['milestone:30', 'milestone:'])
    expect(titlesOfGroup('milestone:30')).toEqual(['Write'])
    expect(titlesOfGroup('milestone:')).toEqual(expect.arrayContaining(['Sign', 'Loose']))
    expect(screen.getAllByTestId('deck-sort-heading')[0].textContent).toBe('Release day (1)')
  })
})

describe('back to the tree', () => {
  it('draws the tree under its goals again when the form is the tree, and keeps the order of the tree as it was', async () => {
    await show()
    cleanup()
    act(() => chooseSort('list', { shape: 'tree' }))
    render(<ListView />)
    await screen.findByTestId('deck-list-book')
    expect(screen.queryByTestId('deck-flat')).toBeNull()
    expect(screen.getAllByTestId('deck-list-row').map(titleOf)[0]).toBe('Ship Deck')
  })
})
