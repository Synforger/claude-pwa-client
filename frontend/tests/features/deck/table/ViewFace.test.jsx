// @vitest-environment jsdom
//
// The face of the "Display ▾" button of the task seat: the order of the table in two places, the headings, the hidden columns, how done rows show, requests, the view saved for the page and the
// first form put back. What is chosen reaches the table; what is saved is the page's own and comes back when the seat opens.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchItems: vi.fn(), fetchOutlook: vi.fn(), postReorder: vi.fn(), fetchView: vi.fn(), putView: vi.fn() }))
vi.mock('../../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))

const wide = vi.hoisted(() => ({ value: true }))
vi.mock('../../../../src/_common/useIsWide.js', () => ({ useIsWide: () => wide.value }))

import TaskSeat from '../../../../src/features/deck/TaskSeat.jsx'
import { resetBoard } from '../../../../src/features/deck/boardState.js'
import { resetDeck } from '../../../../src/features/deck/deckState.js'
import { getSnapshot as getDisplay } from '../../../../src/features/deck/displayState.js'
import { getSnapshot as getSeats, resetSeats } from '../../../../src/features/deck/seatState.js'
import { resetSort } from '../../../../src/features/deck/sortState.js'
import { getSnapshot as getSplit } from '../../../../src/features/deck/splitState.js'
import { ITEMS_RESPONSE, OUTLOOK_RESPONSE } from '../sampleBoard.js'

function makeLocalStorage() {
  let held = {}
  return { getItem: (key) => (key in held ? held[key] : null), setItem: (key, value) => { held[key] = String(value) }, removeItem: (key) => { delete held[key] } }
}

beforeEach(() => {
  vi.stubGlobal('localStorage', makeLocalStorage())
  api.fetchItems.mockResolvedValue(ITEMS_RESPONSE)
  api.fetchOutlook.mockResolvedValue(OUTLOOK_RESPONSE)
  api.fetchView.mockResolvedValue({ ok: true, view: { saved: false } })
  api.putView.mockResolvedValue({ ok: true })
})

afterEach(() => {
  cleanup()
  act(() => { resetBoard(); resetDeck(); resetSeats(); resetSort() })
  vi.resetAllMocks()
  vi.unstubAllGlobals()
})

const press = (testId) => fireEvent.click(screen.getByTestId(testId))
const pick = (testId, value) => fireEvent.change(screen.getByTestId(testId), { target: { value } })
const titles = () => screen.queryAllByTestId('deck-table-row').map((node) => node.querySelector('[data-testid="deck-table-open"]').textContent)

async function open() {
  render(<TaskSeat />)
  await screen.findByTestId('deck-table')
  press('deck-task-display')
}

describe('the face of the table', () => {
  it('has the four filters, the order, the headings, the hidden columns, done rows, requests, provisional and cancelled rows, the open kinds and the two buttons', async () => {
    await open()
    const face = screen.getByTestId('deck-display-face')
    for (const id of ['deck-task-split-agent', 'deck-task-split-machine', 'deck-task-split-kind', 'deck-task-split-tier', 'deck-view-sort-1', 'deck-view-sort-2', 'deck-view-group-none', 'deck-view-hide-estimate',
      'deck-view-closed-hide', 'deck-view-requests', 'deck-task-provisional', 'deck-view-cancelled', 'deck-open-goal', 'deck-task-subtasks', 'deck-view-save', 'deck-view-reset']) {
      expect(face.querySelector(`[data-testid="${id}"]`), id).toBeTruthy()
    }
    expect(screen.getByTestId('deck-view-sort-1').value).toBe('state')
    expect(screen.getByTestId('deck-view-sort-2').value).toBe('due')
    expect(screen.getByTestId('deck-view-hide-estimate').checked).toBe(true)
    expect(screen.queryByTestId('deck-open-standing')).toBeNull()
  })

  it('has no flat form and no "standing goal" check', async () => {
    await open()
    expect(screen.queryByTestId('deck-sort-shape')).toBeNull()
    expect(screen.queryByTestId('deck-task-sort-shape-flat')).toBeNull()
    expect(screen.getByTestId('deck-display-face').textContent).not.toMatch(/Standing goal|Flat/i)
  })

  it('stacks two columns of the order, the second after the first is set, and shows the place beside the headings', async () => {
    await open()
    pick('deck-view-sort-1', 'state')
    pick('deck-view-sort-2', 'name')
    expect(getDisplay().tableSort).toEqual([{ column: 'state', direction: 'asc' }, { column: 'name', direction: 'asc' }])
    press('deck-view-sort-1-direction')
    expect(getDisplay().tableSort[0].direction).toBe('desc')
    expect(screen.getByTestId('deck-table-heading-state').textContent).toContain('↓¹')
    pick('deck-view-sort-1', '')
    expect(getDisplay().tableSort).toEqual([{ column: 'name', direction: 'asc' }])
  })

  it('puts the rows under headings, hides a column and shows the done rows', async () => {
    await open()
    press('deck-view-group-state')
    expect(screen.getAllByTestId('deck-table-group')).toHaveLength(1)
    press('deck-view-hide-progress')
    expect(screen.queryByTestId('deck-table-heading-progress')).toBeNull()
    press('deck-view-hide-estimate')
    expect(getDisplay().hiddenColumns).toEqual(['progress'])
    press('deck-view-closed-flow')
    expect(getDisplay().closedMode).toBe('flow')
  })
})

describe('the view of the page', () => {
  it('is saved in the backend for the page (the first book) with the kind, the filters, the choices and what is open at first', async () => {
    await open()
    pick('deck-task-split-kind', 'personal')
    pick('deck-view-sort-1', 'name')
    press('deck-view-closed-bottom')
    press('deck-open-task')
    press('deck-task-subtasks')
    press('deck-view-save')
    await screen.findByText(/Saved/)
    expect(api.putView).toHaveBeenCalledTimes(1)
    const [pageKey, view] = api.putView.mock.calls[0]
    expect(pageKey).toBe('book:personal')
    expect(view).toEqual({
      kind: 'table', filters: { book: ['personal'] }, sort: [{ column: 'name', direction: 'asc' }, { column: 'due', direction: 'asc' }], group: null, hidden_columns: ['estimate'], closed_mode: 'bottom',
      show_requests: true, show_provisional: false, show_cancelled: false, open_levels: { goal: true, project: true, task: true }, requests_as_cards: true,
    })
  })

  it('says so when the backend does not keep it', async () => {
    api.putView.mockRejectedValue(new Error('no'))
    await open()
    press('deck-view-save')
    expect((await screen.findByRole('alert')).textContent).toContain('Could not save')
  })

  it('is put back when the seat opens: the kind, the filters, the choices, what is open at first and the requests as cards', async () => {
    api.fetchView.mockResolvedValue({ ok: true, view: {
      page_key: 'book:personal', kind: 'tree', filters: { book: ['personal'], tier: ['below:agent_a:tiers/AP'] }, sort: [{ column: 'name', direction: 'desc' }], group: 'state', hidden_columns: ['pj'],
      closed_mode: 'flow', show_requests: false, show_provisional: true, show_cancelled: true, open_levels: { goal: false, project: true, task: true }, requests_as_cards: true, saved: true } })
    render(<TaskSeat />)
    await screen.findByTestId('deck-list')
    expect(api.fetchView).toHaveBeenCalledWith('book:personal', expect.anything())
    expect(getSeats().taskView).toBe('list')
    expect(getSplit()).toEqual({ agent: 'all', machine: 'all', kind: 'personal', tier: 'below:agent_a:tiers/AP' })
    expect(getDisplay()).toMatchObject({ closedMode: 'flow', showCancelled: true, showProvisional: true, showRequests: false, hiddenColumns: ['pj'], tableGroup: 'state', showSubtasks: true,
      tableSort: [{ column: 'name', direction: 'desc' }], openLevels: { goal: false, project: true, task: true } })
  })

  it('leaves the seat as it is when no view is saved for the page', async () => {
    await open()
    expect(getSeats().taskView).toBe('table')
    expect(getDisplay().closedMode).toBe('hide')
  })

  it('goes back to the first form: the table, no filter, the choices the face starts from', async () => {
    await open()
    press('deck-view-closed-flow')
    press('deck-view-group-tier')
    pick('deck-task-split-kind', 'personal')
    press('deck-task-view-list')
    press('deck-view-reset')
    expect(getSeats().taskView).toBe('table')
    expect(getSplit().kind).toBe('all')
    expect(getDisplay()).toMatchObject({ closedMode: 'hide', tableGroup: 'none', hiddenColumns: ['estimate'] })
    await screen.findByTestId('deck-table')
    expect(titles().length).toBeGreaterThan(0)
  })
})
