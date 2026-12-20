// @vitest-environment jsdom
//
// ?deck=talk&book=&id=&title= (a row) and ?deck=talk&book=&proposal=&summary= (a proposal): the page another machine's screen opens for "Talk ›" of a row or a proposal kept here.
// This client asks its own backend for the conversation, as its own "Talk ›" does, moves to the tab the backend names, and writes the sentence in the field of the conversation.
// A failure leaves the Deck screen open on "your turn".
import { describe, it, expect, vi, afterEach } from 'vitest'
import { act, renderHook } from '@testing-library/react'

const api = vi.hoisted(() => ({ postOpenRowConversation: vi.fn(), postOpenProposalConversation: vi.fn() }))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))

import { DeckApiError } from '../../../src/features/deck/deckApi.js'
import { useDeepLink } from '../../../src/features/session-drawer/useDeepLink.js'
import { getSnapshot as questionTalk, clearQuestionTalk } from '../../../src/features/deck/questionTalk.js'
import { resetSeats, getSnapshot as seats } from '../../../src/features/deck/seatState.js'
import { getSnapshot as prefills, takePrefill } from '../../../src/state/inputPrefill.js'
import { getSnapshot as sessions, setActiveId, setSessions } from '../../../src/state/sessions.js'
import { getSnapshot as ui, setOverlay } from '../../../src/state/ui.js'

const OPENED = { ok: true, tab: 'tab-held', title: 'Held', was: 'running', opened: false, fork: false, taken_over: false }

function openAt(search) {
  window.history.replaceState({}, '', `/${search}`)
}

async function start(search) {
  openAt(search)
  setSessions([{ id: 'tab-held', title: 'Held', created_at: 1 }, { id: 'tab-other', title: 'Other', created_at: 2 }])
  setActiveId('tab-other')
  setOverlay('deck', true)
  renderHook(() => useDeepLink(vi.fn()))
  await act(async () => { await Promise.resolve() })
}

afterEach(() => {
  act(() => { setOverlay('deck', false); resetSeats(); clearQuestionTalk(); setSessions([]); takePrefill('tab-held') })
  vi.resetAllMocks()
  openAt('')
})

describe('?deck=talk for a row', () => {
  it('asks the row\'s conversation door, moves to the tab it names, closes the Deck screen, keeps which row the talk is about and writes the sentence of the question', async () => {
    api.postOpenRowConversation.mockResolvedValue(OPENED)
    await start('?deck=talk&book=personal&id=77&title=Which+seat%3F')
    expect(api.postOpenRowConversation).toHaveBeenCalledWith({ book: 'personal', id: 77 })
    expect(sessions().activeId).toBe('tab-held')
    expect(ui().overlays.deck).toBe(false)
    expect(questionTalk()).toEqual({ tab: 'tab-held', mark: 'personal:77' })
    expect(prefills()['tab-held']).toContain('Which seat?')
    expect(window.location.search).toBe('')
  })

  it('moves with no sentence when the page carries no title', async () => {
    api.postOpenRowConversation.mockResolvedValue(OPENED)
    await start('?deck=talk&book=personal&id=5')
    expect(sessions().activeId).toBe('tab-held')
    expect(prefills()['tab-held'] ?? '').toBe('')
  })

  it('stays on "your turn" of the Deck screen when the door refuses', async () => {
    api.postOpenRowConversation.mockRejectedValue(new DeckApiError('deck_no_conversation', 'no tab', 409))
    await start('?deck=talk&book=personal&id=77')
    expect(sessions().activeId).toBe('tab-other')
    expect(ui().overlays.deck).toBe(true)
    expect(seats()).toMatchObject({ pane: 'your_turn', turnView: 'questions' })
  })

  it('opens nothing for a page with no book or a broken id', async () => {
    await start('?deck=talk&id=77')
    await start('?deck=talk&book=personal&id=x')
    expect(api.postOpenRowConversation).not.toHaveBeenCalled()
  })
})

describe('?deck=talk for a proposal', () => {
  it('asks the proposal\'s conversation door and moves to the tab that put it forward, with the sentence of the proposal', async () => {
    api.postOpenProposalConversation.mockResolvedValue(OPENED)
    await start('?deck=talk&book=personal&proposal=4&summary=Tidy+the+rows')
    expect(api.postOpenProposalConversation).toHaveBeenCalledWith({ book: 'personal', proposal: 4 })
    expect(sessions().activeId).toBe('tab-held')
    expect(prefills()['tab-held']).toContain('Tidy the rows')
    expect(api.postOpenRowConversation).not.toHaveBeenCalled()
  })

  it('stays on the proposals of "your turn" when the door refuses', async () => {
    api.postOpenProposalConversation.mockRejectedValue(new DeckApiError('deck_no_conversation', 'no tab', 409))
    await start('?deck=talk&book=personal&proposal=4')
    expect(ui().overlays.deck).toBe(true)
    expect(seats()).toMatchObject({ pane: 'your_turn', turnView: 'proposals' })
  })
})
