// @vitest-environment jsdom
//
// The kanban: the tasks as cards in four columns of state under the bands of their projects and goals, a provisional task a dashed card among the
// not started, done tasks of the last seven days only, the subtasks of a task one count, the same bar of tiers as the list, and the cards of the
// operator dragged to another column of their own band: the backend moves them or refuses, and a refusal opens the window that asks for what is missing.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, screen, act, within, fireEvent, waitFor } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchItems: vi.fn(), fetchOutlook: vi.fn(), postState: vi.fn(), patchItem: vi.fn() }))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))

import { DeckApiError } from '../../../src/features/deck/deckApi.js'
import KanbanView from '../../../src/features/deck/KanbanView.jsx'
import { resetBoard } from '../../../src/features/deck/boardState.js'
import { resetDeck } from '../../../src/features/deck/deckState.js'
import { resetFolds, toggleFold } from '../../../src/features/deck/foldState.js'
import { choose, resetSeats } from '../../../src/features/deck/seatState.js'
import { setSessions } from '../../../src/state/sessions.js'
import { ITEMS_RESPONSE, OUTLOOK_RESPONSE, TODAY, row } from './sampleBoard.js'
import { PROVISIONAL_GOAL, REAL_ITEMS_RESPONSE, REAL_GOAL, STANDING_GOAL } from './sampleRealBoard.js'

const withRows = (...rows) => ({ ...ITEMS_RESPONSE, books: [{ ...ITEMS_RESPONSE.books[0], items: [...ITEMS_RESPONSE.books[0].items, ...rows] }] })
// Two tasks given to the operator: one in "Deck core" (band `personal:2`) and one in "Deploy" (band `personal:3`).
const OPERATOR_ROWS = [row(30, 'task', 2, 7, 'Mine', { assignee: 'operator', due: '2026-12-15' }), row(31, 'task', 3, 5, 'Mine in deploy', { assignee: 'operator', state: 'doing' })]

beforeEach(() => {
  // The provisional rows are left out unless the bar asks for them; most of what is tried here is about the rows with them in.
  act(() => choose({ showProvisional: true }))
  // jsdom has no layout, so it does not scroll an element.
  Element.prototype.scrollBy = vi.fn()
  api.fetchItems.mockResolvedValue(ITEMS_RESPONSE)
  api.fetchOutlook.mockResolvedValue(OUTLOOK_RESPONSE)
})

afterEach(() => {
  cleanup()
  act(() => { resetBoard(); resetDeck(); resetFolds(); resetSeats(); setSessions([]) })
  delete document.elementFromPoint
  delete Element.prototype.scrollBy
  vi.resetAllMocks()
})

// The bar of the task seat narrows the cards to `tier` of the agent `agent_a` and the tiers below it.
const narrowTo = (tier) => act(() => choose({ scope: `agent_a:${tier}` }))
const headOf = (state) => screen.getAllByTestId('deck-kanban-column').find((node) => node.getAttribute('data-state') === state)
const cellOf = (band, state) => document.querySelector(`[data-kanban-cell][data-band="${band}"][data-state="${state}"]`)
const laneOf = (title) => screen.getAllByTestId('deck-kanban-lane').find((node) => within(node).getByTestId('deck-kanban-lane-title').textContent === title)
const cardTitlesIn = (node) => within(node).queryAllByTestId('deck-kanban-title').map((title) => title.textContent)
const cardTitles = (state) => screen.getAllByTestId('deck-kanban-cell').filter((node) => node.getAttribute('data-state') === state).flatMap(cardTitlesIn)
const cardOf = (title) => screen.getAllByTestId('deck-kanban-card').find((node) => within(node).getByTestId('deck-kanban-title').textContent === title)

async function show() {
  render(<KanbanView />)
  await screen.findByTestId('deck-kanban-board')
}

// Drag the card to the cell under the pointer, as a mouse does: down on the handle, a move over the cell, up.
function dragTo(title, cell) {
  document.elementFromPoint = () => cell
  const handle = within(cardOf(title)).getByTestId('deck-kanban-handle')
  fireEvent.pointerDown(handle)
  fireEvent.pointerMove(handle)
  fireEvent.pointerUp(handle)
}

describe('the board', () => {
  it('has four heads, not started, in progress, waiting and done, each with how many cards it holds', async () => {
    await show()
    expect(screen.getAllByTestId('deck-kanban-column').map((node) => node.getAttribute('data-state'))).toEqual(['todo', 'doing', 'waiting', 'done'])
    expect(within(headOf('todo')).getByTestId('deck-kanban-count').textContent).toBe('6')
    expect(within(headOf('doing')).getByTestId('deck-kanban-count').textContent).toBe('0')
    expect(within(headOf('done')).getByTestId('deck-kanban-count').textContent).toBe('1')
    expect(within(headOf('done')).getByText('Done in the last 7 days')).toBeTruthy()
  })

  it('stands the cards in the bands of their goal and project, in the order of the list, each project\'s lane with its count', async () => {
    await show()
    expect(screen.getByTestId('deck-kanban-goal-title').textContent).toBe('Ship Deck')
    expect(screen.getAllByTestId('deck-kanban-lane-title').map((node) => node.textContent)).toEqual(['Deck core', 'Deploy'])
    expect(screen.getAllByTestId('deck-kanban-lane-count').map((node) => node.textContent)).toEqual(['5', '3'])
    expect(screen.getAllByTestId('deck-kanban-owner').map((node) => node.textContent)).toEqual(['AP / Deck', 'AP / Client'])
    expect(screen.getAllByTestId('deck-kanban-owner').map((node) => node.getAttribute('title'))).toEqual(['AP / Deck', 'AP / Client'])
    expect(cardTitlesIn(cellOf('personal:2', 'todo'))).toEqual(['Tables and rules', 'Doors for the tabs', 'Maybe a map screen', 'Check the sample'])
    expect(cardTitlesIn(cellOf('personal:2', 'done'))).toEqual(['Write the plan'])
    expect(cardTitlesIn(cellOf('personal:3', 'waiting'))).toEqual(['Phone signing'])
    expect(cardTitles('doing')).toEqual([])
  })

  it('leaves out a task put away or cancelled and a task done more than seven days before the record says so', async () => {
    api.fetchItems.mockResolvedValue(withRows(
      row(30, 'task', 2, 7, 'Done long ago', { state: 'done', done_at: '2026-12-01T09:00:00+09:00', updated_at: '2026-12-12T09:00:00+09:00' }),
    ))
    await show()
    const shown = screen.getAllByTestId('deck-kanban-title').map((node) => node.textContent)
    for (const gone of ['Own calendar widget', 'Widget on the lock screen', 'Done long ago']) expect(shown).not.toContain(gone)
  })

  it('shuts the cells of a project under the fold of its band, and the projects under the fold of a goal', async () => {
    await show()
    fireEvent.click(within(laneOf('Deploy')).getByTestId('deck-kanban-fold'))
    expect(cellOf('personal:3', 'todo')).toBeNull()
    expect(within(laneOf('Deploy')).getByTestId('deck-kanban-lane-count').textContent).toBe('3')
    expect(cellOf('personal:2', 'todo')).toBeTruthy()
    fireEvent.click(screen.getByTestId('deck-kanban-goal-fold'))
    expect(screen.queryAllByTestId('deck-kanban-lane')).toHaveLength(0)
  })

  it('shares its folds with the list and the gantt: a project shut there is shut here, and one shut here stays shut there', async () => {
    const deploy = ITEMS_RESPONSE.books[0].items.find((item) => item.title === 'Deploy')
    act(() => toggleFold(deploy))
    await show()
    expect(cellOf('personal:3', 'todo')).toBeNull()
    expect(cellOf('personal:2', 'todo')).toBeTruthy()
    fireEvent.click(within(laneOf('Deploy')).getByTestId('deck-kanban-fold'))
    expect(cellOf('personal:3', 'todo')).toBeTruthy()
  })

  it('gives no check for showing done and cancelled rows', async () => {
    await show()
    expect(screen.queryAllByRole('checkbox')).toHaveLength(0)
  })
})

describe('a card', () => {
  it('shows the level tag, the labels, the title, the tier, the due day, the deadline, the marks and the subtasks of a task, and no project', async () => {
    await show()
    const card = within(cardOf('Doors for the tabs'))
    expect(card.getByTestId('deck-list-level').textContent).toBe('Task')
    expect(card.getByTestId('deck-kanban-label').textContent).toBe('#backend')
    expect(card.queryByTestId('deck-kanban-project')).toBeNull()
    expect(card.getByTestId('deck-list-tier-tag').textContent).toBe('AP / Client')
    expect(card.getByTestId('deck-list-tier-tag').getAttribute('title')).toBe('AP / Client')
    expect(card.getByTestId('deck-list-due').textContent).toBe('due 12/14')
    expect(card.getByTestId('deck-list-deadline').textContent).toBe('⚑ 12/14')
    expect(card.getByTestId('deck-kanban-mark').getAttribute('data-mark')).toBe('date_soon')
    const subs = within(cardOf('Tables and rules'))
    expect(subs.getByTestId('deck-kanban-sub-count').textContent).toBe('▸ 3 subtasks')
    expect(subs.getByTestId('deck-kanban-your-turn').textContent).toBe('Your turn 1')
    expect(within(cardOf('Doors for the tabs')).queryByTestId('deck-kanban-subs')).toBeNull()
  })

  it('is a card of a subtask, with its task\'s title small at its head, only when the bar asks for the subtasks, and the count of the task stays', async () => {
    await show()
    expect(cardOf('Write the migration')).toBeUndefined()
    act(() => choose({ showSubtasks: true }))
    const sub = cardOf('Write the migration')
    expect(within(sub).getByTestId('deck-list-level').textContent).toBe('Sub')
    expect(within(sub).getByTestId('deck-kanban-parent').textContent).toBe('Tables and rules')
    expect(sub.getAttribute('data-level')).toBe('subtask')
    expect(cardTitles('doing')).toContain('Write the migration')
    expect(within(cardOf('Tables and rules')).getByTestId('deck-kanban-sub-count').textContent).toBe('▸ 3 subtasks')
    expect(cardOf('Spend on the extra seat?')).toBeUndefined()
  })

  it('has the handle on a subtask given to the operator, as on a task given to the operator, and not on the others', async () => {
    await show()
    act(() => choose({ showSubtasks: true }))
    expect(within(cardOf('Where do the books live?')).queryByTestId('deck-kanban-handle')).not.toBeNull()
    expect(within(cardOf('Write the migration')).queryByTestId('deck-kanban-handle')).toBeNull()
  })

  it('is a dashed card marked "Provisional" when the task is provisional', async () => {
    await show()
    const card = cardOf('Maybe a map screen')
    expect(card.className).toContain('deck-kanban-card-provisional')
    expect(within(card).getByTestId('deck-kanban-provisional').textContent).toBe('Provisional')
    expect(cellOf('personal:2', 'todo').contains(card)).toBe(true)
  })

  it('has a handle only when the task is given to the operator', async () => {
    api.fetchItems.mockResolvedValue(withRows(...OPERATOR_ROWS))
    await show()
    expect(screen.getAllByTestId('deck-kanban-handle').map((node) => node.getAttribute('aria-label'))).toEqual(['Move "Mine" to another column', 'Move "Mine in deploy" to another column'])
    expect(within(cardOf('Tables and rules')).queryByTestId('deck-kanban-handle')).toBeNull()
  })
})

describe('the tiers', () => {
  it('narrow the cards to the chosen tier and the tiers below it until "all" is chosen', async () => {
    narrowTo('tiers/AP/tiers/Deck')
    await show()
    expect(cardTitles('todo')).toEqual(['Tables and rules', 'Maybe a map screen', 'Check the sample'])
    expect(cardTitles('waiting')).toEqual([])
    act(() => choose({ scope: 'all' }))
    expect(cardTitles('waiting')).toEqual(['Phone signing'])
    expect(cardTitles('todo')).toHaveLength(6)
  })

  it('show every card when nothing is chosen, whatever tab is open', async () => {
    act(() => setSessions([{ id: 'ses_a', title: 'work', created_at: 1, agent_id: 'agent_a', tier: 'tiers/AP/tiers/Deck' }]))
    await show()
    expect(cardTitles('todo')).toHaveLength(6)
  })

  it('keep the tasks given to the operator and the tasks with a subtask given to the operator when "you" is chosen', async () => {
    act(() => choose({ scope: 'you' }))
    await show()
    expect(screen.getAllByTestId('deck-kanban-title').map((node) => node.textContent)).toEqual(['Tables and rules'])
  })

  it('show done tasks of any age and the cancelled ones in the done column when done and cancelled rows are asked for', async () => {
    api.fetchItems.mockResolvedValue(withRows(row(30, 'task', 2, 7, 'Done long ago', { state: 'done', done_at: '2026-12-01T09:00:00+09:00' })))
    act(() => choose({ showClosed: true }))
    await show()
    expect(cardTitles('done')).toEqual(['Write the plan', 'Own calendar widget', 'Done long ago'])
    expect(within(cardOf('Own calendar widget')).getByTestId('deck-kanban-cancelled').textContent).toBe('Cancelled')
  })

  it('say so when the cut leaves no card', async () => {
    api.fetchItems.mockResolvedValue({ ok: true, today: TODAY, books: [{ name: 'personal', items: [row(1, 'task', null, 1, 'only', { state: 'someday' })], links: [], health_advice: {} }] })
    render(<KanbanView />)
    expect(await screen.findByTestId('deck-kanban-none-shown')).toBeTruthy()
  })
})

describe('dragging a card to another column', () => {
  beforeEach(() => {
    api.fetchItems.mockResolvedValue(withRows(...OPERATOR_ROWS))
    api.postState.mockResolvedValue({ ok: true, item: {}, told: [] })
    api.patchItem.mockResolvedValue({ ok: true, item: {} })
  })

  it('asks the backend to move the task to the state of the column, and reads the board again', async () => {
    await show()
    const reads = api.fetchItems.mock.calls.length
    dragTo('Mine', cellOf('personal:2', 'doing'))
    await waitFor(() => expect(api.postState).toHaveBeenCalledWith({ book: 'personal', id: 30, to: 'doing', evidence: undefined }))
    await waitFor(() => expect(api.fetchItems.mock.calls.length).toBeGreaterThan(reads))
    expect(screen.queryByTestId('deck-kanban-overlay')).toBeNull()
  })

  it('moves with the arrow keys on the handle too, to the next column', async () => {
    await show()
    fireEvent.keyDown(within(cardOf('Mine')).getByTestId('deck-kanban-handle'), { key: 'ArrowRight' })
    await waitFor(() => expect(api.postState).toHaveBeenCalledWith({ book: 'personal', id: 30, to: 'doing', evidence: undefined }))
  })

  it('asks nothing of the backend when it is dropped in the cell it came from, or outside every cell', async () => {
    await show()
    dragTo('Mine', cellOf('personal:2', 'todo'))
    dragTo('Mine', null)
    expect(api.postState).not.toHaveBeenCalled()
    expect(screen.queryByTestId('deck-kanban-overlay')).toBeNull()
  })

  it('says it cannot move to another project, and writes nothing, when it is dropped on the band of another project', async () => {
    await show()
    dragTo('Mine', cellOf('personal:3', 'doing'))
    const window = await screen.findByTestId('deck-kanban-elsewhere')
    expect(within(window).getByText('It cannot move to another project')).toBeTruthy()
    expect(within(window).getByTestId('deck-kanban-move-path').textContent).toBe('Deck core → Deploy')
    expect(api.postState).not.toHaveBeenCalled()
    fireEvent.click(within(window).getByTestId('deck-kanban-back'))
    expect(screen.queryByTestId('deck-kanban-overlay')).toBeNull()
  })

  it('says a dependency that is not done holds it back and names that task, with no field to type and "Back" only', async () => {
    api.postState.mockRejectedValue(new DeckApiError('deck_refused', '', 409, ['dependency_open:6', 'missing_field:estimate_head_usd', 'missing_field:estimate_children_usd', 'missing_field:estimate_hours']))
    await show()
    dragTo('Mine', cellOf('personal:2', 'doing'))
    const window = await screen.findByTestId('deck-kanban-refused')
    expect(within(window).getByTestId('deck-kanban-reason-dependency').textContent).toContain('"Doors for the tabs" is not done')
    expect(within(window).getByTestId('deck-kanban-move-path').textContent).toBe('To do → Doing')
    expect(within(window).queryAllByTestId('deck-kanban-group')).toHaveLength(0)
    expect(within(window).queryAllByRole('textbox')).toHaveLength(0)
    expect(within(window).queryByTestId('deck-kanban-submit')).toBeNull()
    fireEvent.click(within(window).getByTestId('deck-kanban-back'))
    expect(screen.queryByTestId('deck-kanban-overlay')).toBeNull()
  })

  it('asks for the three estimates when taking a task up without them, writes them, and moves again', async () => {
    api.postState.mockRejectedValueOnce(new DeckApiError('deck_refused', '', 400, ['missing_field:estimate_head_usd', 'missing_field:estimate_children_usd', 'missing_field:estimate_hours']))
    await show()
    dragTo('Mine', cellOf('personal:2', 'doing'))
    const window = await screen.findByTestId('deck-kanban-refused')
    // What moving to done will ask for is shown faint under the estimates, and cannot be typed yet.
    expect(within(window).getAllByTestId('deck-kanban-group').map((group) => group.disabled)).toEqual([false, true, true])
    const submit = within(window).getByTestId('deck-kanban-submit')
    expect(submit.disabled).toBe(true)
    for (const [name, value] of [['estimate_head_usd', '1'], ['estimate_children_usd', '2.5'], ['estimate_hours', '0']]) fireEvent.change(within(window).getByTestId(`deck-kanban-input-${name}`), { target: { value } })
    expect(submit.disabled).toBe(false)
    fireEvent.click(submit)
    await waitFor(() => expect(api.postState).toHaveBeenCalledTimes(2))
    expect(api.patchItem).toHaveBeenCalledWith({ book: 'personal', id: 30, changes: { estimate_head_usd: 1, estimate_children_usd: 2.5, estimate_hours: 0 } })
    expect(api.patchItem.mock.invocationCallOrder[0]).toBeLessThan(api.postState.mock.invocationCallOrder[1])
    await waitFor(() => expect(screen.queryByTestId('deck-kanban-overlay')).toBeNull())
  })

  it('asks for the three actuals and the proof of done when finishing a task without them, and sends the proof with the move', async () => {
    api.postState.mockRejectedValueOnce(new DeckApiError('deck_refused', '', 400, ['missing_field:actual_head_usd', 'missing_field:actual_children_usd', 'missing_field:actual_hours', 'evidence_required']))
    await show()
    dragTo('Mine in deploy', cellOf('personal:3', 'done'))
    const window = await screen.findByTestId('deck-kanban-refused')
    expect(within(window).getByTestId('deck-kanban-submit').textContent).toBe('Enter and mark done')
    for (const name of ['actual_head_usd', 'actual_children_usd', 'actual_hours']) fireEvent.change(within(window).getByTestId(`deck-kanban-input-${name}`), { target: { value: '1' } })
    fireEvent.change(within(window).getByTestId('deck-kanban-input-evidence'), { target: { value: 'PR 540' } })
    fireEvent.click(within(window).getByTestId('deck-kanban-submit'))
    await waitFor(() => expect(api.postState).toHaveBeenLastCalledWith({ book: 'personal', id: 31, to: 'done', evidence: 'PR 540' }))
    expect(api.patchItem).toHaveBeenCalledWith({ book: 'personal', id: 31, changes: { actual_head_usd: 1, actual_children_usd: 1, actual_hours: 1 } })
  })

  it('keeps the window open with the new reason when the move is refused again', async () => {
    api.postState
      .mockRejectedValueOnce(new DeckApiError('deck_refused', '', 400, ['missing_field:estimate_head_usd', 'missing_field:estimate_children_usd', 'missing_field:estimate_hours']))
      .mockRejectedValueOnce(new DeckApiError('deck_refused', '', 409, ['dependency_open:6']))
    await show()
    dragTo('Mine', cellOf('personal:2', 'doing'))
    const window = await screen.findByTestId('deck-kanban-refused')
    for (const name of ['estimate_head_usd', 'estimate_children_usd', 'estimate_hours']) fireEvent.change(within(window).getByTestId(`deck-kanban-input-${name}`), { target: { value: '1' } })
    fireEvent.click(within(window).getByTestId('deck-kanban-submit'))
    expect(await screen.findByTestId('deck-kanban-reason-dependency')).toBeTruthy()
  })

  it('says so on the board, with the code, when the backend fails in another way', async () => {
    api.postState.mockRejectedValue(new DeckApiError('network', '', 0))
    await show()
    dragTo('Mine', cellOf('personal:2', 'doing'))
    expect((await screen.findByTestId('deck-kanban-move-failed')).textContent).toContain('network')
    expect(screen.queryByTestId('deck-kanban-overlay')).toBeNull()
  })
})

describe('the standing goal of a notebook in the shape of the operator\'s', () => {
  it('puts the band of the real goal first and the band of the standing goal after them, open, so that the cards of the errands are in sight', async () => {
    api.fetchItems.mockResolvedValue(REAL_ITEMS_RESPONSE)
    await show()
    const goals = screen.getAllByTestId('deck-kanban-goal')
    expect(goals.map((node) => within(node).getByTestId('deck-kanban-goal-title').textContent)).toEqual([REAL_GOAL, PROVISIONAL_GOAL, STANDING_GOAL, STANDING_GOAL])
    const standing = goals[2]
    expect(within(standing).queryAllByTestId('deck-kanban-lane').length).toBeGreaterThan(0)
    expect(within(standing).queryByTestId('deck-kanban-goal-count')).toBeNull()
  })

  it('says how many cards a band holds when the operator has shut it', async () => {
    api.fetchItems.mockResolvedValue(REAL_ITEMS_RESPONSE)
    await show()
    fireEvent.click(within(screen.getAllByTestId('deck-kanban-goal')[2]).getByTestId('deck-kanban-goal-fold'))
    const standing = screen.getAllByTestId('deck-kanban-goal')[2]
    expect(within(standing).queryAllByTestId('deck-kanban-lane')).toHaveLength(0)
    expect(within(standing).getByTestId('deck-kanban-goal-count').textContent).toBe('9 cards')
  })
})
