import { describe, it, expect } from 'vitest'
import { DEFAULT_TABLE_VIEW, appliedOfSaved, readTableView, savedViewOf } from '../../../../src/features/deck/table/viewShape.js'

describe('the choices of the table', () => {
  it('start from a table that orders by state and then day, hides done rows, shows requests and hides the estimate', () => {
    expect(readTableView(null)).toEqual(DEFAULT_TABLE_VIEW)
    expect(DEFAULT_TABLE_VIEW).toMatchObject({ closedMode: 'hide', showRequests: true, hiddenColumns: ['estimate'], tableGroup: 'none', tableSort: [{ column: 'state', direction: 'asc' }, { column: 'due', direction: 'asc' }] })
  })

  it('take an older choice that showed done and cancelled rows together as both shown in the flow', () => {
    expect(readTableView({ showClosed: true })).toMatchObject({ closedMode: 'flow', showCancelled: true })
    expect(readTableView({ showClosed: false })).toMatchObject({ closedMode: 'hide', showCancelled: false })
  })

  it('keep a value only when it has the right shape: two columns at most, each once, no column the table lacks', () => {
    const read = readTableView({ tableSort: [{ column: 'state', direction: 'desc' }, { column: 'state', direction: 'asc' }, { column: 'nope' }, { column: 'due' }, { column: 'name' }], hiddenColumns: ['due', 'nope'], tableGroup: 'x', closedMode: 'x' })
    expect(read.tableSort).toEqual([{ column: 'state', direction: 'desc' }, { column: 'due', direction: 'asc' }])
    expect(read.hiddenColumns).toEqual(['due'])
    expect([read.tableGroup, read.closedMode]).toEqual(['none', 'hide'])
  })
})

describe('the view a page saves', () => {
  const display = { ...DEFAULT_TABLE_VIEW, closedMode: 'bottom', showCancelled: true, tableGroup: 'tier', tableSort: [{ column: 'state', direction: 'asc' }, { column: 'due', direction: 'desc' }],
    openLevels: { goal: false, project: true, task: true }, showSubtasks: true }
  const split = { agent: 'all', machine: 'here', kind: 'personal', tier: 'below:agent_a:tiers/AP' }

  it('is written with the names of the view door (the books step is the `book` filter, a step that lets everything through is left out) and puts the same choices back', () => {
    const saved = savedViewOf({ kind: 'list', split, display })
    expect(saved).toMatchObject({ kind: 'tree', filters: { machine: ['here'], book: ['personal'], tier: ['below:agent_a:tiers/AP'] }, group: 'tier', closed_mode: 'bottom', show_cancelled: true, show_requests: true,
      hidden_columns: ['estimate'], open_levels: { goal: false, project: true, task: true }, requests_as_cards: true })
    expect(saved.filters).not.toHaveProperty('agent')
    expect(saved.sort).toEqual(display.tableSort)
    expect(appliedOfSaved(saved)).toEqual({ kind: 'list', split, display: expect.objectContaining({ closedMode: 'bottom', showCancelled: true, tableGroup: 'tier', tableSort: display.tableSort,
      openLevels: { goal: false, project: true, task: true }, showSubtasks: true }) })
  })

  it('has no grouping as a null group, and takes a view that says nothing of the new fields as the first values', () => {
    expect(savedViewOf({ kind: 'table', split: { agent: 'all', machine: 'all', kind: 'all', tier: 'all' }, display: { ...display, tableGroup: 'none' } })).toMatchObject({ group: null, filters: {} })
    const applied = appliedOfSaved({ kind: 'gantt', filters: {}, sort: [], group: null })
    expect(applied.split).toEqual({ agent: 'all', machine: 'all', kind: 'all', tier: 'all' })
    expect(applied.display).toMatchObject({ tableGroup: 'none', openLevels: { goal: true, project: true, task: false }, showSubtasks: false })
  })

  it('is nothing when what was saved is not a view', () => {
    expect(appliedOfSaved(null)).toBeNull()
    expect(appliedOfSaved({ kind: 'cards' })).toBeNull()
  })
})
