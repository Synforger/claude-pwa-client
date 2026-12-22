// @vitest-environment jsdom
//
// The four groups of "your turn" (questions, things to do, proposals, things to look at): each group has its own count and shows only its own rows. A thing the operator does is done with
// "Did it" in the head of its row, at once; an answered task says where it went after the answer and the dos made under it; the rows the operator asked for that someone else did are news
// in the look group, taken away with "Seen" through the lines of the record the changes use.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act, waitFor } from '@testing-library/react'

const api = vi.hoisted(() => ({
  fetchYourTurn: vi.fn(), postAnswer: vi.fn(), postOpenTab: vi.fn(), postOpenRowConversation: vi.fn(), fetchChanges: vi.fn(), postSeenChanges: vi.fn(), postState: vi.fn(), fetchItems: vi.fn(),
}))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))

import YourTurn from '../../../src/features/deck/YourTurn.jsx'
import { DeckApiError } from '../../../src/features/deck/deckApi.js'
import { applyDeckFrame, getSnapshot as getDeckSnapshot, resetDeck } from '../../../src/features/deck/deckState.js'
import { resetBoard } from '../../../src/features/deck/boardState.js'
import { resetSeats } from '../../../src/features/deck/seatState.js'
import { resetSort } from '../../../src/features/deck/sortState.js'
import { chooseDisplay, resetDisplay } from '../../../src/features/deck/displayState.js'
import { getSnapshot as getPrefills } from '../../../src/state/inputPrefill.js'
import { getSnapshot as getSessionsSnapshot, setActiveId, setSessions } from '../../../src/state/sessions.js'
import { setOverlay } from '../../../src/state/ui.js'
import { CHANGES, QUESTION, SAMPLE_RESPONSE } from './sampleYourTurn.js'

const WAY = [{ id: 1, level: 'goal', title: 'Ship Deck' }, { id: 2, level: 'project', title: 'Deck core' }, { id: 5, level: 'task', title: 'Keys' }]
const BASE = {
  description: null, purpose: null, owner: null, waiting_on: null, wait_condition: null, deliverable: null, done_evidence: null, cancel_reason: null, start_planned: null, start_actual: null,
  deadline: null, deadline_with: null, health: null, permanent_key: null, source_name: null, source_id: null, labels: [], rank: null, position: 1, marks: [], candidates: [],
  created_at: '2026-12-10T09:00:00+09:00', updated_at: '2026-12-10T09:00:00+09:00', conclusion: null, recommendation: null, answer: null,
}
const DO = (id, extra = {}) => ({
  kind: 'do', path: WAY, order_key: [0, 1, id, '2026-12-25', 'personal', id],
  item: { ...BASE, id, book: 'personal', level: 'subtask', parent_id: 5, assignee: 'operator', counterpart_tab: 'tab-deck', state: 'todo', needs_human: false, due: '2026-12-25',
    title: 'Make the key again', done_condition: 'The new key works', ...extra },
})
const ANSWERED_TASK = {
  path: WAY.slice(0, 2),
  dos: [{ id: 31, title: 'Make the key again', state: 'todo' }],
  item: { ...BASE, id: 5, book: 'personal', level: 'task', parent_id: 2, assignee: 'agent_a:tiers/AP/tiers/Deck', counterpart_tab: 'tab-deck', state: 'doing', title: 'Keys',
    answer: 'I will do it at home', updated_at: '2026-12-13T09:00:00+09:00' },
}
const NEWS = {
  event_id: 77, at: '2026-12-13T08:30:00+09:00', writer_id: 'tab-deck',
  item: { ...BASE, id: 40, book: 'personal', level: 'task', parent_id: 2, assignee: 'agent_a:tiers/AP/tiers/Deck', state: 'done', title: 'Write the release note', request_text: 'Please write the release note',
    done_evidence: 'Written' },
}
const RESPONSE = { ...SAMPLE_RESPONSE, open: [QUESTION, DO(31)], answered: [ANSWERED_TASK], proposals: [], news: [NEWS], count: 3 }

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['Date'] })
  vi.setSystemTime(new Date('2026-12-13T10:00:00'))
  api.fetchYourTurn.mockResolvedValue(RESPONSE)
  api.fetchChanges.mockResolvedValue({ ok: true, changes: CHANGES })
  api.fetchItems.mockResolvedValue({ ok: true, today: '2026-12-13', books: [], machines: [], peer_machines: [], peer_unreachable: [], peer_down: {} })
  api.postOpenRowConversation.mockResolvedValue({ ok: true, tab: 'tab-deck', title: 'Deck tab', was: 'running', opened: false, fork: false, taken_over: false })
  setSessions([{ id: 'tab-deck', title: 'Deck tab', created_at: 1 }, { id: 'tab-other', title: 'Other', created_at: 2 }])
  setActiveId('tab-other')
  act(() => applyDeckFrame({ revisions: { personal: 1 }, your_turn: 3 }))
  act(() => chooseDisplay({ turnGroup: [] }))
})

afterEach(() => {
  cleanup()
  act(() => { resetDeck(); resetBoard(); resetSeats(); resetSort(); resetDisplay(); setOverlay('deck', false); setSessions([]) })
  vi.resetAllMocks()
  vi.useRealTimers()
})

const count = (name) => screen.getByTestId(`deck-switch-count-${name}`).textContent
const part = (row, testid) => row.querySelector(`[data-testid="${testid}"]`)

async function show() {
  render(<YourTurn />)
  await waitFor(() => expect(count('questions')).toBe('1'))
}

describe('the four groups', () => {
  it('counts what is left in each: the questions to answer, the dos, the proposals to decide, and the news with the cards of changes', async () => {
    await show()
    expect(['questions', 'dos', 'proposals', 'watch'].map(count)).toEqual(['1', '1', '0', '3'])
    expect(screen.getByTestId('deck-turn-switch').textContent).toBe('Questions 1Do 1Proposals 0Look 3')
  })

  it('shows only the questions and the answered rows in the question group: a do and the changes are not under them', async () => {
    await show()
    expect(screen.getAllByTestId('deck-row')).toHaveLength(1)
    expect(screen.queryByTestId('deck-do-row')).toBeNull()
    expect(screen.queryByTestId('deck-changed')).toBeNull()
    expect(screen.queryByTestId('deck-inbox')).toBeNull()
    expect(document.body.textContent).not.toContain('Changed')
  })

  it('says under an answered task where it went after the answer and which dos were made under it', async () => {
    await show()
    const answered = screen.getByTestId('deck-answered-row')
    expect(part(answered, 'deck-row-moved').textContent).toContain('Doing')
    expect(part(answered, 'deck-row-dos').textContent).toContain('Make the key again')
  })

  it('shows the do in its own group with Talk, Did it and the line for a sentence in its head, and nothing to decide', async () => {
    await show()
    fireEvent.click(screen.getByTestId('deck-switch-dos'))
    const row = screen.getByTestId('deck-do-row')
    expect(part(row, 'deck-row-title').textContent).toBe('Make the key again')
    expect(part(row, 'deck-do-condition').textContent).toContain('The new key works')
    expect(['deck-do-go', 'deck-do-did', 'deck-proposal-note-input'].map((id) => !!part(row, id))).toEqual([true, true, true])
    expect(part(row, 'deck-do-did').textContent).toBe('Did it')
    expect(screen.queryByTestId('deck-decide')).toBeNull()
    expect(screen.queryByTestId('deck-row')).toBeNull()
  })

  it('draws no cell of the holder in a do (every do is the operator\'s) and keeps it in a question', async () => {
    await show()
    expect(screen.getByTestId('deck-row').querySelector('[data-column="assignee"]')).not.toBeNull()
    fireEvent.click(screen.getByTestId('deck-switch-dos'))
    expect(screen.getByTestId('deck-do-row').querySelector('[data-column="assignee"]')).toBeNull()
    expect(screen.getByTestId('deck-do-row').querySelector('[data-column="due"]')).not.toBeNull()
  })

  it('marks a do that needs the PC with the lock and puts it in the do group', async () => {
    api.fetchYourTurn.mockResolvedValue({ ...RESPONSE, open: [DO(32, { needs_human: true, title: 'Log in at the PC' })] })
    await show().catch(() => {})
    await waitFor(() => expect(count('dos')).toBe('1'))
    fireEvent.click(screen.getByTestId('deck-switch-dos'))
    expect(part(screen.getByTestId('deck-do-row'), 'deck-row-lock')).not.toBeNull()
  })

  it('closes a do at once with Did it, sending the sentence in the line as the proof, and takes the row and the count away', async () => {
    api.postState.mockResolvedValue({ ok: true, item: DO(31).item })
    await show()
    fireEvent.click(screen.getByTestId('deck-switch-dos'))
    const row = screen.getByTestId('deck-do-row')
    fireEvent.change(part(row, 'deck-proposal-note-input'), { target: { value: ' at home, done ' } })
    fireEvent.click(part(row, 'deck-do-did'))
    await waitFor(() => expect(screen.queryByTestId('deck-do-row')).toBeNull())
    expect(api.postState).toHaveBeenCalledWith({ book: 'personal', id: 31, to: 'done', evidence: 'at home, done' })
    expect(count('dos')).toBe('0')
    expect(getDeckSnapshot().count).toBe(2)
    expect(screen.getByTestId('deck-do-empty')).not.toBeNull()
  })

  it('keeps the row and says what the backend said when the close is refused', async () => {
    api.postState.mockRejectedValue(new DeckApiError('deck_refused', 'refused', 409, ['not_found']))
    await show()
    fireEvent.click(screen.getByTestId('deck-switch-dos'))
    fireEvent.click(part(screen.getByTestId('deck-do-row'), 'deck-do-did'))
    await waitFor(() => expect(screen.getByTestId('deck-row-error')).not.toBeNull())
    expect(screen.getByTestId('deck-do-row')).not.toBeNull()
    expect(count('dos')).toBe('1')
  })

  it('goes to the conversation of the tab that made the do and writes what it is about in the field', async () => {
    await show()
    fireEvent.click(screen.getByTestId('deck-switch-dos'))
    fireEvent.click(part(screen.getByTestId('deck-do-row'), 'deck-do-go'))
    await waitFor(() => expect(getSessionsSnapshot().activeId).toBe('tab-deck'))
    expect(getPrefills()['tab-deck']).toBe("About the thing to do 'Make the key again': ")
  })

  it('reads a row of a machine that does not say its kind as a question', async () => {
    api.fetchYourTurn.mockResolvedValue({ ...RESPONSE, open: [DO(31, {}), { ...DO(33), kind: undefined, item: { ...DO(33).item, recommendation: 'yes', candidates: ['yes', 'no'] } }] })
    render(<YourTurn />)
    await waitFor(() => expect(count('dos')).toBe('1'))
    expect(count('questions')).toBe('1')
  })
})

describe('the look group', () => {
  it('has the news of a row that was asked for and done, and the cards of changes, and none of them in the proposals', async () => {
    await show()
    fireEvent.click(screen.getByTestId('deck-switch-watch'))
    expect(screen.getByTestId('deck-news-row').textContent).toContain('Write the release note')
    expect(part(screen.getByTestId('deck-news-row'), 'deck-news-request').textContent).toContain('Please write the release note')
    expect(screen.getAllByTestId('deck-changed')).toHaveLength(2)
    fireEvent.click(screen.getByTestId('deck-switch-proposals'))
    expect(screen.queryByTestId('deck-news-row')).toBeNull()
    expect(screen.queryByTestId('deck-changed')).toBeNull()
  })

  it('takes the news away with Seen through the lines of the record, with the sentence and the title as its label, and lowers the counts', async () => {
    api.postSeenChanges.mockResolvedValue({ ok: true, seen: 1, told: [] })
    api.fetchChanges.mockResolvedValue({ ok: true, changes: [] })
    await show().catch(() => {})
    await waitFor(() => expect(count('watch')).toBe('1'))
    fireEvent.click(screen.getByTestId('deck-switch-watch'))
    const row = screen.getByTestId('deck-news-row')
    fireEvent.change(part(row, 'deck-proposal-note-input'), { target: { value: 'thanks' } })
    fireEvent.click(part(row, 'deck-news-seen'))
    await waitFor(() => expect(screen.queryByTestId('deck-news-row')).toBeNull())
    expect(api.postSeenChanges).toHaveBeenCalledWith({ book: 'personal', eventIds: [77], decision: 'seen', note: 'thanks', label: 'Write the release note' })
    expect(count('watch')).toBe('0')
    expect(screen.getByTestId('deck-news-empty')).not.toBeNull()
  })
})
