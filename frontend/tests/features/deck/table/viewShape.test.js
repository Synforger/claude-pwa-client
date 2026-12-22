import { describe, it, expect } from 'vitest'
import { COLUMNS, DEFAULT_TABLE_VIEW, GANTT_FIRST_GROUPS, groupFits, isSaidByPage, readColumns, readGroups, readSort, readTableView, shownColumns, viewForKind } from '../../../../src/features/deck/table/viewShape.js'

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
    expect(read.columns).toEqual(['due', 'project'])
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
    expect(shownColumns({ columns: null, rowKind: 'task', groups: [] })).toEqual(['theme', 'milestone', 'project', 'assignee', 'due', 'deadline', 'state', 'progress', 'marks'])
    expect(shownColumns({ columns: null, rowKind: 'project', groups: ['theme', 'assignee'] })).toEqual(['milestone', 'task', 'due', 'deadline', 'state', 'progress', 'marks'])
  })

  it('are, on the page of a PJ, without the PJ and the themes and milestones it stands in (the page says them for every task), and not so on the page of a theme or a milestone', () => {
    expect(shownColumns({ columns: null, rowKind: 'task', groups: [], pageKind: 'project' })).toEqual(['assignee', 'due', 'deadline', 'state', 'progress', 'marks'])
    expect(shownColumns({ columns: null, rowKind: 'task', groups: [], pageKind: 'theme' })).toEqual(shownColumns({ columns: null, rowKind: 'task', groups: [] }))
    expect(isSaidByPage('theme', 'project')).toBe(true)
    expect(isSaidByPage('assignee', 'project')).toBe(false)
    expect(isSaidByPage('milestone', 'milestone')).toBe(false)
    expect(isSaidByPage('theme', null)).toBe(false)
  })

  it('are the ones chosen, in the order they were chosen in, still without the kind of the row and the ones the headings say (the due day is not said by a band)', () => {
    expect(shownColumns({ columns: ['estimate', 'task', 'due', 'project'], rowKind: 'task', groups: ['due', 'project'] })).toEqual(['estimate', 'due'])
    expect(COLUMNS.slice(0, 4)).toEqual(['theme', 'milestone', 'project', 'task'])
  })
})

describe('the first form of the gantt', () => {
  it('is the tree of themes and their PJs, for the gantt only and only until the headings are chosen', () => {
    expect(GANTT_FIRST_GROUPS).toEqual(['theme', 'project'])
    expect(viewForKind(DEFAULT_TABLE_VIEW, 'gantt').tableGroup).toEqual(['theme', 'project'])
    expect(viewForKind(DEFAULT_TABLE_VIEW, 'table').tableGroup).toEqual([])
    expect(viewForKind(DEFAULT_TABLE_VIEW, 'kanban').tableGroup).toEqual([])
    expect(viewForKind({ ...DEFAULT_TABLE_VIEW, groupChosen: true, tableGroup: [] }, 'gantt').tableGroup).toEqual([])
    expect(viewForKind({ ...DEFAULT_TABLE_VIEW, groupChosen: true, tableGroup: ['state'] }, 'gantt').tableGroup).toEqual(['state'])
  })

  it('keeps every other choice of the face as it is, and a value saved before the headings were told apart reads as not chosen', () => {
    expect(viewForKind({ ...DEFAULT_TABLE_VIEW, closedMode: 'flow' }, 'gantt')).toMatchObject({ closedMode: 'flow', rowKind: 'task' })
    expect(readTableView({ tableGroup: ['state'] }).groupChosen).toBe(false)
    expect(readTableView({ tableGroup: ['state'], groupChosen: true }).groupChosen).toBe(true)
  })
})
