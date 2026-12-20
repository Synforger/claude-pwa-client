// @vitest-environment jsdom
//
// The Deck screen: the seats in a column beside the view on a wide screen, as a band at the foot on a narrow one; each seat opens its
// own view (your turn, the tasks, the calendar; the list, the kanban and the gantt are views of the task seat, the week and the month of the calendar seat). It stands where an extension's page stands, and gives way to an extension when one opens.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, renderHook, cleanup, screen, act, fireEvent } from '@testing-library/react'

const wide = vi.hoisted(() => ({ value: false }))
vi.mock('../../../src/_common/useIsWide.js', () => ({ useIsWide: () => wide.value }))
vi.mock('../../../src/features/deck/yourTurnReader.js', () => ({ readYourTurn: () => Promise.resolve(false) }))
vi.mock('../../../src/features/deck/boardReader.js', () => ({ readBoard: () => Promise.resolve(false) }))
// FullCalendar is tried in a browser; the grids of the week and the month are not drawn here.
vi.mock('../../../src/features/deck/WeekGrid.jsx', () => ({ default: () => <div data-testid="deck-week-grid" /> }))
vi.mock('../../../src/features/deck/MonthGrid.jsx', () => ({ default: () => <div data-testid="deck-month-grid" /> }))

import DeckScreen from '../../../src/features/deck/DeckScreen.jsx'
import DeckHost from '../../../src/layout/DeckHost.jsx'
import { usePageOpen } from '../../../src/layout/usePageOpen.js'
import { applyDeckFrame, resetDeck } from '../../../src/features/deck/deckState.js'
import { openProposals, resetSeats } from '../../../src/features/deck/seatState.js'
import { getSnapshot as getUiSnapshot, setOverlay } from '../../../src/state/ui.js'

afterEach(() => {
  cleanup()
  act(() => { resetDeck(); resetSeats(); setOverlay('deck', false) })
  wide.value = false
})

beforeEach(() => act(() => setOverlay('deck', true)))

describe('a move to the proposals', () => {
  it('opens Your turn on its proposals from any seat, and the screen opens on the questions again once it was closed', () => {
    const { unmount } = render(<DeckScreen />)
    fireEvent.click(screen.getByTestId('deck-nav-tasks'))
    expect(screen.queryByTestId('deck-your-turn')).toBeNull()
    act(() => openProposals())
    expect(screen.getByTestId('deck-nav-your_turn').getAttribute('aria-current')).toBe('page')
    expect(screen.getByTestId('deck-switch-proposals').getAttribute('aria-selected')).toBe('true')
    unmount()
    render(<DeckScreen />)
    expect(screen.getByTestId('deck-nav-your_turn').getAttribute('aria-current')).toBe('page')
    expect(screen.getByTestId('deck-switch-questions').getAttribute('aria-selected')).toBe('true')
  })
})

describe('the layout', () => {
  it('puts the seats as a band under the view on a narrow screen, in the order your turn, tasks, calendar', () => {
    render(<DeckScreen />)
    const nav = screen.getByTestId('deck-nav')
    expect(nav.className).toContain('deck-nav-band')
    expect(nav.compareDocumentPosition(screen.getByTestId('deck-your-turn')) & Node.DOCUMENT_POSITION_PRECEDING).toBeTruthy()
    expect([...nav.querySelectorAll('button')].map((button) => button.getAttribute('data-testid'))).toEqual(['deck-nav-your_turn', 'deck-nav-tasks', 'deck-nav-calendar'])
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
    for (const [id, view] of [['tasks', 'deck-task-seat'], ['calendar', 'deck-calendar-seat'], ['your_turn', 'deck-your-turn']]) {
      expect(screen.getByTestId(`deck-nav-${id}`).disabled).toBe(false)
      fireEvent.click(screen.getByTestId(`deck-nav-${id}`))
      expect(screen.getByTestId(`deck-nav-${id}`).getAttribute('aria-current')).toBe('page')
      expect(screen.getByTestId(view)).toBeTruthy()
    }
  })

  it('opens the three views of the task seat and the two of the calendar seat', () => {
    render(<DeckScreen />)
    fireEvent.click(screen.getByTestId('deck-nav-tasks'))
    for (const [button, view] of [['kanban', 'deck-kanban'], ['gantt', 'deck-gantt'], ['list', 'deck-list']]) {
      fireEvent.click(screen.getByTestId(`deck-task-view-${button}`))
      expect(screen.getByTestId(view)).toBeTruthy()
    }
    fireEvent.click(screen.getByTestId('deck-nav-calendar'))
    for (const [button, view] of [['month', 'deck-month'], ['week', 'deck-week']]) {
      fireEvent.click(screen.getByTestId(`deck-calendar-view-${button}`))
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

  it('has no bar and no ✕ of its own, begins at its top edge, and closes with Escape (the Deck button of the top bar shuts it too)', () => {
    const { container } = render(<DeckScreen />)
    expect(screen.queryByTestId('deck-close')).toBeNull()
    expect(screen.queryByTestId('deck-heading')).toBeNull()
    expect(container.querySelector('.modal-header')).toBeNull()
    expect(screen.getByTestId('deck-screen').firstElementChild.className).toContain('deck-columns')
    fireEvent.keyDown(window, { key: 'Escape' })
    expect(getUiSnapshot().overlays.deck).toBe(false)
  })
})

describe('the place', () => {
  it('is drawn only while it is open, in the flow of the app body and not as a window over the screen', async () => {
    act(() => setOverlay('deck', false))
    const { container } = render(<DeckHost />)
    expect(container.firstChild).toBeNull()
    act(() => setOverlay('deck', true))
    const screenNode = await screen.findByTestId('deck-screen')
    expect(screenNode.className).toBe('deck-screen')
    expect(screenNode.closest('.modal-overlay')).toBeNull()
    act(() => setOverlay('deck', false))
    expect(screen.queryByTestId('deck-screen')).toBeNull()
  })

  it('makes the messages and the terminal give way as an extension page does, and gives way itself when an extension opens', () => {
    const { result } = renderHook(() => usePageOpen())
    act(() => setOverlay('deck', false))
    expect(result.current).toBe(false)
    act(() => setOverlay('deck', true))
    expect(result.current).toBe(true)
    act(() => setOverlay('extensionOpen', 'board'))
    expect(getUiSnapshot().overlays.deck).toBe(false)
    expect(result.current).toBe(false)
    act(() => { setOverlay('deck', true) })
    expect(getUiSnapshot().overlays.extensionOpen).toBe(null)
    act(() => setOverlay('deck', false))
  })
})
