// @vitest-environment jsdom
//
// The row of a question of "your turn": the line of actions under its title (the recommendation in one line, "Talk ›", the button that decides by the recommendation and the line that writes the tab), and the
// drawer a ▸ opens (what it asks and why in sentences, its conclusion, recommendation, candidates, days, who asked and why).
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act, waitFor } from '@testing-library/react'

const api = vi.hoisted(() => ({
  fetchYourTurn: vi.fn(), postAnswer: vi.fn(), postConfirm: vi.fn(), postOpenTab: vi.fn(), postOpenRowConversation: vi.fn(), postDecideProposal: vi.fn(), postConfirmEntry: vi.fn(), postOpenProposalConversation: vi.fn(), postWithdrawProposal: vi.fn(),
  fetchChanges: vi.fn(), postSeenChanges: vi.fn(), patchItem: vi.fn(), postState: vi.fn(), postReorder: vi.fn(), fetchItems: vi.fn(), postRowMessage: vi.fn(),
}))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))
vi.mock('../../../src/features/deck/sheetSend.js', () => ({ postRowMessage: api.postRowMessage }))
// A pane has no width under jsdom: the table is laid in columns (with its line of column names) or as cards as the test says.
const wide = vi.hoisted(() => ({ value: false }))
const widthAsks = vi.hoisted(() => ({ widths: [] }))
vi.mock('../../../src/_common/useIsWide.js', () => ({ useIsWide: (_ref, minWidth) => { widthAsks.widths.push(minWidth); return wide.value } }))

import YourTurn from '../../../src/features/deck/YourTurn.jsx'
import { DeckApiError } from '../../../src/features/deck/deckApi.js'
import { applyDeckFrame, getSnapshot as getDeckSnapshot, resetDeck } from '../../../src/features/deck/deckState.js'
import { setActiveId, setSessions } from '../../../src/state/sessions.js'
import { setOverlay } from '../../../src/state/ui.js'
import { WAITING } from './sampleRealBoard.js'
import { PROPOSAL_BOARD } from './sampleProposalBoard.js'
import { resetBoard } from '../../../src/features/deck/boardState.js'
import { resetSeats } from '../../../src/features/deck/seatState.js'
import { chooseDisplay, resetDisplay } from '../../../src/features/deck/displayState.js'
import { COLUMNS_FROM_PX } from '../../../src/features/deck/table/tableWidth.js'
import { resetSort } from '../../../src/features/deck/sortState.js'
import { CHANGES, DECISION, LOOSE, OPEN_TALK, PROPOSAL, QUESTION, RECHECKING, SAMPLE_RESPONSE, TASK_QUESTION, answeredVersionOf } from './sampleYourTurn.js'

beforeEach(() => {
  // Only the date is fake: the days of the rows are written against it, and the timers the screen waits on stay real.
  vi.useFakeTimers({ toFake: ['Date'] })
  vi.setSystemTime(new Date('2026-12-13T10:00:00'))
  api.fetchYourTurn.mockResolvedValue(SAMPLE_RESPONSE)
  api.fetchChanges.mockResolvedValue({ ok: true, changes: [] })
  // the bar of the split reads the rows of the books (for the tiers it offers), so the board has an answer
  api.fetchItems.mockResolvedValue({ ok: true, today: '2026-12-13', books: [], machines: [], peer_machines: [], peer_unreachable: [], peer_down: {} })
  api.postOpenTab.mockResolvedValue({ ok: true, tab: 'tab-deck', title: 'Deck tab', was: 'running', opened: false, fork: false })
  // The one door of "to the conversation" of a row: it answers with the tab of the row (its own, unless the backend moved the row on).
  api.postOpenRowConversation.mockImplementation(async () => ({
    ok: true, tab: 'tab-deck', title: 'Deck tab', was: 'running', opened: false, fork: false, taken_over: false, }))
  setSessions([{ id: 'tab-deck', title: 'Deck tab', created_at: 1 }, { id: 'tab-other', title: 'Other', created_at: 2 }])
  setActiveId('tab-other')
  act(() => applyDeckFrame({ revisions: { personal: 1 }, your_turn: 2 }))
  // The questions start under the bands of days and without the task column; what is tried here is about the questions themselves, so the headings are left off and the task is a column.
  act(() => chooseDisplay({ turnGroup: [], turnColumns: ['project', 'task', 'state', 'due', 'deadline', 'tab', 'assignee'] }))
})

afterEach(() => {
  cleanup()
  act(() => { resetDeck(); resetBoard(); resetSeats(); resetSort(); resetDisplay(); setOverlay('deck', false); setSessions([]) })
  wide.value = false
  vi.resetAllMocks()
  vi.useRealTimers()
})

const rowOf = (title) => screen.getAllByTestId('deck-row').find((row) => row.textContent.includes(title))
const textOf = (row, testid) => row.querySelector(`[data-testid="${testid}"]`)?.textContent
const part = (row, testid) => row.querySelector(`[data-testid="${testid}"]`)

async function show() {
  render(<YourTurn />)
  await screen.findByTestId('deck-group-open')
}


describe('the line of actions of a question', () => {
  it('holds "Talk ›", the button that decides by the recommendation and the one line that writes the tab, with no drawer opened', async () => {
    await show()
    const actions = part(rowOf('Where do the books live?'), 'deck-turn-actions')
    expect(textOf(actions, 'deck-row-go')).toBe('Talk ›')
    expect(textOf(actions, 'deck-decide')).toBe('Decide by the recommendation')
    expect(part(actions, 'deck-row-send-input')).not.toBeNull()
    expect(part(rowOf('Where do the books live?'), 'deck-row-drawer')).toBeNull()
  })

  it('writes the tab that holds the row in the words of the sheet: the sentence goes as the operator\'s own, and what came of it is said under the line', async () => {
    api.postRowMessage.mockResolvedValueOnce({ ok: true, tab: 'tab-deck', kept: false })
    await show()
    const row = rowOf('Where do the books live?')
    expect(part(row, 'deck-row-send-send').disabled).toBe(true)
    fireEvent.change(part(row, 'deck-row-send-input'), { target: { value: 'Take the small one' } })
    await act(async () => fireEvent.click(part(row, 'deck-row-send-send')))
    expect(api.postRowMessage).toHaveBeenCalledWith({ book: 'personal', id: 13, text: 'Take the small one' })
    expect(textOf(row, 'deck-row-send-sent')).toBe('Sent')
    expect(part(row, 'deck-row-send-input').value).toBe('')
    api.postRowMessage.mockRejectedValueOnce(new DeckApiError('deck_no_conversation', 'no tab', 409))
    fireEvent.change(part(row, 'deck-row-send-input'), { target: { value: 'Again' } })
    await act(async () => fireEvent.click(part(row, 'deck-row-send-send')))
    expect(part(row, 'deck-row-send-failed')).not.toBeNull()
    expect(part(row, 'deck-row-send-input').value).toBe('Again')
  })

  it('says the recommendation in one line under the title, and a press opens it whole and shuts it again', async () => {
    await show()
    const line = part(rowOf('Where do the books live?'), 'deck-row-recommend')
    expect(line.getAttribute('aria-expanded')).toBe('false')
    fireEvent.click(line)
    expect(line.getAttribute('aria-expanded')).toBe('true')
    expect(line.parentElement.className).toContain('deck-turn-recommend-open')
    fireEvent.click(line)
    expect(line.getAttribute('aria-expanded')).toBe('false')
  })

  it('keeps the recommendation beside the button of the head, not in it: a button holds no button, and a press on the recommendation does not go to the conversation', async () => {
    await show()
    const row = rowOf('Where do the books live?')
    expect(row.querySelector('button button')).toBeNull()
    expect(part(row, 'deck-row-head').contains(part(row, 'deck-row-recommend'))).toBe(false)
    fireEvent.click(part(row, 'deck-row-recommend'))
    expect(api.postOpenRowConversation).not.toHaveBeenCalled()
  })
})

describe('the drawer', () => {
  const open = (title) => fireEvent.click(part(rowOf(title), 'deck-row-toggle'))

  it('opens with the ▸ and shows the conclusion, the recommendation, the candidates with the recommended one marked, the days, who asked and why', async () => {
    await show()
    open('Where do the books live?')
    const row = rowOf('Where do the books live?')
    expect(part(row, 'deck-row-toggle').getAttribute('aria-expanded')).toBe('true')
    expect(textOf(row, 'deck-drawer-conclusion')).toContain('One file for each boundary')
    expect(part(row, 'deck-drawer-recommendation')).toBeNull()
    expect(textOf(row, 'deck-row-recommend')).toContain('Under the boundary')
    const candidates = [...row.querySelectorAll('[data-testid="deck-drawer-candidates"] .deck-turn-candidate')]
    expect(candidates.map((candidate) => candidate.textContent)).toEqual(['Under the boundary', 'In the state folder'])
    expect(candidates[0].className).toContain('deck-turn-candidate-recommended')
    expect(part(row, 'deck-drawer-days').querySelector('dd').textContent).toBe('due 12/13 · ⚑ 12/15 (the operator)')
    expect(textOf(row, 'deck-drawer-asked')).toContain('Deck tab')
    expect(textOf(row, 'deck-drawer-why')).toContain('guard can read')
    open('Where do the books live?')
    expect(part(rowOf('Where do the books live?'), 'deck-row-drawer')).toBeNull()
  })

  it('opens with what the row asks and why in sentences above the fields, made from what the row holds', async () => {
    const asked = { ...QUESTION, item: { ...QUESTION.item, owner: 'agent_a:tiers/AP/tiers/Deck', request_text: 'Decide where the books live' } }
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, open: [asked] })
    await show()
    open('Where do the books live?')
    const row = rowOf('Where do the books live?')
    const drawer = part(row, 'deck-row-drawer')
    expect(drawer.firstElementChild.dataset.testid).toBe('deck-drawer-summary')
    expect(textOf(row, 'deck-drawer-summary-ask')).toBe("AP / Deck asks 'Where do the books live?' within Ship Deck › Deck core › Tables and rules.")
    expect(textOf(row, 'deck-drawer-summary-conclusion')).toBe('Conclusion so far: One file for each boundary')
    expect(textOf(row, 'deck-drawer-summary-offer')).toBe("Recommended: 'Under the boundary'. Candidates: Under the boundary / In the state folder. Due: 12/13 ⚑ 12/15.")
    expect(textOf(row, 'deck-drawer-summary-why')).toBe('Why it is asked: The books must live where the guard can read them')
    expect(textOf(row, 'deck-drawer-summary-request')).toBe('Asked in these words: Decide where the books live')
  })

  it('leaves out the sentence of a part the row has no value for, and keeps the one that says what it asks', async () => {
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, open: [OPEN_TALK] })
    await show()
    open('How should the week look on a phone?')
    const row = rowOf('How should the week look on a phone?')
    expect(textOf(row, 'deck-drawer-summary-ask')).toContain("'How should the week look on a phone?'")
    for (const name of ['conclusion', 'why', 'request']) expect(part(row, `deck-drawer-summary-${name}`)).toBeNull()
    expect(textOf(row, 'deck-drawer-summary-offer')).toBe('Due: 12/9.')
  })

  it('leaves out a field the row does not have, and has no button for a row with no recommendation', async () => {
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, open: [OPEN_TALK] })
    await show()
    open('How should the week look on a phone?')
    const row = rowOf('How should the week look on a phone?')
    expect(part(row, 'deck-drawer-recommendation')).toBeNull()
    expect(part(row, 'deck-drawer-candidates')).toBeNull()
    expect(part(row, 'deck-decide')).toBeNull()
  })

  it('decides by the recommendation with one button, and the row moves to "answered" with its answer, the open count going down', async () => {
    api.postAnswer.mockResolvedValue({ ok: true, item: answeredVersionOf(DECISION, 'Yes'), told: [] })
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, open: [DECISION, QUESTION] })
    await show()
    open('Spend on the extra seat?')
    fireEvent.click(part(rowOf('Spend on the extra seat?'), 'deck-decide'))
    await waitFor(() => expect(screen.getAllByTestId('deck-answered-row')).toHaveLength(2))
    expect(api.postAnswer).toHaveBeenCalledWith({ book: 'personal', id: 19, recommend: true })
    expect(screen.getAllByTestId('deck-row')).toHaveLength(1)
    expect(getDeckSnapshot().count).toBe(1)
  })

  it('has the button on a row only a human can finish too, with the note that a different answer is said in the conversation, and no field', async () => {
    api.postAnswer.mockResolvedValue({ ok: true, item: answeredVersionOf(QUESTION, 'Under the boundary'), told: [] })
    await show()
    const row = rowOf('Where do the books live?')
    expect(part(row, 'deck-row-lock')).not.toBeNull()
    open('Where do the books live?')
    expect(textOf(row, 'deck-row-human')).toContain('different answer in the conversation')
    expect([...row.querySelectorAll('input')].map((node) => node.dataset.testid)).toEqual(['deck-row-send-input'])
    fireEvent.click(part(row, 'deck-decide'))
    await waitFor(() => expect(api.postAnswer).toHaveBeenCalledWith({ book: 'personal', id: 13, recommend: true }))
  })

  it('lists a task that asks beside a request made for the operator: the task\'s title with the question under it, the question\'s own day, and the one 🔒 mark', async () => {
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, open: [TASK_QUESTION, OPEN_TALK] })
    await show()
    expect(screen.getAllByTestId('deck-row')).toHaveLength(2)
    const row = rowOf('Build the seat')
    expect(textOf(row, 'deck-row-title')).toBe('Build the seat')
    expect(textOf(row, 'deck-row-question')).toBe('Asks: Which seat to buy?')
    expect(textOf(row, 'deck-row-state')).toBe('Waiting')
    expect(textOf(row, 'deck-row-due')).toBe('due 12/14')
    expect(part(row, 'deck-row-lock').getAttribute('aria-label')).toBe('Needs you at the PC')
    expect(part(rowOf('How should the week look on a phone?'), 'deck-row-lock')).toBeNull()
    expect(part(rowOf('How should the week look on a phone?'), 'deck-row-question')).toBeNull()
  })

  it('says "the maker is checking" on a request the maker was asked about and keeps it in the list, and says nothing on the others', async () => {
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, open: [RECHECKING, OPEN_TALK] })
    await show()
    expect(screen.getAllByTestId('deck-row')).toHaveLength(2)
    expect(textOf(rowOf('Stop the Windows VM'), 'deck-row-recheck')).toBe('The maker is checking whether it is still needed')
    expect(part(rowOf('How should the week look on a phone?'), 'deck-row-recheck')).toBeNull()
  })

  it('opens the drawer of a task that asks with the sentence of its question and the fields it was asked with, and the 🔒 note names the PC', async () => {
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, open: [TASK_QUESTION] })
    await show()
    open('Build the seat')
    const row = rowOf('Build the seat')
    expect(textOf(row, 'deck-drawer-summary-ask')).toBe("AP / Deck asks 'Which seat to buy?' on the task 'Build the seat' within Ship Deck › Deck core.")
    expect(textOf(row, 'deck-drawer-conclusion')).toContain('Two seats fit')
    expect(part(row, 'deck-drawer-recommendation')).toBeNull()
    expect(textOf(row, 'deck-row-recommend')).toContain('The small one')
    expect(part(row, 'deck-drawer-days').querySelector('dd').textContent).toBe('due 12/14')
    expect(textOf(row, 'deck-row-human')).toContain('needs you at the PC')
  })

  it('decides a task that asks by the recommendation and it moves to "answered" with its answer', async () => {
    api.postAnswer.mockResolvedValue({ ok: true, item: { ...TASK_QUESTION.item, state: 'doing', answer: 'The small one', waiting_on: null, wait_condition: null, question_due: null, needs_human: false }, told: [] })
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, open: [TASK_QUESTION] })
    await show()
    open('Build the seat')
    fireEvent.click(part(rowOf('Build the seat'), 'deck-decide'))
    const answered = () => screen.queryAllByTestId('deck-answered-row').find((row) => row.textContent.includes('Build the seat'))
    await waitFor(() => expect(answered()).toBeTruthy())
    expect(api.postAnswer).toHaveBeenCalledWith({ book: 'personal', id: 31, recommend: true })
    expect(textOf(answered(), 'deck-row-answer')).toBe('Answer: The small one')
    expect(screen.queryAllByTestId('deck-row')).toHaveLength(0)
  })

  it('keeps the row and shows the reason when the backend refuses', async () => {
    api.postAnswer.mockRejectedValue(new DeckApiError('deck_refused', 'その行は操作者の物ではありません', 409))
    await show()
    open('Where do the books live?')
    fireEvent.click(part(rowOf('Where do the books live?'), 'deck-decide'))
    expect((await screen.findByTestId('deck-row-error')).textContent).toBe('その行は操作者の物ではありません')
    expect(screen.getAllByTestId('deck-row')).toHaveLength(2)
    expect(part(rowOf('Where do the books live?'), 'deck-decide').disabled).toBe(false)
  })

  it('shows the answer and the proof of the operator\'s words on an answered row, with no button', async () => {
    const said = { ...SAMPLE_RESPONSE.answered[0], item: { ...SAMPLE_RESPONSE.answered[0].item, done_evidence: 'operator said: take rows' } }
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, answered: [said] })
    await show()
    fireEvent.click(part(screen.getByTestId('deck-answered-row'), 'deck-row-toggle'))
    const row = screen.getByTestId('deck-answered-row')
    expect(textOf(row, 'deck-drawer-answer')).toContain('items')
    expect(textOf(row, 'deck-drawer-evidence')).toContain('operator said: take rows')
    expect(part(row, 'deck-decide')).toBeNull()
  })
})
