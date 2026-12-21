import { describe, it, expect } from 'vitest'
import { buildTable } from '../../../../src/features/deck/table/tableRows.js'
import { parseTierId } from '../../../../src/features/deck/tierId.js'
import { PERSONAL_ITEMS, TIER_CLIENT, TIER_DECK, row } from '../sampleBoard.js'

const FLAGS = { closedMode: 'hide', showCancelled: false, showProvisional: false, showRequests: true }
const BY_HAND = [{ column: 'name', direction: 'asc' }]
const build = (extra = {}, items = PERSONAL_ITEMS) => buildTable({ items, rootId: null, group: 'none', sort: [], scope: null, flags: FLAGS, hidden: [], ...extra })
const titles = (table) => table.groups.flatMap((group) => group.lines.map((line) => line.row.item.title))

describe('the rows a page lists', () => {
  it('are the goals of a book, each with the projects it shows as chips', () => {
    const table = build()
    expect(table.level).toBe('goal')
    expect(titles(table)).toEqual(['Ship Deck', 'Standing: deck tab'])
    expect(table.groups[0].lines[0].row.projects.map((project) => project.title)).toEqual(['Deck core', 'Deploy'])
    expect(table.columns).toEqual(['name', 'pj', 'assignee', 'due', 'state', 'progress'])
  })

  it('are the projects of a goal, the tasks of a project and the requests of a task', () => {
    expect(titles(build({ rootId: 1 }))).toEqual(['Deck core', 'Deploy'])
    expect(build({ rootId: 1 }).columns).toEqual(['name', 'assignee', 'progress', 'estimate', 'state'])
    expect(titles(build({ rootId: 3 }))).toEqual(['Phone signing', 'Widget on the lock screen', 'Release notes', 'Mirror of an outside row'])
    expect(titles(build({ rootId: 5 }))).toEqual(['Write the migration', 'Where do the books live?'])
  })

  it('are the tasks of every project under the headings of goals or projects, each with where it stands', () => {
    const table = build({ group: 'project' })
    expect(table.across).toBe(true)
    expect(table.columns[1]).toBe('pj')
    expect(table.groups.map((group) => group.value?.title)).toEqual(['Deck core', 'Deploy'])
    const first = table.groups[0].lines[0].row
    expect([first.pj.title, first.goal.title]).toEqual(['Deck core', 'Ship Deck'])
  })

  it('leave out the hidden columns but never the title', () => {
    expect(build({ hidden: ['pj', 'due', 'name'] }).columns).toEqual(['name', 'assignee', 'state', 'progress'])
  })
})

describe('the requests of a task', () => {
  it('stand under their task, one step in, and the order does not part them', () => {
    const table = build({ rootId: 2, sort: [{ column: 'due', direction: 'desc' }] })
    const lines = table.groups[0].lines.map((line) => `${line.request ? '  ' : ''}${line.row.item.title}`)
    const at = lines.indexOf('Tables and rules')
    expect(lines.slice(at + 1, at + 3).sort()).toEqual(['  Where do the books live?', '  Write the migration'])
  })

  it('are not rows when the face says so', () => {
    expect(titles(build({ rootId: 2, flags: { ...FLAGS, showRequests: false } }))).not.toContain('Write the migration')
  })
})

describe('done, cancelled and provisional rows', () => {
  it('are left out by default and counted as hidden', () => {
    const table = build({ rootId: 2 })
    expect(titles(table)).not.toEqual(expect.arrayContaining(['Write the plan', 'Own calendar widget', 'Maybe a map screen']))
    expect(table.hiddenCount).toEqual({ done: 1, cancelled: 1 })
  })

  it('show where the face says: done together at the foot of their parent, or in the flow of the order', () => {
    const bottom = titles(build({ rootId: 2, sort: BY_HAND, flags: { ...FLAGS, closedMode: 'bottom', showCancelled: true } }))
    expect(bottom.slice(-2).sort()).toEqual(['Own calendar widget', 'Write the plan'])
    const flow = titles(build({ rootId: 2, sort: BY_HAND, flags: { ...FLAGS, closedMode: 'flow' } }))
    expect(flow).toContain('Write the plan')
    expect(flow).not.toContain('Own calendar widget')
    expect(titles(build({ rootId: 2, flags: { ...FLAGS, showProvisional: true } }))).toContain('Maybe a map screen')
  })
})

describe('the split of a tier', () => {
  it('keeps the rows the tier holds and the goals and projects above them', () => {
    const scope = { ...parseTierId(TIER_CLIENT), only: false }
    expect(titles(build({ scope }))).toEqual(['Ship Deck'])
    expect(titles(build({ scope, rootId: 1 }))).toEqual(['Deck core', 'Deploy'])
    expect(titles(build({ scope, rootId: 2 }))).toEqual(['Doors for the tabs'])
    expect(titles(build({ scope: { ...parseTierId(TIER_DECK), only: true }, rootId: 3 }))).toEqual([])
  })
})

describe('the headings', () => {
  const items = [row(1, 'goal', null, 1, 'G'), row(2, 'project', 1, 1, 'P'), row(3, 'task', 2, 1, 'A', { state: 'doing', assignee: TIER_DECK }), row(4, 'task', 2, 2, 'B', { state: 'todo', assignee: 'operator' }), row(5, 'task', 2, 3, 'C', { state: 'doing', assignee: TIER_CLIENT })]

  it('by state stand in the order of what needs the eye first', () => {
    const table = build({ rootId: 2, group: 'state' }, items)
    expect(table.groups.map((group) => [group.value, group.lines.length])).toEqual([['doing', 2], ['todo', 1]])
  })

  it('by tier stand in the tree\'s order, a row of the operator after them', () => {
    const table = build({ rootId: 2, group: 'tier' }, items)
    expect(table.groups.map((group) => group.sample.item.title)).toEqual(['C', 'A', 'B'])
  })
})
