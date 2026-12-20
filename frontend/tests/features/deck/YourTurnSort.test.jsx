// @vitest-environment jsdom
//
// The order and the headings of "your turn": the questions by the nearest day under the bands of days at first (the day of a ⚑ deadline, a question's own day), by who has waited longest, under the state or the milestone, and the
// proposals by who has waited longest at first (a bundle a tab must mend last), by the day they were made or by the count of their entries, under the tier. The menu on the bar of the screen writes the choice, the screen reads it.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act } from '@testing-library/react'

const api = vi.hoisted(() => ({
  fetchYourTurn: vi.fn(), postAnswer: vi.fn(), postConfirm: vi.fn(), postOpenTab: vi.fn(), postOpenRowConversation: vi.fn(), postDecideProposal: vi.fn(), postConfirmEntry: vi.fn(), postOpenProposalConversation: vi.fn(), postWithdrawProposal: vi.fn(),
  fetchChanges: vi.fn(), postSeenChanges: vi.fn(), patchItem: vi.fn(), postState: vi.fn(), postReorder: vi.fn(), fetchItems: vi.fn(),
}))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))

import YourTurn from '../../../src/features/deck/YourTurn.jsx'
import { resetBoard } from '../../../src/features/deck/boardState.js'
import { applyDeckFrame, resetDeck } from '../../../src/features/deck/deckState.js'
import { resetSeats } from '../../../src/features/deck/seatState.js'
import { chooseSort, choiceOf, resetSort } from '../../../src/features/deck/sortState.js'
import { setActiveId, setSessions } from '../../../src/state/sessions.js'
import { setOverlay } from '../../../src/state/ui.js'
import { PROPOSAL_BOARD } from './sampleProposalBoard.js'
import { DECISION, FORK_TALK, OPEN_TALK, PROPOSAL, QUESTION, SAMPLE_RESPONSE, TASK_QUESTION, WAITING_TALK } from './sampleYourTurn.js'

beforeEach(() => {
  // Only the date is fake: the days of the rows are written against it (a Sunday), and the timers the screen waits on stay real.
  vi.useFakeTimers({ toFake: ['Date'] })
  vi.setSystemTime(new Date('2026-12-13T10:00:00'))
  api.fetchChanges.mockResolvedValue({ ok: true, changes: [] })
  api.fetchItems.mockResolvedValue({ ok: true, today: '2026-12-13', books: [], machines: [], peer_machines: [], peer_unreachable: [], peer_down: {} })
  setSessions([{ id: 'tab-deck', title: 'Deck tab', created_at: 1 }, { id: 'tab-other', title: 'Other', created_at: 2 }])
  setActiveId('tab-other')
  act(() => applyDeckFrame({ revisions: { personal: 1 }, your_turn: 2 }))
})

afterEach(() => {
  cleanup()
  act(() => { resetDeck(); resetBoard(); resetSeats(); resetSort(); setOverlay('deck', false); setSessions([]) })
  vi.resetAllMocks()
  vi.useRealTimers()
})

// The ids of the rows: 13 and 24 stand by a ⚑ deadline of the 15th, 19 on the 15th, 31 asks for the 14th, 23 is past the 9th, 25 is in January.
const QUESTIONS = [QUESTION, DECISION, OPEN_TALK, FORK_TALK, WAITING_TALK, TASK_QUESTION]
const asked = (entry, waitingSince, extra = {}) => ({ ...entry, waiting_since: waitingSince, ...extra })

const idsOfRows = () => screen.getAllByTestId('deck-row').map((row) => Number(row.getAttribute('data-item')))
const headingIds = () => screen.queryAllByTestId('deck-sort-heading').map((node) => node.getAttribute('data-group'))
const press = (testId) => fireEvent.click(screen.getByTestId(testId))
const choose = (testId, value) => fireEvent.change(screen.getByTestId(testId), { target: { value } })
const optionsOf = (testId) => [...screen.getByTestId(testId).querySelectorAll('option')].map((node) => node.value)

async function showQuestions(open = QUESTIONS) {
  api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, open, answered: [], proposals: [] })
  render(<YourTurn />)
  await screen.findByTestId('deck-group-open')
}

describe('the questions', () => {
  it('start from the nearest day under the bands of days: past first, a ⚑ deadline and a question\'s own day as the day, a tie by the hand\'s places, the day far off last', async () => {
    await showQuestions()
    expect(idsOfRows()).toEqual([23, 31, 13, 19, 24, 25])
    expect(headingIds()).toEqual(['band:overdue', 'band:soon', 'band:later'])
    expect(screen.getAllByTestId('deck-sort-heading').map((node) => node.textContent)).toEqual(['Late (1)', 'Within 3 days (4)', 'Later (1)'])
  })

  it('stand by who has waited longest when that is chosen: the time the operator was asked, and for a row with no such time the day it was made', async () => {
    act(() => chooseSort('turn', { order: 'waiting', group: 'none' }))
    await showQuestions([
      asked(QUESTION, '2026-12-12T00:00:00Z'), asked(DECISION, '2026-12-01T00:00:00Z'), asked(OPEN_TALK, '2026-12-10T00:00:00Z'), FORK_TALK, WAITING_TALK, TASK_QUESTION,
    ])
    expect(idsOfRows()).toEqual([19, 23, 24, 25, 31, 13])
    expect(headingIds()).toEqual([])
  })

  it('stand under the name of their state, in the order of the work', async () => {
    act(() => chooseSort('turn', { group: 'state' }))
    await showQuestions()
    expect(headingIds()).toEqual(['state:todo', 'state:waiting'])
    expect(idsOfRows()).toEqual([13, 19, 24, 23, 31, 25])
  })

  it('stand under the milestone their project works toward, and the rest after', async () => {
    act(() => chooseSort('turn', { group: 'milestone' }))
    await showQuestions([asked(QUESTION, null, { milestones: [{ id: 4, title: 'Launch', due: '2026-12-31' }] }), DECISION, OPEN_TALK])
    expect(headingIds()).toEqual(['milestone:4', 'milestone:'])
    expect(screen.getAllByTestId('deck-sort-heading')[0].textContent).toBe('Launch (1)')
    expect(idsOfRows()).toEqual([13, 23, 19])
  })

  it('are put in order by the menu on the bar: what is picked reaches the rows at once and stays chosen for this screen', async () => {
    await showQuestions([asked(QUESTION, '2026-12-12T00:00:00Z'), asked(DECISION, '2026-12-01T00:00:00Z'), OPEN_TALK])
    expect(idsOfRows()).toEqual([23, 13, 19])
    press('deck-turn-sort-button')
    expect(optionsOf('deck-turn-sort-order')).toEqual(['due', 'rank', 'waiting', 'created_new', 'created_old', 'moved_new', 'moved_old'])
    // under the bands of days a band stands before the order, so the headings are taken off first
    choose('deck-turn-sort-group', 'none')
    expect(headingIds()).toEqual([])
    choose('deck-turn-sort-order', 'waiting')
    expect(idsOfRows()).toEqual([19, 23, 13])
    expect(choiceOf('turn')).toEqual({ order: 'waiting', group: 'none' })
  })
})

describe('the proposals', () => {
  const entriesOf = (count) => PROPOSAL.entries.slice(0, count)
  // four bundles: the newest of 4 entries, one of 1, one of 2 made the earliest but one, and one a tab must mend (made first of all)
  const BUNDLES = [
    PROPOSAL,
    { ...PROPOSAL, id: 5, created_at: '2026-12-05T09:00:00+09:00', blocked: true, entries: entriesOf(2) },
    { ...PROPOSAL, id: 6, created_at: '2026-12-08T09:00:00+09:00', tier: 'agent_a:tiers/AP/tiers/Client', entries: entriesOf(1) },
    { ...PROPOSAL, id: 7, created_at: '2026-12-06T09:00:00+09:00', entries: entriesOf(2) },
  ]
  const bundleIds = () => screen.getAllByTestId('deck-proposal').map((card) => Number(card.getAttribute('data-proposal')))

  async function showProposals() {
    api.fetchItems.mockResolvedValue(PROPOSAL_BOARD)
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, open: [], answered: [], proposals: BUNDLES })
    render(<YourTurn />)
    await screen.findByTestId('deck-switch-proposals')
    press('deck-switch-proposals')
    await screen.findAllByTestId('deck-proposal')
  }

  it('start from who has waited longest, a bundle a tab must mend last', async () => {
    await showProposals()
    expect(bundleIds()).toEqual([7, 6, 4, 5])
    expect(headingIds()).toEqual([])
  })

  it('stand by the day they were made or by the count of their entries when that is chosen, the bundle to mend last in the count', async () => {
    act(() => chooseSort('proposals', { order: 'created_new' }))
    await showProposals()
    expect(bundleIds()).toEqual([4, 6, 7, 5])
    act(() => chooseSort('proposals', { order: 'count' }))
    expect(bundleIds()).toEqual([4, 7, 6, 5])
    act(() => chooseSort('proposals', { order: 'created_old' }))
    expect(bundleIds()).toEqual([5, 7, 6, 4])
  })

  it('stand under the tier of the tab that put them forward, the tiers in the order of the tree', async () => {
    act(() => chooseSort('proposals', { group: 'tier' }))
    await showProposals()
    expect(headingIds()).toEqual(['tier:agent_a:tiers/AP/tiers/Client', 'tier:agent_a:tiers/AP/tiers/Deck'])
    expect(bundleIds()).toEqual([6, 7, 4, 5])
  })

  it('offer the menu their own orders and headings, which are not the questions\'', async () => {
    await showProposals()
    press('deck-turn-sort-button')
    expect(optionsOf('deck-turn-sort-order')).toEqual(['waiting', 'created_new', 'created_old', 'count'])
    expect(optionsOf('deck-turn-sort-group')).toEqual(['none', 'tier'])
    choose('deck-turn-sort-order', 'count')
    expect(bundleIds()).toEqual([4, 7, 6, 5])
    expect(choiceOf('turn').order).toBe('due')
  })
})
