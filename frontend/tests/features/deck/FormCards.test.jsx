// @vitest-environment jsdom
//
// The form of a card of "your turn": the head says under the title what the operator last said about it (the first words, with the day) or that they have not
// touched it; the opened card of a question reads from the top "what happened since", "where it stands now", "what each choice does" (one line for each
// candidate) and the recommendation with its reason; the opened card of a proposal reads what happened since, where it stands, what passing it does and why. A question
// of the old form has none of the parts and keeps its drawer as it was.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act } from '@testing-library/react'

const api = vi.hoisted(() => ({
  fetchYourTurn: vi.fn(), postAnswer: vi.fn(), postConfirm: vi.fn(), postOpenTab: vi.fn(), postOpenRowConversation: vi.fn(), postDecideProposal: vi.fn(), postConfirmEntry: vi.fn(),
  postOpenProposalConversation: vi.fn(), fetchChanges: vi.fn(), postSeenChanges: vi.fn(), patchItem: vi.fn(), postState: vi.fn(), postReorder: vi.fn(), fetchItems: vi.fn(),
}))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))

import YourTurn from '../../../src/features/deck/YourTurn.jsx'
import { applyDeckFrame, resetDeck } from '../../../src/features/deck/deckState.js'
import { resetBoard } from '../../../src/features/deck/boardState.js'
import { resetSeats } from '../../../src/features/deck/seatState.js'
import { resetSort } from '../../../src/features/deck/sortState.js'
import { chooseDisplay, resetDisplay } from '../../../src/features/deck/displayState.js'
import { setOverlay } from '../../../src/state/ui.js'
import { setSessions } from '../../../src/state/sessions.js'
import { FORM_PROPOSAL, FORM_QUESTION, FORM_QUESTION_UNTOUCHED, OLD_FORM_QUESTION, PROPOSAL, SAMPLE_RESPONSE } from './sampleYourTurn.js'

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['Date'] })
  vi.setSystemTime(new Date('2026-12-13T10:00:00'))
  api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, open: [FORM_QUESTION, FORM_QUESTION_UNTOUCHED, OLD_FORM_QUESTION], proposals: [FORM_PROPOSAL, { ...PROPOSAL, last_touch: null }] })
  api.fetchChanges.mockResolvedValue({ ok: true, changes: [] })
  api.fetchItems.mockResolvedValue({ ok: true, today: '2026-12-13', books: [], machines: [], peer_machines: [], peer_unreachable: [], peer_down: {} })
  setSessions([{ id: 'tab-deck', title: 'Deck tab', created_at: 1 }])
  act(() => applyDeckFrame({ revisions: { personal: 1 }, your_turn: 2 }))
  act(() => chooseDisplay({ turnGroup: [] }))
})

afterEach(() => {
  cleanup()
  act(() => { resetDeck(); resetBoard(); resetSeats(); resetSort(); resetDisplay(); setOverlay('deck', false); setSessions([]) })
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

describe('the head of a question', () => {
  it('says under the title when the operator last touched it and the first 60 letters of what they said, or that they have not touched it', async () => {
    await show()
    expect(textOf(rowOf('Move the conversation records'), 'deck-row-touch')).toBe(
      "Last: 12/7, you said 'はい、それでやって。ただし両方のコピーは消さずに残しておいてください。確認してから消します。それまでは触らない。'")
    expect(textOf(rowOf('Rename the screen'), 'deck-row-touch')).toBe('You have not touched this yet')
    expect(textOf(rowOf('Old-form seat'), 'deck-row-touch')).toBe('You have not touched this yet')
  })

  it('says nothing of the touch for a row of a machine of an older version, which does not carry `last_touch` at all', async () => {
    const { last_touch: _left, ...older } = FORM_QUESTION
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, open: [older], proposals: [] })
    await show()
    expect(part(rowOf('Move the conversation records'), 'deck-row-touch')).toBeNull()
  })

  it('keeps the touch line to 60 letters of the words', async () => {
    const long = 'あ'.repeat(61)
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, open: [{ ...FORM_QUESTION, last_touch: { at: '2026-12-07T21:30:00+09:00', words: long } }], proposals: [] })
    await show()
    expect(textOf(rowOf('Move the conversation records'), 'deck-row-touch')).toBe(`Last: 12/7, you said '${'あ'.repeat(60)}…'`)
  })
})

describe('the opened card of a question', () => {
  it('reads from the top: what happened since, where it stands now, what each choice does, the recommendation and why', async () => {
    await show()
    fireEvent.click(part(rowOf('Move the conversation records'), 'deck-row-toggle'))
    const form = part(rowOf('Move the conversation records'), 'deck-row-form')
    expect([...form.children].map((child) => child.getAttribute('data-testid'))).toEqual(['deck-form-since-last', 'deck-form-now', 'deck-form-outcomes', 'deck-form-recommendation'])
    expect([...form.querySelectorAll('h4')].map((title) => title.textContent)).toEqual(['What happened since', 'Where it stands now', 'What each choice does', 'Recommendation and why'])
    expect(textOf(form, 'deck-form-since-last')).toContain('You said yes on 12/07 and again on 11/22')
    expect(textOf(form, 'deck-form-now')).toContain('The work folder is still a folder of its own')
    expect([...form.querySelectorAll('[data-testid="deck-form-outcome"]')].map((one) => one.textContent)).toEqual([
      'Join them nowThe two folders become one and every tab sees every record.', 'Leave them apartNothing changes; the two copies keep growing apart.'])
    expect(textOf(form, 'deck-form-recommendation')).toBe('Recommendation and whyJoin them nowIt is one command, and it keeps both copies until you have looked.')
  })

  it('is above the sentences of the drawer, which no longer say the recommendation and the candidates a second time', async () => {
    await show()
    const row = rowOf('Move the conversation records')
    fireEvent.click(part(row, 'deck-row-toggle'))
    const drawer = part(row, 'deck-row-drawer')
    expect(drawer.firstElementChild.getAttribute('data-testid')).toBe('deck-row-form')
    expect(part(row, 'deck-drawer-recommendation')).toBeNull()
    expect(part(row, 'deck-drawer-candidates')).toBeNull()
    expect(part(row, 'deck-drawer-conclusion')).toBeNull()
  })

  it('draws no form for a question of the old form and keeps its drawer as it was', async () => {
    await show()
    const row = rowOf('Old-form seat')
    fireEvent.click(part(row, 'deck-row-toggle'))
    expect(part(row, 'deck-row-form')).toBeNull()
    expect(part(row, 'deck-drawer-recommendation')).toBeNull()
    expect(textOf(row, 'deck-row-recommend')).toContain('The small one')
    expect(part(row, 'deck-drawer-candidates')).not.toBeNull()
  })
})

describe('the card of a proposal', () => {
  const card = (name) => screen.getAllByTestId('deck-proposal').find((one) => one.textContent.includes(name))

  async function showProposals() {
    await show()
    fireEvent.click(screen.getByTestId('deck-switch-proposals'))
  }

  it('says under its heading when the operator last touched what it holds, or that they have not', async () => {
    await showProposals()
    expect(textOf(card('Put the map screen under Deck core'), 'deck-proposal-touch')).toBe("Last: 12/12, you said 'the week has no map of the screens'")
    expect(textOf(card('Put a map screen under Deck core and tidy'), 'deck-proposal-touch')).toBe('You have not touched this yet')
  })

  it('opens into what happened since, where it stands, what passing it does and why, above the tree of what it would do', async () => {
    await showProposals()
    const opened = card('Put the map screen under Deck core')
    fireEvent.click(part(opened, 'deck-row-toggle'))
    const body = part(opened, 'deck-proposal-body')
    expect(body.firstElementChild.getAttribute('data-testid')).toBe('deck-proposal-form')
    expect([...part(body, 'deck-proposal-form').querySelectorAll('h4')].map((title) => title.textContent)).toEqual([
      'What happened since', 'Where it stands now', 'What happens if you pass it', 'Why'])
    expect(textOf(body, 'deck-proposal-form-if-passed')).toContain('A map screen appears under Deck core')
    expect(textOf(body, 'deck-proposal-form-reason')).toContain('The week needs a map of the screens')
    expect(part(opened, 'deck-proposal-reason')).toBeNull()
  })

  it('keeps the reason in the head and draws no form for a bundle made before the sentences', async () => {
    await showProposals()
    const old = card('Put a map screen under Deck core and tidy')
    expect(textOf(old, 'deck-proposal-reason')).toContain('The week needs a map of the screens')
    fireEvent.click(part(old, 'deck-row-toggle'))
    expect(part(old, 'deck-proposal-form')).toBeNull()
  })
})
