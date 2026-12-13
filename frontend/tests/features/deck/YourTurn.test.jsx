// @vitest-environment jsdom
//
// "Your turn": what waits for the operator, in rows that are shut at first, with the way from the goal one step inside the other; the ▸ opens the
// drawer of a row (its conclusion, recommendation, candidates, days, who asked and why) with the one button that decides by the recommendation;
// every row of every group has a "Talk ›" that goes to the conversation of its tab, opening the tab first when it sleeps or is gone.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act, waitFor } from '@testing-library/react'

const api = vi.hoisted(() => ({
  fetchYourTurn: vi.fn(), postAnswer: vi.fn(), postConfirm: vi.fn(), postOpenTab: vi.fn(), postOpenRowConversation: vi.fn(), postDecideProposal: vi.fn(), postConfirmEntry: vi.fn(),
  fetchChanges: vi.fn(), postSeenChanges: vi.fn(), patchItem: vi.fn(), postState: vi.fn(), postReorder: vi.fn(), fetchItems: vi.fn(),
}))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))

import YourTurn from '../../../src/features/deck/YourTurn.jsx'
import { DeckApiError } from '../../../src/features/deck/deckApi.js'
import { applyDeckFrame, getSnapshot as getDeckSnapshot, resetDeck } from '../../../src/features/deck/deckState.js'
import { getSnapshot as getSessionsSnapshot, setActiveId, setSessions } from '../../../src/state/sessions.js'
import { getSnapshot as getUiSnapshot, setOverlay } from '../../../src/state/ui.js'
import { WAITING, realYourTurn } from './sampleRealBoard.js'
import { CHANGES, DECISION, LOOSE, OPEN_TALK, PROPOSAL, QUESTION, SAMPLE_RESPONSE, answeredVersionOf } from './sampleYourTurn.js'

beforeEach(() => {
  // Only the date is fake: the days of the rows are written against it, and the timers the screen waits on stay real.
  vi.useFakeTimers({ toFake: ['Date'] })
  vi.setSystemTime(new Date('2026-12-13T10:00:00'))
  api.fetchYourTurn.mockResolvedValue(SAMPLE_RESPONSE)
  api.fetchChanges.mockResolvedValue({ ok: true, changes: [] })
  api.postOpenTab.mockResolvedValue({ ok: true, tab: 'tab-deck', title: 'Deck tab', was: 'running', opened: false, fork: false })
  // The one door of "to the conversation" of a row: it answers with the tab of the row (its own, unless the backend moved the row on).
  api.postOpenRowConversation.mockImplementation(async () => ({
    ok: true, tab: 'tab-deck', title: 'Deck tab', was: 'running', opened: false, fork: false, taken_over: false, forked: false }))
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
const part = (row, testid) => row.querySelector(`[data-testid="${testid}"]`)

async function show() {
  render(<YourTurn />)
  await screen.findByTestId('deck-group-open')
}

describe('the rows', () => {
  it('shows each row shut, with its way as steps one inside the other, its state and its due day, and nothing of its drawer', async () => {
    await show()
    const row = rowOf('Where do the books live?')
    const steps = [...row.querySelectorAll('[data-testid="deck-row-way-step"]')]
    expect(steps.map((step) => [step.dataset.level, step.textContent])).toEqual([['goal', 'Ship Deck'], ['project', 'Deck core'], ['task', 'Tables and rules']])
    expect(steps[1].closest('.deck-turn-level-goal')).not.toBeNull()
    expect(textOf(row, 'deck-row-title')).toBe('Where do the books live?')
    expect(textOf(row, 'deck-row-state')).toBe('To do')
    expect(textOf(row, 'deck-row-due')).toBe('due 12/13')
    expect(part(row, 'deck-row-toggle').getAttribute('aria-expanded')).toBe('false')
    expect(part(row, 'deck-row-drawer')).toBeNull()
    expect(part(row, 'deck-row-conclusion')).toBeNull()
    expect(part(row, 'deck-decide')).toBeNull()
  })

  it('puts every value in a cell of its own column, empty where the row has none, in the same order in every row', async () => {
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, open: [QUESTION, OPEN_TALK] })
    await show()
    for (const title of ['Where do the books live?', 'How should the week look on a phone?']) {
      const columns = [...rowOf(title).querySelectorAll('[data-col]')].map((cell) => cell.dataset.col)
      expect(columns).toEqual(['state', 'due', 'deadline', 'tab', 'tier', 'go'])
    }
    expect(rowOf('How should the week look on a phone?').querySelector('[data-col="deadline"]').textContent).toBe('')
    expect(rowOf('Where do the books live?').querySelector('[data-col="deadline"]').textContent).toBe('⚑ 12/15')
  })

  it('names the columns once over the first group', async () => {
    await show()
    expect(screen.getByTestId('deck-turn-heads').textContent).toContain('Counterpart tab')
    expect(document.querySelectorAll('[data-testid="deck-turn-heads"]')).toHaveLength(1)
  })

  it('gives the two groups of the questions in the order open, answered, with their counts, and leaves the proposals to their own view', async () => {
    await show()
    const titles = [...document.querySelectorAll('.deck-group-title')].map((title) => title.textContent)
    expect(titles).toEqual(['Your turn (2)', 'Answered (1)'])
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

describe('the drawer', () => {
  const open = (title) => fireEvent.click(part(rowOf(title), 'deck-row-toggle'))

  it('opens with the ▸ and shows the conclusion, the recommendation, the candidates with the recommended one marked, the days, who asked and why', async () => {
    await show()
    open('Where do the books live?')
    const row = rowOf('Where do the books live?')
    expect(part(row, 'deck-row-toggle').getAttribute('aria-expanded')).toBe('true')
    expect(textOf(row, 'deck-drawer-conclusion')).toContain('One file for each boundary')
    expect(textOf(row, 'deck-drawer-recommendation')).toContain('Under the boundary')
    const candidates = [...row.querySelectorAll('[data-testid="deck-drawer-candidates"] .deck-turn-candidate')]
    expect(candidates.map((candidate) => candidate.textContent)).toEqual(['Under the boundary', 'In the state folder'])
    expect(candidates[0].className).toContain('deck-turn-candidate-recommended')
    expect(part(row, 'deck-drawer-days').querySelector('dd').textContent).toBe('due 12/13 · ⚑ 12/15 (the operator)')
    expect(textOf(row, 'deck-drawer-asked')).toContain('Deck tab')
    expect(textOf(row, 'deck-drawer-why')).toContain('guard can read')
    open('Where do the books live?')
    expect(part(rowOf('Where do the books live?'), 'deck-row-drawer')).toBeNull()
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
    expect(row.querySelector('input')).toBeNull()
    fireEvent.click(part(row, 'deck-decide'))
    await waitFor(() => expect(api.postAnswer).toHaveBeenCalledWith({ book: 'personal', id: 13, recommend: true }))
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

  it('moves to the fork the backend made for the press (the tab was at work), putting the fork in the list first', async () => {
    api.postOpenRowConversation.mockResolvedValue({ ok: true, tab: 'tab-new-fork', title: 'Fork', was: 'running', opened: false, fork: true, taken_over: false,
      forked: true, forked_session: { id: 'tab-new-fork', title: 'Fork', created_at: 3, parent_id: 'tab-deck', deck_fork: 'personal:23' } })
    act(() => setOverlay('deck', true))
    await show()
    fireEvent.click(part(rowOf('Where do the books live?'), 'deck-row-go'))
    await waitFor(() => expect(getSessionsSnapshot().activeId).toBe('tab-new-fork'))
    expect(getSessionsSnapshot().sessions.map(s => s.id)).toContain('tab-new-fork')
    expect(getUiSnapshot().overlays.deck).toBe(false)
  })

  it('goes through the row to the tab that holds it when the row\'s own tab is gone from the list, and moves to that tab', async () => {
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, open: [OPEN_TALK] })
    api.postOpenRowConversation.mockResolvedValue({ ok: true, tab: 'tab-deck', title: 'Deck tab', was: 'running', opened: false, fork: false, taken_over: true })
    act(() => setOverlay('deck', true))
    await show()
    const row = rowOf('How should the week look on a phone?')
    expect(textOf(row, 'deck-row-tab')).toBe('tab-gone')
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
    await waitFor(() => expect(textOf(screen.getByTestId('deck-turn-switch'), 'deck-switch-count-proposals')).toBe('3'))
    fireEvent.click(screen.getByTestId('deck-switch-proposals'))
  }
  const cards = () => screen.getAllByTestId('deck-changed')
  const entryOf = (title) => screen.getAllByTestId('deck-changed-entry').find((entry) => textOf(entry, 'deck-changed-title') === title)

  it('stands beside the proposals as its own column, with the cards of the tabs and days, and adds its cards to the count of the switch', async () => {
    await inbox()
    expect([...document.querySelectorAll('.deck-group-title')].map((title) => title.textContent)).toEqual(['Proposals (1)', 'Changed (2)'])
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

  it('takes a card out of the column with "Seen"', async () => {
    api.postSeenChanges.mockResolvedValue({ ok: true, seen: 5 })
    await inbox()
    fireEvent.click(part(cards()[0], 'deck-row-toggle'))
    fireEvent.click(part(cards()[0], 'deck-changed-seen'))
    await waitFor(() => expect(cards()).toHaveLength(1))
    expect(api.postSeenChanges).toHaveBeenCalledWith({ book: 'personal', eventIds: [31, 32, 33, 34, 35] })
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
    fireEvent.click(screen.getByTestId('deck-switch-proposals'))
    expect(screen.getByTestId('deck-changed-empty')).not.toBeNull()
  })
})

describe('the proposals', () => {
  const proposalsView = async () => {
    await show()
    fireEvent.click(screen.getByTestId('deck-switch-proposals'))
  }
  const card = () => screen.getByTestId('deck-proposal')
  const openCard = async () => {
    await proposalsView()
    fireEvent.click(part(card(), 'deck-row-toggle'))
  }
  const entryOf = (title) => screen.getAllByTestId('deck-proposal-entry').find((entry) => textOf(entry, 'deck-proposal-title') === title)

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

  it('shows a proposal shut as one card: the tab that put it forward, its bundle name, how many entries, the reason and the way to the conversation', async () => {
    await proposalsView()
    expect(textOf(card(), 'deck-proposal-tab')).toBe('Deck tab')
    expect(textOf(card(), 'deck-proposal-name')).toBe('map')
    expect(textOf(card(), 'deck-proposal-count')).toBe('4 rows')
    expect(textOf(card(), 'deck-proposal-reason')).toBe('The week needs a map of the screens')
    expect(part(card(), 'deck-proposal-body')).toBeNull()
    expect(part(card(), 'deck-proposal-decide')).toBeNull()
  })

  it('goes to the conversation of the tab that put it forward', async () => {
    act(() => setOverlay('deck', true))
    await proposalsView()
    fireEvent.click(part(card(), 'deck-proposal-go'))
    expect(getSessionsSnapshot().activeId).toBe('tab-deck')
  })

  it('opens into the tree: the way once, a "+" before the row to add, old → new for a change, the place a row moves to, a cancel with its reason', async () => {
    await openCard()
    expect([...card().querySelectorAll('[data-testid="deck-proposal-step"]')].map((step) => step.textContent)).toEqual(['Ship Deck', 'Deck core'])
    const added = entryOf('Maybe a map screen')
    expect(part(added, 'deck-proposal-plus')).not.toBeNull()
    expect(part(entryOf('Tables and rules'), 'deck-proposal-plus')).toBeNull()
    const diffs = [...entryOf('Tables and rules').querySelectorAll('[data-testid="deck-proposal-diff"]')]
    expect(diffs.map((diff) => diff.textContent)).toEqual(['TitleTables and rules→Tables', '⚑ Deadlinenone→2026-12-20', 'Promised tonone→the client'])
    expect(entryOf('Week on a phone').querySelector('[data-field="parent_id"]').textContent).toBe('Moves toDeck core→Deck views')
    const cancelled = entryOf('Old idea')
    expect(part(cancelled, 'deck-proposal-title').className).toContain('deck-proposal-struck')
    expect(textOf(cancelled, 'deck-proposal-cancel')).toBe('Cancel: No longer needed')
  })

  it('decides the whole bundle with the one button, and the card leaves', async () => {
    api.postDecideProposal.mockResolvedValue({ ok: true, settled: 4, left: 0, told: ['tab-deck'] })
    await openCard()
    fireEvent.click(part(card(), 'deck-proposal-decide'))
    await waitFor(() => expect(screen.queryByTestId('deck-proposal')).toBeNull())
    expect(api.postDecideProposal).toHaveBeenCalledWith({ book: 'personal', proposal: 4 })
  })

  it('decides one entry alone, and the card keeps the others, one fewer', async () => {
    api.postConfirmEntry.mockResolvedValue({ ok: true, settled: 1, left: 3, told: [] })
    await openCard()
    fireEvent.click(part(entryOf('Tables and rules'), 'deck-proposal-confirm'))
    await waitFor(() => expect(textOf(card(), 'deck-proposal-count')).toBe('3 rows'))
    expect(api.postConfirmEntry).toHaveBeenCalledWith({ book: 'personal', proposal: 4, entry: 12 })
    expect(entryOf('Tables and rules')).toBeUndefined()
  })

  it('words the button of a row to add and of a change differently', async () => {
    await openCard()
    expect(textOf(entryOf('Maybe a map screen'), 'deck-proposal-confirm')).toBe('Confirm this row')
    expect(textOf(entryOf('Tables and rules'), 'deck-proposal-confirm')).toBe('Confirm this change')
  })

  it('shows what the backend says when a decision is refused, and keeps the card', async () => {
    api.postDecideProposal.mockRejectedValue(new DeckApiError('deck_refused', '先に done_condition を埋めてください', 409))
    await openCard()
    fireEvent.click(part(card(), 'deck-proposal-decide'))
    expect((await screen.findByTestId('deck-proposal-error-line')).textContent).toBe('先に done_condition を埋めてください')
    expect(screen.getByTestId('deck-proposal')).not.toBeNull()
  })

  it('keeps the provisional rows that are in no proposal in a card of their own, with no way to a conversation, decided row by row', async () => {
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, proposals: [LOOSE] })
    api.postConfirm.mockResolvedValue({ ok: true, item: { ...LOOSE.entries[0].item, state: 'todo' } })
    await proposalsView()
    expect(textOf(card(), 'deck-proposal-tab')).toBe('Provisional rows in no proposal')
    expect(part(card(), 'deck-proposal-go')).toBeNull()
    fireEvent.click(part(card(), 'deck-row-toggle'))
    fireEvent.click(part(card(), 'deck-proposal-decide'))
    await waitFor(() => expect(screen.queryByTestId('deck-proposal')).toBeNull())
    expect(api.postConfirm).toHaveBeenCalledWith({ book: 'personal', id: 10 })
    expect(api.postDecideProposal).not.toHaveBeenCalled()
  })

  it('marks a fork as the tab of the card when the tab that put it forward is one', async () => {
    setSessions([{ id: 'tab-deck', title: 'Deck tab', created_at: 1, parent_id: 'tab-other' }, { id: 'tab-other', title: 'Other', created_at: 2 }])
    await proposalsView()
    expect(textOf(card(), 'deck-proposal-tab')).toBe('⑂ Deck tab')
  })

  it('says no tab has put anything forward when there is no proposal', async () => {
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, proposals: [] })
    await proposalsView()
    expect(screen.getByTestId('deck-proposals-empty')).not.toBeNull()
  })
})

describe('a notebook in the shape of the operator\'s: the questions stand under the standing rows', () => {
  it('shows the way of each question as one line, "waiting for a decision", where the same three lines stood, and shows all of the twenty questions', async () => {
    api.fetchYourTurn.mockResolvedValue(realYourTurn())
    await show()
    await waitFor(() => expect(screen.getAllByTestId('deck-row')[0].querySelectorAll('[data-testid="deck-row-way-step"]')).toHaveLength(1))
    const rows = screen.getAllByTestId('deck-row')
    expect(rows).toHaveLength(22)
    for (const row of rows) expect([...row.querySelectorAll('[data-testid="deck-row-way-step"]')].map((step) => step.textContent)).toEqual([WAITING])
    expect(screen.getAllByTestId('deck-answered-row')).toHaveLength(4)
    for (const row of screen.getAllByTestId('deck-answered-row')) expect(row.querySelectorAll('[data-testid="deck-row-way-step"]')).toHaveLength(1)
  })
})
