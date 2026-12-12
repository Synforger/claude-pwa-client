// @vitest-environment jsdom
//
// The Deck button of the top bar stands between 🎫 and 📋, shows how many rows wait for the operator, and opens the Deck screen.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, act } from '@testing-library/react'

vi.mock('../../../src/features/status-bar/useStatus.js', () => ({ useStatus: () => null }))
vi.mock('../../../src/features/screenshare/useMoonlightAvailable.js', () => ({ useMoonlightAvailable: () => false }))
vi.mock('../../../src/features/extensions/ExtensionMenu.jsx', () => ({ default: () => null }))
// The Deck button takes the unified stream in; these tests have no stream (jsdom has no EventSource).
vi.mock('../../../src/features/deck/useDeckChannel.js', () => ({ useDeckChannel: () => {} }))

import Topbar from '../../../src/features/topbar/Topbar.jsx'
import { applyDeckFrame, resetDeck } from '../../../src/features/deck/deckState.js'
import { setActiveId, setSessions } from '../../../src/state/sessions.js'
import { getSnapshot as getUiSnapshot, setOverlay } from '../../../src/state/ui.js'

beforeEach(() => {
  setSessions([{ id: 'ses_claude', agent_id: 'agent_a', title: 'Desk', created_at: 2 }])
  setActiveId('ses_claude')
})

afterEach(() => {
  cleanup()
  act(() => { resetDeck(); setOverlay('deck', false); setSessions([]) })
})

describe('the Deck button', () => {
  it('stands between 🎫 and 📋, and 🎫 stays', () => {
    const { getByTestId } = render(<Topbar />)
    const deck = getByTestId('deck-open-button')
    expect(deck.previousElementSibling).toBe(getByTestId('tickets-open-button'))
    expect(deck.nextElementSibling).toBe(getByTestId('notes-open-button'))
  })

  it('stands between 🎫 and the next button of a tab with no notes too', () => {
    setSessions([{ id: 'api_bot', agent_id: 'agent_a', title: 'Bot', created_at: 0, kind: 'api' }])
    setActiveId('api_bot')
    const { getByTestId, queryByTestId } = render(<Topbar />)
    expect(queryByTestId('notes-open-button')).toBeNull()
    expect(getByTestId('deck-open-button').previousElementSibling).toBe(getByTestId('tickets-open-button'))
  })

  it('shows no number while nothing waits, then the number the channel carries', () => {
    const { getByTestId, queryByTestId } = render(<Topbar />)
    expect(queryByTestId('deck-count')).toBeNull()
    act(() => applyDeckFrame({ revisions: { personal: 1 }, your_turn: 0 }))
    expect(queryByTestId('deck-count')).toBeNull()
    act(() => applyDeckFrame({ revisions: { personal: 2 }, your_turn: 4 }))
    expect(getByTestId('deck-count').textContent).toBe('4')
  })

  it('opens the Deck screen when pressed', () => {
    const { getByTestId } = render(<Topbar />)
    fireEvent.click(getByTestId('deck-open-button'))
    expect(getUiSnapshot().overlays.deck).toBe(true)
  })
})
