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
import { ITEMS_RESPONSE, OUTLOOK_RESPONSE } from './sampleBoard.js'

beforeEach(() => {
  api.fetchItems.mockResolvedValue(ITEMS_RESPONSE)
  api.fetchOutlook.mockResolvedValue(OUTLOOK_RESPONSE)
})

afterEach(() => {
  cleanup()
  act(() => { resetBoard(); resetDeck() })
  vi.resetAllMocks()
})

describe('the rows to do today', () => {
  it('shows them in the order of the one list of what to do, with the way from the goal, the state and the due day', async () => {
    render(<TodayView />)
    await screen.findByTestId('deck-today-list')
    expect(screen.getAllByTestId('deck-today-title').map((node) => node.textContent)).toEqual([
      'Tables and rules', 'Write the migration', 'Where do the books live?', 'Doors for the tabs', 'Spend on the extra seat?',
    ])
    const migration = screen.getAllByTestId('deck-today-row')[1]
    expect(within(migration).getByTestId('deck-today-way').textContent).toBe('Ship Deck › Deck core › Tables and rules')
    expect(within(migration).getByTestId('deck-today-state').textContent).toBe('Doing')
    expect(within(migration).queryByTestId('deck-today-due')).toBeNull()
    expect(within(screen.getAllByTestId('deck-today-row')[0]).getByTestId('deck-today-due').textContent).toBe('Due 2026-12-13')
    expect(screen.getByText('To do today (5)')).toBeTruthy()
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
