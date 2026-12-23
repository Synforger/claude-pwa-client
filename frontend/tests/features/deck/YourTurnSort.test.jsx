// @vitest-environment jsdom
//
// The order and the headings of "your turn": the rows by the nearest day under the bands of days at first (the day of a ⚑ deadline, a question's own day), a row with no day last under no heading, by who has waited longest, under the
// state or the milestone, chosen in the face of the table (or by pressing the name of a column). One choice holds in every group; where the chosen order leaves rows level, the proposals stand by who has waited longest (one with an
// entry that cannot be passed last).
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
import { resetSort } from '../../../src/features/deck/sortState.js'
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

  it('stand under the milestone their project works toward, the rest after it with no heading', async () => {
    act(() => chooseDisplay({ turnGroup: ['milestone'] }))
    await showQuestions([asked(QUESTION, null, { milestones: [{ id: 4, title: 'Launch', due: '2026-12-31' }] }), DECISION, OPEN_TALK])
    expect(tableHeadingIds()).toEqual(['milestone::personal:4'])
    expect(tableHeadingWords()).toEqual([['Launch', 1]])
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
    expect(getDisplay().turnColumns).toEqual(['project', 'state', 'due', 'deadline', 'tab', 'assignee', 'theme'])
    expect(screen.getAllByTestId('deck-row')[0].querySelector('[data-column="theme"]')).not.toBeNull()
    fireEvent.click(screen.getByTestId('deck-turn-columns-first'))
    expect(getDisplay().turnColumns).toBeNull()
  })
})

describe('a row with no day', () => {
  it('stands after the bands of the due day, under no heading of "no day"', async () => {
    await showQuestions([QUESTION, { ...DECISION, item: { ...DECISION.item, due: null, deadline: null } }])
    expect(tableHeadingIds()).toEqual(['due:week'])
    expect(idsOfRows()).toEqual([13, 19])
  })
})

describe('the proposals', () => {
  const entriesOf = (count) => PROPOSAL.entries.slice(0, count)
  const refused = (entries) => entries.map((entry) => ({ ...entry, problems: ['missing_field:purpose'] }))
  // four proposals: one that no entry passes (made first of all), one with one entry of two that cannot be passed (made second), one of another tier, and the newest
  const BUNDLES = [
    PROPOSAL,
    { ...PROPOSAL, id: 5, summary: 'b', created_at: '2026-12-05T09:00:00+09:00', blocked: 2, entries: refused(entriesOf(2)) },
    { ...PROPOSAL, id: 6, summary: 'c', created_at: '2026-12-08T09:00:00+09:00', tier: 'agent_a:tiers/AP/tiers/Client', entries: entriesOf(1) },
    { ...PROPOSAL, id: 7, summary: 'a', created_at: '2026-12-06T09:00:00+09:00', blocked: 1, entries: [...refused(entriesOf(1)), PROPOSAL.entries[1]] },
  ]
  const bundleIds = () => screen.getAllByTestId('deck-proposal').map((row) => Number(row.getAttribute('data-proposal')))

  async function showProposals() {
    api.fetchItems.mockResolvedValue(PROPOSAL_BOARD)
    api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, open: [], answered: [], proposals: BUNDLES })
    render(<YourTurn />)
    await screen.findByTestId('deck-switch-proposals')
    press('deck-switch-proposals')
    await screen.findAllByTestId('deck-proposal')
  }

  it('stand by who has waited longest where the chosen order leaves them level (they have no day), one with an entry that cannot be passed last', async () => {
    await showProposals()
    expect(bundleIds()).toEqual([6, 4, 5, 7])
    expect(tableHeadingIds()).toEqual([])
  })

  it('stand in the order chosen for every group: by their title, by the day they were made', async () => {
    act(() => chooseDisplay({ turnSort: [{ column: 'name', direction: 'asc' }] }))
    await showProposals()
    expect(bundleIds()).toEqual([4, 7, 5, 6])
    act(() => chooseDisplay({ turnSort: [{ column: 'created', direction: 'desc' }] }))
    expect(bundleIds()).toEqual([4, 6, 7, 5])
  })

  it('stand under the tier that put them forward when the holder is a heading', async () => {
    act(() => chooseDisplay({ turnGroup: ['assignee'] }))
    await showProposals()
    expect(tableHeadingWords().map(([, count]) => count)).toEqual([1, 3])
    expect(bundleIds()).toEqual([6, 4, 5, 7])
  })

  it('have no button of an order of their own', async () => {
    await showProposals()
    expect(screen.queryByTestId('deck-turn-sort-button')).toBeNull()
    expect(screen.queryByTestId('deck-order-toggle')).toBeNull()
    expect(screen.getByTestId('deck-turn-display')).toBeTruthy()
  })
})
