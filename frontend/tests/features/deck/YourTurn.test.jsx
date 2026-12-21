// @vitest-environment jsdom
//
// "Your turn": what waits for the operator, in the rows of a table that are shut at first, with the places they belong to as tags in their own columns; the ▸ opens the
// drawer of a row (first what it asks and why in sentences, then its conclusion, recommendation, candidates, days, who asked and why) with the one button
// that decides by the recommendation; every row of every group has a "Talk ›" that goes to the conversation of its tab, opening the tab first when it sleeps or is gone,
// writes the question's sentence in its input field and keeps which question the talk is about.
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
import { getSnapshot as getPrefills } from '../../../src/state/inputPrefill.js'
import { getSnapshot as getSessionsSnapshot, setActiveId, setSessions } from '../../../src/state/sessions.js'
import { getSnapshot as getUiSnapshot, setOverlay } from '../../../src/state/ui.js'
import { WAITING, realYourTurn } from './sampleRealBoard.js'
import { PROPOSAL_BOARD } from './sampleProposalBoard.js'
import { getSnapshot as getBoardSnapshot, resetBoard } from '../../../src/features/deck/boardState.js'
import { resetSeats } from '../../../src/features/deck/seatState.js'
import { chooseDisplay, resetDisplay } from '../../../src/features/deck/displayState.js'
import { TURN_COLUMN_WIDTH, columnsSwitchPx } from '../../../src/features/deck/table/tableWidth.js'
import { shownTurnColumns } from '../../../src/features/deck/turn/turnShape.js'
import { resetSort } from '../../../src/features/deck/sortState.js'
import { CHANGES, DECISION, LOOSE, OPEN_TALK, PROPOSAL, QUESTION, RECHECKING, SAMPLE_RESPONSE, TASK_QUESTION, answeredVersionOf } from './sampleYourTurn.js'
import { expectButtonsZoom, keep, kept, percentOf, zoomOf, useDeviceStorage } from './zoomAssert.js'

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
const chipsOf = (row, column) => [...row.querySelectorAll(`[data-column="${column}"] [data-testid="deck-table-chip"]`)].map((chip) => chip.textContent)

async function show() {
  render(<YourTurn />)
  await screen.findByTestId('deck-group-open')
}

describe('the rows', () => {
  it('shows each row shut, with the PJ and the task it belongs to as tags, its state and its due day, and nothing of its drawer', async () => {
    await show()
    const row = rowOf('Where do the books live?')
    expect(chipsOf(row, 'project')).toEqual(['Deck core'])
    expect(chipsOf(row, 'task')).toEqual(['Tables and rules'])
    expect(chipsOf(row, 'theme')).toEqual([])
    expect(textOf(row, 'deck-row-title')).toBe('Where do the books live?')
    expect(textOf(row, 'deck-row-state')).toBe('To do')
    expect(textOf(row, 'deck-row-due')).toBe('due 12/13')
    expect(part(row, 'deck-row-toggle').getAttribute('aria-expanded')).toBe('false')
    expect(part(row, 'deck-row-drawer')).toBeNull()
    expect(part(row, 'deck-row-conclusion')).toBeNull()
    // what is pressed needs no drawer: the recommendation, the button that decides by it and the line that writes the tab stand on the row
    expect(textOf(row, 'deck-row-recommend')).toBe('Recommended: Under the boundary')
    expect(part(row, 'deck-decide')).not.toBeNull()
    expect(part(row, 'deck-row-send-input')).not.toBeNull()
  })

  it('puts every value in a cell of its own column, empty where the row has none, in the same order in every row', async () => {
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, open: [QUESTION, OPEN_TALK] })
    await show()
    for (const title of ['Where do the books live?', 'How should the week look on a phone?']) {
      const columns = [...rowOf(title).querySelectorAll('[data-column]')].map((cell) => cell.dataset.column)
      expect(columns).toEqual(['name', 'project', 'task', 'state', 'due', 'deadline', 'tab', 'assignee', 'go'])
    }
    expect(rowOf('How should the week look on a phone?').querySelector('[data-column="deadline"]').textContent).toBe('')
    expect(rowOf('Where do the books live?').querySelector('[data-column="deadline"]').textContent).toBe('⚑ 12/15')
  })

  it('names the columns once over the first group, and draws the rows as cards with the names in them when the pane is narrow', async () => {
    wide.value = true
    await show()
    expect(screen.getByTestId('deck-table-head').textContent).toContain('Counterpart tab')
    expect(document.querySelectorAll('[data-testid="deck-table-head"]')).toHaveLength(1)
    expect(document.querySelector('.deck-turn-table')?.classList.contains('deck-table-narrow')).toBe(false)
    cleanup()
    wide.value = false
    await show()
    expect(document.querySelector('[data-testid="deck-table-head"]')).toBeNull()
    expect(document.querySelector('.deck-turn-table')?.classList.contains('deck-table-narrow')).toBe(true)
    expect(rowOf('Where do the books live?').querySelector('[data-column="deadline"]').getAttribute('data-label')).toBe('⚑ Deadline')
  })

  it('gives the two groups of the questions in the order open, answered, with their counts, and leaves the proposals to their own view', async () => {
    await show()
    const titles = [...document.querySelectorAll('.deck-group-title')].map((title) => title.textContent)
    expect(titles).toEqual(['Questions (2)', 'Answered (1)'])
    expect(screen.queryByTestId('deck-group-proposals')).toBeNull()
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

describe('going to the conversation', () => {
  it('asks the door of the row and moves to the tab it answers with, leaving the Deck screen, when the head of a row is pressed', async () => {
    act(() => setOverlay('deck', true))
    await show()
    fireEvent.click(part(rowOf('Where do the books live?'), 'deck-row-head'))
    await waitFor(() => expect(getSessionsSnapshot().activeId).toBe('tab-deck'))
    expect(getUiSnapshot().overlays.deck).toBe(false)
    expect(api.postOpenRowConversation).toHaveBeenCalledTimes(1)
    expect(api.postOpenTab).not.toHaveBeenCalled()
  })

  it('moves to the same conversation when the "Talk ›" at the right of the row is pressed', async () => {
    act(() => setOverlay('deck', true))
    await show()
    const go = part(rowOf('Where do the books live?'), 'deck-row-go')
    expect(go.textContent).toBe('Talk ›')
    fireEvent.click(go)
    await waitFor(() => expect(getSessionsSnapshot().activeId).toBe('tab-deck'))
    expect(getUiSnapshot().overlays.deck).toBe(false)
  })

  it('writes the question\'s sentence in the input field of the tab it moves to, and makes no fork', async () => {
    act(() => setOverlay('deck', true))
    await show()
    fireEvent.click(part(rowOf('Where do the books live?'), 'deck-row-go'))
    await waitFor(() => expect(getSessionsSnapshot().activeId).toBe('tab-deck'))
    expect(getPrefills()['tab-deck']).toBe("About the question 'Where do the books live?': ")
    expect(getSessionsSnapshot().sessions.map((session) => session.id)).toEqual(['tab-deck', 'tab-other'])
  })

  it('goes through the row to the tab that holds it when the row\'s own tab is gone from the list, and moves to that tab', async () => {
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, open: [OPEN_TALK] })
    api.postOpenRowConversation.mockResolvedValue({ ok: true, tab: 'tab-deck', title: 'Deck tab', was: 'running', opened: false, fork: false, taken_over: true })
    act(() => setOverlay('deck', true))
    await show()
    const row = rowOf('How should the week look on a phone?')
    expect(part(row, 'deck-row-tab')).toBeNull()
    expect(row.textContent).not.toContain('tab-gone')
    expect(textOf(row, 'deck-row-tab-note')).toBe('Not open')
    expect(textOf(row, 'deck-row-due')).toBe('due 12/9')
    expect(part(row, 'deck-row-due').className).toContain('deck-row-due-late')
    fireEvent.click(part(row, 'deck-row-go'))
    await waitFor(() => expect(getSessionsSnapshot().activeId).toBe('tab-deck'))
    expect(api.postOpenRowConversation).toHaveBeenCalledWith({ book: OPEN_TALK.item.book, id: OPEN_TALK.item.id })
    expect(api.postOpenTab).not.toHaveBeenCalled()
  })

  it('stays on the screen and says so when no tab holds the row', async () => {
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, open: [OPEN_TALK] })
    api.postOpenRowConversation.mockRejectedValue(new DeckApiError('deck_no_conversation', 'No tab holds this row, so there is no conversation to go to.', 409))
    act(() => setOverlay('deck', true))
    await show()
    fireEvent.click(part(rowOf('How should the week look on a phone?'), 'deck-row-head'))
    expect((await screen.findByTestId('deck-row-error')).textContent).toBe('No tab holds this row, so there is no conversation to go to.')
    expect(getSessionsSnapshot().activeId).toBe('tab-other')
    expect(getUiSnapshot().overlays.deck).toBe(true)
  })

  it('has a way to a conversation for a row that has no tab at all', async () => {
    const loose = { ...OPEN_TALK, item: { ...OPEN_TALK.item, counterpart_tab: null } }
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, open: [loose] })
    api.postOpenRowConversation.mockResolvedValue({ ok: true, tab: 'tab-deck', title: 'Deck tab', was: 'running', opened: false, fork: false, taken_over: true })
    act(() => setOverlay('deck', true))
    await show()
    fireEvent.click(part(rowOf('How should the week look on a phone?'), 'deck-row-go'))
    await waitFor(() => expect(getSessionsSnapshot().activeId).toBe('tab-deck'))
    expect(api.postOpenRowConversation).toHaveBeenCalledTimes(1)
  })

  it('puts the "Talk ›" on the answered rows too', async () => {
    act(() => setOverlay('deck', true))
    await show()
    fireEvent.click(part(screen.getByTestId('deck-answered-row'), 'deck-row-go'))
    await waitFor(() => expect(getSessionsSnapshot().activeId).toBe('tab-deck'))
  })
})

describe('the changed column', () => {
  const inbox = async () => {
    api.fetchChanges.mockResolvedValue({ ok: true, changes: CHANGES })
    await show()
    await waitFor(() => expect(textOf(screen.getByTestId('deck-turn-switch'), 'deck-switch-count-watch')).toBe('2'))
    fireEvent.click(screen.getByTestId('deck-switch-watch'))
  }
  const cards = () => screen.getAllByTestId('deck-changed')
  const entryOf = (title) => screen.getAllByTestId('deck-changed-entry').find((entry) => textOf(entry, 'deck-changed-title') === title)

  it('stands in the look group beside the news, with the cards of the tabs and days, and adds its cards to the count of the switch and not to the proposals', async () => {
    await inbox()
    expect([...document.querySelectorAll('.deck-group-title')].map((title) => title.textContent)).toEqual(['Done, as you asked (0)', 'Changed (2)'])
    expect(cards().map((card) => [textOf(card, 'deck-changed-day'), textOf(card, 'deck-changed-count')])).toEqual([['2026-12-13', '4 rows'], ['2026-12-12', '1 rows']])
    expect(textOf(cards()[0], 'deck-changed-tab')).toBe('Deck tab')
    expect(part(cards()[0], 'deck-changed-body')).toBeNull()
  })

  it('opens into the rows with what each changed: old → new, a cancel with its reason, a row that was made, a new place', async () => {
    await inbox()
    fireEvent.click(part(cards()[0], 'deck-row-toggle'))
    expect([...entryOf('Tables').querySelectorAll('[data-testid="deck-proposal-diff"]')].map((diff) => diff.textContent)).toEqual(['TitleTables and rules→Tables', 'Done conditionTests pass→Tests pass and are listed'])
    expect(textOf(entryOf('Old idea'), 'deck-changed-cancel')).toBe('Cancel: Replaced by the board')
    expect(part(entryOf('Phone app'), 'deck-changed-made')).not.toBeNull()
    expect(textOf(entryOf('Week on a phone'), 'deck-changed-order')).toBe('Moved from place 3 to place 1')
  })

  const head = (card) => part(card, 'deck-changed-actions')
  const labelOfFirst = '4 rows on 2026-12-13'
  // A line of the record that a tab wrote, as the backend gives it (the one of the sample is not exported)
  const changeLine = (eventId, itemId, kind, payload, title, writer = 'tab-deck') => ({
    book: 'personal', event_id: eventId, item_id: itemId, at: '2026-12-13T09:10:00+09:00', writer_id: writer, writer_alive: writer === 'tab-deck', kind, payload: { ...payload, review: true },
    item: { id: itemId, book: 'personal', level: 'task', title, state: 'todo', parent_id: 2, position: 0, labels: [] },
  })

  it('has "Talk ›", "Seen", "Put back" and the line for a sentence in the head of a shut card, whether the tab is alive or gone', async () => {
    api.fetchChanges.mockResolvedValue({ ok: true, changes: [...CHANGES, changeLine(50, 12, 'fields_changed', { title: { from: 'a', to: 'b' } }, 'Lost', 'tab-gone')] })
    await show()
    await waitFor(() => expect(textOf(screen.getByTestId('deck-turn-switch'), 'deck-switch-count-watch')).toBe('3'))
    fireEvent.click(screen.getByTestId('deck-switch-watch'))
    expect(cards()).toHaveLength(3)
    for (const card of cards()) {
      expect(part(card, 'deck-changed-body')).toBeNull()
      expect(['deck-changed-go', 'deck-changed-seen', 'deck-changed-revert-all', 'deck-proposal-note-input'].map((id) => !!part(head(card), id))).toEqual([true, true, true, true])
    }
    expect(part(cards()[0], 'deck-changed-seen').textContent).toBe('Seen')
    expect(part(cards()[0], 'deck-changed-go').textContent).toBe('Talk ›')
    expect(part(cards()[0], 'deck-proposal-note-input').value).toBe('')
  })

  it('goes to the conversation of the tab that wrote the changes and only writes what they are about in its field', async () => {
    await inbox()
    fireEvent.click(part(cards()[0], 'deck-changed-go'))
    await waitFor(() => expect(getSessionsSnapshot().activeId).toBe('tab-deck'))
    expect(getPrefills()['tab-deck']).toBe(`About the changes '${labelOfFirst}': `)
    expect(api.postSeenChanges).not.toHaveBeenCalled()
    expect(api.postOpenRowConversation).not.toHaveBeenCalled()
  })

  it('goes by the door of the first row to the tab of the tier when the tab that wrote the changes is gone', async () => {
    api.fetchChanges.mockResolvedValue({ ok: true, changes: [changeLine(50, 12, 'fields_changed', { title: { from: 'a', to: 'b' } }, 'Lost', 'tab-gone')] })
    await show()
    fireEvent.click(screen.getByTestId('deck-switch-watch'))
    fireEvent.click(await screen.findByTestId('deck-changed-go'))
    await waitFor(() => expect(getSessionsSnapshot().activeId).toBe('tab-deck'))
    expect(api.postOpenRowConversation).toHaveBeenCalledWith({ book: 'personal', id: 12 })
    expect(api.postOpenTab).not.toHaveBeenCalled()
    expect(getPrefills()['tab-deck']).toBe("About the changes '1 rows on 2026-12-13': ")
  })

  it('takes a card out of the column with "Seen" in the head, with the sentence in the line when there is one', async () => {
    api.postSeenChanges.mockResolvedValue({ ok: true, seen: 5, told: ['tab-deck'] })
    await inbox()
    fireEvent.change(part(cards()[0], 'deck-proposal-note-input'), { target: { value: '  looks fine  ' } })
    fireEvent.click(part(cards()[0], 'deck-changed-seen'))
    await waitFor(() => expect(cards()).toHaveLength(1))
    expect(api.postSeenChanges).toHaveBeenCalledWith({ book: 'personal', eventIds: [31, 32, 33, 34, 35], decision: 'seen', note: 'looks fine', label: labelOfFirst })
  })

  it('has no "Seen" inside the open card any more (the one in the head is the only one)', async () => {
    await inbox()
    fireEvent.click(part(cards()[0], 'deck-row-toggle'))
    expect(cards()[0].querySelectorAll('[data-testid="deck-changed-seen"]')).toHaveLength(1)
    expect(part(part(cards()[0], 'deck-changed-body'), 'deck-changed-seen')).toBeNull()
  })

  it('puts back every change of the card that has a way back, marks them seen once with the sentence as "reverted" and takes the card out', async () => {
    api.patchItem.mockResolvedValue({ ok: true })
    api.postState.mockResolvedValue({ ok: true })
    api.postReorder.mockResolvedValue({ ok: true })
    api.postSeenChanges.mockResolvedValue({ ok: true, seen: 5, told: ['tab-deck'] })
    await inbox()
    fireEvent.change(part(cards()[0], 'deck-proposal-note-input'), { target: { value: 'not this way' } })
    fireEvent.click(part(cards()[0], 'deck-changed-revert-all'))
    await waitFor(() => expect(cards()).toHaveLength(1))
    expect(api.patchItem).toHaveBeenCalledWith({ book: 'personal', id: 5, changes: { title: 'Tables and rules', done_condition: 'Tests pass' } })
    expect(api.postState).toHaveBeenCalledWith({ book: 'personal', id: 6, to: 'todo' })
    expect(api.postState).toHaveBeenCalledWith({ book: 'personal', id: 40, to: 'cancelled', reason: 'put back' })
    expect(api.postReorder).toHaveBeenCalledTimes(1)
    expect(api.postSeenChanges).toHaveBeenCalledTimes(1)
    expect(api.postSeenChanges).toHaveBeenCalledWith({ book: 'personal', eventIds: [31, 32, 33, 34, 35], decision: 'reverted', note: 'not this way', label: labelOfFirst })
  })

  it('leaves the changes with no way back in the card and says which, marking only the ones put back', async () => {
    api.patchItem.mockResolvedValue({ ok: true })
    api.postSeenChanges.mockResolvedValue({ ok: true, seen: 1, told: ['tab-deck'] })
    api.fetchChanges.mockResolvedValue({ ok: true, changes: [
      changeLine(61, 7, 'state_changed', { from: 'todo', to: 'doing' }, 'Started it'),
      changeLine(60, 5, 'fields_changed', { title: { from: 'Old title', to: 'New title' } }, 'New title'),
    ] })
    await show()
    fireEvent.click(screen.getByTestId('deck-switch-watch'))
    fireEvent.click(await screen.findByTestId('deck-changed-revert-all'))
    expect((await screen.findByTestId('deck-changed-left')).textContent).toContain('“Started it”')
    expect(api.patchItem).toHaveBeenCalledWith({ book: 'personal', id: 5, changes: { title: 'Old title' } })
    expect(api.postSeenChanges).toHaveBeenCalledWith({ book: 'personal', eventIds: [60], decision: 'reverted', note: '', label: '2 rows on 2026-12-13' })
    expect(cards()).toHaveLength(1)
    fireEvent.click(part(cards()[0], 'deck-row-toggle'))
    expect(screen.getAllByTestId('deck-changed-entry').map((entry) => textOf(entry, 'deck-changed-title'))).toEqual(['Started it'])
  })

  it('keeps the change of state of a row whose fields were put back, in the card, and says so', async () => {
    api.patchItem.mockResolvedValue({ ok: true })
    api.postSeenChanges.mockResolvedValue({ ok: true, seen: 1, told: [] })
    api.fetchChanges.mockResolvedValue({ ok: true, changes: [
      changeLine(71, 5, 'state_changed', { from: 'todo', to: 'doing' }, 'Both'),
      changeLine(70, 5, 'fields_changed', { title: { from: 'Old title', to: 'Both' } }, 'Both'),
    ] })
    await show()
    fireEvent.click(screen.getByTestId('deck-switch-watch'))
    fireEvent.click(await screen.findByTestId('deck-changed-revert-all'))
    expect((await screen.findByTestId('deck-changed-left')).textContent).toContain('“Both”')
    expect(api.postSeenChanges).toHaveBeenCalledWith(expect.objectContaining({ eventIds: [70], decision: 'reverted' }))
    expect(cards()).toHaveLength(1)
  })

  it('cannot put back a card whose changes all have no way back, but can mark it seen', async () => {
    api.fetchChanges.mockResolvedValue({ ok: true, changes: [changeLine(61, 7, 'state_changed', { from: 'todo', to: 'doing' }, 'Started it')] })
    await show()
    fireEvent.click(screen.getByTestId('deck-switch-watch'))
    expect((await screen.findByTestId('deck-changed-revert-all')).disabled).toBe(true)
    expect(screen.getByTestId('deck-changed-seen').disabled).toBe(false)
  })

  it('keeps the sentence and the card, and says what the backend said, when a change cannot be put back', async () => {
    api.patchItem.mockRejectedValue(new DeckApiError('deck_refused', 'その題は使えません', 409))
    await inbox()
    fireEvent.change(part(cards()[0], 'deck-proposal-note-input'), { target: { value: 'try' } })
    fireEvent.click(part(cards()[0], 'deck-changed-revert-all'))
    expect((await screen.findByTestId('deck-changed-error-line')).textContent).toBe('その題は使えません')
    expect(part(cards()[0], 'deck-proposal-note-input').value).toBe('try')
    expect(api.postSeenChanges).not.toHaveBeenCalled()
    expect(cards()).toHaveLength(2)
  })

  it('cannot be pressed or written in while a press is on its way', async () => {
    let finish
    api.postSeenChanges.mockReturnValue(new Promise((resolve) => { finish = resolve }))
    await inbox()
    fireEvent.click(part(cards()[0], 'deck-changed-seen'))
    await waitFor(() => expect(part(cards()[0], 'deck-changed-revert-all').disabled).toBe(true))
    expect([part(cards()[0], 'deck-changed-seen').disabled, part(cards()[0], 'deck-proposal-note-input').disabled]).toEqual([true, true])
    await act(async () => finish({ ok: true, seen: 5, told: [] }))
  })

  it('puts a row back through the operator\'s own door with the old values, then marks its lines seen and takes the row out of the card', async () => {
    api.patchItem.mockResolvedValue({ ok: true })
    api.postSeenChanges.mockResolvedValue({ ok: true, seen: 2 })
    await inbox()
    fireEvent.click(part(cards()[0], 'deck-row-toggle'))
    fireEvent.click(part(entryOf('Tables'), 'deck-changed-revert'))
    await waitFor(() => expect(entryOf('Tables')).toBeUndefined())
    expect(api.patchItem).toHaveBeenCalledWith({ book: 'personal', id: 5, changes: { title: 'Tables and rules', done_condition: 'Tests pass' } })
    expect(api.postSeenChanges).toHaveBeenCalledWith({ book: 'personal', eventIds: [31, 32] })
  })

  it('puts a cancelled row back to todo, and a made row away by cancelling it', async () => {
    api.postState.mockResolvedValue({ ok: true })
    api.postSeenChanges.mockResolvedValue({ ok: true, seen: 1 })
    await inbox()
    fireEvent.click(part(cards()[0], 'deck-row-toggle'))
    fireEvent.click(part(entryOf('Old idea'), 'deck-changed-revert'))
    await waitFor(() => expect(api.postState).toHaveBeenCalledWith({ book: 'personal', id: 6, to: 'todo' }))
    fireEvent.click(part(entryOf('Phone app'), 'deck-changed-revert'))
    await waitFor(() => expect(api.postState).toHaveBeenCalledWith({ book: 'personal', id: 40, to: 'cancelled', reason: 'put back' }))
  })

  it('shows what the backend says when a row cannot be put back, and keeps it', async () => {
    api.patchItem.mockRejectedValue(new DeckApiError('deck_refused', 'その題は使えません', 409))
    await inbox()
    fireEvent.click(part(cards()[0], 'deck-row-toggle'))
    fireEvent.click(part(entryOf('Tables'), 'deck-changed-revert'))
    expect((await screen.findByTestId('deck-changed-error')).textContent).toBe('その題は使えません')
    expect(entryOf('Tables')).not.toBeUndefined()
  })

  it('says nothing is waiting when no change is unseen', async () => {
    await show()
    fireEvent.click(screen.getByTestId('deck-switch-watch'))
    expect(screen.getByTestId('deck-changed-empty')).not.toBeNull()
  })
})

describe('the proposals', () => {
  beforeEach(() => {
    api.fetchItems.mockResolvedValue(PROPOSAL_BOARD)
  })
  const proposalsView = async () => {
    await show()
    fireEvent.click(screen.getByTestId('deck-switch-proposals'))
  }
  const card = () => screen.getByTestId('deck-proposal')
  const openCard = async () => {
    await proposalsView()
    fireEvent.click(part(card(), 'deck-row-toggle'))
    await waitFor(() => expect(screen.getAllByTestId('deck-proposal-entry').length).toBeGreaterThan(0))
    // the rows of the book come as the drawer opens; the tree is drawn from them
    await waitFor(() => expect(getBoardSnapshot().loaded).toBe(true))
  }
  const entryOf = (title) => screen.getAllByTestId('deck-proposal-entry').find((entry) => entry.closest('[data-testid="deck-list-row"]').querySelector('[data-testid="deck-list-title"]').textContent === title)
  const rowOfTitle = (title) => screen.getAllByTestId('deck-list-row').find((row) => row.querySelector('[data-testid="deck-list-title"]')?.textContent === title)

  it('switches between the questions and the proposals, each with its count', async () => {
    await show()
    expect(textOf(screen.getByTestId('deck-turn-switch'), 'deck-switch-count-questions')).toBe('2')
    expect(textOf(screen.getByTestId('deck-turn-switch'), 'deck-switch-count-proposals')).toBe('1')
    expect(screen.getByTestId('deck-switch-questions').getAttribute('aria-selected')).toBe('true')
    fireEvent.click(screen.getByTestId('deck-switch-proposals'))
    expect(screen.getByTestId('deck-inbox')).not.toBeNull()
    expect(screen.queryByTestId('deck-group-open')).toBeNull()
    fireEvent.click(screen.getByTestId('deck-switch-questions'))
    expect(screen.getByTestId('deck-group-open')).not.toBeNull()
  })

  it('shows a proposal shut as one card read like a pull request: what it does as the heading, the counts and the places under it, who put it forward, why, and out of what talk', async () => {
    await proposalsView()
    await waitFor(() => expect(getBoardSnapshot().loaded).toBe(true))
    expect(textOf(card(), 'deck-proposal-title')).toBe('Put a map screen under Deck core and tidy three of its tasks')
    expect(textOf(card(), 'deck-proposal-counts')).toBe('add 1 · move 1 · cancel 1 · change 1')
    // the places it goes to are tags of the theme and the PJ, the same tags as the table's cells
    expect(textOf(card(), 'deck-proposal-route')).toContain('Goes to:')
    expect([...part(card(), 'deck-proposal-route').querySelectorAll('[data-testid="deck-table-chip"]')].map((chip) => [chip.className.match(/deck-table-chip-(\w+)/)[1], chip.textContent])).toEqual([['goal', 'Ship Deck'], ['project', 'Deck core'], ['project', 'Deck views']])
    expect(textOf(card(), 'deck-proposal-by')).toBe('AP / Deck · Deck tab')
    expect(textOf(card(), 'deck-proposal-reason')).toBe('Why: The week needs a map of the screens')
    expect(textOf(card(), 'deck-proposal-context')).toBe('From the conversation: operator: "the week has no map of the screens"\nthe tab saw three tasks that no longer fit')
    expect(part(card(), 'deck-proposal-body')).toBeNull()
    expect(part(card(), 'deck-proposal-note-input').value).toBe('')
  })

  it('has in the head of a card shut, beside "Talk ›", "Pass" and "Take back", and no button at the bottom of the card', async () => {
    await proposalsView()
    const actions = part(card(), 'deck-proposal-actions')
    expect([...actions.querySelectorAll('button')].map((button) => button.textContent)).toEqual(['Talk ›', 'Pass', 'Take back'])
    expect(textOf(card(), 'deck-proposal-decide')).toBe('Pass')
    fireEvent.click(part(card(), 'deck-row-toggle'))
    await waitFor(() => expect(part(card(), 'deck-proposal-body')).not.toBeNull())
    expect(part(card(), 'deck-proposal-body').querySelector('[data-testid="deck-proposal-decide"]')).toBeNull()
    expect(card().querySelectorAll('[data-testid="deck-proposal-decide"]')).toHaveLength(1)
  })

  it('has one line for a sentence in the head, always, among the buttons, with no "Send" and no "Cancel"; writing in it sends nothing', async () => {
    await proposalsView()
    const line = part(part(card(), 'deck-proposal-actions'), 'deck-proposal-note-input')
    expect(line.tagName).toBe('INPUT')
    expect(line.getAttribute('placeholder')).toBe('A word (optional)')
    fireEvent.change(line, { target: { value: 'a word' } })
    fireEvent.keyDown(line, { key: 'Enter' })
    expect(part(card(), 'deck-proposal-note-send')).toBeNull()
    expect(part(card(), 'deck-proposal-note-cancel')).toBeNull()
    expect(api.postDecideProposal).not.toHaveBeenCalled()
    expect(api.postWithdrawProposal).not.toHaveBeenCalled()
  })

  it('decides at once with the press of "Pass", with the sentence of the line trimmed, and the card goes', async () => {
    api.postDecideProposal.mockResolvedValue({ ok: true, settled: 4, left: 0, told: ['tab-deck'] })
    await proposalsView()
    fireEvent.change(part(card(), 'deck-proposal-note-input'), { target: { value: '  keep the legend small ' } })
    fireEvent.click(part(card(), 'deck-proposal-decide'))
    await waitFor(() => expect(screen.queryByTestId('deck-proposal')).toBeNull())
    expect(api.postDecideProposal).toHaveBeenCalledWith({ book: 'personal', proposal: 4, note: 'keep the legend small' })
  })

  it('takes back at once with the press of "Take back", with the sentence of the line, and the card goes', async () => {
    api.postWithdrawProposal.mockResolvedValue({ ok: true, taken: 4, told: ['tab-deck'] })
    await proposalsView()
    fireEvent.change(part(card(), 'deck-proposal-note-input'), { target: { value: 'the legend comes first' } })
    fireEvent.click(part(card(), 'deck-proposal-withdraw'))
    await waitFor(() => expect(screen.queryByTestId('deck-proposal')).toBeNull())
    expect(api.postWithdrawProposal).toHaveBeenCalledWith({ book: 'personal', proposal: 4, note: 'the legend comes first' })
  })

  it('never shows the name of the bundle nor the id of a tab', async () => {
    await proposalsView()
    expect(card().textContent).not.toContain('map ·')
    expect(card().querySelector('.deck-proposal-name')).toBeNull()
    expect(card().textContent).not.toMatch(/tab-deck|ses_/)
  })

  it('names the titles of its first rows and what it does to them instead of a sentence when it was made before the tabs gave one, and names the tier of its first row', async () => {
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, proposals: [{ ...PROPOSAL, summary: '', context: '', tier: 'agent_a:tiers/AP/tiers/Deck' }] })
    await proposalsView()
    const [first, second] = PROPOSAL.entries.map((entry) => entry.item.title)
    expect(textOf(card(), 'deck-proposal-title')).toBe(`“${first}” “${second}” and ${PROPOSAL.entries.length - 2} more (add 1 · move 1 · cancel 1 · change 1)`)
    expect(part(card(), 'deck-proposal-counts')).toBeNull()
    expect(part(card(), 'deck-proposal-context')).toBeNull()
    expect(textOf(card(), 'deck-proposal-by')).toBe('AP / Deck · Deck tab')
  })

  it('goes to the conversation of the proposal through its own door, and moves to the tab the door answers with', async () => {
    api.postOpenProposalConversation.mockResolvedValue({ ok: true, tab: 'tab-deck', title: 'Deck tab', was: 'running', opened: false, fork: false })
    act(() => setOverlay('deck', true))
    await proposalsView()
    fireEvent.click(part(card(), 'deck-proposal-go'))
    await waitFor(() => expect(getSessionsSnapshot().activeId).toBe('tab-deck'))
    expect(api.postOpenProposalConversation).toHaveBeenCalledWith({ book: 'personal', proposal: 4 })
    expect(api.postOpenTab).not.toHaveBeenCalled()
    expect(getUiSnapshot().overlays.deck).toBe(false)
  })

  it('shows "Talk ›" for a proposal whose tab is gone too, and the button that takes it back: pressing it takes the proposal back and the card goes', async () => {
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, proposals: [{ ...PROPOSAL, tab: 'ses_gone1234', tab_alive: false }] })
    api.postWithdrawProposal.mockResolvedValue({ ok: true, taken: 4, told: [] })
    await proposalsView()
    expect(textOf(card(), 'deck-proposal-by')).toBe('AP / Deck')
    expect(card().textContent).not.toContain('ses_')
    expect(textOf(card(), 'deck-proposal-go')).toBe('Talk ›')
    expect(textOf(card(), 'deck-proposal-withdraw')).toBe('Take back')
    fireEvent.click(part(card(), 'deck-proposal-withdraw'))
    await waitFor(() => expect(screen.queryByTestId('deck-proposal')).toBeNull())
    expect(api.postWithdrawProposal).toHaveBeenCalledWith({ book: 'personal', proposal: 4, note: '' })
    expect(api.postOpenProposalConversation).not.toHaveBeenCalled()
    expect(api.postOpenTab).not.toHaveBeenCalled()
  })

  it('shows "Talk ›" and "Take back" for a proposal whose tab is alive too', async () => {
    await proposalsView()
    expect(part(card(), 'deck-proposal-go')).not.toBeNull()
    expect(textOf(card(), 'deck-proposal-withdraw')).toBe('Take back')
  })

  it('shows "Pass" only for the rows of no proposal: no "Talk ›", no "Take back"', async () => {
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, proposals: [LOOSE] })
    await proposalsView()
    expect(part(card(), 'deck-proposal-go')).toBeNull()
    expect(part(card(), 'deck-proposal-withdraw')).toBeNull()
    expect(textOf(card(), 'deck-proposal-decide')).toBe('Pass')
    expect(part(card(), 'deck-proposal-note-input')).toBeNull()
  })

  it('keeps the card and says so when taking the proposal back fails', async () => {
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, proposals: [{ ...PROPOSAL, tab_alive: false }] })
    api.postWithdrawProposal.mockRejectedValue(new DeckApiError('deck_not_found', 'その提案はありません', 404))
    await proposalsView()
    fireEvent.click(part(card(), 'deck-proposal-withdraw'))
    await screen.findByTestId('deck-proposal-error-line')
    expect(card()).not.toBeNull()
  })

  it('goes to the conversation of a proposal whose tab is gone through the same door, which answers with the tab of its tier', async () => {
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, proposals: [{ ...PROPOSAL, tab: 'ses_gone1234', tab_alive: false }] })
    api.postOpenProposalConversation.mockResolvedValue({ ok: true, tab: 'tab-deck', title: 'Deck tab', was: 'running', opened: false, fork: false })
    act(() => setOverlay('deck', true))
    await proposalsView()
    fireEvent.click(part(card(), 'deck-proposal-go'))
    await waitFor(() => expect(getSessionsSnapshot().activeId).toBe('tab-deck'))
    expect(api.postOpenProposalConversation).toHaveBeenCalledWith({ book: 'personal', proposal: 4 })
    expect(api.postOpenTab).not.toHaveBeenCalled()
    expect(api.postWithdrawProposal).not.toHaveBeenCalled()
  })

  it('says a gone tab is closed without its id when the door refuses with the sentence that names it', async () => {
    api.postOpenProposalConversation.mockRejectedValue(new DeckApiError('deck_tab_gone', 'そのタブはもうありません: ses_gone1234', 404))
    await proposalsView()
    fireEvent.click(part(card(), 'deck-proposal-go'))
    const line = await screen.findByTestId('deck-proposal-error-line')
    expect(line.textContent).toBe('That tab is closed now')
    expect(screen.getByTestId('deck-inbox').textContent).not.toContain('ses_')
  })

  it('opens into the list\'s own rows: the goal, the project and the rows of the entries, each in the colour and the columns of its level', async () => {
    await openCard()
    const tree = screen.getByTestId('deck-proposal-tree')
    expect([...tree.querySelectorAll('[data-level="goal"],[data-level="project"]')].map((row) => [row.dataset.level, row.querySelector('[data-testid="deck-list-title"]').textContent])).toEqual([
      ['goal', 'Ship Deck'], ['project', 'Deck core'], ['project', 'Deck views'],
    ])
    const task = rowOfTitle('Tables and rules')
    expect(task.className).toContain('deck-task')
    expect([...task.querySelectorAll('[data-col]')].map((cell) => cell.dataset.col)).toEqual(['state', 'due', 'deadline', 'marks', 'tier', 'condition'])
    expect(textOf(task, 'deck-list-condition')).toBe('Done when: Tests pass')
    expect(part(task, 'deck-list-handle')).toBeNull()
    expect(textOf(rowOfTitle('Maybe a map screen'), 'deck-list-condition')).toBe('Done when: A map of the screens is in the plan')
  })

  it('draws a theme with how many rows under it are open and late, and without a state and a progress (it has neither)', async () => {
    await openCard()
    const theme = screen.getByTestId('deck-proposal-tree').querySelector('[data-level="goal"] .deck-goal-head')
    expect(textOf(theme, 'deck-list-theme-counts')).toBe('3 open · 1 late')
    expect(part(theme, 'deck-list-goal-progress')).toBeNull()
    expect(part(theme, 'deck-list-derived-state')).toBeNull()
  })

  it('puts a + before the row to add, a → before the row that moves, a ✕ and the reason before the row to cancel, and old → new for a change', async () => {
    await openCard()
    expect(textOf(rowOfTitle('Maybe a map screen'), 'deck-proposal-sign')).toBe('+')
    const moved = rowOfTitle('Week on a phone')
    expect(textOf(moved, 'deck-proposal-sign')).toBe('→')
    expect(moved.closest('[data-row-id="3"]')).not.toBeNull()
    expect(entryOf('Week on a phone').querySelector('[data-field="parent_id"]').textContent).toBe('Moves toDeck core→Deck views')
    const cancelled = rowOfTitle('Old idea')
    expect(textOf(cancelled, 'deck-proposal-sign')).toBe('✕')
    expect(part(cancelled, 'deck-list-title').className).toContain('deck-proposal-struck')
    expect(textOf(cancelled, 'deck-proposal-cancel')).toBe('Cancel: No longer needed')
    expect(part(rowOfTitle('Tables and rules'), 'deck-proposal-sign')).toBeNull()
    const diffs = [...entryOf('Tables and rules').querySelectorAll('[data-testid="deck-proposal-diff"]')]
    expect(diffs.map((diff) => diff.textContent)).toEqual(['TitleTables and rules→Tables', '⚑ Deadlinenone→2026-12-20', 'Promised tonone→the client'])
  })

  it('shows faintly the rows that are in the place the rows land in now, a few of them, and says how many more the list has', async () => {
    await openCard()
    const beside = ['Neighbour 1', 'Neighbour 2', 'Neighbour 3', 'Neighbour 4']
    for (const title of beside) expect(rowOfTitle(title).className).toContain('deck-list-way')
    expect(rowOfTitle('Neighbour 5')).toBeUndefined()
    expect(rowOfTitle('Views plan').className).toContain('deck-list-way')
    expect(part(rowOfTitle('Neighbour 1'), 'deck-proposal-entry')).toBeNull()
    expect(rowOfTitle('Tables and rules').className).not.toContain('deck-list-way')
    expect(textOf(screen.getByTestId('deck-proposal-tree'), 'deck-proposal-more')).toBe('2 more rows in the list')
  })

  it('opens the drawer of a row that is pressed, the same one the rows of the questions have, and shuts it when it is pressed again', async () => {
    await openCard()
    const task = rowOfTitle('Tables and rules')
    expect(part(task, 'deck-row-drawer')).toBeNull()
    fireEvent.click(part(task, 'deck-proposal-row'))
    expect(part(rowOfTitle('Tables and rules'), 'deck-row-drawer')).not.toBeNull()
    expect(textOf(rowOfTitle('Tables and rules'), 'deck-drawer-days')).toBe('Daysdue 12/13')
    fireEvent.click(part(rowOfTitle('Tables and rules'), 'deck-proposal-row'))
    expect(part(rowOfTitle('Tables and rules'), 'deck-row-drawer')).toBeNull()
  })

  it('draws the way from what the proposal carries while the book has not been read', async () => {
    api.fetchItems.mockRejectedValue(new DeckApiError('network', '', 0))
    await proposalsView()
    fireEvent.click(part(card(), 'deck-row-toggle'))
    await waitFor(() => expect(screen.getAllByTestId('deck-proposal-entry').length).toBeGreaterThan(0))
    expect(rowOfTitle('Ship Deck')).not.toBeUndefined()
    expect(rowOfTitle('Deck core')).not.toBeUndefined()
    expect(textOf(rowOfTitle('Maybe a map screen'), 'deck-proposal-sign')).toBe('+')
  })

  it('decides the whole bundle with the one press of the "Pass" of the head, and the card leaves', async () => {
    api.postDecideProposal.mockResolvedValue({ ok: true, settled: 4, left: 0, told: ['tab-deck'] })
    await openCard()
    fireEvent.click(part(card(), 'deck-proposal-decide'))
    await waitFor(() => expect(screen.queryByTestId('deck-proposal')).toBeNull())
    expect(api.postDecideProposal).toHaveBeenCalledWith({ book: 'personal', proposal: 4, note: '' })
  })

  it('decides one entry alone, and the card keeps the others, one fewer', async () => {
    api.postConfirmEntry.mockResolvedValue({ ok: true, settled: 1, left: 3, told: [] })
    await openCard()
    fireEvent.click(part(entryOf('Tables and rules'), 'deck-proposal-confirm'))
    await waitFor(() => expect(textOf(card(), 'deck-proposal-counts')).toBe('add 1 · move 1 · cancel 1'))
    expect(api.postConfirmEntry).toHaveBeenCalledWith({ book: 'personal', proposal: 4, entry: 12 })
    expect(entryOf('Tables and rules')).toBeUndefined()
  })

  // The entry that moves "Week on a phone" under another project is one the rules would refuse now (the backend says so in `problems`, before anyone presses anything).
  const withBlocked = (problems = ['parent_must_be:project']) => ({
    ...PROPOSAL,
    blocked: 1,
    entries: PROPOSAL.entries.map((entry) => (entry.id === 13 ? { ...entry, problems } : { ...entry, problems: [] })),
  })

  it('says in the head of the card and on the entry that cannot be passed why, before any button is pressed, and offers no button for that entry', async () => {
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, proposals: [withBlocked(['parent_must_be:project_or_goal', 'missing_field:purpose'])] })
    await openCard()
    expect(textOf(card(), 'deck-proposal-blocked')).toBe('1 entries cannot be passed. The bundle is not in the count until the tab that put it forward mends them')
    expect(textOf(entryOf('Week on a phone'), 'deck-proposal-entry-blocked')).toMatch(/^This entry cannot be passed: .*Purpose.*the parent it goes under is neither a PJ nor a theme$/)
    expect(part(entryOf('Week on a phone'), 'deck-proposal-confirm')).toBeNull()
    expect(part(entryOf('Tables and rules'), 'deck-proposal-confirm')).not.toBeNull()
    expect(part(entryOf('Tables and rules'), 'deck-proposal-entry-blocked')).toBeNull()
  })

  it('does not count a bundle that holds an entry the rules would refuse in the proposals of the switch', async () => {
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, proposals: [withBlocked()] })
    await show()
    expect(textOf(screen.getByTestId('deck-turn-switch'), 'deck-switch-count-proposals')).toBe('0')
  })

  it('decides only the entries that pass with "Pass", the sentence going with the last, and keeps the bundle with the entry that is left', async () => {
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, proposals: [withBlocked()] })
    api.postConfirmEntry.mockResolvedValue({ ok: true, settled: 1, left: 1, told: [] })
    await proposalsView()
    fireEvent.change(part(card(), 'deck-proposal-note-input'), { target: { value: 'the rest when it is mended' } })
    fireEvent.click(part(card(), 'deck-proposal-decide'))
    await waitFor(() => expect(api.postConfirmEntry).toHaveBeenCalledTimes(3))
    expect(api.postDecideProposal).not.toHaveBeenCalled()
    expect(api.postConfirmEntry.mock.calls.map(([call]) => [call.entry, call.note])).toEqual([[11, undefined], [12, undefined], [14, 'the rest when it is mended']])
    await waitFor(() => expect(part(card(), 'deck-proposal-note-input').value).toBe(''))
    expect(screen.getByTestId('deck-proposal')).not.toBeNull()
  })

  it('offers no "Pass" for a bundle in which no entry passes', async () => {
    const none = { ...PROPOSAL, blocked: PROPOSAL.entries.length, entries: PROPOSAL.entries.map((entry) => ({ ...entry, problems: ['missing_field:purpose'] })) }
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, proposals: [none] })
    await proposalsView()
    expect(part(card(), 'deck-proposal-decide').disabled).toBe(true)
  })

  it('words the button of an entry "Pass only this row" and the button of the head "Pass", apart from the "Decide by the recommendation" of a question', async () => {
    await openCard()
    expect(textOf(entryOf('Maybe a map screen'), 'deck-proposal-confirm')).toBe('Pass only this row')
    expect(textOf(entryOf('Tables and rules'), 'deck-proposal-confirm')).toBe('Pass only this row')
    expect(textOf(card(), 'deck-proposal-decide')).toBe('Pass')
  })

  it('shows what the backend says when a decision is refused, and keeps the card', async () => {
    api.postDecideProposal.mockRejectedValue(new DeckApiError('deck_refused', '先に done_condition を埋めてください', 409))
    await openCard()
    fireEvent.change(part(card(), 'deck-proposal-note-input'), { target: { value: 'go' } })
    fireEvent.click(part(card(), 'deck-proposal-decide'))
    expect((await screen.findByTestId('deck-proposal-error-line')).textContent).toBe('先に done_condition を埋めてください')
    expect(screen.getByTestId('deck-proposal')).not.toBeNull()
    // the sentence stays in the line, and the buttons can be pressed again
    expect(part(card(), 'deck-proposal-note-input').value).toBe('go')
    expect(part(card(), 'deck-proposal-decide').disabled).toBe(false)
    expect(part(card(), 'deck-proposal-withdraw').disabled).toBe(false)
  })

  it('keeps both buttons and the line shut while a decision is on its way, so that it is not sent twice nor taken back at the same time', async () => {
    let settle
    api.postDecideProposal.mockReturnValue(new Promise((resolve) => { settle = resolve }))
    await openCard()
    fireEvent.click(part(card(), 'deck-proposal-decide'))
    await waitFor(() => expect(part(card(), 'deck-proposal-decide').disabled).toBe(true))
    expect(part(card(), 'deck-proposal-withdraw').disabled).toBe(true)
    expect(part(card(), 'deck-proposal-note-input').disabled).toBe(true)
    fireEvent.click(part(card(), 'deck-proposal-withdraw'))
    fireEvent.click(part(card(), 'deck-proposal-decide'))
    expect(api.postDecideProposal).toHaveBeenCalledTimes(1)
    expect(api.postWithdrawProposal).not.toHaveBeenCalled()
    await act(async () => { settle({ ok: true, settled: 4, left: 0, told: [] }) })
    await waitFor(() => expect(screen.queryByTestId('deck-proposal')).toBeNull())
  })

  it('keeps the provisional rows that are in no proposal in a card whose heading says so, with the tier of the row\'s owner and no way to a conversation, decided row by row', async () => {
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, proposals: [LOOSE] })
    api.postConfirm.mockResolvedValue({ ok: true, item: { ...LOOSE.entries[0].item, state: 'todo' } })
    await proposalsView()
    expect(textOf(card(), 'deck-proposal-title')).toBe('1 provisional rows in no bundle')
    expect(textOf(card(), 'deck-proposal-by')).toBe('AP / Deck')
    expect(part(card(), 'deck-proposal-go')).toBeNull()
    fireEvent.click(part(card(), 'deck-row-toggle'))
    fireEvent.click(await screen.findByTestId('deck-proposal-decide'))
    await waitFor(() => expect(screen.queryByTestId('deck-proposal')).toBeNull())
    expect(api.postConfirm).toHaveBeenCalledWith({ book: 'personal', id: 10 })
    expect(api.postDecideProposal).not.toHaveBeenCalled()
  })

  it('marks a fork as the tab of the card when the tab that put it forward is one', async () => {
    setSessions([{ id: 'tab-deck', title: 'Deck tab', created_at: 1, parent_id: 'tab-other' }, { id: 'tab-other', title: 'Other', created_at: 2 }])
    await proposalsView()
    expect(textOf(card(), 'deck-proposal-by')).toBe('AP / Deck · ⑂ Deck tab')
  })

  it('says no tab has put anything forward when there is no proposal', async () => {
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, proposals: [] })
    await proposalsView()
    expect(screen.getByTestId('deck-proposals-empty')).not.toBeNull()
  })

  it('has no id of a tab that is gone in the words of the questions or of the proposals, whichever view the operator reads', async () => {
    const gone = { ...OPEN_TALK, item: { ...OPEN_TALK.item, counterpart_tab: 'ses_gone1234' } }
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, open: [gone], proposals: [{ ...PROPOSAL, tab: 'ses_gone1234' }] })
    await show()
    expect(screen.getByTestId('deck-your-turn').textContent).not.toContain('ses_')
    fireEvent.click(screen.getByTestId('deck-switch-proposals'))
    fireEvent.click(part(card(), 'deck-row-toggle'))
    await waitFor(() => expect(screen.getAllByTestId('deck-proposal-entry').length).toBeGreaterThan(0))
    expect(screen.getByTestId('deck-your-turn').textContent).not.toContain('ses_')
  })
})

describe('a notebook in the shape of the operator\'s: the questions stand under the standing rows', () => {
  it('shows the place of each question: its PJ and "waiting for a decision" as the task, and shows all of the twenty questions', async () => {
    api.fetchYourTurn.mockResolvedValue(realYourTurn())
    await show()
    await waitFor(() => expect(chipsOf(screen.getAllByTestId('deck-row')[0], 'task')).toHaveLength(1))
    const rows = screen.getAllByTestId('deck-row')
    expect(rows).toHaveLength(22)
    for (const row of rows) {
      expect(chipsOf(row, 'task')).toEqual([WAITING])
      expect(chipsOf(row, 'project')).toHaveLength(1)
    }
    expect(screen.getAllByTestId('deck-answered-row')).toHaveLength(4)
    for (const row of screen.getAllByTestId('deck-answered-row')) expect(chipsOf(row, 'task')).toEqual([WAITING])
  })
})

describe('the zoom', () => {
  useDeviceStorage()

  it('asks for the columns it starts with by the width the pane has at the zoom: drawn smaller, the same pane holds a wider row, so the cards turn into a table', async () => {
    const columns = shownTurnColumns({ columns: null, groups: ['due'] })
    const start = columnsSwitchPx(columns, columns, TURN_COLUMN_WIDTH)
    widthAsks.widths.length = 0
    keep({ turn: 0.5 })
    await show()
    expect(widthAsks.widths).toContain(start * 0.5)
    expect(widthAsks.widths).not.toContain(start)
  })

  it('has its buttons at the right of the heading, a zoom of its own for the questions and another for the proposals, each kept for its own screen', async () => {
    keep({ gantt: 0.5, proposals: 0.5 })
    await show()
    expect(screen.getByTestId('deck-your-turn').querySelector('.deck-turn-bar [data-testid="deck-zoom"]')).not.toBeNull()
    expect(percentOf('turn')).toBe('100%')
    await expectButtonsZoom('turn')
    // the proposals are another screen: they start from what was kept for them, and the questions' zoom is not theirs
    fireEvent.click(screen.getByTestId('deck-switch-proposals'))
    expect(percentOf('proposals')).toBe('50%')
    expect(zoomOf('proposals')).toBe(0.5)
    fireEvent.click(screen.getByTestId('deck-zoom-in'))
    await waitFor(() => expect(kept()).toEqual({ gantt: 0.5, proposals: 0.625 }))
    fireEvent.click(screen.getByTestId('deck-switch-questions'))
    expect(percentOf('turn')).toBe('100%')
    expect(zoomOf('turn')).toBe(1)
  })
})