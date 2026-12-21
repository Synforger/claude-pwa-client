// @vitest-environment jsdom
//
// The order and the headings of "your turn": the questions by the nearest day under the bands of days at first (the day of a ⚑ deadline, a question's own day), by who has waited longest, under the state or the milestone, chosen in the
// face of the table (or by pressing the name of a column), and the proposals by who has waited longest at first (a bundle a tab must mend last), by the day they were made or by the count of their entries, under the tier, chosen in the
// menu on the bar. The face and the menu write the choice, the screen reads it.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act, waitFor } from '@testing-library/react'

const api = vi.hoisted(() => ({
  fetchYourTurn: vi.fn(), postAnswer: vi.fn(), postConfirm: vi.fn(), postOpenTab: vi.fn(), postOpenRowConversation: vi.fn(), postDecideProposal: vi.fn(), postConfirmEntry: vi.fn(), postOpenProposalConversation: vi.fn(), postWithdrawProposal: vi.fn(),
  fetchChanges: vi.fn(), postSeenChanges: vi.fn(), patchItem: vi.fn(), postState: vi.fn(), postReorder: vi.fn(), fetchItems: vi.fn(),
}))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))
// A pane has no width under jsdom: the table is laid in columns (the names of its columns are pressed) or as cards as the test says.
const wide = vi.hoisted(() => ({ value: false }))
vi.mock('../../../src/_common/useIsWide.js', () => ({ useIsWide: () => wide.value }))

import YourTurn from '../../../src/features/deck/YourTurn.jsx'
import { resetBoard } from '../../../src/features/deck/boardState.js'
import { applyDeckFrame, resetDeck } from '../../../src/features/deck/deckState.js'
import { resetSeats } from '../../../src/features/deck/seatState.js'
import { chooseSort, resetSort } from '../../../src/features/deck/sortState.js'
import { chooseDisplay, getSnapshot as getDisplay, resetDisplay } from '../../../src/features/deck/displayState.js'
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
  act(() => { resetDeck(); resetBoard(); resetSeats(); resetSort(); resetDisplay(); setOverlay('deck', false); setSessions([]) })
  wide.value = false
  vi.resetAllMocks()
  vi.useRealTimers()
})

// The ids of the rows: 13 and 24 stand by a ⚑ deadline of the 15th, 19 on the 15th, 31 asks for the 14th, 23 is past the 9th, 25 is in January.
const QUESTIONS = [QUESTION, DECISION, OPEN_TALK, FORK_TALK, WAITING_TALK, TASK_QUESTION]
const asked = (entry, waitingSince, extra = {}) => ({ ...entry, waiting_since: waitingSince, ...extra })

const idsOfRows = () => screen.getAllByTestId('deck-row').map((row) => Number(row.getAttribute('data-item')))
const headingIds = () => screen.queryAllByTestId('deck-sort-heading').map((node) => node.getAttribute('data-group'))
// the headings of the table: the last step of the id of each (`group:value`), its words and the rows it holds
const tableHeadingIds = () => screen.queryAllByTestId('deck-table-group').map((node) => node.dataset.group.split('>').at(-1))
const tableHeadingWords = () => screen.queryAllByTestId('deck-table-group').map((node) => [node.querySelector('.deck-table-group-title').textContent, Number(node.querySelector('.deck-table-group-count').textContent)])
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
    expect(tableHeadingIds()).toEqual(['due:late', 'due:week', 'due:later'])
    expect(tableHeadingWords()).toEqual([['Late', 1], ['This week', 4], ['Later', 1]])
  })

  it('stand by who has waited longest when that is chosen: the time the operator was asked, and for a row with no such time the day it was made', async () => {
    act(() => chooseDisplay({ turnGroup: [], turnSort: [{ column: 'waiting', direction: 'asc' }] }))
    await showQuestions([
      asked(QUESTION, '2026-12-12T00:00:00Z'), asked(DECISION, '2026-12-01T00:00:00Z'), asked(OPEN_TALK, '2026-12-10T00:00:00Z'), FORK_TALK, WAITING_TALK, TASK_QUESTION,
    ])
    expect(idsOfRows()).toEqual([19, 23, 24, 25, 31, 13])
    expect(tableHeadingIds()).toEqual([])
  })

  it('stand under the name of their state, in the order the task table has (the one that needs the eye first)', async () => {
    act(() => chooseDisplay({ turnGroup: ['state'] }))
    await showQuestions()
    expect(tableHeadingIds()).toEqual(['state:waiting', 'state:todo'])
    expect(idsOfRows()).toEqual([23, 31, 25, 13, 19, 24])
  })

  it('stand under the milestone their project works toward, the rest under "no milestone" after', async () => {
    act(() => chooseDisplay({ turnGroup: ['milestone'] }))
    await showQuestions([asked(QUESTION, null, { milestones: [{ id: 4, title: 'Launch', due: '2026-12-31' }] }), DECISION, OPEN_TALK])
    expect(tableHeadingIds()).toEqual(['milestone::personal:4', 'milestone:~none'])
    expect(tableHeadingWords()).toEqual([['◆MilestoneLaunch', 1], ['No milestone', 2]])
    expect(idsOfRows()).toEqual([13, 23, 19])
  })

  it('are put in order by the face of the table: what is picked reaches the rows at once and stays chosen', async () => {
    await showQuestions([asked(QUESTION, '2026-12-12T00:00:00Z'), asked(DECISION, '2026-12-01T00:00:00Z'), OPEN_TALK])
    expect(idsOfRows()).toEqual([23, 13, 19])
    press('deck-turn-display')
    expect(optionsOf('deck-turn-sort-add')).toEqual(['', 'name', 'theme', 'milestone', 'project', 'state', 'rank', 'waiting', 'created', 'moved', 'tab', 'assignee'])
    // under the bands of days a band stands before the order, so the headings are taken off first
    press('deck-turn-group-remove')
    expect(tableHeadingIds()).toEqual([])
    choose('deck-turn-sort-add', 'waiting')
    expect(getDisplay().turnSort.map((part) => part.column)).toEqual(['due', 'waiting'])
    fireEvent.click(screen.getAllByTestId('deck-turn-sort-remove')[0])
    expect(idsOfRows()).toEqual([19, 23, 13])
    expect(getDisplay().turnSort).toEqual([{ column: 'waiting', direction: 'asc' }])
    expect(getDisplay().turnGroup).toEqual([])
  })

  it('say the headings, the order and the default preset in a band, and a press on a tag opens the face at its part', async () => {
    await showQuestions()
    expect(screen.getByTestId('deck-view-tag-group').textContent).toBe('Group: Due day (bands)')
    expect(screen.getByTestId('deck-view-tag-sort').textContent).toBe('Order: Due day (⚑ deadline first) ↑')
    expect(screen.getByTestId('deck-view-tag-presets').textContent).toBe('Default: none')
    expect(screen.queryByTestId('deck-turn-face')).toBeNull()
    press('deck-view-tag-sort')
    const face = screen.getByTestId('deck-turn-face')
    await waitFor(() => expect(face.querySelector('[data-part="sort"]').className).toContain('deck-display-part-called'))
    act(() => chooseDisplay({ turnGroup: ['state', 'milestone'], turnSort: [{ column: 'waiting', direction: 'desc' }] }))
    expect(screen.getByTestId('deck-view-tag-group').textContent).toBe('Group: State › Milestone')
    expect(screen.getByTestId('deck-view-tag-sort').textContent).toBe('Order: Time waiting ↓')
  })

  it('are put in order by a press on the name of a column, and turned round by a second press', async () => {
    wide.value = true
    act(() => chooseDisplay({ turnGroup: [] }))
    await showQuestions()
    press('deck-table-heading-name')
    expect(getDisplay().turnSort[0]).toEqual({ column: 'name', direction: 'asc' })
    press('deck-table-heading-name')
    expect(getDisplay().turnSort[0]).toEqual({ column: 'name', direction: 'desc' })
    expect(screen.getByTestId('deck-table-heading-name').getAttribute('aria-sort')).toBe('descending')
    // the way to the conversation of a question is in its line of actions, so the table has no column for it
    expect(screen.queryByTestId('deck-table-heading-go')).toBeNull()
  })

  it('keep the columns the face chooses, leave out the ones a heading says, and have the ones the face did not take out', async () => {
    act(() => chooseDisplay({ turnGroup: ['project'] }))
    await showQuestions()
    expect(screen.getAllByTestId('deck-row')[0].querySelector('[data-column="project"]')).toBeNull()
    press('deck-turn-display')
    expect(screen.getByTestId('deck-turn-column-project').disabled).toBe(true)
    fireEvent.click(screen.getByTestId('deck-turn-column-theme'))
    expect(getDisplay().turnColumns).toEqual(['theme', 'project', 'state', 'due', 'deadline', 'tab', 'assignee'])
    expect(screen.getAllByTestId('deck-row')[0].querySelector('[data-column="theme"]')).not.toBeNull()
    fireEvent.click(screen.getByTestId('deck-turn-columns-first'))
    expect(getDisplay().turnColumns).toBeNull()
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
  })
})
