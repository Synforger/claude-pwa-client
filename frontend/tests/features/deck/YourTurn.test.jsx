// @vitest-environment jsdom
//
// "Your turn": what waits for the operator, with the way from the goal one step inside the other; the head of a row and its "Talk ›"
// go to the counterpart tab's conversation; the one button of a row only a human can finish answers it and moves it to "answered";
// a provisional row is made firm.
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
  // Only the date is fake: the days of the rows are written against it, and the timers the screen waits on stay real.
  vi.useFakeTimers({ toFake: ['Date'] })
  vi.setSystemTime(new Date('2026-12-13T10:00:00'))
  api.fetchYourTurn.mockResolvedValue(SAMPLE_RESPONSE)
  setSessions([{ id: 'tab-deck', title: 'Deck tab', created_at: 1 }, { id: 'tab-other', title: 'Other', created_at: 2 }])
  setActiveId('tab-other')
  act(() => applyDeckFrame({ revisions: { personal: 1 }, your_turn: 2 }))
})

afterEach(() => {
  cleanup()
  act(() => { resetDeck(); setOverlay('deck', false); setSessions([]) })
  vi.resetAllMocks()
  vi.useRealTimers()
})

const rowOf = (title) => screen.getAllByTestId('deck-row').find((row) => row.textContent.includes(title))
const textOf = (row, testid) => row.querySelector(`[data-testid="${testid}"]`)?.textContent

async function show() {
  render(<YourTurn />)
  await screen.findByTestId('deck-group-open')
}

describe('the rows', () => {
  it('shows each row with its way as steps one inside the other, its state, conclusion and due day, and no recommendation or candidate', async () => {
    await show()
    const row = rowOf('Where do the books live?')
    const steps = [...row.querySelectorAll('[data-testid="deck-row-way-step"]')]
    expect(steps.map((step) => [step.dataset.level, step.textContent])).toEqual([['goal', 'Ship Deck'], ['project', 'Deck core'], ['task', 'Tables and rules']])
    expect(steps[1].closest('.deck-turn-level-goal')).not.toBeNull()
    expect(textOf(row, 'deck-row-title')).toBe('Where do the books live?')
    expect(textOf(row, 'deck-row-state')).toBe('To do')
    expect(textOf(row, 'deck-row-conclusion')).toBe('One file for each boundary')
    expect(textOf(row, 'deck-row-due')).toBe('due 12/13')
    expect(row.querySelector('[data-testid="deck-row-recommendation"]')).toBeNull()
    expect(row.querySelector('[data-testid="deck-choice"]')).toBeNull()
  })

  it('puts every value in a cell of its own column, empty where the row has none, in the same order in every row', async () => {
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, open: [QUESTION, OPEN_TALK] })
    await show()
    for (const title of ['Where do the books live?', 'How should the week look on a phone?']) {
      const columns = [...rowOf(title).querySelectorAll('[data-col]')].map((cell) => cell.dataset.col)
      expect(columns).toEqual(['state', 'due', 'deadline', 'tab', 'tier', 'go'])
    }
    expect(rowOf('Where do the books live?').querySelector('[data-col="deadline"]').textContent).toBe('')
  })

  it('names the columns once over the first group', async () => {
    await show()
    expect(screen.getByTestId('deck-turn-heads').textContent).toContain('Counterpart tab')
    expect(document.querySelectorAll('[data-testid="deck-turn-heads"]')).toHaveLength(1)
  })

  it('gives the three groups in the order open, provisional, answered, with their counts', async () => {
    await show()
    const titles = [...document.querySelectorAll('.deck-group-title')].map((title) => title.textContent)
    expect(titles).toEqual(['Your turn (2)', 'Provisional (1)', 'Answered (1)'])
  })

  it('keeps an answered row with its answer line, the time it was answered and "Answered" as its state', async () => {
    await show()
    const row = screen.getByTestId('deck-answered-row')
    expect(row.textContent).toContain('Name of the table')
    expect(textOf(row, 'deck-row-answer')).toBe('Answer: items')
    expect(textOf(row, 'deck-row-state')).toBe('Answered')
    expect(textOf(row, 'deck-row-due')).toBe('12/11 10:00')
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

describe('the button of a row only a human can finish', () => {
  it('confirms the recommendation of the row and moves the row to "answered" with its answer, and the open count goes down', async () => {
    api.postAnswer.mockImplementation(async ({ text }) => ({ ok: true, item: answeredVersionOf(QUESTION, text ?? 'Under the boundary'), told: ['tab-deck'] }))
    await show()
    const row = rowOf('Where do the books live?')
    expect(textOf(row, 'deck-row-human')).toContain('Only a human')
    fireEvent.click(row.querySelector('[data-testid="deck-confirm-human"]'))
    await waitFor(() => expect(screen.getAllByTestId('deck-answered-row')).toHaveLength(2))
    expect(api.postAnswer).toHaveBeenCalledWith({ book: 'personal', id: 13, recommend: true })
    expect(screen.getAllByTestId('deck-row')).toHaveLength(1)
    expect(screen.getAllByTestId('deck-answered-row')[0].textContent).toContain('Where do the books live?')
    expect(getDeckSnapshot().count).toBe(1)
  })

  it('sends the answer the tab already wrote when the row has no recommendation, and has nothing to confirm when it has neither', async () => {
    const written = { ...DECISION, item: { ...DECISION.item, recommendation: null, candidates: [], answer: 'Yes, once' } }
    const empty = { ...QUESTION, item: { ...QUESTION.item, recommendation: null, candidates: [] } }
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, open: [written, empty] })
    api.postAnswer.mockResolvedValue({ ok: true, item: answeredVersionOf(written, 'Yes, once'), told: [] })
    await show()
    expect(rowOf('Where do the books live?').querySelector('[data-testid="deck-confirm-human"]').disabled).toBe(true)
    fireEvent.click(rowOf('Spend on the extra seat?').querySelector('[data-testid="deck-confirm-human"]'))
    await waitFor(() => expect(api.postAnswer).toHaveBeenCalledWith({ book: 'personal', id: 19, text: 'Yes, once' }))
  })

  it('has no such button on a row that is answered in the conversation', async () => {
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, open: [OPEN_TALK] })
    await show()
    expect(screen.queryByTestId('deck-row-human')).toBeNull()
  })

  it('keeps the row and shows the reason when the backend refuses', async () => {
    api.postAnswer.mockRejectedValue(new DeckApiError('deck_refused', 'その行は操作者の物ではありません', 409))
    await show()
    fireEvent.click(rowOf('Where do the books live?').querySelector('[data-testid="deck-confirm-human"]'))
    const error = await screen.findByTestId('deck-row-error')
    expect(error.textContent).toBe('その行は操作者の物ではありません')
    expect(screen.getAllByTestId('deck-row')).toHaveLength(2)
    expect(rowOf('Where do the books live?').querySelector('[data-testid="deck-confirm-human"]').disabled).toBe(false)
  })
})

describe('going to the conversation', () => {
  it('moves to the counterpart tab and leaves the Deck screen when the head of a row is pressed', async () => {
    act(() => setOverlay('deck', true))
    await show()
    fireEvent.click(rowOf('Where do the books live?').querySelector('[data-testid="deck-row-head"]'))
    expect(getSessionsSnapshot().activeId).toBe('tab-deck')
    expect(getUiSnapshot().overlays.deck).toBe(false)
  })

  it('moves to the same conversation when the "Talk ›" at the right of the row is pressed', async () => {
    act(() => setOverlay('deck', true))
    await show()
    const go = rowOf('Where do the books live?').querySelector('[data-testid="deck-row-go"]')
    expect(go.textContent).toBe('Talk ›')
    fireEvent.click(go)
    expect(getSessionsSnapshot().activeId).toBe('tab-deck')
    expect(getUiSnapshot().overlays.deck).toBe(false)
  })

  it('shows no way to go on a row whose counterpart tab is not open, and says so', async () => {
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, open: [OPEN_TALK] })
    await show()
    const row = rowOf('How should the week look on a phone?')
    expect(row.querySelector('[data-testid="deck-row-head"]').tagName).toBe('SPAN')
    expect(row.querySelector('[data-testid="deck-row-go"]')).toBeNull()
    expect(textOf(row, 'deck-row-tab')).toBe('tab-gone')
    expect(textOf(row, 'deck-row-tab-note')).toBe('Not open')
    expect(textOf(row, 'deck-row-due')).toBe('due 12/9')
    expect(row.querySelector('[data-testid="deck-row-due"]').className).toContain('deck-row-due-late')
  })

  it('keeps the answered rows going to their conversation too', async () => {
    act(() => setOverlay('deck', true))
    await show()
    fireEvent.click(screen.getByTestId('deck-answered-row').querySelector('[data-testid="deck-row-go"]'))
    expect(getSessionsSnapshot().activeId).toBe('tab-deck')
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

  it('says it stays provisional until it is confirmed, in the same columns as the other rows', async () => {
    await show()
    const row = screen.getByTestId('deck-provisional-row')
    expect(textOf(row, 'deck-row-provisional-note')).toContain('provisional')
    expect([...row.querySelectorAll('[data-col]')].map((cell) => cell.dataset.col)).toEqual(['state', 'due', 'deadline', 'tab', 'tier', 'go'])
  })
})
