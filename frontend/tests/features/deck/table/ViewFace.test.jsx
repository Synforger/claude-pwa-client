// @vitest-environment jsdom
//
// The face of the "Display ▾" button of the task seat: the kind of row, the headings and the order as stacks (added, moved, turned, taken out), the columns shown, how done rows show, requests, the label cut, the presets
// of the screen (kept by the backend of this machine) and the first form put back; and the band of tags under the bar that says them and opens the face at their part. What is chosen reaches the table.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act, waitFor, within } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchItems: vi.fn(), fetchOutlook: vi.fn(), postReorder: vi.fn(), fetchViewPresets: vi.fn(), putViewPresets: vi.fn() }))
vi.mock('../../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))

const wide = vi.hoisted(() => ({ value: true }))
vi.mock('../../../../src/_common/useIsWide.js', () => ({ useIsWide: () => wide.value }))

import TaskSeat from '../../../../src/features/deck/TaskSeat.jsx'
import { resetBoard } from '../../../../src/features/deck/boardState.js'
import { resetDeck } from '../../../../src/features/deck/deckState.js'
import { getSnapshot as getDisplay, resetDisplay } from '../../../../src/features/deck/displayState.js'
import { getSnapshot as getSeats, resetSeats } from '../../../../src/features/deck/seatState.js'
import { resetSort } from '../../../../src/features/deck/sortState.js'
import { getSnapshot as getSplit, resetSplit } from '../../../../src/features/deck/splitState.js'
import { resetPresets } from '../../../../src/features/deck/table/presetState.js'
import { resetOpenedPresets } from '../../../../src/features/deck/table/useViewPage.js'
import { OUTLOOK_RESPONSE } from '../sampleBoard.js'
import { KINDS_RESPONSE } from './kindsBoard.js'

function makeLocalStorage() {
  let held = {}
  return { getItem: (key) => (key in held ? held[key] : null), setItem: (key, value) => { held[key] = String(value) }, removeItem: (key) => { delete held[key] } }
}

const EMPTY = { ok: true, available: true, presets: [], defaults: {} }
const WEEK_VIEW = { kind: 'table', filters: { book: ['personal'] }, row_kind: 'project', group: ['milestone', 'state'], sort: [{ column: 'due', direction: 'desc' }, { column: 'hand', direction: 'asc' }], columns: ['theme', 'task'],
  closed_mode: 'flow', show_requests: false, show_provisional: true, show_cancelled: true, label_split: false, open_levels: { goal: false, project: true, task: true }, requests_as_cards: true }

beforeEach(() => {
  vi.stubGlobal('localStorage', makeLocalStorage())
  // another machine and books of both kinds, so that the face has a machine and a books choice to offer
  api.fetchItems.mockResolvedValue({ ...KINDS_RESPONSE, book_kinds: { personal: 'personal', company: 'company' }, peer_machines: ['home'] })
  api.fetchOutlook.mockResolvedValue(OUTLOOK_RESPONSE)
  api.fetchViewPresets.mockResolvedValue(EMPTY)
  api.putViewPresets.mockImplementation(async (body) => ({ ok: true, available: true, ...body }))
})

afterEach(() => {
  cleanup()
  act(() => { resetBoard(); resetDeck(); resetSeats(); resetSort(); resetDisplay(); resetSplit(); resetPresets(); resetOpenedPresets() })
  vi.resetAllMocks()
  vi.unstubAllGlobals()
})

const press = (testId) => fireEvent.click(screen.getByTestId(testId))
const pick = (testId, value) => fireEvent.change(screen.getByTestId(testId), { target: { value } })
const titles = () => screen.queryAllByTestId('deck-table-row').map((node) => node.querySelector('[data-testid="deck-table-open"]').textContent)
const ranks = (testId) => screen.getByTestId(testId).querySelectorAll('[data-id]')

async function open() {
  render(<TaskSeat />)
  await screen.findByTestId('deck-table')
  press('deck-task-display')
}

describe('the face of the table', () => {
  it('has the four filters, the kind of row, the headings, the order, the columns, done rows, requests, provisional and cancelled rows, the label cut, the open kinds, the presets and the button back', async () => {
    await open()
    const face = screen.getByTestId('deck-display-face')
    for (const id of ['deck-task-split-agent', 'deck-task-split-machine', 'deck-task-split-kind', 'deck-task-split-tier', 'deck-view-row-kind-task', 'deck-view-group-empty', 'deck-view-group-add', 'deck-view-sort-add',
      'deck-view-column-theme', 'deck-view-columns-first', 'deck-view-closed-hide', 'deck-view-requests', 'deck-task-provisional', 'deck-view-cancelled', 'deck-view-label-split', 'deck-open-goal', 'deck-task-subtasks',
      'deck-view-preset-name', 'deck-view-preset-save', 'deck-view-reset']) {
      expect(face.querySelector(`[data-testid="${id}"]`), id).toBeTruthy()
    }
    expect([...ranks('deck-view-sort')].map((node) => node.dataset.id)).toEqual(['state', 'due'])
    expect(screen.getByTestId('deck-view-label-split').checked).toBe(true)
    expect(screen.getByTestId('deck-view-row-kind-task').checked).toBe(true)
    expect(screen.queryByTestId('deck-view-save')).toBeNull()
    expect(face.textContent).not.toMatch(/Tree|hidden columns/i)
  })

  it('has no view of the tree in the switch of the bar, only the table, the kanban and the gantt', async () => {
    await open()
    expect([...screen.getByTestId('deck-task-views').querySelectorAll('button')].map((node) => node.dataset.testid)).toEqual(['deck-task-view-table', 'deck-task-view-kanban', 'deck-task-view-gantt'])
  })

  it('chooses the kind of row, and takes a heading that no longer fits it away with it', async () => {
    await open()
    pick('deck-view-group-add', 'project')
    expect(getDisplay().tableGroup).toEqual(['project'])
    press('deck-view-row-kind-project')
    expect(getDisplay().rowKind).toBe('project')
    expect(getDisplay().tableGroup).toEqual([])
    expect(titles()).toEqual(['Deck table', 'Client app', 'Lonely', 'Keep the servers'])
    expect(Array.from(screen.getByTestId('deck-view-group-add').options).map((option) => option.value)).toEqual(['', 'theme', 'milestone', 'assignee', 'state', 'due', 'label'])
  })

  it('stacks the headings: adds one after another, moves one up and down, takes one out, and shows what is in force in the band', async () => {
    await open()
    pick('deck-view-group-add', 'milestone')
    pick('deck-view-group-add', 'state')
    pick('deck-view-group-add', 'theme')
    expect(getDisplay().tableGroup).toEqual(['milestone', 'state', 'theme'])
    expect(screen.getByTestId('deck-view-tag-group').textContent).toContain('Milestone › State › Theme')
    fireEvent.click(within(ranks('deck-view-group')[2]).getByTestId('deck-view-group-up'))
    expect(getDisplay().tableGroup).toEqual(['milestone', 'theme', 'state'])
    fireEvent.click(within(ranks('deck-view-group')[0]).getByTestId('deck-view-group-down'))
    expect(getDisplay().tableGroup).toEqual(['theme', 'milestone', 'state'])
    fireEvent.click(within(ranks('deck-view-group')[1]).getByTestId('deck-view-group-remove'))
    expect(getDisplay().tableGroup).toEqual(['theme', 'state'])
    expect(screen.getAllByTestId('deck-table-group').length).toBeGreaterThan(0)
  })

  it('stacks the order: adds a column, turns it, moves it by a drag over another, takes one out, and the headings of the table show the place of each', async () => {
    await open()
    pick('deck-view-sort-add', 'name')
    expect(getDisplay().tableSort.map((part) => part.column)).toEqual(['state', 'due', 'name'])
    expect(screen.getByTestId('deck-table-heading-name').textContent).toContain('↑³')
    fireEvent.click(within(ranks('deck-view-sort')[0]).getByTestId('deck-view-sort-turn'))
    expect(getDisplay().tableSort[0]).toEqual({ column: 'state', direction: 'desc' })
    expect(screen.getByTestId('deck-table-heading-state').textContent).toContain('↓¹')
    const items = ranks('deck-view-sort')
    fireEvent.dragStart(items[2])
    fireEvent.drop(items[0])
    expect(getDisplay().tableSort.map((part) => part.column)).toEqual(['name', 'state', 'due'])
    fireEvent.click(within(ranks('deck-view-sort')[0]).getByTestId('deck-view-sort-remove'))
    expect(getDisplay().tableSort.map((part) => part.column)).toEqual(['state', 'due'])
    expect(screen.getByTestId('deck-view-tag-sort').textContent).toContain('State ↓ › Due ↑')
  })

  it('shows only the order that takes effect: a column the table does not draw or a kind below its rows is dimmed in the face, left out of the band and not pressed in the headings', async () => {
    await open()
    press('deck-view-row-kind-theme')
    pick('deck-view-sort-add', 'project')
    pick('deck-view-sort-add', 'estimate')
    const muted = [...ranks('deck-view-sort')].filter((node) => node.dataset.muted === 'true').map((node) => node.dataset.id)
    expect(muted).toEqual(['project', 'estimate'])
    expect(screen.getByTestId('deck-view-tag-sort').textContent).toBe('Order: State ↑ › Due ↑')
    expect(screen.getByTestId('deck-table-heading-project').tagName).toBe('SPAN')
    expect(screen.getByTestId('deck-table-heading-state').tagName).toBe('BUTTON')
    press('deck-view-row-kind-task')
    expect([...ranks('deck-view-sort')].filter((node) => node.dataset.muted === 'true').map((node) => node.dataset.id)).toEqual(['estimate'])
  })

  it('offers the hand\'s order and the columns above a row as places of the order', async () => {
    await open()
    expect(Array.from(screen.getByTestId('deck-view-sort-add').options).map((option) => option.value)).toEqual(['', 'hand', 'name', 'theme', 'milestone', 'project', 'assignee', 'deadline', 'progress', 'estimate'])
  })

  it('shows the columns by what is shown (the kind of the row and the ones the headings say are not offered), and a choice makes the list its own until the first columns are asked for', async () => {
    await open()
    expect(screen.getByTestId('deck-view-column-task').disabled).toBe(true)
    expect(screen.getByTestId('deck-view-column-task').checked).toBe(false)
    expect(screen.getByTestId('deck-view-column-theme').checked).toBe(true)
    expect(screen.getByTestId('deck-view-column-estimate').checked).toBe(false)
    expect(screen.getByTestId('deck-view-column-marks').checked).toBe(true)
    expect(screen.getByTestId('deck-view-column-marks').parentElement.textContent).toBe('Marks')
    pick('deck-view-group-add', 'state')
    expect(screen.getByTestId('deck-view-column-state').disabled).toBe(true)
    press('deck-view-column-estimate')
    press('deck-view-column-theme')
    expect(getDisplay().columns).toEqual(['milestone', 'project', 'task', 'assignee', 'due', 'deadline', 'state', 'progress', 'marks', 'estimate'])
    expect(screen.queryByTestId('deck-table-heading-theme')).toBeNull()
    expect(screen.getByTestId('deck-table-heading-estimate')).toBeTruthy()
    press('deck-view-columns-first')
    expect(getDisplay().columns).toBeNull()
    expect(screen.getByTestId('deck-table-heading-theme')).toBeTruthy()
  })

  it('cuts a PJ\'s tasks by label only while the check is on, and shows done rows where the face says', async () => {
    await open()
    press('deck-view-label-split')
    expect(getDisplay().labelSplit).toBe(false)
    press('deck-view-closed-flow')
    expect(getDisplay().closedMode).toBe('flow')
    expect(titles()).toContain('Sign the app')
  })

  it('has no kind of heading for the kanban: it keeps the order of brothers and the label cut, and nothing of the table', async () => {
    await open()
    press('deck-task-view-kanban')
    expect(screen.queryByTestId('deck-view-group-part')).toBeNull()
    expect(screen.queryByTestId('deck-view-columns-part')).toBeNull()
    expect(screen.queryByTestId('deck-view-row-kind-part')).toBeNull()
    expect(screen.getByTestId('deck-task-order')).toBeTruthy()
    expect(screen.getByTestId('deck-view-label-split')).toBeTruthy()
    expect(screen.queryByTestId('deck-view-tag-group')).toBeNull()
    expect(screen.getByTestId('deck-view-tag-presets')).toBeTruthy()
  })

  it('has the table\'s kind of row, headings, order and requests for the gantt, which draws the table\'s rows, and not its columns', async () => {
    await open()
    press('deck-task-view-gantt')
    for (const id of ['deck-view-row-kind-part', 'deck-view-group-part', 'deck-view-sort-part', 'deck-view-requests-part', 'deck-view-label-part']) expect(screen.getByTestId(id)).toBeTruthy()
    expect(screen.queryByTestId('deck-view-columns-part')).toBeNull()
    expect(screen.queryByTestId('deck-task-order')).toBeNull()
    for (const part of ['row_kind', 'group', 'sort', 'presets']) expect(screen.getByTestId(`deck-view-tag-${part}`)).toBeTruthy()
  })
})

describe('the orders that were fixed and the face now chooses', () => {
  it('has the five choices of order in the part each is about, with the values the table starts from, and the words under "Order" that say how a tie is settled', async () => {
    await open()
    expect(within(screen.getByTestId('deck-view-split-part')).getByTestId('deck-view-machine-order-first').checked).toBe(true)
    expect(within(screen.getByTestId('deck-view-group-part')).getByTestId('deck-view-inside-order-headings').checked).toBe(true)
    expect(within(screen.getByTestId('deck-view-columns-part')).getByTestId('deck-view-place-order-milestone').value).toBe('day')
    expect(within(screen.getByTestId('deck-view-columns-part')).getByTestId('deck-view-place-order-theme').value).toBe('name')
    expect(within(screen.getByTestId('deck-view-label-part')).getByTestId('deck-view-label-order').value).toBe('name')
    expect(within(screen.getByTestId('deck-view-closed-part')).getByTestId('deck-view-done-order').value).toBe('newest')
    expect(within(screen.getByTestId('deck-view-sort-part')).getByTestId('deck-view-sort-ties').textContent).toContain('the order of what to do')
  })

  it('keeps each choice on the device and puts it in the display the views read', async () => {
    await open()
    press('deck-view-machine-order-last')
    press('deck-view-inside-order-rows')
    pick('deck-view-place-order-theme', 'day')
    pick('deck-view-label-order', 'open')
    pick('deck-view-done-order', 'oldest')
    expect(getDisplay()).toMatchObject({ machineOrder: 'last', insideOrder: 'rows', placeOrder: { theme: 'day', milestone: 'day' }, labelOrder: 'open', doneOrder: 'oldest' })
    press('deck-view-reset')
    expect(getDisplay()).toMatchObject({ machineOrder: 'first', insideOrder: 'headings', placeOrder: { theme: 'name', milestone: 'day' }, labelOrder: 'name', doneOrder: 'newest' })
  })

  it('puts the tasks that belong to no PJ in a table of PJs with a check, on at first, in the part of the kind of row', async () => {
    await open()
    press('deck-view-row-kind-project')
    expect(within(screen.getByTestId('deck-view-row-kind-part')).getByTestId('deck-view-loose').checked).toBe(true)
    await waitFor(() => expect(titles()).toContain('Keep the servers'))
    press('deck-view-loose')
    expect(getDisplay().showLoose).toBe(false)
    await waitFor(() => expect(titles()).not.toContain('Keep the servers'))
  })

  it('says in the column order that the column a heading says is not in the table', async () => {
    await open()
    pick('deck-view-group-add', 'milestone')
    expect(within(screen.getByTestId('deck-view-place-order-part')).getByText(/Milestone column is not in this table/i)).toBeTruthy()
  })
})

describe('the band under the bar', () => {
  it('says the row kind, the headings, the order and the default preset in tags, and a press on a tag opens the face at its part', async () => {
    api.fetchViewPresets.mockResolvedValue({ ...EMPTY, presets: [{ name: 'Week', screen: 'tasks', view: WEEK_VIEW }], defaults: { tasks: 'Week' } })
    render(<TaskSeat />)
    await screen.findByTestId('deck-table')
    await waitFor(() => expect(screen.getByTestId('deck-view-tag-presets').textContent).toContain('Week'))
    expect(screen.getByTestId('deck-view-tag-row_kind').textContent).toContain('PJ')
    expect(screen.getByTestId('deck-view-tag-group').textContent).toContain('Milestone › State')
    expect(screen.getByTestId('deck-view-tag-sort').textContent).toBe('Order: The hand\'s order ↑')
    expect(screen.queryByTestId('deck-display-face')).toBeNull()
    press('deck-view-tag-sort')
    const face = screen.getByTestId('deck-display-face')
    await waitFor(() => expect(face.querySelector('[data-part="sort"]').className).toContain('deck-display-part-called'))
    press('deck-view-tag-group')
    expect(screen.getByTestId('deck-display-face')).toBe(face)
    await waitFor(() => expect(face.querySelector('[data-part="group"]').className).toContain('deck-display-part-called'))
  })
})

describe('the presets of the screen', () => {
  it('keep the view in force now under a name, with the kind, the filters, the row kind, the headings, the order, the columns and what is open at first', async () => {
    await open()
    pick('deck-task-split-kind', 'personal')
    press('deck-view-row-kind-project')
    pick('deck-view-group-add', 'milestone')
    pick('deck-view-sort-add', 'name')
    press('deck-view-column-estimate')
    press('deck-view-closed-bottom')
    press('deck-task-subtasks')
    fireEvent.change(screen.getByTestId('deck-view-preset-name'), { target: { value: ' By milestone ' } })
    press('deck-view-preset-save')
    await screen.findByText('Kept.')
    const [body] = api.putViewPresets.mock.calls[0]
    expect(body.defaults).toEqual({})
    expect(body.presets).toEqual([{
      name: 'By milestone', screen: 'tasks',
      view: {
        kind: 'table', filters: { book: ['personal'] }, row_kind: 'project', group: ['milestone'], sort: [{ column: 'state', direction: 'asc' }, { column: 'due', direction: 'asc' }, { column: 'name', direction: 'asc' }],
        columns: ['theme', 'milestone', 'project', 'task', 'assignee', 'due', 'deadline', 'state', 'progress', 'marks', 'estimate'], closed_mode: 'bottom', show_requests: true, show_provisional: false, show_cancelled: false, label_split: true,
        show_loose: true, inside_order: 'headings', place_order: { theme: 'name', milestone: 'day' }, label_order: 'name', done_order: 'newest', machine_order: 'first',
        open_levels: { goal: true, project: true, task: false }, requests_as_cards: true,
      },
    }])
    expect(screen.getByTestId('deck-view-preset-name').value).toBe('')
    expect(screen.getAllByTestId('deck-view-preset')).toHaveLength(1)
  })

  it('read the machine again before a change, so a preset another window kept in the meantime stays', async () => {
    const week = { name: 'Week', screen: 'tasks', view: WEEK_VIEW }
    const phone = { name: 'From the phone', screen: 'tasks', view: WEEK_VIEW }
    api.fetchViewPresets.mockResolvedValueOnce({ ...EMPTY, presets: [week] }).mockResolvedValue({ ...EMPTY, presets: [week, phone] })
    await open()
    await screen.findAllByTestId('deck-view-preset')
    fireEvent.change(screen.getByTestId('deck-view-preset-name'), { target: { value: 'Mine' } })
    press('deck-view-preset-save')
    await screen.findByText('Kept.')
    expect(api.putViewPresets.mock.calls[0][0].presets.map((preset) => preset.name)).toEqual(['Week', 'From the phone', 'Mine'])
  })

  it('write nothing while the machine has not been read, and when the read fails', async () => {
    api.fetchViewPresets.mockRejectedValue(new Error('down'))
    await open()
    fireEvent.change(screen.getByTestId('deck-view-preset-name'), { target: { value: 'Mine' } })
    expect(screen.getByTestId('deck-view-preset-save').disabled).toBe(true)
    expect(api.putViewPresets).not.toHaveBeenCalled()
  })

  it('put a view back when its name is pressed: the kind, the filters and the choices', async () => {
    api.fetchViewPresets.mockResolvedValue({ ...EMPTY, presets: [{ name: 'Week', screen: 'tasks', view: { ...WEEK_VIEW, kind: 'kanban', filters: { book: ['personal'], tier: ['below:agent_a:tiers/AP'] } } }] })
    await open()
    fireEvent.click(await screen.findByTestId('deck-view-preset-apply'))
    expect(getSeats().taskView).toBe('kanban')
    expect(getSplit()).toEqual({ agent: 'all', machine: 'all', kind: 'personal', tier: 'below:agent_a:tiers/AP' })
    expect(getDisplay()).toMatchObject({ rowKind: 'project', tableGroup: ['milestone', 'state'], columns: ['theme', 'task'], closedMode: 'flow', showRequests: false, showProvisional: true, showCancelled: true, labelSplit: false,
      showSubtasks: true, tableSort: [{ column: 'due', direction: 'desc' }, { column: 'hand', direction: 'asc' }], openLevels: { goal: false, project: true, task: true } })
  })

  it('make one the default of the screen, and the screen opens with it (once for a window), and take it off', async () => {
    api.fetchViewPresets.mockResolvedValue({ ...EMPTY, presets: [{ name: 'Week', screen: 'tasks', view: WEEK_VIEW }, { name: 'Page one', screen: 'page', view: WEEK_VIEW }] })
    await open()
    expect(await screen.findAllByTestId('deck-view-preset')).toHaveLength(1)
    fireEvent.click(screen.getByTestId('deck-view-preset-default'))
    await waitFor(() => expect(api.putViewPresets).toHaveBeenCalledTimes(1))
    expect(api.putViewPresets.mock.calls[0][0].defaults).toEqual({ tasks: 'Week' })
    await waitFor(() => expect(screen.getByTestId('deck-view-preset-default').getAttribute('aria-pressed')).toBe('true'))
    expect(screen.getByTestId('deck-view-tag-presets').textContent).toContain('Week')
    fireEvent.click(screen.getByTestId('deck-view-preset-default'))
    await waitFor(() => expect(api.putViewPresets.mock.calls[1][0].defaults).toEqual({}))
  })

  it('open a screen with its default preset the first time in a window, and leave what was chosen alone when the seat opens again', async () => {
    api.fetchViewPresets.mockResolvedValue({ ...EMPTY, presets: [{ name: 'Week', screen: 'tasks', view: WEEK_VIEW }], defaults: { tasks: 'Week' } })
    render(<TaskSeat />)
    await waitFor(() => expect(getDisplay().rowKind).toBe('project'))
    expect(getDisplay().tableGroup).toEqual(['milestone', 'state'])
    cleanup()
    act(() => { resetDisplay() })
    render(<TaskSeat />)
    await screen.findByTestId('deck-table')
    await act(async () => { await Promise.resolve() })
    expect(getDisplay().rowKind).toBe('task')
  })

  it('take a preset away, with the default if it was that one, and say when a preset cannot be kept', async () => {
    api.fetchViewPresets.mockResolvedValue({ ...EMPTY, presets: [{ name: 'Week', screen: 'tasks', view: WEEK_VIEW }], defaults: { tasks: 'Week' } })
    await open()
    fireEvent.click(await screen.findByTestId('deck-view-preset-remove'))
    await waitFor(() => expect(api.putViewPresets).toHaveBeenCalledWith({ presets: [], defaults: {} }))
    api.putViewPresets.mockRejectedValue(new Error('no'))
    fireEvent.change(screen.getByTestId('deck-view-preset-name'), { target: { value: 'Another' } })
    press('deck-view-preset-save')
    expect((await screen.findByRole('alert')).textContent).toContain('could not be kept')
  })

  it('say a machine with no platform root keeps none, and offer no field to name one', async () => {
    api.fetchViewPresets.mockResolvedValue({ ok: true, available: false, presets: [], defaults: {} })
    await open()
    expect(await screen.findByTestId('deck-view-presets-unavailable')).toBeTruthy()
    expect(screen.queryByTestId('deck-view-preset-save')).toBeNull()
  })

  it('go back to the first form: the table of tasks, no filter, the choices the face starts from', async () => {
    await open()
    press('deck-view-closed-flow')
    pick('deck-view-group-add', 'state')
    pick('deck-task-split-kind', 'personal')
    press('deck-task-view-kanban')
    press('deck-view-reset')
    expect(getSeats().taskView).toBe('table')
    expect(getSplit().kind).toBe('all')
    expect(getDisplay()).toMatchObject({ closedMode: 'hide', tableGroup: [], rowKind: 'task', columns: null, labelSplit: true })
    await screen.findByTestId('deck-table')
    expect(titles().length).toBeGreaterThan(0)
  })
})

describe('the order of the columns', () => {
  const headingIds = () => [...screen.getByTestId('deck-table').querySelectorAll('[data-testid^="deck-table-heading-"]')].map((node) => node.dataset.testid.replace('deck-table-heading-', ''))
  const listed = () => [...screen.getByTestId('deck-view-columns-part').querySelectorAll('[data-testid="deck-view-column-row"]')].map((node) => node.dataset.id)

  it('lists the columns that are drawn from the top in the order of the table, and the ones that are not after them', async () => {
    await open()
    expect(listed()).toEqual(['theme', 'milestone', 'project', 'assignee', 'due', 'deadline', 'state', 'progress', 'marks'])
    expect(headingIds()).toEqual(['name', 'theme', 'milestone', 'project', 'assignee', 'due', 'deadline', 'state', 'progress', 'marks'])
    expect(screen.getByTestId('deck-view-column-theme-up').disabled).toBe(true)
    expect(screen.getByTestId('deck-view-column-marks-down').disabled).toBe(true)
  })

  it('moves a column with ▲▼ and the table draws its columns in that order, a column checked now stands last', async () => {
    await open()
    press('deck-view-column-marks-up')
    press('deck-view-column-theme-down')
    expect(listed()).toEqual(['milestone', 'theme', 'project', 'assignee', 'due', 'deadline', 'state', 'marks', 'progress'])
    expect(headingIds()).toEqual(['name', 'milestone', 'theme', 'project', 'assignee', 'due', 'deadline', 'state', 'marks', 'progress'])
    expect(getDisplay().columns).toEqual(['milestone', 'theme', 'project', 'task', 'assignee', 'due', 'deadline', 'state', 'marks', 'progress'])
    press('deck-view-column-estimate')
    expect(headingIds().at(-1)).toBe('estimate')
    expect(screen.getByTestId('deck-view-column-estimate-down').disabled).toBe(true)
  })

  it('keeps the order in a preset, and the preset puts the table in that order again', async () => {
    await open()
    press('deck-view-column-due-up')
    press('deck-view-column-due-up')
    fireEvent.change(screen.getByTestId('deck-view-preset-name'), { target: { value: 'Due first' } })
    press('deck-view-preset-save')
    await screen.findByText('Kept.')
    const [{ presets }] = api.putViewPresets.mock.calls[0]
    expect(presets[0].view.columns).toEqual(['theme', 'milestone', 'due', 'project', 'task', 'assignee', 'deadline', 'state', 'progress', 'marks'])
    press('deck-view-columns-first')
    expect(headingIds()).toEqual(['name', 'theme', 'milestone', 'project', 'assignee', 'due', 'deadline', 'state', 'progress', 'marks'])
    fireEvent.click(await screen.findByTestId('deck-view-preset-apply'))
    expect(getDisplay().columns).toEqual(presets[0].view.columns)
    expect(headingIds()).toEqual(['name', 'theme', 'milestone', 'due', 'project', 'assignee', 'deadline', 'state', 'progress', 'marks'])
  })

  it('reads a preset kept in an order of its own as it is, and "the first columns" put the order back too', async () => {
    api.fetchViewPresets.mockResolvedValue({ ...EMPTY, presets: [{ name: 'Reversed', screen: 'tasks', view: { ...WEEK_VIEW, kind: 'table', columns: ['marks', 'due', 'theme'] } }] })
    await open()
    fireEvent.click(await screen.findByTestId('deck-view-preset-apply'))
    expect(getDisplay().columns).toEqual(['marks', 'due', 'theme'])
    expect(headingIds()).toEqual(['name', 'marks', 'due', 'theme'])
    press('deck-view-columns-first')
    expect(getDisplay().columns).toBeNull()
    expect(headingIds()[1]).toBe('theme')
  })
})
