// The rows of "your turn" under the headings (turn/turnRows.js): a row with two places is a whole line under each, themes nest, a heading is kept apart for each book, and the facts the
// headings and orders read are the row's own (the day the answer is due, the day of a deadline, the tab).
import { describe, it, expect } from 'vitest'
import { buildTurnNodes, turnRowOf } from '../../../../src/features/deck/turn/turnRows.js'
import { placesResolverOf } from '../../../../src/features/deck/turn/turnPlaces.js'
import { DECK_TABLE, DOORS, KEEP_SERVERS, KINDS_BOOK, KINDS_ITEMS, TODAY, WRITE_TABLE } from '../table/kindsBoard.js'

const itemOf = (id) => KINDS_ITEMS.find((item) => item.id === id)
const entryOf = (id, extra = {}) => ({ item: { ...itemOf(id), counterpart_tab: 'tab-deck', ...extra.item }, path: [], order_key: [0, id], ...extra.entry })
const sourceOf = (id, kind = 'question', extra = {}) => ({ kind, key: `${kind}:${id}`, entry: entryOf(id, extra) })
const resolver = placesResolverOf([KINDS_BOOK])
const tabs = { 'tab-deck': { id: 'tab-deck', title: 'Deck tab' } }
const build = (sources, groups, sort = [{ column: 'name', direction: 'asc' }]) => buildTurnNodes({ sources, resolver, tabs, groups, sort, today: TODAY })
const shape = (nodes) => nodes.map((node) => (node.type === 'heading' ? { heading: node.value?.title ?? node.value, nodes: shape(node.nodes) } : node.places > 1 ? { title: node.row.item.title, places: node.places } : node.row.item.title))

describe('under no heading', () => {
  it('are lines in the order asked', () => {
    const { nodes, count } = build([sourceOf(WRITE_TABLE), sourceOf(DOORS), sourceOf(KEEP_SERVERS)], [])
    expect(shape(nodes)).toEqual(['Doors for the presets', 'Keep the servers', 'Write the table'])
    expect(count).toBe(3)
  })
})

describe('under the headings of the places', () => {
  it('nest a theme in a theme, and put a row that stands in two themes whole under both', () => {
    const { nodes } = build([sourceOf(WRITE_TABLE), sourceOf(KEEP_SERVERS)], ['theme'])
    expect(shape(nodes)).toEqual([
      { heading: 'Enrich life', nodes: [{ heading: 'Platform', nodes: [{ title: 'Write the table', places: 2 }] }] },
      { heading: 'Upkeep', nodes: ['Keep the servers', { title: 'Write the table', places: 2 }] },
    ])
  })

  it('count the rows under a heading (nested ones too) and a row in two places once in the table, and give each line of it an id of its own', () => {
    const { nodes, headingIds, count } = build([sourceOf(WRITE_TABLE), sourceOf(KEEP_SERVERS)], ['theme'])
    expect(nodes.map((node) => node.count)).toEqual([1, 2])
    expect(count).toBe(2)
    const lines = [nodes[0].nodes[0].nodes[0], nodes[1].nodes.find((node) => node.row.item.id === WRITE_TABLE)]
    expect(lines[0].row).toBe(lines[1].row)
    expect(lines[0].id).not.toBe(lines[1].id)
    expect(headingIds).toHaveLength(3)
  })

  it('count a row once in a heading that holds it in two places (a theme and the theme inside it)', () => {
    // Doors stands in Platform and in Upkeep; Enrich life holds Platform, so it holds Doors once
    const { nodes } = build([sourceOf(DOORS), sourceOf(WRITE_TABLE)], ['theme'])
    expect(nodes[0].count).toBe(2)
    const total = (list) => list.flatMap((node) => (node.type === 'heading' ? total(node.nodes) : [node]))
    expect(total(nodes)).toHaveLength(4)
  })

  it('nest a milestone in a milestone, and stand a row with no place after the headings, under no heading', () => {
    const { nodes } = build([sourceOf(KEEP_SERVERS), sourceOf(WRITE_TABLE)], ['milestone'])
    expect(shape(nodes)).toEqual([{ heading: 'Release 1.0', nodes: [{ heading: 'Beta', nodes: ['Write the table'] }] }, 'Keep the servers'])
  })

  it('keep the headings of one table apart from the headings of another when they are given another start', () => {
    const one = buildTurnNodes({ sources: [sourceOf(DOORS)], resolver, tabs, groups: ['due'], sort: [], today: TODAY, root: 'h:open:' })
    const two = buildTurnNodes({ sources: [sourceOf(DOORS)], resolver, tabs, groups: ['due'], sort: [], today: TODAY, root: 'h:do:' })
    expect(one.headingIds[0]).not.toBe(two.headingIds[0])
  })
})

describe('under the headings of two books', () => {
  it('stand under a heading of their own book when the numbers are the same', () => {
    const other = { name: 'company', machine: null, links: [], items: [{ ...itemOf(DECK_TABLE), book: 'company', title: 'Other PJ', theme_ids: [], milestone_ids: [] }, { ...itemOf(WRITE_TABLE), book: 'company', title: 'Other task' }] }
    const both = placesResolverOf([KINDS_BOOK, other])
    const sources = [sourceOf(WRITE_TABLE), { kind: 'question', key: 'q:other', entry: { item: { ...itemOf(WRITE_TABLE), book: 'company', title: 'Other task', counterpart_tab: 'tab-deck' }, path: [] } }]
    const { nodes } = buildTurnNodes({ sources, resolver: both, tabs, groups: ['project'], sort: [], today: TODAY })
    expect(shape(nodes)).toEqual([{ heading: 'Deck table', nodes: ['Write the table'] }, { heading: 'Other PJ', nodes: ['Other task'] }])
  })
})

describe('the facts of a row', () => {
  it('has the day the answer is due where the row\'s own day stands, and the ⚑ deadline before both', () => {
    const asked = turnRowOf(sourceOf(DOORS, 'question', { item: { due: '2026-12-20', question_due: '2026-12-14' } }), resolver, tabs)
    expect(asked.item.due).toBe('2026-12-14')
    expect(asked.dueDay).toBe('2026-12-14')
    const marked = turnRowOf(sourceOf(DOORS, 'question', { item: { due: '2026-12-20', deadline: '2026-12-13' } }), resolver, tabs)
    expect(marked.dueDay).toBe('2026-12-13')
  })

  it('has no day to come for a row that is closed, answered and looked at alike, and its own day for an answered row that goes on', () => {
    expect(turnRowOf(sourceOf(DOORS, 'answered', { item: { due: '2026-12-20', state: 'doing' } }), resolver, tabs).dueDay).toBe('2026-12-20')
    expect(turnRowOf(sourceOf(DOORS, 'answered', { item: { due: '2026-12-20', state: 'done' } }), resolver, tabs).dueDay).toBeNull()
    expect(turnRowOf({ ...sourceOf(DOORS, 'news', { item: { due: '2026-12-20', state: 'done' } }), payload: { writer_id: 'tab-deck' } }, resolver, tabs).dueDay).toBeNull()
    expect(turnRowOf(sourceOf(DOORS, 'question', { item: { due: '2026-12-20', state: 'done' } }), resolver, tabs).dueDay).toBeNull()
  })

  it('names the tab that asks, the tab that closed a row that was looked at, and no tab for a row of another machine', () => {
    expect(turnRowOf(sourceOf(DOORS), resolver, tabs).tabName).toBe('Deck tab')
    const look = { ...sourceOf(DOORS, 'news'), payload: { writer_id: 'tab-deck' } }
    expect(turnRowOf(look, resolver, tabs).tab).toBe(tabs['tab-deck'])
    expect(turnRowOf(sourceOf(DOORS, 'question', { item: { machine: 'home' } }), resolver, tabs).tab).toBeNull()
  })

  it('waits since the time the operator was asked, else since the row was made', () => {
    expect(turnRowOf(sourceOf(DOORS, 'question', { entry: { waiting_since: '2026-12-11T00:00:00Z' } }), resolver, tabs).waitingSince).toBe('2026-12-11T00:00:00Z')
    expect(turnRowOf(sourceOf(DOORS), resolver, tabs).waitingSince).toBe(itemOf(DOORS).created_at)
  })
})
