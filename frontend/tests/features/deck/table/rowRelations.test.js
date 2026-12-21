import { describe, it, expect } from 'vitest'
import { relationsOf } from '../../../../src/features/deck/table/rowRelations.js'
import { BETA, CLIENT_APP, DECK_TABLE, DOORS, ENRICH, KEEP_SERVERS, KINDS_BOOK, LONELY, MIGRATION, PLATFORM, RELEASE, UPKEEP, WRITE_TABLE } from './kindsBoard.js'

const relations = relationsOf(KINDS_BOOK)
const row = (id) => relations.byId.get(id)
const titles = (rows) => rows.map((item) => item.title)

describe('the rows a row stands in', () => {
  it('are the themes of a PJ in the order it has them, and the milestone it works toward', () => {
    expect(titles(relations.placesOf(row(DECK_TABLE), 'theme'))).toEqual(['Platform', 'Upkeep'])
    expect(titles(relations.placesOf(row(DECK_TABLE), 'milestone'))).toEqual(['Beta'])
    expect(relations.placesOf(row(LONELY), 'theme')).toEqual([])
  })

  it('reach a task through its PJ, and a task in a theme has that theme and no PJ', () => {
    expect(titles(relations.placesOf(row(WRITE_TABLE), 'theme'))).toEqual(['Platform', 'Upkeep'])
    expect(titles(relations.placesOf(row(WRITE_TABLE), 'project'))).toEqual(['Deck table'])
    expect(titles(relations.placesOf(row(KEEP_SERVERS), 'theme'))).toEqual(['Upkeep'])
    expect(relations.placesOf(row(KEEP_SERVERS), 'project')).toEqual([])
    expect(titles(relations.placesOf(row(MIGRATION), 'project'))).toEqual(['Deck table'])
  })

  it('are the parents of the same kind for a theme in a theme and a milestone in a milestone, and none for a kind that is not above the row', () => {
    expect(titles(relations.placesOf(row(PLATFORM), 'theme'))).toEqual(['Enrich life'])
    expect(titles(relations.placesOf(row(BETA), 'milestone'))).toEqual(['Release 1.0'])
    expect(relations.placesOf(row(ENRICH), 'project')).toEqual([])
    expect(relations.placesOf(row(DECK_TABLE), 'task')).toEqual([])
  })

  it('go up through a milestone for the theme of a PJ that has none of its own', () => {
    const book = { items: [...KINDS_BOOK.items.filter((item) => item.id !== CLIENT_APP), { ...row(CLIENT_APP), theme_ids: [], parent_id: null, milestone_ids: [RELEASE] }], links: [] }
    expect(titles(relationsOf(book).placesOf(relationsOf(book).byId.get(CLIENT_APP), 'theme'))).toEqual(['Platform'])
  })
})

describe('a PJ under a milestone', () => {
  const parentOfMilestone = { id: 900, level: 'milestone', title: 'Day', parent_id: null, state: 'todo' }
  const held = { id: 901, level: 'project', title: 'Held', parent_id: 900, state: 'todo' }

  it('works toward its parent milestone first, then the milestones of the lines, with or without `milestone_ids` from the machine', () => {
    const lines = [{ kind: 'milestone', item_id: 901, other_id: 800 }]
    const other = { id: 800, level: 'milestone', title: 'Other day', parent_id: null, state: 'todo' }
    const bare = relationsOf({ items: [parentOfMilestone, other, held], links: lines })
    expect(titles(bare.placesOf(bare.byId.get(901), 'milestone'))).toEqual(['Day', 'Other day'])
    const sent = relationsOf({ items: [parentOfMilestone, other, { ...held, milestone_ids: [900, 800] }], links: [] })
    expect(titles(sent.placesOf(sent.byId.get(901), 'milestone'))).toEqual(['Day', 'Other day'])
    expect(titles(bare.belowOf(bare.byId.get(900), 'project'))).toEqual(['Held'])
  })
})

describe('the rows below a row', () => {
  it('are every row of a kind under it, through the rows between, each once', () => {
    expect(titles(relations.belowOf(row(PLATFORM), 'project'))).toEqual(['Deck table', 'Client app'])
    expect(titles(relations.belowOf(row(PLATFORM), 'milestone'))).toEqual(['Release 1.0', 'Beta'])
    expect(titles(relations.belowOf(row(ENRICH), 'task')).sort()).toEqual(['Doors for the presets', 'Plain task', 'Sign the app', 'Write the table'])
    expect(titles(relations.belowOf(row(DECK_TABLE), 'task'))).toEqual(['Write the table', 'Doors for the presets', 'Plain task'])
    expect(titles(relations.belowOf(row(RELEASE), 'project'))).toEqual(['Deck table'])
  })

  it('are the rows under a row of any kind when the kind is null, and the row itself is never one of them', () => {
    const under = relations.underIds(UPKEEP)
    expect([...under].sort((a, b) => a - b)).toEqual([31, 41, 42, 43, 45, 51])
    expect(under.has(UPKEEP)).toBe(false)
  })
})

describe('the way up through a kind', () => {
  it('lists the rows of the same kind above a row by the first parent each time, the highest first', () => {
    expect(titles(relations.chainOf(row(PLATFORM)))).toEqual(['Enrich life'])
    expect(titles(relations.chainOf(row(BETA)))).toEqual(['Release 1.0'])
    expect(relations.chainOf(row(ENRICH))).toEqual([])
  })

  it('is cut where a loop would make it go on', () => {
    const looped = { items: [{ ...row(ENRICH), theme_ids: [PLATFORM] }, row(PLATFORM)], links: [] }
    const { chainOf, byId } = relationsOf(looped)
    expect(chainOf(byId.get(PLATFORM)).length).toBeLessThanOrEqual(1)
  })
})

describe('the rows kept for a tier', () => {
  it('are the rows that match and every row above them', () => {
    const kept = relations.ancestorIds((item) => item.id === DOORS)
    expect([...kept].sort((a, b) => a - b)).toEqual([BETA, DECK_TABLE, DOORS, ENRICH, UPKEEP, PLATFORM, RELEASE].sort((a, b) => a - b))
  })
})

describe('a book of a machine that does not send the kinds', () => {
  it('takes the parent of a row as its one theme and reads the milestones from the lines of the book', () => {
    const plain = {
      items: [{ ...row(PLATFORM), theme_ids: undefined, milestone_ids: undefined }, { ...row(DECK_TABLE), theme_ids: undefined, milestone_ids: undefined, parent_id: PLATFORM }, { ...row(BETA), theme_ids: undefined, milestone_ids: undefined }],
      links: [{ kind: 'milestone', item_id: DECK_TABLE, other_id: BETA }],
    }
    const made = relationsOf(plain)
    expect(titles(made.placesOf(made.byId.get(DECK_TABLE), 'theme'))).toEqual(['Platform'])
    expect(titles(made.placesOf(made.byId.get(DECK_TABLE), 'milestone'))).toEqual(['Beta'])
  })
})
