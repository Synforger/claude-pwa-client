import { describe, it, expect } from 'vitest'
import { foldKey } from '../../../src/features/deck/boardData.js'
import { rangeOf } from '../../../src/features/deck/ganttRange.js'
import { ganttRows } from '../../../src/features/deck/ganttRows.js'
import { TODAY, row } from './sampleBoard.js'

const range = rangeOf(TODAY, 'quarter')
const ITEMS = [
  row(1, 'goal', null, 1, 'G', { deadline: '2026-12-31' }),
  row(2, 'project', 1, 1, 'P1'),
  row(3, 'task', 2, 1, 'T1', { state: 'doing', start_planned: '2026-12-08', due: '2026-12-14' }),
  row(4, 'subtask', 3, 1, 'S1', { start_planned: '2026-12-09', due: '2026-12-10', assignee: 'operator' }),
  row(5, 'task', 2, 2, 'T2', { start_planned: '2026-12-15', due: '2026-12-20' }),
  row(6, 'project', 1, 2, 'P2'),
]
const rowsOf = (items, view = {}) => ganttRows([{ name: 'personal', items, links: [] }], { scope: null, showDone: false, showCancelled: false, pressed: new Map(), ...view }, range)
const kinds = (rows) => rows.map((entry) => `${entry.kind}:${entry.item.title}`)

describe('the rows of the tree', () => {
  it('are goals, their projects, the tasks and, under a task, one line for its subtasks that are folded', () => {
    expect(kinds(rowsOf(ITEMS))).toEqual(['goal:G', 'project:P1', 'task:T1', 'subs:T1', 'task:T2', 'project:P2'])
  })

  it('show the subtasks under their line when the fold of the task is pressed open, as the list does', () => {
    const rows = rowsOf(ITEMS, { pressed: new Map([[foldKey(ITEMS[2]), true]]) })
    expect(kinds(rows)).toEqual(['goal:G', 'project:P1', 'task:T1', 'subs:T1', 'subtask:S1', 'task:T2', 'project:P2'])
  })

  it('hide what stands under a goal or a project that is pressed shut', () => {
    expect(kinds(rowsOf(ITEMS, { pressed: new Map([[foldKey(ITEMS[1]), false]]) }))).toEqual(['goal:G', 'project:P1', 'project:P2'])
  })

  it('have a line at the left for each level down to their own, the line of subtasks standing one level inside its task with the subtasks', () => {
    const rows = rowsOf(ITEMS, { pressed: new Map([[foldKey(ITEMS[2]), true]]) })
    expect(rows.map((entry) => entry.guides)).toEqual([
      ['goal'], ['goal', 'project'], ['goal', 'project', 'task'], ['goal', 'project', 'task', 'subtask'], ['goal', 'project', 'task', 'subtask'], ['goal', 'project', 'task'], ['goal', 'project'],
    ])
  })

  it('say on the line of subtasks how many wait for the operator', () => {
    expect(rowsOf(ITEMS).find((entry) => entry.kind === 'subs').asked).toEqual({ count: 1, first: 'S1' })
  })

  it('draw a standing row with no bar and the rows under it as under any other', () => {
    const items = [...ITEMS, row(7, 'goal', null, 3, 'Standing', { permanent_key: 'standing' }), row(8, 'project', 7, 1, 'Questions', { permanent_key: 'standing:helper' }),
      row(10, 'task', 8, 1, 'Dated', { due: '2026-12-16' })]
    const rows = rowsOf(items)
    expect(kinds(rows)).toEqual(['goal:G', 'project:P1', 'task:T1', 'subs:T1', 'task:T2', 'project:P2', 'goal:Standing', 'project:Questions', 'task:Dated'])
    for (const title of ['Standing', 'Questions']) expect(rows.find((entry) => entry.item.title === title).bar).toBeNull()
    expect(rows.find((entry) => entry.item.title === 'Dated').bar).not.toBeNull()
  })

  it('leave out done and cancelled rows until they are asked for, each on its own', () => {
    const items = [...ITEMS, row(9, 'task', 2, 3, 'Done one', { state: 'done', due: '2026-12-11' }), row(10, 'task', 2, 4, 'Put off', { state: 'cancelled', due: '2026-12-12' })]
    expect(kinds(rowsOf(items))).not.toEqual(expect.arrayContaining(['task:Done one']))
    expect(kinds(rowsOf(items))).not.toEqual(expect.arrayContaining(['task:Put off']))
    const doneOnly = kinds(rowsOf(items, { showDone: true }))
    expect(doneOnly).toContain('task:Done one')
    expect(doneOnly).not.toContain('task:Put off')
    const cancelledOnly = kinds(rowsOf(items, { showCancelled: true }))
    expect(cancelledOnly).toContain('task:Put off')
    expect(cancelledOnly).not.toContain('task:Done one')
    expect(kinds(rowsOf(items, { showDone: true, showCancelled: true }))).toEqual(expect.arrayContaining(['task:Done one', 'task:Put off']))
  })

  it('keep a row put away with no bar', () => {
    const rows = rowsOf([...ITEMS, row(9, 'task', 2, 3, 'Maybe', { state: 'someday' })])
    const maybe = rows.find((entry) => entry.item.title === 'Maybe')
    expect(maybe.span).toBeNull()
    expect(maybe.bar).toBeNull()
  })
})

describe('the bar of a row', () => {
  const rows = rowsOf(ITEMS)
  const by = (title, kind) => rows.find((entry) => entry.item.title === title && (!kind || entry.kind === kind))

  it('of a task is its own days, placed among the days', () => {
    expect(by('T1', 'task').bar).toMatchObject({ from: 3, to: 9 })
    expect(by('T1', 'task').isSummary).toBe(false)
  })

  it('of a project runs from the earliest start of the rows under it to their latest end', () => {
    expect(by('P1').isSummary).toBe(true)
    expect(by('P1').span).toMatchObject({ start: '2026-12-08', end: '2026-12-20' })
    expect(by('P1').bar).toMatchObject({ from: 3, to: 15 })
  })

  it('of a goal sums up the subtasks too, and its own deadline is a flag apart from the days', () => {
    const goal = rowsOf([row(1, 'goal', null, 1, 'G', { deadline: '2026-12-31' }), row(2, 'task', 1, 1, 'T', { start_planned: '2026-12-09', due: '2026-12-10' }),
      row(3, 'subtask', 2, 1, 'S', { start_planned: '2026-12-01', due: '2026-12-02' })])[0]
    expect(goal.span).toMatchObject({ start: '2026-12-01', end: '2026-12-10', deadline: '2026-12-31' })
    expect(goal.bar.deadlineAt).toBe(26)
  })

  it('of a goal takes the rows under its projects, not the days of the projects themselves', () => {
    const goal = rowsOf([row(1, 'goal', null, 1, 'G'), row(2, 'project', 1, 1, 'P', { created_at: '2026-11-01T09:00:00+09:00', due: '2026-11-02' }),
      row(3, 'task', 2, 1, 'T', { start_planned: '2026-12-09', due: '2026-12-10' })])[0]
    expect(goal.span).toMatchObject({ start: '2026-12-09', end: '2026-12-10' })
  })

  it('of a goal does not move when a fold is pressed, for it sums up the rows that are folded away too', () => {
    const folded = rowsOf(ITEMS, { pressed: new Map([[foldKey(ITEMS[1]), false]]) })
    expect(folded.find((entry) => entry.item.title === 'P1').bar).toMatchObject({ from: 3, to: 15 })
  })

  it('of a project with nothing dated under it is none', () => {
    expect(by('P2').bar).toBeNull()
  })

  it('is no bar on the line of subtasks', () => {
    expect(by('T1', 'subs').bar).toBeNull()
  })

  it('is late for an open row that carries the mark of a due day or a deadline passed, and for no done row', () => {
    const marked = rowsOf([row(1, 'task', null, 1, 'late', { marks: ['overdue'], due: '2026-12-01' }), row(2, 'task', null, 2, 'past', { marks: ['due_passed'], due: '2026-12-01' }),
      row(3, 'task', null, 3, 'on time', { due: '2026-12-20' }), row(4, 'task', null, 4, 'done', { state: 'done', marks: ['overdue'], due: '2026-12-01' })], { showDone: true })
    expect(marked.map((entry) => entry.isLate)).toEqual([true, true, false, false])
  })
})

describe('the rows of a tier', () => {
  it('are narrowed as the list is: the rows the tier holds and the rows above them, which stand only as the way (a goal holds no tier, so it is always the way)', () => {
    const items = [row(1, 'goal', null, 1, 'G'), row(2, 'project', 1, 1, 'P'), row(3, 'task', 2, 1, 'mine', { assignee: 'agent_a:tiers/AP/tiers/Deck', due: '2026-12-14' }),
      row(4, 'task', 2, 2, 'other', { assignee: 'agent_a:tiers/AP/tiers/Client', due: '2026-12-14' })]
    const scope = { id: 'agent_a:tiers/AP/tiers/Deck', agent: 'agent_a', names: ['AP', 'Deck'] }
    const rows = rowsOf(items, { scope })
    expect(kinds(rows)).toEqual(['goal:G', 'project:P', 'task:mine'])
    expect(rows.map((entry) => entry.node.isWay)).toEqual([true, true, false])
  })
})

describe('the rows that have one end only or none', () => {
  const by = (items, title) => rowsOf(items).find((entry) => entry.item.title === title)

  it('of a task with a due day only is a due-day dot, and one with a start only is open', () => {
    const items = [row(1, 'task', null, 1, 'due', { due: '2026-12-20' }), row(2, 'task', null, 2, 'start', { start_planned: '2026-12-08' })]
    expect(by(items, 'due').span.shape).toBe('due')
    expect(by(items, 'start').span.shape).toBe('open')
    expect(by(items, 'due').noDate).toBe(false)
  })

  it('of a task or a subtask with no day has no bar and is marked, and a goal, a project, a standing row and a row put away are not', () => {
    const items = [row(1, 'goal', null, 1, 'G'), row(2, 'project', 1, 1, 'P'), row(3, 'task', 2, 1, 'bare'), row(4, 'task', 2, 2, 'away', { state: 'someday' }),
      row(5, 'task', 2, 3, 'standing', { permanent_key: 'errands' }), row(6, 'subtask', 3, 1, 'sub')]
    const rows = rowsOf(items, { pressed: new Map([[foldKey(items[2]), true]]) })
    // the line of a task's subtasks holds the task itself and has no bar of its own, so it is left out
    const noDate = Object.fromEntries(rows.filter((entry) => entry.kind !== 'subs').map((entry) => [entry.item.title, entry.noDate]))
    expect(noDate).toMatchObject({ G: false, P: false, bare: true, away: false, standing: false, sub: true })
    expect(rows.find((entry) => entry.item.title === 'bare' && entry.kind === 'task')).toMatchObject({ span: null, bar: null })
  })

  it('under a goal count in its summary by the days they name, the day they were made left out', () => {
    const goal = rowsOf([row(1, 'goal', null, 1, 'G'), row(2, 'task', 1, 1, 'due', { due: '2026-12-20' }), row(3, 'task', 1, 2, 'start', { start_planned: '2026-12-08' }),
      row(4, 'task', 1, 3, 'bare')])[0]
    expect(goal.span).toMatchObject({ start: '2026-12-08', end: '2026-12-20' })
  })
})

describe('the boxes of the rows', () => {
  const groups = (rows) => rows.map((entry) => `${entry.group}:${entry.item.title}`)

  it('are one for each goal, with the project and the rows under it, and one for a project that has no goal', () => {
    const items = [...ITEMS, row(7, 'goal', null, 2, 'G2'), row(8, 'project', 7, 1, 'P3'), row(9, 'project', null, 3, 'loose'), row(10, 'task', 9, 1, 'T3')]
    expect(groups(rowsOf(items))).toEqual(['0:G', '0:P1', '0:T1', '0:T1', '0:T2', '0:P2', '1:G2', '1:P3', '2:loose', '2:T3'])
  })

  it('keep the milestones of a book in one box ahead of the goals', () => {
    const items = [row(20, 'milestone', null, 1, 'M1', { due: '2026-12-24' }), row(21, 'milestone', null, 2, 'M2', { due: '2026-12-26' }), ...ITEMS]
    expect(groups(rowsOf(items)).slice(0, 4)).toEqual(['0:M1', '0:M2', '1:G', '1:P1'])
  })

  it('start again at the next book, whose first row is the top of its own tree', () => {
    const books = [{ name: 'personal', items: ITEMS.slice(0, 3), links: [] }, { name: 'company', items: [row(1, 'goal', null, 1, 'Other'), row(2, 'project', 1, 1, 'OP')], links: [] }]
    const rows = ganttRows(books, { scope: null, showDone: false, showCancelled: false, pressed: new Map() }, range)
    expect(groups(rows)).toEqual(['0:G', '0:P1', '0:T1', '1:Other', '1:OP'])
  })

  it('are none for a screen with no row', () => {
    expect(rowsOf([])).toEqual([])
  })
})

describe('the bands of a project\'s labels', () => {
  const dated = (id, parent, title, extra) => row(id, 'task', parent, id, title, { start_planned: '2026-12-10', due: '2026-12-12', ...extra })
  const LABELLED = [
    row(1, 'goal', null, 1, 'G'), row(2, 'project', 1, 1, 'P'),
    dated(3, 2, 'Plain', { start_planned: '2026-12-20', due: '2026-12-24' }), dated(4, 2, 'Backend', { labels: ['backend'] }),
    dated(5, 2, 'Both', { labels: ['screens', 'backend'], due: '2026-12-15' }),
  ]

  it('cut the tasks under a project\'s row into a band for each label by name and last a band for the tasks with none, a task under two labels folded under the second', () => {
    expect(kinds(rowsOf(LABELLED))).toEqual(['goal:G', 'project:P', 'label:backend', 'task:Backend', 'task:Both', 'label:screens', 'folded:Both', 'label:', 'task:Plain'])
  })

  it('draw a band with a summary bar over the days of its tasks, and a folded line with none', () => {
    const rows = rowsOf(LABELLED)
    const band = rows.find((entry) => entry.kind === 'label' && entry.labelName === 'backend')
    expect(band.isSummary).toBe(true)
    expect(band.span).toMatchObject({ start: '2026-12-10', end: '2026-12-15' })
    expect(band.bar).not.toBeNull()
    expect(rows.find((entry) => entry.kind === 'label' && entry.labelName === null).span).toMatchObject({ start: '2026-12-20', end: '2026-12-24' })
    const folded = rows.find((entry) => entry.kind === 'folded')
    expect(folded).toMatchObject({ bar: null, span: null, alsoIn: 1 })
  })

  it('have the lines of the project at the left, one for the label and one for the task', () => {
    const rows = rowsOf(LABELLED)
    expect(rows.map((entry) => entry.guides)).toEqual([
      ['goal'], ['goal', 'project'], ['goal', 'project', 'label'], ['goal', 'project', 'label', 'task'], ['goal', 'project', 'label', 'task'],
      ['goal', 'project', 'label'], ['goal', 'project', 'label', 'task'], ['goal', 'project', 'label'], ['goal', 'project', 'label', 'task'],
    ])
    expect(new Set(rows.map((entry) => entry.key)).size).toBe(rows.length)
  })

  it('keep the subtasks of a task in a band under its own line, and the bands in the box of their project', () => {
    const withSub = [...LABELLED, row(6, 'subtask', 4, 1, 'Sub', { assignee: 'operator' })]
    expect(kinds(rowsOf(withSub)).slice(0, 5)).toEqual(['goal:G', 'project:P', 'label:backend', 'task:Backend', 'subs:Backend'])
    expect(new Set(rowsOf(LABELLED).map((entry) => entry.group))).toEqual(new Set([0]))
  })

  it('are not made for a project whose tasks have no label, when the split is off, or when the project is folded', () => {
    expect(kinds(rowsOf(LABELLED.map((item) => ({ ...item, labels: [] }))))).toEqual(['goal:G', 'project:P', 'task:Plain', 'task:Backend', 'task:Both'])
    expect(kinds(rowsOf(LABELLED, { labelSplit: false }))).toEqual(['goal:G', 'project:P', 'task:Plain', 'task:Backend', 'task:Both'])
    expect(kinds(rowsOf(LABELLED, { pressed: new Map([[foldKey(LABELLED[1]), false]]) }))).toEqual(['goal:G', 'project:P'])
  })
})
