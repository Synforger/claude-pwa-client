// @vitest-environment jsdom
//
// The four groups of "your turn" and the rows answered are one table: the line of column names stands over every one of them, the band and "Display ▾" are in every group, and one change of the headings, the order or the
// columns reaches them all. A proposal that stands in two places is one to decide.
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act, waitFor } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchYourTurn: vi.fn(), fetchChanges: vi.fn(), fetchItems: vi.fn(), postDecideProposal: vi.fn(), postSeenChanges: vi.fn() }))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))
vi.mock('../../../src/_common/useIsWide.js', () => ({ useIsWide: () => true }))

import YourTurn from '../../../src/features/deck/YourTurn.jsx'
import { DeckApiError } from '../../../src/features/deck/deckApi.js'
import { getSnapshot as getBoard, resetBoard } from '../../../src/features/deck/boardState.js'
import { applyDeckFrame, resetDeck } from '../../../src/features/deck/deckState.js'
import { chooseDisplay, resetDisplay } from '../../../src/features/deck/displayState.js'
import { resetSeats } from '../../../src/features/deck/seatState.js'
import { setSessions } from '../../../src/state/sessions.js'
import { PROPOSAL_BOARD } from './sampleProposalBoard.js'
import { ANSWERED, CHANGES, PROPOSAL, QUESTION, SAMPLE_RESPONSE, TASK_QUESTION } from './sampleYourTurn.js'

const DO = { ...QUESTION, kind: 'do', item: { ...QUESTION.item, id: 61, title: 'Make the key again', recommendation: null }, order_key: [0, 1, 9, '2026-12-13', 'personal', 61] }
const NEWS = { event_id: 77, at: '2026-12-13T08:30:00+09:00', writer_id: 'tab-deck', item: { ...ANSWERED.item, id: 40, title: 'Write the release note', state: 'done' }, path: [] }
const SECOND = { ...PROPOSAL, id: 5, summary: 'Another proposal', created_at: '2026-12-01T09:00:00+09:00', entries: PROPOSAL.entries.slice(0, 1) }

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['Date'] })
  vi.setSystemTime(new Date('2026-12-13T10:00:00'))
  api.fetchYourTurn.mockResolvedValue({ ...SAMPLE_RESPONSE, open: [QUESTION, TASK_QUESTION, DO], answered: [ANSWERED], proposals: [PROPOSAL, SECOND], news: [NEWS] })
  api.fetchChanges.mockResolvedValue({ ok: true, changes: CHANGES })
  api.fetchItems.mockResolvedValue(PROPOSAL_BOARD)
  setSessions([{ id: 'tab-deck', title: 'Deck tab', created_at: 1 }])
  act(() => applyDeckFrame({ revisions: { personal: 1 }, your_turn: 3 }))
})

afterEach(() => {
  cleanup()
  act(() => { resetDeck(); resetBoard(); resetSeats(); resetDisplay(); setSessions([]) })
  vi.resetAllMocks()
  vi.useRealTimers()
})

const press = (testId) => fireEvent.click(screen.getByTestId(testId))

async function show() {
  render(<YourTurn />)
  await screen.findByTestId('deck-group-open')
  await waitFor(() => expect(getBoard().loaded).toBe(true))
}

/** What `read` says of each table, group by group: `{ open, answered, do, proposals, news, changed }`. */
function ofEveryTable(read) {
  const found = {}
  for (const view of ['questions', 'dos', 'proposals', 'watch']) {
    press(`deck-switch-${view}`)
    for (const table of document.querySelectorAll('[data-testid^="deck-group-"]')) found[table.dataset.testid.slice('deck-group-'.length)] = read(table)
  }
  return found
}
const headsOf = (table) => [...table.querySelectorAll('[data-testid^="deck-table-heading-"]')].map((head) => head.dataset.testid.slice('deck-table-heading-'.length))
const COLUMNS = ['name', 'project', 'state', 'due', 'deadline', 'tab', 'assignee']

describe('the one table of the four groups', () => {
  it('has the line of column names over every table, with the way to the conversation only where a row has no line of actions for it', async () => {
    await show()
    expect(ofEveryTable(headsOf)).toEqual({
      open: COLUMNS, answered: [...COLUMNS, 'go'], do: [...COLUMNS.filter((column) => column !== 'assignee'), 'go'], proposals: COLUMNS, news: [...COLUMNS, 'go'], changed: COLUMNS,
    })
  })

  it('holds the tag of a long tier name to the width of its column, where it is cut and its title says it whole', () => {
    const css = readFileSync(resolve(import.meta.dirname, '../../../src/features/deck/YourTurn.css'), 'utf-8')
    expect(css).toContain('.deck-turn-table .deck-table-cell .deck-tag { display: inline-block; vertical-align: top; }')
  })

  it('has the band and "Display ▾" in every group', async () => {
    await show()
    for (const view of ['questions', 'dos', 'proposals', 'watch']) {
      press(`deck-switch-${view}`)
      expect([!!screen.queryByTestId('deck-view-band'), !!screen.queryByTestId('deck-turn-display')]).toEqual([true, true])
    }
  })

  it('puts every table under the headings chosen, once', async () => {
    await show()
    act(() => chooseDisplay({ turnGroup: ['state'] }))
    const kinds = ofEveryTable((table) => [...new Set([...table.querySelectorAll('[data-testid="deck-table-group"]')].map((head) => head.dataset.groupKind))])
    expect(kinds).toEqual({ open: ['state'], answered: ['state'], do: ['state'], proposals: ['state'], news: ['state'], changed: ['state'] })
  })

  it('puts the rows of every table in the order chosen, once', async () => {
    await show()
    act(() => chooseDisplay({ turnGroup: [], turnSort: [{ column: 'name', direction: 'desc' }] }))
    const orders = ofEveryTable((table) => table.querySelector('[data-testid="deck-table-heading-name"]').getAttribute('aria-sort'))
    expect(Object.values(orders)).toEqual(Array(6).fill('descending'))
    press('deck-switch-proposals')
    expect(screen.getAllByTestId('deck-proposal-title').map((node) => node.textContent)).toEqual([PROPOSAL.summary, SECOND.summary])
    act(() => chooseDisplay({ turnSort: [{ column: 'name', direction: 'asc' }] }))
    expect(screen.getAllByTestId('deck-proposal-title').map((node) => node.textContent)).toEqual([SECOND.summary, PROPOSAL.summary])
  })

  it('shows the columns chosen in every table, once', async () => {
    await show()
    act(() => chooseDisplay({ turnColumns: ['tab'] }))
    expect(ofEveryTable(headsOf)).toEqual({ open: ['name', 'tab'], answered: ['name', 'tab', 'go'], do: ['name', 'tab', 'go'], proposals: ['name', 'tab'], news: ['name', 'tab', 'go'], changed: ['name', 'tab'] })
  })

  it('reads a proposal and a card of changes as having no day: under the bands of days they stand under no heading', async () => {
    await show()
    const heads = ofEveryTable((table) => table.querySelectorAll('[data-testid="deck-table-group"]').length)
    expect([heads.proposals, heads.changed]).toEqual([0, 0])
  })
})

describe('a proposal that stands in two places', () => {
  const placesOf = () => screen.getAllByTestId('deck-proposal').filter((row) => row.dataset.proposal === String(PROPOSAL.id))
  const buttons = (testId) => placesOf().map((row) => row.querySelector(`[data-testid="${testId}"]`).disabled)

  async function showByProject() {
    act(() => chooseDisplay({ turnGroup: ['project'] }))
    await show()
    press('deck-switch-proposals')
    await waitFor(() => expect(placesOf()).toHaveLength(2))
  }

  it('is one to decide: a press in one place holds both, and nothing is sent twice', async () => {
    api.postDecideProposal.mockReturnValue(new Promise(() => {}))
    await showByProject()
    fireEvent.click(placesOf()[0].querySelector('[data-testid="deck-proposal-decide"]'))
    await waitFor(() => expect(buttons('deck-proposal-decide')).toEqual([true, true]))
    expect(buttons('deck-proposal-withdraw')).toEqual([true, true])
    fireEvent.click(placesOf()[1].querySelector('[data-testid="deck-proposal-decide"]'))
    expect(api.postDecideProposal).toHaveBeenCalledTimes(1)
  })

  it('tells a refusal in both places', async () => {
    api.postDecideProposal.mockRejectedValue(new DeckApiError('deck_refused', 'fill the done condition first', 409))
    await showByProject()
    fireEvent.click(placesOf()[1].querySelector('[data-testid="deck-proposal-decide"]'))
    await waitFor(() => expect(placesOf().map((row) => row.querySelector('[data-testid="deck-proposal-error-line"]')?.textContent)).toEqual(Array(2).fill('fill the done condition first')))
    expect(buttons('deck-proposal-decide')).toEqual([false, false])
  })
})
