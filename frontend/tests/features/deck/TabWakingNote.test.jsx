// @vitest-environment jsdom
//
// The line "Starting this tab" under the title band of a conversation the operator was sent to from Deck while the claude of that tab is still being
// started (the overview says `wake`), the line for a start that failed, and nothing for any other tab; and the press of "Talk ›" that moves the screen to
// the tab the door answered with, with the fork the press made added to the list, without waiting for anything else.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, act, renderHook, waitFor } from '@testing-library/react'

const overview = vi.hoisted(() => ({ handler: null }))
vi.mock('../../../src/transport/select.ts', () => ({
  overviewSse: { subscribe: (handler) => { overview.handler = handler; return () => { overview.handler = null } } },
}))
const api = vi.hoisted(() => ({ postOpenRowConversation: vi.fn(), postOpenProposalConversation: vi.fn(), postOpenTab: vi.fn() }))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))

import TabWakingNote from '../../../src/features/deck/TabWakingNote.jsx'
import { useGoToConversation } from '../../../src/features/deck/useGoToConversation.js'
import { wakeOf } from '../../../src/features/deck/useTabWake.js'
import { getSnapshot as getPrefills } from '../../../src/state/inputPrefill.js'
import { getSnapshot, setActiveId, setSessions } from '../../../src/state/sessions.js'
import { setOverlay } from '../../../src/state/ui.js'

beforeEach(() => {
  setSessions([{ id: 'tab-a', title: 'a', created_at: 1 }, { id: 'tab-b', title: 'b', created_at: 2 }])
  setActiveId('tab-a')
})

afterEach(() => {
  cleanup()
  act(() => { setSessions([]); setOverlay('deck', false) })
  vi.resetAllMocks()
})

const say = (payload) => act(() => overview.handler(payload))

describe('the line of a tab being started', () => {
  it('says the tab is being started while the overview says waking, and goes when it does not', () => {
    const { queryByTestId } = render(<TabWakingNote />)
    expect(queryByTestId('tab-waking-note')).toBeNull()
    say({ 'tab-a': { wake: 'waking' } })
    expect(queryByTestId('tab-waking-note').dataset.wake).toBe('waking')
    say({ 'tab-a': { wake: null } })
    expect(queryByTestId('tab-waking-note')).toBeNull()
  })

  it('says a start that failed, and the wake of another tab is not the tab on screen\'s', () => {
    const { queryByTestId } = render(<TabWakingNote />)
    say({ 'tab-b': { wake: 'waking' } })
    expect(queryByTestId('tab-waking-note')).toBeNull()
    say({ 'tab-a': { wake: 'failed' } })
    expect(queryByTestId('tab-waking-note').dataset.wake).toBe('failed')
  })

  it('reads only the two words the backend says', () => {
    expect(wakeOf({ x: { wake: 'waking' } }, 'x')).toBe('waking')
    expect(wakeOf({ x: { wake: 'failed' } }, 'x')).toBe('failed')
    expect(wakeOf({ x: { wake: 'other' } }, 'x')).toBeNull()
    expect(wakeOf({}, 'x')).toBeNull()
    expect(wakeOf(null, 'x')).toBeNull()
  })
})

describe('the press of "Talk ›"', () => {
  it('moves the screen to the tab the door of the row answered with and adds the fork it made to the list', async () => {
    const fork = { id: 'tab-fork', title: 'task › question', created_at: 3, parent_id: 'tab-a', deck_fork: 'personal:7' }
    api.postOpenRowConversation.mockResolvedValue({ ok: true, tab: 'tab-fork', title: fork.title, was: 'asleep', opened: true, fork: true, taken_over: false, forked: true, forked_session: fork })
    act(() => setOverlay('deck', true))
    const { result } = renderHook(() => useGoToConversation({ id: 'tab-a', name: 'a', kind: 'tab', asleep: true }, { book: 'personal', id: 7 }))
    await act(async () => { await result.current.go() })
    expect(getSnapshot().activeId).toBe('tab-fork')
    expect(getSnapshot().sessions.map((session) => session.id)).toContain('tab-fork')
    expect(result.current.error).toBeNull()
  })

  it('moves to the tab that put a proposal forward, whose door answers with that tab and no fork', async () => {
    api.postOpenProposalConversation.mockResolvedValue({ ok: true, tab: 'tab-b', title: 'b', was: 'asleep', opened: true, fork: false, taken_over: false })
    const { result } = renderHook(() => useGoToConversation({ id: 'tab-b', name: 'b', kind: 'tab', asleep: true }, null, { book: 'personal', id: 3 }))
    await act(async () => { await result.current.go() })
    await waitFor(() => expect(getSnapshot().activeId).toBe('tab-b'))
    expect(api.postOpenProposalConversation).toHaveBeenCalledWith({ book: 'personal', proposal: 3 })
  })

  it('writes the sentence it was given for the conversation it moves to, and none for a question', async () => {
    api.postOpenProposalConversation.mockResolvedValue({ ok: true, tab: 'tab-b', title: 'b', was: 'running', opened: false, fork: false, taken_over: false })
    const { result } = renderHook(() => useGoToConversation({ id: 'tab-b', name: 'b', kind: 'tab', asleep: false }, null, { book: 'personal', id: 3 }, '提案『地図』について: '))
    await act(async () => { await result.current.go() })
    expect(getPrefills()['tab-b']).toBe('提案『地図』について: ')
    api.postOpenRowConversation.mockResolvedValue({ ok: true, tab: 'tab-a', title: 'a', was: 'running', opened: false, fork: false, taken_over: false, forked: false })
    const question = renderHook(() => useGoToConversation({ id: 'tab-a', name: 'a', kind: 'tab', asleep: false }, { book: 'personal', id: 7 }))
    await act(async () => { await question.result.current.go() })
    expect(getPrefills()['tab-a']).toBeUndefined()
  })

  it('keeps the screen where it is and gives the reason when the door refuses', async () => {
    const { DeckApiError } = await import('../../../src/features/deck/deckApi.js')
    api.postOpenRowConversation.mockRejectedValue(new DeckApiError('deck_no_conversation', 'nobody holds it', 409))
    const { result } = renderHook(() => useGoToConversation({ id: 'tab-a', name: 'a', kind: 'tab', asleep: false }, { book: 'personal', id: 7 }))
    await act(async () => { await result.current.go() })
    expect(getSnapshot().activeId).toBe('tab-a')
    expect(result.current.error.code).toBe('deck_no_conversation')
  })
})
