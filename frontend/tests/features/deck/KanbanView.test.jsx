// @vitest-environment jsdom
//
// The kanban: the tasks as cards in four columns of state under the bands of their projects and goals, a provisional task a dashed card among the
// not started, done tasks of the last seven days only (the last three done in view, the rest behind "N more"), the subtasks of a task one count, the
// same bar of tiers as the list. The board only looks: no handle, no move, and a press goes to the page of the row (`pressRow`).
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, screen, act, within, fireEvent } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchItems: vi.fn(), fetchOutlook: vi.fn(), postState: vi.fn(), patchItem: vi.fn() }))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))
const press = vi.hoisted(() => ({ pressRow: vi.fn() }))
vi.mock('../../../src/features/deck/openSheetPress.js', () => press)

import KanbanView from '../../../src/features/deck/KanbanView.jsx'
import { resetBoard } from '../../../src/features/deck/boardState.js'
import { resetDeck } from '../../../src/features/deck/deckState.js'
import { resetFolds, toggleFold } from '../../../src/features/deck/foldState.js'
import { chooseDisplay } from '../../../src/features/deck/displayState.js'
import { resetSeats } from '../../../src/features/deck/seatState.js'
import { chooseSplit } from '../../../src/features/deck/splitState.js'
import { setSessions } from '../../../src/state/sessions.js'
import { ITEMS_RESPONSE, OUTLOOK_RESPONSE, TIER_DECK, TODAY, row } from './sampleBoard.js'
import { PROVISIONAL_GOAL, REAL_ITEMS_RESPONSE, REAL_GOAL, STANDING_GOAL } from './sampleRealBoard.js'

const withRows = (...rows) => ({ ...ITEMS_RESPONSE, books: [{ ...ITEMS_RESPONSE.books[0], items: [...ITEMS_RESPONSE.books[0].items, ...rows] }] })
// Two tasks given to the operator: one in "Deck core" (band `personal:2`) and one in "Deploy" (band `personal:3`).
const OPERATOR_ROWS = [row(30, 'task', 2, 7, 'Mine', { assignee: 'operator', due: '2026-12-15' }), row(31, 'task', 3, 5, 'Mine in deploy', { assignee: 'operator', state: 'doing' })]
// Five tasks done on five days, in the project "Deck core": the done cell shows the last three.
const DONE_ROWS = [1, 2, 3, 4, 5].map((day) => row(40 + day, 'task', 2, 10 + day, `Done on ${day}`, { state: 'done', done_at: `2026-12-1${day}T09:00:00+09:00` }))

beforeEach(() => {
  // The provisional rows are left out unless the bar asks for them; most of what is tried here is about the rows with them in.
  act(() => chooseDisplay({ showProvisional: true }))
  // jsdom has no layout, so it does not scroll an element.
  Element.prototype.scrollBy = vi.fn()
  api.fetchItems.mockResolvedValue(ITEMS_RESPONSE)
  api.fetchOutlook.mockResolvedValue(OUTLOOK_RESPONSE)
})

afterEach(() => {
  cleanup()
  act(() => { resetBoard(); resetDeck(); resetFolds(); resetSeats(); setSessions([]) })
  delete Element.prototype.scrollBy
  vi.resetAllMocks()
})

// The bar of the task seat narrows the cards to `tier` of the agent `agent_a` and the tiers below it.
const narrowTo = (tier) => act(() => chooseSplit({ tier: `below:agent_a:${tier}` }))
const headOf = (state) => screen.getAllByTestId('deck-kanban-column').find((node) => node.getAttribute('data-state') === state)
const cellsOf = (band, state) => [...document.querySelectorAll(`[data-testid="deck-kanban-lane"][data-band="${band}"] [data-testid="deck-kanban-cell"][data-state="${state}"]`)]
// The cell of a state in a band; in a band cut by label the one of the section of `label` ('' for the tasks with no label).
const cellOf = (band, state, label = '') => {
  const cells = cellsOf(band, state)
  return cells.find((cell) => cell.closest('[data-testid="deck-kanban-section"]')?.getAttribute('data-label') === label) ?? cells[0] ?? null
}
const laneOf = (title) => screen.getAllByTestId('deck-kanban-lane').find((node) => within(node).getByTestId('deck-kanban-lane-title').textContent === title)
const cardTitlesIn = (node) => within(node).queryAllByTestId('deck-kanban-title').map((title) => title.textContent)
const cardTitles = (state) => screen.getAllByTestId('deck-kanban-cell').filter((node) => node.getAttribute('data-state') === state).flatMap(cardTitlesIn)
const cardOf = (title) => screen.getAllByTestId('deck-kanban-card').find((node) => within(node).getByTestId('deck-kanban-title').textContent === title)

async function show() {
  render(<KanbanView />)
  await screen.findByTestId('deck-kanban-board')
}

describe('the board', () => {
  it('has five heads, not started, in progress, waiting, in review and done, each with how many cards it holds', async () => {
    await show()
    expect(screen.getAllByTestId('deck-kanban-column').map((node) => node.getAttribute('data-state'))).toEqual(['todo', 'doing', 'waiting', 'review', 'done'])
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
    expect(cellsOf('personal:2', 'todo').flatMap(cardTitlesIn)).toEqual(['Tables and rules', 'Doors for the tabs', 'Maybe a map screen', 'Check the sample'])
    expect(cellsOf('personal:2', 'done').flatMap(cardTitlesIn)).toEqual(['Write the plan'])
    expect(cardTitlesIn(cellOf('personal:3', 'waiting'))).toEqual(['Phone signing'])
    expect(cardTitles('doing')).toEqual([])
  })

  it('draws the tasks of no project as cells with no band over them (no title, no count, no fold), after the bands of the projects', async () => {
    api.fetchItems.mockResolvedValue(withRows(row(31, 'task', 1, 9, 'Straight in the theme', { state: 'todo' })))
    await show()
    const loose = screen.getByTestId('deck-kanban-loose')
    expect(cardTitlesIn(loose)).toEqual(['Straight in the theme'])
    expect(within(loose).queryByTestId('deck-kanban-lane-title')).toBeNull()
    expect(screen.getAllByTestId('deck-kanban-lane-title').map((node) => node.textContent)).toEqual(['Deck core', 'Deploy'])
    const goalBody = loose.parentElement
    expect([...goalBody.children].at(-1)).toBe(loose)
  })

  it('draws no band for the row the page stands in (its head says it): the page of a project has its cells without the project\'s band, the page of a goal its projects without the goal\'s', async () => {
    render(<KanbanView scope={{ book: 'personal', rootId: 2 }} />)
    await screen.findByTestId('deck-kanban-board')
    expect(screen.queryByTestId('deck-kanban-lane-title')).toBeNull()
    expect(screen.queryByTestId('deck-kanban-goal-title')).toBeNull()
    expect(screen.getAllByTestId('deck-kanban-card').length).toBeGreaterThan(0)
    cleanup()
    render(<KanbanView scope={{ book: 'personal', rootId: 1 }} />)
    await screen.findByTestId('deck-kanban-board')
    expect(screen.queryByTestId('deck-kanban-goal-title')).toBeNull()
    expect(screen.getAllByTestId('deck-kanban-lane-title').map((node) => node.textContent)).toEqual(['Deck core', 'Deploy'])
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
    expect(subs.getByTestId('deck-kanban-sub-count').textContent).toBe('▸ Requests: 3')
    expect(subs.getByTestId('deck-kanban-your-turn').textContent).toBe('Your turn 1')
    expect(within(cardOf('Doors for the tabs')).queryByTestId('deck-kanban-subs')).toBeNull()
  })

  it('is a card of a subtask, with its task\'s title small at its head, only when the bar asks for the subtasks, and the count of the task stays', async () => {
    await show()
    expect(cardOf('Write the migration')).toBeUndefined()
    act(() => chooseDisplay({ showSubtasks: true }))
    const sub = cardOf('Write the migration')
    expect(within(sub).getByTestId('deck-list-level').textContent).toBe('Request')
    expect(within(sub).getByTestId('deck-kanban-parent').textContent).toBe('Tables and rules')
    expect(sub.getAttribute('data-level')).toBe('subtask')
    expect(cardTitles('doing')).toContain('Write the migration')
    expect(within(cardOf('Tables and rules')).getByTestId('deck-kanban-sub-count').textContent).toBe('▸ Requests: 3')
    expect(cardOf('Spend on the extra seat?')).toBeUndefined()
  })

  it('is a dashed card marked "Provisional" when the task is provisional', async () => {
    await show()
    const card = cardOf('Maybe a map screen')
    expect(card.className).toContain('deck-kanban-card-provisional')
    expect(within(card).getByTestId('deck-kanban-provisional').textContent).toBe('Provisional')
    expect(cellOf('personal:2', 'todo').contains(card)).toBe(true)
  })

  it('has no handle, on a task or a subtask given to the operator or on any other, and no window that moves it', async () => {
    api.fetchItems.mockResolvedValue(withRows(...OPERATOR_ROWS))
    await show()
    act(() => chooseDisplay({ showSubtasks: true }))
    expect(screen.queryAllByTestId('deck-kanban-handle')).toHaveLength(0)
    expect(document.querySelector('.deck-list-handle')).toBeNull()
    expect(screen.queryByTestId('deck-kanban-overlay')).toBeNull()
  })

  it('goes where the row lives when its title is pressed, a task and a subtask alike, and writes nothing', async () => {
    api.fetchItems.mockResolvedValue(withRows(...OPERATOR_ROWS))
    await show()
    act(() => chooseDisplay({ showSubtasks: true }))
    fireEvent.click(within(cardOf('Mine')).getByTestId('deck-kanban-open'))
    expect(press.pressRow).toHaveBeenLastCalledWith(expect.objectContaining({ id: 30, level: 'task' }))
    fireEvent.click(within(cardOf('Write the migration')).getByTestId('deck-kanban-open'))
    expect(press.pressRow).toHaveBeenLastCalledWith(expect.objectContaining({ title: 'Write the migration', level: 'subtask' }))
    expect(api.postState).not.toHaveBeenCalled()
    expect(api.patchItem).not.toHaveBeenCalled()
  })

  it('says how long ago it was done on a done card, whose title alone goes grey', async () => {
    await show()
    const card = cardOf('Write the plan')
    expect(card.className).toContain('deck-kanban-card-done')
    expect(within(card).getByTestId('deck-kanban-done-on').textContent).toMatch(/^Done \d+\/\d+$/)
    expect(within(cardOf('Tables and rules')).queryByTestId('deck-kanban-done-on')).toBeNull()
  })
})

describe('the board only looks', () => {
  it('says so in a line over the bands, and in a line for the sideways swipe that a narrow view shows', async () => {
    await show()
    expect(screen.getByTestId('deck-kanban-note').textContent).toContain('no handle')
    expect(screen.getByTestId('deck-kanban-swipe')).toBeTruthy()
  })

  it('lets a narrow view be swiped to the left edge of the board: the stops of the swipe leave the inset of the heads in front of the first one', () => {
    const kanbanCss = readFileSync(resolve(import.meta.dirname, '../../../src/features/deck/Kanban.css'), 'utf-8')
    const narrow = kanbanCss.slice(kanbanCss.indexOf('@container (max-width: 680px)'))
    const scroll = narrow.match(/\.deck-kanban-scroll \{[^}]*\}/)?.[0] ?? ''
    expect(scroll).toContain('scroll-snap-type: x mandatory')
    expect(scroll).toContain('scroll-padding-inline-start: calc(var(--deck-kanban-inset-left) * var(--deck-zoom, 1))')
  })

  it('goes to the page of a goal when the title of its band is pressed, and to the page of a project when the title of its lane is', async () => {
    await show()
    fireEvent.click(within(screen.getAllByTestId('deck-kanban-goal')[0]).getByTestId('deck-kanban-goal-title'))
    expect(press.pressRow).toHaveBeenLastCalledWith(expect.objectContaining({ level: 'goal' }))
    fireEvent.click(within(laneOf('Deck core')).getByTestId('deck-kanban-lane-title'))
    expect(press.pressRow).toHaveBeenLastCalledWith(expect.objectContaining({ level: 'project', title: 'Deck core' }))
  })

  it('shows the last three done cards of a project, the one done last first, and opens the rest from the line "N more"', async () => {
    api.fetchItems.mockResolvedValue(withRows(...DONE_ROWS))
    await show()
    const cell = cellOf('personal:2', 'done')
    expect(cardTitlesIn(cell)).toEqual(['Done on 5', 'Done on 4', 'Done on 3'])
    const more = within(cell).getByTestId('deck-kanban-more')
    expect(more.textContent).toContain('3 more')
    expect(within(headOf('done')).getByTestId('deck-kanban-count').textContent).toBe('6')
    fireEvent.click(more)
    expect(cardTitlesIn(cell)).toEqual(['Done on 5', 'Done on 4', 'Done on 3', 'Done on 2', 'Done on 1', 'Write the plan'])
    expect(within(cell).queryByTestId('deck-kanban-more')).toBeNull()
  })

  it('has no line "N more" in a done cell that holds three cards or fewer', async () => {
    await show()
    expect(screen.queryByTestId('deck-kanban-more')).toBeNull()
  })
})

describe('the tiers', () => {
  it('narrow the cards to the chosen tier and the tiers below it until "all" is chosen', async () => {
    narrowTo('tiers/AP/tiers/Deck')
    await show()
    expect(cardTitles('todo')).toEqual(['Tables and rules', 'Maybe a map screen', 'Check the sample'])
    expect(cardTitles('waiting')).toEqual([])
    act(() => chooseSplit({ tier: 'all' }))
    expect(cardTitles('waiting')).toEqual(['Phone signing'])
    expect(cardTitles('todo')).toHaveLength(6)
  })

  it('show every card when nothing is chosen, whatever tab is open', async () => {
    act(() => setSessions([{ id: 'ses_a', title: 'work', created_at: 1, agent_id: 'agent_a', tier: 'tiers/AP/tiers/Deck' }]))
    await show()
    expect(cardTitles('todo')).toHaveLength(6)
  })

  it('show done tasks of any age and the cancelled ones in the done column when done and cancelled rows are asked for', async () => {
    api.fetchItems.mockResolvedValue(withRows(row(30, 'task', 2, 7, 'Done long ago', { state: 'done', done_at: '2026-12-01T09:00:00+09:00' })))
    act(() => chooseDisplay({ closedMode: 'flow', showCancelled: true }))
    await show()
    expect(cardTitles('done')).toEqual(['Write the plan', 'Own calendar widget', 'Done long ago'])
    expect(within(cardOf('Own calendar widget')).getByTestId('deck-kanban-cancelled').textContent).toBe('Cancelled')
  })

  it('show the cancelled ones only, and keep the seven days for the done ones, when only cancelled rows are asked for', async () => {
    api.fetchItems.mockResolvedValue(withRows(row(30, 'task', 2, 7, 'Done long ago', { state: 'done', done_at: '2026-12-01T09:00:00+09:00' })))
    act(() => chooseDisplay({ closedMode: 'hide', showCancelled: true }))
    await show()
    expect(cardTitles('done')).toEqual(['Write the plan', 'Own calendar widget'])
    expect(within(cardOf('Own calendar widget')).getByTestId('deck-kanban-cancelled').textContent).toBe('Cancelled')
    expect(within(headOf('done')).getByText('Done in the last 7 days')).toBeTruthy()
  })

  it('show the done ones of any age only, with no note of the seven days, when only done rows are asked for', async () => {
    api.fetchItems.mockResolvedValue(withRows(row(30, 'task', 2, 7, 'Done long ago', { state: 'done', done_at: '2026-12-01T09:00:00+09:00' })))
    act(() => chooseDisplay({ closedMode: 'flow', showCancelled: false }))
    await show()
    expect(cardTitles('done')).toEqual(['Write the plan', 'Done long ago'])
    expect(within(headOf('done')).queryByText('Done in the last 7 days')).toBeNull()
  })

  it('say so when the cut leaves no card', async () => {
    api.fetchItems.mockResolvedValue({ ok: true, today: TODAY, books: [{ name: 'personal', items: [row(1, 'task', null, 1, 'only', { state: 'someday' })], links: [], health_advice: {} }] })
    render(<KanbanView />)
    expect(await screen.findByTestId('deck-kanban-none-shown')).toBeTruthy()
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


describe('the labels of a project', () => {
  const sectionsOf = (band) => [...document.querySelectorAll(`[data-testid="deck-kanban-lane"][data-band="${band}"] [data-testid="deck-kanban-section"]`)]
  const nameOf = (section) => within(section).getByTestId('deck-kanban-section-name').textContent
  const titlesOfSection = (section) => cardTitlesIn(section)

  it('cuts the band of a project whose tasks have a label into a section for each label, and last the tasks with none', async () => {
    await show()
    const sections = sectionsOf('personal:2')
    expect(sections.map(nameOf)).toEqual(['#backend', 'No label'])
    expect(sections.map((section) => section.getAttribute('data-label'))).toEqual(['backend', ''])
    expect(sections.map((section) => within(section).getByTestId('deck-kanban-section-count').textContent)).toEqual(['2', '3'])
    expect(titlesOfSection(sections[0])).toEqual(['Tables and rules', 'Doors for the tabs'])
    expect(titlesOfSection(sections[1])).toEqual(['Maybe a map screen', 'Check the sample', 'Write the plan'])
    for (const section of sections) expect(within(section).getAllByTestId('deck-kanban-cell').map((cell) => cell.getAttribute('data-state'))).toEqual(['todo', 'doing', 'waiting', 'review', 'done'])
    expect(within(laneOf('Deck core')).getByTestId('deck-kanban-lane-count').textContent).toBe('5')
  })

  it('leaves the band of a project with no label in one set of cells', async () => {
    await show()
    expect(sectionsOf('personal:3')).toHaveLength(0)
    expect(cellsOf('personal:3', 'todo')).toHaveLength(1)
  })

  it('leaves out the section of the tasks with none when every task has a label', async () => {
    api.fetchItems.mockResolvedValue({ ...ITEMS_RESPONSE, books: [{ ...ITEMS_RESPONSE.books[0], items: ITEMS_RESPONSE.books[0].items.map((item) => (item.level === 'task' && item.parent_id === 2 ? { ...item, labels: ['backend'] } : item)) }] })
    await show()
    expect(sectionsOf('personal:2').map(nameOf)).toEqual(['#backend'])
  })

  it('stands a task under two labels whole under each, with a mark of its places, and counts it once in the band', async () => {
    api.fetchItems.mockResolvedValue(withRows(row(30, 'task', 2, 7, 'Across', { assignee: TIER_DECK, labels: ['screens', 'backend'] })))
    await show()
    const [backend, screens, none] = sectionsOf('personal:2')
    expect([backend, screens, none].map(nameOf)).toEqual(['#backend', '#screens', 'No label'])
    expect(titlesOfSection(backend)).toEqual(['Tables and rules', 'Doors for the tabs', 'Across'])
    expect(titlesOfSection(screens)).toEqual(['Across'])
    expect(within(screens).queryByTestId('deck-kanban-folded')).toBeNull()
    for (const section of [backend, screens]) {
      const card = within(section).getAllByTestId('deck-kanban-card').find((one) => one.dataset.rowId === '30')
      expect(within(card).getByTestId('deck-places-mark').textContent).toBe('2 places')
    }
    expect(within(backend).getByTestId('deck-kanban-section-count').textContent).toBe('3')
    expect(within(screens).getByTestId('deck-kanban-section-count').textContent).toBe('1')
    expect(within(laneOf('Deck core')).getByTestId('deck-kanban-lane-count').textContent).toBe('6')
    fireEvent.click(within(within(screens).getByTestId('deck-kanban-card')).getByTestId('deck-kanban-open'))
    expect(press.pressRow).toHaveBeenCalledWith(expect.objectContaining({ id: 30 }))
  })

  it('shuts the sections with the cells of the project under its fold', async () => {
    await show()
    fireEvent.click(within(laneOf('Deck core')).getByTestId('deck-kanban-fold'))
    expect(sectionsOf('personal:2')).toHaveLength(0)
  })
})
