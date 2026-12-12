// @vitest-environment jsdom
//
// The top bar of an API tab (no Claude Code behind it): no notes, no plan approval. A Claude tab's bar keeps them.
// The top bar has no robot
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { render, cleanup, fireEvent, act } from '@testing-library/react'

const mockStatus = vi.fn()
vi.mock('../../../src/features/status-bar/useStatus.js', () => ({ useStatus: (...a) => mockStatus(...a) }))
vi.mock('../../../src/features/screenshare/useMoonlightAvailable.js', () => ({ useMoonlightAvailable: () => false }))
vi.mock('../../../src/features/extensions/ExtensionMenu.jsx', () => ({ default: () => null }))
// The Deck button takes the unified stream in; these tests have no stream (jsdom has no EventSource).
vi.mock('../../../src/features/deck/useDeckChannel.js', () => ({ useDeckChannel: () => {} }))

import Topbar from '../../../src/features/topbar/Topbar.jsx'
import { setSessions, setActiveId } from '../../../src/state/sessions.js'
import { getSnapshot as getUiSnapshot, setOverlay } from '../../../src/state/ui.js'

const CLAUDE = { id: 'ses_claude', agent_id: 'agent_a', title: 'Desk', created_at: 2 }
const API = { id: 'api_support-bot', agent_id: 'agent_a', title: 'Support bot', created_at: 0, kind: 'api' }

beforeEach(() => {
  setSessions([CLAUDE, API])
  mockStatus.mockReturnValue({ pending_plan: { plan: 'x' } })
})
afterEach(() => {
  cleanup()
  setSessions([])
  mockStatus.mockReset()
})

describe('Topbar', () => {
  it('shows the notes and plan-approval buttons of a Claude tab, and no robot', () => {
    setActiveId('ses_claude')
    const { queryByTestId } = render(<Topbar />)
    expect(queryByTestId('notes-open-button')).not.toBeNull()
    expect(queryByTestId('plan-approval-open-button')).not.toBeNull()
    expect(queryByTestId('subagents-open-button')).toBeNull()
  })

  it('shows none of them for an API tab, and still its name', () => {
    setActiveId('api_support-bot')
    const { queryByTestId, container } = render(<Topbar />)
    expect(queryByTestId('notes-open-button')).toBeNull()
    expect(queryByTestId('plan-approval-open-button')).toBeNull()
    expect(container.querySelector('.topbar-title').textContent).toBe('Support bot')
  })
})


describe('Topbar menu', () => {
  afterEach(() => { act(() => setOverlay('drawer', false)) })

  it('opens the tab list by the menu button', () => {
    setActiveId('ses_claude')
    const { getByTestId } = render(<Topbar />)
    expect(getByTestId('drawer-toggle').textContent).toBe('☰')
    fireEvent.click(getByTestId('drawer-toggle'))
    expect(getUiSnapshot().overlays.drawer).toBe(true)
  })
})
