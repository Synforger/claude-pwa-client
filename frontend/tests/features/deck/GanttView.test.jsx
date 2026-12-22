// @vitest-environment jsdom
//
// The gantt: the table's rows (their kind, headings and order are the face's) in a title column at the left, on every width of screen, with a bar each over the days of the width the operator picks, a line from a row
// to the rows that wait for it, a line for today, a flag line for a deadline, an arrow where a bar runs past the edge, and the same bar of tiers as the list. The gantt only looks: a press on a title
// goes where the row lives (`openRowTarget`).
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act, within } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchItems: vi.fn(), fetchOutlook: vi.fn() }))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))
const target = vi.hoisted(() => ({ openRowTarget: vi.fn(), hasPage: () => true }))
vi.mock('../../../src/features/deck/table/openRowTarget.js', () => target)

import GanttView from '../../../src/features/deck/GanttView.jsx'
import { resetBoard } from '../../../src/features/deck/boardState.js'
import { resetDeck } from '../../../src/features/deck/deckState.js'
import { resetSeats } from '../../../src/features/deck/seatState.js'
import { chooseSplit } from '../../../src/features/deck/splitState.js'
import { chooseOpen, resetDisplay } from '../../../src/features/deck/displayState.js'
import { ROW_MARK } from '../../../src/features/deck/stateMarks.js'
import { readTableView } from '../../../src/features/deck/table/viewShape.js'
import { setSessions } from '../../../src/state/sessions.js'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { OUTLOOK_RESPONSE, TODAY, row } from './sampleBoard.js'

const ITEMS = [
  row(1, 'goal', null, 1, 'Ship', { deadline: '2026-12-31' }),
  row(2, 'project', 1, 1, 'Core'),
  row(3, 'task', 2, 1, 'Write', { state: 'doing', start_planned: '2026-12-08', due: '2026-12-14', deadline: '2026-12-14' }),
  row(4, 'subtask', 3, 1, 'Sketch', { start_planned: '2026-12-09', due: '2026-12-10', assignee: 'operator' }),
  row(5, 'task', 2, 2, 'Check', { start_planned: '2026-12-15', due: '2026-12-20' }),
  row(6, 'task', 2, 3, 'Wait', { state: 'waiting', start_planned: '2026-12-16', due: '2026-12-22' }),
  row(7, 'task', 2, 4, 'Maybe', { state: 'provisional', start_planned: '2026-12-17', due: '2026-12-19' }),
  row(8, 'task', 2, 5, 'Dot', { start_planned: '2026-12-18', due: '2026-12-18' }),
  row(9, 'project', 1, 2, 'Empty'),
]
const LINKS = [{ id: 1, kind: 'depends', item_id: 5, other_id: 3, external_db: null }]

const respondWith = (items = ITEMS, links = LINKS) => api.fetchItems.mockResolvedValue({ ok: true, today: TODAY, books: [{ name: 'personal', items, links, health_advice: {} }] })
const rowOf = (title) => screen.getAllByTestId('deck-gantt-row').find((node) => node.querySelector('[data-testid="deck-gantt-title"] .deck-table-title-button')?.textContent === title)
const markOf = (title) => within(rowOf(title)).getByTestId('deck-gantt-title').querySelector('.deck-table-mark').textContent
const barOf = (title) => within(rowOf(title)).getByTestId('deck-gantt-bar')

beforeEach(() => {
  respondWith()
  api.fetchOutlook.mockResolvedValue(OUTLOOK_RESPONSE)
})

afterEach(() => {
  cleanup()
  act(() => { resetBoard(); resetDeck(); resetSeats(); resetDisplay(); setSessions([]) })
  vi.resetAllMocks()
})

// The choices of the face: the tasks in the hand's order, no heading, and the rows a tab put forward shown (the table's own first form but for those two).
const viewOf = (extra = {}) => readTableView({ tableSort: [{ column: 'hand', direction: 'asc' }], showProvisional: true, ...extra })

async function show(extra = {}) {
  render(<GanttView view={viewOf(extra)} />)
  await screen.findByTestId('deck-gantt-chart')
}

describe('the lines', () => {
  const kinds = () => screen.getAllByTestId('deck-gantt-row').map((node) => node.getAttribute('data-kind'))
  const titlesOf = () => screen.getAllByTestId('deck-gantt-title').map((node) => node.textContent)
  const wordsOf = () => screen.getAllByTestId('deck-gantt-title').map((node) => node.querySelector('.deck-table-title-button').textContent)

  it('are the rows of the kind the face lists, in the table\'s order, a request under its task, each with its title in the column at the left', async () => {
    await show()
    expect(kinds()).toEqual(['task', 'subtask', 'task', 'task', 'task', 'task'])
    expect(titlesOf()).toEqual([`${ROW_MARK.doing}TaskWrite`, `${ROW_MARK.todo}RequestSketch`, `${ROW_MARK.todo}TaskCheck`, `${ROW_MARK.waiting}TaskWait`, `${ROW_MARK.provisional}TaskMaybe`, `${ROW_MARK.todo}TaskDot`])
    for (const each of screen.getAllByTestId('deck-gantt-row')) expect(each.querySelector(':scope > [data-testid="deck-gantt-title"]')).not.toBeNull()
  })

  it('are the PJs, the themes or the milestones of the book when the face says so, with the same title parts', async () => {
    await show({ rowKind: 'project' })
    expect(wordsOf()).toEqual(['Core', 'Empty'])
    cleanup()
    await show({ rowKind: 'theme' })
    expect(wordsOf()).toEqual(['Ship'])
  })

  it('names the whole title in the title attribute of its row, whatever the title column cuts', async () => {
    await show()
    expect(within(rowOf('Write')).getByTestId('deck-gantt-title').getAttribute('title')).toContain('Write')
  })

  it('leave out the requests when the face makes them no rows', async () => {
    await show({ showRequests: false })
    expect(kinds()).toEqual(['task', 'task', 'task', 'task', 'task'])
  })

  it('follow the order the face stacks', async () => {
    await show({ tableSort: [{ column: 'name', direction: 'desc' }] })
    expect(wordsOf()).toEqual(['Write', 'Sketch', 'Wait', 'Maybe', 'Dot', 'Check'])
  })

  it('says nothing is drawn when the view leaves no row', async () => {
    respondWith([row(1, 'task', null, 1, 'Done one', { state: 'done', due: '2026-12-14' })], [])
    render(<GanttView view={viewOf()} />)
    expect(await screen.findByTestId('deck-gantt-none-shown')).toBeTruthy()
  })
})

describe('the headings', () => {
  const headingTitles = () => screen.getAllByTestId('deck-gantt-heading').map((node) => node.querySelector('.deck-table-group-title').textContent)

  it('stand where the face stacks them, in the title column, each with how many rows it holds and a thin bar that sums up the rows under it', async () => {
    await show({ tableGroup: ['project'] })
    expect(headingTitles()).toEqual(['PJCore'])
    const heading = screen.getByTestId('deck-gantt-heading')
    expect(heading.querySelector(':scope > [data-testid="deck-gantt-title"], :scope > .deck-gantt-title')).not.toBeNull()
    expect(heading.querySelector('.deck-table-group-count').textContent).toBe('5')
    const bar = within(heading).getByTestId('deck-gantt-bar')
    expect(bar.getAttribute('data-summary')).toBe('true')
    expect([bar.getAttribute('data-from'), bar.getAttribute('data-to')]).toEqual(['3', '17'])
  })

  it('are one row high as a row is, and the rows under them keep their order', async () => {
    await show({ tableGroup: ['project'] })
    expect(screen.getAllByTestId('deck-gantt-body')).toHaveLength(1)
    const body = screen.getByTestId('deck-gantt-body')
    expect([...body.querySelectorAll('.deck-gantt-row')].map((node) => node.getAttribute('data-testid'))).toEqual(['deck-gantt-heading', 'deck-gantt-row', 'deck-gantt-row', 'deck-gantt-row', 'deck-gantt-row', 'deck-gantt-row', 'deck-gantt-row'])
  })

  it('fold the rows under them with their fold and open them again, the bar of the heading staying', async () => {
    await show({ tableGroup: ['project'] })
    fireEvent.click(screen.getByTestId('deck-table-fold'))
    expect(screen.queryAllByTestId('deck-gantt-row')).toHaveLength(0)
    expect(within(screen.getByTestId('deck-gantt-heading')).getByTestId('deck-gantt-bar')).toBeTruthy()
    fireEvent.click(screen.getByTestId('deck-table-fold'))
    expect(screen.getAllByTestId('deck-gantt-row')).toHaveLength(6)
  })

  it('cut the tasks of a PJ under a heading for each label when the face asks for it, as the table does', async () => {
    respondWith(ITEMS.map((item) => (item.id === 3 ? { ...item, labels: ['backend'] } : item)))
    await show({ tableGroup: ['project'], labelSplit: true })
    expect(headingTitles()).toEqual(['PJCore', '#backend', 'No label'])
  })

  it('draws a task under two labels whole under each, with its bar and a mark of its places, and no line that jumps', async () => {
    const warn = vi.spyOn(console, 'error').mockImplementation(() => {})
    respondWith(ITEMS.map((item) => (item.id === 3 ? { ...item, labels: ['backend', 'screens'] } : item)))
    await show({ tableGroup: ['project'], labelSplit: true })
    expect(headingTitles()).toEqual(['PJCore', '#backend', '#screens', 'No label'])
    const places = screen.getAllByTestId('deck-gantt-row').filter((node) => node.dataset.rowId === '3')
    expect(places).toHaveLength(2)
    for (const place of places) {
      expect(within(place).getByTestId('deck-places-mark').textContent).toBe('×2')
      expect(within(place).getByTestId('deck-gantt-bar')).toBeTruthy()
    }
    expect(screen.queryByTestId('deck-gantt-folded')).toBeNull()
    // two lines of one row must not share a key
    expect(warn.mock.calls.filter((call) => String(call[0]).includes('same key'))).toEqual([])
    warn.mockRestore()
  })

  it('lower a line of dependence by the headings above the row it ends in', async () => {
    respondWith(ITEMS, LINKS)
    await show({ tableGroup: ['project'] })
    const rowHeight = parseFloat(screen.getByTestId('deck-gantt-chart').style.getPropertyValue('--gantt-row'))
    const points = screen.getByTestId('deck-gantt-link-line').getAttribute('points').split(' ').map((point) => point.split(',').map(Number))
    // the heading (0), `Write` (1), `Sketch` (2), `Check` (3)
    expect(points[0][1]).toBe(1 * rowHeight + rowHeight / 2)
    expect(points[points.length - 1][1]).toBe(3 * rowHeight + rowHeight / 2)
  })
})

describe('the tree', () => {
  const TREE = { tableGroup: ['theme', 'project'] }
  const guide = (title, at) => within(rowOf(title)).getByTestId('deck-gantt-title').style.getPropertyValue(`--guide-${at}`)
  const headingOf = (title) => screen.getAllByTestId('deck-gantt-heading').find((node) => node.querySelector('.deck-table-title-button')?.textContent === title)

  it('has a heading for each theme and PJ, each folded by its head, and the rows under them one step further in for each level', async () => {
    await show(TREE)
    expect(screen.getAllByTestId('deck-gantt-heading').map((node) => node.querySelector('.deck-table-group-title').textContent)).toEqual(['ThemeShip', 'PJCore'])
    const depthOf = (node) => node.querySelector('.deck-gantt-title').style.getPropertyValue('--gantt-depth')
    expect([depthOf(headingOf('Ship')), depthOf(headingOf('Core')), depthOf(rowOf('Write')), depthOf(rowOf('Sketch'))]).toEqual(['0', '1', '2', '3'])
  })

  it('draws the line of each level at the left of everything under it, in that level\'s colour: a theme\'s yellow and a PJ\'s blue run down through the rows, the row\'s own line last', async () => {
    await show(TREE)
    expect([guide('Write', 0), guide('Write', 1), guide('Write', 2)]).toEqual(['var(--deck-level-goal)', 'var(--deck-level-project)', 'var(--deck-level-task)'])
    expect([guide('Sketch', 0), guide('Sketch', 1), guide('Sketch', 2), guide('Sketch', 3)]).toEqual(['var(--deck-level-goal)', 'var(--deck-level-project)', 'var(--deck-level-task)', 'var(--deck-level-subtask)'])
    const ship = headingOf('Ship').querySelector('.deck-gantt-title').style
    expect(ship.getPropertyValue('--guide-0')).toBe('var(--deck-level-goal)')
    expect(ship.getPropertyValue('--guide-1')).toBe('')
  })

  it('sums up a theme in its yellow and a PJ in its blue, a thin bar with a cap at each end', async () => {
    await show(TREE)
    const bar = (title) => within(headingOf(title)).getByTestId('deck-gantt-bar')
    expect(bar('Ship').className).toContain('deck-gantt-level-goal')
    expect(bar('Ship').className).toContain('deck-gantt-bar-sum')
    expect(bar('Core').className).toContain('deck-gantt-level-project')
    expect([bar('Core').getAttribute('data-from'), bar('Core').getAttribute('data-to')]).toEqual(['3', '17'])
  })

  it('stands each theme and what is under it in a box of its own', async () => {
    respondWith([...ITEMS, row(20, 'goal', null, 2, 'Rest'), row(21, 'project', 20, 1, 'Calm'), row(22, 'task', 21, 1, 'Breathe', { start_planned: '2026-12-10', due: '2026-12-12' })], LINKS)
    await show(TREE)
    const boxes = screen.getAllByTestId('deck-gantt-box')
    expect(boxes.map((box) => box.querySelector('.deck-table-title-button').textContent)).toEqual(['Ship', 'Rest'])
    expect(boxes[0].contains(rowOf('Write'))).toBe(true)
    expect(boxes[1].contains(rowOf('Breathe'))).toBe(true)
  })

  it('folds at first by the "open at first" choices of the face, a press on a head going before them', async () => {
    act(() => chooseOpen('project', false))
    await show(TREE)
    expect(screen.getAllByTestId('deck-gantt-heading')).toHaveLength(2)
    expect(screen.queryAllByTestId('deck-gantt-row')).toHaveLength(0)
    fireEvent.click(within(headingOf('Core')).getByTestId('deck-table-fold'))
    expect(screen.getAllByTestId('deck-gantt-row')).toHaveLength(6)
    cleanup()
    act(() => { chooseOpen('project', true); chooseOpen('goal', false) })
    await show(TREE)
    expect(screen.getAllByTestId('deck-gantt-heading')).toHaveLength(1)
    fireEvent.click(within(headingOf('Ship')).getByTestId('deck-table-fold'))
    expect(screen.getAllByTestId('deck-gantt-row')).toHaveLength(6)
    fireEvent.click(within(headingOf('Ship')).getByTestId('deck-table-fold'))
    expect(screen.queryAllByTestId('deck-gantt-row')).toHaveLength(0)
  })
})

describe('the requests of a task', () => {
  const NO_ROWS = { showRequests: false }

  it('stand under their task as rows when the face makes requests rows, with no folded line', async () => {
    await show()
    expect(screen.queryByTestId('deck-gantt-requests')).toBeNull()
    expect(rowOf('Sketch').getAttribute('data-kind')).toBe('subtask')
  })

  it('are one folded line, "Requests ▸ N", when the face makes them no rows, which opens them when it is pressed', async () => {
    await show(NO_ROWS)
    const line = screen.getByTestId('deck-gantt-requests')
    expect(within(line).getByTestId('deck-gantt-count').textContent).toBe('Requests: 1')
    expect(within(line).getByTestId('deck-gantt-fold').getAttribute('aria-expanded')).toBe('false')
    expect(screen.queryByText('Sketch')).toBeNull()
    fireEvent.click(within(line).getByTestId('deck-gantt-fold'))
    expect(rowOf('Sketch').getAttribute('data-kind')).toBe('subtask')
    expect(within(screen.getByTestId('deck-gantt-requests')).getByTestId('deck-gantt-fold').getAttribute('aria-expanded')).toBe('true')
  })

  it('says how many wait for the operator on that line, and open at first when the tasks are ticked in the face', async () => {
    await show(NO_ROWS)
    expect(within(screen.getByTestId('deck-gantt-requests')).getByTestId('deck-gantt-your-turn').textContent).toContain('1')
    cleanup()
    act(() => chooseOpen('task', true))
    await show(NO_ROWS)
    expect(rowOf('Sketch')).toBeTruthy()
  })
})

describe('the milestones', () => {
  const MILESTONE_ITEMS = [row(30, 'milestone', null, 5, 'Release day', { due: '2026-12-24' }), ...ITEMS]
  const MILESTONE_LINKS = [...LINKS, { id: 5, kind: 'milestone', item_id: 2, other_id: 30, external_db: null }]

  it('stand first, as rows of their own, with a dot on their day in their colour, the tag "Due 12/24" and the PJs tied to them', async () => {
    respondWith(MILESTONE_ITEMS, MILESTONE_LINKS)
    await show({ tableGroup: ['theme', 'project'] })
    const first = screen.getAllByTestId('deck-gantt-row')[0]
    expect(first.getAttribute('data-kind')).toBe('milestone')
    expect(within(first).getByTestId('deck-gantt-bar').className).toContain('deck-gantt-level-milestone')
    expect(within(first).getByTestId('deck-gantt-tag').textContent).toBe('Due 12/24')
    expect(within(first).getByTestId('deck-gantt-milestone-projects').textContent).toBe('Core')
    expect(screen.getAllByTestId('deck-gantt-box')[0].contains(first)).toBe(true)
  })

  it('give a PJ no tag of the milestone it works toward: the headings and the bars tell where it is heading', async () => {
    respondWith(MILESTONE_ITEMS, MILESTONE_LINKS)
    await show({ tableGroup: ['theme', 'project'] })
    const heading = screen.getAllByTestId('deck-gantt-heading').find((node) => node.querySelector('.deck-table-title-button')?.textContent === 'Core')
    expect(heading).toBeTruthy()
    expect(within(heading).queryByTestId('deck-gantt-milestone-tag')).toBeNull()
    cleanup()
    await show({ rowKind: 'project' })
    expect(within(rowOf('Core')).queryByTestId('deck-gantt-milestone-tag')).toBeNull()
  })

  it('are not drawn twice where the face lists the milestones itself', async () => {
    respondWith(MILESTONE_ITEMS, MILESTONE_LINKS)
    await show({ rowKind: 'milestone' })
    expect(screen.getAllByTestId('deck-gantt-row')).toHaveLength(1)
  })
})

describe('the bars', () => {
  it('sum up what stands under a theme or a PJ: from the earliest start to the latest end, thin, and none for a PJ with no day under it', async () => {
    await show({ rowKind: 'project' })
    const project = barOf('Core')
    expect(project.getAttribute('data-summary')).toBe('true')
    expect(project.getAttribute('data-from')).toBe('3')
    expect(project.getAttribute('data-to')).toBe('17')
    expect(within(rowOf('Empty')).queryByTestId('deck-gantt-bar')).toBeNull()
    cleanup()
    await show({ rowKind: 'theme' })
    expect(barOf('Ship').getAttribute('data-to')).toBe('17')
  })

  it('is the days of a task, placed by its first and last day', async () => {
    await show()
    const bar = barOf('Write')
    expect(bar.getAttribute('data-from')).toBe('3')
    expect(bar.getAttribute('data-to')).toBe('9')
    expect(bar.style.getPropertyValue('--span')).toBe('7')
  })

  it('is always filled, from its start to its due day, in the colour of its level alone whatever the state', async () => {
    await show()
    for (const title of ['Write', 'Check', 'Wait', 'Maybe']) {
      expect(barOf(title).className).toBe('deck-gantt-bar deck-gantt-level-task')
    }
    expect(barOf('Dot').className).toContain('deck-gantt-bar-point')
    cleanup()
    await show({ rowKind: 'project' })
    expect(barOf('Core').className).toContain('deck-gantt-level-project')
    cleanup()
    await show({ rowKind: 'theme' })
    expect(barOf('Ship').className).toContain('deck-gantt-level-goal')
  })

  it('has the table\'s mark of the state at the head of the title: ◐ doing, ⏸ waiting, ✓ done, ◇ provisional', async () => {
    await show()
    expect(markOf('Write')).toBe(ROW_MARK.doing)
    expect(markOf('Wait')).toBe(ROW_MARK.waiting)
    expect(markOf('Maybe')).toBe(ROW_MARK.provisional)
    expect(markOf('Check')).toBe(ROW_MARK.todo)
  })

  it('has a red ring only when the row is open and past its day', async () => {
    respondWith([row(1, 'task', null, 1, 'Late', { marks: ['overdue'], due: '2026-12-06', start_planned: '2026-12-06' }), row(2, 'task', null, 2, 'Fine', { due: '2026-12-20' })], [])
    await show()
    expect(barOf('Late').className).toContain('deck-gantt-bar-late')
    expect(barOf('Fine').className).not.toContain('deck-gantt-bar-late')
  })

  it('has a flag line on the deadline\'s day, on a task and on a theme, and none where there is no deadline', async () => {
    await show()
    expect(within(rowOf('Write')).getByTestId('deck-gantt-deadline').getAttribute('data-at')).toBe('9')
    expect(within(rowOf('Check')).queryByTestId('deck-gantt-deadline')).toBeNull()
    cleanup()
    await show({ rowKind: 'theme' })
    expect(within(rowOf('Ship')).getByTestId('deck-gantt-deadline').getAttribute('data-at')).toBe('26')
  })

  it('is cut at the edge with an arrow when it runs past the days, and is an arrow alone when it lies wholly outside', async () => {
    respondWith([
      row(1, 'task', null, 1, 'runs on', { start_actual: '2026-12-10', due: '2027-09-01' }),
      row(2, 'task', null, 2, 'came before', { start_actual: '2026-11-01', due: '2026-11-20' }),
      row(3, 'task', null, 3, 'from before', { start_actual: '2026-11-01', due: '2026-12-08' }),
    ], [])
    await show()
    expect(barOf('runs on').className).toContain('deck-gantt-bar-cut-after')
    expect(barOf('runs on').getAttribute('data-to')).toBe('90')
    expect(barOf('from before').className).toContain('deck-gantt-bar-cut-before')
    expect(within(rowOf('came before')).getByTestId('deck-gantt-edge').getAttribute('data-edge')).toBe('before')
    expect(within(rowOf('came before')).queryByTestId('deck-gantt-bar')).toBeNull()
  })

  it('puts ◀ before a bar that crosses the left edge and ▶ after one that crosses the right edge, and no arrow by a bar that lies inside', async () => {
    respondWith([
      row(1, 'task', null, 1, 'runs on', { start_actual: '2026-12-10', due: '2027-09-01' }),
      row(2, 'task', null, 2, 'from before', { start_actual: '2026-11-01', due: '2026-12-08' }),
      row(3, 'task', null, 3, 'both ways', { start_actual: '2026-11-01', due: '2027-09-01' }),
      row(4, 'task', null, 4, 'inside', { start_actual: '2026-12-10', due: '2026-12-12' }),
    ], [])
    await show()
    const cuts = (title) => within(rowOf(title)).queryAllByTestId('deck-gantt-cut').map((arrow) => [arrow.getAttribute('data-cut'), arrow.textContent])
    expect(cuts('runs on')).toEqual([['after', '▶']])
    expect(cuts('from before')).toEqual([['before', '◀']])
    expect(cuts('both ways')).toEqual([['before', '◀'], ['after', '▶']])
    expect(cuts('inside')).toEqual([])
  })
})

describe('a row that has one end only, one day or none', () => {
  const tagOf = (title) => within(rowOf(title)).queryByTestId('deck-gantt-tag')
  beforeEach(() => {
    respondWith([
      row(1, 'task', null, 1, 'both', { start_planned: '2026-12-08', due: '2026-12-14' }),
      row(2, 'task', null, 2, 'due only', { due: '2026-12-20' }),
      row(3, 'task', null, 3, 'late', { due: '2026-12-10', marks: ['due_passed'] }),
      row(4, 'task', null, 4, 'start only', { start_planned: '2026-12-08' }),
      row(5, 'task', null, 5, 'start ahead', { start_planned: '2026-12-20' }),
      row(6, 'task', null, 6, 'one day', { start_planned: '2026-12-18', due: '2026-12-18' }),
      row(7, 'task', null, 7, 'no days'),
      row(8, 'task', null, 8, 'far right', { due: '2027-02-10' }),
      row(9, 'task', null, 9, 'put away', { state: 'someday' }),
    ], [])
  })

  it('draws a dot on the due day of a row with no start, with the due day beside it and no bar from the day it was made', async () => {
    await show()
    const dot = barOf('due only')
    expect(dot.getAttribute('data-shape')).toBe('due')
    expect([dot.getAttribute('data-from'), dot.getAttribute('data-to')]).toEqual(['15', '15'])
    expect(dot.className).toContain('deck-gantt-bar-due')
    expect(tagOf('due only').getAttribute('data-tag')).toBe('due')
    expect(tagOf('due only').textContent).toContain('12/20')
    expect(tagOf('due only').className).toContain('deck-gantt-tag-after')
  })

  it('gives a late dot the red ring a late bar has', async () => {
    await show()
    expect(barOf('late').className).toContain('deck-gantt-bar-late')
  })

  it('draws an open bar from the start to today for a row with no due day, with its start and the want of a due day beside it', async () => {
    await show()
    const open = barOf('start only')
    expect(open.getAttribute('data-shape')).toBe('open')
    expect([open.getAttribute('data-from'), open.getAttribute('data-to')]).toEqual(['3', '7'])
    expect(tagOf('start only').getAttribute('data-tag')).toBe('open')
    expect(tagOf('start only').textContent).toContain('12/8')
  })

  it('draws an open bar of the least width on the start day when it is after today', async () => {
    await show()
    expect([barOf('start ahead').getAttribute('data-from'), barOf('start ahead').getAttribute('data-to')]).toEqual(['15', '18'])
  })

  it('draws no bar for a row with no day, and a tag at the head of the days that says so', async () => {
    await show()
    expect(within(rowOf('no days')).queryByTestId('deck-gantt-bar')).toBeNull()
    expect(within(rowOf('no days')).queryByTestId('deck-gantt-edge')).toBeNull()
    expect(tagOf('no days').getAttribute('data-tag')).toBe('none')
    expect(tagOf('no days').className).toContain('deck-gantt-tag-none')
  })

  it('draws a row put away with neither a bar nor a tag, and a bar of two days with no tag', async () => {
    await show()
    expect(within(rowOf('put away')).queryByTestId('deck-gantt-bar')).toBeNull()
    expect(tagOf('put away')).toBeNull()
    expect(tagOf('both')).toBeNull()
  })

  it('draws a dot for a row of one day, with its day beside it', async () => {
    await show()
    expect(barOf('one day').className).toContain('deck-gantt-bar-point')
    expect(tagOf('one day').getAttribute('data-tag')).toBe('day')
  })

  it('puts the tag of a shape in the right half of the days to its left', async () => {
    await show()
    expect(tagOf('far right').className).toContain('deck-gantt-tag-before')
  })

  it('says the days of a row of one end in its tag and its title attribute, and "no days" for a row with none', async () => {
    await show()
    expect(tagOf('start only').textContent).toContain('12/8')
    expect(within(rowOf('start only')).getByTestId('deck-gantt-title').getAttribute('title')).toContain('12/8')
    expect(within(rowOf('no days')).getByTestId('deck-gantt-title').getAttribute('title')).toContain('No days')
  })

  it('puts a tag on no row that lies wholly outside the days, where an arrow stands for it', async () => {
    respondWith([row(1, 'task', null, 1, 'came before', { due: '2026-11-20' })], [])
    await show()
    expect(within(rowOf('came before')).getByTestId('deck-gantt-edge').getAttribute('data-edge')).toBe('before')
    expect(tagOf('came before')).toBeNull()
  })
})

describe('the width', () => {
  const days = () => screen.getAllByTestId('deck-gantt-day')
  const labels = () => days().map((day) => day.textContent).filter(Boolean)

  it('opens on three months, with a date over each Monday and a line at today', async () => {
    await show()
    expect(screen.getByTestId('deck-gantt-width-quarter').getAttribute('aria-pressed')).toBe('true')
    expect(days()).toHaveLength(91)
    expect(days()[0].getAttribute('data-day')).toBe('2026-12-05')
    expect(labels().slice(0, 3)).toEqual(['12/7', '12/14', '12/21'])
    expect(screen.getByTestId('deck-gantt-chart').style.getPropertyValue('--gantt-today')).toBe('7')
    expect(days().filter((day) => day.getAttribute('data-today'))).toHaveLength(1)
  })

  it('gives the day that carries a date the columns up to the next date, so a date is written inside its own room', async () => {
    await show()
    // the first day (a Saturday) carries no date; Monday 12/7 is the third day and its date runs to the next Monday
    expect(days().slice(0, 4).map((day) => day.style.gridColumn)).toEqual(['1', '2', '3 / 10', '4'])
    expect(days().at(-1).style.gridColumn).toBe('91')
  })

  it.each([
    ['week', 7, 1],
    ['month', 31, 3],
    ['quarter', 91, 7],
    ['half', 182, 14],
    ['year', 365, 28],
  ])('of a %s holds %i days and puts today at the place %i', async (width, count, todayAt) => {
    await show()
    fireEvent.click(screen.getByTestId(`deck-gantt-width-${width}`))
    expect(screen.getByTestId('deck-gantt-chart').getAttribute('data-width')).toBe(width)
    expect(days()).toHaveLength(count)
    expect(screen.getByTestId('deck-gantt-chart').style.getPropertyValue('--gantt-today')).toBe(String(todayAt))
    expect(days()[todayAt].getAttribute('data-today')).toBe('true')
  })

  it('has a date over every day for a week, over each Monday for a month and three months, and over each month for half a year and a year', async () => {
    await show()
    fireEvent.click(screen.getByTestId('deck-gantt-width-week'))
    expect(labels()).toHaveLength(7)
    fireEvent.click(screen.getByTestId('deck-gantt-width-month'))
    expect(labels()).toEqual(['12/14', '12/21', '12/28', "'27 1/4"])
    fireEvent.click(screen.getByTestId('deck-gantt-width-half'))
    expect(labels().slice(0, 3)).toEqual(['Month 12', 'Month 1', 'Month 2'])
  })

  it('moves the bars with the width: the same task is placed by the days of the width', async () => {
    await show()
    fireEvent.click(screen.getByTestId('deck-gantt-width-week'))
    expect(barOf('Write').getAttribute('data-from')).toBe('0')
    fireEvent.click(screen.getByTestId('deck-gantt-width-year'))
    expect(barOf('Write').getAttribute('data-from')).toBe('24')
  })

  it('stands in a row at the right, above the chart, with the zoom and the full screen beside it and no heading of its own (the bar of the seat names the view)', async () => {
    await show()
    const head = screen.getByTestId('deck-gantt-head')
    expect([...head.children]).toEqual([head.querySelector('.deck-gantt-controls')])
    expect([...head.querySelector('.deck-gantt-controls').children]).toEqual([screen.getByTestId('deck-gantt-width'), screen.getByTestId('deck-zoom'), screen.getByTestId('deck-gantt-full-toggle')])
    expect(head.nextElementSibling).toBe(screen.getByTestId('deck-gantt-scroll'))
  })

  it('fills the width that is chosen as the choice of the views is filled, and moves the fill with the choice', async () => {
    const css = readFileSync(resolve(import.meta.dirname, '../../../src/features/deck/Deck.css'), 'utf-8')
    expect(css).toContain('.deck-task-view[aria-pressed="true"] { background: var(--accent)')
    await show()
    const button = (name) => screen.getByTestId(`deck-gantt-width-${name}`)
    expect(button('quarter').className).toContain('deck-task-view')
    expect(button('quarter').getAttribute('aria-pressed')).toBe('true')
    fireEvent.click(button('week'))
    expect(button('week').getAttribute('aria-pressed')).toBe('true')
    expect(button('quarter').getAttribute('aria-pressed')).toBe('false')
    expect(screen.getByTestId('deck-gantt-width').className).toContain('deck-task-views')
  })
})

describe('the title of a row', () => {
  const pick = (title) => fireEvent.click(within(rowOf(title)).getByTestId('deck-table-open'))

  it('goes where the row lives when it is pressed: a theme, a PJ and a task alike are handed to `openRowTarget` with their row', async () => {
    await show({ rowKind: 'theme' })
    pick('Ship')
    expect(target.openRowTarget).toHaveBeenLastCalledWith(expect.objectContaining({ id: 1, level: 'goal' }))
    cleanup()
    await show({ rowKind: 'project' })
    pick('Core')
    expect(target.openRowTarget).toHaveBeenLastCalledWith(expect.objectContaining({ id: 2, level: 'project' }))
    cleanup()
    await show()
    pick('Write')
    expect(target.openRowTarget).toHaveBeenLastCalledWith(expect.objectContaining({ id: 3, level: 'task' }))
    expect(target.openRowTarget).toHaveBeenCalledTimes(3)
  })

  it('writes nothing over the chart when it is pressed, there is no face for a chosen row', async () => {
    await show()
    pick('Write')
    expect(screen.queryByTestId('deck-gantt-picked')).toBeNull()
    expect(document.querySelector('.deck-gantt-picked')).toBeNull()
  })

  it('says in a line over the chart that the gantt only looks and where a press goes', async () => {
    await show()
    expect(screen.getByTestId('deck-gantt-note').textContent).toContain('Look only')
  })
})

describe('the lines of dependence', () => {
  const linkOf = (at = 0) => screen.getAllByTestId('deck-gantt-link')[at]

  it('run from the end of the row that comes first to the start of the row that waits, grey and solid with a large arrowhead', async () => {
    respondWith(ITEMS, [...LINKS, { id: 2, kind: 'depends', item_id: 6, other_id: 3, external_db: null }])
    await show()
    expect(screen.getAllByTestId('deck-gantt-link')).toHaveLength(2)
    expect(linkOf(0).getAttribute('data-broken')).toBeNull()
    expect(linkOf(0).querySelector('polyline')).toBeTruthy()
    expect(linkOf(0).querySelector('polygon').getAttribute('points').split(' ')).toHaveLength(3)
    expect(within(linkOf(0)).queryByTestId('deck-gantt-link-badge')).toBeNull()
  })

  it('are drawn over the days: the line starts at the right edge of the first bar (days from the left x the least width of a day)', async () => {
    await show()
    // `Write` ends on day 9 (the first 10 days end at 80 px with a day of 8 px); the first point of the line is that edge, in the middle of `Write`'s row
    const [first] = linkOf().querySelector('polyline').getAttribute('points').split(' ')
    const rowAt = screen.getAllByTestId('deck-gantt-row').indexOf(rowOf('Write'))
    expect(first).toBe(`80,${rowAt * 28 + 14}`)
  })

  it('are a thick bright dashed line with a "!" badge where the row that waits starts before the first is done, and are not red', async () => {
    respondWith(ITEMS.map((item) => (item.id === 5 ? { ...item, start_planned: '2026-12-12' } : item)))
    await show()
    expect(linkOf().getAttribute('data-broken')).toBe('true')
    expect(linkOf().getAttribute('class')).toContain('deck-gantt-link-broken')
    expect(within(linkOf()).getByTestId('deck-gantt-link-badge').textContent).toBe('!')
  })

  it('are none when no row depends on another, the layer for them standing all the same', async () => {
    respondWith(ITEMS, [])
    await show()
    expect(screen.getByTestId('deck-gantt-links').querySelector('svg')).toBeNull()
    expect(screen.queryByTestId('deck-gantt-link')).toBeNull()
  })

  it('are drawn at the width of the screen when the first one comes after the chart stood with none (a heading opened again)', async () => {
    // A line from `Sketch` to `Check`, hidden while the heading above both is folded; the layer measures 1820 px, a day of 20 px, not the 8 px of the least width.
    const measured = vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function measure() {
      return this.getAttribute?.('data-testid') === 'deck-gantt-links' ? { width: 1820, height: 300, left: 0, top: 0, right: 1820, bottom: 300 } : { width: 0, height: 0, left: 0, top: 0, right: 0, bottom: 0 }
    })
    vi.stubGlobal('ResizeObserver', class { constructor(callback) { this.callback = callback } observe() { this.callback() } disconnect() {} })
    respondWith(ITEMS, [{ id: 3, kind: 'depends', item_id: 5, other_id: 4, external_db: null }])
    await show({ tableGroup: ['project'] })
    fireEvent.click(screen.getByTestId('deck-table-fold'))
    expect(screen.queryByTestId('deck-gantt-link')).toBeNull()
    fireEvent.click(screen.getByTestId('deck-table-fold'))
    // `Sketch` ends on day 10 of the quarter (12-10 = place 5), so its end is at (5 + 1) x 20 px, in the middle of its row
    const [first] = screen.getByTestId('deck-gantt-link-line').getAttribute('points').split(' ')
    const rowAt = [...screen.getByTestId('deck-gantt-body').querySelectorAll('.deck-gantt-row')].indexOf(rowOf('Sketch'))
    expect(first).toBe(`120,${rowAt * 28 + 14}`)
    measured.mockRestore()
    vi.unstubAllGlobals()
  })
})

describe('the bar of the task seat', () => {
  it('narrows the rows to the chosen tier and the tiers below it until "all" is chosen', async () => {
    respondWith([
      row(1, 'goal', null, 1, 'G'), row(2, 'project', 1, 1, 'P'),
      row(3, 'task', 2, 1, 'mine', { assignee: 'agent_a:tiers/AP/tiers/Deck', due: '2026-12-14' }),
      row(4, 'task', 2, 2, 'other', { assignee: 'agent_a:tiers/AP/tiers/Client', due: '2026-12-14' }),
    ], [])
    act(() => chooseSplit({ tier: 'below:agent_a:tiers/AP/tiers/Deck' }))
    await show()
    expect(screen.getAllByTestId('deck-gantt-row').map((node) => node.getAttribute('data-kind'))).toEqual(['task'])
    act(() => chooseSplit({ tier: 'all' }))
    expect(screen.getAllByTestId('deck-gantt-row')).toHaveLength(2)
  })

  it('leaves out done and cancelled rows until the seat asks for them, then draws a cancelled bar pale and a done one with its mark', async () => {
    respondWith([
      row(1, 'task', null, 1, 'open', { due: '2026-12-14' }),
      row(2, 'task', null, 2, 'finished', { state: 'done', due: '2026-12-14' }),
      row(3, 'task', null, 3, 'put away', { state: 'cancelled', start_actual: '2026-12-10', due: '2026-12-20' }),
      row(4, 'task', null, 4, 'done long ago', { state: 'done', start_actual: '2026-11-01', due: '2026-11-20' }),
    ], [])
    const { rerender } = render(<GanttView view={viewOf()} />)
    await screen.findByTestId('deck-gantt-chart')
    expect(screen.queryByText('finished')).toBeNull()
    rerender(<GanttView view={viewOf({ closedMode: 'flow', showCancelled: true })} />)
    expect(barOf('finished').className).toBe('deck-gantt-bar deck-gantt-level-task deck-gantt-bar-due')
    expect(markOf('finished')).toBe(ROW_MARK.done)
    expect(barOf('put away').className).toContain('deck-gantt-bar-cancelled')
    expect(markOf('put away')).toBe(ROW_MARK.cancelled)
    expect(within(rowOf('done long ago')).getByTestId('deck-gantt-edge').getAttribute('data-edge')).toBe('before')
  })
})

describe('the done rows and the cancelled rows, each asked for on its own', () => {
  const closedRows = () => respondWith([
    row(1, 'task', null, 1, 'open', { due: '2026-12-14' }),
    row(2, 'task', null, 2, 'finished', { state: 'done', due: '2026-12-14' }),
    row(3, 'task', null, 3, 'put away', { state: 'cancelled', start_actual: '2026-12-10', due: '2026-12-20' }),
    row(4, 'task', null, 4, 'done long ago', { state: 'done', start_actual: '2026-11-01', due: '2026-11-20' }),
  ], [])

  it('draws only the cancelled bar when only cancelled rows are asked for: no done row, none out of the range', async () => {
    closedRows()
    await show({ closedMode: 'hide', showCancelled: true })
    expect(barOf('put away').className).toContain('deck-gantt-bar-cancelled')
    expect(screen.queryByText('finished')).toBeNull()
    expect(screen.queryByText('done long ago')).toBeNull()
  })

  it('draws only the done rows, the one out of the range with its arrow, when only done rows are asked for: no cancelled bar', async () => {
    closedRows()
    await show({ closedMode: 'flow', showCancelled: false })
    expect(within(rowOf('done long ago')).getByTestId('deck-gantt-edge').getAttribute('data-edge')).toBe('before')
    expect(markOf('finished')).toBe(ROW_MARK.done)
    expect(screen.queryByText('put away')).toBeNull()
  })
})

describe('a narrow view (the list 680 px wide or less)', () => {
  const widthOfList = (px) => vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(px)
  afterEach(() => { vi.restoreAllMocks() })

  it('keeps the title column of every row, at the left and out of the days, as a wide view has it', async () => {
    for (const px of [900, 400]) {
      widthOfList(px)
      await show()
      for (const each of screen.getAllByTestId('deck-gantt-row')) {
        expect(each.querySelector(':scope > [data-testid="deck-gantt-title"]')).not.toBeNull()
        expect(each.querySelector('.deck-gantt-track [data-testid="deck-gantt-title"]')).toBeNull()
      }
      expect(screen.getByTestId('deck-gantt-chart').querySelector('.deck-gantt-axis > .deck-gantt-title')).not.toBeNull()
      cleanup()
      vi.restoreAllMocks()
    }
  })

  it('writes no title beside a bar and has no switch to bring a column back', async () => {
    widthOfList(400)
    await show()
    expect(screen.queryByTestId('deck-gantt-inline')).toBeNull()
    expect(screen.queryByTestId('deck-gantt-table-toggle')).toBeNull()
    expect(screen.getByTestId('deck-gantt-chart').getAttribute('data-titles')).toBeNull()
  })

  it('narrows the column by the container query and cuts a long title to an ellipsis, and nothing follows the days when they scroll', () => {
    const css = readFileSync(resolve(import.meta.dirname, '../../../src/features/deck/Gantt.css'), 'utf-8')
    expect(css).toMatch(/@container \(max-width: 680px\) \{\s*\.deck-gantt-chart \{ --gantt-title: max\(44px, calc\(192px/)
    expect(css).toMatch(/\.deck-gantt-title \.deck-table-title-button \{[^}]*text-overflow: ellipsis/)
    expect(css).not.toContain('position: sticky')
    expect(css).not.toContain('deck-gantt-inline')
  })

  it('puts a row of no day with its title in the column and the tag "No days" at the head of the days', async () => {
    respondWith([row(1, 'task', null, 1, 'Loose')], [])
    widthOfList(400)
    await show()
    expect(within(rowOf('Loose')).getByTestId('deck-gantt-title').textContent).toContain('Loose')
    expect(within(rowOf('Loose')).getByTestId('deck-gantt-tag').textContent).toBe('No days')
  })

  it('goes where the row lives from its title as it does in a wide view', async () => {
    widthOfList(400)
    await show()
    fireEvent.click(within(rowOf('Write')).getByTestId('deck-table-open'))
    expect(target.openRowTarget).toHaveBeenLastCalledWith(expect.objectContaining({ id: 3, level: 'task' }))
  })
})

describe('the full screen', () => {
  const pane = () => screen.getByTestId('deck-gantt')
  const kept = new Map()

  // The device's storage is this map: nothing of the full screen is written to it.
  beforeEach(() => {
    kept.clear()
    vi.stubGlobal('localStorage', { getItem: (key) => kept.get(key) ?? null, setItem: (key, value) => kept.set(key, String(value)), removeItem: (key) => kept.delete(key) })
  })
  afterEach(() => { vi.unstubAllGlobals() })

  it('is the ordinary screen at first, with the button "Full screen" at the end of the bar', async () => {
    await show()
    expect(pane().getAttribute('data-full')).toBeNull()
    expect(pane().classList.contains('deck-gantt-full')).toBe(false)
    const toggle = screen.getByTestId('deck-gantt-full-toggle')
    expect(toggle.getAttribute('aria-pressed')).toBe('false')
    expect(toggle.textContent).toBe('Full screen')
  })

  it('stands the chart alone over the screen when pressed, with the width and the zoom still in the bar, and returns when pressed again or by ×', async () => {
    await show()
    fireEvent.click(screen.getByTestId('deck-gantt-full-toggle'))
    expect(pane().getAttribute('data-full')).toBe('true')
    expect(pane().classList.contains('deck-gantt-full')).toBe(true)
    const toggle = screen.getByTestId('deck-gantt-full-toggle')
    expect(toggle.textContent).toBe('×')
    expect(toggle.getAttribute('aria-label')).toBe('Close full screen')
    expect(screen.getByTestId('deck-gantt-width')).toBeTruthy()
    expect(screen.getByTestId('deck-zoom')).toBeTruthy()
    fireEvent.click(toggle)
    expect(pane().getAttribute('data-full')).toBeNull()
    expect(screen.getByTestId('deck-gantt-full-toggle').textContent).toBe('Full screen')
  })

  it('ends with Escape before the Deck screen\'s own Escape sees it, and is not kept on the device', async () => {
    const outer = vi.fn()
    window.addEventListener('keydown', outer)
    await show()
    fireEvent.click(screen.getByTestId('deck-gantt-full-toggle'))
    fireEvent.keyDown(window, { key: 'Escape' })
    expect(pane().getAttribute('data-full')).toBeNull()
    expect(outer).not.toHaveBeenCalled()
    fireEvent.keyDown(window, { key: 'Escape' })
    expect(outer).toHaveBeenCalledTimes(1)
    window.removeEventListener('keydown', outer)
    fireEvent.click(screen.getByTestId('deck-gantt-full-toggle'))
    cleanup()
    await show()
    expect(pane().getAttribute('data-full')).toBeNull()
    expect([...kept.keys()].filter((key) => key.includes('full'))).toEqual([])
  })

  it('fits the chart into the frame it has, with no view over it', async () => {
    await show()
    fireEvent.click(screen.getByTestId('deck-gantt-full-toggle'))
    expect(() => fireEvent.click(screen.getByTestId('deck-zoom-fit'))).not.toThrow()
  })

  it('has the words of the button in Japanese and English', () => {
    const read = (name) => JSON.parse(readFileSync(resolve(import.meta.dirname, `../../../src/i18n/${name}.json`), 'utf8'))
    expect(read('ja')['deck.gantt_full']).toBe('全画面')
    expect(read('en')['deck.gantt_full']).toBe('Full screen')
    expect(read('ja')['deck.help_gantt_width_body']).toContain('全画面')
    expect(read('en')['deck.help_gantt_width_body']).toContain('Full screen')
  })
})
