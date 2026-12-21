// Where a row that waits belongs (turn/turnPlaces.js): the places read from the rows of its book the way the task table reads them, the entry's own way when the book has not been read, and the rows of two books
// told apart.
import { describe, it, expect } from 'vitest'
import { placesResolverOf, rowKeyOf } from '../../../../src/features/deck/turn/turnPlaces.js'
import { BETA, DECK_TABLE, ENRICH, KINDS_BOOK, KINDS_ITEMS, MIGRATION, PLATFORM, UPKEEP, WRITE_TABLE } from '../table/kindsBoard.js'

const itemOf = (id) => KINDS_ITEMS.find((item) => item.id === id)
const entryOf = (id, extra = {}) => ({ item: { ...itemOf(id), counterpart_tab: 'tab-deck' }, path: [], ...extra })
const titles = (rows) => rows.map((one) => one.title)

describe('a row of a book that has been read', () => {
  const resolver = placesResolverOf([KINDS_BOOK])

  it('stands in every theme and milestone its PJ stands in, and in the PJ itself', () => {
    const places = resolver.placesOf(entryOf(WRITE_TABLE))
    expect(titles(places.theme)).toEqual(['Platform', 'Upkeep'])
    expect(titles(places.milestone)).toEqual(['Beta'])
    expect(places.milestone[0].id).toBe(BETA)
    expect(titles(places.project)).toEqual(['Deck table'])
    expect(places.project[0].id).toBe(DECK_TABLE)
    expect(places.task).toEqual([])
  })

  it('has the task above it when it is a request', () => {
    const places = resolver.placesOf(entryOf(MIGRATION))
    expect(titles(places.task)).toEqual(['Write the table'])
    expect(titles(places.project)).toEqual(['Deck table'])
  })

  it('names each place with its book and machine, so that it can be told from a row of another book and be opened', () => {
    const [theme] = resolver.placesOf(entryOf(WRITE_TABLE)).theme
    expect(theme).toMatchObject({ id: PLATFORM, book: 'personal', machine: null, level: 'goal' })
    expect(rowKeyOf(theme)).toBe(`:personal:${PLATFORM}`)
  })

  it('gives the way up through the rows of a place\'s own kind (a theme in a theme)', () => {
    const [platform] = resolver.placesOf(entryOf(WRITE_TABLE)).theme
    expect(resolver.chainOf(platform).map((one) => one.id)).toEqual([ENRICH])
    expect(resolver.chainOf({ ...platform, id: UPKEEP })).toEqual([])
    expect(resolver.chainOf({ id: 999, book: 'personal', machine: null })).toEqual([])
  })

  it('reads the themes of a book whose theme rows say nothing of their state (a theme has no state, no progress and no situation)', () => {
    const bare = { ...KINDS_BOOK, items: KINDS_BOOK.items.map((item) => (item.level === 'goal' ? { ...item, state: null, derived_state: null, progress: null, situation: null, theme_counts: undefined } : item)) }
    expect(titles(placesResolverOf([bare]).placesOf(entryOf(WRITE_TABLE)).theme)).toEqual(['Platform', 'Upkeep'])
  })
})

describe('a row of a book that has not been read', () => {
  it('has the places its entry carries: the goal as the theme, the project, the task, and the milestones it names', () => {
    const entry = {
      item: { id: 7, book: 'personal', level: 'subtask', title: 'Ask' },
      path: [{ id: 1, level: 'goal', title: 'Ship Deck' }, { id: 2, level: 'project', title: 'Deck core' }, { id: 5, level: 'task', title: 'Tables' }],
      milestones: [{ id: 4, title: 'Launch', due: '2026-12-31' }, { nope: true }],
    }
    const places = placesResolverOf([]).placesOf(entry)
    expect(titles(places.theme)).toEqual(['Ship Deck'])
    expect(titles(places.project)).toEqual(['Deck core'])
    expect(titles(places.task)).toEqual(['Tables'])
    expect(places.milestone).toEqual([{ id: 4, title: 'Launch', due: '2026-12-31', level: 'milestone', book: 'personal', machine: null }])
  })
})

describe('two books and two machines', () => {
  it('keep a row of one number in each apart, and look a row up in the book of its own machine', () => {
    const other = { name: 'personal', machine: 'home', links: [], items: [{ ...itemOf(DECK_TABLE), title: 'Home PJ', theme_ids: [], milestone_ids: [] }, { ...itemOf(WRITE_TABLE), title: 'Home task', parent_id: DECK_TABLE, theme_ids: [] }] }
    const resolver = placesResolverOf([KINDS_BOOK, other])
    const own = resolver.placesOf(entryOf(WRITE_TABLE))
    const there = resolver.placesOf({ item: { ...itemOf(WRITE_TABLE), machine: 'home' }, path: [] })
    expect(titles(own.project)).toEqual(['Deck table'])
    expect(titles(there.project)).toEqual(['Home PJ'])
    expect(rowKeyOf(there.project[0])).toBe(`home:personal:${DECK_TABLE}`)
    expect(rowKeyOf(own.project[0])).toBe(`:personal:${DECK_TABLE}`)
  })
})
