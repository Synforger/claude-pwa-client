// @vitest-environment jsdom
//
// The tab column of "your turn": the name of the counterpart tab, "⑂" before the name of a forked tab, "Asleep" under a tab that sleeps,
// "Not open" under one that is gone; the waiting line; and the "?" with its short explanation.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act, waitFor } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchYourTurn: vi.fn(), postAnswer: vi.fn(), postConfirm: vi.fn(), postOpenTab: vi.fn(), postOpenRowConversation: vi.fn() }))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))

import YourTurn from '../../../src/features/deck/YourTurn.jsx'
import { applyDeckFrame, resetDeck } from '../../../src/features/deck/deckState.js'
import { setActiveId, setSessions } from '../../../src/state/sessions.js'
import { setOverlay } from '../../../src/state/ui.js'
import { FORK_TALK, QUESTION, SAMPLE_RESPONSE, WAITING_TALK } from './sampleYourTurn.js'

const TABS = [
  { id: 'tab-deck', title: 'tab-deck-4', created_at: 1 },
  { id: 'tab-fork', title: 'fork-colours', created_at: 2, parent_id: 'tab-deck', asleep: true },
  { id: 'tab-child', title: 'child-worker', created_at: 3, parent_id: 'tab-deck', child: true },
]

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['Date'] })
  vi.setSystemTime(new Date('2026-12-13T10:00:00'))
  setSessions(TABS)
  setActiveId('tab-deck')
  act(() => applyDeckFrame({ revisions: { personal: 1 }, your_turn: 3 }))
})

afterEach(() => {
  cleanup()
  act(() => { resetDeck(); setOverlay('deck', false); setSessions([]) })
  vi.resetAllMocks()
  vi.useRealTimers()
})

async function show(open) {
  api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, open })
  render(<YourTurn />)
  await screen.findByTestId('deck-group-open')
}

const cell = (title, testid) => screen.getAllByTestId('deck-row').find((row) => row.textContent.includes(title)).querySelector(`[data-testid="${testid}"]`)

describe('the tab column', () => {
  it('writes the name of a plain tab as it is', async () => {
    await show([QUESTION])
    expect(cell('Where do the books live?', 'deck-row-tab').textContent).toBe('tab-deck-4')
    expect(cell('Where do the books live?', 'deck-row-tab').dataset.kind).toBe('tab')
    expect(cell('Where do the books live?', 'deck-row-tab-note')).toBeNull()
  })

  it('writes "⑂" before the name of a forked tab and "Asleep" under it when it sleeps, and its row still goes to the conversation', async () => {
    await show([FORK_TALK])
    expect(cell('How many colours?', 'deck-row-tab').textContent).toBe('⑂ fork-colours')
    expect(cell('How many colours?', 'deck-row-tab').dataset.kind).toBe('fork')
    expect(cell('How many colours?', 'deck-row-tab-note').textContent).toBe('Asleep')
    expect(cell('How many colours?', 'deck-row-go').textContent).toBe('Talk ›')
  })

  it('asks the door of the row for a fork that sleeps, which opens it before the screen moves to its conversation', async () => {
    api.postOpenRowConversation.mockResolvedValue({ ok: true, tab: 'tab-fork', title: 'Colours', was: 'asleep', opened: true, fork: true,
      taken_over: false, forked: false })
    await show([FORK_TALK])
    fireEvent.click(cell('How many colours?', 'deck-row-go'))
    await waitFor(() => expect(api.postOpenRowConversation).toHaveBeenCalledWith({ book: FORK_TALK.item.book, id: FORK_TALK.item.id }))
  })

  it('does not call a child tab a fork', async () => {
    const child = { ...FORK_TALK, item: { ...FORK_TALK.item, counterpart_tab: 'tab-child' } }
    await show([child])
    expect(cell('How many colours?', 'deck-row-tab').textContent).toBe('child-worker')
  })

  it('shows the deadline with its flag in its own column', async () => {
    await show([FORK_TALK])
    expect(cell('How many colours?', 'deck-row-deadline').textContent).toBe('⚑ 12/15')
  })
})

describe('the waiting line and the tier', () => {
  it('says what a waiting row waits for, under its title', async () => {
    await show([WAITING_TALK])
    expect(cell('Where do the guards write?', 'deck-row-waiting').textContent).toBe('Waiting: the line for the guard is done')
    expect(cell('Where do the guards write?', 'deck-row-state').textContent).toBe('Waiting')
  })

  it('tags a row of the operator with "You"', async () => {
    await show([QUESTION])
    expect(cell('Where do the books live?', 'deck-row-tier').textContent).toBe('You')
  })
})

describe('the "?"', () => {
  it('opens the help of the screen with the level tags (the colours, then the definitions), and shuts it again', async () => {
    await show([QUESTION])
    expect(screen.queryByTestId('deck-help-panel')).toBeNull()
    fireEvent.click(screen.getByTestId('deck-turn-help'))
    const body = screen.getByTestId('deck-help-panel')
    expect(body.getAttribute('data-screen')).toBe('turn')
    expect(body.querySelectorAll('[data-testid="deck-list-level"]')).toHaveLength(8)
    expect(body.textContent).toContain('Decide by the recommendation')
    expect(body.textContent).toContain('▸')
    fireEvent.click(screen.getByTestId('deck-turn-help'))
    expect(screen.queryByTestId('deck-help-panel')).toBeNull()
  })
})
