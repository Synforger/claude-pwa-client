import { describe, it, expect } from 'vitest'
import { appliedOfPreset, presetViewOf } from '../../../../src/features/deck/table/presetShape.js'
import { DEFAULT_TABLE_VIEW, readTableView } from '../../../../src/features/deck/table/viewShape.js'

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
    expect(applied.display).toMatchObject({ rowKind: 'task', tableGroup: [], groupChosen: true, columns: null, labelSplit: true, openLevels: { goal: true, project: true, task: false }, showSubtasks: false })
    // a preset names its headings (even none), so a gantt it puts back is not opened as the tree again
  })

  it('is nothing when what was kept is not a view, and the tree is no kind any more', () => {
    expect(appliedOfPreset(null)).toBeNull()
    expect(appliedOfPreset({ kind: 'cards' })).toBeNull()
    expect(appliedOfPreset({ kind: 'tree' })).toBeNull()
  })
})

describe('the orders a preset keeps', () => {
  const orders = { showLoose: false, insideOrder: 'rows', placeOrder: { theme: 'day', milestone: 'name' }, labelOrder: 'open', doneOrder: 'oldest', machineOrder: 'last' }
  const display = { ...readTableView({}), ...orders, openLevels: { goal: true, project: true, task: false }, showSubtasks: false }
  const split = { agent: 'all', machine: 'all', kind: 'all', tier: 'all' }

  it('are written as lists of words and put back the same, and a preset kept before them starts from the first values', () => {
    const saved = presetViewOf({ kind: 'table', split, display })
    expect(saved).toMatchObject({ show_loose: false, inside_order: 'rows', place_order: { theme: 'day', milestone: 'name' }, label_order: 'open', done_order: 'oldest', machine_order: 'last' })
    expect(appliedOfPreset(saved).display).toMatchObject(orders)
    const older = { ...saved }
    for (const key of ['show_loose', 'inside_order', 'place_order', 'label_order', 'done_order', 'machine_order']) delete older[key]
    expect(appliedOfPreset(older).display).toMatchObject({ showLoose: true, insideOrder: 'headings', placeOrder: { theme: 'name', milestone: 'day' }, labelOrder: 'name', doneOrder: 'newest', machineOrder: 'first' })
  })
})
