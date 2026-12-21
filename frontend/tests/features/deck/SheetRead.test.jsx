// @vitest-environment jsdom
//
// The open sheet of a row as it is read: the ✎ in its head (the form comes only after it), a done row saying when it was done, the way to the row as links, the rows under it, and at its foot "Talk ›" and the field
// whose words go to the tab that holds the row. The list's done row keeps its colours and has only its title in grey.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act, waitFor, within } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchItems: vi.fn(), fetchOutlook: vi.fn(), fetchRecord: vi.fn(), postOpenRowConversation: vi.fn(), postRowMessage: vi.fn() }))
vi.mock('../../../src/transport/select.ts', () => ({ overviewSse: { subscribe: () => () => {} } }))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))
vi.mock('../../../src/features/deck/sheetSend.js', () => ({ postRowMessage: api.postRowMessage }))

import DeckSheet from '../../../src/features/deck/DeckSheet.jsx'
import ListView from '../../../src/features/deck/ListView.jsx'
import { applyBoardRead, resetBoard } from '../../../src/features/deck/boardState.js'
import { DeckApiError } from '../../../src/features/deck/deckApi.js'
import { chooseDisplay } from '../../../src/features/deck/displayState.js'
import { resetDeck } from '../../../src/features/deck/deckState.js'
import { resetFolds } from '../../../src/features/deck/foldState.js'
import { closePage, getSnapshot as getPage } from '../../../src/features/deck/pages/pageState.js'
import { resetSeats } from '../../../src/features/deck/seatState.js'
import { closeSheet, getSnapshot as getSheet, openRowSheet } from '../../../src/features/deck/sheetState.js'
import { getSnapshot as getPrefills } from '../../../src/state/inputPrefill.js'
import { getSnapshot as getSessions, setSessions } from '../../../src/state/sessions.js'
import { OUTLOOK_RESPONSE, TIER_DECK, TODAY, row } from './sampleBoard.js'

const ROWS = [
  row(1, 'goal', null, 1, 'Ship Deck'),
  row(2, 'project', 1, 1, 'Deck core', { owner: TIER_DECK }),
  row(3, 'task', 2, 1, 'Doors for the tabs', { state: 'doing', assignee: TIER_DECK }),
  row(4, 'subtask', 3, 1, 'Agree to the permission', { assignee: 'operator', due: '2026-12-13' }),
  row(5, 'task', 2, 2, 'Finished task', { state: 'done', done_at: '2026-12-21T12:01:00+09:00', done_evidence: 'It runs. PR #7', assignee: TIER_DECK }),
]
const read = () => act(async () => applyBoardRead({ items: { today: TODAY, books: [{ name: 'personal', items: ROWS, links: [], health_advice: {} }] }, outlook: OUTLOOK_RESPONSE }))
const open = async (id) => {
  render(<DeckSheet />)
  await read()
  act(() => openRowSheet('personal', id))
}

beforeEach(() => {
  api.fetchRecord.mockResolvedValue({ ok: true, events: [] })
  api.fetchItems.mockResolvedValue({ ok: true, today: TODAY, books: [{ name: 'personal', items: ROWS, links: [], health_advice: {} }] })
  api.fetchOutlook.mockResolvedValue(OUTLOOK_RESPONSE)
})
afterEach(() => {
  cleanup()
  act(() => { closeSheet(); closePage(); resetBoard(); resetDeck(); resetFolds(); resetSeats(); setSessions([]) })
  vi.resetAllMocks()
})

describe('the head of an open sheet', () => {
  it('reads the row first, and writes it only after the ✎, which says "Editing" while the form is open', async () => {
    await open(3)
    expect(screen.queryByTestId('deck-sheet-edit')).toBeNull()
    fireEvent.click(screen.getByTestId('deck-sheet-edit-open'))
    expect(screen.getByTestId('deck-sheet-edit')).toBeTruthy()
    expect(screen.getByTestId('deck-sheet-editing').textContent).toBe('Editing')
    expect(screen.queryByTestId('deck-sheet-edit-open')).toBeNull()
    expect(screen.queryByTestId('deck-sheet-talk')).toBeNull()
  })

  it('says when a done row was done, in Japan\'s time', async () => {
    await open(5)
    expect(screen.getByTestId('deck-sheet-state').textContent).toBe('✓ Done 12-21 12:01')
  })

  it('does not say a health nobody derived, and says the situation Deck derives when the row has one', async () => {
    await open(3)
    expect(screen.getByTestId('deck-sheet-fields').querySelector('[data-field="health"]')).toBeNull()
    cleanup()
    ROWS[1].situation = { level: 'at_risk', why: ['a waiting row is past its day'] }
    await open(2)
    expect(screen.getByTestId('deck-sheet-fields').querySelector('[data-field="situation"]').textContent).toContain('At risk')
    delete ROWS[1].situation
  })
})

describe('the way to a row and the rows under it', () => {
  it('goes to the page of the goal and the project from the way, and opens the rows under the row in the same sheet', async () => {
    await open(4)
    const links = screen.getAllByTestId('deck-sheet-path-link')
    expect(links.map((node) => node.textContent)).toEqual(['Ship Deck', 'Deck core', 'Doors for the tabs'])
    fireEvent.click(links[1])
    expect(getPage().page).toEqual({ kind: 'project', book: 'personal', id: 2 })
    fireEvent.click(links[2])
    expect(getSheet().target).toEqual({ kind: 'row', book: 'personal', id: 3 })
  })

  it('lists the rows under a task with who holds each, and opens one in its own sheet', async () => {
    await open(3)
    const request = screen.getByTestId('deck-sheet-request')
    expect(request.textContent).toBe('Agree to the permission')
    expect(within(screen.getByTestId('deck-sheet-requests')).getByRole('list').textContent).toContain('You')
    fireEvent.click(request)
    expect(getSheet().target).toEqual({ kind: 'row', book: 'personal', id: 4 })
  })
})

describe('the foot of an open sheet', () => {
  it('goes to the conversation of the tab that holds the row with the sentence that names the row in its field', async () => {
    setSessions([{ id: 'tab-deck', name: 'deck' }])
    api.postOpenRowConversation.mockResolvedValue({ ok: true, tab: 'tab-deck', title: 'd', was: 'running', opened: false, taken_over: false })
    await open(3)
    await act(async () => fireEvent.click(screen.getByTestId('deck-sheet-talk-go')))
    expect(api.postOpenRowConversation).toHaveBeenCalledWith({ book: 'personal', id: 3 })
    await waitFor(() => expect(getSessions().activeId).toBe('tab-deck'))
    expect(getPrefills()['tab-deck']).toBe("About the row 'Doors for the tabs': ")
  })

  it('sends the words written to the tab that holds the row, empties the field and says it went; nothing is sent while it is blank', async () => {
    api.postRowMessage.mockResolvedValue({ ok: true, tab: 'tab-deck', kept: false })
    await open(3)
    expect(screen.getByTestId('deck-sheet-talk-send').disabled).toBe(true)
    fireEvent.change(screen.getByTestId('deck-sheet-talk-input'), { target: { value: 'look at this first' } })
    await act(async () => fireEvent.click(screen.getByTestId('deck-sheet-talk-send')))
    expect(api.postRowMessage).toHaveBeenCalledWith({ book: 'personal', id: 3, text: 'look at this first' })
    expect(screen.getByTestId('deck-sheet-talk-input').value).toBe('')
    expect(screen.getByTestId('deck-sheet-talk-sent').textContent).toBe('Sent')
  })

  it('says it was kept when the tab cannot run yet, and keeps the words with the reason when the door refuses', async () => {
    api.postRowMessage.mockResolvedValueOnce({ ok: true, tab: 'tab-deck', kept: true })
    await open(3)
    fireEvent.change(screen.getByTestId('deck-sheet-talk-input'), { target: { value: 'one' } })
    await act(async () => fireEvent.click(screen.getByTestId('deck-sheet-talk-send')))
    expect(screen.getByTestId('deck-sheet-talk-sent').textContent).toContain('Kept')
    api.postRowMessage.mockRejectedValueOnce(new DeckApiError('deck_no_conversation', 'nobody', 409))
    fireEvent.change(screen.getByTestId('deck-sheet-talk-input'), { target: { value: 'two' } })
    await act(async () => fireEvent.click(screen.getByTestId('deck-sheet-talk-send')))
    expect(screen.getByTestId('deck-sheet-talk-failed').textContent).toBe('No tab on this machine can hold this row')
    expect(screen.getByTestId('deck-sheet-talk-input').value).toBe('two')
  })
})

describe('a done row of the list', () => {
  it('keeps the tag of its level, is marked done so that only its title is grey, and says the day it was done', async () => {
    act(() => chooseDisplay({ showClosed: true }))
    render(<ListView />)
    await act(async () => applyBoardRead({ items: { today: TODAY, books: [{ name: 'personal', items: ROWS, links: [], health_advice: {} }] }, outlook: OUTLOOK_RESPONSE }))
    const finished = screen.getAllByTestId('deck-list-row').find((node) => node.dataset.rowId === '5')
    expect(finished.className).toContain('deck-list-closed')
    expect(within(finished).getByTestId('deck-list-level').textContent).toBe('Task')
    expect(within(finished).getByTestId('deck-list-done-day').textContent.trim()).toBe('12-21')
    const running = screen.getAllByTestId('deck-list-row').find((node) => node.dataset.rowId === '3')
    expect(running.className).not.toContain('deck-list-closed')
  })
})

describe('the fields of the open sheet', () => {
  it('are those the row holds only, the done condition and the proof of a done row before who holds it and when, and the why after', async () => {
    await open(5)
    const keys = [...screen.getByTestId('deck-sheet-fields').querySelectorAll('[data-field]')].map((node) => node.dataset.field)
    expect(keys).toEqual(expect.arrayContaining(['done_evidence', 'assignee']))
    expect(keys.indexOf('done_evidence')).toBeLessThan(keys.indexOf('assignee'))
    expect(keys).not.toContain('deliverable')
    expect(screen.getByTestId('deck-sheet-fields').querySelector('[data-empty]')).toBeNull()
  })
})
