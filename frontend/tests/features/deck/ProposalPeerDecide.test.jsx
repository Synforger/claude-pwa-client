// @vitest-environment jsdom
//
// A proposal of the other machine is decided from this machine's screen as one of this machine's own is: "Pass" and "Take back" are in the head of its card, a box takes the sentence,
// and what is sent is carried to that machine (`postDecideOnPeer`), which writes it in its book. A machine that does not answer is said in the card (nothing was written), an old version is
// said as old, and what that machine refuses is shown row by row and the entries that pass are decided alone, as for this machine's own.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act } from '@testing-library/react'

const api = vi.hoisted(() => ({
  fetchYourTurn: vi.fn(), fetchChanges: vi.fn(), fetchItems: vi.fn(), fetchOutlook: vi.fn(),
  postDecideOnPeer: vi.fn(), postDecideProposal: vi.fn(), postWithdrawProposal: vi.fn(), postConfirmEntry: vi.fn(), postConfirm: vi.fn(),
}))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))

import ja from '../../../src/i18n/ja.json'
import YourTurn from '../../../src/features/deck/YourTurn.jsx'
import { DeckApiError } from '../../../src/features/deck/deckApi.js'
import { applyDeckFrame, resetDeck } from '../../../src/features/deck/deckState.js'
import { resetBoard } from '../../../src/features/deck/boardState.js'
import { resetSeats } from '../../../src/features/deck/seatState.js'
import { ITEMS_RESPONSE, OUTLOOK_RESPONSE } from './sampleBoard.js'
import { PEERS_ANSWER } from './samplePeers.js'
import { LOOSE, PROPOSAL, SAMPLE_RESPONSE } from './sampleYourTurn.js'

const THEIRS = {
  ...PROPOSAL, id: 9, summary: 'Home\'s tidy-up', machine: 'home', talk_url: 'http://home.test:8765/?deck=talk&book=personal&proposal=9&summary=x',
  entries: PROPOSAL.entries.map((entry) => ({ ...entry, item: { ...entry.item, machine: 'home', open_url: 'http://home.test:8765/?deck=item&book=personal&id=1' } })),
}
const THEIR_LOOSE = { ...LOOSE, machine: 'home', entries: LOOSE.entries.map((entry) => ({ ...entry, item: { ...entry.item, machine: 'home' } })) }
const RESPONSE = { ...SAMPLE_RESPONSE, open: [], proposals: [THEIRS], book_kinds: { personal: 'personal' }, ...PEERS_ANSWER }

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['Date'] })
  vi.setSystemTime(new Date('2026-12-13T10:00:00'))
  api.fetchYourTurn.mockResolvedValue(RESPONSE)
  api.fetchChanges.mockResolvedValue({ ok: true, changes: [] })
  api.fetchItems.mockResolvedValue({ ...ITEMS_RESPONSE, machines: [], ...PEERS_ANSWER })
  api.fetchOutlook.mockResolvedValue(OUTLOOK_RESPONSE)
  api.postDecideOnPeer.mockResolvedValue({ ok: true, machine: 'home', settled: 4, left: 0, told: ['tab-deck'] })
  act(() => applyDeckFrame({ revisions: { personal: 1 }, your_turn: 1 }))
})

afterEach(() => {
  cleanup()
  act(() => { resetDeck(); resetBoard(); resetSeats() })
  vi.resetAllMocks()
  vi.useRealTimers()
})

async function show(response = RESPONSE) {
  api.fetchYourTurn.mockResolvedValue(response)
  render(<YourTurn />)
  await act(async () => { await vi.advanceTimersByTimeAsync(0) })
  fireEvent.click(screen.getByTestId('deck-switch-proposals'))
}

const card = () => screen.getByTestId('deck-proposal')
const within = (testId) => card().querySelector(`[data-testid="${testId}"]`)
async function press(testId) {
  fireEvent.click(within(testId))
}
async function send(sentence = '') {
  if (sentence) fireEvent.change(screen.getByTestId('deck-proposal-note-input'), { target: { value: sentence } })
  await act(async () => { fireEvent.click(screen.getByTestId('deck-proposal-note-send')); await vi.advanceTimersByTimeAsync(0) })
}

describe('the head of a proposal of the other machine', () => {
  it('has Pass and Take back as the head of one of this machine\'s own proposals has', async () => {
    await show()
    expect(within('deck-proposal-decide')).not.toBeNull()
    expect(within('deck-proposal-withdraw')).not.toBeNull()
    expect(within('deck-proposal-talk-there').getAttribute('target')).toBe('_blank')
  })

  it('carries the pass with the sentence to that machine, and the card leaves the list', async () => {
    await show()
    await press('deck-proposal-decide')
    await send('  go, keep it small  ')
    expect(api.postDecideOnPeer).toHaveBeenCalledWith({ machine: 'home', kind: 'decide', book: 'personal', proposal: 9, note: 'go, keep it small' })
    expect(api.postDecideProposal).not.toHaveBeenCalled()
    expect(screen.queryAllByTestId('deck-proposal')).toHaveLength(0)
  })

  it('carries the taking back with its sentence the same way', async () => {
    await show()
    await press('deck-proposal-withdraw')
    await send('not now')
    expect(api.postDecideOnPeer).toHaveBeenCalledWith({ machine: 'home', kind: 'withdraw', book: 'personal', proposal: 9, note: 'not now' })
    expect(api.postWithdrawProposal).not.toHaveBeenCalled()
    expect(screen.queryAllByTestId('deck-proposal')).toHaveLength(0)
  })

  it('confirms each row of a bundle of no proposal at the other machine', async () => {
    await show({ ...RESPONSE, proposals: [THEIR_LOOSE] })
    await act(async () => { fireEvent.click(within('deck-proposal-decide')); await vi.advanceTimersByTimeAsync(0) })
    expect(api.postDecideOnPeer).toHaveBeenCalledWith({ machine: 'home', kind: 'confirm', book: 'personal', item: THEIR_LOOSE.entries[0].item.id })
    expect(api.postConfirm).not.toHaveBeenCalled()
  })
})

describe('the entries the other machine says it would refuse', () => {
  // The other machine says (`problems`) that moving "Week on a phone" would be refused there; a machine of an older version says nothing.
  const blockedTheirs = (problems) => ({
    ...THEIRS,
    blocked: 1,
    entries: THEIRS.entries.map((entry) => ({ ...entry, problems: entry.id === 13 ? problems : [] })),
  })

  it('marks the entry and the head as one of its own, in the count it is left out, and carries only the entries that pass, the sentence with the last', async () => {
    await show({ ...RESPONSE, proposals: [blockedTheirs(['parent_must_be:project'])] })
    expect(card().querySelector('[data-testid="deck-proposal-blocked"]').textContent).toContain('1 entries cannot be passed')
    expect(screen.getByTestId('deck-switch-count-proposals').textContent).toBe('0')
    api.postDecideOnPeer.mockResolvedValue({ ok: true, machine: 'home', settled: 1, left: 1, told: [] })
    await press('deck-proposal-decide')
    await send('the rest when it is mended')
    expect(api.postDecideOnPeer.mock.calls.map(([call]) => [call.kind, call.entry, call.note])).toEqual([
      ['entry', 11, undefined], ['entry', 12, undefined], ['entry', 14, 'the rest when it is mended']])
    expect(screen.getAllByTestId('deck-proposal')).toHaveLength(1)
  })

  it('shows no mark and carries the whole decision when the other machine says nothing of its entries', async () => {
    await show()
    expect(within('deck-proposal-blocked')).toBeNull()
    expect(screen.getByTestId('deck-switch-count-proposals').textContent).toBe('1')
    await press('deck-proposal-decide')
    await send('')
    expect(api.postDecideOnPeer).toHaveBeenCalledWith({ machine: 'home', kind: 'decide', book: 'personal', proposal: 9, note: '' })
  })
})

describe('what comes back', () => {
  it('has the words in Japanese as the operator reads them: the machine does not answer and nothing was written, the version is old', () => {
    expect(ja['deck.error_peer_no_answer']).toContain('向こうの機械が答えません')
    expect(ja['deck.error_peer_no_answer']).toContain('書いていません')
    expect(ja['deck.error_peer_no_answer_sent']).toContain('届いた可能性')
    expect(ja['deck.error_peer_version_old']).toContain('向こうの版が古い')
  })

  const failWith = (code, params = {}, status = 504) => api.postDecideOnPeer.mockRejectedValue(new DeckApiError(code, 'the backend\'s sentence', status, [], {}, params))

  it('says the other machine does not answer, with its name, and that nothing was written; the card stays', async () => {
    failWith('deck_peer_no_answer', { machine: 'home', sent: false })
    await show()
    await press('deck-proposal-decide')
    await send()
    const words = screen.getByTestId('deck-proposal-error-line').textContent
    expect(words).toContain('does not answer')
    expect(words).toContain('home')
    expect(words).toContain('Nothing was written')
    expect(screen.getAllByTestId('deck-proposal')).toHaveLength(1)
  })

  it('says a call that left may have been written there, and to read again', async () => {
    failWith('deck_peer_no_answer', { machine: 'home', sent: true })
    await show()
    await press('deck-proposal-decide')
    await send()
    expect(screen.getByTestId('deck-proposal-error-line').textContent).toContain('may have reached')
  })

  it('says the other machine\'s version is old', async () => {
    failWith('deck_peer_version_old', { machine: 'home' }, 409)
    await show()
    await press('deck-proposal-withdraw')
    await send()
    expect(screen.getByTestId('deck-proposal-error-line').textContent).toContain('too old')
  })

  it('shows the refusal of the other machine row by row and decides the entries that pass one by one at that machine', async () => {
    const refused = new DeckApiError('deck_refused', 'refused', 400, ['missing_field:due'], { 'missing_field:due': [`personal#${THEIRS.entries[1].item.id} 項目 ${THEIRS.entries[1].id}`] })
    api.postDecideOnPeer.mockRejectedValueOnce(refused)
    await show()
    await press('deck-proposal-decide')
    await send()
    expect(screen.getByTestId('deck-proposal-error-line').textContent).toContain('cannot be passed')
    await act(async () => { fireEvent.click(screen.getByTestId('deck-proposal-pass-rest')); await vi.advanceTimersByTimeAsync(0) })
    const entries = api.postDecideOnPeer.mock.calls.slice(1).map(([call]) => call)
    expect(entries.length).toBe(THEIRS.entries.length - 1)
    expect(entries.every((call) => call.machine === 'home' && call.kind === 'entry' && call.proposal === 9 && call.book === 'personal')).toBe(true)
    expect(entries.map((call) => call.entry)).not.toContain(THEIRS.entries[1].id)
    expect(api.postConfirmEntry).not.toHaveBeenCalled()
  })
})
