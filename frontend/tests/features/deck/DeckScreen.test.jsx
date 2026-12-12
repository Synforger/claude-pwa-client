// @vitest-environment jsdom
//
// The Deck screen: the seats in a column beside the view on a wide screen, as a band at the foot on a narrow one; each seat opens its
// own view (your turn, the list, today, the week).
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, screen, act, fireEvent } from '@testing-library/react'

const wide = vi.hoisted(() => ({ value: false }))
vi.mock('../../../src/features/tickets/useIsWide.js', () => ({ useIsWide: () => wide.value }))
vi.mock('../../../src/features/deck/yourTurnReader.js', () => ({ readYourTurn: () => Promise.resolve(false) }))
vi.mock('../../../src/features/deck/boardReader.js', () => ({ readBoard: () => Promise.resolve(false) }))
// FullCalendar is tried in a browser; the week's grid is not drawn here.
vi.mock('../../../src/features/deck/WeekGrid.jsx', () => ({ default: () => <div data-testid="deck-week-grid" /> }))

import DeckScreen from '../../../src/features/deck/DeckScreen.jsx'
import { applyDeckFrame, resetDeck } from '../../../src/features/deck/deckState.js'
import { getSnapshot as getUiSnapshot, setOverlay } from '../../../src/state/ui.js'

afterEach(() => {
  cleanup()
  act(() => { resetDeck(); setOverlay('deck', false) })
  wide.value = false
})

beforeEach(() => act(() => setOverlay('deck', true)))

describe('the layout', () => {
  it('puts the seats as a band under the view on a narrow screen, in the order your turn, list, today, week', () => {
    render(<DeckScreen />)
    const nav = screen.getByTestId('deck-nav')
    expect(nav.className).toContain('deck-nav-band')
    expect(nav.compareDocumentPosition(screen.getByTestId('deck-your-turn')) & Node.DOCUMENT_POSITION_PRECEDING).toBeTruthy()
    expect([...nav.querySelectorAll('button')].map((button) => button.getAttribute('data-testid'))).toEqual(['deck-nav-your_turn', 'deck-nav-list', 'deck-nav-today', 'deck-nav-week'])
  })

  it('puts the seats in a column before the view on a wide screen', () => {
    wide.value = true
    render(<DeckScreen />)
    const nav = screen.getByTestId('deck-nav')
    expect(nav.className).toContain('deck-nav-side')
    expect(nav.compareDocumentPosition(screen.getByTestId('deck-your-turn')) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
  })

  it('opens on "your turn", and a press on a seat opens its view', () => {
    render(<DeckScreen />)
    expect(screen.getByTestId('deck-nav-your_turn').getAttribute('aria-current')).toBe('page')
    for (const [id, view] of [['list', 'deck-list'], ['today', 'deck-today'], ['week', 'deck-week'], ['your_turn', 'deck-your-turn']]) {
      expect(screen.getByTestId(`deck-nav-${id}`).disabled).toBe(false)
      fireEvent.click(screen.getByTestId(`deck-nav-${id}`))
      expect(screen.getByTestId(`deck-nav-${id}`).getAttribute('aria-current')).toBe('page')
      expect(screen.getByTestId(view)).toBeTruthy()
    }
  })
})

describe('the count and the close', () => {
  it('shows the count of "your turn" on its seat, and none when nothing waits', () => {
    render(<DeckScreen />)
    expect(screen.queryByTestId('deck-nav-count')).toBeNull()
    act(() => applyDeckFrame({ revisions: {}, your_turn: 3 }))
    expect(screen.getByTestId('deck-nav-count').textContent).toBe('3')
  })

  it('closes with ✕ and with Escape', () => {
    render(<DeckScreen />)
    fireEvent.click(screen.getByTestId('deck-close'))
    expect(getUiSnapshot().overlays.deck).toBe(false)
    act(() => setOverlay('deck', true))
    fireEvent.keyDown(window, { key: 'Escape' })
    expect(getUiSnapshot().overlays.deck).toBe(false)
  })
})
