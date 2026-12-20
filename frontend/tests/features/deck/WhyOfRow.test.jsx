// @vitest-environment jsdom
//
// The why of a row on the opened card of "your turn": where the row came from (a link the operator presses: the conversation it was asked in, or the address of the
// meeting or thread), its purpose when it is the row above's, and whom it is for (the operator named for a book of their own). A row from a backend that sends no why
// draws none of the three.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act } from '@testing-library/react'

const api = vi.hoisted(() => ({
  fetchYourTurn: vi.fn(), postAnswer: vi.fn(), postConfirm: vi.fn(), postOpenTab: vi.fn(), postOpenRowConversation: vi.fn(), postDecideProposal: vi.fn(), postConfirmEntry: vi.fn(),
  postOpenProposalConversation: vi.fn(), fetchChanges: vi.fn(), postSeenChanges: vi.fn(), patchItem: vi.fn(), postState: vi.fn(), postReorder: vi.fn(), fetchItems: vi.fn(),
}))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))

import YourTurn from '../../../src/features/deck/YourTurn.jsx'
import { applyDeckFrame, resetDeck } from '../../../src/features/deck/deckState.js'
import { resetBoard } from '../../../src/features/deck/boardState.js'
import { resetSeats } from '../../../src/features/deck/seatState.js'
import { chooseSort, resetSort } from '../../../src/features/deck/sortState.js'
import { setOverlay } from '../../../src/state/ui.js'
import { setSessions } from '../../../src/state/sessions.js'
import { FORM_QUESTION, SAMPLE_RESPONSE } from './sampleYourTurn.js'

const WHY = { origin: '/?ses=ses_deck&at=2026-12-21T03%3A36%3A00%2B09%3A00', purpose: 'so the team can look the records up', for_whom: 'the lead', from_above: ['purpose', 'for_whom'], for_whom_is_operator: false }
const withWhy = (why) => ({ ...FORM_QUESTION, item: { ...FORM_QUESTION.item, why } })

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['Date'] })
  vi.setSystemTime(new Date('2026-12-21T10:00:00'))
  api.fetchChanges.mockResolvedValue({ ok: true, changes: [] })
  api.fetchItems.mockResolvedValue({ ok: true, today: '2026-12-21', books: [], machines: [], peer_machines: [], peer_unreachable: [], peer_down: {} })
  setSessions([{ id: 'tab-deck', title: 'Deck tab', created_at: 1 }])
  act(() => applyDeckFrame({ revisions: { personal: 1 }, your_turn: 2 }))
  act(() => chooseSort('turn', { group: 'none' }))
})

afterEach(() => {
  cleanup()
  act(() => { resetDeck(); resetBoard(); resetSeats(); resetSort(); setOverlay('deck', false); setSessions([]) })
  vi.resetAllMocks()
  vi.useRealTimers()
})

async function opened(entry) {
  api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, open: [entry], proposals: [] })
  render(<YourTurn />)
  await screen.findByTestId('deck-group-open')
  const row = screen.getAllByTestId('deck-row').find((one) => one.textContent.includes('Move the conversation records'))
  fireEvent.click(row.querySelector('[data-testid="deck-row-toggle"]'))
  return row.querySelector('[data-testid="deck-row-drawer"]')
}
const textOf = (drawer, testid) => drawer.querySelector(`[data-testid="${testid}"]`)?.textContent

describe('the why on the opened card of a row', () => {
  it('says where the row came from as a link that opens the conversation, its purpose and whom it is for, each marked when it is the row above\'s', async () => {
    const drawer = await opened(withWhy(WHY))
    const link = drawer.querySelector('[data-testid="deck-drawer-origin-link"]')
    expect(link.getAttribute('href')).toBe(WHY.origin)
    expect(link.textContent).toBe('The conversation this row was asked in (12/21 03:36)')
    expect(textOf(drawer, 'deck-drawer-purpose')).toBe('Purposeso the team can look the records up (from the row above)')
    expect(textOf(drawer, 'deck-drawer-for-whom')).toBe('For whomthe lead (from the row above)')
  })

  it('names the operator for a book of their own that names no one, and shows an origin that is no address as it was written', async () => {
    const drawer = await opened(withWhy({ origin: 'the minutes of Monday', purpose: null, for_whom: null, from_above: [], for_whom_is_operator: true }))
    expect(textOf(drawer, 'deck-drawer-origin')).toBe('Came fromthe minutes of Monday')
    expect(drawer.querySelector('[data-testid="deck-drawer-origin-link"]')).toBeNull()
    expect(textOf(drawer, 'deck-drawer-for-whom')).toBe('For whomYou')
  })

  it('draws none of the three for a row of a backend that sends no why', async () => {
    const drawer = await opened(FORM_QUESTION)
    for (const name of ['origin', 'purpose', 'for-whom']) expect(drawer.querySelector(`[data-testid="deck-drawer-${name}"]`)).toBeNull()
  })
})
