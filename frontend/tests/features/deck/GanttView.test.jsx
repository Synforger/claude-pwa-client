// @vitest-environment jsdom
//
// The gantt: the rows as the list's tree (goals down to subtasks, the folds the list's), a thin summary bar for a goal and a project, a
// bar for a task whose form says its state, the width the operator picks, a line from a row to the rows that wait for it, a line for today,
// a flag line for a deadline, an arrow where a bar runs past the edge, and the same bar of tiers as the list. The gantt only looks: a press on a title
// goes where the row lives (`pressRow`), and each goal stands in a box of its own.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, act, within } from '@testing-library/react'

const api = vi.hoisted(() => ({ fetchItems: vi.fn(), fetchOutlook: vi.fn() }))
vi.mock('../../../src/features/deck/deckApi.js', async (importOriginal) => ({ ...(await importOriginal()), ...api }))
const press = vi.hoisted(() => ({ pressRow: vi.fn() }))
vi.mock('../../../src/features/deck/openSheetPress.js', () => press)

import GanttView from '../../../src/features/deck/GanttView.jsx'
import ListView from '../../../src/features/deck/ListView.jsx'
import { resetBoard } from '../../../src/features/deck/boardState.js'
import { resetDeck } from '../../../src/features/deck/deckState.js'
import { resetFolds } from '../../../src/features/deck/foldState.js'
import { chooseDisplay } from '../../../src/features/deck/displayState.js'
import { resetSeats } from '../../../src/features/deck/seatState.js'
import { chooseSplit } from '../../../src/features/deck/splitState.js'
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
const rowOf = (title) => screen.getAllByTestId('deck-gantt-row').find((node) => node.querySelector('[data-testid="deck-gantt-title"] .deck-gantt-title-text')?.textContent === title)
const barOf = (title) => within(rowOf(title)).getByTestId('deck-gantt-bar')

beforeEach(() => {
  // The provisional rows are left out unless the bar asks for them; most of what is tried here is about the rows with them in.
  act(() => chooseDisplay({ showProvisional: true }))
  respondWith()
  api.fetchOutlook.mockResolvedValue(OUTLOOK_RESPONSE)
})

afterEach(() => {
  cleanup()
  act(() => { resetBoard(); resetDeck(); resetFolds(); resetSeats(); setSessions([]) })
  vi.resetAllMocks()
})

async function show() {
  render(<GanttView />)
  await screen.findByTestId('deck-gantt-chart')
}

describe('the tree', () => {
  it('has a row for each goal, project and task in the order of the list, and one line for the subtasks of a task, folded', async () => {
    await show()
    expect(screen.getAllByTestId('deck-gantt-row').map((node) => node.getAttribute('data-kind'))).toEqual(['goal', 'project', 'task', 'subs', 'task', 'task', 'task', 'task', 'project'])
    expect(screen.getAllByTestId('deck-gantt-title').map((node) => node.textContent)).toEqual([
      '▾ThemeShip', '▾PJCore', 'Task▶Write', 'Request▸ Requests: 1Your turn 1', 'TaskCheck', 'Task\u23F8\uFE0EWait', 'Task仮Maybe', 'TaskDot', 'PJEmpty',
    ])
  })

  it('names the whole title in the title attribute of its row, whatever the title column cuts', async () => {
    await show()
    expect(within(rowOf('Write')).getByTestId('deck-gantt-title').getAttribute('title')).toContain('Write')
  })

  it('draws a line at the left for each level down to the row\'s own', async () => {
    await show()
    const guides = (title) => [...rowOf(title).querySelectorAll('.deck-gantt-guide')].map((node) => node.className.replace('deck-gantt-guide ', ''))
    expect(guides('Ship')).toEqual(['deck-gantt-guide-goal'])
    expect(guides('Write')).toEqual(['deck-gantt-guide-goal', 'deck-gantt-guide-project', 'deck-gantt-guide-task'])
  })

  it('puts the line of subtasks and the subtasks one level inside their task, with the grey-violet line, so no tag stands left of its task\'s', async () => {
    await show()
    const subsRow = screen.getAllByTestId('deck-gantt-row')[3]
    const guides = (node) => [...node.querySelectorAll('.deck-gantt-guide')].map((guide) => guide.className.replace('deck-gantt-guide ', ''))
    expect(guides(subsRow)).toEqual(['deck-gantt-guide-goal', 'deck-gantt-guide-project', 'deck-gantt-guide-task', 'deck-gantt-guide-subtask'])
    fireEvent.click(within(subsRow).getByTestId('deck-gantt-fold'))
    expect(guides(rowOf('Sketch'))).toEqual(guides(subsRow))
  })

  it('opens the subtasks under their line when it is pressed, and folds a project with its fold', async () => {
    await show()
    expect(screen.queryByText('Sketch')).toBeNull()
    fireEvent.click(within(screen.getAllByTestId('deck-gantt-row')[3]).getByTestId('deck-gantt-fold'))
    expect(rowOf('Sketch').getAttribute('data-kind')).toBe('subtask')
    fireEvent.click(within(rowOf('Core')).getByTestId('deck-gantt-fold'))
    expect(screen.getAllByTestId('deck-gantt-row').map((node) => node.getAttribute('data-kind'))).toEqual(['goal', 'project', 'project'])
  })

  it('shares the folds with the list: a fold pressed here stands in the list, and the other way', async () => {
    await show()
    fireEvent.click(within(rowOf('Core')).getByTestId('deck-gantt-fold'))
    cleanup()
    render(<ListView />)
    await screen.findAllByTestId('deck-list-row')
    expect(screen.getAllByTestId('deck-list-title').map((node) => node.textContent)).toEqual(['Ship', 'Core', 'Empty'])
    fireEvent.click(screen.getAllByTestId('deck-list-fold')[1])
    cleanup()
    await show()
    expect(screen.getAllByTestId('deck-gantt-row')).toHaveLength(9)
  })

  it('says nothing is drawn when the view leaves no row', async () => {
    respondWith([row(1, 'task', null, 1, 'Done one', { state: 'done', due: '2026-12-14' })], [])
    render(<GanttView />)
    expect(await screen.findByTestId('deck-gantt-none-shown')).toBeTruthy()
  })
})

describe('the bars', () => {
  it('sum up what stands under a goal or a project: from the earliest start to the latest end, thin, and none for a project with no day under it', async () => {
    await show()
    const project = barOf('Core')
    expect(project.getAttribute('data-summary')).toBe('true')
    expect(project.getAttribute('data-from')).toBe('3')
    expect(project.getAttribute('data-to')).toBe('17')
    expect(barOf('Ship').getAttribute('data-to')).toBe('17')
    expect(within(rowOf('Empty')).queryByTestId('deck-gantt-bar')).toBeNull()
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
    expect(barOf('Core').className).toContain('deck-gantt-level-project')
    expect(barOf('Ship').className).toContain('deck-gantt-level-goal')
  })

  it('has a mark of the state at the head of the title: ▶ doing, ⏸ waiting, ✓ done, and 仮 in a dashed box when provisional', async () => {
    await show()
    expect(within(rowOf('Write')).getByTestId('deck-gantt-state').textContent).toBe('▶')
    expect(within(rowOf('Wait')).getByTestId('deck-gantt-state').textContent).toBe('\u23F8\uFE0E')
    expect(within(rowOf('Maybe')).getByTestId('deck-gantt-state').textContent).toBe('仮')
    expect(within(rowOf('Maybe')).getByTestId('deck-gantt-state').getAttribute('data-state')).toBe('provisional')
    expect(within(rowOf('Check')).queryByTestId('deck-gantt-state')).toBeNull()
  })

  it('has a red ring only when the row is open and past its day', async () => {
    respondWith([row(1, 'task', null, 1, 'Late', { marks: ['overdue'], due: '2026-12-06', start_planned: '2026-12-06' }), row(2, 'task', null, 2, 'Fine', { due: '2026-12-20' })], [])
    await show()
    expect(barOf('Late').className).toContain('deck-gantt-bar-late')
    expect(barOf('Fine').className).not.toContain('deck-gantt-bar-late')
  })

  it('has a flag line on the deadline\'s day, on a task and on a goal, and none where there is no deadline', async () => {
    await show()
    expect(within(rowOf('Write')).getByTestId('deck-gantt-deadline').getAttribute('data-at')).toBe('9')
    expect(within(rowOf('Ship')).getByTestId('deck-gantt-deadline').getAttribute('data-at')).toBe('26')
    expect(within(rowOf('Check')).queryByTestId('deck-gantt-deadline')).toBeNull()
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

  it('draws a diamond on the due day of a row with no start, with the due day beside it and no bar from the day it was made', async () => {
    await show()
    const diamond = barOf('due only')
    expect(diamond.getAttribute('data-shape')).toBe('diamond')
    expect([diamond.getAttribute('data-from'), diamond.getAttribute('data-to')]).toEqual(['15', '15'])
    expect(diamond.className).toContain('deck-gantt-bar-diamond')
    expect(tagOf('due only').getAttribute('data-tag')).toBe('diamond')
    expect(tagOf('due only').textContent).toContain('12/20')
    expect(tagOf('due only').className).toContain('deck-gantt-tag-after')
  })

  it('gives a late diamond the red ring a late bar has', async () => {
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
  const pick = (title) => fireEvent.click(within(rowOf(title)).getByTestId('deck-gantt-pick'))

  it('goes where the row lives when it is pressed: a goal, a project and a task alike are handed to `pressRow` with their row', async () => {
    await show()
    pick('Ship')
    expect(press.pressRow).toHaveBeenLastCalledWith(expect.objectContaining({ id: 1, level: 'goal' }))
    pick('Core')
    expect(press.pressRow).toHaveBeenLastCalledWith(expect.objectContaining({ id: 2, level: 'project' }))
    pick('Write')
    expect(press.pressRow).toHaveBeenLastCalledWith(expect.objectContaining({ id: 3, level: 'task' }))
    expect(press.pressRow).toHaveBeenCalledTimes(3)
  })

  it('writes nothing over the chart when it is pressed, there is no face for a chosen row, and no title stays marked as pressed', async () => {
    await show()
    pick('Write')
    expect(screen.queryByTestId('deck-gantt-picked')).toBeNull()
    expect(within(rowOf('Write')).getByTestId('deck-gantt-pick').getAttribute('aria-pressed')).toBeNull()
    expect(document.querySelector('.deck-gantt-picked')).toBeNull()
  })

  it('says in a line over the chart that the gantt only looks and where a press goes', async () => {
    await show()
    expect(screen.getByTestId('deck-gantt-note').textContent).toContain('Look only')
  })
})

describe('the boxes of the goals', () => {
  const TWO_GOALS = [
    row(1, 'goal', null, 1, 'Ship'), row(2, 'project', 1, 1, 'Core'), row(3, 'task', 2, 1, 'Write', { start_planned: '2026-12-08', due: '2026-12-14' }),
    row(10, 'goal', null, 2, 'Rest'), row(11, 'project', 10, 1, 'Calm'), row(12, 'task', 11, 1, 'Breathe', { start_planned: '2026-12-10', due: '2026-12-12' }),
    row(20, 'project', null, 3, 'Loose project'),
  ]

  it('stands each goal and its rows in a box of its own, a project with no goal in one too, with a gap between two boxes', async () => {
    respondWith(TWO_GOALS, [])
    await show()
    const boxes = screen.getAllByTestId('deck-gantt-box')
    expect(boxes.map((box) => [...box.querySelectorAll('[data-testid="deck-gantt-row"]')].map((node) => node.getAttribute('data-row-id')))).toEqual([['1', '2', '3'], ['10', '11', '12'], ['20']])
    expect(screen.getAllByTestId('deck-gantt-gap')).toHaveLength(2)
    expect(screen.getByTestId('deck-gantt-chart').style.getPropertyValue('--gantt-gap')).toMatch(/^\d+px$/)
  })

  it('has no gap over the first box, and none at all when one goal holds every row', async () => {
    await show()
    expect(screen.getAllByTestId('deck-gantt-box')).toHaveLength(1)
    expect(screen.queryAllByTestId('deck-gantt-gap')).toHaveLength(0)
  })

  it('lowers a line of dependence by the gap of each box above the row it ends in', async () => {
    respondWith(TWO_GOALS, [{ id: 1, kind: 'depends', item_id: 12, other_id: 3, external_db: null }])
    await show()
    const rowHeight = parseFloat(screen.getByTestId('deck-gantt-chart').style.getPropertyValue('--gantt-row'))
    const gapHeight = parseFloat(screen.getByTestId('deck-gantt-chart').style.getPropertyValue('--gantt-gap'))
    const points = screen.getByTestId('deck-gantt-link-line').getAttribute('points').split(' ').map((point) => point.split(',').map(Number))
    // "Write" is the third row of box 0 and "Breathe" the sixth row, the third of box 1
    expect(points[0][1]).toBe(2 * rowHeight + rowHeight / 2)
    expect(points[points.length - 1][1]).toBe(5 * rowHeight + gapHeight + rowHeight / 2)
  })

  it('puts the milestones of the book in a box of their own over the goals', async () => {
    respondWith([row(30, 'milestone', null, 1, 'Release', { due: '2026-12-24' }), ...TWO_GOALS], [])
    await show()
    const boxes = screen.getAllByTestId('deck-gantt-box')
    expect(boxes[0].getAttribute('data-box-kind')).toBe('milestone')
    expect(boxes).toHaveLength(4)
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

  it('are drawn at the width of the screen when the first one comes after the chart stood with none (a fold opened)', async () => {
    // A line from the subtask `Sketch` (shown once its task's fold is pressed) to `Check`; the layer measures 1820 px, a day of 20 px, not the 8 px of the least width.
    const measured = vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function measure() {
      return this.getAttribute?.('data-testid') === 'deck-gantt-links' ? { width: 1820, height: 300, left: 0, top: 0, right: 1820, bottom: 300 } : { width: 0, height: 0, left: 0, top: 0, right: 0, bottom: 0 }
    })
    vi.stubGlobal('ResizeObserver', class { constructor(callback) { this.callback = callback } observe() { this.callback() } disconnect() {} })
    respondWith(ITEMS, [{ id: 3, kind: 'depends', item_id: 5, other_id: 4, external_db: null }])
    await show()
    expect(screen.queryByTestId('deck-gantt-link')).toBeNull()
    fireEvent.click(within(screen.getAllByTestId('deck-gantt-row')[3]).getByTestId('deck-gantt-fold'))
    // `Sketch` ends on day 10 of the quarter (12-10 = place 5), so its end is at (5 + 1) x 20 px, in the middle of its row
    const [first] = screen.getByTestId('deck-gantt-link-line').getAttribute('points').split(' ')
    const rowAt = screen.getAllByTestId('deck-gantt-row').indexOf(rowOf('Sketch'))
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
    expect(screen.getAllByTestId('deck-gantt-row').map((node) => node.getAttribute('data-kind'))).toEqual(['goal', 'project', 'task'])
    act(() => chooseSplit({ tier: 'all' }))
    expect(screen.getAllByTestId('deck-gantt-row')).toHaveLength(4)
  })

  it('leaves out done and cancelled rows until the seat asks for them, then draws a cancelled bar pale and a done one with its mark', async () => {
    respondWith([
      row(1, 'task', null, 1, 'open', { due: '2026-12-14' }),
      row(2, 'task', null, 2, 'finished', { state: 'done', due: '2026-12-14' }),
      row(3, 'task', null, 3, 'put away', { state: 'cancelled', start_actual: '2026-12-10', due: '2026-12-20' }),
      row(4, 'task', null, 4, 'done long ago', { state: 'done', start_actual: '2026-11-01', due: '2026-11-20' }),
    ], [])
    await show()
    expect(screen.queryByText('finished')).toBeNull()
    act(() => chooseDisplay({ closedMode: 'flow', showCancelled: true }))
    expect(barOf('finished').className).toBe('deck-gantt-bar deck-gantt-level-task deck-gantt-bar-diamond')
    expect(within(rowOf('finished')).getByTestId('deck-gantt-state').textContent).toBe('✓')
    expect(barOf('put away').className).toContain('deck-gantt-bar-cancelled')
    expect(within(rowOf('put away')).getByTestId('deck-gantt-state').textContent).toBe('✕')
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
    act(() => chooseDisplay({ closedMode: 'hide', showCancelled: true }))
    await show()
    expect(barOf('put away').className).toContain('deck-gantt-bar-cancelled')
    expect(screen.queryByText('finished')).toBeNull()
    expect(screen.queryByText('done long ago')).toBeNull()
  })

  it('draws only the done rows, the one out of the range with its arrow, when only done rows are asked for: no cancelled bar', async () => {
    closedRows()
    act(() => chooseDisplay({ closedMode: 'flow', showCancelled: false }))
    await show()
    expect(within(rowOf('done long ago')).getByTestId('deck-gantt-edge').getAttribute('data-edge')).toBe('before')
    expect(within(rowOf('finished')).getByTestId('deck-gantt-state').textContent).toBe('✓')
    expect(screen.queryByText('put away')).toBeNull()
  })
})

describe('a narrow view (the list 680 px wide or less)', () => {
  const widthOfList = (px) => vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockReturnValue(px)
  const inlineOf = (title) => within(rowOf(title)).getByTestId('deck-gantt-inline')

  // The device's storage is this map (the choice of the table is kept in it).
  beforeEach(() => {
    const kept = new Map()
    vi.stubGlobal('localStorage', { getItem: (key) => kept.get(key) ?? null, setItem: (key, value) => kept.set(key, String(value)), removeItem: (key) => kept.delete(key) })
  })
  afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals() })

  it('keeps the title column in a wide view, with no switch for it', async () => {
    widthOfList(900)
    await show()
    expect(screen.getByTestId('deck-gantt-chart').getAttribute('data-titles')).toBe('column')
    expect(screen.queryByTestId('deck-gantt-table-toggle')).toBeNull()
    expect(screen.queryByTestId('deck-gantt-inline')).toBeNull()
  })

  it('writes each title beside its bar, with no title column, and the fold of a goal and a project stays at its title', async () => {
    widthOfList(400)
    await show()
    const chart = screen.getByTestId('deck-gantt-chart')
    expect(chart.getAttribute('data-titles')).toBe('inline')
    expect(chart.querySelector('.deck-gantt-axis > .deck-gantt-title')).toBeNull()
    // every row's title stands in its track, after the bar of a row in the left half and before it in the right half
    for (const each of screen.getAllByTestId('deck-gantt-row')) {
      expect(each.querySelector('.deck-gantt-track [data-testid="deck-gantt-title"]')).not.toBeNull()
      expect(each.querySelector(':scope > [data-testid="deck-gantt-title"]')).toBeNull()
    }
    expect(inlineOf('Write').getAttribute('data-side')).toBe('after')
    // a goal and a project keep their fold, the level colour (class) and the name tag
    const ship = rowOf('Ship')
    expect(within(ship).getByTestId('deck-gantt-fold')).toBeTruthy()
    expect(within(ship).getByTestId('deck-gantt-title').className).toContain('deck-gantt-level-goal')
    fireEvent.click(within(ship).getByTestId('deck-gantt-fold'))
    expect(screen.queryByText('Core')).toBeNull()
  })

  it('puts a row of no day at today\'s line with its title and the tag "No days"', async () => {
    respondWith([row(1, 'goal', null, 1, 'G'), row(2, 'project', 1, 1, 'P'), row(3, 'task', 2, 1, 'Loose')], [])
    widthOfList(400)
    await show()
    const inline = inlineOf('Loose')
    expect(inline.getAttribute('data-side')).toBe('after')
    expect(inline.style.getPropertyValue('--at')).toBe('7')
    expect(within(inline).getByTestId('deck-gantt-title').textContent).toContain('Loose')
    expect(within(inline).getByTestId('deck-gantt-tag').textContent).toBe('No days')
  })

  it('has the switch "Show table" in the head, which brings the fixed title column back and is kept on the device', async () => {
    widthOfList(400)
    await show()
    const toggle = screen.getByTestId('deck-gantt-table-toggle')
    expect(toggle.getAttribute('aria-pressed')).toBe('false')
    fireEvent.click(toggle)
    expect(screen.getByTestId('deck-gantt-chart').getAttribute('data-titles')).toBe('column')
    expect(screen.queryByTestId('deck-gantt-inline')).toBeNull()
    expect(rowOf('Write').querySelector(':scope > [data-testid="deck-gantt-title"]')).not.toBeNull()
    expect(JSON.parse(localStorage.getItem('deck.gantt.table'))).toBe(true)
    cleanup()
    await show()
    expect(screen.getByTestId('deck-gantt-chart').getAttribute('data-titles')).toBe('column')
    expect(screen.getByTestId('deck-gantt-table-toggle').getAttribute('aria-pressed')).toBe('true')
    fireEvent.click(screen.getByTestId('deck-gantt-table-toggle'))
    expect(screen.getByTestId('deck-gantt-chart').getAttribute('data-titles')).toBe('inline')
  })

  it('goes where the row lives from its title beside the bar as it does from the column', async () => {
    widthOfList(400)
    await show()
    fireEvent.click(within(inlineOf('Write')).getByTestId('deck-gantt-pick'))
    expect(press.pressRow).toHaveBeenLastCalledWith(expect.objectContaining({ id: 3, level: 'task' }))
  })

  it('has the words of the switch in Japanese and English', () => {
    const read = (name) => JSON.parse(readFileSync(resolve(import.meta.dirname, `../../../src/i18n/${name}.json`), 'utf8'))
    expect(read('ja')['deck.gantt_table']).toBe('表を出す')
    expect(read('en')['deck.gantt_table']).toBe('Show table')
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
