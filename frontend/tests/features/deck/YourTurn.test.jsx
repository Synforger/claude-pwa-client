// @vitest-environment jsdom
//
// "Your turn": what waits for the operator, with the way from the goal; a candidate button answers the row and the row moves to
// "answered" with its answer; the top of a row goes to the counterpart tab's conversation; a provisional row is made firm.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act, waitFor } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchYourTurn: vi.fn(), postAnswer: vi.fn(), postConfirm: vi.fn() }))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))

import YourTurn from '../../../src/features/deck/YourTurn.jsx'
import { DeckApiError } from '../../../src/features/deck/deckApi.js'
import { applyDeckFrame, getSnapshot as getDeckSnapshot, resetDeck } from '../../../src/features/deck/deckState.js'
import { getSnapshot as getSessionsSnapshot, setActiveId, setSessions } from '../../../src/state/sessions.js'
import { getSnapshot as getUiSnapshot, setOverlay } from '../../../src/state/ui.js'
import { DECISION, OPEN_TALK, PROVISIONAL, QUESTION, SAMPLE_RESPONSE, answeredVersionOf } from './sampleYourTurn.js'

beforeEach(() => {
  api.fetchYourTurn.mockResolvedValue(SAMPLE_RESPONSE)
  setSessions([{ id: 'tab-deck', title: 'Deck tab', created_at: 1 }, { id: 'tab-other', title: 'Other', created_at: 2 }])
  setActiveId('tab-other')
  act(() => applyDeckFrame({ revisions: { personal: 1 }, your_turn: 2 }))
})

afterEach(() => {
  cleanup()
  act(() => { resetDeck(); setOverlay('deck', false); setSessions([]) })
  vi.resetAllMocks()
})

const rowOf = (title) => screen.getAllByTestId('deck-row').find((row) => row.textContent.includes(title))

async function show() {
  render(<YourTurn />)
  await screen.findByTestId('deck-group-open')
}

describe('the rows', () => {
  it('shows each row with its way, state, conclusion, recommendation, due day and candidates', async () => {
    await show()
    const row = rowOf('Where do the books live?')
    expect(row.querySelector('[data-testid="deck-row-way"]').textContent).toBe('Ship Deck › Deck core › Tables and rules › ')
    expect(row.querySelector('[data-testid="deck-row-state"]').textContent).toBe('To do')
    expect(row.querySelector('[data-testid="deck-row-conclusion"]').textContent).toBe('One file for each boundary')
    expect(row.querySelector('[data-testid="deck-row-recommendation"]').textContent).toContain('Under the boundary')
    expect(row.querySelector('[data-testid="deck-row-due"]').textContent).toBe('Due 2026-12-13')
    expect([...row.querySelectorAll('[data-testid="deck-choice"]')].map((button) => button.textContent)).toEqual(['Under the boundary', 'In the state folder'])
  })

  it('gives the three groups in the order open, provisional, answered, with their counts', async () => {
    await show()
    const titles = [...document.querySelectorAll('.deck-group-title')].map((title) => title.textContent)
    expect(titles).toEqual(['Your turn (2)', 'Confirm the provisional (1)', 'Answered (1)'])
  })

  it('keeps an answered row with its answer line', async () => {
    await show()
    expect(screen.getByTestId('deck-answered-row').textContent).toContain('Name of the table')
    expect(screen.getByTestId('deck-row-answer').textContent).toContain('items')
  })

  it('says nothing waits when the read has no open row', async () => {
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, open: [], count: 0 })
    render(<YourTurn />)
    await screen.findByTestId('deck-empty')
  })

  it('shows a button to read again when the first read fails, and reads when it is pressed', async () => {
    api.fetchYourTurn.mockRejectedValueOnce(new DeckApiError('network', '', 0))
    render(<YourTurn />)
    fireEvent.click(await screen.findByTestId('deck-retry'))
    await screen.findByTestId('deck-group-open')
  })
})

describe('answering', () => {
  it('answers with a candidate and moves the row to "answered" with its answer, and the open count goes down', async () => {
    api.postAnswer.mockImplementation(async ({ text }) => ({ ok: true, item: answeredVersionOf(QUESTION, text), told: ['tab-deck'] }))
    await show()
    fireEvent.click(rowOf('Where do the books live?').querySelectorAll('[data-testid="deck-choice"]')[1])
    await waitFor(() => expect(screen.queryByText('Where do the books live?', { selector: '[data-testid="deck-row-title"]' })).not.toBeNull())
    expect(api.postAnswer).toHaveBeenCalledWith({ book: 'personal', id: 13, text: 'In the state folder', recommend: false })
    await waitFor(() => expect(screen.getAllByTestId('deck-answered-row')).toHaveLength(2))
    expect(screen.getAllByTestId('deck-row')).toHaveLength(1)
    expect(screen.getAllByTestId('deck-answered-row')[0].textContent).toContain('Where do the books live?')
    expect(screen.getAllByTestId('deck-row-answer')[0].textContent).toContain('In the state folder')
    expect(getDeckSnapshot().count).toBe(1)
  })

  it('answers a recommendation that is no candidate as the recommendation of the row', async () => {
    const odd = { ...DECISION, item: { ...DECISION.item, recommendation: 'Ask later' } }
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, open: [odd] })
    api.postAnswer.mockResolvedValue({ ok: true, item: answeredVersionOf(odd, 'Ask later'), told: [] })
    await show()
    fireEvent.click(rowOf('Spend on the extra seat?').querySelector('[data-testid="deck-choice"]'))
    await waitFor(() => expect(api.postAnswer).toHaveBeenCalledWith({ book: 'personal', id: 19, text: 'Ask later', recommend: true }))
  })

  it('keeps the row and shows the reason when the backend refuses', async () => {
    api.postAnswer.mockRejectedValue(new DeckApiError('deck_refused', 'その行は操作者の物ではありません', 409))
    await show()
    fireEvent.click(rowOf('Where do the books live?').querySelector('[data-testid="deck-choice"]'))
    const error = await screen.findByTestId('deck-row-error')
    expect(error.textContent).toBe('その行は操作者の物ではありません')
    expect(screen.getAllByTestId('deck-row')).toHaveLength(2)
    expect(rowOf('Where do the books live?').querySelector('[data-testid="deck-choice"]').disabled).toBe(false)
  })
})

describe('going to the conversation', () => {
  it('moves to the counterpart tab and leaves the Deck screen when the top of a row is pressed', async () => {
    act(() => setOverlay('deck', true))
    await show()
    fireEvent.click(rowOf('Where do the books live?').querySelector('[data-testid="deck-row-head"]'))
    expect(getSessionsSnapshot().activeId).toBe('tab-deck')
    expect(getUiSnapshot().overlays.deck).toBe(false)
  })

  it('shows no button on the top of a row whose counterpart tab is not open, and says so', async () => {
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, open: [OPEN_TALK] })
    await show()
    const head = rowOf('How should the week look on a phone?').querySelector('[data-testid="deck-row-head"]')
    expect(head.tagName).toBe('DIV')
    expect(head.textContent).toContain('tab-gone')
    expect(head.querySelector('[data-testid="deck-row-due"]').className).toContain('deck-row-due-late')
  })
})

describe('the provisional rows', () => {
  it('makes a row firm with the button, and the row leaves the group', async () => {
    api.postConfirm.mockResolvedValue({ ok: true, item: { ...PROVISIONAL.item, state: 'todo' } })
    await show()
    fireEvent.click(screen.getByTestId('deck-confirm'))
    await waitFor(() => expect(screen.queryByTestId('deck-group-provisional')).toBeNull())
    expect(api.postConfirm).toHaveBeenCalledWith({ book: 'personal', id: 9 })
  })

  it('shows what the backend says when the row cannot be made firm yet', async () => {
    api.postConfirm.mockRejectedValue(new DeckApiError('deck_refused', '先に done_condition を埋めてください', 409))
    await show()
    fireEvent.click(screen.getByTestId('deck-confirm'))
    expect((await screen.findByTestId('deck-row-error')).textContent).toBe('先に done_condition を埋めてください')
    expect(screen.getByTestId('deck-group-provisional')).not.toBeNull()
  })
})
