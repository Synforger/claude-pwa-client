// @vitest-environment jsdom
//
// Today: the rows to do today (due today or before, due within three days, or being done) from the top of the one list of what to do,
// each with its way from the goal, state and due day.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act, within } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchItems: vi.fn(), fetchOutlook: vi.fn() }))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))

import TodayView from '../../../src/features/deck/TodayView.jsx'
import { resetBoard } from '../../../src/features/deck/boardState.js'
import { DeckApiError } from '../../../src/features/deck/deckApi.js'
import { resetDeck } from '../../../src/features/deck/deckState.js'
import { setActiveId, setSessions } from '../../../src/state/sessions.js'
import { ITEMS_RESPONSE, OUTLOOK_RESPONSE } from './sampleBoard.js'

beforeEach(() => {
  api.fetchItems.mockResolvedValue(ITEMS_RESPONSE)
  api.fetchOutlook.mockResolvedValue(OUTLOOK_RESPONSE)
})

afterEach(() => {
  cleanup()
  act(() => { resetBoard(); resetDeck(); setSessions([]) })
  vi.resetAllMocks()
})

const tierNames = () => screen.getAllByTestId('deck-today-tier-name').map((node) => node.textContent)
const tierBlock = (name) => screen.getAllByTestId('deck-today-tier').find((node) => within(node).getByTestId('deck-today-tier-name').textContent === name)

describe('the rows to do today', () => {
  it('shows them in the order of the one list of what to do, with the way from the goal, the state and the due day', async () => {
    render(<TodayView />)
    await screen.findByTestId('deck-today-list')
    // the rows of one tier, in the order of the one list
    const deck = within(tierBlock('AP / Deck'))
    expect(deck.getAllByTestId('deck-today-title').map((node) => node.textContent)).toEqual(['Tables and rules', 'Write the migration', 'Where do the books live?'])
    const migration = deck.getAllByTestId('deck-today-row')[1]
    expect(within(migration).getByTestId('deck-today-way').textContent).toBe('Ship Deck › Deck core › Tables and rules')
    expect(within(migration).getByTestId('deck-today-state').textContent).toBe('Doing')
    expect(within(migration).queryByTestId('deck-today-due')).toBeNull()
    expect(within(deck.getAllByTestId('deck-today-row')[0]).getByTestId('deck-today-due').textContent).toBe('Due 2026-12-13')
    expect(screen.getByText('To do today (5)')).toBeTruthy()
  })

  it('cuts them into a group for each tier under its name, the tiers in the tree\'s order and the rows with no tier last', async () => {
    render(<TodayView />)
    await screen.findByTestId('deck-today-list')
    expect(tierNames()).toEqual(['AP / Client', 'AP / Deck', 'No tier'])
    expect(within(tierBlock('AP / Client')).getAllByTestId('deck-today-title').map((node) => node.textContent)).toEqual(['Doors for the tabs'])
    // a question to the operator stands in the tier of the task it was asked under; one under no tier at all stays in "no tier"
    expect(within(tierBlock('AP / Deck')).getByText('Where do the books live?')).toBeTruthy()
    expect(within(tierBlock('No tier')).getAllByTestId('deck-today-title').map((node) => node.textContent)).toEqual(['Spend on the extra seat?'])
  })

  it('puts the open tab\'s tier first, and does not repeat the tier on the rows', async () => {
    act(() => {
      setSessions([{ id: 'ses_a', title: 'work', created_at: 1, agent_id: 'agent_a', tier: 'tiers/AP/tiers/Deck' }])
      setActiveId('ses_a')
    })
    render(<TodayView />)
    await screen.findByTestId('deck-today-list')
    expect(tierNames()).toEqual(['AP / Deck', 'AP / Client', 'No tier'])
    expect(screen.queryByText('agent_a:tiers/AP/tiers/Deck')).toBeNull()
  })

  it('says so when nothing is to be done today', async () => {
    api.fetchItems.mockResolvedValue({ ok: true, today: '2026-12-12', books: [{ name: 'personal', items: [], links: [], health_advice: {} }] })
    render(<TodayView />)
    expect((await screen.findByTestId('deck-today-empty')).textContent).toBe('Nothing to do today')
  })

  it('offers a new read when the rows cannot be read', async () => {
    api.fetchItems.mockRejectedValueOnce(new DeckApiError('network', '', 0))
    render(<TodayView />)
    fireEvent.click(await screen.findByTestId('deck-retry'))
    await screen.findByTestId('deck-today-list')
    expect(screen.queryByTestId('deck-read-failure')).toBeNull()
  })
})
