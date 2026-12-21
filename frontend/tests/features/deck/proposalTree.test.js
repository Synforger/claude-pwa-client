import { describe, it, expect } from 'vitest'
import { actionOf, countsOf, diffOf, marked, NEIGHBOURS_SHOWN, proposalRows, routeOf } from '../../../src/features/deck/proposalTree.js'
import { listTree } from '../../../src/features/deck/listTree.js'
import { PROPOSAL } from './sampleYourTurn.js'
import { PROPOSAL_BOARD } from './sampleProposalBoard.js'

const BOOK_ROWS = PROPOSAL_BOARD.books[0].items
const titlesOf = (nodes) => nodes.map((node) => [node.item.title, ...titlesOf(node.children)]).flat()

describe('actionOf and countsOf', () => {
  it('tells what an entry does to its row: put it forward, cancel it, move it to another parent, or change fields', () => {
    expect(PROPOSAL.entries.map(actionOf)).toEqual(['add', 'edit', 'move', 'cancel'])
  })

  it('counts the entries of a bundle by what they do', () => {
    expect(countsOf(PROPOSAL.entries)).toEqual({ add: 1, move: 1, cancel: 1, edit: 1 })
    expect(countsOf([])).toEqual({ add: 0, move: 0, cancel: 0, edit: 0 })
  })
})

describe('routeOf', () => {
  const routeTitles = (route) => route.map(({ goal, projects }) => [goal?.title ?? null, projects.map((project) => project.title)])

  it('names the goal once and the projects under it, a place no goal is known above standing under none', () => {
    expect(routeTitles(routeOf(PROPOSAL.entries))).toEqual([['Ship Deck', ['Deck core']], [null, ['Deck views']]])
  })

  it('finds the goal above the place a row moves to in the rows of the book, so that the places of one goal are one line', () => {
    expect(routeTitles(routeOf(PROPOSAL.entries, BOOK_ROWS))).toEqual([['Ship Deck', ['Deck core', 'Deck views']]])
  })

  it('does not name a project twice when many entries land in it, and keeps a line for each goal', () => {
    const again = PROPOSAL.entries.map((entry) => ({ ...entry, id: entry.id + 100 }))
    const other = { ...PROPOSAL.entries[0], path: [{ id: 50, level: 'goal', title: 'Other goal' }, { id: 51, level: 'project', title: 'Other project' }] }
    expect(routeTitles(routeOf([...PROPOSAL.entries, ...again, other], BOOK_ROWS))).toEqual([['Ship Deck', ['Deck core', 'Deck views']], ['Other goal', ['Other project']]])
  })
})

describe('proposalRows', () => {
  it('puts a row that moves under the parent it goes to, and each entry\'s row under the way from the goal, from the rows of the book', () => {
    const { items } = proposalRows(PROPOSAL, BOOK_ROWS)
    const nodes = listTree(items, { scope: null, showClosed: true, showProvisional: true, pressed: new Map(PROPOSAL_BOARD.books[0].items.map((item) => [`personal:${item.id}`, true])) })
    const [goal] = nodes
    expect(goal.item.title).toBe('Ship Deck')
    const [core, views] = goal.children
    expect([core.item.title, views.item.title]).toEqual(['Deck core', 'Deck views'])
    expect(views.children.map((node) => node.item.title)).toContain('Week on a phone')
    expect(core.children.map((node) => node.item.title)).not.toContain('Week on a phone')
  })

  it('keeps the rows of the entries apart from the rows that only stand beside them, and shows at most a few of those under each parent', () => {
    const { items, faint, entryOf, hidden } = proposalRows(PROPOSAL, BOOK_ROWS)
    expect([...entryOf.keys()].sort()).toEqual([5, 6, 8, 9])
    const beside = items.filter((row) => faint.has(row.id) && row.parent_id === 2)
    expect(beside).toHaveLength(NEIGHBOURS_SHOWN)
    expect(hidden).toBe(2)
    expect(items.filter((row) => faint.has(row.id) && row.parent_id === 3).map((row) => row.title)).toEqual(['Views plan'])
    expect(titlesOf(marked(listTree(items, { scope: null, showClosed: true, showProvisional: true, pressed: new Map() }), faint)).length).toBeGreaterThan(0)
  })

  it('leaves out a row that is closed from the rows beside, and opens the fold of every row that holds one of the rows drawn', () => {
    const closed = BOOK_ROWS.map((row) => (row.id === 30 ? { ...row, state: 'done' } : row))
    const { items, openKeys } = proposalRows(PROPOSAL, closed)
    expect(items.some((row) => row.id === 30)).toBe(false)
    expect([...openKeys].sort()).toEqual(['personal:1', 'personal:2', 'personal:3'])
  })

  it('draws the way from what the entries carry when the book has not been read', () => {
    const { items } = proposalRows(PROPOSAL, [])
    expect(items.map((row) => [row.id, row.parent_id]).sort((a, b) => a[0] - b[0])).toEqual([[1, null], [2, 1], [3, null], [5, 2], [6, 2], [8, 3], [9, 2]])
  })
})

describe('diffOf', () => {
  it('names each field a change writes, in a fixed order, with the old and the new value', () => {
    expect(diffOf(PROPOSAL.entries[1])).toEqual([
      { field: 'title', from: 'Tables and rules', to: 'Tables' },
      { field: 'deadline', from: null, to: '2026-12-20' },
      { field: 'deadline_with', from: null, to: 'the client' },
    ])
  })

  it('shows the overview of a theme after its done condition', () => {
    const entry = { kind: 'change', changes: { deadline: { from: null, to: '2026-12-20' }, overview: { from: null, to: 'Why the theme is there' } } }
    expect(diffOf(entry).map((line) => line.field)).toEqual(['overview', 'deadline'])
  })

  it('tells a move by the titles of the parent it leaves and the parent it goes to', () => {
    expect(diffOf(PROPOSAL.entries[2])).toEqual([{ field: 'parent_id', from: 'Deck core', to: 'Deck views' }])
  })

  it('has nothing to show for a cancel, which has its reason apart, nor for a row put forward', () => {
    expect(diffOf(PROPOSAL.entries[3])).toEqual([])
    expect(diffOf(PROPOSAL.entries[0])).toEqual([])
  })
})
