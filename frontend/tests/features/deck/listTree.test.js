import { describe, it, expect } from 'vitest'
import { brothersInView, listTree } from '../../../src/features/deck/listTree.js'
import { parseTierId } from '../../../src/features/deck/tierId.js'
import { PERSONAL_ITEMS, TIER_CLIENT, TIER_DECK, row } from './sampleBoard.js'

const none = new Map()
const view = (extra = {}) => ({ scope: null, showClosed: false, showProvisional: true, pressed: none, ...extra })

// The titles of the rows that are drawn, from the top: a node is drawn under a parent that is open.
function drawn(nodes) {
  return nodes.flatMap((node) => [node.item.title, ...(node.open ? drawn(node.children) : [])])
}

describe('the provisional rows of a book', () => {
  it('are left out unless they are asked for', () => {
    expect(drawn(listTree(PERSONAL_ITEMS, view({ showProvisional: false, pressed: new Map([['personal:2', true]]) })))).not.toContain('Maybe a map screen')
    expect(drawn(listTree(PERSONAL_ITEMS, view({ pressed: new Map([['personal:2', true]]) })))).toContain('Maybe a map screen')
  })

  it('take the rows under them with them', () => {
    const items = [...PERSONAL_ITEMS, row(90, 'subtask', 7, 1, 'Under the maybe', { state: 'todo' })]
    const pressed = new Map([['personal:2', true], ['personal:7', true]])
    expect(drawn(listTree(items, view({ showProvisional: false, pressed })))).not.toContain('Under the maybe')
    expect(drawn(listTree(items, view({ pressed })))).toContain('Under the maybe')
  })
})

describe('a goal that holds only proposals', () => {
  const goalWith = (...rows) => [row(1, 'goal', null, 1, 'G'), ...rows]
  const countOf = (items, extra = {}) => listTree(items, view({ showProvisional: false, ...extra }))[0].proposalCount

  it('counts the provisional rows under it, at any depth, when no confirmed row stands there', () => {
    const items = goalWith(
      row(2, 'project', 1, 1, 'P', { state: 'provisional' }),
      row(3, 'task', 2, 1, 'T1', { state: 'provisional' }),
      row(4, 'task', 2, 2, 'T2', { state: 'provisional' }),
    )
    expect(countOf(items)).toBe(3)
  })

  it('is zero when a confirmed row stands under it, when it holds no provisional row, or when the list shows the provisional rows', () => {
    const proposed = row(2, 'project', 1, 1, 'P', { state: 'provisional' })
    expect(countOf(goalWith(proposed, row(5, 'project', 1, 2, 'Real')))).toBe(0)
    expect(countOf(goalWith())).toBe(0)
    expect(countOf(goalWith(proposed), { showProvisional: true })).toBe(0)
  })

  it('counts a done row as confirmed only while the list shows done rows, and counts only the rows of the tier the list is narrowed to', () => {
    const proposed = row(2, 'project', 1, 1, 'P', { state: 'provisional', owner: TIER_DECK })
    const finished = row(5, 'project', 1, 2, 'Finished', { state: 'done' })
    expect(countOf(goalWith(proposed, finished))).toBe(1)
    expect(countOf(goalWith(proposed, finished), { showClosed: true })).toBe(0)
    const other = row(6, 'project', 1, 3, 'Q', { state: 'provisional', owner: TIER_CLIENT })
    expect(countOf(goalWith(proposed, other), { scope: parseTierId(TIER_DECK) })).toBe(1)
  })

  it('looks under a row of a tier above the chosen one for a confirmed row of the chosen tier', () => {
    const proposed = row(2, 'project', 1, 1, 'P', { state: 'provisional', owner: TIER_DECK })
    const above = row(7, 'project', 1, 2, 'Platform', { owner: 'agent_a:tiers/AP' })
    const confirmed = row(8, 'task', 7, 1, 'Deck work', { assignee: TIER_DECK })
    expect(countOf(goalWith(proposed, above, confirmed), { scope: parseTierId(TIER_DECK) })).toBe(0)
    expect(countOf(goalWith(proposed, above), { scope: parseTierId(TIER_DECK) })).toBe(1)
  })

  it('is zero for a row that is not a goal', () => {
    const items = goalWith(row(2, 'project', 1, 1, 'P'), row(3, 'task', 2, 1, 'T', { state: 'provisional' }))
    expect(listTree(items, view({ showProvisional: false, pressed: new Map([['personal:2', true]]) }))[0].children[0].proposalCount).toBe(0)
  })
})

describe('the one tree of a book', () => {
  it('has each row once, the goals down to the subtasks in the hand\'s order, and opens goals and projects but not tasks', () => {
    const tree = listTree(PERSONAL_ITEMS, view())
    expect(tree.map((node) => node.item.title)).toEqual(['Ship Deck', 'Standing: deck tab'])
    expect(drawn(tree)).toEqual([
      'Ship Deck', 'Deck core', 'Tables and rules', 'Doors for the tabs', 'Maybe a map screen', 'Check the sample',
      'Deploy', 'Phone signing', 'Widget on the lock screen', 'Release notes', 'Mirror of an outside row',
      'Standing: deck tab', 'Questions to the operator', 'Spend on the extra seat?',
    ])
    const tables = tree[0].children[0].children[0]
    expect([tables.open, tables.children.map((node) => node.item.title)]).toEqual([false, ['Write the migration', 'Where do the books live?']])
  })

  it('names the row above each row, and takes a row whose parent is not among the rows for a goal', () => {
    const items = [row(7, 'task', 99, 1, 'Orphan'), row(3, 'goal', null, 1, 'Goal'), row(4, 'project', 3, 1, 'Project')]
    const tree = listTree(items, view())
    expect(tree.map((node) => [node.item.title, node.parent])).toEqual([['Goal', 'root'], ['Orphan', 'root']])
    expect(tree[0].children[0].parent).toBe('3')
  })

  it('opens what was pressed, closes what was pressed shut, and leaves done and cancelled rows out unless asked', () => {
    const pressed = new Map([['personal:5', true], ['personal:2', false]])
    const tree = listTree(PERSONAL_ITEMS, view({ pressed, showClosed: true }))
    const deck = tree[0].children[0]
    expect(deck.open).toBe(false)
    expect(deck.children.map((node) => node.item.title)).toContain('Own calendar widget')
    expect(tree[0].children[0].children.find((node) => node.item.id === 5).open).toBe(true)
    expect(drawn(listTree(PERSONAL_ITEMS, view()))).not.toContain('Own calendar widget')
  })
})

describe('the tree narrowed to a tier', () => {
  const titles = (scope) => drawn(listTree(PERSONAL_ITEMS, view({ scope: parseTierId(scope), pressed: new Map([['personal:5', true]]) })))

  it('keeps the rows the tier holds (a question under its task, and a row with none of its own, take the tier above) and the rows above them, and no other row', () => {
    expect(titles(TIER_DECK)).toEqual([
      'Ship Deck', 'Deck core', 'Tables and rules', 'Write the migration', 'Where do the books live?', 'Maybe a map screen', 'Check the sample',
    ])
  })

  it('draws the rows above the tier\'s rows as the way and the tier\'s own rows as they are', () => {
    const tree = listTree(PERSONAL_ITEMS, view({ scope: parseTierId(TIER_DECK) }))
    const core = tree[0].children[0]
    expect([tree[0].isWay, core.isWay, core.children[0].isWay]).toEqual([true, false, false])
  })

  it('keeps a row that is not in the tier out of the tree, and its goal when nothing under the goal is the tier\'s', () => {
    expect(titles(TIER_CLIENT)).not.toContain('Standing: deck tab')
    expect(titles(TIER_CLIENT)).toContain('Phone signing')
    expect(titles('agent_a:tiers/AP')).toContain('Phone signing')
    expect(titles('agent_b:tiers/Home')).toEqual([])
  })
})

describe('the brothers on the screen', () => {
  it('lists the rows that are drawn under one parent, from the top, leaving out the children of a folded row', () => {
    const tree = listTree(PERSONAL_ITEMS, view())
    expect(brothersInView(tree, '2').map((node) => node.item.id)).toEqual([5, 6, 7, 16])
    expect(brothersInView(tree, '5')).toEqual([])
    expect(brothersInView(tree, 'root').map((node) => node.item.id)).toEqual([1, 20])
  })
})
