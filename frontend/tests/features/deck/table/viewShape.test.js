import { describe, it, expect } from 'vitest'
import { COLUMNS, DEFAULT_TABLE_VIEW, appliedOfPreset, groupFits, presetViewOf, readColumns, readGroups, readSort, readTableView, shownColumns } from '../../../../src/features/deck/table/viewShape.js'

describe('the choices of the table', () => {
  it('start from a table of tasks that orders by state and then day, has no heading, hides done rows, shows requests and cuts a PJ by label', () => {
    expect(readTableView(null)).toEqual(DEFAULT_TABLE_VIEW)
    expect(DEFAULT_TABLE_VIEW).toMatchObject({ rowKind: 'task', closedMode: 'hide', showRequests: true, labelSplit: true, columns: null, tableGroup: [], tableSort: [{ column: 'state', direction: 'asc' }, { column: 'due', direction: 'asc' }] })
  })

  it('take an older choice that showed done and cancelled rows together as both shown in the flow', () => {
    expect(readTableView({ showClosed: true })).toMatchObject({ closedMode: 'flow', showCancelled: true })
    expect(readTableView({ showClosed: false })).toMatchObject({ closedMode: 'hide', showCancelled: false })
  })

  it('keep a value only when it has the right shape: any number of columns of the order but each once and none the table lacks, headings of the kinds it knows', () => {
    const read = readTableView({
      tableSort: [{ column: 'state', direction: 'desc' }, { column: 'state', direction: 'asc' }, { column: 'nope' }, { column: 'due' }, { column: 'name' }, { column: 'hand', direction: 'x' }],
      tableGroup: ['milestone', 'task', 'milestone', 'state', 'nope'], columns: ['due', 'nope', 'project'], rowKind: 'nope', closedMode: 'x',
    })
    expect(read.tableSort).toEqual([{ column: 'state', direction: 'desc' }, { column: 'due', direction: 'asc' }, { column: 'name', direction: 'asc' }, { column: 'hand', direction: 'asc' }])
    expect(read.tableGroup).toEqual(['milestone', 'state'])
    expect(read.columns).toEqual(['project', 'due'])
    expect([read.rowKind, read.closedMode]).toEqual(['task', 'hide'])
  })

  it('read the one heading and the hidden columns an older device remembers as today\'s headings, and the hidden columns as the choice not made', () => {
    expect(readGroups('goal')).toEqual(['theme'])
    expect(readGroups('tier')).toEqual(['assignee'])
    expect(readGroups('none')).toEqual([])
    expect(readTableView({ tableGroup: 'project', hiddenColumns: ['due'] })).toMatchObject({ tableGroup: ['project'], columns: null })
    expect(readSort('x')).toBe(DEFAULT_TABLE_VIEW.tableSort)
    expect(readColumns('x')).toBeNull()
    expect(readColumns([])).toEqual([])
  })
})

describe('the headings a kind of row can have', () => {
  it('are the kinds above it, a theme for a theme and a milestone for a milestone, and the holder, state, due day and label for any', () => {
    const fits = (rowKind) => ['theme', 'milestone', 'project', 'task', 'assignee', 'state', 'due', 'label'].filter((group) => groupFits(group, rowKind))
    expect(fits('task')).toEqual(['theme', 'milestone', 'project', 'assignee', 'state', 'due', 'label'])
    expect(fits('project')).toEqual(['theme', 'milestone', 'assignee', 'state', 'due', 'label'])
    expect(fits('milestone')).toEqual(['theme', 'milestone', 'assignee', 'state', 'due', 'label'])
    expect(fits('theme')).toEqual(['theme', 'assignee', 'state', 'due', 'label'])
  })
})

describe('the columns shown', () => {
  it('are, when none was chosen, the kinds without the one a row is and without the ones the headings use, then the facts', () => {
    expect(shownColumns({ columns: null, rowKind: 'task', groups: [] })).toEqual(['theme', 'milestone', 'project', 'assignee', 'due', 'state', 'progress', 'marks'])
    expect(shownColumns({ columns: null, rowKind: 'project', groups: ['theme', 'assignee'] })).toEqual(['milestone', 'task', 'due', 'state', 'progress', 'marks'])
  })

  it('are the ones chosen, in the order of the columns, still without the kind of the row and the ones the headings say (the due day is not said by a band)', () => {
    expect(shownColumns({ columns: ['estimate', 'task', 'due', 'project'], rowKind: 'task', groups: ['due', 'project'] })).toEqual(['due', 'estimate'])
    expect(COLUMNS.slice(0, 4)).toEqual(['theme', 'milestone', 'project', 'task'])
  })
})

describe('the view a preset keeps', () => {
  const display = {
    ...DEFAULT_TABLE_VIEW, rowKind: 'project', closedMode: 'bottom', showCancelled: true, labelSplit: false, tableGroup: ['milestone', 'state'], columns: ['theme', 'task'],
    tableSort: [{ column: 'hand', direction: 'asc' }, { column: 'due', direction: 'desc' }, { column: 'name', direction: 'asc' }], openLevels: { goal: false, project: true, task: true }, showSubtasks: true,
  }
  const split = { agent: 'all', machine: 'here', kind: 'personal', tier: 'below:agent_a:tiers/AP' }

  it('is written with the row kind, the headings and the order as lists, and the columns as a list (null while they follow the row kind and the headings), and puts the same choices back', () => {
    const saved = presetViewOf({ kind: 'table', split, display })
    expect(saved).toMatchObject({ kind: 'table', filters: { machine: ['here'], book: ['personal'], tier: ['below:agent_a:tiers/AP'] }, row_kind: 'project', group: ['milestone', 'state'], columns: ['theme', 'task'], closed_mode: 'bottom',
      show_cancelled: true, show_requests: true, label_split: false, open_levels: { goal: false, project: true, task: true }, requests_as_cards: true })
    expect(saved.filters).not.toHaveProperty('agent')
    expect(saved.sort).toEqual(display.tableSort)
    expect(presetViewOf({ kind: 'table', split, display: { ...display, columns: null } }).columns).toBeNull()
    expect(appliedOfPreset(saved)).toEqual({ kind: 'table', split, display: expect.objectContaining({ rowKind: 'project', closedMode: 'bottom', showCancelled: true, labelSplit: false, tableGroup: ['milestone', 'state'],
      columns: ['theme', 'task'], tableSort: display.tableSort, openLevels: { goal: false, project: true, task: true }, showSubtasks: true }) })
  })

  it('takes a view that says nothing of the new fields as the first values', () => {
    const applied = appliedOfPreset({ kind: 'gantt', filters: {} })
    expect(applied.split).toEqual({ agent: 'all', machine: 'all', kind: 'all', tier: 'all' })
    expect(applied.display).toMatchObject({ rowKind: 'task', tableGroup: [], columns: null, labelSplit: true, openLevels: { goal: true, project: true, task: false }, showSubtasks: false })
  })

  it('is nothing when what was kept is not a view, and the tree is no kind any more', () => {
    expect(appliedOfPreset(null)).toBeNull()
    expect(appliedOfPreset({ kind: 'cards' })).toBeNull()
    expect(appliedOfPreset({ kind: 'tree' })).toBeNull()
  })
})
